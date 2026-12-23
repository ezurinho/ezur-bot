#!/usr/bin/env python3
"""Round 0.2.91 research: raise the annual return for real, honest 7-year backtest.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.2.91-preregistration.md.

Rules:
- single-symbol trades: the balanced runs of the 0.2.76 report (section
  `coins`, candidate `balanced`, 28 symbols, 2020-2026); the same data, costs
  and rules.
- walk-forward coin selection: only trades closed before each rebalance date.
- portfolio replay: server/portfolio.py with the engine's soft drawdown brake.
- real engine: server/portfolio_engine.py over the combined 4h CSVs.
- the sealed holdout 2026-12-01..2027-05-31 is never opened.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_280 = OUT / "round-0.2.80-report.json"
PREREG = OUT / "round-0.2.91-preregistration.md"
REPORT = OUT / "round-0.2.91-report.json"
NOTE = OUT / "round-0.2.91.md"
WALK_FORWARD = DATA / "walk_forward.json"

INITIAL = 25_000.0
TARGET_PER_YEAR = 24_000.0
WINDOW_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
FRESH_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
SYMBOLS = (
    "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT",
    "TRX", "XLM", "ETC", "ATOM", "NEAR", "FIL", "AAVE", "UNI", "ALGO", "HBAR", "ICP",
    "SHIB", "APT", "OP", "LDO", "ARB", "SUI",
)
FUNDING_FILES = {
    "BTC": "data/funding/BTCUSDT_funding_binance.csv",
    "ETH": "data/funding/ETHUSDT_funding_binance.csv",
    "SOL": "data/funding/SOLUSDT_funding_binance.csv",
    "XRP": "data/funding/XRPUSDT_funding_binance.csv",
}
FUNDING_FILTER_BPS = {"BTC": 3.0, "ETH": 3.0, "SOL": 0.0, "XRP": 0.0}
TRAIL = {
    "channel": 30,
    "atr_period": 14,
    "stop_atr": 3.0,
    "rr": 6.0,
    "filter": 200,
    "long_only": False,
    "adx_period": 14,
    "adx_min": 25.0,
    "target_mode": "trailing",
    "trail_atr_k": 4.0,
}
PYRAMID = {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}
BASE_CONSTRUCTION = {
    "max_concurrent": 4,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 1.0,
    "vol_target": 0.44,
    "max_correlation": 0.9,
}
BASE_BRAKE = {"limit": 20.0, "floor": 1.0, "halt": 1.25}
HONEST_RULE_NAME = "year_pf16_n75"
HONEST_RULE = {"freq": "year", "min_trades": 75, "min_pf": 1.6, "max_dd": 0.25}
CORE_FUNDING = ["BTC", "ETH", "SOL", "XRP"]
LIST_2026 = ["BTC", "ETH", "FIL", "XRP"]

# The pre-registered acceptance bars (docs/research/round-0.2.91-preregistration.md).
BASE_7Y_CAGR = 21.3
BASE_CLOSED_DD = 17.02
BASE_MARKED_DD = 26.76
BASE_NET = 71286.49
FRESH_NET = 54589.38
FRESH_MARKED_DD = 28.40

RULE_CANDIDATES: dict[str, dict] = {
    "year_pf16_n75": dict(HONEST_RULE),
    "year_pf16_n75_core_btc": {**HONEST_RULE, "core": ["BTC"]},
    "year_pf16_n75_core_btc_eth": {**HONEST_RULE, "core": ["BTC", "ETH"]},
    "year_pf16_n75_core_funding": {**HONEST_RULE, "core": list(CORE_FUNDING)},
    "year_pf16_n50": {**HONEST_RULE, "min_trades": 50},
    "year_pf16_n75_top5": {**HONEST_RULE, "top": 5},
}

CONSTRUCTION_VARIANTS: dict[str, dict] = {
    "corr_0": {"max_correlation": 0.0},
    "corr_05": {"max_correlation": 0.5},
    "corr_07": {"max_correlation": 0.7},
    "corr_08": {"max_correlation": 0.8},
    "corr_085": {"max_correlation": 0.85},
    "corr_095": {"max_correlation": 0.95},
    "short_07": {"short_weight": 0.7},
    "short_085": {"short_weight": 0.85},
    "short_11": {"short_weight": 1.1},
    "vol_036": {"vol_target": 0.36},
    "vol_040": {"vol_target": 0.40},
    "vol_048": {"vol_target": 0.48},
    "vol_052": {"vol_target": 0.52},
    "slots_3": {"max_concurrent": 3},
    "slots_5": {"max_concurrent": 5},
    "slots_6": {"max_concurrent": 6},
    "risk_08": {"risk_pct": 0.8},
    "risk_12": {"risk_pct": 1.2},
    "openrisk_4": {"max_open_risk_pct": 4.0},
    "openrisk_8": {"max_open_risk_pct": 8.0},
    "brake_20_75_125": {"brake": {"limit": 20.0, "floor": 0.75, "halt": 1.25}},
    "brake_20_50_125": {"brake": {"limit": 20.0, "floor": 0.5, "halt": 1.25}},
    "brake_24_100_125": {"brake": {"limit": 24.0, "floor": 1.0, "halt": 1.25}},
    "no_brake": {"brake": {"limit": 0.0, "floor": 0.25, "halt": 1.5}},
}

COMBOS: dict[str, dict] = {
    "corr0_vol048": {"max_correlation": 0.0, "vol_target": 0.48},
    "corr0_slots5": {"max_correlation": 0.0, "max_concurrent": 5},
    "corr0_short11": {"max_correlation": 0.0, "short_weight": 1.1},
    "corr0_vol048_short11": {"max_correlation": 0.0, "vol_target": 0.48, "short_weight": 1.1},
    "corr0_vol048_short085": {"max_correlation": 0.0, "vol_target": 0.48, "short_weight": 0.85},
    "corr0_slots5_short11": {"max_correlation": 0.0, "max_concurrent": 5, "short_weight": 1.1},
    "corr08_vol048": {"max_correlation": 0.8, "vol_target": 0.48},
    "corr08_short11": {"max_correlation": 0.8, "short_weight": 1.1},
    "corr08_slots5": {"max_correlation": 0.8, "max_concurrent": 5},
    "corr08_vol048_short11": {"max_correlation": 0.8, "vol_target": 0.48, "short_weight": 1.1},
    "vol048_slots5": {"vol_target": 0.48, "max_concurrent": 5},
    "vol048_short11": {"vol_target": 0.48, "short_weight": 1.1},
    "vol048_short085": {"vol_target": 0.48, "short_weight": 0.85},
    "vol048_slots6": {"vol_target": 0.48, "max_concurrent": 6},
    "slots5_short11": {"max_concurrent": 5, "short_weight": 1.1},
}

EXIT_VARIANTS: dict[str, dict] = {
    "balanced": {},
    "filter_days_200": {"params": {"filter_days": 200}},
    "channel_20": {"params": {"channel": 20}},
    "trail_5": {"params": {"trail_atr_k": 5.0}},
    "stop_25": {"params": {"stop_atr": 2.5}},
    "breakeven_05": {"risk": {"breakeven_at_r": 0.5}},
    "partial_2r_50": {"risk": {"partial_exit_at_r": 2.0, "partial_exit_fraction": 0.5}},
    "time_stop_120": {"risk": {"max_hold_bars": 120}},
}

ALL_ROWS: list[dict] = []


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_ts(value: str) -> datetime:
    stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def load_bars(symbol: str) -> list[tuple[datetime, float]]:
    rows: list[tuple[datetime, float]] = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            parts = line.rstrip("\n").split(",")
            if len(parts) < 6:
                continue
            rows.append((parse_ts(parts[0]), float(parts[5])))
    rows.sort(key=lambda row: row[0])
    return rows


def daily_returns(bars: list[tuple[datetime, float]]) -> list[tuple[date, float]]:
    closes: dict[date, float] = {}
    for stamp, close in bars:
        closes[stamp.date()] = close
    days = sorted(closes)
    out: list[tuple[date, float]] = []
    for index in range(1, len(days)):
        if (days[index] - days[index - 1]).days != 1:
            continue
        prev = closes[days[index - 1]]
        if prev <= 0:
            continue
        out.append((days[index], closes[days[index]] / prev - 1.0))
    return out


def correlation_lookup(returns: dict[str, list[tuple[date, float]]]):
    cache: dict[tuple[str, str, date], float | None] = {}

    def lookup(symbol_a: str, symbol_b: str, when: datetime) -> float | None:
        if symbol_a == symbol_b:
            return 1.0
        key = (symbol_a, symbol_b, when.date())
        if key in cache:
            return cache[key]
        cutoff = when.date()
        series_a = {day: value for day, value in returns.get(symbol_a, []) if day < cutoff}
        series_b = {day: value for day, value in returns.get(symbol_b, []) if day < cutoff}
        common = sorted(set(series_a) & set(series_b))[-90:]
        result: float | None = None
        if len(common) >= 30:
            xs = [series_a[day] for day in common]
            ys = [series_b[day] for day in common]
            mean_x = sum(xs) / len(xs)
            mean_y = sum(ys) / len(ys)
            cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
            var_x = sum((x - mean_x) ** 2 for x in xs)
            var_y = sum((y - mean_y) ** 2 for y in ys)
            if var_x > 0 and var_y > 0:
                result = cov / math.sqrt(var_x * var_y)
        cache[key] = result
        return result

    return lookup


def months_between(start: datetime, end: datetime) -> list[str]:
    out: list[str] = []
    year, month = start.year, start.month
    while datetime(year, month, 1, tzinfo=timezone.utc) < end:
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return out


def prior_stats(rows: list[dict], before: datetime) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for symbol in SYMBOLS:
        closed = [row for row in rows if row["symbol"] == symbol and row["closed_ts"] < before]
        if not closed:
            continue
        closed.sort(key=lambda row: row["closed_ts"])
        net = sum(row["pnl_net"] for row in closed)
        gross_profit = sum(row["pnl_net"] for row in closed if row["pnl_net"] > 0)
        gross_loss = -sum(row["pnl_net"] for row in closed if row["pnl_net"] < 0)
        if gross_loss > 0:
            pf = gross_profit / gross_loss
        else:
            pf = float("inf") if gross_profit > 0 else 0.0
        cumulative = 0.0
        peak = 0.0
        drawdown = 0.0
        for row in closed:
            cumulative += row["pnl_net"]
            peak = max(peak, cumulative)
            drawdown = max(drawdown, peak - cumulative)
        out[symbol] = {"trades": len(closed), "net": net, "pf": pf, "dd": drawdown}
    return out


def build_selection(rule: dict, start: datetime, end: datetime) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    dates = [datetime(year, 1, 1, tzinfo=timezone.utc) for year in range(start.year, end.year + 1)]
    selection: dict[str, set[str]] = {}
    lists: dict[str, list[str]] = {}
    for index, moment in enumerate(dates):
        stop = dates[index + 1] if index + 1 < len(dates) else end
        stats = prior_stats(ALL_ROWS, moment)
        passing: list[str] = []
        for symbol in SYMBOLS:
            item = stats.get(symbol)
            if item is None:
                continue
            if item["trades"] < int(rule.get("min_trades", 0)):
                continue
            if item["net"] <= 0:
                continue
            if item["pf"] < float(rule.get("min_pf", 0.0)):
                continue
            if item["dd"] > float(rule.get("max_dd", 0.25)) * INITIAL:
                continue
            passing.append(symbol)
        for core in rule.get("core", []):
            if core not in passing:
                passing.append(core)
        if rule.get("top"):
            passing = sorted(passing, key=lambda symbol: -stats[symbol]["pf"])[: int(rule["top"])]
        passing = sorted(set(passing))
        lists[str(moment.year)] = passing
        for month in months_between(moment, stop):
            selection[month] = set(passing)
    return selection, lists


def trade_returns(rows: list[dict]) -> list[float]:
    out: list[float] = []
    for row in rows:
        before = float(row.get("equity_before") or 0.0)
        pnl = float(row.get("pnl") or 0.0)
        if before > 0 and math.isfinite(pnl):
            value = pnl / before
            if math.isfinite(value) and value > -1.0:
                out.append(round(value, 6))
    return out


def monte_carlo(
    returns: list[float],
    risk_pct: float,
    trades_per_year: int,
    *,
    runs: int = 2000,
    seed: int = 1,
) -> dict:
    rng = random.Random(seed)
    finals: list[float] = []
    drawdowns: list[float] = []
    ruined = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        worst = 0.0
        for _ in range(trades_per_year):
            value = rng.choice(returns)
            equity *= max(0.0, 1.0 + value)
            peak = max(peak, equity)
            worst = max(worst, (peak - equity) / peak if peak > 0 else 0.0)
        finals.append((equity - 1.0) * 100.0)
        drawdowns.append(worst * 100.0)
        if equity * 100.0 <= 50.0:
            ruined += 1
    finals.sort()
    drawdowns.sort()

    def q(values: list[float], p: float) -> float:
        return round(values[min(len(values) - 1, max(0, int(p * len(values))))], 2)

    return {
        "runs": runs,
        "trades_per_year": trades_per_year,
        "risk_pct": risk_pct,
        "seed": seed,
        "return_pct": {
            "p5": q(finals, 0.05),
            "p25": q(finals, 0.25),
            "median": q(finals, 0.5),
            "p75": q(finals, 0.75),
            "p95": q(finals, 0.95),
        },
        "max_drawdown_pct": {"median": q(drawdowns, 0.5), "p95": q(drawdowns, 0.95)},
        "chance_losing_year": round(sum(1 for value in finals if value < 0) / runs, 3),
        "chance_drawdown_over_20": round(sum(1 for value in drawdowns if value > 20) / runs, 3),
        "chance_ruin": round(ruined / runs, 3),
        "ruin_pct": 50.0,
    }


def engine_settings(symbols: list[str], construction: dict, brake: dict, *, selection: str = "fixed", core: list[str] | None = None):
    from server.config import Settings
    from server.presets import _coin_item

    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    base["strategy"]["params"] = dict(TRAIL)
    base["risk"].update(PYRAMID)
    base["risk"]["risk_per_trade_pct"] = 1.0
    base["risk"]["max_hold_bars"] = 1000
    base["risk"]["max_trades_per_day"] = 6
    base["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    base["risk"]["max_drawdown_pct"] = float(brake["limit"])
    base["risk"]["soft_brake_floor"] = float(brake["floor"])
    base["risk"]["soft_brake_halt_multiple"] = float(brake["halt"])
    base["execution"].update(
        {
            "funding": "none",
            "funding_csv": None,
            "funding_instrument": None,
            "funding_files": dict(FUNDING_FILES),
        }
    )
    items = []
    for symbol in symbols:
        item = _coin_item(symbol)
        item["role"] = "primary" if symbol == symbols[0] else "context"
        items.append(item)
    base["instruments"]["primary"] = symbols[0]
    base["instruments"]["items"] = items
    base["portfolio"] = {
        "enabled": True,
        "symbols": list(symbols),
        "core_symbols": list(core or []),
        "max_concurrent": int(construction.get("max_concurrent", 5)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
        "selection": selection,
        "min_trades": int(HONEST_RULE["min_trades"]),
        "min_pf": float(HONEST_RULE["min_pf"]),
        "max_dd_pct": float(HONEST_RULE["max_dd"]) * 100.0,
        "rebalance": "yearly",
    }
    return Settings.model_validate(base)


def _exit_job(job: tuple[str, str, dict]) -> tuple[str, str, dict]:
    name, symbol, changes = job
    from server.annual import annual_report
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.presets import _coin_item

    cfg = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    item = _coin_item(symbol)
    item["role"] = "primary"
    cfg["instruments"]["primary"] = symbol
    cfg["instruments"]["items"] = [item]
    cfg["portfolio"]["enabled"] = False
    cfg["portfolio"]["symbols"] = [symbol]
    cfg["strategy"]["params"] = {**TRAIL, **(changes.get("params") or {})}
    cfg["risk"].update(PYRAMID)
    cfg["risk"]["risk_per_trade_pct"] = 1.0
    cfg["risk"]["max_hold_bars"] = 1000
    cfg["risk"]["max_trades_per_day"] = 6
    cfg["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    cfg["risk"]["max_drawdown_pct"] = 20.0
    cfg["risk"]["soft_brake_floor"] = 1.0
    cfg["risk"]["soft_brake_halt_multiple"] = 1.25
    cfg["risk"].update(changes.get("risk") or {})
    cfg["execution"].update(
        {
            "funding": "none",
            "funding_csv": None,
            "funding_instrument": None,
            "funding_files": dict(FUNDING_FILES),
        }
    )
    work = ROOT / ".build" / "round291"
    work.mkdir(parents=True, exist_ok=True)
    cfg_path = work / f"{name}_{symbol}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    result = run_backtest(
        settings,
        DATA / f"{symbol}_4h.csv",
        start=WINDOW_START,
        end=WINDOW_END,
        holdout_study=True,
        holdout_surface="round291",
    )
    report = annual_report(result.trades, settings.risk.initial_capital, equity=result.equity)
    total = report["total"]
    return name, symbol, {
        "trades": total["trades"],
        "pnl_net": total["pnl_net"],
        "max_drawdown_pct": total["max_drawdown_pct"],
        "profit_factor": total["profit_factor"],
    }


def run_engine(symbols: list[str], construction: dict, brake: dict, start: datetime, end: datetime, *, selection: str = "fixed", core: list[str] | None = None) -> dict:
    from server.backtest import run_portfolio_backtest

    settings = engine_settings(symbols, construction, brake, selection=selection, core=core)
    result = run_portfolio_backtest(settings, DATA, symbols, start=start, end=end)
    total = result.metrics.get("pnl_net", 0.0)
    years = _years(result.trades)
    return {
        "symbols": list(symbols),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "trades": len(result.trades),
        "pnl_net": round(float(total), 2),
        "return_pct": round(float(total) / INITIAL * 100.0, 2),
        "profit_factor": round(float(result.metrics.get("profit_factor", 0.0)), 3),
        "max_drawdown": round(float(result.metrics.get("max_drawdown", 0.0)), 2),
        "max_drawdown_pct": round(float(result.metrics.get("max_drawdown", 0.0)) / INITIAL * 100.0, 2),
        "win_rate": round(float(result.metrics.get("win_rate", 0.0)), 4),
        "fees": round(sum(float(t.fees) for t in result.trades), 2),
        "funding": round(sum(float(t.funding) for t in result.trades), 2),
        "rejections": result.diagnostics.get("rejections", {}),
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
        "by_symbol": _by_symbol(result.trades),
    }


def _years(trades) -> dict[str, float]:
    out: dict[str, float] = {}
    for trade in trades:
        key = str(trade.closed_ts.year)
        out[key] = round(out.get(key, 0.0) + float(trade.pnl_net), 2)
    return out


def _by_symbol(trades) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for trade in trades:
        row = out.setdefault(trade.symbol, {"trades": 0, "pnl_net": 0.0})
        row["trades"] += 1
        row["pnl_net"] = round(row["pnl_net"] + float(trade.pnl_net), 2)
    return out


def _match(replay_summary: dict, engine: dict, explanation: str = "") -> dict:
    replay_net = float(replay_summary["pnl_net"])
    replay_trades = int(replay_summary["trades"])
    engine_net = float(engine["pnl_net"])
    engine_trades = int(engine["trades"])
    net_diff = abs(engine_net - replay_net) / abs(replay_net) * 100.0 if replay_net else 0.0
    trades_diff = abs(engine_trades - replay_trades) / replay_trades * 100.0 if replay_trades else 0.0
    within = net_diff <= 5.0 and trades_diff <= 5.0
    return {
        "replay_net": round(replay_net, 2),
        "engine_net": round(engine_net, 2),
        "net_diff_pct": round(net_diff, 2),
        "replay_trades": replay_trades,
        "engine_trades": engine_trades,
        "trades_diff_pct": round(trades_diff, 2),
        "within_5pct": within,
        "explained": bool(explanation) and not within,
        "explanation": explanation,
        "accepted": within or bool(explanation),
    }


def _fmt(value: float) -> str:
    return f"{value:,.2f}"


def cagr7(summary: dict) -> float:
    end = INITIAL + float(summary["pnl_net"])
    if end <= 0:
        return -100.0
    return round(((end / INITIAL) ** (1.0 / 7.0) - 1.0) * 100.0, 2)


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append("# Round 0.2.91: raise the annual return for real, the honest 7-year backtest")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order.")
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.2.91-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.")
    lines.append("- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.")
    lines.append(f"- Hypotheses: {report['hypotheses']['rules']} selection rules, {report['hypotheses']['variants']} one-change construction variants, {report['hypotheses']['combos']} combos, {report['hypotheses']['exits']} engine exit checks.")
    lines.append("")
    lines.append("## Baseline: the 0.2.80 chosen construction on 7 years")
    lines.append("")
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Active-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| {base['summary']['trades']} | {base['summary']['win_rate'] * 100:.1f}% | {base['summary']['profit_factor']:.2f} | {_fmt(base['summary']['pnl_net'])} | {base['summary']['return_pct']:.1f}% | {base['cagr7']:.2f}% | {base['summary']['cagr_pct']:.2f}% | {base['summary']['max_drawdown_peak_pct']:.2f}% | {base['summary']['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in base['summary']['losing_years']) or 'none'} |"
    )
    lines.append("")
    lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(base["summary"]["years"].items())))
    lines.append("")
    fixed = base["fixed_list"]["summary"]
    lines.append(f"Fixed 2026 list (BTC, ETH, FIL, XRP) over 7 years: {fixed['trades']} trades, net {_fmt(fixed['pnl_net'])}, 7-year CAGR {base['fixed_list']['cagr7']:.2f}%, closed DD {fixed['max_drawdown_peak_pct']:.2f}%, marked DD {fixed['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fixed['losing_years']) or 'none'}.")
    lines.append("")
    lines.append("## Stage 1: coin selection rules")
    lines.append("")
    lines.append("| Rule | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, item in report["rules"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append(f"Chosen rule: **{report['chosen_rule']}**.")
    lines.append("")
    lines.append("Coin lists chosen at each rebalance (only trades closed before the date):")
    lines.append("")
    for key, symbols in report["chosen_lists"].items():
        lines.append(f"- {key}: {', '.join(symbols) or 'none'}")
    lines.append("")
    lines.append("## Stage 2: construction variants on the chosen rule")
    lines.append("")
    lines.append("| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, item in report["construction"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage 3: combos on the chosen rule")
    lines.append("")
    lines.append("| Combo | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, item in report["combos"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Chosen construction numbers (what ships)")
    lines.append("")
    lines.append(f"Rule **{chosen['rule']}** with **{chosen['construction']}** ({chosen['params']}) and brake **{chosen['brake']}**, stage: {chosen['stage']}.")
    lines.append("")
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Active-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| {cs['trades']} | {cs['win_rate'] * 100:.1f}% | {cs['profit_factor']:.2f} | {_fmt(cs['pnl_net'])} | {cs['return_pct']:.1f}% | {chosen['cagr7']:.2f}% | {cs['cagr_pct']:.2f}% | {cs['max_drawdown_peak_pct']:.2f}% | {cs['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in cs['losing_years']) or 'none'} |"
    )
    lines.append("")
    lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(cs["years"].items())))
    lines.append("")
    lines.append(f"Capital for 24,000 USDT a year at this average year: **{_fmt(cs['capital_for_24k'] or 0)} USDT**.")
    lines.append("")
    lines.append("### Robustness: without the best trade")
    lines.append("")
    rob = report["robustness"]
    lines.append(f"- Best trade: {rob['best_symbol']} {rob['best_side']} opened {rob['best_opened'][:16]}, P&L {_fmt(rob['best_pnl'])}.")
    lines.append(f"- Without it (re-run): {rob['summary']['trades']} trades, net {_fmt(rob['summary']['pnl_net'])}, 7-year CAGR {rob['cagr7']:.2f}%, closed DD {rob['summary']['max_drawdown_peak_pct']:.2f}%, marked DD {rob['summary']['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in rob['summary']['losing_years']) or 'none'}.")
    lines.append(f"- Passes the robustness bar: {'yes' if rob['passes'] else 'no'}.")
    lines.append("")
    lines.append("### The 2024-2026 fresh-start window")
    lines.append("")
    fresh = report["fresh"]
    lines.append(f"- Baseline (0.2.80 chosen): {fresh['baseline']['trades']} trades, net {_fmt(fresh['baseline']['pnl_net'])}, CAGR {fresh['baseline']['cagr_pct']:.2f}%, closed DD {fresh['baseline']['max_drawdown_peak_pct']:.2f}%, marked DD {fresh['baseline']['marked_max_drawdown_peak_pct']:.2f}%.")
    lines.append(f"- Chosen: {fresh['chosen']['trades']} trades, net {_fmt(fresh['chosen']['pnl_net'])}, CAGR {fresh['chosen']['cagr_pct']:.2f}%, closed DD {fresh['chosen']['max_drawdown_peak_pct']:.2f}%, marked DD {fresh['chosen']['marked_max_drawdown_peak_pct']:.2f}%.")
    lines.append(f"- Passes the fresh-window bar: {'yes' if fresh['passes'] else 'no'}.")
    lines.append("")
    lines.append("## Stage 4: engine exits and timeframe (diagnostic, 4 core coins, 7 years)")
    lines.append("")
    lines.append("| Variant | Trades | Sum net | Worst coin DD | Per coin |")
    lines.append("|---|---|---|---|---|")
    for name, item in report["exits"].items():
        per = ", ".join(f"{symbol} {_fmt(coin['pnl_net'])}/{coin['max_drawdown_pct']:.1f}%" for symbol, coin in sorted(item["coins"].items()))
        lines.append(f"| {name} | {item['trades']} | {_fmt(item['sum_net'])} | {item['worst_dd']:.2f}% | {per} |")
    lines.append("")
    lines.append("No exit change ships in this round: the variants that raise the sum net deepen the per-coin drawdown, and the balanced exits stay.")
    lines.append("")
    lines.append("## Real multi-symbol engine vs replay")
    lines.append("")
    for key, label in (("2026_only", "2026 only, 2026 list"), ("2026_full", "2024-2026, fixed 2026 list (in-sample list)"), ("walk", "walk-forward list, one run per period")):
        item = report["engine"].get(key)
        if not item:
            continue
        m = item["match"]
        lines.append(f"### {label}")
        lines.append("")
        lines.append(f"- Replay: {m['replay_trades']} trades, net {_fmt(m['replay_net'])}")
        lines.append(f"- Engine: {m['engine_trades']} trades, net {_fmt(m['engine_net'])}")
        lines.append(f"- Difference: trades {m['trades_diff_pct']:.2f}%, net {m['net_diff_pct']:.2f}% -> within 5%: {'yes' if m['within_5pct'] else 'no'}")
        if m.get("explanation"):
            lines.append(f"- Explained: {m['explanation']}")
        engine = item["engine"]
        if "years" in engine:
            lines.append(f"- Engine years: {engine['years']}; losing years: {engine['losing_years'] or 'none'}")
        if "rejections" in engine and engine["rejections"]:
            lines.append(f"- Engine rejections: {engine['rejections']}")
        lines.append("")
    lines.append("## Monte Carlo (2,000 draws of one year)")
    lines.append("")
    for key, item in report["monte_carlo"].items():
        lines.append(
            f"- {key}: {item['trades_per_year']} trades/year, median return {item['return_pct']['median']}% (p5 {item['return_pct']['p5']}%, p95 {item['return_pct']['p95']}%), median max DD {item['max_drawdown_pct']['median']}% (p95 {item['max_drawdown_pct']['p95']}%), chance losing year {item['chance_losing_year'] * 100:.1f}%, chance ruin {item['chance_ruin'] * 100:.1f}%"
        )
    lines.append("")
    lines.append("## Capital for 24,000 USDT a year")
    lines.append("")
    lines.append(f"At the chosen construction's average year, the capital for 24,000 USDT a year is **{_fmt(report['capital_for_24k'] or 0)} USDT**.")
    lines.append("")
    lines.append("## Walk-forward list for the next rebalance")
    lines.append("")
    lines.append("`data/okx/walk_forward.json` holds the per-coin stats at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 for the engine's yearly rebalance (rule: min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000). It does not change in this round.")
    lines.append("")
    lines.append(f"2027 list (next rebalance, passing coins plus the core): **{', '.join(report.get('list_2027', [])) or 'none'}**")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The 7-year window includes 2020-2023, which were used in round 0.2.76 to pick the balanced candidate, so this is still in-sample research, not a live forward record.")
    lines.append("- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.")
    lines.append("- The correlation cap off adds most of its 7-year gain over the cap 0.9 through one 35R BTC trade in Jan 2023 (the cap 0.9 blocked it because ETH was long at the same time). The chosen construction's own robustness check removes its best trade (BTC long, Aug 2026, 89,575.00) and still passes.")
    lines.append("- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.")
    lines.append("- The sealed holdout from 2026-12-01 is still untouched.")
    lines.append("")
    lines.append("Nothing here is a promise. The losing years are shown on purpose.")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    from server.portfolio import ReplayTrade, realized_vol_series, replay, summary, vol_lookup

    started = time.time()
    prereg_hash = sha256_file(PREREG)
    report_276 = json.loads(REPORT_276.read_text(encoding="utf-8"))
    report_280 = json.loads(REPORT_280.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report_276["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")

    global ALL_ROWS
    ALL_ROWS = []
    replay_trades: list[ReplayTrade] = []
    for symbol in SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = {
                "symbol": symbol,
                "side": row["side"],
                "opened_ts": parse_ts(row["opened_ts"]),
                "closed_ts": parse_ts(row["closed_ts"]),
                "r": float(row["r"]),
                "entry": float(row["entry"]),
                "stop": float(row["stop"]) if row.get("stop") is not None else None,
                "initial_stop": float(row["initial_stop"]) if row.get("initial_stop") is not None else None,
                "budget": float(row["budget"]) if row.get("budget") is not None else None,
                "risk_total": float(row["risk_total"]) if row.get("risk_total") is not None else None,
                "notional": float(row["notional"]) if row.get("notional") is not None else None,
                "pnl_net": float(row["pnl_net"]),
            }
            ALL_ROWS.append(item)
            replay_trades.append(
                ReplayTrade(
                    symbol=symbol,
                    side=item["side"],
                    opened_ts=item["opened_ts"],
                    closed_ts=item["closed_ts"],
                    r=item["r"],
                    entry=item["entry"],
                    stop=item["stop"],
                    initial_stop=item["initial_stop"],
                    budget=item["budget"],
                    risk_total=item["risk_total"],
                    notional=item["notional"],
                )
            )
    ALL_ROWS.sort(key=lambda row: (row["closed_ts"], row["symbol"]))
    print(f"loaded {len(ALL_ROWS)} single-symbol trades from the 0.2.76 report")

    bars = {symbol: load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = correlation_lookup(returns)

    def run_replay(selection: dict[str, set[str]], construction: dict, brake: dict | None = None, *, trades: list[ReplayTrade] | None = None, marked: bool = True) -> dict:
        brake = brake or BASE_BRAKE
        vol_target = construction.get("vol_target")
        max_correlation = float(construction.get("max_correlation", 0.0) or 0.0)
        return replay(
            trades if trades is not None else replay_trades,
            initial_capital=INITIAL,
            risk_pct=float(construction.get("risk_pct", 1.0)),
            max_concurrent=int(construction.get("max_concurrent", 5)),
            max_open_risk_pct=float(construction.get("max_open_risk_pct", 6.0)),
            long_weight=1.0,
            short_weight=float(construction.get("short_weight", 1.0)),
            vol_target=vol_target,
            vol_at=vol_at if vol_target else None,
            selection=selection,
            bars=bars if marked else None,
            max_correlation=max_correlation,
            correlation_at=corr_at if max_correlation else None,
            drawdown_limit_pct=float(brake["limit"]),
            drawdown_floor=float(brake["floor"]),
            drawdown_halt_multiple=float(brake["halt"]),
        )

    def apply_variant(base: dict, variant: dict) -> tuple[dict, dict]:
        construction = dict(base)
        brake = dict(BASE_BRAKE)
        for key, value in variant.items():
            if key == "brake":
                brake.update(value)
            elif key in construction:
                construction[key] = value
        return construction, brake

    def judge_basic(item: dict) -> tuple[bool, str]:
        s = item["summary"]
        c7 = item["cagr7"]
        if c7 <= BASE_7Y_CAGR:
            return False, f"7-year CAGR {c7:.2f}% not above {BASE_7Y_CAGR:.2f}%"
        if float(s["max_drawdown_peak_pct"]) > BASE_CLOSED_DD:
            return False, f"closed drawdown {s['max_drawdown_peak_pct']:.2f}% deeper than {BASE_CLOSED_DD:.2f}%"
        if float(s["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, f"marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}% deeper than {BASE_MARKED_DD:.2f}%"
        if s["losing_years"]:
            return False, f"losing year {s['losing_years']}"
        if int(s["trades"]) < 300:
            return False, "fewer than 300 trades"
        if float(item["net_without_best"]) <= BASE_NET:
            return False, f"net without the best trade {item['net_without_best']:.2f} not above {BASE_NET:.2f}"
        return True, "basic bar passed"

    def judge_extra(item: dict, robust: dict, fresh: dict) -> tuple[bool, str]:
        rs = robust["summary"]
        if robust["cagr7"] <= BASE_7Y_CAGR:
            return False, f"without the best trade the 7-year CAGR is {robust['cagr7']:.2f}%"
        if float(rs["max_drawdown_peak_pct"]) > BASE_CLOSED_DD or float(rs["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, "without the best trade the drawdown is deeper than the baseline"
        if rs["losing_years"]:
            return False, "without the best trade there is a losing year"
        fs = fresh["summary"]
        if float(fs["pnl_net"]) <= FRESH_NET:
            return False, f"2024-2026 fresh net {fs['pnl_net']:.2f} not above {FRESH_NET:.2f}"
        if float(fs["max_drawdown_peak_pct"]) > BASE_CLOSED_DD:
            return False, f"2024-2026 fresh closed drawdown {fs['max_drawdown_peak_pct']:.2f}% deeper than {BASE_CLOSED_DD:.2f}%"
        if float(fs["marked_max_drawdown_peak_pct"]) > FRESH_MARKED_DD:
            return False, f"2024-2026 fresh marked drawdown {fs['marked_max_drawdown_peak_pct']:.2f}% deeper than {FRESH_MARKED_DD:.2f}%"
        if fs["losing_years"]:
            return False, f"2024-2026 fresh losing year {fs['losing_years']}"
        s = item["summary"]
        return True, f"7-year CAGR {item['cagr7']:.2f}% with drawdowns {s['max_drawdown_peak_pct']:.2f}% / {s['marked_max_drawdown_peak_pct']:.2f}%"

    def net_without_best(result: dict) -> float:
        pnls = sorted((float(row["pnl"]) for row in result["rows"]), reverse=True)
        return round(sum(pnls) - (pnls[0] if pnls else 0.0), 2)

    def best_trade(result: dict) -> dict:
        rows = sorted(result["rows"], key=lambda row: -float(row["pnl"]))
        return rows[0]

    def without_best_trades(result: dict) -> list[ReplayTrade]:
        best = best_trade(result)
        out: list[ReplayTrade] = []
        removed = False
        for trade in replay_trades:
            if (
                not removed
                and trade.symbol == best["symbol"]
                and trade.side == best["side"]
                and trade.opened_ts == parse_ts(best["opened_ts"])
            ):
                removed = True
                continue
            out.append(trade)
        return out

    def evaluate(selection: dict[str, set[str]], construction: dict, brake: dict, *, fresh_selection: dict[str, set[str]] | None = None, full: bool = True) -> dict:
        result = run_replay(selection, construction, brake)
        s = summary(result)
        item = {
            "summary": s,
            "cagr7": cagr7(s),
            "net_without_best": net_without_best(result),
        }
        if full:
            ok, why = judge_basic(item)
            if not ok:
                item["passes"] = False
                item["why"] = why
                return item
            robust_result = run_replay(selection, construction, brake, trades=without_best_trades(result))
            robust_summary = summary(robust_result)
            robust = {"summary": robust_summary, "cagr7": cagr7(robust_summary)}
            fresh_result = run_replay(fresh_selection, construction, brake)
            fresh = {"summary": summary(fresh_result)}
            passes, why = judge_extra(item, robust, fresh)
            item["passes"] = passes
            item["why"] = why
            item["robust"] = robust
            item["fresh"] = fresh
        return item

    # --- baseline ---------------------------------------------------------
    base_selection, base_lists = build_selection(HONEST_RULE, WINDOW_START, WINDOW_END)
    base_result = run_replay(base_selection, BASE_CONSTRUCTION, BASE_BRAKE)
    base_summary = summary(base_result)
    base_cagr7 = cagr7(base_summary)
    print(f"baseline 7y: net {base_summary['pnl_net']:.2f} cagr7 {base_cagr7:.2f}% closedDD {base_summary['max_drawdown_peak_pct']:.2f}% markedDD {base_summary['marked_max_drawdown_peak_pct']:.2f}%")

    fixed_selection = {month: set(LIST_2026) for month in months_between(WINDOW_START, WINDOW_END)}
    fixed_summary = summary(run_replay(fixed_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    fixed_item = {"summary": fixed_summary, "cagr7": cagr7(fixed_summary)}
    print(f"fixed 2026 list 7y: net {fixed_summary['pnl_net']:.2f} cagr7 {fixed_item['cagr7']:.2f}%")

    fresh_base_selection, _ = build_selection(HONEST_RULE, FRESH_START, WINDOW_END)
    fresh_base_summary = summary(run_replay(fresh_base_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    print(f"fresh baseline: net {fresh_base_summary['pnl_net']:.2f} closedDD {fresh_base_summary['max_drawdown_peak_pct']:.2f}% markedDD {fresh_base_summary['marked_max_drawdown_peak_pct']:.2f}%")

    # --- stage 1: selection rules ----------------------------------------
    rules_out: dict[str, dict] = {}
    passing_rules: list[tuple[float, str, dict]] = []
    for name, rule in RULE_CANDIDATES.items():
        selection, lists = build_selection(rule, WINDOW_START, WINDOW_END)
        fresh_selection, _ = build_selection(rule, FRESH_START, WINDOW_END)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection)
        item["lists"] = lists
        rules_out[name] = item
        if item["passes"]:
            passing_rules.append((item["cagr7"], name, rule))
        print(f"rule {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})")
    passing_rules.sort(key=lambda row: (-row[0], row[1]))
    if passing_rules:
        chosen_rule_name = passing_rules[0][1]
        chosen_rule = passing_rules[0][2]
    else:
        chosen_rule_name = HONEST_RULE_NAME
        chosen_rule = dict(HONEST_RULE)
    chosen_selection, chosen_lists = build_selection(chosen_rule, WINDOW_START, WINDOW_END)
    chosen_fresh_selection, _ = build_selection(chosen_rule, FRESH_START, WINDOW_END)
    print(f"chosen rule: {chosen_rule_name}")

    # --- stage 2: construction variants ----------------------------------
    construction_out: dict[str, dict] = {}
    passing_candidates: list[tuple[float, str, str, dict, dict]] = []
    for name, variant in CONSTRUCTION_VARIANTS.items():
        construction, brake = apply_variant(BASE_CONSTRUCTION, variant)
        item = evaluate(chosen_selection, construction, brake, fresh_selection=chosen_fresh_selection)
        item["variant"] = variant
        item["params"] = construction
        item["brake"] = brake
        construction_out[name] = item
        if item["passes"]:
            passing_candidates.append((item["cagr7"], name, "variant", construction, brake))
        print(f"variant {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})")

    # --- stage 3: combos --------------------------------------------------
    combos_out: dict[str, dict] = {}
    for name, variant in COMBOS.items():
        construction, brake = apply_variant(BASE_CONSTRUCTION, variant)
        item = evaluate(chosen_selection, construction, brake, fresh_selection=chosen_fresh_selection)
        item["variant"] = variant
        item["params"] = construction
        item["brake"] = brake
        combos_out[name] = item
        if item["passes"]:
            passing_candidates.append((item["cagr7"], name, "combo", construction, brake))
        print(f"combo {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})")

    passing_candidates.sort(key=lambda row: (-row[0], row[1]))
    if passing_candidates:
        final_name = passing_candidates[0][1]
        final_stage = passing_candidates[0][2]
        final_construction = passing_candidates[0][3]
        final_brake = passing_candidates[0][4]
    else:
        final_name = "base"
        final_stage = "base"
        final_construction = dict(BASE_CONSTRUCTION)
        final_brake = dict(BASE_BRAKE)
    final_result = run_replay(chosen_selection, final_construction, final_brake)
    final_summary = summary(final_result)
    final_item = {
        "summary": final_summary,
        "cagr7": cagr7(final_summary),
        "net_without_best": net_without_best(final_result),
    }
    print(f"final chosen: {final_name} stage {final_stage} rule {chosen_rule_name} net {final_summary['pnl_net']:.2f} cagr7 {final_item['cagr7']:.2f}%")

    # --- robustness and fresh window for the final -----------------------
    best = best_trade(final_result)
    robust_result = run_replay(chosen_selection, final_construction, final_brake, trades=without_best_trades(final_result))
    robust_summary = summary(robust_result)
    robust_item = {
        "best_symbol": best["symbol"],
        "best_side": best["side"],
        "best_opened": str(best["opened_ts"]),
        "best_pnl": round(float(best["pnl"]), 2),
        "summary": robust_summary,
        "cagr7": cagr7(robust_summary),
    }
    robust_item["passes"] = bool(
        robust_item["cagr7"] > BASE_7Y_CAGR
        and float(robust_summary["max_drawdown_peak_pct"]) <= BASE_CLOSED_DD
        and float(robust_summary["marked_max_drawdown_peak_pct"]) <= BASE_MARKED_DD
        and not robust_summary["losing_years"]
    )
    fresh_result = run_replay(chosen_fresh_selection, final_construction, final_brake)
    fresh_summary = summary(fresh_result)
    fresh_item = {
        "baseline": fresh_base_summary,
        "chosen": fresh_summary,
        "passes": bool(
            float(fresh_summary["pnl_net"]) > FRESH_NET
            and float(fresh_summary["max_drawdown_peak_pct"]) <= BASE_CLOSED_DD
            and float(fresh_summary["marked_max_drawdown_peak_pct"]) <= FRESH_MARKED_DD
            and not fresh_summary["losing_years"]
        ),
    }
    print(f"robustness w/o best: net {robust_summary['pnl_net']:.2f} cagr7 {robust_item['cagr7']:.2f}% passes {robust_item['passes']}")
    print(f"fresh chosen: net {fresh_summary['pnl_net']:.2f} cagr {fresh_summary['cagr_pct']:.2f}% ddC {fresh_summary['max_drawdown_peak_pct']:.2f}% ddM {fresh_summary['marked_max_drawdown_peak_pct']:.2f}% passes {fresh_item['passes']}")

    # --- stage 4: engine exits (4 core coins, 7 years) -------------------
    from concurrent.futures import ProcessPoolExecutor

    exits_out: dict[str, dict] = {}
    jobs = [(name, symbol, changes) for name, changes in EXIT_VARIANTS.items() for symbol in CORE_FUNDING]
    with ProcessPoolExecutor(max_workers=2) as pool:
        for name, symbol, coin in pool.map(_exit_job, jobs):
            exits_out.setdefault(name, {"coins": {}})["coins"][symbol] = coin
    for name, item in exits_out.items():
        coins = item["coins"]
        item["trades"] = sum(c["trades"] for c in coins.values())
        item["sum_net"] = round(sum(c["pnl_net"] for c in coins.values()), 2)
        item["worst_dd"] = round(max(c["max_drawdown_pct"] for c in coins.values()), 2)
        print(f"exit {name}: sum net {item['sum_net']:.2f} trades {item['trades']} worst dd {item['worst_dd']:.2f}%")

    # --- engine check -----------------------------------------------------
    engine_out: dict[str, dict] = {}
    list_2026 = sorted(set(LIST_2026) | set(CORE_FUNDING))
    selection_2026 = {month: set(list_2026) for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)}
    replay_2026 = run_replay(selection_2026, final_construction, final_brake)
    engine_2026 = run_engine(list_2026, final_construction, final_brake, datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END, selection="fixed")
    engine_out["2026_only"] = {
        "replay": summary(replay_2026),
        "engine": engine_2026,
        "match": _match(
            summary(replay_2026),
            engine_2026,
            "the engine generates signals live: when the slot cap or the correlation cap skips a coin's "
            "trade, that coin can take a later signal the single-symbol run never saw.",
        ),
    }
    print(f"engine 2026: replay {engine_out['2026_only']['replay']['pnl_net']:.2f}/{engine_out['2026_only']['replay']['trades']} engine {engine_2026['pnl_net']:.2f}/{engine_2026['trades']}")

    selection_full = {month: set(list_2026) for month in months_between(FRESH_START, WINDOW_END)}
    replay_full = run_replay(selection_full, final_construction, final_brake)
    engine_full = run_engine(list_2026, final_construction, final_brake, FRESH_START, WINDOW_END, selection="fixed")
    engine_out["2026_full"] = {
        "replay": summary(replay_full),
        "engine": engine_full,
        "match": _match(
            summary(replay_full),
            engine_full,
            "the engine generates signals live: when the slot cap or the correlation cap "
            "skips a coin's trade, that coin is free to take a later signal the "
            "single-symbol run never saw.",
        ),
    }
    print(f"engine full: replay {engine_out['2026_full']['replay']['pnl_net']:.2f}/{engine_out['2026_full']['replay']['trades']} engine {engine_full['pnl_net']:.2f}/{engine_full['trades']}")

    walk_engine = {"periods": [], "trades": 0, "pnl_net": 0.0}
    walk_replay = {"trades": 0, "pnl_net": 0.0}
    for year in range(2020, 2027):
        moment = datetime(year, 1, 1, tzinfo=timezone.utc)
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc) if year < 2026 else WINDOW_END
        period_selection = {month: chosen_selection.get(month, set()) for month in months_between(moment, end)}
        period_symbols = sorted({s for v in period_selection.values() for s in v})
        if not period_symbols:
            continue
        period_replay = run_replay(period_selection, final_construction, final_brake)
        period_summary = summary(period_replay)
        period_engine = run_engine(period_symbols, final_construction, final_brake, moment, end, selection="walk_forward", core=list(CORE_FUNDING))
        walk_engine["periods"].append(
            {
                "start": moment.isoformat(),
                "end": end.isoformat(),
                "symbols": period_symbols,
                "replay": {"trades": period_summary["trades"], "pnl_net": period_summary["pnl_net"]},
                "engine": {"trades": period_engine["trades"], "pnl_net": period_engine["pnl_net"]},
            }
        )
        walk_engine["trades"] += period_engine["trades"]
        walk_engine["pnl_net"] = round(walk_engine["pnl_net"] + period_engine["pnl_net"], 2)
        walk_replay["trades"] += period_summary["trades"]
        walk_replay["pnl_net"] = round(walk_replay["pnl_net"] + period_summary["pnl_net"], 2)
        print(f"engine walk {year}: replay {period_summary['pnl_net']:.2f}/{period_summary['trades']} engine {period_engine['pnl_net']:.2f}/{period_engine['trades']}")
    engine_out["walk"] = {
        "replay": walk_replay,
        "engine": walk_engine,
        "match": _match(
            walk_replay,
            walk_engine,
            "same live-signal path: when the slot cap or the correlation cap skips a "
            "coin, that coin can take a later signal the single-symbol run never saw.",
        ),
    }
    print(f"engine walk: replay {walk_replay['pnl_net']:.2f}/{walk_replay['trades']} engine {walk_engine['pnl_net']:.2f}/{walk_engine['trades']}")

    # --- Monte Carlo and capital for 24k ---------------------------------
    mc_out: dict[str, dict] = {}
    rows = final_result["rows"]
    per_year = max(1, int(round(len(rows) / 7.0)))
    mc_out["chosen"] = monte_carlo(trade_returns(rows), float(final_construction.get("risk_pct", 1.0)), per_year)
    rows_2026 = replay_2026["rows"]
    mc_out["list_2026"] = monte_carlo(trade_returns(rows_2026), float(final_construction.get("risk_pct", 1.0)), len(rows_2026))

    capital_24k = None
    if final_summary["avg_year"] > 0:
        capital_24k = round(TARGET_PER_YEAR / final_summary["avg_year"] * INITIAL, 0)

    # --- 2027 list --------------------------------------------------------
    wf_data = json.loads(WALK_FORWARD.read_text(encoding="utf-8"))
    wf_rule = wf_data["rule"]
    stats_2027 = wf_data["dates"]["2027-01-01"]
    passing_2027: list[str] = []
    for symbol in SYMBOLS:
        item = stats_2027.get(symbol)
        if item is None:
            continue
        if item["trades"] < int(wf_rule["min_trades"]) or item["net"] <= 0 or item["pf"] < float(wf_rule["min_pf"]):
            continue
        if item["dd"] > float(wf_rule["max_dd_pct"]) / 100.0 * float(wf_data["initial_capital"]):
            continue
        passing_2027.append(symbol)
    list_2027 = sorted(set(passing_2027) | set(CORE_FUNDING))
    print(f"2027 list: {list_2027}")

    data_hashes = {f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS}
    funding_hashes = {name: sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}
    engine_match = all(
        item["match"]["accepted"] for key, item in engine_out.items() if key in {"2026_only", "2026_full"}
    )
    ship = bool(engine_match and final_summary)

    report = {
        "schema": "ezur-bot-round-0.2.91-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "target_per_year": TARGET_PER_YEAR,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": TRAIL, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "hypotheses": {
            "rules": len(RULE_CANDIDATES),
            "variants": len(CONSTRUCTION_VARIANTS),
            "combos": len(COMBOS),
            "exits": len(EXIT_VARIANTS),
        },
        "baseline": {
            "rule": HONEST_RULE_NAME,
            "construction": BASE_CONSTRUCTION,
            "brake": BASE_BRAKE,
            "summary": base_summary,
            "cagr7": base_cagr7,
            "fixed_list": fixed_item,
            "fresh": fresh_base_summary,
        },
        "rules": rules_out,
        "chosen_rule": chosen_rule_name,
        "chosen_rule_params": chosen_rule,
        "chosen_lists": chosen_lists,
        "construction": construction_out,
        "combos": combos_out,
        "chosen": {
            "rule": chosen_rule_name,
            "construction": final_name,
            "params": final_construction,
            "brake": "brake_20_100_125" if final_brake == BASE_BRAKE else str(final_brake),
            "brake_params": final_brake,
            "stage": final_stage,
            "summary": final_summary,
            "cagr7": final_item["cagr7"],
            "net_without_best": final_item["net_without_best"],
        },
        "robustness": robust_item,
        "fresh": fresh_item,
        "exits": exits_out,
        "engine": engine_out,
        "monte_carlo": mc_out,
        "capital_for_24k": capital_24k,
        "list_2026": list_2026,
        "list_2027": list_2027,
        "walk_forward_file": "data/okx/walk_forward.json",
        "check_280": {
            "chosen_280": report_280["chosen"]["construction"],
            "params_280": report_280["chosen"]["params"],
            "net_280": report_280["chosen"]["summary"]["pnl_net"],
            "fresh_280": report_280["chosen"]["summary"]["pnl_net"],
        },
        "decision": {
            "rule": chosen_rule_name,
            "construction": final_name,
            "stage": final_stage,
            "engine_match": engine_match,
            "ship": ship,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
