"""Honest out-of-sample walk-forward validation with real fees and funding.

The paper strategy was chosen on the 2020-2026 candles, so a backtest over that
same window is in-sample and cannot say whether the rules still work on data
nobody looked at. This module separates the two:

* Baseline: the 0.38.0 shipped profile, frozen in
  `config/walk-forward-baseline.json` so a rerun stays reproducible after an
  accepted idea changes `profiles/okx/config.json`.
* Train window: 2020-01-01 to 2024-01-01. Every idea's small grid is measured
  here only; the value with the best train profit factor (net as tie-break) is
  frozen.
* Test window: 2024-01-01 to 2026-12-01. The frozen value runs once on the
  real portfolio engine and is judged only on the trades it closes. The test
  window is never used to pick a value.
* An idea is accepted only when the out-of-sample window has at least 40
  trades, a profit factor of at least 1.335 (the paper gate bar), a positive
  net and a profit factor above the shipped baseline. Anything else is
  rejected and written down with the reason.

Costs are the shipped profile costs: 5 bps taker per side, one tick of
slippage, next-open fills and the real funding CSVs for BTC, ETH, SOL and XRP.

The unseen-coin holdout runs the shipped profile and the frozen baseline on
the 9 other OKX 4h coins (ADA, AVAX, BNB, DOGE, DOT, ETC, LINK, LTC, NEAR),
which the 0.39.0 ideas never used, over the same test window split into yearly
folds. The same frozen rule judges the shipped profile once.

Run it with ``python -m server.oos run`` or ``python -m server.oos holdout``.
Results are cached per window under ``.build/walk_forward`` (and
``.build/walk_forward_holdout``) so a rerun or a resumed run is fast, and the
summaries are written to ``config/walk-forward.json`` and
``config/walk-forward-holdout.json``.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .paper_goal import TARGET_PF, TARGET_TRADES

ROOT = Path(__file__).resolve().parents[1]
RESULT_RELATIVE = Path("config") / "walk-forward.json"
CACHE_RELATIVE = Path(".build") / "walk_forward"
DEFAULT_PROFILE = Path("config") / "walk-forward-baseline.json"
SHIPPED_PROFILE = Path("profiles") / "okx" / "config.json"
HOLDOUT_COINS = ("ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR")
HOLDOUT_RESULT_RELATIVE = Path("config") / "walk-forward-holdout.json"
HOLDOUT_CACHE_RELATIVE = Path(".build") / "walk_forward_holdout"
HOLDOUT_FUNDING_DIR = Path("data") / "funding"
HOLDOUT_FUNDING_SUFFIX = "USDT_funding_binance.csv"

TRAIN_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
TRAIN_END = datetime(2024, 1, 1, tzinfo=timezone.utc)
TEST_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
TEST_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
INITIAL = 25_000.0
FOLDS = (
    ("2024", datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2025, 1, 1, tzinfo=timezone.utc)),
    ("2025", datetime(2025, 1, 1, tzinfo=timezone.utc), datetime(2026, 1, 1, tzinfo=timezone.utc)),
    ("2026", datetime(2026, 1, 1, tzinfo=timezone.utc), TEST_END),
)

ACCEPT_MIN_PF = float(TARGET_PF)
ACCEPT_MIN_TRADES = int(TARGET_TRADES)

BASELINE: dict[str, Any] = {
    "id": "baseline",
    "title": "Shipped paper profile, no change",
    "why": "The rules as shipped: channel_trend 4h on 5 coins with the shipped risk, portfolio and costs.",
    "grid": [{}],
}

IDEAS: list[dict[str, Any]] = [
    {
        "id": "regime_filter",
        "title": "Regime filter: ADX + Bollinger width + ATR band + MA separation",
        "why": (
            "Only trade breakouts when the market is trending and moving: ADX strength, "
            "Bollinger bandwidth above a floor, ATR inside a band, the trend filter sloping "
            "the same way and the fast SMA separated from the slow SMA in the trade direction."
        ),
        "grid": [
            {
                "strategy": {
                    "bbw_mode": "above",
                    "bbw_min": 3.0,
                    "atr_pct_min": 0.5,
                    "filter_slope_bars": 10,
                    "ma_sep_fast": 50,
                    "ma_sep_min": 0.5,
                }
            },
            {
                "strategy": {
                    "bbw_mode": "above",
                    "bbw_min": 5.0,
                    "atr_pct_min": 0.8,
                    "filter_slope_bars": 20,
                    "ma_sep_fast": 50,
                    "ma_sep_min": 1.5,
                }
            },
        ],
    },
    {
        "id": "atr_sizing",
        "title": "ATR-based position sizing: volatility target at 30% or 60%",
        "why": (
            "The shipped profile already sizes by a volatility target (portfolio.vol_target "
            "0.48, which sets risk.sizing to vol_target): the risk budget is equity x risk% "
            "x target volatility / realized volatility (clamped). This tests a calmer 30% "
            "target and a hotter 60% target against the shipped 48%."
        ),
        "grid": [
            {"portfolio": {"vol_target": 0.30}},
            {"portfolio": {"vol_target": 0.60}},
        ],
    },
    {
        "id": "circuit_breakers",
        "title": "Circuit breakers: consecutive-loss pause and tighter daily loss gate",
        "why": (
            "Pause after 2 or 3 losses in a row (240 or 480 minutes) and cut the daily loss "
            "gate from 2% to 1%; the soft brakes and the drawdown halt stay on."
        ),
        "grid": [
            {
                "risk": {
                    "no_trade_after_consecutive_losses": 2,
                    "loss_streak_cooldown_min": 240,
                    "max_daily_loss_pct": 1.0,
                }
            },
            {
                "risk": {
                    "no_trade_after_consecutive_losses": 3,
                    "loss_streak_cooldown_min": 480,
                    "max_daily_loss_pct": 1.0,
                }
            },
        ],
    },
    {
        "id": "fee_edge",
        "title": "Fee-aware minimum edge: round-trip cost at most 4% or 2% of R",
        "why": (
            "The shipped profile allows a round-trip cost up to 0.25 R; this asks the risk at "
            "the stop to be at least 25x or 50x the round-trip fee (max_cost_r 0.04 / 0.02), "
            "so trades on quiet coins where fees eat the edge are skipped."
        ),
        "grid": [
            {"risk": {"max_cost_r": 0.04}},
            {"risk": {"max_cost_r": 0.02}},
        ],
    },
    {
        "id": "triple_barrier",
        "title": "Triple barrier: stop + trailing target + time limit",
        "why": (
            "Close a trade at market after 42 or 84 bars (7 or 14 days) when neither the stop "
            "nor the trailing stop has closed it, so a dead trade does not hold a slot."
        ),
        "grid": [
            {"risk": {"max_hold_bars": 42}},
            {"risk": {"max_hold_bars": 84}},
        ],
    },
    {
        "id": "combined",
        "title": "Combined: the accepted ideas together in the shipped profile",
        "why": (
            "The ideas that passed out of sample on their own (the regime filter, the 30% "
            "volatility target and the circuit breakers) together in one profile, measured "
            "once on the same train and test windows with the same rule before it ships."
        ),
        "grid": [
            {
                "strategy": {
                    "bbw_mode": "above",
                    "bbw_min": 3.0,
                    "atr_pct_min": 0.5,
                    "filter_slope_bars": 10,
                    "ma_sep_fast": 50,
                    "ma_sep_min": 0.5,
                },
                "portfolio": {"vol_target": 0.30},
                "risk": {
                    "no_trade_after_consecutive_losses": 2,
                    "loss_streak_cooldown_min": 240,
                    "max_daily_loss_pct": 1.0,
                },
            }
        ],
    },
]

RULE: dict[str, Any] = {
    "train": {"start": TRAIN_START.date().isoformat(), "end": TRAIN_END.date().isoformat()},
    "test": {"start": TEST_START.date().isoformat(), "end": TEST_END.date().isoformat()},
    "accept_min_trades": ACCEPT_MIN_TRADES,
    "accept_min_pf": ACCEPT_MIN_PF,
    "must_beat_baseline": True,
    "must_be_positive_net": True,
    "choose_on": "best train profit factor, net as tie-break",
}

HOLDOUT_START = TEST_START
HOLDOUT_END = TEST_END
HOLDOUT_FOLDS = FOLDS
HOLDOUT_NOTES = (
    "The 9 coins were not used by the 0.39.0 walk-forward ideas (BTC, ETH, FIL, SOL, XRP), so they are an unseen-coin holdout for those rules.",
    "The 9 coins were part of the older 28-coin research for the base strategy, so they are not unseen for the base strategy parameters.",
    "Real Binance funding CSVs cover the 9 coins (listing month to 2026-11-30); a coin without a file would pay no funding. Fees stay the shipped 5 bps taker, 1 tick slippage and half spread.",
    "The per-coin breakdown is diagnostic only: no choice uses it and nothing is selected from it.",
    "The sealed holdout from 2026-12-01 stays closed: the window ends at 2026-12-01 00:00 exclusive.",
    "Each fold is its own portfolio window with fresh 25,000 equity so one fold fits the runner time limit; the total sums the folds and keeps the worst fold drawdown.",
)
HOLDOUT_RULE: dict[str, Any] = {
    "window": {"start": HOLDOUT_START.date().isoformat(), "end": HOLDOUT_END.date().isoformat()},
    "folds": [label for label, _, _ in HOLDOUT_FOLDS],
    "accept_min_trades": ACCEPT_MIN_TRADES,
    "accept_min_pf": ACCEPT_MIN_PF,
    "must_beat_baseline": True,
    "must_be_positive_net": True,
    "judge": "same frozen rule as the 5-coin walk-forward: at least 40 trades, PF at least 1.335, positive net and PF above the frozen baseline; the shipped profile is judged once on unseen coins",
}

Progress = Callable[[str, str], None] | None


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _round(value: Any, digits: int = 2) -> float | None:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, digits)


def _data_dir(folder: Path | None = None) -> Path:
    if folder is not None:
        return Path(folder)
    from .paper_replay import replay_data_dir

    return replay_data_dir()


def _result_path(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / RESULT_RELATIVE


def _cache_dir(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / CACHE_RELATIVE


def _holdout_result_path(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / HOLDOUT_RESULT_RELATIVE


def _holdout_cache_dir(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / HOLDOUT_CACHE_RELATIVE


def load_profile(profile_path: Path | None = None) -> dict[str, Any]:
    """The shipped paper profile as a plain dict."""
    path = Path(profile_path) if profile_path is not None else ROOT / DEFAULT_PROFILE
    return json.loads(path.read_text(encoding="utf-8"))


def build_settings(base_cfg: dict[str, Any], overrides: dict[str, Any] | None = None):
    """Apply one candidate's overrides to the shipped profile and validate it."""
    from .config import Settings

    cfg = copy.deepcopy(base_cfg)
    overrides = overrides or {}
    if overrides.get("strategy"):
        cfg["strategy"]["params"] = {
            **(cfg.get("strategy", {}).get("params") or {}),
            **overrides["strategy"],
        }
    for section in ("risk", "portfolio", "execution"):
        if overrides.get(section):
            cfg[section] = {**(cfg.get(section) or {}), **overrides[section]}
    return Settings.model_validate(cfg)


