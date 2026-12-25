#!/usr/bin/env python3
"""Round 0.3.9 research: regime risk scaling on the new baseline, month-of-year
filters, Bitcoin volatility regime, breakout distance, RSI and ADX caps.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.3.9-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.3.8 shipped construction (rule year_pf16_n75_dd30_core,
  construction corr0_vol048_short085, brake 20/100/125, channel_trend with
  no Sunday fills) on the 28 coins.
- Stage A: regime risk scaling on the new baseline 28-coin trades (research only).
- Stage B: month-of-year fill filters, Bitcoin volatility regime filters and
  strategy variants on the 8 active coins.
- Stage C: pre-registered combinations (regime risk scaling 1.25/0.75 with the
  primary variant of each new family).
- a passing variant is re-run on all 28 base coins and on the 40-coin pool.
- the real engine checks the final choice on 2024-2026 and 2026 only.
"""
from __future__ import annotations

import bisect
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import run_300_research as r300  # noqa: E402
from tools import run_305_research as r305  # noqa: E402
from tools import run_308_research as r308  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
PREREG = OUT / "round-0.3.9-preregistration.md"
REPORT = OUT / "round-0.3.9-report.json"
NOTE = OUT / "round-0.3.9-strategy.md"
WORK = ROOT / ".build" / "round309"
CACHE_300 = ROOT / ".build" / "round300"

INITIAL = r300.INITIAL
WINDOW_START = r300.WINDOW_START
WINDOW_END = r300.WINDOW_END
FRESH_START = r300.FRESH_START
BASE_SYMBOLS = r300.BASE_SYMBOLS
NEW_COINS = r300.NEW_COINS
SYMBOLS = r300.SYMBOLS
ACTIVE = r300.ACTIVE
CORE = r300.CORE
FUNDING_FILES = r300.FUNDING_FILES
FUNDING_FILTER_BPS = r300.FUNDING_FILTER_BPS
TRAIL = r300.TRAIL
PYRAMID = r300.PYRAMID
BASE_RULE = r300.BASE_RULE
BASE_CONSTRUCTION = r300.BASE_CONSTRUCTION
BASE_BRAKE = r300.BASE_BRAKE
LIST_2026 = r300.LIST_2026

BASE_PARAMS = {**TRAIL, "excluded_entry_weekdays": [6]}

# Bars relative to the 0.3.8 shipped baseline (skip Sunday fills).
BASE_CAGR = 53.79
BASE_CLOSED_DD = 14.97
BASE_MARKED_DD = 15.74
BASE_NET = 483584.25
BASE_ROBUST_NET = 373596.56
BASE_FRESH_NET = 73235.50
BASE_FRESH_CLOSED_DD = 14.97
BASE_FRESH_MARKED_DD = 26.21

REGIME_VARIANTS: dict[str, dict] = {
    "regime_125_075": {"sma_days": 200, "above": 1.25, "below": 0.75},
    "regime_150_050": {"sma_days": 200, "above": 1.5, "below": 0.5},
    "regime_120_080": {"sma_days": 200, "above": 1.2, "below": 0.8},
    "regime_130_070": {"sma_days": 200, "above": 1.3, "below": 0.7},
    "regime_125_050": {"sma_days": 200, "above": 1.25, "below": 0.5},
    "regime_150_075": {"sma_days": 200, "above": 1.5, "below": 0.75},
    "regime_above_125": {"sma_days": 200, "above": 1.25, "below": 1.0},
    "regime_below_075": {"sma_days": 200, "above": 1.0, "below": 0.75},
}

MONTH_FILTERS: dict[str, dict] = {
    "skip_sep": {"months": [9]},
    "skip_aug": {"months": [8]},
    "skip_jun": {"months": [6]},
    "skip_q3": {"months": [7, 8, 9]},
    "skip_may_sep": {"months": [5, 6, 7, 8, 9]},
    "skip_dec": {"months": [12]},
}

VOL_FILTERS: dict[str, dict] = {
    "btc_vol_gt_60": {"threshold": 60.0},
    "btc_vol_gt_80": {"threshold": 80.0},
    "btc_vol_gt_100": {"threshold": 100.0},
}

STRATEGY_VARIANTS: dict[str, dict] = {
    "max_breakout_15": {"params": {"max_breakout_atr": 1.5}},
    "max_breakout_20": {"params": {"max_breakout_atr": 2.0}},
    "rsi_40_70": {"params": {"rsi_period": 14, "rsi_min": 40.0, "rsi_max": 70.0}},
    "rsi_50_80": {"params": {"rsi_period": 14, "rsi_min": 50.0, "rsi_max": 80.0}},
    "adx_max_40": {"params": {"adx_max": 40.0}},
    "adx_max_35": {"params": {"adx_max": 35.0}},
}

COMBO_VARIANTS: dict[str, dict] = {
    "regime_125_075_skip_sep": {"base": "baseline", "month": "skip_sep", "regime": "regime_125_075"},
    "regime_125_075_btc_vol_gt_80": {"base": "baseline", "vol": "btc_vol_gt_80", "regime": "regime_125_075"},
    "regime_125_075_max_breakout_20": {"base": "max_breakout_20", "regime": "regime_125_075"},
    "regime_125_075_rsi_40_70": {"base": "rsi_40_70", "regime": "regime_125_075"},
    "regime_125_075_adx_max_40": {"base": "adx_max_40", "regime": "regime_125_075"},
}

TESTED_LINE = (
    "What was tested: 8 regime risk scaling variants, 6 month-of-year entry filters, 3 Bitcoin "
    "volatility regime filters, 6 breakout, RSI and ADX variants and 5 pre-registered combinations."
)

_fmt = r300._fmt


def _month_keep(spec: dict):
    months = set(int(month) for month in spec["months"])

    def keep(row: dict) -> bool:
        return r300.parse_ts(row["opened_ts"]).month not in months

    return keep


def _filter_months(rows: list[dict], spec: dict) -> list[dict]:
    keep = _month_keep(spec)
    return [row for row in rows if keep(row)]


def _month_params(spec: dict) -> dict:
    return {"excluded_entry_months": sorted(set(int(month) for month in spec["months"]))}


