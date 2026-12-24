#!/usr/bin/env python3
"""Round 0.3.6 research: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R, and combinations.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.3.6-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.3.1/0.3.4/0.3.5 chosen construction (rule
  year_pf16_n75_dd30_core, construction corr0_vol048_short085, brake
  20/100/125) on the 28 coins.
- Stage A: channel_trend filters and risk management on the 8 active coins.
- Stage B: Donchian channel ensemble on the 8 active coins.
- Stage C: funding crowding filter (percentile of the trailing funding
  distribution) on the baseline 28-coin trades.
- Stage D: combinations of the pre-registered ideas.
- a passing variant is re-run on all 28 base coins and on the 40-coin pool.
- the real engine checks the final choice on 2024-2026 and 2026 only.
"""
from __future__ import annotations

import bisect
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import run_300_research as r300  # noqa: E402
from tools import run_305_research as r305  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_300 = OUT / "round-0.3.0-report.json"
REPORT_305 = OUT / "round-0.3.5-report.json"
PREREG = OUT / "round-0.3.6-preregistration.md"
REPORT = OUT / "round-0.3.6-report.json"
NOTE = OUT / "round-0.3.6-strategy.md"
WORK = ROOT / ".build" / "round306"
CACHE_300 = ROOT / ".build" / "round300"
CACHE_305 = ROOT / ".build" / "round305"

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

BASE_CAGR = r300.BASE_CAGR
BASE_CLOSED_DD = r300.BASE_CLOSED_DD
BASE_MARKED_DD = r300.BASE_MARKED_DD
BASE_NET = r300.BASE_NET
BASE_ROBUST_NET = r300.BASE_ROBUST_NET
BASE_FRESH_NET = r300.BASE_FRESH_NET
BASE_FRESH_CLOSED_DD = r300.BASE_FRESH_CLOSED_DD
BASE_FRESH_MARKED_DD = r300.BASE_FRESH_MARKED_DD

STRATEGY_VARIANTS: dict[str, dict] = {
    # Signal quality (channel_trend on 4h bars).
    "vol_12": {"params": {"vol_period": 20, "vol_mult": 1.2}},
    "vol_15": {"params": {"vol_period": 20, "vol_mult": 1.5}},
    "slope_10": {"params": {"filter_slope_bars": 10}},
    "slope_20": {"params": {"filter_slope_bars": 20}},
    "filter_days_100": {"params": {"filter_days": 100}},
    "filter_days_200": {"params": {"filter_days": 200}},
    "mom_30": {"params": {"momentum_days": 30, "momentum_min": 0.0}},
    "mom_60": {"params": {"momentum_days": 60, "momentum_min": 0.0}},
    "compression_08": {"params": {"atr_ratio_max": 0.8}},
    "compression_09": {"params": {"atr_ratio_max": 0.9}},
    "body_70": {"params": {"body_min": 0.7}},
    # Risk management.
    "partial_10": {"risk": {"partial_exit_at_r": 1.0, "partial_exit_fraction": 0.5}},
    "partial_15": {"risk": {"partial_exit_at_r": 1.5, "partial_exit_fraction": 0.5}},
    "reentry_1": {"risk": {"reentry_after_stop": 1, "reentry_window_bars": 3}},
    "be_05": {"risk": {"breakeven_at_r": 0.5}},
    "be_15": {"risk": {"breakeven_at_r": 1.5}},
    "trail_r_10": {"risk": {"trail_after_r": 1.0, "trail_gap_r": 0.5}},
    "pyramid_2": {"risk": {"max_pyramid_adds": 2}},
    "hold_100": {"risk": {"max_hold_bars": 100}},
    # Funding filter (absolute bps per 8h, all four funding coins).
    "funding_0": {"funding_bps": 0.0},
    "funding_1": {"funding_bps": 1.0},
    "funding_2": {"funding_bps": 2.0},
}

ENSEMBLE_VARIANTS: dict[str, dict] = {
    "ensemble_2of4": {"channels": [20, 40, 80, 160], "min_votes": 2},
    "ensemble_3of4": {"channels": [20, 40, 80, 160], "min_votes": 3},
    "ensemble_4of4": {"channels": [20, 40, 80, 160], "min_votes": 4},
    "ensemble_2of3": {"channels": [20, 40, 80], "min_votes": 2},
    "ensemble_3of3": {"channels": [20, 40, 80], "min_votes": 3},
    "ensemble_3of5": {"channels": [10, 20, 40, 80, 160], "min_votes": 3},
}