def window_key(
    label: str,
    overrides: dict[str, Any],
    start: datetime,
    end: datetime,
    extra: Any = None,
) -> str:
    payload: dict[str, Any] = {
        "label": label,
        "overrides": overrides,
        "start": start.isoformat(),
        "end": end.isoformat(),
    }
    if extra is not None:
        payload["extra"] = extra
    raw = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def metrics_from_rows(
    rows: list[dict[str, Any]],
    *,
    max_drawdown: float | None = None,
) -> dict[str, Any]:
    """Profit factor, win rate, net, fees, funding and drawdown from closed trades."""
    pnls = [float(row.get("pnl_net") or 0.0) for row in rows]
    wins = [value for value in pnls if value > 0]
    losses = [-value for value in pnls if value < 0]
    gross_profit = sum(wins)
    gross_loss = sum(losses)
    net = sum(pnls)
    curve = 0.0
    peak = 0.0
    closed_dd = 0.0
    for value in pnls:
        curve += value
        peak = max(peak, curve)
        closed_dd = max(closed_dd, peak - curve)
    fees = sum(float(row.get("fees") or 0.0) for row in rows)
    funding = sum(float(row.get("funding") or 0.0) for row in rows)
    out: dict[str, Any] = {
        "trades": len(pnls),
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / len(pnls), 4) if pnls else None,
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": round(gross_profit / gross_loss, 3) if gross_loss > 0 else None,
        "net": round(net, 2),
        "fees": round(fees, 2),
        "funding": round(funding, 2),
        "closed_max_drawdown": round(closed_dd, 2),
        "return_pct": round(net / INITIAL * 100.0, 2),
    }
    if max_drawdown is not None:
        out["max_drawdown"] = round(float(max_drawdown), 2)
        out["max_drawdown_pct"] = round(float(max_drawdown) / INITIAL * 100.0, 2)
    else:
        out["max_drawdown"] = round(closed_dd, 2)
        out["max_drawdown_pct"] = round(closed_dd / INITIAL * 100.0, 2)
    return out