def _btc_vol_series(bars: dict[str, list[tuple[datetime, float]]]) -> tuple[list[object], dict]:
    """BTC 30-day annualized realized volatility from daily closes, in percent."""
    days, closes = zip(*r308._daily_closes(bars["BTC"]), strict=False)
    days = list(days)
    closes = list(closes)
    out: dict = {}
    for i in range(30, len(closes)):
        rets = [math.log(closes[j] / closes[j - 1]) for j in range(i - 29, i + 1)]
        mean = sum(rets) / len(rets)
        var = sum((ret - mean) ** 2 for ret in rets) / (len(rets) - 1)
        out[days[i]] = math.sqrt(var) * math.sqrt(365) * 100.0
    return days, out


def _btc_vol_at(days: list[object], vol_map: dict, when: datetime) -> float | None:
    index = bisect.bisect_left(days, when.date()) - 1
    if index < 0:
        return None
    return vol_map.get(days[index])


def _vol_keep(spec: dict, days: list[object], vol_map: dict):
    threshold = float(spec["threshold"])

    def keep(row: dict) -> bool:
        value = _btc_vol_at(days, vol_map, r300.parse_ts(row["opened_ts"]))
        return value is None or value <= threshold

    return keep


def _filter_vol(rows: list[dict], spec: dict, days: list[object], vol_map: dict) -> list[dict]:
    keep = _vol_keep(spec, days, vol_map)
    return [row for row in rows if keep(row)]


def _describe(changes: dict) -> str:
    parts: list[str] = []
    if changes.get("strategy"):
        parts.append(f"strategy {changes['strategy']}")
    if changes.get("timeframe"):
        parts.append(f"{changes['timeframe']} bars")
    for key, value in (changes.get("params") or {}).items():
        parts.append(f"{key} {value}")
    for key, value in (changes.get("risk") or {}).items():
        parts.append(f"{key} {value}")
    return ", ".join(parts) or "baseline"


def _describe_regime(spec: dict | None) -> str:
    if not spec:
        return "none"
    return f"BTC {int(spec['sma_days'])}d SMA: x{float(spec['above']):g} above, x{float(spec['below']):g} below"


def _describe_month(spec: dict | None) -> str:
    if not spec:
        return "none"
    names = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    months = ", ".join(names[int(month) - 1] for month in spec["months"])
    return f"no {months} entries"


def _describe_vol(spec: dict | None) -> str:
    if not spec:
        return "none"
    return f"no entries when BTC 30d vol is above {float(spec['threshold']):g}%"