CROWD_VARIANTS: dict[str, dict] = {
    "crowd_long_90": {"side": "long", "pct": 90.0, "window_days": 90},
    "crowd_long_95": {"side": "long", "pct": 95.0, "window_days": 90},
    "crowd_long_99": {"side": "long", "pct": 99.0, "window_days": 90},
    "crowd_both_90": {"side": "both", "pct": 90.0, "window_days": 90},
    "crowd_both_95": {"side": "both", "pct": 95.0, "window_days": 90},
    "crowd_long_95_180d": {"side": "long", "pct": 95.0, "window_days": 180},
    "crowd_abs_38": {"side": "long", "abs_bps": 3.8},
    "crowd_abs_50": {"side": "long", "abs_bps": 5.0},
}

COMBO_VARIANTS: dict[str, dict] = {
    "baseline_crowd_long_95": {"base": "baseline", "crowd": "crowd_long_95"},
    "baseline_crowd_both_95": {"base": "baseline", "crowd": "crowd_both_95"},
    "baseline_tilt": {"base": "baseline", "tilt": True},
    "trail_5_crowd_long_95": {"base": "trail_5", "crowd": "crowd_long_95"},
    "trail_5_crowd_both_95": {"base": "trail_5", "crowd": "crowd_both_95"},
    "stop_25_crowd_long_95": {"base": "stop_25", "crowd": "crowd_long_95"},
    "adx_20_crowd_long_95": {"base": "adx_20", "crowd": "crowd_long_95"},
    "vol_target_060_crowd_long_95": {
        "base": "baseline",
        "crowd": "crowd_long_95",
        "construction": {**BASE_CONSTRUCTION, "vol_target": 0.60},
    },
    "universe_40_mom60_crowd_long_95": {
        "base": "universe_40",
        "crowd": "crowd_long_95",
        "rule": {**BASE_RULE, "universe": 40, "momentum_days": 60, "momentum_min": 0.0},
    },
    "ensemble_2of4_crowd_long_95": {"base": "ensemble_2of4", "crowd": "crowd_long_95"},
    "ensemble_3of4_crowd_long_95": {"base": "ensemble_3of4", "crowd": "crowd_long_95"},
    "partial_15_crowd_long_95": {"base": "partial_15", "crowd": "crowd_long_95"},
    "vol_15_crowd_long_95": {"base": "vol_15", "crowd": "crowd_long_95"},
    "compression_08_crowd_long_95": {"base": "compression_08", "crowd": "crowd_long_95"},
}

# The 0.3.5 cached variants that the combinations reuse (8 active coins).
CACHED_305 = ("trail_5", "stop_25", "adx_20")

TESTED_LINE = (
    "What was tested: 22 strategy and risk variants on the 8 active coins, 6 Donchian channel "
    "ensemble variants, 8 funding crowding filters on the baseline 28-coin trades and 14 "
    "pre-registered combinations."
)

_fmt = r300._fmt


def _load_funding() -> dict[str, tuple[list[datetime], list[float]]]:
    out: dict[str, tuple[list[datetime], list[float]]] = {}
    for symbol, rel in FUNDING_FILES.items():
        path = ROOT / rel
        stamps: list[datetime] = []
        rates: list[float] = []
        if path.is_file():
            with path.open(encoding="utf-8") as handle:
                header = handle.readline().strip().split(",")
                index = {name: pos for pos, name in enumerate(header)}
                for line in handle:
                    parts = line.strip().split(",")
                    if len(parts) <= max(index.get("ts", 0), index.get("funding_rate", 2)):
                        continue
                    try:
                        stamp = r300.parse_ts(parts[index["ts"]])
                        rate = float(parts[index["funding_rate"]])
                    except (ValueError, KeyError):
                        continue
                    stamps.append(stamp)
                    rates.append(rate)
        out[symbol] = (stamps, rates)
    return out


def _funding_at(funding: dict, symbol: str, when: datetime) -> float | None:
    stamps, rates = funding.get(symbol, ([], []))
    if not stamps:
        return None
    index = bisect.bisect_right(stamps, when) - 1
    if index < 0:
        return None
    return rates[index]


