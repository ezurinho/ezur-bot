"""Backtest runner.

It does not reimplement the engine: it drives the same TradingEngine over a
dataset, so risk, fills, fees and the ambiguous-bar rule are identical to the
paper mode by construction.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import uuid
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .config import Settings
from .confirmatory import canonical_hash
from .db import Store
from .engine import TradingEngine
from .holdout import (
    HoldoutPermit,
    HoldoutSealed,
    begin_study,
    consume_study,
    fail_study,
    guard_window,
    holdout_config,
    permit_from_id,
    seal_run,
    strategy_payload,
    verify_permit,
)
from .market.csv_data import validate_dataset
from .market.feed import CSVFeed
from .models import TradeRecord
from .promotion import cost_metrics, daily_cap_rejections, execution_model
from .resample import timeframe_minutes
from .stats import compute_stats
from .strategy.base import BaseStrategy
from .strategy.registry import resolve_strategy


class BacktestResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    dataset_id: str
    config_hash: str = ""
    research_hash: str = ""
    profile_hash: str = ""
    brakes: dict[str, Any] = Field(default_factory=dict)
    run_group: str | None = None
    strategy_id: str
    strategy_version: str
    trades: list[TradeRecord] = Field(default_factory=list)
    equity: list[float] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)
    diagnostics: dict[str, Any] = Field(default_factory=dict)


@dataclass
class Dataset:
    path: Path
    dataset_id: str
    symbols: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path, symbols: list[str]) -> "Dataset":
        target = Path(path)
        if target.suffix.lower() != ".csv":
            raise ValueError("the dataset must be a CSV")
        if target.stat().st_size > 250 * 1024 * 1024:
            raise ValueError("the dataset exceeds the 250 MB limit")
        digest = hashlib.sha256()
        with target.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return cls(path=target, dataset_id=digest.hexdigest(), symbols=list(symbols))


# Fields that cannot move a P&L. If they get into the hash, change the theme
# The interface invalidates the comparability of two identical runs.
NON_ECONOMIC_SECTIONS = ("ui", "alerts", "live", "promotion")


def config_fingerprint(settings: Settings) -> str:
    """Hash of what can change a result, not the entire profile.

    The theme, the alert webhook or the auto-start do not touch an operation:
    Including them made two comparable runs stop being so."""
    from .confirmatory import canonical_hash

    payload = settings.model_dump(mode="json")
    for section in NON_ECONOMIC_SECTIONS:
        payload.pop(section, None)
    payload.pop("auto_start", None)
    return canonical_hash(payload)[:16]


# What can move the result of a measurement. The `risk` block is not
# here on purpose: a more conservative drawdown changes how much you risk, not
# what is measured. Putting it in forced you to repeat eleven months every time you tightened it
# a brake, and the door rejected by hash as if the strategy had changed.
MEASUREMENT_SECTIONS = ("strategy", "instruments", "execution")


def research_fingerprint(settings: Settings) -> str:
    """Research footprint: strategy, instruments, cost and framework."""
    from .confirmatory import canonical_hash

    payload = settings.model_dump(mode="json")
    return canonical_hash({name: payload[name] for name in MEASUREMENT_SECTIONS})[:16]


def profile_fingerprint(settings: Settings) -> str:
    """Trace of the brakes with which it is operated, separate from the measurement."""
    from .confirmatory import canonical_hash

    return canonical_hash({"risk": settings.model_dump(mode="json")["risk"]})[:16]


def risk_brakes(settings: Settings) -> dict[str, Any]:
    """The brakes as is, so that the evidence shows what it was measured with."""
    return settings.risk.model_dump(mode="json")


def run_backtest(
    settings: Settings,
    dataset_path: str | Path,
    strategy: BaseStrategy | None = None,
    *,
    run_group: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    holdout_permit: HoldoutPermit | str | None = None,
    holdout_study: bool = False,
    holdout_surface: str = "runner",
    market_bars: dict[str, list[Any]] | None = None,
) -> BacktestResult:
    symbols = settings.instruments.symbols
    dataset = Dataset.load(dataset_path, symbols)
    report = validate_dataset(dataset.path, symbols)
    if not report.ok:
        raise ValueError(f"invalid dataset: {[issue.code for issue in report.errors]}")

    engine_strategy = strategy or resolve_strategy(
        settings.strategy.id, settings.strategy.params
    )
    # The lock is checked before opening the engine. The effective window is
    # the intersection of the CSV with `start`/`end`, not the entire range of the file:
    # a backtest that ends in November does not touch the December holdout.
    holdout = guard_window(
        report.first_ts,
        report.last_ts,
        start=start,
        end=end,
        dataset_path=dataset.path,
        config=holdout_config(settings),
        strategy=strategy_payload(engine_strategy),
    )
    permit: HoldoutPermit | None = None
    owned_permit = False
    if holdout.get("overlaps"):
        study_hash = canonical_hash(holdout_config(settings))
        strategy_hash = canonical_hash(strategy_payload(engine_strategy))
        if holdout_permit is None:
            window = holdout.get("window") or []
            if len(window) != 2:
                raise HoldoutSealed(
                    "Could not set effective holdout window",
                    code="HO-003",
                )
            permit = begin_study(
                surface=holdout_surface,
                dataset_path=dataset.path,
                dataset_id=dataset.dataset_id,
                settings=settings,
                strategy=engine_strategy,
                window=(datetime.fromisoformat(window[0]), datetime.fromisoformat(window[1])),
                request_id=run_group,
            )
            owned_permit = True
        else:
            permit = (
                permit_from_id(holdout_permit)
                if isinstance(holdout_permit, str)
                else holdout_permit
            )
            permit = verify_permit(
                permit,
                dataset_id=dataset.dataset_id,
                study_hash=study_hash,
                strategy_hash=strategy_hash,
            )
        holdout["permit_id"] = permit.permit_id
        holdout["state"] = "RUNNING"
        holdout["study_id"] = permit.study_id
        holdout["expires_at"] = permit.expires_at
    elif holdout_permit is not None:
        raise HoldoutSealed(
            "holdout permission does not correspond to a window that touches it",
            code="HO-004",
            state="RUNNING",
            status_code=403,
        )

    store = Store(":memory:")
    open_position = None
    pending_count = 0
    try:
        engine = TradingEngine(
            settings,
            store,
            feed=CSVFeed(dataset.path, symbols, start=start, end=end),
            strategy=engine_strategy,
            mode="backtest",
        )
        if market_bars:
            # The regime filters (breadth, ETH/BTC, BTC volatility) read the
            # other coins' closed bars. The regime helpers slice by the signal
            # bar time, so the full history is safe; the engine's own bars stay
            # the live list it updates on every tick.
            shared = dict(market_bars)
            shared.update(engine._bar_source())
            engine._shared_bars = shared
        engine.start()
        for tick in CSVFeed(dataset.path, symbols, start=start, end=end).iter_ticks():
            engine._process(tick)
        rows = list(reversed(store.list_trades(limit=1_000_000, mode="backtest")))
        equity = [point["equity"] for point in store.equity_curve(limit=1_000_000)]
        open_position = engine.execution.position
        pending_count = len(engine.execution.pending_orders())
    except Exception as error:
        if permit is not None:
            # Once claimed, the study is not retried. FAILED closes
            # before returning the original error.
            fail_study(
                permit.permit_id,
                f"error when running the study:{type(error).__name__}",
                code="HO-012",
            )
        raise
    finally:
        store.close()

    trades = [TradeRecord.model_validate(_trade_row(row)) for row in rows]
    metrics = compute_stats(
        trades, initial_equity=settings.risk.initial_capital, equity=equity
    )
    result = BacktestResult(
        # The dataset hash identifies the data; the run_id, this run.
        # Before they were the same and two strategies on the same CSV could not be
        # distinguir en un informe.
        run_id=uuid.uuid4().hex[:12],
        dataset_id=dataset.dataset_id,
        config_hash=config_fingerprint(settings),
        research_hash=research_fingerprint(settings),
        profile_hash=profile_fingerprint(settings),
        brakes=risk_brakes(settings),
        run_group=run_group,
        strategy_id=engine_strategy.id,
        strategy_version=engine_strategy.version,
        trades=trades,
        equity=equity,
        metrics=metrics,
        diagnostics={
            "dataset_sessions": report.sessions,
            "rows": report.rows,
            "gaps": report.gaps,
            "holdout": holdout,
            "rejections": engine.rejection_totals(),
            # The curve is marked to the market: while there is an open position, each
            # candle marks an intraday mark (engine._record_equity_point); the
            # audited curve only receives one row when closing each operation.
            # and each closure writes down what was done. It is declared so that no one reads a
            # open drawdown as if the account only existed in the closures.
            "open_position": open_position.model_dump(mode="json") if open_position else None,
            "pending_orders": pending_count,
            "marked_to_market": True,
        },
    )
    if owned_permit and not holdout_study:
        # A loose run consumes the study at the end. The runs of
        # CLI/API request `holdout_study=True` so that stress and G2 share the
        # same permission and is only closed when the complete report exists.
        attestation = consume_study(
            permit.permit_id,
            result.model_dump(mode="json"),
        )
        result.diagnostics["holdout"] = {**holdout, **attestation}
    return result


def _csv_bounds(paths: dict[str, Path]) -> tuple[datetime | None, datetime | None]:
    first: datetime | None = None
    last: datetime | None = None
    for path in paths.values():
        with path.open(newline="", encoding="utf-8") as handle:
            rows = csv.DictReader(handle)
            head = next(rows, None)
            if head is None:
                continue
            stamp = datetime.fromisoformat(str(head["ts"]).replace("Z", "+00:00"))
            first = stamp if first is None else min(first, stamp)
            tail = stamp
            for row in rows:
                tail = datetime.fromisoformat(str(row["ts"]).replace("Z", "+00:00"))
            last = tail if last is None else max(last, tail)
    return first, last


def run_portfolio_backtest(
    settings: Settings,
    data_dir: str | Path,
    symbols: list[str] | None = None,
    *,
    start: datetime | None = None,
    end: datetime | None = None,
    holdout_permit: HoldoutPermit | str | None = None,
    holdout_study: bool = True,
    holdout_surface: str = "portfolio",
) -> BacktestResult:
    """Run the multi-symbol portfolio engine over one CSV per coin.

    The files are ``<data_dir>/<SYMBOL>_4h.csv`` with the same columns as the
    single dataset. The engine is the same one that runs live: one strategy
    per coin on one shared account.
    """
    from .market.feed import MultiCSVFeed
    from .portfolio_engine import PortfolioEngine, portfolio_symbols

    base = Path(data_dir)
    coins = list(symbols or portfolio_symbols(settings))
    paths = {symbol: base / f"{symbol}_4h.csv" for symbol in coins}
    missing = [symbol for symbol, path in paths.items() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"missing coin files: {', '.join(missing)}")
    first_ts, last_ts = _csv_bounds(paths)
    engine_strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
    holdout = guard_window(
        first_ts,
        last_ts,
        start=start,
        end=end,
        dataset_path=str(base),
        config=holdout_config(settings),
        strategy=strategy_payload(engine_strategy),
    )
    permit: HoldoutPermit | None = None
    owned_permit = False
    if holdout.get("overlaps"):
        study_hash = canonical_hash(holdout_config(settings))
        strategy_hash = canonical_hash(strategy_payload(engine_strategy))
        if holdout_permit is None:
            window = holdout.get("window") or []
            if len(window) != 2:
                raise HoldoutSealed("Could not set effective holdout window", code="HO-003")
            permit = begin_study(
                surface=holdout_surface,
                dataset_path=str(base),
                dataset_id=canonical_hash(sorted(str(path) for path in paths.values())),
                settings=settings,
                strategy=engine_strategy,
                window=(datetime.fromisoformat(window[0]), datetime.fromisoformat(window[1])),
                request_id=None,
            )
            owned_permit = True
        else:
            permit = (
                permit_from_id(holdout_permit)
                if isinstance(holdout_permit, str)
                else holdout_permit
            )
            permit = verify_permit(
                permit,
                dataset_id=canonical_hash(sorted(str(path) for path in paths.values())),
                study_hash=study_hash,
                strategy_hash=strategy_hash,
            )
        holdout["permit_id"] = permit.permit_id
        holdout["state"] = "RUNNING"
        holdout["study_id"] = permit.study_id
        holdout["expires_at"] = permit.expires_at
    elif holdout_permit is not None:
        raise HoldoutSealed(
            "holdout permission does not correspond to a window that touches it",
            code="HO-004",
            state="RUNNING",
            status_code=403,
        )

    store = Store(":memory:")
    open_positions = 0
    pending_count = 0
    minutes = timeframe_minutes(
        settings.strategy.timeframe_signal or settings.strategy.timeframe
    )
    warmup_bars = max(engine_strategy.warmup_requirements().bars.values(), default=0) + 5
    if float(settings.portfolio.max_correlation or 0.0) > 0:
        bars_per_day = max(1, 1440 // max(1, minutes))
        warmup_bars = max(warmup_bars, 91 * bars_per_day + 5)
    feed_start = (
        start - timedelta(minutes=minutes * warmup_bars) if start is not None else None
    )
    try:
        engine = PortfolioEngine(
            settings,
            store,
            feed=MultiCSVFeed(paths, start=feed_start, end=end),
            strategy=engine_strategy,
            mode="backtest",
        )
        engine.start()
        for tick in MultiCSVFeed(paths, start=feed_start, end=end).iter_ticks():
            if start is not None and tick.ts <= start:
                # Warmup bars feed the indicators only, like the live backfill.
                tick = tick.model_copy(update={"live": False})
            engine._process(tick)
        rows = list(reversed(store.list_trades(limit=1_000_000, mode="backtest")))
        equity = [point["equity"] for point in store.equity_curve(limit=1_000_000)]
        open_positions = sum(
            1 for member in engine.members.values() if member.execution.position is not None
        )
        pending_count = sum(
            1 for member in engine.members.values() if member.execution.has_pending()
        )
        rejections = engine.rejection_totals()
        portfolio = engine.portfolio_info()
    except Exception as error:
        if permit is not None:
            fail_study(
                permit.permit_id,
                f"error when running the study:{type(error).__name__}",
                code="HO-012",
            )
        raise
    finally:
        store.close()

    trades = [TradeRecord.model_validate(_trade_row(row)) for row in rows]
    metrics = compute_stats(
        trades, initial_equity=settings.risk.initial_capital, equity=equity
    )
    result = BacktestResult(
        run_id=uuid.uuid4().hex[:12],
        dataset_id=canonical_hash(sorted(str(path) for path in paths.values())),
        config_hash=config_fingerprint(settings),
        research_hash=research_fingerprint(settings),
        profile_hash=profile_fingerprint(settings),
        brakes=risk_brakes(settings),
        run_group=None,
        strategy_id=engine_strategy.id,
        strategy_version=engine_strategy.version,
        trades=trades,
        equity=equity,
        metrics=metrics,
        diagnostics={
            "symbols": coins,
            "holdout": holdout,
            "rejections": rejections,
            "open_positions": open_positions,
            "pending_orders": pending_count,
            "portfolio": portfolio,
            "marked_to_market": True,
        },
    )
    if owned_permit and not holdout_study:
        attestation = consume_study(permit.permit_id, result.model_dump(mode="json"))
        result.diagnostics["holdout"] = {**holdout, **attestation}
    return result


def _trade_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "symbol": row["symbol"],
        "side": row["side"],
        "units": row["units"],
        "entry_price": row["entry_price"],
        "exit_price": row["exit_price"],
        "stop_price": row["stop_price"],
        "target_price": row["target_price"],
        "opened_ts": row["opened_ts"],
        "closed_ts": row["closed_ts"],
        "pnl_gross": row["pnl_gross"],
        "fees": row["fees"],
        "funding": row.get("funding", 0.0),
        "pnl_net": row["pnl_net"],
        "r_multiple": row["r_multiple"],
        "exit_reason": row["exit_reason"],
        "mode": row["mode"],
        "signal_key": row["signal_key"],
        "diagnostics": json.loads(row["diagnostics"] or "{}"),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Backtest on a CSV dataset")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--config", default=None, help="profile config.json")
    parser.add_argument("--strategy", default=None, help="strategy id")
    parser.add_argument("--params", default=None, help="parameters in JSON")
    parser.add_argument(
        "--commission-per-unit",
        type=float,
        default=None,
        help="commission per unit and side (quotation currency); step on the profile",
    )
    parser.add_argument(
        "--gates",
        action="store_true",
        help="evaluates all measurable gates (includes G8/G2 with two extra runs)",
    )
    parser.add_argument(
        "--no-stress",
        action="store_true",
        help="with --gates, it does not repeat the run with duplicate costs nor does it measure G2",
    )
    parser.add_argument(
        "--seal-holdout",
        action="store_true",
        help=(
            "create data/holdout/lock.json with the dataset, profile and strategy;"
            "does not run the backtest"
        ),
    )
    parser.add_argument(
        "--protocol",
        default="holdout 2026-12-01/2027-05-31",
        help="free text left inside the holdout stamp",
    )
    parser.add_argument(
        "--split",
        default=None,
        help="ISO date (YYYY-MM-DD): what was closed before is in-sample, the rest is out-of-sample",
    )
    parser.add_argument(
        "--years",
        action="store_true",
        help="breakdown by closing calendar year (a total can hide losing years)",
    )
    parser.add_argument(
        "--annual",
        action="store_true",
        help="annual report: trades, win rate, profit factor, net and return percent per year",
    )
    parser.add_argument(
        "--max-stop-ticks",
        type=int,
        default=None,
        help=(
            "stop stop in ticks for this run; intraday profile rejects"
            "large candle signals by stop_too_wide (0 = no stop)"
        ),
    )
    parser.add_argument(
        "--min-stop-ticks",
        type=int,
        default=None,
        help=(
            "minimum stop in ticks for this run; trim the tail"
            "signals with high cost (0 = no filter)"
        ),
    )
    parser.add_argument(
        "--max-trades-per-day",
        type=int,
        default=None,
        help=(
            "daily trading limit for this run; the profile rejects"
            "the following by max_trades_reached (0 = uncapped)"
        ),
    )
    parser.add_argument(
        "--from",
        dest="date_from",
        default=None,
        help="first ISO day (YYYY-MM-DD), included; without this, from the beginning",
    )
    parser.add_argument(
        "--to",
        dest="date_to",
        default=None,
        help="ISO day (YYYY-MM-DD) cut-off, excluded; without this, until the end",
    )
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    parser.add_argument("--out", default=None, help="write that JSON to a path")
    parser.add_argument(
        "--reproducible-out",
        default=None,
        help=(
            "write a canonical JSON export with a content hash; the same dataset "
            "content and flags always produce the same bytes"
        ),
    )
    parser.add_argument(
        "--audit-candles",
        default=None,
        help=(
            "CSV of 1m sails to check that each fill falls within its"
            "candle; use it with a 1m run so the timestamp matches"
        ),
    )
    return parser


def apply_cli_overrides(settings: Settings, args: argparse.Namespace) -> None:
    """Applies the flags that step on the profile; None leaves the profile as is."""
    if args.strategy:
        settings.strategy.id = args.strategy
    if args.params:
        settings.strategy.params = json.loads(args.params)
    if args.commission_per_unit is not None:
        settings.execution.commission_per_unit_side = args.commission_per_unit
    if args.max_stop_ticks is not None:
        settings.risk.max_stop_ticks = args.max_stop_ticks
    if args.max_trades_per_day is not None:
        settings.risk.max_trades_per_day = args.max_trades_per_day
    if args.min_stop_ticks is not None:
        settings.risk.min_stop_ticks = args.min_stop_ticks


def main() -> None:
    """Run a strategy on a CSV with the real engine, from the terminal.

    It is the same `run_backtest` that the Laboratory uses: if the result here and
    The one about the UI differs, it is a bug, not two engines."""
    from .config import load_settings
    from .gates import evaluate_gates
    from .stats import aggregate

    parser = build_parser()
    args = parser.parse_args()

    settings = load_settings(args.config).model_copy(deep=True)
    apply_cli_overrides(settings, args)

    start = _iso_day(args.date_from) if args.date_from else None
    end = _iso_day(args.date_to) if args.date_to else None
    if args.seal_holdout:
        strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
        try:
            seal = seal_run(args.dataset, settings, strategy, protocol=args.protocol)
        except (OSError, ValueError, RuntimeError) as error:
            parser.exit(2, f"holdout: {error}\n")
        print(f"holdout sealed: {seal['sealed_ts']} · {seal['seal_sha256'][:16]}")
        return
    try:
        # The CLI opens the study and closes it when writing the report. So the
        # extra G8/G2 runs do not count as separate readings.
        result = run_backtest(
            settings,
            args.dataset,
            start=start,
            end=end,
            holdout_study=True,
            holdout_surface="cli",
        )
    except HoldoutSealed as error:
        parser.exit(2, f"holdout: {error}\n")
    holdout_permit = (result.diagnostics.get("holdout") or {}).get("permit_id")
    primary = settings.instruments.primary
    timezone_name = settings.instruments.template_for(primary).timezone

    fill_audit = None
    if args.audit_candles:
        from .fill_audit import audit_fills, load_candles, needed_candles

        candles = load_candles(args.audit_candles, needed_candles(result.trades))
        fill_audit = audit_fills(
            result.trades,
            candles,
            tick_size=settings.instruments.by_symbol(primary).tick_size,
            tolerance_ticks=float(settings.execution.max_slippage_ticks),
        )
        print(
            "fills     {checked}/{fills} comprobados · imposibles {impossible} · "
            "trades fuera {removed} · PF {before:.3f} -> {after:.3f} ({drop:+.3f})".format(
                checked=fill_audit["checked_fills"],
                fills=fill_audit["fills"],
                impossible=fill_audit["impossible_fills"],
                removed=fill_audit["trades_removed"],
                before=fill_audit["pf_before"],
                after=fill_audit["pf_after"],
                drop=fill_audit["pf_drop"],
            )
        )
    stats = aggregate(
        result.trades, settings.risk.initial_capital, timezone_name=timezone_name
    )
    closed = stats["closed"]
    print(f"dataset   {args.dataset}")
    if start or end:
        print(
            "ventana   {} -> {}".format(
                start.date() if start else "start", end.date() if end else "fin"
            )
        )
    print(f"strategy{result.strategy_id} v{result.strategy_version}")
    print(f"hash      {result.dataset_id[:16]}  config {result.config_hash}")
    print(
        "ops {trades} · win rate {win:.0%} · PF {pf:.2f} · expectancy {exp:+.2f} R "
        "(80% CI {ci:+.2f}) · P&L {pnl:+.0f} (gross {gross:+.0f}) · DD {dd:.0f} · "
        "fees {fees:.0f}".format(
            trades=closed.get("trades", 0),
            win=closed.get("win_rate", 0.0),
            pf=closed.get("profit_factor", 0.0),
            exp=closed.get("expectancy_r", 0.0),
            ci=closed.get("expectancy_ci80_low", 0.0),
            pnl=closed.get("pnl_net", 0.0),
            gross=closed.get("pnl_gross", 0.0),
            dd=closed.get("max_drawdown", 0.0),
            fees=closed.get("fees", 0.0),
        )
    )
    if args.years:
        _print_years(result.trades)

    report = None
    if args.gates:
        from .stress import measure_gates

        # The CLI measures the same thing as the API: G8 and G2 are not estimated from a single
        # run. `--no-stress` records that they stay unmeasured.
        try:
            measured = (
                {}
                if args.no_stress
                else measure_gates(
                    settings,
                    args.dataset,
                    start=start,
                    end=end,
                    holdout_permit=holdout_permit,
                )
            )
        except HoldoutSealed as error:
            parser.exit(2, f"holdout: {error}\n")
        report = evaluate_gates(
            stats,
            initial_capital=settings.risk.initial_capital,
            measured=measured,
        )
        print(f"verdict {report.verdict} · fail {', '.join(report.failed) or '—'}")
        if report.not_measured:
            print(f"not measured  {', '.join(report.not_measured)}")
        for outcome in report.outcomes:
            if outcome.status == "fail":
                print(f"  {outcome.id}: {outcome.detail}")

    try:
        _report_run(args, settings, result, stats, report, fill_audit)
    except HoldoutSealed as error:
        parser.exit(2, f"holdout: {error}\n")


def _iso_day(value: str) -> datetime:
    """CLI ISO date; without zone UTC is assumed, like the rest of the engine."""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _print_years(trades) -> None:
    """One year per line, with gross and fees: the aggregate total can hide that
    A single year carries the result and the others lose."""
    from .stats import compute_stats

    years: dict[int, list[Any]] = {}
    for trade in trades:
        years.setdefault(trade.closed_ts.year, []).append(trade)
    print("year ops PF 80% CI R net gross fees")
    for year in sorted(years):
        stats = compute_stats(years[year])
        print(
            f"{year}  {stats['trades']:>5}  {stats['profit_factor']:.3f}  "
            f"{stats['expectancy_ci80_low']:+.3f}  {stats['pnl_net']:+9.2f}  "
            f"{stats['pnl_gross']:+9.2f}  {stats['fees']:8.2f}"
        )


def partition_by_split(trades, cut):
    """Part by closing date: before the cut is in-sample, the rest OOS."""
    inside = [trade for trade in trades if trade.closed_ts < cut]
    outside = [trade for trade in trades if trade.closed_ts >= cut]
    return inside, outside


def _report_run(
    args,
    settings,
    result,
    stats,
    report,
    fill_audit: dict[str, object] | None = None,
) -> None:
    """What it takes to judge a run: rejections, real cost and IS/OOS.

    Without this, a run with a stop that rejects 180 of 181 signals is read as
    "the bot gives a trade" and the number of trades explains nothing."""
    from .gates import evaluate_gates
    from .stats import aggregate

    closed = stats["closed"]
    annual = None
    if getattr(args, "annual", False):
        from .annual import annual_report, format_annual

        annual = annual_report(
            result.trades, settings.risk.initial_capital, equity=result.equity
        )
        print(format_annual(annual))
    budget = settings.risk.initial_capital * settings.risk.risk_per_trade_pct / 100
    execution = execution_model(settings)
    cut = None
    inside: list[TradeRecord] = []
    outside: list[TradeRecord] = []
    if args.split:
        cut = datetime.fromisoformat(args.split)
        if cut.tzinfo is None:
            cut = cut.replace(tzinfo=timezone.utc)
        inside, outside = partition_by_split(result.trades, cut)
    # The gate measures PF and out-of-sample operations: the cost has to
    # be measured on the same sample, not on the total that mixes IS and OOS.
    cost_trades = outside if args.split else result.trades
    cost = cost_metrics(
        cost_trades,
        execution,
        budget=budget,
        max_units=settings.risk.max_units_per_trade,
    )
    cost_r = cost["cost_per_trade_r"]
    cost_r_simple = cost["cost_per_trade_r_simple"]
    cost_r_nominal = cost["cost_per_trade_r_nominal"]

    rejections = result.diagnostics.get("rejections") or {}
    if rejections:
        detail = ", ".join(f"{code} {count}" for code, count in sorted(rejections.items()))
        print(f"rechazos  {sum(rejections.values())} · {detail}")
        blockers = sum(
            count for code, count in rejections.items()
            if code in {"stop_too_wide", "stop_too_tight", "max_drawdown_reached"}
        )
        if blockers:
            print(
                "notice: profile blocked"
                f"{blockers}signals before trading; repeat with --max-stop-ticks 0"
                "to measure without the profile stop"
            )
    if cost_r is not None:
        scope = "out of sample" if args.split else "the whole run"
        print(
            f"cost      {cost_r:.3f} weighted R (total fees / total risk, {scope})"
        )
        if cost_r_simple is not None:
            print(
                f"  simple  {cost_r_simple:.3f}R (mean per operation; distribution)"
            )
        if cost_r_nominal is not None:
            print(
                f"  nominal {cost_r_nominal:.3f} R "
                f"(fees / ops / presupuesto {budget:.2f})"
            )

    payload = {
        "dataset": str(args.dataset),
        "window": {"from": args.date_from, "to": args.date_to},
        "dataset_id": result.dataset_id,
        "config_hash": result.config_hash,
        "research_hash": result.research_hash,
        "profile_hash": result.profile_hash,
        "brakes": result.brakes,
        "strategy": {"id": result.strategy_id, "version": result.strategy_version},
        "diagnostics": result.diagnostics,
        "metrics": closed,
        "annual": annual,
        "fill_audit": fill_audit,
        "execution": execution,
        "risk_budget": budget,
        "cost_per_trade_r": cost_r,
        "cost_per_trade_r_weighted": cost["cost_per_trade_r_weighted"],
        "cost_per_trade_r_simple": cost_r_simple,
        "cost_per_trade_r_median": cost["cost_per_trade_r_median"],
        "cost_per_trade_r_p90": cost["cost_per_trade_r_p90"],
        "cost_per_trade_r_p99": cost["cost_per_trade_r_p99"],
        "cost_above_1r": cost["cost_above_1r"],
        "cost_above_1r_rate": cost["cost_above_1r_rate"],
        "cost_min": cost["cost_min"],
        "cost_max": cost["cost_max"],
        "cost_per_trade_r_nominal": cost_r_nominal,
        "cost_method": "real_risk" if cost_r is not None else None,
        "cost_metric": "weighted" if cost_r is not None else None,
        "cost_scope": "out_of_sample" if args.split else "all",
        "cost_trades": cost["trades"],
        "avg_risk_per_trade": cost["avg_risk_per_trade"],
        "avg_stop_ticks": cost["avg_stop_ticks"],
        "risk_budget_utilization": cost["risk_budget_utilization"],
        "trades_at_cap": cost["trades_at_cap"],
        "trades_at_units_cap": cost["trades_at_units_cap"],
        "trades_blocked_by_daily_cap": daily_cap_rejections(
            result.diagnostics.get("rejections")
        ),
        "cap_rate": cost["cap_rate"],
        # The CLI JSON carries the entire report, not just the verdict: without
        # In outcomes, it is not possible to audit what was measured and what was left open.
        "gates": report.model_dump(mode="json") if report else None,
    }

    if args.split:
        zone = settings.instruments.template_for(settings.instruments.primary).timezone
        blocks = {}
        for name, subset in (("in_sample", inside), ("out_of_sample", outside)):
            subset_stats = aggregate(
                subset, settings.risk.initial_capital, timezone_name=zone
            )
            block = dict(subset_stats["closed"])
            if name == "out_of_sample" and args.gates and subset:
                oos_report = evaluate_gates(
                    subset_stats, initial_capital=settings.risk.initial_capital
                )
                block["verdict"] = oos_report.verdict
                block["failed"] = oos_report.failed
            blocks[name] = block
            print(
                f"{name:<14} {block['trades']:>4} ops · PF {block['profit_factor']:.3f}"
                f" · expectancy {block['expectancy_r']:+.2f} R"
                f" · P&L {block['pnl_net']:+.0f}"
                + (f" · {block['verdict']}" if "verdict" in block else "")
            )
        if blocks["in_sample"]["trades"] and blocks["out_of_sample"]["trades"]:
            base = blocks["in_sample"]["profit_factor"]
            ratio = blocks["out_of_sample"]["profit_factor"] / base if base else 0.0
            print(f"PF degradation out/in{ratio:.2f}×")
        payload["split"] = {"at": cut.isoformat(), **blocks}

    permit_id = (result.diagnostics.get("holdout") or {}).get("permit_id")
    if permit_id:
        from .holdout import consume_study

        # The evidence is hashed before the attestation block is added; he
        # block is what promotion verifies against the ledger.
        attestation = consume_study(permit_id, payload)
        payload["holdout"] = attestation
        payload["diagnostics"]["holdout"] = {
            **(result.diagnostics.get("holdout") or {}),
            **attestation,
        }

    document = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
    if args.json:
        print(document)
    if args.out:
        Path(args.out).write_text(document, encoding="utf-8")
    if getattr(args, "reproducible_out", None):
        Path(args.reproducible_out).write_text(
            canonical_backtest_export(payload, args.dataset), encoding="utf-8"
        )


def canonical_backtest_export(payload: dict[str, Any], dataset_path: str | Path) -> str:
    """Canonical export for sharing or diffing a run.

    The dataset path is reduced to its file name: the dataset_id already hashes
    the content, so moving the CSV must not change the export. The hash covers
    the canonical body before export_sha256 is added, so a reader can verify it
    by loading the JSON, removing export_sha256 and dumping again with sorted
    keys and compact separators.
    """
    body = dict(payload)
    # The dataset path is machine-specific; dataset_id hashes the content.
    body.pop("dataset", None)
    canonical = json.dumps(
        body,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    body["export_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return json.dumps(
        body, ensure_ascii=False, sort_keys=True, indent=2, default=str
    ) + "\n"


def fingerprint(result: BacktestResult) -> str:
    payload = {
        "dataset": result.dataset_id,
        "strategy": (result.strategy_id, result.strategy_version),
        "trades": [trade.model_dump(mode="json") for trade in result.trades],
        "equity": result.equity,
        "metrics": result.metrics,
    }
    return hashlib.sha256(repr(sorted(payload.items())).encode()).hexdigest()


if __name__ == "__main__":
    main()