def _strategy_job(job: tuple[str, str, dict]) -> tuple[str, str, list[dict]]:
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.presets import _coin_item
    from server.strategy.registry import resolve_strategy
    from tools.run_round276_research import _trade_rows

    name, symbol, changes = job
    cache_dir = WORK / "jobs"
    cache_file = cache_dir / f"{name}_{symbol}.json"
    if cache_file.is_file():
        try:
            return name, symbol, json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    strategy_id = changes.get("strategy") or "channel_trend"
    timeframe = changes.get("timeframe") or "4h"
    cfg = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    item = _coin_item(symbol)
    item["role"] = "primary"
    cfg["instruments"]["primary"] = symbol
    cfg["instruments"]["items"] = [item]
    cfg["portfolio"]["enabled"] = False
    cfg["portfolio"]["symbols"] = [symbol]
    cfg["strategy"]["id"] = strategy_id
    cfg["strategy"]["timeframe"] = timeframe
    if "timeframe_signal" in cfg["strategy"]:
        cfg["strategy"]["timeframe_signal"] = None
    params = dict(changes.get("params") or {})
    if strategy_id == "channel_trend":
        params = {**BASE_PARAMS, **params}
    cfg["strategy"]["params"] = params
    cfg["risk"].update(PYRAMID)
    cfg["risk"]["risk_per_trade_pct"] = 1.0
    cfg["risk"]["max_hold_bars"] = 1000
    cfg["risk"]["max_trades_per_day"] = 6
    cfg["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    cfg["risk"]["max_drawdown_pct"] = 20.0
    cfg["risk"]["soft_brake_floor"] = 1.0
    cfg["risk"]["soft_brake_halt_multiple"] = 1.25
    cfg["risk"].update(changes.get("risk") or {})
    if symbol in FUNDING_FILES:
        cfg["execution"].update(
            {
                "funding": "csv",
                "funding_csv": FUNDING_FILES[symbol],
                "funding_instrument": symbol,
                "funding_files": dict(FUNDING_FILES),
            }
        )
        cfg["risk"]["max_funding_bps_8h"] = float(FUNDING_FILTER_BPS.get(symbol, 3.0))
    else:
        cfg["execution"].update(
            {
                "funding": "none",
                "funding_csv": None,
                "funding_instrument": None,
                "funding_files": dict(FUNDING_FILES),
            }
        )
    WORK.mkdir(parents=True, exist_ok=True)
    cfg_path = WORK / f"{name}_{symbol}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    csv_path = DATA / f"{symbol}_4h.csv"
    strategy = resolve_strategy(strategy_id, params)
    result = run_backtest(
        settings,
        csv_path,
        strategy=strategy,
        start=WINDOW_START,
        end=WINDOW_END,
        holdout_study=True,
        holdout_surface="round309",
    )
    rows = _trade_rows(result.trades, settings)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_bytes(json.dumps(rows).encode("utf-8"))
    return name, symbol, rows


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append(
        "# Round 0.3.9 strategy research: regime risk scaling on the new baseline, month-of-year filters, volatility regime, breakout distance, RSI and ADX caps"
    )
    lines.append("")
    lines.append(
        "Paper research only. No account, no key, no order. Tests 8 regime risk scaling variants on the new 0.3.8 baseline (no Sunday fills), 6 month-of-year entry filters, 3 Bitcoin volatility regime filters, 6 breakout, RSI and ADX variants on the 8 active coins and 5 pre-registered combinations against the shipped 0.3.8 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below."
    )
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.3.9-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(
        f"- Hypotheses: {report['hypotheses']['regime']} regime risk scaling variants, {report['hypotheses']['month']} month-of-year entry filters, {report['hypotheses']['vol']} Bitcoin volatility regime filters, {report['hypotheses']['strategy']} breakout, RSI and ADX variants, {report['hypotheses']['combo']} combinations."
    )
    lines.append("")
    lines.append("## Baseline: the 0.3.8 shipped construction on 7 years")
    lines.append("")
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| {base['summary']['trades']} | {base['summary']['win_rate'] * 100:.1f}% | {base['summary']['profit_factor']:.2f} | {_fmt(base['summary']['pnl_net'])} | {base['summary']['return_pct']:.1f}% | {base['cagr7']:.2f}% | {base['summary']['max_drawdown_peak_pct']:.2f}% | {base['summary']['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in base['summary']['losing_years']) or 'none'} |"
    )
    lines.append("")
    lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(base["summary"]["years"].items())))
    lines.append("")
    lines.append(
        f"2024-2026 fresh start: {base['fresh']['trades']} trades, net {_fmt(base['fresh']['pnl_net'])}, closed DD {base['fresh']['max_drawdown_peak_pct']:.2f}%, marked DD {base['fresh']['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in base['fresh']['losing_years']) or 'none'}."
    )
    lines.append("")
    lines.append("## Stage A: regime risk scaling (baseline 28-coin trades, research only)")
    lines.append("")
    lines.append("| Variant | Rule | Scaled entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["regime"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {_describe_regime(item.get('regime'))} | {item.get('reduced', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage B: month-of-year entry filters (baseline 28-coin trades)")
    lines.append("")
    lines.append("| Filter | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["month"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {_describe_month(item.get('month'))} | {item.get('removed', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage B: Bitcoin volatility regime filters (baseline 28-coin trades, research only)")
    lines.append("")
    lines.append("| Filter | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["vol"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {_describe_vol(item.get('vol'))} | {item.get('removed', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage B: breakout distance, RSI and ADX caps (single-symbol backtests, 8 active coins)")
    lines.append("")
    if report.get("baseline_8"):
        b8 = report["baseline_8"]
        s8 = b8["summary"]
        lines.append(
            f"Baseline on the 8 active coins only: {s8['trades']} trades, net {_fmt(s8['pnl_net'])}, 7-year CAGR {b8['cagr7']:.2f}%, closed DD {s8['max_drawdown_peak_pct']:.2f}%, marked DD {s8['marked_max_drawdown_peak_pct']:.2f}%."
        )
        lines.append("")
    lines.append("| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["strategy"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {item.get('change', '')} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    reruns = [(name, item["full_28"]) for name, item in report["strategy"].items() if item.get("full_28")]
    if reruns:
        lines.append("Re-run on all 28 base coins for the variants that passed the 8-coin screen:")
        lines.append("")
        for name, item in reruns:
            s = item["summary"]
            lines.append(
                f"- {name}: {s['trades']} trades, net {_fmt(s['pnl_net'])}, 7-year CAGR {item['cagr7']:.2f}%, closed DD {s['max_drawdown_peak_pct']:.2f}%, marked DD {s['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in s['losing_years']) or 'none'}, passes: {'yes' if item['passes'] else 'no'} ({item['why']})"
            )
        lines.append("")
    lines.append("## Stage C: combinations")
    lines.append("")
    lines.append("| Combo | Base | Month filter | Vol filter | Regime | Scaled entries | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["combo"].items():
        s = item["summary"]
        c = item.get("combo", {})
        lines.append(
            f"| {name} | {c.get('base', '')} | {_describe_month(item.get('month'))} | {_describe_vol(item.get('vol'))} | {_describe_regime(item.get('regime'))} | {item.get('reduced', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Chosen")
    lines.append("")
    lines.append(f"- Decision: **{report['decision']['ship']}** — {report['decision']['reason']}")
    lines.append(f"- Chosen: {chosen['name']} ({chosen['stage']})")
    if cs:
        lines.append(
            f"- 7 years: {cs['trades']} trades, profit factor {cs['profit_factor']:.2f}, net {_fmt(cs['pnl_net'])}, 7-year CAGR {chosen['cagr7']:.2f}%, closed DD {cs['max_drawdown_peak_pct']:.2f}%, marked DD {cs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in cs['losing_years']) or 'none'}"
        )
    if report.get("robustness"):
        r = report["robustness"]
        rs = r["summary"]
        lines.append(
            f"- Without the best trade: net {_fmt(rs['pnl_net'])}, 7-year CAGR {r['cagr7']:.2f}%, closed DD {rs['max_drawdown_peak_pct']:.2f}%, marked DD {rs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in rs['losing_years']) or 'none'}"
        )
    if report.get("fresh"):
        f = report["fresh"]
        fs = f["chosen"]
        lines.append(
            f"- 2024-2026 fresh start: {fs['trades']} trades, net {_fmt(fs['pnl_net'])}, closed DD {fs['max_drawdown_peak_pct']:.2f}%, marked DD {fs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fs['losing_years']) or 'none'}"
        )
    if report.get("engine"):
        lines.append("")
        lines.append("## Real engine check")
        lines.append("")
        for name, item in report["engine"].items():
            m = item["match"]
            lines.append(
                f"- {name}: replay {_fmt(m['replay_net'])}/{m['replay_trades']} trades, engine {_fmt(m['engine_net'])}/{m['engine_trades']} trades, net diff {m['net_diff_pct']:.2f}%, trades diff {m['trades_diff_pct']:.2f}%, accepted: {m['accepted']}"
            )
    if report.get("monte_carlo"):
        mc = report["monte_carlo"]
        lines.append("")
        lines.append("## Monte Carlo (2,000 draws of one year)")
        lines.append("")
        lines.append(
            f"- median return {mc['return_pct']['median']:.2f}% (p5 {mc['return_pct']['p5']:.2f}%, p95 {mc['return_pct']['p95']:.2f}%), median max DD {mc['max_drawdown_pct']['median']:.2f}% (p95 {mc['max_drawdown_pct']['p95']:.2f}%), chance losing year {mc['chance_losing_year'] * 100:.1f}%, chance ruin {mc['chance_ruin'] * 100:.1f}%"
        )
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.")
    lines.append("- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.")
    lines.append("- Stage B strategy variants screen on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.")
    lines.append("- The month filter removes trades by the fill time (`opened_ts`); the engine checks the UTC month of the fill bar (`excluded_entry_months`). The Bitcoin volatility regime filter is research only: the engine does not implement it.")
    lines.append("- The regime risk scaling multiplies the risk budget above and below the BTC 200-day moving average. The engine does not implement it yet, so a passing regime variant is research only.")
    lines.append("- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.")
    lines.append("- The sealed holdout from 2026-12-01 is still untouched.")
    lines.append("")
    lines.append("Nothing here is a promise. The losing years are shown on purpose.")
    return "\n".join(lines)


def main() -> int:
    from server.portfolio import realized_vol_series, replay, summary, vol_lookup

    started = time.time()
    prereg_hash = r300.sha256_file(PREREG)
    report_276 = json.loads(REPORT_276.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report_276["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in BASE_SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")
    missing_data = [symbol for symbol in SYMBOLS if not (DATA / f"{symbol}_4h.csv").exists()]
    if missing_data:
        raise SystemExit(f"missing 4h data: {missing_data}")

    base_rows: list[dict] = []
    for symbol in BASE_SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = dict(row)
            item["symbol"] = symbol
            base_rows.append(item)
    base_rows = r300.normalize_rows(base_rows)
    sun_rows = r308._filter_rows(base_rows, {"weekdays": [6]})
    print(f"loaded {len(base_rows)} single-symbol trades; {len(sun_rows)} after the Sunday fill filter")

    cache_path = CACHE_300 / "new_coins.json"
    if not cache_path.is_file():
        raise SystemExit(f"missing 0.3.0 new coins cache: {cache_path}")
    new_rows = r300.normalize_rows(json.loads(cache_path.read_text(encoding="utf-8")))
    rows_28 = sun_rows
    rows_40 = r308._filter_rows(r300.normalize_rows(base_rows + new_rows), {"weekdays": [6]})
    base_replay_trades = r300.rows_to_replay(rows_28)
    print(f"40-coin pool: {len(rows_40)} single-symbol trades after the Sunday fill filter")

    bars = {symbol: r300.load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: r300.daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = r300.correlation_lookup(returns)
    vdays, vmap = _btc_vol_series(bars)
    print("bars loaded:", len(bars), flush=True)

    def run_replay(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict | None = None,
        *,
        trades=None,
        marked: bool = True,
        size_at=None,
    ) -> dict:
        brake = brake or BASE_BRAKE
        vol_target = construction.get("vol_target")
        max_correlation = float(construction.get("max_correlation", 0.0) or 0.0)
        return replay(
            trades if trades is not None else base_replay_trades,
            initial_capital=INITIAL,
            risk_pct=float(construction.get("risk_pct", 1.0)),
            max_concurrent=int(construction.get("max_concurrent", 4)),
            max_open_risk_pct=float(construction.get("max_open_risk_pct", 6.0)),
            long_weight=float(construction.get("long_weight", 1.0)),
            short_weight=float(construction.get("short_weight", 1.0)),
            vol_target=vol_target,
            vol_at=vol_at if vol_target else None,
            selection=selection,
            bars=bars if marked else None,
            max_correlation=max_correlation,
            correlation_at=corr_at if max_correlation else None,
            size_at=size_at,
            drawdown_limit_pct=float(brake["limit"]),
            drawdown_floor=float(brake["floor"]),
            drawdown_halt_multiple=float(brake["halt"]),
        )

    def net_without_best(result: dict) -> float:
        pnls = sorted((float(row["pnl"]) for row in result["rows"]), reverse=True)
        return round(sum(pnls) - (pnls[0] if pnls else 0.0), 2)

    def without_best_trades(result: dict, trades: list):
        rows = sorted(result["rows"], key=lambda row: -float(row["pnl"]))
        best = rows[0]
        out = []
        removed = False
        for trade in trades:
            if (
                not removed
                and trade.symbol == best["symbol"]
                and trade.side == best["side"]
                and trade.opened_ts == r300.parse_ts(best["opened_ts"])
            ):
                removed = True
                continue
            out.append(trade)
        return out

    def judge_basic(item: dict) -> tuple[bool, str]:
        s = item["summary"]
        c7 = item["cagr7"]
        if c7 <= BASE_CAGR:
            return False, f"7-year CAGR {c7:.2f}% not above {BASE_CAGR:.2f}%"
        if float(s["max_drawdown_peak_pct"]) > BASE_CLOSED_DD:
            return False, f"closed drawdown {s['max_drawdown_peak_pct']:.2f}% deeper than {BASE_CLOSED_DD:.2f}%"
        if float(s["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, f"marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}% deeper than {BASE_MARKED_DD:.2f}%"
        if s["losing_years"]:
            return False, f"losing year {s['losing_years']}"
        if int(s["trades"]) < 300:
            return False, "fewer than 300 trades"
        if float(item["net_without_best"]) <= BASE_ROBUST_NET:
            return False, f"net without the best trade {item['net_without_best']:.2f} not above {BASE_ROBUST_NET:.2f}"
        return True, "basic bar passed"

    def judge_extra(item: dict, robust: dict, fresh: dict) -> tuple[bool, str]:
        rs = robust["summary"]
        if float(rs["pnl_net"]) <= BASE_ROBUST_NET:
            return False, f"without the best trade the net is {rs['pnl_net']:.2f}"
        if float(rs["max_drawdown_peak_pct"]) > BASE_CLOSED_DD or float(rs["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, "without the best trade the drawdown is deeper than the baseline"
        if rs["losing_years"]:
            return False, "without the best trade there is a losing year"
        fs = fresh["summary"]
        if float(fs["pnl_net"]) <= BASE_FRESH_NET:
            return False, f"2024-2026 fresh net {fs['pnl_net']:.2f} not above {BASE_FRESH_NET:.2f}"
        if float(fs["max_drawdown_peak_pct"]) > BASE_FRESH_CLOSED_DD:
            return False, f"2024-2026 fresh closed drawdown {fs['max_drawdown_peak_pct']:.2f}% deeper than {BASE_FRESH_CLOSED_DD:.2f}%"
        if float(fs["marked_max_drawdown_peak_pct"]) > BASE_FRESH_MARKED_DD:
            return False, f"2024-2026 fresh marked drawdown {fs['marked_max_drawdown_peak_pct']:.2f}% deeper than {BASE_FRESH_MARKED_DD:.2f}%"
        if fs["losing_years"]:
            return False, f"2024-2026 fresh losing year {fs['losing_years']}"
        s = item["summary"]
        return True, f"7-year CAGR {item['cagr7']:.2f}% with drawdowns {s['max_drawdown_peak_pct']:.2f}% / {s['marked_max_drawdown_peak_pct']:.2f}%"

    def evaluate(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict,
        *,
        fresh_selection: dict[str, set[str]],
        trades=None,
        size_at=None,
    ) -> dict:
        result = run_replay(selection, construction, brake, trades=trades, size_at=size_at)
        s = summary(result)
        item = {"summary": s, "cagr7": r300.cagr7(s), "net_without_best": net_without_best(result)}
        if size_at is not None:
            item["reduced"] = sum(
                1
                for row in result["rows"]
                if size_at(row["symbol"], row["side"], r300.parse_ts(row["opened_ts"])) < 1.0
            )
        ok, why = judge_basic(item)
        if not ok:
            item["passes"] = False
            item["why"] = why
            return item
        source = trades if trades is not None else base_replay_trades
        robust_result = run_replay(selection, construction, brake, trades=without_best_trades(result, source), size_at=size_at)
        robust_summary = summary(robust_result)
        robust = {"summary": robust_summary, "cagr7": r300.cagr7(robust_summary)}
        fresh_result = run_replay(fresh_selection, construction, brake, trades=trades, size_at=size_at)
        fresh = {"summary": summary(fresh_result)}
        passes, why = judge_extra(item, robust, fresh)
        item["passes"] = passes
        item["why"] = why
        item["robust"] = robust
        item["fresh"] = fresh
        return item

    # --- baseline ---------------------------------------------------------
    base_selection, base_lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    base_result = run_replay(base_selection, BASE_CONSTRUCTION, BASE_BRAKE)
    base_summary = summary(base_result)
    base_cagr7 = r300.cagr7(base_summary)
    print(
        f"baseline 7y: net {base_summary['pnl_net']:.2f} cagr7 {base_cagr7:.2f}% closedDD {base_summary['max_drawdown_peak_pct']:.2f}% markedDD {base_summary['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )
    for key, expected in (
        ("trades", 922),
        ("pnl_net", BASE_NET),
        ("max_drawdown_peak_pct", BASE_CLOSED_DD),
        ("marked_max_drawdown_peak_pct", BASE_MARKED_DD),
    ):
        if abs(float(base_summary[key]) - float(expected)) > 0.01:
            print(f"WARNING baseline {key}: got {base_summary[key]} expected {expected}")
    fresh_base_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    fresh_base_summary = summary(run_replay(fresh_base_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    print(
        f"fresh baseline: net {fresh_base_summary['pnl_net']:.2f} closedDD {fresh_base_summary['max_drawdown_peak_pct']:.2f}% markedDD {fresh_base_summary['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )

    # --- baseline on the 8 active coins -----------------------------------
    active_rows = [row for row in rows_28 if row["symbol"] in ACTIVE]
    active_trades = r300.rows_to_replay(active_rows)
    base8_selection, _ = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_fresh, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_item = evaluate(base8_selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=base8_fresh, trades=active_trades)
    print(
        f"baseline 8 active coins: net {base8_item['summary']['pnl_net']:.2f} cagr7 {base8_item['cagr7']:.2f}% ddC {base8_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {base8_item['summary']['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )

    # --- stage A: regime risk scaling on the new baseline ------------------
    regime_factors = {name: r308._regime_risk(bars, spec) for name, spec in REGIME_VARIANTS.items()}
    regime_out: dict[str, dict] = {}
    for name, spec in REGIME_VARIANTS.items():
        size_at = regime_factors[name]
        item = evaluate(base_selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_base_selection, trades=base_replay_trades, size_at=size_at)
        item["regime"] = spec
        item["lists"] = base_lists
        regime_out[name] = item
        print(
            f"regime {name}: scaled {item.get('reduced', 0)} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage B: month-of-year entry filters ------------------------------
    month_out: dict[str, dict] = {}
    month_rows: dict[str, list[dict]] = {}
    for name, spec in MONTH_FILTERS.items():
        filtered = _filter_months(rows_28, spec)
        month_rows[name] = filtered
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(filtered))
        item["month"] = spec
        item["removed"] = len(rows_28) - len(filtered)
        item["lists"] = lists
        month_out[name] = item
        print(
            f"month {name}: removed {item['removed']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage B: Bitcoin volatility regime filters ------------------------
    vol_out: dict[str, dict] = {}
    vol_rows: dict[str, list[dict]] = {}
    for name, spec in VOL_FILTERS.items():
        filtered = _filter_vol(rows_28, spec, vdays, vmap)
        vol_rows[name] = filtered
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(filtered))
        item["vol"] = spec
        item["removed"] = len(rows_28) - len(filtered)
        item["lists"] = lists
        vol_out[name] = item
        print(
            f"vol {name}: removed {item['removed']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage B: breakout distance, RSI and ADX caps ----------------------
    jobs = [(name, symbol, {"params": {**BASE_PARAMS, **changes["params"]}}) for name, changes in STRATEGY_VARIANTS.items() for symbol in ACTIVE]
    raw_rows: dict[str, list[dict]] = {name: [] for name in STRATEGY_VARIANTS}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name, symbol, rows in pool.map(_strategy_job, jobs):
            raw_rows[name].extend(rows)
            print(f"job {name} {symbol}: {len(rows)} trades", flush=True)
    strategy_out: dict[str, dict] = {}
    strategy_rows: dict[str, list[dict]] = {}
    for name, changes in STRATEGY_VARIANTS.items():
        rows = r300.normalize_rows(raw_rows[name])
        strategy_rows[name] = rows
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["changes"] = changes
        item["change"] = _describe(changes)
        item["strategy"] = changes.get("strategy") or "channel_trend"
        item["lists"] = lists
        strategy_out[name] = item
        print(
            f"variant {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage C: combinations ---------------------------------------------
    combo_out: dict[str, dict] = {}
    for name, combo in COMBO_VARIANTS.items():
        base_name = combo["base"]
        month_name = combo.get("month")
        vol_name = combo.get("vol")
        regime_name = combo.get("regime")
        if base_name == "baseline":
            rows = rows_28
            symbols = BASE_SYMBOLS
        else:
            rows = strategy_rows[base_name]
            symbols = ACTIVE
        if month_name:
            rows = _filter_months(rows, MONTH_FILTERS[month_name])
        if vol_name:
            rows = _filter_vol(rows, VOL_FILTERS[vol_name], vdays, vmap)
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=symbols)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=symbols)
        size_at = regime_factors[regime_name] if regime_name else None
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades, size_at=size_at)
        item["combo"] = combo
        item["regime"] = REGIME_VARIANTS.get(regime_name) if regime_name else None
        item["month"] = MONTH_FILTERS.get(month_name) if month_name else None
        item["vol"] = VOL_FILTERS.get(vol_name) if vol_name else None
        item["lists"] = lists
        combo_out[name] = item
        print(
            f"combo {name}: scaled {item.get('reduced', 0)} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- re-run passing variants on 28 and 40 coins ------------------------
    rest_base = [symbol for symbol in BASE_SYMBOLS if symbol not in ACTIVE]

    def rerun_rows(name: str, changes: dict) -> tuple[list[dict], list[dict]]:
        rerun_jobs = [(name, symbol, changes) for symbol in rest_base]
        rerun_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for _, symbol, rows in pool.map(_strategy_job, rerun_jobs):
                rerun_raw.extend(rows)
                print(f"rerun 28 {name} {symbol}: {len(rows)} trades", flush=True)
        full_rows = r300.normalize_rows(strategy_rows[name] + rerun_raw)
        new_jobs = [(name, symbol, changes) for symbol in NEW_COINS]
        new_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for _, symbol, rows in pool.map(_strategy_job, new_jobs):
                new_raw.extend(rows)
                print(f"rerun 40 {name} {symbol}: {len(rows)} trades", flush=True)
        rows_40_variant = r300.normalize_rows(full_rows + new_raw)
        return full_rows, rows_40_variant

    passing_candidates: list[dict] = []

    def candidate_from(
        name: str,
        stage: str,
        rows: list[dict],
        symbols: list[str],
        rule: dict,
        rule_name: str,
        construction: dict,
        changes: dict,
        *,
        regime: str | None = None,
        month: str | None = None,
        vol: str | None = None,
        cagr7: float = 0.0,
    ) -> dict:
        params = {**BASE_PARAMS, **(changes.get("params") or {})}
        engine_supported = regime is None and vol is None
        return {
            "cagr7": cagr7,
            "name": name,
            "stage": stage,
            "construction": dict(construction),
            "brake": dict(BASE_BRAKE),
            "rule": dict(rule),
            "rule_name": rule_name,
            "strategy_id": changes.get("strategy") or "channel_trend",
            "params": params,
            "risk": dict(changes.get("risk") or {}) or None,
            "timeframe": changes.get("timeframe"),
            "regime": regime,
            "month": month,
            "vol": vol,
            "engine_supported": engine_supported,
            "rows": rows,
            "trades": r300.rows_to_replay(rows),
            "symbols": list(symbols),
        }

    for name, item in strategy_out.items():
        if not item["passes"]:
            continue
        changes = {"params": {**BASE_PARAMS, **STRATEGY_VARIANTS[name]["params"]}}
        full_rows, rows_40_variant = rerun_rows(name, changes)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        full_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(full_rows))
        full_item["changes"] = changes
        full_item["change"] = _describe(changes)
        full_item["lists"] = lists
        strategy_out[name]["full_28"] = full_item
        print(
            f"rerun 28 {name}: net {full_item['summary']['pnl_net']:.2f} cagr7 {full_item['cagr7']:.2f}% ddC {full_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {full_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {full_item['passes']} ({full_item['why']})",
            flush=True,
        )
        if full_item["passes"]:
            passing_candidates.append(
                candidate_from(name, "strategy", full_rows, list(BASE_SYMBOLS), BASE_RULE, "baseline", BASE_CONSTRUCTION, changes, cagr7=full_item["cagr7"])
            )
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, rows_40_variant, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, rows_40_variant, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(rows_40_variant))
        item_40["changes"] = changes
        item_40["change"] = _describe(changes)
        item_40["lists"] = lists_40
        strategy_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"]:
            passing_candidates.append(
                candidate_from(name, "strategy", rows_40_variant, list(SYMBOLS), rule_40, "universe_40", BASE_CONSTRUCTION, changes, cagr7=item_40["cagr7"])
            )

    for name, item in month_out.items():
        if not item["passes"]:
            continue
        spec = MONTH_FILTERS[name]
        filtered = month_rows[name]
        changes = {"params": _month_params(spec)}
        passing_candidates.append(
            candidate_from(name, "month", filtered, list(BASE_SYMBOLS), BASE_RULE, "baseline", BASE_CONSTRUCTION, changes, month=name, cagr7=item["cagr7"])
        )
        filtered_40 = _filter_months(rows_40, spec)
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(filtered_40))
        item_40["month"] = spec
        item_40["removed"] = len(rows_40) - len(filtered_40)
        item_40["lists"] = lists_40
        month_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: removed {item_40['removed']} net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"]:
            passing_candidates.append(
                candidate_from(name, "month", filtered_40, list(SYMBOLS), rule_40, "universe_40", BASE_CONSTRUCTION, changes, month=name, cagr7=item_40["cagr7"])
            )

    for name, item in vol_out.items():
        if not item["passes"]:
            continue
        spec = VOL_FILTERS[name]
        filtered = vol_rows[name]
        passing_candidates.append(
            candidate_from(name, "vol", filtered, list(BASE_SYMBOLS), BASE_RULE, "baseline", BASE_CONSTRUCTION, {}, vol=name, cagr7=item["cagr7"])
        )
        filtered_40 = _filter_vol(rows_40, spec, vdays, vmap)
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(filtered_40))
        item_40["vol"] = spec
        item_40["removed"] = len(rows_40) - len(filtered_40)
        item_40["lists"] = lists_40
        vol_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: removed {item_40['removed']} net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"]:
            passing_candidates.append(
                candidate_from(name, "vol", filtered_40, list(SYMBOLS), rule_40, "universe_40", BASE_CONSTRUCTION, {}, vol=name, cagr7=item_40["cagr7"])
            )

    for name, item in regime_out.items():
        if not item["passes"]:
            continue
        spec = REGIME_VARIANTS[name]
        size_at = regime_factors[name]
        passing_candidates.append(
            candidate_from(name, "regime", rows_28, list(BASE_SYMBOLS), BASE_RULE, "baseline", BASE_CONSTRUCTION, {}, regime=name, cagr7=item["cagr7"])
        )
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, rows_40, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, rows_40, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(rows_40), size_at=size_at)
        item_40["regime"] = spec
        item_40["lists"] = lists_40
        regime_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: scaled {item_40.get('reduced', 0)} net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"]:
            passing_candidates.append(
                candidate_from(name, "regime", rows_40, list(SYMBOLS), rule_40, "universe_40", BASE_CONSTRUCTION, {}, regime=name, cagr7=item_40["cagr7"])
            )

    for name, item in combo_out.items():
        if not item["passes"]:
            continue
        combo = COMBO_VARIANTS[name]
        base_name = combo["base"]
        month_name = combo.get("month")
        vol_name = combo.get("vol")
        regime_name = combo.get("regime")
        size_at = regime_factors[regime_name] if regime_name else None
        if base_name == "baseline":
            for rows, symbols, rule, rule_name in (
                (rows_28, list(BASE_SYMBOLS), BASE_RULE, "baseline"),
                (rows_40, list(SYMBOLS), {**BASE_RULE, "universe": 40}, "universe_40"),
            ):
                if month_name:
                    rows = _filter_months(rows, MONTH_FILTERS[month_name])
                if vol_name:
                    rows = _filter_vol(rows, VOL_FILTERS[vol_name], vdays, vmap)
                selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=symbols)
                fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, rows, bars=bars, symbols=symbols)
                rerun_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(rows), size_at=size_at)
                print(
                    f"rerun combo {name} {rule_name}: scaled {rerun_item.get('reduced', 0)} net {rerun_item['summary']['pnl_net']:.2f} cagr7 {rerun_item['cagr7']:.2f}% ddC {rerun_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {rerun_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {rerun_item['passes']} ({rerun_item['why']})",
                    flush=True,
                )
                if rerun_item["passes"]:
                    changes = {"params": _month_params(MONTH_FILTERS[month_name])} if month_name else {}
                    passing_candidates.append(
                        candidate_from(name, "combo", rows, symbols, rule, rule_name, BASE_CONSTRUCTION, changes, regime=regime_name, month=month_name, vol=vol_name, cagr7=rerun_item["cagr7"])
                    )
            continue
        changes = {"params": {**BASE_PARAMS, **STRATEGY_VARIANTS[base_name]["params"]}}
        full_rows, rows_40_variant = rerun_rows(base_name, changes)
        for rows, symbols, rule, rule_name in (
            (full_rows, list(BASE_SYMBOLS), BASE_RULE, "baseline"),
            (rows_40_variant, list(SYMBOLS), {**BASE_RULE, "universe": 40}, "universe_40"),
        ):
            selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=symbols)
            fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, rows, bars=bars, symbols=symbols)
            rerun_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(rows), size_at=size_at)
            print(
                f"rerun combo {name} {rule_name}: scaled {rerun_item.get('reduced', 0)} net {rerun_item['summary']['pnl_net']:.2f} cagr7 {rerun_item['cagr7']:.2f}% ddC {rerun_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {rerun_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {rerun_item['passes']} ({rerun_item['why']})",
                flush=True,
            )
            if rerun_item["passes"]:
                passing_candidates.append(
                    candidate_from(name, "combo", rows, symbols, rule, rule_name, BASE_CONSTRUCTION, changes, regime=regime_name, cagr7=rerun_item["cagr7"])
                )

    passing_candidates.sort(key=lambda c: (1 if c["engine_supported"] else 0, c["cagr7"]), reverse=True)
    if passing_candidates:
        final = passing_candidates[0]
        ship = bool(final["engine_supported"])
        if ship:
            reason = f"{final['name']} passed every bar with the highest 7-year CAGR"
        elif final.get("regime"):
            reason = "the variant passed the replay bars but the engine does not implement regime risk scaling yet"
        elif final.get("vol"):
            reason = "the variant passed the replay bars but the engine does not implement the Bitcoin volatility regime filter yet"
        else:
            reason = "the variant passed the replay bars but the engine does not implement this entry filter yet"
    else:
        final = {
            "name": "baseline",
            "stage": "baseline",
            "construction": dict(BASE_CONSTRUCTION),
            "brake": dict(BASE_BRAKE),
            "rule": dict(BASE_RULE),
            "rule_name": "baseline",
            "strategy_id": "channel_trend",
            "params": dict(BASE_PARAMS),
            "risk": None,
            "timeframe": None,
            "regime": None,
            "month": None,
            "vol": None,
            "engine_supported": True,
            "rows": rows_28,
            "trades": base_replay_trades,
            "symbols": list(BASE_SYMBOLS),
        }
        ship = False
        reason = "no variant passed the pre-registered bars; the strategy stays as in round 0.3.8"
    final_selection, final_lists = r300.build_selection(final["rule"], WINDOW_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_fresh_selection, _ = r300.build_selection(final["rule"], FRESH_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_size_at = regime_factors[final["regime"]] if final.get("regime") else None
    final_result = run_replay(final_selection, final["construction"], final["brake"], trades=final["trades"], size_at=final_size_at)
    final_summary = summary(final_result)
    final_cagr7 = r300.cagr7(final_summary)
    print(f"final: {final['name']} stage {final['stage']} ship {ship} net {final_summary['pnl_net']:.2f} cagr7 {final_cagr7:.2f}%", flush=True)

    # --- robustness and fresh window for the final -----------------------
    best_rows = sorted(final_result["rows"], key=lambda row: -float(row["pnl"]))
    best = best_rows[0] if best_rows else None
    robust_result = run_replay(final_selection, final["construction"], final["brake"], trades=without_best_trades(final_result, final["trades"]), size_at=final_size_at)
    robust_summary = summary(robust_result)
    robust_item = {
        "best_symbol": best["symbol"] if best else None,
        "best_side": best["side"] if best else None,
        "best_opened": str(best["opened_ts"]) if best else None,
        "best_pnl": round(float(best["pnl"]), 2) if best else None,
        "summary": robust_summary,
        "cagr7": r300.cagr7(robust_summary),
    }
    fresh_result = run_replay(final_fresh_selection, final["construction"], final["brake"], trades=final["trades"], size_at=final_size_at)
    fresh_summary = summary(fresh_result)
    fresh_item = {"baseline": fresh_base_summary, "chosen": fresh_summary}
    print(f"robustness w/o best: net {robust_summary['pnl_net']:.2f} cagr7 {robust_item['cagr7']:.2f}%", flush=True)
    print(f"fresh chosen: net {fresh_summary['pnl_net']:.2f} ddC {fresh_summary['max_drawdown_peak_pct']:.2f}% ddM {fresh_summary['marked_max_drawdown_peak_pct']:.2f}%", flush=True)

    # --- engine check -----------------------------------------------------
    engine_out: dict[str, dict] = {}
    engine_match = False
    engine_supported = bool(final.get("engine_supported"))
    if engine_supported:
        list_2026 = sorted(set(LIST_2026) | set(CORE))
        engine_kwargs = {
            "strategy_id": final["strategy_id"],
            "params": final["params"],
            "risk": final["risk"],
            "timeframe": final["timeframe"],
        }
        selection_2026 = {month: set(list_2026) for month in r300.months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)}
        replay_2026 = run_replay(selection_2026, final["construction"], final["brake"], trades=final["trades"])
        engine_2026 = r305.run_engine(
            list_2026,
            final["construction"],
            final["brake"],
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            WINDOW_END,
            selection="fixed",
            **engine_kwargs,
        )
        engine_out["2026_only"] = {
            "replay": summary(replay_2026),
            "engine": engine_2026,
            "match": r300._match(
                summary(replay_2026),
                engine_2026,
                "the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw.",
            ),
        }
        print(f"engine 2026: replay {engine_out['2026_only']['replay']['pnl_net']:.2f}/{engine_out['2026_only']['replay']['trades']} engine {engine_2026['pnl_net']:.2f}/{engine_2026['trades']}", flush=True)
        selection_full = {month: set(list_2026) for month in r300.months_between(FRESH_START, WINDOW_END)}
        replay_full = run_replay(selection_full, final["construction"], final["brake"], trades=final["trades"])
        engine_full = r305.run_engine(list_2026, final["construction"], final["brake"], FRESH_START, WINDOW_END, selection="fixed", **engine_kwargs)
        engine_out["2024_2026"] = {
            "replay": summary(replay_full),
            "engine": engine_full,
            "match": r300._match(
                summary(replay_full),
                engine_full,
                "the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw.",
            ),
        }
        print(f"engine 2024-2026: replay {engine_out['2024_2026']['replay']['pnl_net']:.2f}/{engine_out['2024_2026']['replay']['trades']} engine {engine_full['pnl_net']:.2f}/{engine_full['trades']}", flush=True)
        engine_match = all(item["match"]["accepted"] for item in engine_out.values())
    else:
        print("engine check skipped: the final choice uses a mechanism the engine does not implement yet", flush=True)
    if ship and not engine_match:
        ship = False
        reason = "the variant passed the replay bars but the real engine did not match within 5%"
    print(f"engine match: {engine_match} ship: {ship}", flush=True)

    # --- Monte Carlo ------------------------------------------------------
    mc_out = None
    if final_result["rows"]:
        rows = final_result["rows"]
        per_year = max(1, int(round(len(rows) / 7.0)))
        mc_out = r300.monte_carlo(r300.trade_returns(rows), float(final["construction"].get("risk_pct", 1.0)), per_year)

    data_hashes = {f"{symbol}_4h.csv": r300.sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS}
    funding_hashes = {name: r300.sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}

    report = {
        "schema": "ezur-bot-round-0.3.9-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": BASE_PARAMS, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "hypotheses": {
            "regime": len(REGIME_VARIANTS),
            "month": len(MONTH_FILTERS),
            "vol": len(VOL_FILTERS),
            "strategy": len(STRATEGY_VARIANTS),
            "combo": len(COMBO_VARIANTS),
        },
        "labels": {
            "regime": "regime risk scaling variants",
            "month": "month-of-year entry filters",
            "vol": "Bitcoin volatility regime filters",
            "strategy": "breakout, RSI and ADX variants",
            "combo": "combinations",
        },
        "tested_line": TESTED_LINE,
        "baseline": {
            "rule": "baseline",
            "construction": BASE_CONSTRUCTION,
            "brake": BASE_BRAKE,
            "summary": base_summary,
            "cagr7": base_cagr7,
            "fresh": fresh_base_summary,
        },
        "baseline_8": base8_item,
        "regime": regime_out,
        "month": month_out,
        "vol": vol_out,
        "strategy": strategy_out,
        "combo": combo_out,
        "chosen": {
            "name": final["name"],
            "stage": final["stage"],
            "rule": final["rule_name"],
            "rule_params": final["rule"],
            "params": final["construction"],
            "brake": final["brake"],
            "strategy_id": final["strategy_id"],
            "strategy_params": final["params"],
            "strategy_risk": final["risk"],
            "timeframe": final["timeframe"],
            "regime": final.get("regime"),
            "regime_spec": REGIME_VARIANTS.get(final["regime"]) if final.get("regime") else None,
            "month": final.get("month"),
            "month_spec": MONTH_FILTERS.get(final["month"]) if final.get("month") else None,
            "vol": final.get("vol"),
            "vol_spec": VOL_FILTERS.get(final["vol"]) if final.get("vol") else None,
            "engine_supported": engine_supported,
            "summary": final_summary,
            "cagr7": final_cagr7,
            "net_without_best": net_without_best(final_result),
            "lists": final_lists,
        },
        "robustness": robust_item,
        "fresh": fresh_item,
        "engine": engine_out,
        "monte_carlo": mc_out,
        "decision": {
            "ship": ship,
            "reason": reason,
            "name": final["name"],
            "stage": final["stage"],
            "engine_match": engine_match,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