def _funding_percentile(funding: dict, symbol: str, when: datetime, window_days: int) -> float | None:
    stamps, rates = funding.get(symbol, ([], []))
    if not stamps:
        return None
    index = bisect.bisect_right(stamps, when) - 1
    if index < 0:
        return None
    start = when - timedelta(days=window_days)
    left = bisect.bisect_left(stamps, start)
    window = rates[left : index + 1]
    if len(window) < 30:
        return None
    current = rates[index]
    return sum(1 for value in window if value <= current) / len(window) * 100.0


def _crowd_filter(rows: list[dict], variant: dict, funding: dict) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        symbol = row["symbol"]
        if symbol not in funding:
            out.append(row)
            continue
        when = row["opened_ts"]
        rate = _funding_at(funding, symbol, when)
        if rate is None:
            out.append(row)
            continue
        side = row["side"]
        drop = False
        if "abs_bps" in variant:
            bps = rate * 1e4
            if side == "long" and bps > float(variant["abs_bps"]):
                drop = True
        else:
            pct = _funding_percentile(funding, symbol, when, int(variant.get("window_days", 90)))
            if pct is not None:
                threshold = float(variant["pct"])
                if side == "long" and pct >= threshold:
                    drop = True
                elif side == "short" and variant.get("side") == "both" and pct <= 100.0 - threshold:
                    drop = True
        if not drop:
            out.append(row)
    return out


def _funding_tilt(funding: dict):
    def factor(symbol: str, side: str, when: datetime) -> float:
        rate = _funding_at(funding, symbol, when)
        if rate is None:
            return 1.0
        bps = rate * 1e4
        if side == "long":
            if bps <= 1.0:
                return 1.0
            return max(0.3, 1.0 - (bps - 1.0) / (3.8 - 1.0) * 0.7)
        if bps <= 0.0:
            return 0.5
        return min(1.2, 0.5 + bps / 3.8 * 0.7)

    return factor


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
        params = {**TRAIL, **params}
    elif strategy_id == "channel_ensemble":
        params = {
            "atr_period": 14,
            "stop_atr": 3.0,
            "rr": 6.0,
            "filter": 200,
            "adx_period": 14,
            "adx_min": 25.0,
            "long_only": False,
            "target_mode": "trailing",
            "trail_atr_k": 4.0,
            **params,
        }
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
    if "funding_bps" in changes:
        cfg["risk"]["max_funding_bps_8h"] = float(changes["funding_bps"])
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
        holdout_surface="round306",
    )
    rows = _trade_rows(result.trades, settings)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_bytes(json.dumps(rows).encode("utf-8"))
    return name, symbol, rows


