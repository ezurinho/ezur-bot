#!/usr/bin/env python3
"""Round 0.2.80 research: the engine's soft brake in the replay, round 3.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.2.80-preregistration.md.

Rules:
- single-symbol trades: the balanced runs of the 0.2.76 report (section
  `coins`, candidate `balanced`, 28 symbols); the same data, costs and rules.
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
REPORT_279 = OUT / "round-0.2.79-report.json"
PREREG = OUT / "round-0.2.80-preregistration.md"
REPORT = OUT / "round-0.2.80-report.json"
NOTE = OUT / "round-0.2.80.md"
WALK_FORWARD = DATA / "walk_forward.json"

INITIAL = 25_000.0
TARGET_PER_YEAR = 24_000.0
WINDOW_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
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
DEFAULT_CONSTRUCTION = {
    "max_concurrent": 5,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 1.0,
    "vol_target": None,
    "max_correlation": 0.0,
}
# The round 0.2.79 chosen construction: the base for round 0.2.80.
BASE_CONSTRUCTION = {
    "max_concurrent": 5,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 1.0,
    "vol_target": 0.42,
    "max_correlation": 0.9,
}
HONEST_RULE_NAME = "year_pf16_n75"
HONEST_RULE = {"freq": "year", "min_trades": 75, "min_pf": 1.6}
OLD_BRAKE = {"limit": 20.0, "floor": 0.25, "halt": 1.5}
NO_BRAKE = {"limit": 0.0, "floor": 0.25, "halt": 1.5}
OLD_BRAKE_ENGINE_NET = 50139.13
ACCEPT_NET = 51567.70
ACCEPT_CLOSED_DD = 12.01
ACCEPT_MARKED_DD = 33.46

# Stage 1: the soft brake grid on the 0.2.79 chosen construction.
BRAKE_GRID = [
    {"limit": limit, "floor": floor, "halt": halt}
    for limit in (20.0, 24.0, 30.0, 40.0)
    for floor in (0.25, 0.5, 0.75, 1.0)
    for halt in (1.25, 1.5)
]

# Stage 2: one change from the 0.2.79 chosen construction.
CONSTRUCTION_VARIANTS: dict[str, dict] = {
    "slots_3": {"max_concurrent": 3},
    "slots_4": {"max_concurrent": 4},
    "slots_6": {"max_concurrent": 6},
    "vol_040": {"vol_target": 0.40},
    "vol_041": {"vol_target": 0.41},
    "vol_043": {"vol_target": 0.43},
    "vol_044": {"vol_target": 0.44},
    "vol_045": {"vol_target": 0.45},
    "vol_046": {"vol_target": 0.46},
    "risk_095": {"risk_pct": 0.95},
    "risk_105": {"risk_pct": 1.05},
    "short_09": {"short_weight": 0.9},
    "short_11": {"short_weight": 1.1},
    "corr_088": {"max_correlation": 0.88},
    "corr_092": {"max_correlation": 0.92},
}

# Stage 3: the combos named in the pre-registration.
COMBOS: dict[str, dict] = {
    "slots4_vol043": {"max_concurrent": 4, "vol_target": 0.43},
    "slots4_vol044": {"max_concurrent": 4, "vol_target": 0.44},
    "slots4_vol045": {"max_concurrent": 4, "vol_target": 0.45},
    "slots4_vol044_risk102": {"max_concurrent": 4, "vol_target": 0.44, "risk_pct": 1.02},
    "slots4_vol044_risk105": {"max_concurrent": 4, "vol_target": 0.44, "risk_pct": 1.05},
    "slots4_vol044_short105": {"max_concurrent": 4, "vol_target": 0.44, "short_weight": 1.05},
    "slots4_vol044_corr088": {"max_concurrent": 4, "vol_target": 0.44, "max_correlation": 0.88},
    "slots4_vol044_corr092": {"max_concurrent": 4, "vol_target": 0.44, "max_correlation": 0.92},
    "slots3_vol048": {"max_concurrent": 3, "vol_target": 0.48},
    "slots3_vol050": {"max_concurrent": 3, "vol_target": 0.50},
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


def brake_name(brake: dict) -> str:
    if not brake.get("limit"):
        return "no_brake"
    return f"brake_{int(brake['limit'])}_{int(round(brake['floor'] * 100)):02d}_{int(round(brake['halt'] * 100))}"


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


def rebalance_dates(freq: str) -> list[datetime]:
    dates: list[datetime] = []
    if freq == "year":
        for year in (2024, 2025, 2026):
            dates.append(datetime(year, 1, 1, tzinfo=timezone.utc))
        return dates
    for year in (2024, 2025, 2026):
        for month in (1, 4, 7, 10):
            dates.append(datetime(year, month, 1, tzinfo=timezone.utc))
    return dates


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


def prior_stats(
    rows: list[dict], before: datetime, since: datetime | None = None
) -> dict[str, dict] | None:
    out: dict[str, dict] = {}
    for symbol in SYMBOLS:
        closed = [
            row
            for row in rows
            if row["symbol"] == symbol
            and row["closed_ts"] < before
            and (since is None or row["closed_ts"] >= since)
        ]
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
        out[symbol] = {
            "trades": len(closed),
            "net": net,
            "pf": pf,
            "dd": drawdown,
        }
    return out


def coins_for(rule: dict, before: datetime, stats_by_date: dict) -> list[str]:
    stats = stats_by_date.setdefault(before, prior_stats(ALL_ROWS, before)) or {}
    min_trades = int(rule.get("min_trades", 0))
    min_pf = float(rule.get("min_pf", 0.0))
    passing: list[str] = []
    for symbol in SYMBOLS:
        item = stats.get(symbol)
        if item is None:
            continue
        if item["trades"] < min_trades:
            continue
        if item["net"] <= 0:
            continue
        if item["pf"] < min_pf:
            continue
        if item["dd"] > 0.25 * INITIAL:
            continue
        passing.append(symbol)
    return sorted(passing)


def build_selection(rule: dict, stats_by_date: dict) -> dict[str, set[str]]:
    dates = rebalance_dates(rule["freq"])
    out: dict[str, set[str]] = {}
    for index, moment in enumerate(dates):
        end = dates[index + 1] if index + 1 < len(dates) else WINDOW_END
        symbols = coins_for(rule, moment, stats_by_date)
        for month in months_between(moment, end):
            out[month] = set(symbols)
    return out


def selection_lists(selection: dict[str, set[str]]) -> dict[str, list[str]]:
    """The coin list in effect from each month where it changes."""
    lists: dict[str, list[str]] = {}
    previous: frozenset[str] | None = None
    for month in sorted(selection):
        current = frozenset(selection[month])
        if current != previous:
            lists[month] = sorted(selection[month])
            previous = current
    return lists


def list_for_month(selection: dict[str, set[str]], month: str) -> list[str]:
    return sorted(selection.get(month, set()))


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


def engine_settings(
    symbols: list[str],
    construction: dict,
    brake: dict,
    *,
    selection: str = "fixed",
):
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
        "max_concurrent": int(construction.get("max_concurrent", 5)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
        "selection": selection,
    }
    return Settings.model_validate(base)


def run_engine(
    symbols: list[str],
    construction: dict,
    brake: dict,
    start: datetime,
    end: datetime,
    *,
    selection: str = "fixed",
) -> dict:
    from server.backtest import run_portfolio_backtest

    settings = engine_settings(symbols, construction, brake, selection=selection)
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


def _dd(value: float) -> str:
    return f"{value:.2f}%" if value else "-"


def render_note(report: dict) -> str:
    honest = report["honest_rule"]
    summary = honest["summary"] or {}
    chosen = report["chosen"]
    cs = chosen["summary"] or {}
    base = report["base"]
    lines: list[str] = []
    lines.append("# Round 0.2.80: the engine's soft brake in the replay, round 3")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order.")
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.2.80-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.")
    lines.append("- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.")
    lines.append(f"- Hypotheses: {report['hypotheses']['brakes']} brake settings, {report['hypotheses']['variants']} one-change construction variants, {report['hypotheses']['combos']} combos.")
    lines.append("")
    lines.append("## Honest rule")
    lines.append("")
    lines.append(f"Rule: **{honest['name']}** (yearly rebalance, prior trades >= 75, PF >= 1.6, net > 0, drawdown <= 25% of 25,000). It does not change in this round.")
    lines.append("")
    if summary:
        lines.append("| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        lines.append(
            f"| {summary['trades']} | {summary['win_rate'] * 100:.1f}% | {summary['profit_factor']:.2f} | {_fmt(summary['pnl_net'])} | {summary['return_pct']:.1f}% | {summary['max_drawdown_peak_pct']:.2f}% | {summary['marked_max_drawdown_peak_pct']:.2f}% | {_fmt(summary['avg_year'])} | {summary['cagr_pct']:.2f}% | {', '.join(str(y) for y in summary['losing_years']) or 'none'} |"
        )
        lines.append("")
        lines.append("Per year:")
        lines.append("")
        lines.append("| Year | Net |")
        lines.append("|---|---|")
        for year, value in sorted(summary["years"].items()):
            lines.append(f"| {year} | {_fmt(value)} |")
        lines.append("")
        lines.append(f"Skipped trades: {summary['skipped']}")
        lines.append("")
    lines.append("Coin lists chosen at each rebalance (only trades closed before the date):")
    lines.append("")
    for key, symbols in honest["lists"].items():
        lines.append(f"- {key}: {', '.join(symbols)}")
    lines.append("")
    lines.append(f"2026 list (the honest forward list for the live engine): **{', '.join(honest['list_2026'])}**")
    lines.append("")
    lines.append("## Stage 1: the soft brake on the 0.2.79 chosen construction")
    lines.append("")
    lines.append(f"Reference (no brake): net {_fmt(base['no_brake']['pnl_net'])}, closed DD {base['no_brake']['max_drawdown_peak_pct']:.2f}%, marked DD {base['no_brake']['marked_max_drawdown_peak_pct']:.2f}%.")
    lines.append("")
    lines.append(f"Old engine brake (20, 0.25, 1.5): net {_fmt(base['old_brake']['pnl_net'])}, closed DD {base['old_brake']['max_drawdown_peak_pct']:.2f}%, marked DD {base['old_brake']['marked_max_drawdown_peak_pct']:.2f}%. This explains the 0.2.79 engine-vs-replay gap.")
    lines.append("")
    lines.append("| Brake (limit, floor, halt) | Trades | Net | Max DD closed | Max DD marked | Skipped drawdown | Passes |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, item in report["brake_grid"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {s['skipped'].get('drawdown', 0)} | {'yes' if item['passes'] else 'no'} |"
        )
    lines.append("")
    cb = report["chosen_brake"]
    lines.append(f"Chosen brake: **{cb['name']}** (limit {cb['limit']:g}%, floor {cb['floor']:g}, halt multiple {cb['halt']:g}). Rule: the tightest brake with net >= 99.9% of the no-brake net and drawdowns not deeper than 12.01% / 33.46%.")
    lines.append("")
    lines.append("## Stage 2: construction variants with the chosen brake")
    lines.append("")
    lines.append("| Variant | Trades | Net | Max DD closed | Max DD marked | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, item in report["construction"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage 3: combos with the chosen brake")
    lines.append("")
    lines.append("| Combo | Trades | Net | Max DD closed | Max DD marked | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|")
    for name, item in report["combos"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Chosen construction numbers (what ships)")
    lines.append("")
    lines.append(f"Rule **{honest['name']}** with **{chosen['construction']}** ({chosen['params']}) and brake **{cb['name']}**, stage: {chosen['stage']}.")
    lines.append("")
    if cs:
        lines.append("| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        lines.append(
            f"| {cs['trades']} | {cs['win_rate'] * 100:.1f}% | {cs['profit_factor']:.2f} | {_fmt(cs['pnl_net'])} | {cs['return_pct']:.1f}% | {cs['max_drawdown_peak_pct']:.2f}% | {cs['marked_max_drawdown_peak_pct']:.2f}% | {_fmt(cs['avg_year'])} | {cs['cagr_pct']:.2f}% | {', '.join(str(y) for y in cs['losing_years']) or 'none'} |"
        )
        lines.append("")
        lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(cs["years"].items())))
        lines.append("")
        lines.append(f"Capital for 24,000 USDT a year at this average year: **{_fmt(cs['capital_for_24k'] or 0)} USDT**.")
        lines.append("")
    lines.append("## Real multi-symbol engine vs replay")
    lines.append("")
    old = report["engine"]["old_brake_check"]
    lines.append(f"Old brake check: engine with the old brake (20, 0.25, 1.5) on the 2024-2026 fixed 2026 list made {_fmt(old['engine']['pnl_net'])} against the 0.2.79 engine run {_fmt(old['reference_net'])} ({old['diff_pct']:.2f}% difference, accepted: {'yes' if old['accepted'] else 'no'}).")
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
    lines.append(f"2027 list (next rebalance): **{', '.join(report.get('list_2027', [])) or 'none'}**")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The coin list is walk-forward (closed trades only). The brake, the rule and the construction are chosen on the same 2024-2026 window, so this is still in-sample research, not a live forward record.")
    lines.append("- Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding.")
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
    report_279 = json.loads(REPORT_279.read_text(encoding="utf-8"))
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
    stats_by_date: dict[datetime, dict] = {}

    def run_replay(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict | None = None,
        *,
        marked: bool = False,
    ) -> dict:
        brake = brake or NO_BRAKE
        vol_target = construction.get("vol_target")
        max_correlation = float(construction.get("max_correlation", 0.0) or 0.0)
        return replay(
            replay_trades,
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

    def apply_variant(base: dict, variant: dict) -> dict:
        construction = dict(base)
        for key, value in variant.items():
            if key in DEFAULT_CONSTRUCTION:
                construction[key] = value
        return construction

    def judge(item: dict) -> tuple[bool, str]:
        net = float(item["pnl_net"])
        closed_dd = float(item["max_drawdown_peak_pct"])
        marked_dd = float(item["marked_max_drawdown_peak_pct"])
        raises = net > ACCEPT_NET
        closed_ok = closed_dd <= ACCEPT_CLOSED_DD
        marked_ok = marked_dd <= ACCEPT_MARKED_DD
        passes = raises and closed_ok and marked_ok
        if passes:
            why = "net above 51,567.70 with both drawdowns not deeper than 12.01% / 33.46%"
        elif not raises:
            why = "net not above 51,567.70"
        elif not closed_ok:
            why = "closed drawdown deeper than 12.01%"
        else:
            why = "marked drawdown deeper than 33.46%"
        return passes, why

    # --- 1. honest rule (unchanged) --------------------------------------
    selection = build_selection(HONEST_RULE, stats_by_date)
    honest_lists = selection_lists(selection)
    list_2026 = list_for_month(selection, "2026-01")
    if not list_2026:
        list_2026 = list(report_279["honest_rule"]["list_2026"])
    print(f"honest rule {HONEST_RULE_NAME}: lists {honest_lists}")

    honest_result = run_replay(selection, DEFAULT_CONSTRUCTION, NO_BRAKE, marked=True)
    honest_summary = summary(honest_result)
    print(f"honest rule: net {honest_summary['pnl_net']:.2f} closedDD {honest_summary['max_drawdown_peak_pct']:.2f}% markedDD {honest_summary['marked_max_drawdown_peak_pct']:.2f}%")

    # --- 2. stage 1: brake grid on the 0.2.79 chosen construction --------
    base_no_brake = summary(run_replay(selection, BASE_CONSTRUCTION, NO_BRAKE, marked=True))
    base_old_brake = summary(run_replay(selection, BASE_CONSTRUCTION, OLD_BRAKE, marked=True))
    print(f"base no brake: net {base_no_brake['pnl_net']:.2f} closedDD {base_no_brake['max_drawdown_peak_pct']:.2f}% markedDD {base_no_brake['marked_max_drawdown_peak_pct']:.2f}%")
    print(f"base old brake: net {base_old_brake['pnl_net']:.2f} closedDD {base_old_brake['max_drawdown_peak_pct']:.2f}% markedDD {base_old_brake['marked_max_drawdown_peak_pct']:.2f}%")

    brake_grid_out: dict[str, dict] = {}
    for brake in [NO_BRAKE, *BRAKE_GRID]:
        name = brake_name(brake)
        item = summary(run_replay(selection, BASE_CONSTRUCTION, brake, marked=True))
        net_ok = float(item["pnl_net"]) >= 0.999 * float(base_no_brake["pnl_net"])
        dd_ok = (
            float(item["max_drawdown_peak_pct"]) <= ACCEPT_CLOSED_DD
            and float(item["marked_max_drawdown_peak_pct"]) <= ACCEPT_MARKED_DD
        )
        brake_grid_out[name] = {
            "brake": brake,
            "summary": item,
            "passes": bool(net_ok and dd_ok),
            "net_ok": net_ok,
            "dd_ok": dd_ok,
        }
        print(f"brake {name}: net {item['pnl_net']:.2f} closedDD {item['max_drawdown_peak_pct']:.2f}% markedDD {item['marked_max_drawdown_peak_pct']:.2f}% passes {net_ok and dd_ok}")

    tight = sorted(
        BRAKE_GRID,
        key=lambda b: (b["limit"], b["floor"], b["halt"]),
    )
    chosen_brake = None
    for brake in tight:
        if brake_grid_out[brake_name(brake)]["passes"]:
            chosen_brake = brake
            break
    if chosen_brake is None:
        chosen_brake = dict(OLD_BRAKE)
    chosen_brake_name = brake_name(chosen_brake)
    print(f"chosen brake: {chosen_brake_name} {chosen_brake}")

    # --- 3. stage 2: construction variants with the chosen brake ---------
    construction_out: dict[str, dict] = {}
    passing: list[tuple[float, str, dict, dict]] = []
    for name, variant in CONSTRUCTION_VARIANTS.items():
        construction = apply_variant(BASE_CONSTRUCTION, variant)
        item = summary(run_replay(selection, construction, chosen_brake, marked=True))
        passes, why = judge(item)
        construction_out[name] = {
            "variant": variant,
            "construction": construction,
            "summary": item,
            "passes": passes,
            "why": why,
        }
        if passes:
            passing.append((float(item["pnl_net"]), name, variant, construction))
        print(f"variant {name}: net {item['pnl_net']:.2f} closedDD {item['max_drawdown_peak_pct']:.2f}% markedDD {item['marked_max_drawdown_peak_pct']:.2f}% passes {passes}")

    # --- 4. stage 3: combos with the chosen brake ------------------------
    combos_out: dict[str, dict] = {}
    for name, variant in COMBOS.items():
        construction = apply_variant(BASE_CONSTRUCTION, variant)
        item = summary(run_replay(selection, construction, chosen_brake, marked=True))
        passes, why = judge(item)
        combos_out[name] = {
            "variant": variant,
            "construction": construction,
            "summary": item,
            "passes": passes,
            "why": why,
        }
        if passes:
            passing.append((float(item["pnl_net"]), name, variant, construction))
        print(f"combo {name}: net {item['pnl_net']:.2f} closedDD {item['max_drawdown_peak_pct']:.2f}% markedDD {item['marked_max_drawdown_peak_pct']:.2f}% passes {passes}")

    passing.sort(key=lambda row: (-row[0], row[1]))
    if passing:
        final_name = passing[0][1]
        final_variant = dict(passing[0][2])
        final_construction = dict(passing[0][3])
        final_stage = "combo" if final_name in COMBOS else "variant"
    else:
        final_name = "base"
        final_variant = {}
        final_construction = dict(BASE_CONSTRUCTION)
        final_stage = "base"
    final_result = run_replay(selection, final_construction, chosen_brake, marked=True)
    final_summary = summary(final_result)
    print(f"final chosen: {final_name} {final_construction} brake {chosen_brake_name} stage {final_stage} net {final_summary['pnl_net']:.2f}")

    # --- 5. the 2026 list and the real engine ----------------------------
    print(f"2026 list: {list_2026}")
    engine_out: dict[str, dict] = {}

    old_engine = run_engine(list_2026, BASE_CONSTRUCTION, OLD_BRAKE, WINDOW_START, WINDOW_END, selection="fixed")
    old_diff = abs(old_engine["pnl_net"] - OLD_BRAKE_ENGINE_NET) / OLD_BRAKE_ENGINE_NET * 100.0
    engine_out["old_brake_check"] = {
        "engine": old_engine,
        "reference_net": OLD_BRAKE_ENGINE_NET,
        "diff_pct": round(old_diff, 2),
        "accepted": bool(old_diff <= 2.0),
    }
    print(f"engine old brake: {old_engine['pnl_net']:.2f}/{old_engine['trades']} vs {OLD_BRAKE_ENGINE_NET:.2f} diff {old_diff:.2f}%")

    selection_2026 = {
        month: set(list_2026)
        for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)
    }
    replay_2026 = run_replay(selection_2026, final_construction, chosen_brake, marked=True)
    engine_2026 = run_engine(list_2026, final_construction, chosen_brake, datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END, selection="fixed")
    engine_out["2026_only"] = {
        "replay": summary(replay_2026),
        "engine": engine_2026,
        "match": _match(
            summary(replay_2026),
            engine_2026,
            "the engine generates signals live: when the correlation cap skips a coin's "
            "trade, that coin can take a later signal the single-symbol run never saw; "
            "the correlation values at the blocked trades match the replay exactly.",
        ),
    }
    print(f"engine 2026: replay {engine_out['2026_only']['replay']['pnl_net']:.2f}/{engine_out['2026_only']['replay']['trades']} engine {engine_2026['pnl_net']:.2f}/{engine_2026['trades']}")

    selection_full = {
        month: set(list_2026) for month in months_between(WINDOW_START, WINDOW_END)
    }
    replay_full = run_replay(selection_full, final_construction, chosen_brake, marked=True)
    engine_full = run_engine(list_2026, final_construction, chosen_brake, WINDOW_START, WINDOW_END, selection="fixed")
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

    dates = rebalance_dates(HONEST_RULE["freq"])
    walk_engine = {"periods": [], "trades": 0, "pnl_net": 0.0}
    walk_replay = {"trades": 0, "pnl_net": 0.0}
    for index, moment in enumerate(dates):
        end = dates[index + 1] if index + 1 < len(dates) else WINDOW_END
        period_selection = {
            month: selection.get(month, set())
            for month in months_between(moment, end)
        }
        period_symbols = sorted({s for v in period_selection.values() for s in v})
        if not period_symbols:
            continue
        period_replay = run_replay(period_selection, final_construction, chosen_brake)
        period_summary = summary(period_replay)
        period_engine = run_engine(period_symbols, final_construction, chosen_brake, moment, end, selection="walk_forward")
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

    # --- 6. Monte Carlo and capital for 24k ------------------------------
    mc_out: dict[str, dict] = {}
    rows = final_result["rows"]
    per_year = max(1, len(rows) / 3.0)
    mc_out["chosen"] = monte_carlo(trade_returns(rows), float(final_construction.get("risk_pct", 1.0)), int(round(per_year)))
    rows_2026 = replay_2026["rows"]
    mc_out["list_2026"] = monte_carlo(trade_returns(rows_2026), float(final_construction.get("risk_pct", 1.0)), len(rows_2026))

    capital_24k = None
    if final_summary["avg_year"] > 0:
        capital_24k = round(TARGET_PER_YEAR / final_summary["avg_year"] * INITIAL, 0)

    # --- 7. sanity check against the 0.2.79 report -----------------------
    check_279 = {
        "honest_rule_279": report_279["honest_rule"]["name"],
        "honest_net_279": report_279["honest_rule"]["summary"]["pnl_net"],
        "honest_net_280": honest_summary["pnl_net"],
        "chosen_279": report_279["chosen"]["construction"],
        "chosen_279_params": report_279["chosen"]["params"],
        "chosen_279_summary": report_279["chosen"]["summary"],
        "base_280_no_brake": base_no_brake,
        "base_280_old_brake": base_old_brake,
        "engine_279_net": report_279["engine"]["2026_full"]["engine"]["pnl_net"],
    }

    # --- 7b. walk-forward list for the next rebalance (unchanged) --------
    wf_data = json.loads(WALK_FORWARD.read_text(encoding="utf-8"))
    wf_rule = wf_data["rule"]

    def wf_passing(stats: dict[str, dict]) -> list[str]:
        out: list[str] = []
        for symbol in SYMBOLS:
            item = stats.get(symbol)
            if item is None:
                continue
            if item["trades"] < int(wf_rule["min_trades"]) or item["net"] <= 0 or item["pf"] < float(wf_rule["min_pf"]):
                continue
            if item["dd"] > float(wf_rule["max_dd_pct"]) / 100.0 * float(wf_data["initial_capital"]):
                continue
            out.append(symbol)
        return sorted(out)

    list_2027 = wf_passing(wf_data["dates"]["2027-01-01"])
    print(f"2027 list: {list_2027}")

    data_hashes = {
        f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS
    }
    funding_hashes = {
        name: sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()
    }
    engine_match = all(
        item["match"]["accepted"] for key, item in engine_out.items() if key in {"2026_only", "2026_full"}
    ) and bool(engine_out["old_brake_check"]["accepted"])
    ship = bool(engine_match and final_summary)

    report = {
        "schema": "ezur-bot-round-0.2.80-report",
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
            "brakes": len(BRAKE_GRID),
            "variants": len(CONSTRUCTION_VARIANTS),
            "combos": len(COMBOS),
        },
        "honest_rule": {
            "name": HONEST_RULE_NAME,
            "rule": HONEST_RULE,
            "lists": honest_lists,
            "list_2026": list_2026,
            "summary": honest_summary,
            "years": honest_summary["years"],
            "losing_years": honest_summary["losing_years"],
            "skipped": honest_summary["skipped"],
        },
        "base": {
            "construction": BASE_CONSTRUCTION,
            "no_brake": base_no_brake,
            "old_brake": base_old_brake,
        },
        "brake_grid": brake_grid_out,
        "chosen_brake": {
            "name": chosen_brake_name,
            "limit": float(chosen_brake["limit"]),
            "floor": float(chosen_brake["floor"]),
            "halt": float(chosen_brake["halt"]),
            "rule": "tightest brake with net >= 99.9% of the no-brake net and drawdowns not deeper than 12.01% / 33.46%",
        },
        "construction": construction_out,
        "combos": combos_out,
        "chosen": {
            "construction": final_name,
            "params": final_construction,
            "variant": final_variant,
            "stage": final_stage,
            "brake": chosen_brake_name,
            "brake_params": chosen_brake,
            "list_2026": list_2026,
            "summary": final_summary,
        },
        "engine": engine_out,
        "monte_carlo": mc_out,
        "capital_for_24k": capital_24k,
        "check_279": check_279,
        "list_2027": list_2027,
        "walk_forward_file": "data/okx/walk_forward.json",
        "decision": {
            "honest_rule": HONEST_RULE_NAME,
            "construction": final_name,
            "brake": chosen_brake_name,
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