def fold_metrics(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The out-of-sample rows split by test year (the folds of the test window)."""
    table: list[dict[str, Any]] = []
    for label, start, end in FOLDS:
        window: list[dict[str, Any]] = []
        for row in rows:
            stamp = datetime.fromisoformat(str(row["closed_ts"]).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            if start <= stamp < end:
                window.append(row)
        block = metrics_from_rows(window)
        table.append(
            {
                "fold": label,
                "from": start.date().isoformat(),
                "to": end.date().isoformat(),
                "trades": block["trades"],
                "wins": block["wins"],
                "losses": block["losses"],
                "win_rate": block["win_rate"],
                "profit_factor": block["profit_factor"],
                "net": block["net"],
                "fees": block["fees"],
                "funding": block["funding"],
                "closed_max_drawdown": block["closed_max_drawdown"],
                "positive": block["net"] > 0,
            }
        )
    return table


def engine_window(settings: Any, start: datetime, end: datetime, folder: Path | None = None) -> Any:
    """Run the real portfolio engine on one window. Tests replace this."""
    from .backtest import run_portfolio_backtest
    from .portfolio_engine import portfolio_symbols

    return run_portfolio_backtest(
        settings,
        _data_dir(folder),
        portfolio_symbols(settings),
        start=start,
        end=end,
    )


def rows_from_result(result: Any) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for trade in result.trades:
        closed = trade.closed_ts
        if closed.tzinfo is None:
            closed = closed.replace(tzinfo=timezone.utc)
        rows.append(
            {
                "symbol": str(trade.symbol),
                "side": str(trade.side),
                "closed_ts": closed.astimezone(timezone.utc).isoformat(),
                "pnl_net": float(trade.pnl_net or 0.0),
                "fees": float(getattr(trade, "fees", 0.0) or 0.0),
                "funding": float(getattr(trade, "funding", 0.0) or 0.0),
                "r_multiple": _round(getattr(trade, "r_multiple", None), 4),
            }
        )
    return rows


def run_window(
    label: str,
    overrides: dict[str, Any],
    settings: Any,
    start: datetime,
    end: datetime,
    *,
    folder: Path | None = None,
    cache_dir: Path | None = None,
    use_cache: bool = True,
    progress: Progress = None,
    extra: Any = None,
) -> dict[str, Any]:
    """One engine window, cached on disk by label, overrides, dates and extra key."""
    cache_file = None
    if cache_dir is not None:
        cache_file = Path(cache_dir) / f"{window_key(label, overrides, start, end, extra)}.json"
        if use_cache and cache_file.is_file():
            try:
                cached = json.loads(cache_file.read_text(encoding="utf-8"))
                if isinstance(cached, dict) and "metrics" in cached and "rows" in cached:
                    if progress is not None:
                        progress("cached", f"{label} {start.date()}..{end.date()}")
                    cached["cached"] = True
                    return cached
            except (OSError, ValueError):
                pass
    started = time.time()
    if progress is not None:
        progress("run", f"{label} {start.date()}..{end.date()}")
    result = engine_window(settings, start, end, folder)
    metrics = result.metrics if isinstance(result.metrics, dict) else {}
    rows = rows_from_result(result)
    block = {
        "label": label,
        "overrides": overrides,
        "window": {"start": start.date().isoformat(), "end": end.date().isoformat()},
        "metrics": metrics_from_rows(rows, max_drawdown=metrics.get("max_drawdown")),
        "rows": rows,
        "elapsed_s": round(time.time() - started, 1),
        "cached": False,
    }
    if cache_file is not None:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_name(cache_file.name + ".tmp")
            tmp.write_text(json.dumps(block), encoding="utf-8")
            tmp.replace(cache_file)
        except OSError:
            pass
    return block


def choose_on_train(grid_results: list[dict[str, Any]]) -> dict[str, Any]:
    """The grid value with the best train profit factor; net breaks a tie."""
    best = grid_results[0]
    for item in grid_results[1:]:
        pf = item["metrics"].get("profit_factor")
        best_pf = best["metrics"].get("profit_factor")
        score = (pf if pf is not None else float("-inf"), float(item["metrics"].get("net") or 0.0))
        best_score = (
            best_pf if best_pf is not None else float("-inf"),
            float(best["metrics"].get("net") or 0.0),
        )
        if score > best_score:
            best = item
    return best


def judge_idea(oos: dict[str, Any], baseline_oos: dict[str, Any]) -> tuple[bool, str]:
    """Pre-registered acceptance rule: 40 trades, PF at least 1.335, positive net, beats baseline."""
    reasons: list[str] = []
    trades = int(oos.get("trades") or 0)
    pf = oos.get("profit_factor")
    net = float(oos.get("net") or 0.0)
    base_pf = baseline_oos.get("profit_factor")
    if trades < ACCEPT_MIN_TRADES:
        reasons.append(f"out-of-sample trades {trades} below {ACCEPT_MIN_TRADES}")
    if pf is None or float(pf) < ACCEPT_MIN_PF:
        reasons.append(f"out-of-sample profit factor {pf} below {ACCEPT_MIN_PF}")
    if net <= 0:
        reasons.append(f"out-of-sample net {net:.2f} is not positive")
    if base_pf is not None and (pf is None or float(pf) <= float(base_pf)):
        reasons.append(f"out-of-sample profit factor {pf} not above the baseline {base_pf}")
    if reasons:
        return False, "; ".join(reasons)
    return (
        True,
        f"out-of-sample profit factor {pf} above {ACCEPT_MIN_PF} and above the baseline {base_pf}, {trades} trades, net {net:.2f}",
    )


def contract_specs(folder: Path | None = None) -> dict[str, Any]:
    """Contract specs (ct_val, tick size) for the coins, read from the data folder."""
    path = Path(_data_dir(folder)) / "contract_specs.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    instruments = raw.get("instruments") if isinstance(raw, dict) else None
    return instruments if isinstance(instruments, dict) else {}


def coin_item(
    symbol: str,
    *,
    primary: bool = False,
    specs: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One instrument entry for a coin, using the real OKX contract specs when present."""
    row = (specs or {}).get(symbol) or {}
    try:
        contract_size = float(row.get("ct_val") or 1.0)
        tick_size = float(row.get("tick_sz") or 0.01)
    except (TypeError, ValueError):
        contract_size, tick_size = 1.0, 0.01
    if contract_size <= 0:
        contract_size = 1.0
    if tick_size <= 0:
        tick_size = 0.01
    decimals = 6 if tick_size < 0.001 else 4 if tick_size < 0.01 else 2 if tick_size < 1 else 1
    return {
        "symbol": symbol,
        "role": "primary" if primary else "context",
        "venue_symbol": str(row.get("inst_id") or f"{symbol}-USDT-SWAP"),
        "enabled": True,
        "tick_size": tick_size,
        "tick_value": tick_size * contract_size,
        "lot_size": 1,
        "min_notional": None,
        "contract_size": contract_size,
        "point_value": None,
        "reference_price": None,
        "currency": "USDT",
        "decimals": decimals,
        "session_template": "CRYPTO24",
    }


def holdout_funding_files(
    symbols: tuple[str, ...] | list[str] = HOLDOUT_COINS,
    root: Path | None = None,
) -> dict[str, str]:
    """The Binance funding CSV of each unseen coin that exists in the repo."""
    base = Path(root) if root is not None else ROOT
    files: dict[str, str] = {}
    for symbol in symbols:
        relative = (HOLDOUT_FUNDING_DIR / f"{symbol}{HOLDOUT_FUNDING_SUFFIX}").as_posix()
        if (base / relative).is_file():
            files[str(symbol)] = relative
    return files


def holdout_settings(
    base_cfg: dict[str, Any],
    symbols: tuple[str, ...] | list[str] = HOLDOUT_COINS,
    specs: dict[str, Any] | None = None,
    funding: dict[str, str] | None = None,
):
    """A profile on the unseen coins with the same strategy, risk and costs.

    ``funding`` maps a coin to its funding CSV; when it is None the files that
    exist under ``data/funding`` are used. A coin without a file pays no funding.
    """
    from .config import Settings

    coins = [str(symbol) for symbol in symbols]
    if not coins:
        raise ValueError("holdout needs at least one coin")
    cfg = copy.deepcopy(base_cfg)
    portfolio = cfg.setdefault("portfolio", {})
    portfolio["symbols"] = coins
    portfolio["selection"] = "fixed"
    portfolio["core_symbols"] = []
    instruments = cfg.setdefault("instruments", {})
    instruments["primary"] = coins[0]
    instruments["items"] = [
        coin_item(coin, primary=(coin == coins[0]), specs=specs) for coin in coins
    ]
    mapping = holdout_funding_files(coins) if funding is None else funding
    files = {
        str(symbol): str(path)
        for symbol, path in (mapping or {}).items()
        if str(symbol) in coins and path
    }
    execution = cfg.setdefault("execution", {})
    if files:
        execution["funding"] = "csv"
        execution["funding_files"] = files
        execution["funding_csv"] = next(iter(files.values()))
        execution["funding_instrument"] = next(iter(files))
    else:
        execution["funding"] = "none"
        execution["funding_files"] = {}
        execution["funding_csv"] = None
        execution["funding_instrument"] = None
    return Settings.model_validate(cfg)


def coin_breakdown(
    rows: list[dict[str, Any]],
    symbols: tuple[str, ...] | list[str] = HOLDOUT_COINS,
) -> list[dict[str, Any]]:
    """Per-coin metrics of one holdout block. Diagnostic only: no choice uses it."""
    table: list[dict[str, Any]] = []
    for symbol in symbols:
        subset = [row for row in rows if str(row.get("symbol")) == str(symbol)]
        block = metrics_from_rows(subset)
        table.append(
            {
                "symbol": str(symbol),
                "trades": block["trades"],
                "wins": block["wins"],
                "losses": block["losses"],
                "win_rate": block["win_rate"],
                "profit_factor": block["profit_factor"],
                "net": block["net"],
                "fees": block["fees"],
                "funding": block["funding"],
                "closed_max_drawdown": block["closed_max_drawdown"],
            }
        )
    return table


def _holdout_fold_block(
    label: str,
    start: datetime,
    end: datetime,
    block: dict[str, Any],
) -> dict[str, Any]:
    metrics = block.get("metrics") or {}
    return {
        "fold": label,
        "from": start.date().isoformat(),
        "to": end.date().isoformat(),
        "trades": metrics.get("trades"),
        "wins": metrics.get("wins"),
        "losses": metrics.get("losses"),
        "win_rate": metrics.get("win_rate"),
        "profit_factor": metrics.get("profit_factor"),
        "net": metrics.get("net"),
        "fees": metrics.get("fees"),
        "funding": metrics.get("funding"),
        "max_drawdown": metrics.get("max_drawdown"),
        "max_drawdown_pct": metrics.get("max_drawdown_pct"),
        "closed_max_drawdown": metrics.get("closed_max_drawdown"),
        "positive": float(metrics.get("net") or 0.0) > 0,
    }


def combine_holdout_blocks(blocks: list[dict[str, Any]]) -> dict[str, Any]:
    """Sum the fold trades and keep the worst fold drawdown (folds are separate runs)."""
    rows = [row for block in blocks for row in block.get("rows") or []]
    worst = max(
        (float((block.get("metrics") or {}).get("max_drawdown") or 0.0) for block in blocks),
        default=0.0,
    )
    closed = max(
        (float((block.get("metrics") or {}).get("closed_max_drawdown") or 0.0) for block in blocks),
        default=0.0,
    )
    combined = metrics_from_rows(rows, max_drawdown=worst)
    combined["closed_max_drawdown"] = round(closed, 2)
    combined["folds"] = len(blocks)
    return combined


def _holdout_costs(base_cfg: dict[str, Any], funding: dict[str, str] | None = None) -> dict[str, Any]:
    execution = base_cfg.get("execution") or {}
    files = dict(funding or {})
    if files:
        note = (
            f"real Binance funding CSVs for {len(files)} of {len(HOLDOUT_COINS)} unseen coins "
            f"({', '.join(sorted(files))}); a coin without a file pays no funding"
        )
    else:
        note = "no funding CSV for the unseen coins, so funding is 0.00"
    return {
        "fee_taker_bps": execution.get("fee_taker_bps"),
        "slippage_ticks": execution.get("slippage_ticks"),
        "half_spread_bps": execution.get("half_spread_bps"),
        "funding": "csv" if files else "none",
        "funding_files": sorted(files),
        "funding_note": note,
    }


def run_holdout(
    *,
    folder: Path | None = None,
    profile_path: Path | None = None,
    baseline_path: Path | None = None,
    root: Path | None = None,
    use_cache: bool = True,
    write: bool = True,
    progress: Progress = None,
    budget_s: float | None = None,
    coins: tuple[str, ...] | list[str] = HOLDOUT_COINS,
) -> dict[str, Any]:
    """Validate the shipped profile on the 9 unseen OKX 4h coins, fold by fold.

    The frozen baseline runs on the same coins and windows; the shipped profile
    is judged once with the same rule as the 5-coin walk-forward.
    """
    started = time.time()
    shipped_cfg = load_profile(
        Path(profile_path) if profile_path is not None else ROOT / SHIPPED_PROFILE
    )
    baseline_cfg = load_profile(
        Path(baseline_path) if baseline_path is not None else ROOT / DEFAULT_PROFILE
    )
    symbols = [str(coin) for coin in coins]
    specs = contract_specs(folder)
    funding = holdout_funding_files(symbols, root)
    cache = _holdout_cache_dir(root)
    cache.mkdir(parents=True, exist_ok=True)
    windows_done = 0
    run_seconds = 0.0
    ran_any = False

    def say(stage: str, detail: str) -> None:
        if progress is not None:
            progress(stage, detail)

    def run_one(name: str, fold_label: str, settings: Any, start: datetime, end: datetime) -> dict[str, Any]:
        nonlocal windows_done, run_seconds, ran_any
        if budget_s is not None and ran_any and (budget_s <= 0 or run_seconds > budget_s):
            raise _BudgetReached(windows_done)
        block = run_window(
            f"holdout_{name}_{fold_label}", {}, settings, start, end,
            folder=folder, cache_dir=cache, use_cache=use_cache, progress=progress,
            extra={"coins": symbols, "funding": funding},
        )
        windows_done += 1
        if not block.get("cached"):
            ran_any = True
            run_seconds += float(block.get("elapsed_s") or 0.0)
        return block

    profiles = (
        ("shipped", "combined", shipped_cfg, SHIPPED_PROFILE.as_posix()),
        ("baseline", "baseline", baseline_cfg, DEFAULT_PROFILE.as_posix()),
    )
    try:
        blocks: dict[str, dict[str, Any]] = {}
        for name, block_id, cfg, profile_name in profiles:
            settings = holdout_settings(cfg, symbols, specs, funding=funding)
            raw: list[dict[str, Any]] = []
            folds: list[dict[str, Any]] = []
            for fold_label, start, end in HOLDOUT_FOLDS:
                block = run_one(name, fold_label, settings, start, end)
                raw.append(block)
                folds.append(_holdout_fold_block(fold_label, start, end, block))
            combined = combine_holdout_blocks(raw)
            rows = [row for block in raw for row in block.get("rows") or []]
            blocks[name] = {
                "id": block_id,
                "profile": profile_name,
                "overrides": {},
                "oos": combined,
                "folds": folds,
                "coins": coin_breakdown(rows, symbols),
            }
            say(name, f"holdout PF {combined.get('profit_factor')} over {combined.get('trades')} trades")
    except _BudgetReached as stop:
        say("budget", f"stopped after {stop.windows_done} windows; run again to continue")
        return {
            "incomplete": True,
            "windows_done": stop.windows_done,
            "elapsed_s": round(time.time() - started, 1),
        }

    accepted, reason = judge_idea(blocks["shipped"]["oos"], blocks["baseline"]["oos"])
    result: dict[str, Any] = {
        "version": __version__,
        "generated_utc": _now_iso(),
        "kind": "unseen_coin_holdout",
        "window": {
            "start": HOLDOUT_START.date().isoformat(),
            "end": HOLDOUT_END.date().isoformat(),
            "folds": [label for label, _, _ in HOLDOUT_FOLDS],
        },
        "symbols": symbols,
        "data_dir": "data/okx",
        "costs": _holdout_costs(shipped_cfg, funding),
        "rule": HOLDOUT_RULE,
        "notes": list(HOLDOUT_NOTES),
        "baseline": blocks["baseline"],
        "shipped": blocks["shipped"],
        "accepted": accepted,
        "verdict": "confirmed" if accepted else "weak",
        "reason": reason,
        "elapsed_s": round(time.time() - started, 1),
    }
    if write:
        path = _holdout_result_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        say("wrote", str(path))
    return result


def load_holdout(root: Path | None = None) -> dict[str, Any] | None:
    path = _holdout_result_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def check_holdout(result: dict[str, Any] | None) -> dict[str, Any]:
    """Validate the unseen-coin holdout result: coins, window, folds and verdict."""
    if not isinstance(result, dict):
        return {"ok": False, "detail": "holdout result missing or unreadable"}
    problems: list[str] = []
    if result.get("kind") != "unseen_coin_holdout":
        problems.append("result is not an unseen-coin holdout")
    symbols = [str(coin) for coin in (result.get("symbols") or [])]
    if symbols != list(HOLDOUT_COINS):
        problems.append("holdout coins differ from the 9 unseen coins")
    window = result.get("window") if isinstance(result.get("window"), dict) else {}
    try:
        start = datetime.fromisoformat(str(window.get("start"))[:10])
        end = datetime.fromisoformat(str(window.get("end"))[:10])
        if end.date() > HOLDOUT_END.date():
            problems.append(f"holdout window ends {end.date()} after {HOLDOUT_END.date()}")
        if start.date() >= end.date():
            problems.append("holdout window is empty")
    except ValueError:
        problems.append("holdout window dates are missing or unreadable")
    folds = window.get("folds") if isinstance(window.get("folds"), list) else []
    fold_labels = [label for label, _, _ in HOLDOUT_FOLDS]
    if folds != fold_labels:
        problems.append("holdout folds differ from the yearly folds")
    for name in ("baseline", "shipped"):
        block = result.get(name) if isinstance(result.get(name), dict) else {}
        problems.extend(_check_metrics(block.get("oos"), f"{name}.oos"))
        fold_blocks = block.get("folds") if isinstance(block.get("folds"), list) else []
        labels = [fold.get("fold") for fold in fold_blocks if isinstance(fold, dict)]
        if labels != fold_labels:
            problems.append(f"{name} folds are incomplete")
        for fold in fold_blocks:
            if isinstance(fold, dict):
                problems.extend(_check_metrics(fold, f"{name}.{fold.get('fold')}"))
        coin_blocks = block.get("coins") if isinstance(block.get("coins"), list) else []
        coin_labels = [coin.get("symbol") for coin in coin_blocks if isinstance(coin, dict)]
        if coin_labels != symbols:
            problems.append(f"{name} per-coin breakdown is incomplete")
        else:
            for coin in coin_blocks:
                for key in ("trades", "wins", "losses", "profit_factor", "net", "fees", "funding"):
                    if key not in coin:
                        problems.append(f"{name}.{coin.get('symbol')} misses {key}")
            total = sum(int(coin.get("trades") or 0) for coin in coin_blocks)
            if total != int((block.get("oos") or {}).get("trades") or 0):
                problems.append(f"{name} per-coin trades do not sum to the total")
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    shipped = result.get("shipped") if isinstance(result.get("shipped"), dict) else {}
    baseline_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    shipped_oos = shipped.get("oos") if isinstance(shipped.get("oos"), dict) else {}
    expected, _ = judge_idea(shipped_oos, baseline_oos)
    if bool(result.get("accepted")) != expected:
        problems.append(f"accepted={result.get('accepted')} but the rule says {expected}")
    expected_verdict = "confirmed" if expected else "weak"
    if result.get("verdict") != expected_verdict:
        problems.append(f"verdict {result.get('verdict')} differs from {expected_verdict}")
    rule = result.get("rule") if isinstance(result.get("rule"), dict) else {}
    if rule.get("accept_min_trades") != ACCEPT_MIN_TRADES or rule.get("accept_min_pf") != ACCEPT_MIN_PF:
        problems.append("holdout rule targets differ from the paper gate")
    if problems:
        return {"ok": False, "detail": "; ".join(problems[:6])}
    return {
        "ok": True,
        "detail": (
            f"unseen-coin holdout on {len(symbols)} coins: shipped PF {shipped_oos.get('profit_factor')} "
            f"over {shipped_oos.get('trades')} trades vs baseline PF {baseline_oos.get('profit_factor')} "
            f"over {baseline_oos.get('trades')} -> {expected_verdict}"
        ),
    }


def _holdout_summary(result: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    shipped = result.get("shipped") if isinstance(result.get("shipped"), dict) else {}
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    oos = shipped.get("oos") if isinstance(shipped.get("oos"), dict) else {}
    base_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    by_coin = [
        {
            "symbol": coin.get("symbol"),
            "trades": coin.get("trades"),
            "profit_factor": coin.get("profit_factor"),
            "net": coin.get("net"),
            "funding": coin.get("funding"),
        }
        for coin in shipped.get("coins") or []
        if isinstance(coin, dict)
    ]
    costs = result.get("costs") if isinstance(result.get("costs"), dict) else {}
    return {
        "coins": list(result.get("symbols") or []),
        "window": result.get("window") or {},
        "pf_oos": oos.get("profit_factor"),
        "trades": oos.get("trades"),
        "win_rate": oos.get("win_rate"),
        "net": oos.get("net"),
        "max_drawdown": oos.get("max_drawdown"),
        "max_drawdown_pct": oos.get("max_drawdown_pct"),
        "fees": oos.get("fees"),
        "funding": oos.get("funding"),
        "funding_files": list(costs.get("funding_files") or []),
        "by_coin": by_coin,
        "baseline_pf_oos": base_oos.get("profit_factor"),
        "baseline_trades": base_oos.get("trades"),
        "baseline_net": base_oos.get("net"),
        "baseline_max_drawdown_pct": base_oos.get("max_drawdown_pct"),
        "verdict": result.get("verdict"),
        "reason": result.get("reason"),
    }


def _public_grid(grid_train: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"index": index, "overrides": item["overrides"], "metrics": item["metrics"]}
        for index, item in enumerate(grid_train)
    ]


class _BudgetReached(Exception):
    """The run used its time budget; the cached windows stay for the next call."""

    def __init__(self, windows_done: int) -> None:
        super().__init__(str(windows_done))
        self.windows_done = windows_done


def run_walk_forward(
    *,
    folder: Path | None = None,
    profile_path: Path | None = None,
    root: Path | None = None,
    use_cache: bool = True,
    write: bool = True,
    progress: Progress = None,
    ideas: list[dict[str, Any]] | None = None,
    budget_s: float | None = None,
) -> dict[str, Any]:
    """Run the pre-registered train/test walk-forward and return the result.

    With ``budget_s`` the run stops between windows once the budget is spent and
    returns ``{"incomplete": True, "windows_done": n, ...}``; the cached windows
    let the next call continue where this one stopped.
    """
    started = time.time()
    base_cfg = load_profile(profile_path)
    cache = _cache_dir(root)
    cache.mkdir(parents=True, exist_ok=True)
    symbols = list((base_cfg.get("portfolio") or {}).get("symbols") or [])
    plan = list(ideas if ideas is not None else IDEAS)
    windows_done = 0
    run_seconds = 0.0
    ran_any = False

    def say(stage: str, detail: str) -> None:
        if progress is not None:
            progress(stage, detail)

    def run_one(label: str, overrides: dict[str, Any], settings: Any, start: datetime, end: datetime) -> dict[str, Any]:
        nonlocal windows_done, run_seconds, ran_any
        if budget_s is not None and ran_any and (budget_s <= 0 or run_seconds > budget_s):
            raise _BudgetReached(windows_done)
        block = run_window(
            label, overrides, settings, start, end,
            folder=folder, cache_dir=cache, use_cache=use_cache, progress=progress,
        )
        windows_done += 1
        if not block.get("cached"):
            ran_any = True
            run_seconds += float(block.get("elapsed_s") or 0.0)
        return block

    try:
        return _run_plan(
            base_cfg=base_cfg, plan=plan, root=root, write=write, started=started,
            symbols=symbols, say=say, run_one=run_one,
        )
    except _BudgetReached as stop:
        say("budget", f"stopped after {stop.windows_done} windows; run again to continue")
        return {
            "incomplete": True,
            "windows_done": stop.windows_done,
            "elapsed_s": round(time.time() - started, 1),
        }



def _run_plan(
    *,
    base_cfg: dict[str, Any],
    plan: list[dict[str, Any]],
    root: Path | None,
    write: bool,
    started: float,
    symbols: list[str],
    say: Callable[[str, str], None],
    run_one: Callable[[str, dict[str, Any], Any, datetime, datetime], dict[str, Any]],
) -> dict[str, Any]:
    baseline_settings = build_settings(base_cfg, {})
    baseline_train = run_one("baseline_train", {}, baseline_settings, TRAIN_START, TRAIN_END)
    baseline_test = run_one("baseline_test", {}, baseline_settings, TEST_START, TEST_END)
    baseline_block = {
        "id": "baseline",
        "title": BASELINE["title"],
        "why": BASELINE["why"],
        "overrides": {},
        "train": baseline_train["metrics"],
        "oos": baseline_test["metrics"],
        "folds": fold_metrics(baseline_test["rows"]),
        "accepted": False,
        "verdict": "baseline",
        "reason": "the shipped profile is the bar every idea has to beat",
    }
    say("baseline", f"train PF {baseline_block['train']['profit_factor']} -> OOS PF {baseline_block['oos']['profit_factor']}")

    idea_blocks: list[dict[str, Any]] = []
    for idea in plan:
        idea_id = str(idea["id"])
        grid = list(idea.get("grid") or [])
        grid_train: list[dict[str, Any]] = []
        for index, overrides in enumerate(grid):
            settings = build_settings(base_cfg, overrides)
            block = run_one(f"{idea_id}_g{index}_train", overrides, settings, TRAIN_START, TRAIN_END)
            grid_train.append({"overrides": overrides, "metrics": block["metrics"]})
        chosen = choose_on_train(grid_train)
        chosen_index = next(index for index, item in enumerate(grid_train) if item is chosen)
        chosen_overrides = grid[chosen_index]
        chosen_settings = build_settings(base_cfg, chosen_overrides)
        test = run_one(f"{idea_id}_g{chosen_index}_test", chosen_overrides, chosen_settings, TEST_START, TEST_END)
        oos = test["metrics"]
        accepted, reason = judge_idea(oos, baseline_block["oos"])
        block = {
            "id": idea_id,
            "title": str(idea.get("title") or idea_id),
            "why": str(idea.get("why") or ""),
            "grid": grid,
            "grid_train": _public_grid(grid_train),
            "chosen_index": chosen_index,
            "chosen_overrides": chosen_overrides,
            "chosen_on": "train",
            "train": chosen["metrics"],
            "oos": oos,
            "folds": fold_metrics(test["rows"]),
            "accepted": accepted,
            "verdict": "accepted" if accepted else "rejected",
            "reason": reason,
        }
        idea_blocks.append(block)
        say("idea", f"{idea_id}: OOS PF {oos.get('profit_factor')} -> {block['verdict']} ({reason})")

    accepted_ids = [item["id"] for item in idea_blocks if item["accepted"]]
    rejected_ids = [item["id"] for item in idea_blocks if not item["accepted"]]
    combined = next(
        (item for item in idea_blocks if item["id"] == "combined" and item["accepted"]),
        None,
    )
    shipped_oos = (combined or baseline_block)["oos"]
    result: dict[str, Any] = {
        "version": __version__,
        "generated_utc": _now_iso(),
        "window": {"train": RULE["train"], "test": RULE["test"]},
        "symbols": symbols,
        "data_dir": "data/okx",
        "costs": {
            "fee_taker_bps": (base_cfg.get("execution") or {}).get("fee_taker_bps"),
            "slippage_ticks": (base_cfg.get("execution") or {}).get("slippage_ticks"),
            "half_spread_bps": (base_cfg.get("execution") or {}).get("half_spread_bps"),
            "funding": (base_cfg.get("execution") or {}).get("funding"),
            "funding_files": sorted(((base_cfg.get("execution") or {}).get("funding_files") or {}).keys()),
        },
        "rule": RULE,
        "baseline": baseline_block,
        "ideas": idea_blocks,
        "accepted": accepted_ids,
        "rejected": rejected_ids,
        "gate": {
            "target_trades": ACCEPT_MIN_TRADES,
            "target_pf": ACCEPT_MIN_PF,
            "pf_oos": shipped_oos.get("profit_factor"),
            "trades_oos": shipped_oos.get("trades"),
            "baseline_pf_oos": baseline_block["oos"].get("profit_factor"),
            "accepted_ideas": accepted_ids,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    if write:
        path = _result_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        say("wrote", str(path))
    return result


def load_result(root: Path | None = None) -> dict[str, Any] | None:
    path = _result_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _check_metrics(block: Any, name: str) -> list[str]:
    problems: list[str] = []
    if not isinstance(block, dict):
        return [f"{name} is not an object"]
    for key in (
        "trades", "wins", "losses", "win_rate", "profit_factor", "net",
        "fees", "funding", "max_drawdown", "max_drawdown_pct",
    ):
        if key not in block:
            problems.append(f"{name} misses {key}")
    if not isinstance(block.get("trades"), int) or int(block.get("trades", -1)) < 0:
        problems.append(f"{name} trades is not a count")
    return problems


def check_result(result: dict[str, Any] | None) -> dict[str, Any]:
    """Validate a walk-forward result: complete, no look-ahead and consistent verdicts."""
    if not isinstance(result, dict):
        return {"ok": False, "detail": "walk-forward result missing or unreadable"}
    problems: list[str] = []
    window = result.get("window") if isinstance(result.get("window"), dict) else {}
    train = window.get("train") if isinstance(window.get("train"), dict) else {}
    test = window.get("test") if isinstance(window.get("test"), dict) else {}
    try:
        train_end = datetime.fromisoformat(str(train.get("end"))[:10])
        test_start = datetime.fromisoformat(str(test.get("start"))[:10])
        if train_end > test_start:
            problems.append(f"look-ahead: train ends {train_end.date()} after test starts {test_start.date()}")
    except ValueError:
        problems.append("window dates are missing or unreadable")
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    problems.extend(_check_metrics(baseline.get("train"), "baseline.train"))
    problems.extend(_check_metrics(baseline.get("oos"), "baseline.oos"))
    baseline_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    ideas = result.get("ideas") if isinstance(result.get("ideas"), list) else []
    if not ideas:
        problems.append("no ideas in the result")
    accepted: list[str] = []
    rejected: list[str] = []
    for item in ideas:
        if not isinstance(item, dict):
            problems.append("idea is not an object")
            continue
        idea_id = str(item.get("id") or "?")
        problems.extend(_check_metrics(item.get("train"), f"{idea_id}.train"))
        problems.extend(_check_metrics(item.get("oos"), f"{idea_id}.oos"))
        grid = item.get("grid") if isinstance(item.get("grid"), list) else []
        chosen = item.get("chosen_index")
        if not grid:
            problems.append(f"{idea_id} has no grid")
        elif not isinstance(chosen, int) or not 0 <= chosen < len(grid):
            problems.append(f"{idea_id} chosen_index out of range")
        if item.get("chosen_on") != "train":
            problems.append(f"{idea_id} was not chosen on train")
        if not isinstance(item.get("folds"), list) or not item.get("folds"):
            problems.append(f"{idea_id} misses the fold breakdown")
        oos = item.get("oos") if isinstance(item.get("oos"), dict) else {}
        expected, reason = judge_idea(oos, baseline_oos)
        if bool(item.get("accepted")) != expected:
            problems.append(f"{idea_id} accepted={item.get('accepted')} but the rule says {expected}")
        if expected and item.get("reason") != reason:
            problems.append(f"{idea_id} reason does not match the rule")
        (accepted if item.get("accepted") else rejected).append(idea_id)
    if sorted(result.get("accepted") or []) != sorted(accepted):
        problems.append("accepted list does not match the ideas")
    if sorted(result.get("rejected") or []) != sorted(rejected):
        problems.append("rejected list does not match the ideas")
    gate = result.get("gate") if isinstance(result.get("gate"), dict) else {}
    if gate.get("target_trades") != ACCEPT_MIN_TRADES or gate.get("target_pf") != ACCEPT_MIN_PF:
        problems.append("gate targets differ from the paper gate")
    shipped_oos = _shipped_oos(result)
    if gate.get("pf_oos") != shipped_oos.get("profit_factor"):
        problems.append("gate pf_oos differs from the out-of-sample profit factor of the shipped profile")
    if gate.get("baseline_pf_oos") != baseline_oos.get("profit_factor"):
        problems.append("gate baseline_pf_oos differs from the baseline out-of-sample profit factor")
    if problems:
        return {"ok": False, "detail": "; ".join(problems[:6])}
    pf = shipped_oos.get("profit_factor")
    return {
        "ok": True,
        "detail": (
            f"{len(ideas)} ideas: {len(accepted)} accepted, {len(rejected)} rejected; "
            f"shipped OOS PF {pf} over {shipped_oos.get('trades')} trades "
            f"(baseline {baseline_oos.get('profit_factor')} over {baseline_oos.get('trades')})"
        ),
    }


def profile_db_path(profile_dir: str | Path | None = None) -> Path:
    """The paper profile database: explicit folder, EZUR_PROFILE_DIR, the shared one, else data/."""
    from .env import env

    if profile_dir is not None:
        return Path(profile_dir) / "terminal.db"
    folder = env("PROFILE_DIR")
    if folder:
        return Path(folder) / "terminal.db"
    database = env("DB_PATH")
    if database:
        return Path(database)
    from .paths import shared_profile_dir

    shared = shared_profile_dir("okx") / "terminal.db"
    if shared.is_file():
        return shared
    return ROOT / "data" / "terminal.db"


def paper_rows(db_path: Path) -> list[dict[str, Any]]:
    """Closed paper trades read with a read-only connection; never migrates or writes."""
    path = Path(db_path)
    if not path.is_file():
        return []
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2.0)
    except sqlite3.Error:
        return []
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.execute(
            "select symbol, side, mode, pnl_net, fees, funding, r_multiple, opened_ts, closed_ts"
            " from trades where closed_ts is not null order by closed_ts"
        )
        return [dict(row) for row in cursor.fetchall()]
    except sqlite3.Error:
        return []
    finally:
        connection.close()


def _shipped_oos(result: dict[str, Any] | None) -> dict[str, Any]:
    """The out-of-sample block of the profile that ships: the accepted combined idea, else the baseline."""
    if not isinstance(result, dict):
        return {}
    ideas = result.get("ideas") if isinstance(result.get("ideas"), list) else []
    for item in ideas:
        if isinstance(item, dict) and item.get("id") == "combined" and item.get("accepted"):
            oos = item.get("oos")
            if isinstance(oos, dict):
                return oos
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    return oos


def _nested_summary(result: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    nested = result.get("nested") if isinstance(result.get("nested"), dict) else {}
    baseline = result.get("baseline") if isinstance(result.get("baseline"), dict) else {}
    oos_block = nested.get("oos") if isinstance(nested.get("oos"), dict) else {}
    base_oos = baseline.get("oos") if isinstance(baseline.get("oos"), dict) else {}
    return {
        "pf_oos": oos_block.get("profit_factor"),
        "trades": oos_block.get("trades"),
        "net": oos_block.get("net"),
        "fees": oos_block.get("fees"),
        "funding": oos_block.get("funding"),
        "max_drawdown_pct": oos_block.get("max_drawdown_pct"),
        "baseline_pf_oos": base_oos.get("profit_factor"),
        "baseline_trades": base_oos.get("trades"),
        "folds_passed": nested.get("folds_passed"),
        "folds_total": nested.get("folds_total"),
        "verdict": result.get("verdict"),
        "reason": result.get("reason"),
        "folds": [
            {
                "fold": fold.get("fold"),
                "chosen_id": fold.get("chosen_id"),
                "pf": (fold.get("test") or {}).get("profit_factor"),
                "trades": (fold.get("test") or {}).get("trades"),
                "baseline_pf": (fold.get("baseline_test") or {}).get("profit_factor"),
                "verdict": fold.get("verdict"),
            }
            for fold in result.get("folds") or []
            if isinstance(fold, dict)
        ],
    }


def gate_status(
    paper: dict[str, Any] | None,
    result: dict[str, Any] | None = None,
    holdout: dict[str, Any] | None = None,
    nested: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The real-money gate: 40 closed paper trades with PF above 1.335, plus the OOS PF."""
    paper = paper if isinstance(paper, dict) else {}
    target_trades = int(paper.get("target_trades") or TARGET_TRADES)
    target_pf = float(paper.get("target_pf") or TARGET_PF)
    done = int(paper.get("trades") or 0)
    left = max(0, target_trades - done)
    pf = paper.get("profit_factor")
    reached = bool(paper.get("reached"))
    oos = _shipped_oos(result)
    accepted = list(result.get("accepted") or []) if isinstance(result, dict) else []
    pf_oos = oos.get("profit_factor")
    summary = _holdout_summary(holdout)
    nested_summary = _nested_summary(nested)
    if reached:
        verdict = f"paper gate passed: {done} trades, profit factor {pf} above {target_pf}"
    else:
        shown_pf = pf if pf is not None else "none yet"
        verdict = (
            f"no real money: {done} of {target_trades} paper trades closed, {left} left to the gate; "
            f"paper PF {shown_pf} (need above {target_pf}); OOS PF {pf_oos if pf_oos is not None else 'n/a'}"
        )
    if summary is not None and summary.get("pf_oos") is not None:
        verdict += (
            f"; unseen-coin holdout PF {summary.get('pf_oos')} on {summary.get('trades')} trades"
            f" ({summary.get('verdict')})"
        )
    if nested_summary is not None and nested_summary.get("pf_oos") is not None:
        verdict += (
            f"; nested walk-forward PF {nested_summary.get('pf_oos')} on {nested_summary.get('trades')} trades"
            f" ({nested_summary.get('verdict')})"
        )
    return {
        "target_trades": target_trades,
        "target_pf": target_pf,
        "trades_done": done,
        "trades_left": left,
        "paper_profit_factor": pf,
        "paper_win_rate": paper.get("win_rate"),
        "paper_net": paper.get("net"),
        "reached": reached,
        "pf_oos": pf_oos,
        "oos_trades": oos.get("trades"),
        "oos_win_rate": oos.get("win_rate"),
        "oos_net": oos.get("net"),
        "holdout": summary,
        "nested": nested_summary,
        "accepted_ideas": accepted,
        "verdict": verdict,
    }


def current_gate(
    *,
    profile_dir: str | Path | None = None,
    root: Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Read the paper trades, the walk-forward result, the holdout and the nested result."""
    from .nested import load_nested
    from .paper_goal import paper_goal

    rows = paper_rows(profile_db_path(profile_dir))
    paper = paper_goal(rows, now=now)
    return gate_status(paper, load_result(root), load_holdout(root), load_nested(root))


def _print_table(result: dict[str, Any]) -> None:
    base = result.get("baseline") or {}
    base_oos = base.get("oos") or {}
    window = result.get("window") or {}
    print(
        f"walk-forward {result.get('version')} · train {window.get('train', {}).get('start')}..{window.get('train', {}).get('end')}"
        f" · test {window.get('test', {}).get('start')}..{window.get('test', {}).get('end')}"
        f" · {len(result.get('symbols') or [])} coins"
    )

    def line(label: str, metrics: dict[str, Any], extra: str = "") -> str:
        pf = metrics.get("profit_factor")
        wr = metrics.get("win_rate")
        win = f"{wr * 100:.1f}%" if isinstance(wr, (int, float)) else "n/a"
        return (
            f"{label:<18} PF {str(pf):>6} · win {win:>6}"
            f" · net {metrics.get('net'):>10} · trades {metrics.get('trades'):>4}"
            f" · max DD {metrics.get('max_drawdown')} ({metrics.get('max_drawdown_pct')}%)"
            f" · fees {metrics.get('fees')} · funding {metrics.get('funding')}{extra}"
        )

    print(line("baseline OOS", base_oos))
    for item in result.get("ideas") or []:
        oos = item.get("oos") or {}
        print(line(f"{item['id']} OOS", oos, f" · {item.get('verdict')}"))
        print(f"    chosen grid[{item.get('chosen_index')}] on train: {json.dumps(item.get('chosen_overrides'))}")
        print(f"    reason: {item.get('reason')}")
        folds = item.get("folds") or []
        if folds:
            parts = [
                f"{fold['fold']}: PF {fold['profit_factor']} net {fold['net']} n {fold['trades']}"
                for fold in folds
            ]
            print("    folds: " + " | ".join(parts))
    accepted = result.get("accepted") or []
    rejected = result.get("rejected") or []
    print(f"accepted: {', '.join(accepted) if accepted else 'none'}")
    print(f"rejected: {', '.join(rejected) if rejected else 'none'}")


def _print_holdout(result: dict[str, Any]) -> None:
    window = result.get("window") or {}
    coins = result.get("symbols") or []
    print(
        f"unseen-coin holdout {result.get('version')} · {len(coins)} coins ({', '.join(coins)})"
        f" · {window.get('start')}..{window.get('end')} · folds {', '.join(window.get('folds') or [])}"
    )

    def line(label: str, metrics: dict[str, Any]) -> str:
        pf = metrics.get("profit_factor")
        wr = metrics.get("win_rate")
        win = f"{wr * 100:.1f}%" if isinstance(wr, (int, float)) else "n/a"
        return (
            f"{label:<16} PF {str(pf):>6} · win {win:>6}"
            f" · net {metrics.get('net'):>10} · trades {metrics.get('trades'):>4}"
            f" · max DD {metrics.get('max_drawdown')} ({metrics.get('max_drawdown_pct')}%)"
            f" · fees {metrics.get('fees')} · funding {metrics.get('funding')}"
        )

    for name, label in (("shipped", "shipped OOS"), ("baseline", "baseline OOS")):
        block = result.get(name) or {}
        print(line(label, block.get("oos") or {}))
        folds = block.get("folds") or []
        if folds:
            parts = [
                f"{fold['fold']}: PF {fold['profit_factor']} net {fold['net']} n {fold['trades']} DD {fold['max_drawdown']}"
                for fold in folds
            ]
            print("    folds: " + " | ".join(parts))
        coins = block.get("coins") or []
        if coins:
            parts = [
                f"{coin['symbol']}: PF {coin['profit_factor']} net {coin['net']} n {coin['trades']} funding {coin['funding']}"
                for coin in coins
            ]
            print("    by coin (diagnostic only): " + " | ".join(parts))
    print(f"verdict: {result.get('verdict')} — {result.get('reason')}")
    for note in result.get("notes") or []:
        print(f"note: {note}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m server.oos",
        description="Honest out-of-sample walk-forward validation with real fees and funding.",
    )
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="Run the walk-forward and write config/walk-forward.json.")
    run.add_argument("--json", action="store_true", help="Print the full result as JSON.")
    run.add_argument("--dry-run", action="store_true", help="Do not write the result file.")
    run.add_argument("--no-cache", action="store_true", help="Ignore the cached windows.")
    run.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    run.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help="Stop between windows after this many seconds; cached windows let the next run continue.",
    )
    show = sub.add_parser("show", help="Print the saved walk-forward table.")
    show.add_argument("--json", action="store_true", help="Print the saved result as JSON.")
    show.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    gate = sub.add_parser("gate", help="Print the real-money gate: paper trades, OOS PF and holdout.")
    gate.add_argument("--json", action="store_true", help="Print the gate block as JSON.")
    gate.add_argument("--profile", default=None, help="Profile folder with terminal.db.")
    gate.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    holdout = sub.add_parser(
        "holdout",
        help="Validate the shipped profile on the 9 unseen OKX 4h coins and write config/walk-forward-holdout.json.",
    )
    holdout.add_argument("--json", action="store_true", help="Print the full result as JSON.")
    holdout.add_argument("--dry-run", action="store_true", help="Do not write the result file.")
    holdout.add_argument("--no-cache", action="store_true", help="Ignore the cached windows.")
    holdout.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    holdout.add_argument(
        "--budget-seconds",
        type=float,
        default=None,
        help="Stop between windows after this many seconds; cached windows let the next run continue.",
    )
    holdout_show = sub.add_parser("holdout-show", help="Print the saved unseen-coin holdout table.")
    holdout_show.add_argument("--json", action="store_true", help="Print the saved result as JSON.")
    holdout_show.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root) if getattr(args, "root", None) else None
    if args.command == "run":
        def progress(stage: str, detail: str) -> None:
            print(f"[walk-forward] {stage}: {detail}", flush=True)

        result = run_walk_forward(
            root=root,
            use_cache=not args.no_cache,
            write=not args.dry_run,
            progress=None if args.json else progress,
            budget_s=args.budget_seconds,
        )
        if result.get("incomplete"):
            print(
                f"walk-forward: budget reached after {result['windows_done']} windows"
                f" ({result['elapsed_s']}s); run again to continue",
                flush=True,
            )
            return 3
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_table(result)
            if args.dry_run:
                print("dry run: result file not written")
        return 0
    if args.command == "show":
        result = load_result(root)
        if result is None:
            print("walk-forward: no saved result; run `python -m server.oos run`")
            return 1
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_table(result)
        return 0
    if args.command == "gate":
        block = current_gate(profile_dir=args.profile, root=root)
        if args.json:
            print(json.dumps(block, indent=2))
        else:
            print(f"gate: {block['verdict']}")
            print(
                f"trades done {block['trades_done']} of {block['target_trades']} · left {block['trades_left']}"
                f" · paper PF {block['paper_profit_factor']} · OOS PF {block['pf_oos']} ({block['oos_trades']} OOS trades)"
            )
            summary = block.get("holdout")
            if isinstance(summary, dict) and summary.get("pf_oos") is not None:
                print(
                    f"holdout: PF {summary['pf_oos']} · {summary['trades']} trades · net {summary['net']}"
                    f" · max DD {summary['max_drawdown_pct']}% · fees {summary['fees']} · funding {summary['funding']}"
                    f" · baseline PF {summary['baseline_pf_oos']} · {summary['verdict']}"
                )
            nested_summary = block.get("nested")
            if isinstance(nested_summary, dict) and nested_summary.get("pf_oos") is not None:
                print(
                    f"nested: PF {nested_summary['pf_oos']} · {nested_summary['trades']} trades"
                    f" · net {nested_summary['net']} · fees {nested_summary['fees']} · funding {nested_summary['funding']}"
                    f" · folds {nested_summary['folds_passed']}/{nested_summary['folds_total']}"
                    f" · baseline PF {nested_summary['baseline_pf_oos']} · {nested_summary['verdict']}"
                )
        return 0
    if args.command == "holdout":
        def holdout_progress(stage: str, detail: str) -> None:
            print(f"[holdout] {stage}: {detail}", flush=True)

        result = run_holdout(
            root=root,
            use_cache=not args.no_cache,
            write=not args.dry_run,
            progress=None if args.json else holdout_progress,
            budget_s=args.budget_seconds,
        )
        if result.get("incomplete"):
            print(
                f"holdout: budget reached after {result['windows_done']} windows"
                f" ({result['elapsed_s']}s); run again to continue",
                flush=True,
            )
            return 3
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_holdout(result)
            if args.dry_run:
                print("dry run: result file not written")
        return 0
    if args.command == "holdout-show":
        result = load_holdout(root)
        if result is None:
            print("holdout: no saved result; run `python -m server.oos holdout`")
            return 1
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            _print_holdout(result)
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