def _cached_305(name: str) -> list[dict]:
    rows: list[dict] = []
    for symbol in ACTIVE:
        path = CACHE_305 / "jobs" / f"{name}_{symbol}.json"
        if not path.is_file():
            raise SystemExit(f"missing 0.3.5 cache: {path}")
        rows.extend(json.loads(path.read_text(encoding="utf-8")))
    return r300.normalize_rows(rows)


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append("# Round 0.3.6 strategy research: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R")
    lines.append("")
    lines.append(
        "Paper research only. No account, no key, no order. Tests 22 strategy and risk variants on the 8 active coins, 6 Donchian channel ensemble variants, 8 funding crowding filters on the baseline 28-coin trades and 14 pre-registered combinations against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below."
    )
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.3.6-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(
        f"- Hypotheses: {report['hypotheses']['strategy']} strategy and risk variants, {report['hypotheses']['ensemble']} channel ensemble variants, {report['hypotheses']['crowd']} funding crowding filters, {report['hypotheses']['combo']} combinations."
    )
    lines.append("")
    lines.append("## Baseline: the 0.3.1 chosen construction on 7 years")
    lines.append("")
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| {base['summary']['trades']} | {base['summary']['win_rate'] * 100:.1f}% | {base['summary']['profit_factor']:.2f} | {_fmt(base['summary']['pnl_net'])} | {base['summary']['return_pct']:.1f}% | {base['cagr7']:.2f}% | {base['summary']['max_drawdown_peak_pct']:.2f}% | {base['summary']['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in base['summary']['losing_years']) or 'none'} |"
    )
    lines.append("")
    lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(base["summary"]["years"].items())))
    lines.append("")
    lines.append("## Stage A and B: strategy, risk and channel ensemble variants (single-symbol backtests, 8 active coins)")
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
    lines.append("## Stage C: funding crowding filter (baseline 28-coin trades)")
    lines.append("")
    lines.append("| Variant | Rule | Dropped | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["crowd"].items():
        s = item["summary"]
        v = item.get("variant", {})
        rule = f"long pct >= {v.get('pct')}" if v.get("side") == "long" and "pct" in v else (f"both sides pct {v.get('pct')}" if "pct" in v else f"long bps > {v.get('abs_bps')}")
        lines.append(
            f"| {name} | {rule} | {item.get('dropped', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage D: combinations")
    lines.append("")
    lines.append("| Combo | Base | Filter | Dropped | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["combo"].items():
        s = item["summary"]
        c = item.get("combo", {})
        lines.append(
            f"| {name} | {c.get('base', '')} | {c.get('crowd') or ('tilt' if c.get('tilt') else 'none')} | {item.get('dropped', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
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
    lines.append("- Stage A and B screen on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins and on the 40-coin pool before it can ship.")
    lines.append("- The funding crowding filter drops a trade when the funding rate at entry sits in the top tail of its trailing distribution (90, 95 or 99 percentile over 90 or 180 days) for longs, or the bottom tail for shorts; coins without a funding file keep every trade.")
    lines.append("- The funding tilt scales the risk budget: longs keep full size while funding is at or below 1 bp per 8h and shrink to 30% at 3.8 bp; shorts take half size at zero or negative funding and grow to 1.2x at 3.8 bp.")
    lines.append("- The channel ensemble votes across several Donchian lengths; the stop, the trailing stop and the trend filter are the same as channel_trend.")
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
    report_305 = json.loads(REPORT_305.read_text(encoding="utf-8"))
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
    base_replay_trades = r300.rows_to_replay(base_rows)
    print(f"loaded {len(base_rows)} single-symbol trades from the 0.2.76 report")

    cache_path = CACHE_300 / "new_coins.json"
    if not cache_path.is_file():
        raise SystemExit(f"missing 0.3.0 new coins cache: {cache_path}")
    new_rows = r300.normalize_rows(json.loads(cache_path.read_text(encoding="utf-8")))
    rows_28 = base_rows
    rows_40 = r300.normalize_rows(base_rows + new_rows)
    print(f"40-coin pool: {len(rows_40)} single-symbol trades ({len(new_rows)} from the 12 new coins)")

    bars = {symbol: r300.load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: r300.daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = r300.correlation_lookup(returns)
    funding = _load_funding()
    print("funding files loaded:", {k: len(v[0]) for k, v in funding.items()}, flush=True)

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
    expected = report_305["baseline"]["summary"]
    for key in ("trades", "pnl_net", "max_drawdown_peak_pct", "marked_max_drawdown_peak_pct"):
        if abs(float(base_summary[key]) - float(expected[key])) > 0.01:
            print(f"WARNING baseline {key}: got {base_summary[key]} expected {expected[key]}")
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

    # --- stage A and B: strategy, risk and ensemble variants --------------
    all_changes: dict[str, dict] = dict(STRATEGY_VARIANTS)
    for name, params in ENSEMBLE_VARIANTS.items():
        all_changes[name] = {"strategy": "channel_ensemble", "params": params}
    jobs = [(name, symbol, changes) for name, changes in all_changes.items() for symbol in ACTIVE]
    raw_rows: dict[str, list[dict]] = {name: [] for name in all_changes}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name, symbol, rows in pool.map(_strategy_job, jobs):
            raw_rows[name].extend(rows)
            print(f"job {name} {symbol}: {len(rows)} trades", flush=True)
    strategy_out: dict[str, dict] = {}
    strategy_rows: dict[str, list[dict]] = {}
    for name, changes in all_changes.items():
        rows = r300.normalize_rows(raw_rows[name])
        strategy_rows[name] = rows
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["changes"] = changes
        item["change"] = r305.describe_variant(changes)
        item["strategy"] = changes.get("strategy") or "channel_trend"
        item["lists"] = lists
        strategy_out[name] = item
        print(
            f"variant {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- cached 0.3.5 variants used as combo bases -------------------------
    for name in CACHED_305:
        strategy_rows[name] = _cached_305(name)

    # --- stage C: funding crowding filter on the baseline 28 coins --------
    crowd_out: dict[str, dict] = {}
    for name, variant in CROWD_VARIANTS.items():
        filtered = _crowd_filter(rows_28, variant, funding)
        trades = r300.rows_to_replay(filtered)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["variant"] = variant
        item["dropped"] = len(rows_28) - len(filtered)
        item["lists"] = lists
        crowd_out[name] = item
        print(
            f"crowd {name}: dropped {item['dropped']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage D: combinations --------------------------------------------
    combo_out: dict[str, dict] = {}
    combo_rows: dict[str, list[dict]] = {}
    for name, combo in COMBO_VARIANTS.items():
        base_name = combo["base"]
        if base_name == "baseline":
            rows = rows_28
            symbols = BASE_SYMBOLS
            rule = combo.get("rule") or BASE_RULE
            construction = combo.get("construction") or BASE_CONSTRUCTION
        elif base_name == "universe_40":
            rows = rows_40
            symbols = SYMBOLS
            rule = combo.get("rule") or {**BASE_RULE, "universe": 40}
            construction = combo.get("construction") or BASE_CONSTRUCTION
        else:
            rows = strategy_rows[base_name]
            symbols = ACTIVE
            rule = BASE_RULE
            construction = combo.get("construction") or BASE_CONSTRUCTION
        filtered = _crowd_filter(rows, CROWD_VARIANTS[combo["crowd"]], funding) if combo.get("crowd") else rows
        combo_rows[name] = filtered
        trades = r300.rows_to_replay(filtered)
        selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=symbols)
        fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=symbols)
        size_at = _funding_tilt(funding) if combo.get("tilt") else None
        item = evaluate(selection, construction, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades, size_at=size_at)
        item["combo"] = combo
        item["dropped"] = len(rows) - len(filtered)
        item["lists"] = lists
        combo_out[name] = item
        print(
            f"combo {name}: dropped {item['dropped']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- re-run passing 8-coin variants on 28 and 40 coins ----------------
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
        crowd: str | None = None,
        tilt: bool = False,
        cagr7: float = 0.0,
    ) -> dict:
        return {
            "cagr7": cagr7,
            "name": name,
            "stage": stage,
            "construction": dict(construction),
            "brake": dict(BASE_BRAKE),
            "rule": dict(rule),
            "rule_name": rule_name,
            "strategy_id": changes.get("strategy") or "channel_trend",
            "params": dict(changes.get("params") or {}),
            "risk": (
                {"funding_filter_bps": {symbol: float(changes["funding_bps"]) for symbol in FUNDING_FILES}}
                if "funding_bps" in changes
                else None
            ),
            "timeframe": changes.get("timeframe"),
            "crowd": crowd,
            "tilt": tilt,
            "rows": rows,
            "trades": r300.rows_to_replay(rows),
            "symbols": list(symbols),
        }

    for name, item in strategy_out.items():
        if not item["passes"]:
            continue
        changes = all_changes[name]
        full_rows, rows_40_variant = rerun_rows(name, changes)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        full_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(full_rows))
        full_item["changes"] = changes
        full_item["change"] = r305.describe_variant(changes)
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
        item_40["change"] = r305.describe_variant(changes)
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

    for name, item in crowd_out.items():
        if not item["passes"]:
            continue
        variant = CROWD_VARIANTS[name]
        filtered = _crowd_filter(rows_28, variant, funding)
        passing_candidates.append(
            candidate_from(
                name,
                "crowd",
                filtered,
                list(BASE_SYMBOLS),
                BASE_RULE,
                "baseline",
                BASE_CONSTRUCTION,
                {},
                crowd=name,
                cagr7=item["cagr7"],
            )
        )

    for name, item in combo_out.items():
        if not item["passes"]:
            continue
        combo = COMBO_VARIANTS[name]
        base_name = combo["base"]
        if base_name in ("baseline", "universe_40"):
            if base_name == "baseline":
                rows = _crowd_filter(rows_28, CROWD_VARIANTS[combo["crowd"]], funding) if combo.get("crowd") else rows_28
                symbols = list(BASE_SYMBOLS)
                rule = combo.get("rule") or BASE_RULE
                rule_name = "baseline"
            else:
                rows = _crowd_filter(rows_40, CROWD_VARIANTS[combo["crowd"]], funding) if combo.get("crowd") else rows_40
                symbols = list(SYMBOLS)
                rule = combo.get("rule") or {**BASE_RULE, "universe": 40}
                rule_name = "universe_40"
            passing_candidates.append(
                candidate_from(
                    name,
                    "combo",
                    rows,
                    symbols,
                    rule,
                    rule_name,
                    combo.get("construction") or BASE_CONSTRUCTION,
                    {},
                    crowd=combo.get("crowd"),
                    tilt=bool(combo.get("tilt")),
                    cagr7=item["cagr7"],
                )
            )
            continue
        changes = all_changes[base_name]
        full_rows, rows_40_variant = rerun_rows(base_name, changes)
        for rows, symbols, rule, rule_name in (
            (full_rows, list(BASE_SYMBOLS), BASE_RULE, "baseline"),
            (rows_40_variant, list(SYMBOLS), {**BASE_RULE, "universe": 40}, "universe_40"),
        ):
            filtered = _crowd_filter(rows, CROWD_VARIANTS[combo["crowd"]], funding) if combo.get("crowd") else rows
            selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=symbols)
            fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=symbols)
            size_at = _funding_tilt(funding) if combo.get("tilt") else None
            rerun_item = evaluate(selection, combo.get("construction") or BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(filtered), size_at=size_at)
            print(
                f"rerun combo {name} {rule_name}: net {rerun_item['summary']['pnl_net']:.2f} cagr7 {rerun_item['cagr7']:.2f}% ddC {rerun_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {rerun_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {rerun_item['passes']} ({rerun_item['why']})",
                flush=True,
            )
            if rerun_item["passes"]:
                passing_candidates.append(
                    candidate_from(
                        name,
                        "combo",
                        filtered,
                        symbols,
                        rule,
                        rule_name,
                        combo.get("construction") or BASE_CONSTRUCTION,
                        changes,
                        crowd=combo.get("crowd"),
                        tilt=bool(combo.get("tilt")),
                        cagr7=rerun_item["cagr7"],
                    )
                )

    passing_candidates.sort(key=lambda row: (-row["cagr7"], row["name"]))
    final = {
        "cagr7": base_cagr7,
        "name": "baseline",
        "stage": "baseline",
        "construction": dict(BASE_CONSTRUCTION),
        "brake": dict(BASE_BRAKE),
        "rule": dict(BASE_RULE),
        "rule_name": "baseline",
        "strategy_id": "channel_trend",
        "params": dict(TRAIL),
        "risk": None,
        "timeframe": None,
        "crowd": None,
        "tilt": False,
        "rows": rows_28,
        "trades": base_replay_trades,
        "symbols": list(BASE_SYMBOLS),
    }
    ship = False
    reason = "no variant passed the pre-registered bars; the strategy stays as in round 0.3.1"
    if passing_candidates:
        final = passing_candidates[0]
        ship = True
        reason = f"{final['name']} passed every bar with the highest 7-year CAGR"
    final_selection, final_lists = r300.build_selection(final["rule"], WINDOW_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_fresh_selection, _ = r300.build_selection(final["rule"], FRESH_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_size_at = _funding_tilt(funding) if final.get("tilt") else None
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
    engine_supported = not final.get("crowd") and not final.get("tilt")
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
        print("engine check skipped: the final choice uses a funding filter the engine does not implement yet", flush=True)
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
        "schema": "ezur-bot-round-0.3.6-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": TRAIL, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "hypotheses": {
            "strategy": len(STRATEGY_VARIANTS),
            "ensemble": len(ENSEMBLE_VARIANTS),
            "crowd": len(CROWD_VARIANTS),
            "combo": len(COMBO_VARIANTS),
        },
        "labels": {
            "strategy": "strategy and risk variants",
            "ensemble": "channel ensemble variants",
            "crowd": "funding crowding filters",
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
        "strategy": strategy_out,
        "crowd": crowd_out,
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
            "crowd": final.get("crowd"),
            "tilt": bool(final.get("tilt")),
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
