#!/usr/bin/env python3
"""Round 0.3.4 research: strategy families, more coins and timeframe combos.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.3.4-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.2.98/0.2.99/0.3.0/0.3.1 chosen construction (rule
  year_pf16_n75_dd30_core, construction corr0_vol048_short085, brake
  20/100/125) on the 28 coins.
- Stage A: new strategy families (trend, mean reversion, breakout, momentum,
  volatility, funding) on the 8 coins that ever pass the rule; a passing
  variant is re-run on all 28 coins and on the 40-coin pool.
- Stage B: timeframe combos (4h with a 50/100-day filter, 8h and 12h with a
  200-day filter).
- Stage C: more coins (the 40-coin pool with the baseline rule and momentum
  and core rules).
- the real engine checks the final choice on 2024-2026 and 2026 only.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import run_300_research as r300  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_297 = OUT / "round-0.2.97-report.json"
REPORT_300 = OUT / "round-0.3.0-report.json"
PREREG = OUT / "round-0.3.4-preregistration.md"
REPORT = OUT / "round-0.3.4-report.json"
NOTE = OUT / "round-0.3.4-strategy.md"
WORK = ROOT / ".build" / "round304"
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

# The pre-registered acceptance bars (docs/research/round-0.3.4-preregistration.md).
BASE_CAGR = r300.BASE_CAGR
BASE_CLOSED_DD = r300.BASE_CLOSED_DD
BASE_MARKED_DD = r300.BASE_MARKED_DD
BASE_NET = r300.BASE_NET
BASE_ROBUST_NET = r300.BASE_ROBUST_NET
BASE_FRESH_NET = r300.BASE_FRESH_NET
BASE_FRESH_CLOSED_DD = r300.BASE_FRESH_CLOSED_DD
BASE_FRESH_MARKED_DD = r300.BASE_FRESH_MARKED_DD

TRAILING = {"atr_period": 14, "stop_atr": 3.0, "rr": 6.0, "target_mode": "trailing", "trail_atr_k": 4.0}

STRATEGY_VARIANTS: dict[str, dict] = {
    # Trend: moving-average cross filtered by the long average.
    "trend_9_21": {
        "strategy": "trend",
        "params": {"fast": 9, "slow": 21, "trend": 200, "atr_period": 14, "stop_atr": 1.5, "rr": 1.5},
    },
    "trend_20_50": {
        "strategy": "trend",
        "params": {"fast": 20, "slow": 50, "trend": 200, "atr_period": 14, "stop_atr": 2.0, "rr": 3.0},
    },
    "trend_50_100": {
        "strategy": "trend",
        "params": {"fast": 50, "slow": 100, "trend": 200, "atr_period": 14, "stop_atr": 2.5, "rr": 4.0},
    },
    # Mean reversion: Bollinger fade.
    "fade_20_2": {
        "strategy": "fade",
        "params": {"period": 20, "sigma": 2.0, "atr_period": 14, "stop_atr": 1.0, "require_close_inside": True},
    },
    "fade_50_25": {
        "strategy": "fade",
        "params": {"period": 50, "sigma": 2.5, "atr_period": 14, "stop_atr": 1.5, "require_close_inside": True},
    },
    "fade_20_25": {
        "strategy": "fade",
        "params": {"period": 20, "sigma": 2.5, "atr_period": 14, "stop_atr": 1.5, "require_close_inside": True},
    },
    # Breakout: Donchian channel without the trend filter.
    "donchian_20": {
        "strategy": "donchian",
        "params": {"channel": 20, "atr_period": 14, "stop_atr": 1.2, "rr": 2.0},
    },
    "donchian_55": {
        "strategy": "donchian",
        "params": {"channel": 55, "atr_period": 14, "stop_atr": 2.0, "rr": 4.0},
    },
    "donchian_30": {
        "strategy": "donchian",
        "params": {"channel": 30, "atr_period": 14, "stop_atr": 3.0, "rr": 6.0},
    },
    # Breakout: channel_trend with new settings.
    "channel_50": {"params": {"channel": 50}},
    "channel_30_filter_100": {"params": {"filter": 100}},
    "channel_30_filter_0": {"params": {"filter": 0}},
    "channel_20_filter_100": {"params": {"channel": 20, "filter": 100}},
    # Momentum: time-series momentum.
    "momentum_30": {"strategy": "momentum", "params": {"lookback": 30, "threshold_pct": 0.0, "trend": 200, **TRAILING}},
    "momentum_60": {"strategy": "momentum", "params": {"lookback": 60, "threshold_pct": 0.0, "trend": 200, **TRAILING}},
    "momentum_30_10": {"strategy": "momentum", "params": {"lookback": 30, "threshold_pct": 10.0, "trend": 200, **TRAILING}},
    # Volatility: breakout of the bar's own ATR.
    "volbreak_10": {"strategy": "volbreak", "params": {"move_atr": 1.0, "trend": 200, **TRAILING}},
    "volbreak_15": {"strategy": "volbreak", "params": {"move_atr": 1.5, "trend": 200, **TRAILING}},
    "volbreak_20": {"strategy": "volbreak", "params": {"move_atr": 2.0, "trend": 200, **TRAILING}},
    # Volatility filters the engine already has.
    "atr_min_10": {"params": {"atr_pct_min": 1.0}},
    "atr_max_25": {"params": {"atr_pct_max": 2.5}},
    "breakout_05": {"params": {"min_breakout_atr": 0.5}},
    # Funding filter.
    "funding_2": {"funding_bps": 2.0},
    "funding_15": {"funding_bps": 15.0},
    # Timeframe combos.
    "tf_4h_filter_days_50": {"params": {"filter_days": 50}},
    "tf_4h_filter_days_100": {"params": {"filter_days": 100}},
    "tf_8h_filter_days_200": {"timeframe": "8h", "params": {"filter_days": 200}},
    "tf_12h_filter_days_200": {"timeframe": "12h", "params": {"filter_days": 200}},
}

RULE_CANDIDATES: dict[str, dict] = {
    "universe_40": {**BASE_RULE, "universe": 40},
    "universe_40_core8": {**BASE_RULE, "universe": 40, "core": list(ACTIVE)},
    "universe_40_top8": {**BASE_RULE, "universe": 40, "top": 8},
    "universe_40_mom90": {**BASE_RULE, "universe": 40, "momentum_days": 90, "momentum_min": 0.0},
    "universe_40_mom180": {**BASE_RULE, "universe": 40, "momentum_days": 180, "momentum_min": 0.0},
    "universe_40_top5_mom90": {
        **BASE_RULE,
        "universe": 40,
        "momentum_days": 90,
        "momentum_mode": "top",
        "momentum_top": 5,
    },
    "universe_40_beat_btc": {**BASE_RULE, "universe": 40, "momentum_days": 90, "momentum_mode": "btc"},
}

TESTED_LINE = (
    "What was tested: 6 strategy families (trend, mean reversion, breakout, momentum, volatility, funding), "
    "4 timeframe combos and 7 coin rules on the 40-coin pool."
)

_fmt = r300._fmt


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
    csv_path = DATA / f"{symbol}_4h.csv" if timeframe == "4h" else WORK / f"tf_{timeframe}" / f"{symbol}_4h.csv"
    strategy = resolve_strategy(strategy_id, params)
    result = run_backtest(
        settings,
        csv_path,
        strategy=strategy,
        start=WINDOW_START,
        end=WINDOW_END,
        holdout_study=True,
        holdout_surface="round304",
    )
    rows = _trade_rows(result.trades, settings)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_bytes(json.dumps(rows).encode("utf-8"))
    return name, symbol, rows


def engine_settings(
    symbols: list[str],
    construction: dict,
    brake: dict,
    *,
    selection: str = "fixed",
    core: list[str] | None = None,
    strategy_id: str = "channel_trend",
    params: dict | None = None,
    risk: dict | None = None,
    timeframe: str | None = None,
):
    from server.config import Settings
    from server.presets import _coin_item

    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    base["strategy"]["id"] = strategy_id
    if timeframe:
        base["strategy"]["timeframe"] = timeframe
        if "timeframe_signal" in base["strategy"]:
            base["strategy"]["timeframe_signal"] = None
    base["strategy"]["params"] = (
        {**TRAIL, **(params or {})} if strategy_id == "channel_trend" else dict(params or {})
    )
    base["risk"].update(PYRAMID)
    base["risk"]["risk_per_trade_pct"] = 1.0
    base["risk"]["max_hold_bars"] = 1000
    base["risk"]["max_trades_per_day"] = 6
    base["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    base["risk"]["max_drawdown_pct"] = float(brake["limit"])
    base["risk"]["soft_brake_floor"] = float(brake["floor"])
    base["risk"]["soft_brake_halt_multiple"] = float(brake["halt"])
    if risk:
        base["risk"].update(risk)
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
        "max_concurrent": int(construction.get("max_concurrent", 4)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
        "selection": selection,
        "min_trades": int(BASE_RULE["min_trades"]),
        "min_pf": float(BASE_RULE["min_pf"]),
        "max_dd_pct": float(BASE_RULE["max_dd"]) * 100.0,
        "rebalance": "yearly",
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
    core: list[str] | None = None,
    strategy_id: str = "channel_trend",
    params: dict | None = None,
    risk: dict | None = None,
    timeframe: str | None = None,
    data_dir: Path | None = None,
) -> dict:
    from server.backtest import run_portfolio_backtest

    settings = engine_settings(
        symbols,
        construction,
        brake,
        selection=selection,
        core=core,
        strategy_id=strategy_id,
        params=params,
        risk=risk,
        timeframe=timeframe,
    )
    result = run_portfolio_backtest(settings, data_dir or DATA, symbols, start=start, end=end)
    total = result.metrics.get("pnl_net", 0.0)
    years: dict[str, float] = {}
    for trade in result.trades:
        key = str(trade.closed_ts.year)
        years[key] = round(years.get(key, 0.0) + float(trade.pnl_net), 2)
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
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
    }


def describe_variant(changes: dict) -> str:
    parts: list[str] = []
    if changes.get("strategy"):
        parts.append(f"strategy {changes['strategy']}")
    if changes.get("timeframe"):
        parts.append(f"{changes['timeframe']} bars")
    if changes.get("funding_bps") is not None:
        parts.append(f"funding filter {changes['funding_bps']:g} bps")
    for key, value in (changes.get("params") or {}).items():
        parts.append(f"{key} {value}")
    return ", ".join(parts) or "baseline"


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append("# Round 0.3.4 strategy research: strategy families, more coins and timeframe combos")
    lines.append("")
    lines.append(
        "Paper research only. No account, no key, no order. Tests 6 strategy families, 4 timeframe combos and 7 coin rules on the 40-coin pool against the shipped 0.3.1 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below."
    )
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.3.4-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(f"- Hypotheses: {report['hypotheses']['rules']} coin rules, {report['hypotheses']['strategy']} strategy variants (strategy families and timeframe combos).")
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
    lines.append("## Stage A and B: strategy families and timeframe combos (single-symbol backtests, 8 active coins)")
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
    lines.append("## Stage C: more coins (40-coin pool, baseline single-symbol trades)")
    lines.append("")
    lines.append("| Rule | Coins | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["rules"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {item.get('universe', 40)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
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
    lines.append("- The single-symbol runs charge real funding for BTC, ETH, SOL and XRP and use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP off), except the funding variants that set the filter to 2 or 15 bps for all four.")
    lines.append("- The 12 new coins have shorter OKX history; SEI and ENA only start in late 2025, so they can only trade in the last part of the window.")
    lines.append("- The 8-hour and 12-hour bars are resampled from the 4h files; the first bars are warmup, so the slower bars start trading later.")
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
    report_297 = json.loads(REPORT_297.read_text(encoding="utf-8"))
    report_300 = json.loads(REPORT_300.read_text(encoding="utf-8"))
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
    new_rows: list[dict] = []
    if cache_path.is_file():
        try:
            new_rows = r300.normalize_rows(json.loads(cache_path.read_text(encoding="utf-8")))
            print(f"loaded {len(new_rows)} new coin trades from the 0.3.0 cache")
        except (OSError, ValueError, KeyError):
            new_rows = []
    if not new_rows:
        new_jobs = [("baseline_new", symbol, {}) for symbol in NEW_COINS]
        new_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for _, symbol, rows in pool.map(_strategy_job, new_jobs):
                new_raw.extend(rows)
                print(f"new coin job {symbol}: {len(rows)} trades")
        new_rows = r300.normalize_rows(new_raw)
        WORK.mkdir(parents=True, exist_ok=True)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        (WORK / "new_coins.json").write_bytes(
            json.dumps(
                [
                    {**row, "opened_ts": row["opened_ts"].isoformat(), "closed_ts": row["closed_ts"].isoformat()}
                    for row in new_rows
                ],
                indent=1,
            ).encode("utf-8")
        )
    rows_28 = base_rows
    rows_40 = r300.normalize_rows(base_rows + new_rows)
    trades_40 = r300.rows_to_replay(rows_40)
    print(f"40-coin pool: {len(rows_40)} single-symbol trades ({len(new_rows)} from the 12 new coins)")

    bars = {symbol: r300.load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: r300.daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = r300.correlation_lookup(returns)

    for tf, hours in {"8h": 8, "12h": 12}.items():
        for symbol in BASE_SYMBOLS:
            r300.resample_csv(DATA / f"{symbol}_4h.csv", WORK / f"tf_{tf}" / f"{symbol}_4h.csv", symbol, hours)
        print(f"resampled {len(BASE_SYMBOLS)} base coins to {tf}")

    def run_replay(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict | None = None,
        *,
        trades=None,
        marked: bool = True,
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
    ) -> dict:
        result = run_replay(selection, construction, brake, trades=trades)
        s = summary(result)
        item = {"summary": s, "cagr7": r300.cagr7(s), "net_without_best": net_without_best(result)}
        ok, why = judge_basic(item)
        if not ok:
            item["passes"] = False
            item["why"] = why
            return item
        source = trades if trades is not None else base_replay_trades
        robust_result = run_replay(selection, construction, brake, trades=without_best_trades(result, source))
        robust_summary = summary(robust_result)
        robust = {"summary": robust_summary, "cagr7": r300.cagr7(robust_summary)}
        fresh_result = run_replay(fresh_selection, construction, brake, trades=trades)
        fresh = {"summary": summary(fresh_result)}
        passes, why = judge_extra(item, robust, fresh)
        item["passes"] = passes
        item["why"] = why
        item["robust"] = robust
        item["fresh"] = fresh
        return item

    # --- baseline ---------------------------------------------------------
    base_selection, base_lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    expected_lists = report_297["chosen"]["lists"]
    for day, coins in expected_lists.items():
        got = base_lists.get(day, [])
        if sorted(got) != sorted(coins):
            print(f"WARNING baseline list {day}: got {got} expected {coins}")
    base_result = run_replay(base_selection, BASE_CONSTRUCTION, BASE_BRAKE)
    base_summary = summary(base_result)
    base_cagr7 = r300.cagr7(base_summary)
    print(
        f"baseline 7y: net {base_summary['pnl_net']:.2f} cagr7 {base_cagr7:.2f}% closedDD {base_summary['max_drawdown_peak_pct']:.2f}% markedDD {base_summary['marked_max_drawdown_peak_pct']:.2f}%"
    )
    expected = report_300["baseline"]["summary"]
    for key in ("trades", "pnl_net", "max_drawdown_peak_pct", "marked_max_drawdown_peak_pct"):
        if abs(float(base_summary[key]) - float(expected[key])) > 0.01:
            print(f"WARNING baseline {key}: got {base_summary[key]} expected {expected[key]}")
    fresh_base_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    fresh_base_summary = summary(run_replay(fresh_base_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    print(
        f"fresh baseline: net {fresh_base_summary['pnl_net']:.2f} closedDD {fresh_base_summary['max_drawdown_peak_pct']:.2f}% markedDD {fresh_base_summary['marked_max_drawdown_peak_pct']:.2f}%"
    )

    # --- stage C: more coins (replay only) --------------------------------
    rules_out: dict[str, dict] = {}
    passing_rules: list[tuple[float, str, dict]] = []
    passing_candidates: list[tuple] = []
    for name, rule in RULE_CANDIDATES.items():
        selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, rows_40, bars=bars, symbols=SYMBOLS)
        fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, rows_40, bars=bars, symbols=SYMBOLS)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades_40)
        item["lists"] = lists
        item["universe"] = 40
        rules_out[name] = item
        if item["passes"]:
            passing_rules.append((item["cagr7"], name, rule))
            passing_candidates.append(
                {
                    "cagr7": item["cagr7"],
                    "name": name,
                    "stage": "rule",
                    "construction": dict(BASE_CONSTRUCTION),
                    "brake": dict(BASE_BRAKE),
                    "rule": dict(rule),
                    "rule_name": name,
                    "strategy_id": "channel_trend",
                    "params": dict(TRAIL),
                    "risk": None,
                    "timeframe": None,
                    "rows": rows_40,
                    "trades": trades_40,
                    "symbols": list(SYMBOLS),
                }
            )
        print(
            f"rule {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})"
        )

    # --- baseline on the 8 active coins (for the Stage A/B screen) --------
    active_rows = [row for row in rows_28 if row["symbol"] in ACTIVE]
    active_trades = r300.rows_to_replay(active_rows)
    base8_selection, _ = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_fresh, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_item = evaluate(base8_selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=base8_fresh, trades=active_trades)
    print(
        f"baseline 8 active coins: net {base8_item['summary']['pnl_net']:.2f} cagr7 {base8_item['cagr7']:.2f}% ddC {base8_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {base8_item['summary']['marked_max_drawdown_peak_pct']:.2f}%"
    )

    # --- stage A and B: strategy families and timeframe combos ------------
    jobs = [(name, symbol, changes) for name, changes in STRATEGY_VARIANTS.items() for symbol in ACTIVE]
    raw_rows: dict[str, list[dict]] = {name: [] for name in STRATEGY_VARIANTS}
    with ProcessPoolExecutor(max_workers=4) as pool:
        for name, symbol, rows in pool.map(_strategy_job, jobs):
            raw_rows[name].extend(rows)
            print(f"strategy job {name} {symbol}: {len(rows)} trades", flush=True)
    strategy_out: dict[str, dict] = {}
    strategy_rows: dict[str, list[dict]] = {}
    passing_strategy: list[str] = []
    for name, changes in STRATEGY_VARIANTS.items():
        rows = r300.normalize_rows(raw_rows[name])
        strategy_rows[name] = rows
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["changes"] = changes
        item["change"] = describe_variant(changes)
        item["strategy"] = changes.get("strategy") or "channel_trend"
        item["lists"] = lists
        strategy_out[name] = item
        if item["passes"]:
            passing_strategy.append(name)
        print(
            f"strategy {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- re-run passing variants on all 28 base coins, then 40 coins ------
    rest_base = [symbol for symbol in BASE_SYMBOLS if symbol not in ACTIVE]
    for name in passing_strategy:
        changes = STRATEGY_VARIANTS[name]
        rerun_jobs = [(name, symbol, changes) for symbol in rest_base]
        rerun_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for _, symbol, rows in pool.map(_strategy_job, rerun_jobs):
                rerun_raw.extend(rows)
                print(f"rerun 28 {name} {symbol}: {len(rows)} trades", flush=True)
        full_rows = r300.normalize_rows(strategy_rows[name] + rerun_raw)
        full_trades = r300.rows_to_replay(full_rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        full_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=full_trades)
        full_item["changes"] = changes
        full_item["change"] = describe_variant(changes)
        full_item["lists"] = lists
        strategy_out[name]["full_28"] = full_item
        print(
            f"rerun 28 {name}: net {full_item['summary']['pnl_net']:.2f} cagr7 {full_item['cagr7']:.2f}% ddC {full_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {full_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {full_item['passes']} ({full_item['why']})",
            flush=True,
        )
        if not full_item["passes"]:
            continue
        strategy_rows[name] = full_rows
        candidate = {
            "cagr7": full_item["cagr7"],
            "name": name,
            "stage": "strategy",
            "construction": dict(BASE_CONSTRUCTION),
            "brake": dict(BASE_BRAKE),
            "rule": dict(BASE_RULE),
            "rule_name": "baseline",
            "strategy_id": changes.get("strategy") or "channel_trend",
            "params": dict(changes.get("params") or {}),
            "risk": (
                {"funding_filter_bps": {symbol: float(changes["funding_bps"]) for symbol in FUNDING_FILES}}
                if "funding_bps" in changes
                else None
            ),
            "timeframe": changes.get("timeframe"),
            "rows": full_rows,
            "trades": full_trades,
            "symbols": list(BASE_SYMBOLS),
        }
        # Also check the 40-coin pool for the passing variant.
        new_jobs = [(name, symbol, changes) for symbol in NEW_COINS]
        new_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=4) as pool:
            for _, symbol, rows in pool.map(_strategy_job, new_jobs):
                new_raw.extend(rows)
                print(f"rerun 40 {name} {symbol}: {len(rows)} trades", flush=True)
        rows_40_variant = r300.normalize_rows(full_rows + new_raw)
        trades_40_variant = r300.rows_to_replay(rows_40_variant)
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, rows_40_variant, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, rows_40_variant, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=trades_40_variant)
        item_40["changes"] = changes
        item_40["change"] = describe_variant(changes)
        item_40["lists"] = lists_40
        strategy_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"] and item_40["cagr7"] > candidate["cagr7"]:
            candidate = {
                **candidate,
                "cagr7": item_40["cagr7"],
                "rule": rule_40,
                "rule_name": "universe_40",
                "rows": rows_40_variant,
                "trades": trades_40_variant,
                "symbols": list(SYMBOLS),
            }
        passing_candidates.append(candidate)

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
    final_result = run_replay(final_selection, final["construction"], final["brake"], trades=final["trades"])
    final_summary = summary(final_result)
    final_cagr7 = r300.cagr7(final_summary)
    print(f"final: {final['name']} stage {final['stage']} ship {ship} net {final_summary['pnl_net']:.2f} cagr7 {final_cagr7:.2f}%")

    # --- robustness and fresh window for the final -----------------------
    best_rows = sorted(final_result["rows"], key=lambda row: -float(row["pnl"]))
    best = best_rows[0] if best_rows else None
    robust_result = run_replay(final_selection, final["construction"], final["brake"], trades=without_best_trades(final_result, final["trades"]))
    robust_summary = summary(robust_result)
    robust_item = {
        "best_symbol": best["symbol"] if best else None,
        "best_side": best["side"] if best else None,
        "best_opened": str(best["opened_ts"]) if best else None,
        "best_pnl": round(float(best["pnl"]), 2) if best else None,
        "summary": robust_summary,
        "cagr7": r300.cagr7(robust_summary),
    }
    fresh_result = run_replay(final_fresh_selection, final["construction"], final["brake"], trades=final["trades"])
    fresh_summary = summary(fresh_result)
    fresh_item = {"baseline": fresh_base_summary, "chosen": fresh_summary}
    print(f"robustness w/o best: net {robust_summary['pnl_net']:.2f} cagr7 {robust_item['cagr7']:.2f}%")
    print(f"fresh chosen: net {fresh_summary['pnl_net']:.2f} ddC {fresh_summary['max_drawdown_peak_pct']:.2f}% ddM {fresh_summary['marked_max_drawdown_peak_pct']:.2f}%")

    # --- engine check -----------------------------------------------------
    engine_out: dict[str, dict] = {}
    list_2026 = sorted(set(LIST_2026) | set(CORE))
    engine_data_dir = WORK / f"tf_{final['timeframe']}" if final["timeframe"] else None
    engine_kwargs = {
        "strategy_id": final["strategy_id"],
        "params": final["params"],
        "risk": final["risk"],
        "timeframe": final["timeframe"],
        "data_dir": engine_data_dir,
    }
    selection_2026 = {month: set(list_2026) for month in r300.months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)}
    replay_2026 = run_replay(selection_2026, final["construction"], final["brake"], trades=final["trades"])
    engine_2026 = run_engine(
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
    engine_full = run_engine(list_2026, final["construction"], final["brake"], FRESH_START, WINDOW_END, selection="fixed", **engine_kwargs)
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
    if ship and not engine_match:
        ship = False
        reason = "the variant passed the replay bars but the real engine did not match within 5%"
    print(f"engine match: {engine_match} ship: {ship}")

    # --- Monte Carlo ------------------------------------------------------
    mc_out = None
    if final_result["rows"]:
        rows = final_result["rows"]
        per_year = max(1, int(round(len(rows) / 7.0)))
        mc_out = r300.monte_carlo(r300.trade_returns(rows), float(final["construction"].get("risk_pct", 1.0)), per_year)

    data_hashes = {f"{symbol}_4h.csv": r300.sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS}
    funding_hashes = {name: r300.sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}
    new_coins = {
        symbol: {
            "first_bar": bars[symbol][0][0].isoformat() if bars[symbol] else None,
            "last_bar": bars[symbol][-1][0].isoformat() if bars[symbol] else None,
            "rows": len(bars[symbol]),
        }
        for symbol in NEW_COINS
    }

    report = {
        "schema": "ezur-bot-round-0.3.4-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": TRAIL, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "new_coins": new_coins,
        "hypotheses": {
            "rules": len(RULE_CANDIDATES),
            "strategy": len(STRATEGY_VARIANTS),
        },
        "labels": {"rules": "coin rules", "strategy": "strategy variants"},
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
        "rules": rules_out,
        "strategy": strategy_out,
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
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
