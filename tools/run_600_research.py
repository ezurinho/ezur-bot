#!/usr/bin/env python3
"""Round 0.6.0 research: new data sources and regimes.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.6.0-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.3.9 shipped construction (channel_trend with no Sunday fills)
  on the 28 base coins.
- Stage A: market breadth filters on the baseline 28-coin trades (share of the
  five profile coins above their SMA(200)).
- Stage B: ETH/BTC regime filters on the baseline 28-coin trades.
- Stage C: aggregate funding regime filters on the baseline 28-coin trades.
- Stage D: Fear & Greed sentiment filters on the baseline 28-coin trades.
- Stage E: on-chain BTC active address filters on the baseline 28-coin trades.
- Stage F: BTC volatility percentile filters on the baseline 28-coin trades.
- Stage G: one-day timeframe variant on the four core coins (worker backtests).
- a passing variant is re-run on all 28 base coins and on the 40-coin pool.
- the final choice is checked against the real engine, the Monte Carlo, the
  walk-forward folds and the multiple-testing bars (deflated Sharpe and
  Bonferroni).
"""
from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
import time
from bisect import bisect_right
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from server import agent_gate as gate  # noqa: E402
from server.models import Bar  # noqa: E402
from server.strategy.regime import btc_vol_percentile, market_breadth_pct  # noqa: E402
from tools import run_300_research as r300  # noqa: E402
from tools import run_305_research as r305  # noqa: E402
from tools import run_306_research as r306  # noqa: E402
from tools import run_309_research as r309  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
PREREG = OUT / "round-0.6.0-preregistration.md"
REPORT = OUT / "round-0.6.0-report.json"
NOTE = OUT / "round-0.6.0-strategy.md"
WORK = ROOT / ".build" / "round600"
FNG_CSV = ROOT / "data" / "sentiment" / "fng_daily.csv"
ONCHAIN_CSV = ROOT / "data" / "onchain" / "btc_adr_act_cnt.csv"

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
PROFILE_COINS = ("BTC", "ETH", "FIL", "SOL", "XRP")

BASE_CAGR = 53.79
BASE_CLOSED_DD = 14.97
BASE_MARKED_DD = 15.74
BASE_NET = 483584.25
BASE_ROBUST_NET = 373596.56
BASE_FRESH_NET = 73235.50
BASE_FRESH_CLOSED_DD = 14.97
BASE_FRESH_MARKED_DD = 26.21

BREADTH_FILTERS: dict[str, dict] = {
    "skip_longs_breadth_lt_20": {"kind": "breadth", "side": "long", "op": "lt", "value": 20.0},
    "skip_longs_breadth_lt_30": {"kind": "breadth", "side": "long", "op": "lt", "value": 30.0},
    "skip_longs_breadth_lt_50": {"kind": "breadth", "side": "long", "op": "lt", "value": 50.0},
    "skip_all_breadth_lt_30": {"kind": "breadth", "side": "all", "op": "lt", "value": 30.0},
    "skip_all_breadth_lt_50": {"kind": "breadth", "side": "all", "op": "lt", "value": 50.0},
    "skip_longs_breadth_gt_90": {"kind": "breadth", "side": "long", "op": "gt", "value": 90.0},
    "skip_all_breadth_gt_90": {"kind": "breadth", "side": "all", "op": "gt", "value": 90.0},
    "skip_shorts_breadth_gt_70": {"kind": "breadth", "side": "short", "op": "gt", "value": 70.0},
}

ETHBTC_FILTERS: dict[str, dict] = {
    "skip_longs_ethbtc_below": {"kind": "ethbtc", "side": "long", "want": "above"},
    "skip_longs_ethbtc_above": {"kind": "ethbtc", "side": "long", "want": "below"},
    "skip_shorts_ethbtc_below": {"kind": "ethbtc", "side": "short", "want": "above"},
    "skip_shorts_ethbtc_above": {"kind": "ethbtc", "side": "short", "want": "below"},
    "skip_all_ethbtc_below": {"kind": "ethbtc", "side": "all", "want": "above"},
    "skip_all_ethbtc_above": {"kind": "ethbtc", "side": "all", "want": "below"},
}

FUNDING_FILTERS: dict[str, dict] = {
    "skip_longs_funding_p90": {"kind": "funding", "side": "long", "op": "gt_pct", "value": 90.0},
    "skip_longs_funding_p95": {"kind": "funding", "side": "long", "op": "gt_pct", "value": 95.0},
    "skip_longs_funding_gt_3": {"kind": "funding", "side": "long", "op": "gt", "value": 3.0},
    "skip_all_funding_p10": {"kind": "funding", "side": "all", "op": "lt_pct", "value": 10.0},
    "skip_all_funding_p90": {"kind": "funding", "side": "all", "op": "gt_pct", "value": 90.0},
    "skip_shorts_funding_p10": {"kind": "funding", "side": "short", "op": "lt_pct", "value": 10.0},
}

SENTIMENT_FILTERS: dict[str, dict] = {
    "skip_longs_fng_ge_75": {"kind": "fng", "side": "long", "op": "ge", "value": 75.0},
    "skip_longs_fng_ge_80": {"kind": "fng", "side": "long", "op": "ge", "value": 80.0},
    "skip_all_fng_le_25": {"kind": "fng", "side": "all", "op": "le", "value": 25.0},
    "skip_all_fng_le_10": {"kind": "fng", "side": "all", "op": "le", "value": 10.0},
    "skip_all_fng_ge_75": {"kind": "fng", "side": "all", "op": "ge", "value": 75.0},
    "skip_longs_fng_le_25": {"kind": "fng", "side": "long", "op": "le", "value": 25.0},
}

ONCHAIN_FILTERS: dict[str, dict] = {
    "skip_longs_onchain_below": {"kind": "onchain", "side": "long", "want": "above"},
    "skip_longs_onchain_above": {"kind": "onchain", "side": "long", "want": "below"},
    "skip_shorts_onchain_below": {"kind": "onchain", "side": "short", "want": "above"},
    "skip_shorts_onchain_above": {"kind": "onchain", "side": "short", "want": "below"},
    "skip_all_onchain_below": {"kind": "onchain", "side": "all", "want": "above"},
    "skip_all_onchain_above": {"kind": "onchain", "side": "all", "want": "below"},
}

VOL_FILTERS: dict[str, dict] = {
    "skip_all_vol_pct_gt_90": {"kind": "vol_pct", "side": "all", "op": "gt", "value": 90.0},
    "skip_all_vol_pct_gt_80": {"kind": "vol_pct", "side": "all", "op": "gt", "value": 80.0},
    "skip_longs_vol_pct_gt_90": {"kind": "vol_pct", "side": "long", "op": "gt", "value": 90.0},
    "skip_all_vol_pct_lt_10": {"kind": "vol_pct", "side": "all", "op": "lt", "value": 10.0},
    "skip_all_vol_pct_lt_20": {"kind": "vol_pct", "side": "all", "op": "lt", "value": 20.0},
    "skip_longs_vol_pct_lt_20": {"kind": "vol_pct", "side": "long", "op": "lt", "value": 20.0},
}

TIMEFRAME_VARIANTS: dict[str, dict] = {
    "timeframe_1d": {"timeframe": "1d", "symbols": list(CORE), "params": {}},
}

TESTED_LINE = (
    "What was tested: 8 market breadth filters, 6 ETH/BTC regime filters, 6 aggregate funding regime filters, "
    "6 Fear & Greed filters, 6 on-chain active address filters, 6 volatility percentile filters and 1 one-day timeframe variant."
)

_fmt = r300._fmt


def _load_full_bars(symbol: str) -> list[Bar]:
    out: list[Bar] = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            out.append(
                Bar(
                    t=r300.parse_ts(row["ts"]),
                    o=float(row["o"]),
                    h=float(row["h"]),
                    l=float(row["l"]),
                    c=float(row["c"]),
                    v=float(row.get("v") or 0.0),
                )
            )
    return out


def _ethbtc_series(eth_bars: list[Bar], btc_bars: list[Bar], sma_bars: int = 200) -> list[tuple[datetime, str]]:
    btc_close = {bar.t: float(bar.c) for bar in btc_bars}
    ratios: list[tuple[datetime, float]] = []
    for bar in eth_bars:
        close = btc_close.get(bar.t)
        if close and close > 0 and bar.c > 0:
            ratios.append((bar.t, float(bar.c) / close))
    out: list[tuple[datetime, str]] = []
    for index in range(sma_bars - 1, len(ratios)):
        window = [value for _, value in ratios[index - sma_bars + 1 : index + 1]]
        tide = sum(window) / len(window)
        if tide <= 0:
            continue
        out.append((ratios[index][0], "above" if ratios[index][1] > tide else "below"))
    return out


def _lookup(series: list[tuple[datetime, object]], when: datetime):
    if not series:
        return None
    stamps = [stamp for stamp, _ in series]
    index = bisect_right(stamps, when) - 1
    if index < 0:
        return None
    return series[index][1]


def _funding_aggregate(funding: dict) -> list[tuple[datetime, float]]:
    per_symbol: dict[datetime, list[float]] = {}
    for symbol in ("BTC", "ETH", "SOL", "XRP"):
        stamps, rates = funding.get(symbol, ([], []))
        for stamp, rate in zip(stamps, rates, strict=True):
            per_symbol.setdefault(stamp, []).append(float(rate) * 1e4)
    return [(stamp, sum(values) / len(values)) for stamp, values in sorted(per_symbol.items())]


def _funding_percentile_series(series: list[tuple[datetime, float]], window_days: int = 180) -> list[tuple[datetime, float]]:
    out: list[tuple[datetime, float]] = []
    for index, (stamp, value) in enumerate(series):
        cutoff = stamp - timedelta(days=window_days)
        history = [item for ts, item in series[: index + 1] if ts >= cutoff]
        if len(history) < 30:
            continue
        below = sum(1 for item in history if item <= value)
        out.append((stamp, round(100.0 * below / len(history), 1)))
    return out


def _load_fng() -> dict[date, float]:
    out: dict[date, float] = {}
    with FNG_CSV.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                out[date.fromisoformat(row["date"])] = float(row["value"])
            except (KeyError, ValueError):
                continue
    return out


def _onchain_series() -> list[tuple[date, str]]:
    rows: list[tuple[date, float]] = []
    with ONCHAIN_CSV.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                rows.append((date.fromisoformat(row["date"]), float(row["adr_act_cnt"])))
            except (KeyError, ValueError):
                continue
    rows.sort()
    out: list[tuple[date, str]] = []
    for index in range(29, len(rows)):
        window = [value for _, value in rows[index - 29 : index + 1]]
        tide = sum(window) / len(window)
        out.append((rows[index][0], "above" if rows[index][1] > tide else "below"))
    return out


def _lookup_day(series: list[tuple[date, object]], day: date):
    if not series:
        return None
    days = [stamp for stamp, _ in series]
    index = bisect_right(days, day) - 1
    if index < 0:
        return None
    return series[index][1]


def _feature_value(kind: str, row: dict, ctx: dict):
    opened = r300.parse_ts(row["opened_ts"])
    signal = opened - timedelta(hours=4)
    if kind == "breadth":
        return market_breadth_pct(ctx["profile_bars"], signal)
    if kind == "ethbtc":
        return _lookup(ctx["ethbtc"], signal)
    if kind == "funding":
        return _lookup(ctx["funding_pct"], opened)
    if kind == "fng":
        return ctx["fng"].get(opened.date())
    if kind == "onchain":
        return _lookup_day(ctx["onchain"], opened.date() - timedelta(days=1))
    if kind == "vol_pct":
        cache = ctx["vol_cache"]
        if signal not in cache:
            cache[signal] = btc_vol_percentile(ctx["btc_bars"], signal)
        return cache[signal]
    return None


def _filter_params(spec: dict) -> dict:
    """The strategy parameters that match one filter spec (empty when research only)."""
    kind = spec["kind"]
    if kind == "breadth":
        key = "breadth_min" if spec["op"] == "lt" else "breadth_max"
        return {key: float(spec["value"])}
    if kind == "ethbtc":
        scope = spec.get("side", "all")
        prefix = {"long": "longs", "short": "shorts", "all": "all"}[scope]
        return {"ethbtc_mode": f"{prefix}_{spec['want']}"}
    if kind == "vol_pct":
        key = "vol_percentile_max" if spec["op"] == "gt" else "vol_percentile_min"
        return {key: float(spec["value"])}
    return {}


def _matches(spec: dict, side: str, value) -> bool:
    if value is None:
        return False
    scope = spec.get("side", "all")
    if scope != "all" and scope != side:
        return False
    if spec["kind"] in ("ethbtc", "onchain"):
        return str(value) != spec["want"]
    op = spec["op"]
    number = float(value)
    target = float(spec["value"])
    if op == "lt":
        return number < target
    if op == "gt":
        return number > target
    if op == "ge":
        return number >= target
    if op == "le":
        return number <= target
    if op == "gt_pct":
        return number > target
    if op == "lt_pct":
        return number < target
    return False


def _filter_rows(rows: list[dict], spec: dict, ctx: dict) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        value = _feature_value(spec["kind"], row, ctx)
        if _matches(spec, str(row.get("side") or ""), value):
            continue
        out.append(row)
    return out


def _describe_filter(spec: dict) -> str:
    kind = spec["kind"]
    scope = spec.get("side", "all")
    who = {"long": "longs", "short": "shorts", "all": "all entries"}[scope]
    if kind == "breadth":
        word = "below" if spec["op"] == "lt" else "above"
        return f"skip {who} when breadth is {word} {spec['value']:g}%"
    if kind == "ethbtc":
        return f"skip {who} when ETH/BTC is {'below' if spec['want'] == 'above' else 'above'} its SMA(200)"
    if kind == "funding":
        if spec["op"] == "gt_pct":
            return f"skip {who} when aggregate funding is above its p{spec['value']:g} (180d)"
        if spec["op"] == "lt_pct":
            return f"skip {who} when aggregate funding is below its p{spec['value']:g} (180d)"
        return f"skip {who} when aggregate funding is above {spec['value']:g} bps/8h"
    if kind == "fng":
        word = {"ge": "at least", "le": "at most"}[spec["op"]]
        return f"skip {who} when Fear & Greed is {word} {spec['value']:g}"
    if kind == "onchain":
        return f"skip {who} when BTC active addresses are {'below' if spec['want'] == 'above' else 'above'} their 30-day SMA"
    if kind == "vol_pct":
        word = "above" if spec["op"] == "gt" else "below"
        return f"skip {who} when BTC 30-day volatility percentile is {word} {spec['value']:g}"
    return kind


def _run_jobs(jobs: list[tuple[str, str, dict]], workers: int = 4) -> None:
    pending = []
    for name, symbol, changes in jobs:
        cache_file = WORK / "jobs" / f"{name}_{symbol}.json"
        if not cache_file.is_file():
            pending.append([name, symbol, changes])
    if not pending:
        return
    chunks_dir = WORK / "chunks"
    chunks_dir.mkdir(parents=True, exist_ok=True)
    size = max(1, math.ceil(len(pending) / workers))
    procs = []
    for index in range(0, len(pending), size):
        chunk = pending[index : index + size]
        chunk_file = chunks_dir / f"chunk_{index // size}.json"
        chunk_file.write_text(json.dumps(chunk), encoding="utf-8")
        log = (WORK / f"worker_{index // size}.log").open("wb")
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "tools" / "run_600_worker.py"), str(chunk_file)],
            cwd=str(ROOT),
            stdout=log,
            stderr=log,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        procs.append((proc, log, chunk_file))
    for proc, log, chunk_file in procs:
        code = proc.wait()
        log.close()
        if code != 0:
            raise SystemExit(f"worker failed with exit {code}: {chunk_file}")


def _load_rows(name: str, symbols: list[str]) -> list[dict]:
    rows: list[dict] = []
    for symbol in symbols:
        cache_file = WORK / "jobs" / f"{name}_{symbol}.json"
        if not cache_file.is_file():
            raise SystemExit(f"missing job cache: {cache_file}")
        rows.extend(json.loads(cache_file.read_text(encoding="utf-8")))
    return r300.normalize_rows(rows)


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append("# Round 0.6.0 strategy research: market breadth, ETH/BTC, funding regime, Fear & Greed, on-chain and volatility percentile")
    lines.append("")
    lines.append(
        "Paper research only. No account, no key, no order. Tests 8 market breadth filters, 6 ETH/BTC regime filters, "
        "6 aggregate funding regime filters, 6 Fear & Greed filters, 6 on-chain active address filters, 6 volatility "
        "percentile filters and 1 one-day timeframe variant against the shipped 0.3.9 construction. The strategy, the "
        "profile and the 2027 coin list stay as they are unless a variant passes every bar below."
    )
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.6.0-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append("- Window: 2020-01-01 to 2026-12-01; the sealed holdout is not opened.")
    lines.append("- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(
        f"- Hypotheses: {report['hypotheses']['breadth']} market breadth filters, {report['hypotheses']['ethbtc']} ETH/BTC regime filters, "
        f"{report['hypotheses']['crowd']} aggregate funding regime filters, {report['hypotheses']['sentiment']} Fear & Greed filters, "
        f"{report['hypotheses']['onchain']} on-chain active address filters, {report['hypotheses']['vol']} volatility percentile filters "
        f"and {report['hypotheses']['timeframe']} one-day timeframe variant."
    )
    lines.append("")
    lines.append("## Baseline: the 0.3.9 shipped construction on 7 years")
    lines.append("")
    bs = base["summary"]
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    losing = ", ".join(str(year) for year in bs["losing_years"]) or "none"
    lines.append(
        f"| {bs['trades']} | {bs['win_rate'] * 100:.1f}% | {bs['profit_factor']:.2f} | {_fmt(bs['pnl_net'])} | {bs['return_pct']:.1f}% | "
        f"{base['cagr7']:.2f}% | {bs['max_drawdown_peak_pct']:.2f}% | {bs['marked_max_drawdown_peak_pct']:.2f}% | {losing} |"
    )
    lines.append("")
    years = ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(bs["years"].items()))
    lines.append(f"Per year: {years}")
    lines.append("")
    fresh = base["fresh"]
    lines.append(
        f"2024-2026 fresh start: {fresh['trades']} trades, net {_fmt(fresh['pnl_net'])}, closed DD {fresh['max_drawdown_peak_pct']:.2f}%, "
        f"marked DD {fresh['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fresh['losing_years']) or 'none'}."
    )
    lines.append("")

    def stage_table(title: str, key: str, describe, columns: str) -> None:
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for name, item in report[key].items():
            s = item["summary"]
            losing_years = ", ".join(str(year) for year in s["losing_years"]) or "none"
            lines.append(
                f"| {name} | {describe(name, item)} | {item.get('removed', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | "
                f"{s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {losing_years} | "
                f"{'yes' if item['passes'] else 'no'} | {item['why']} |"
            )
        lines.append("")

    stage_table("Stage A: market breadth filters (baseline 28-coin trades)", "breadth", lambda n, i: _describe_filter(i["filter"]), "")
    stage_table("Stage B: ETH/BTC regime filters (baseline 28-coin trades)", "ethbtc", lambda n, i: _describe_filter(i["filter"]), "")
    stage_table("Stage C: aggregate funding regime filters (baseline 28-coin trades)", "crowd", lambda n, i: _describe_filter(i["filter"]), "")
    stage_table("Stage D: Fear & Greed filters (baseline 28-coin trades)", "sentiment", lambda n, i: _describe_filter(i["filter"]), "")
    stage_table("Stage E: on-chain active address filters (baseline 28-coin trades)", "onchain", lambda n, i: _describe_filter(i["filter"]), "")
    stage_table("Stage F: volatility percentile filters (baseline 28-coin trades)", "vol", lambda n, i: _describe_filter(i["filter"]), "")

    lines.append("## Stage G: one-day timeframe variant (core coins)")
    lines.append("")
    lines.append("| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["timeframe"].items():
        s = item["summary"]
        losing_years = ", ".join(str(year) for year in s["losing_years"]) or "none"
        lines.append(
            f"| {name} | {item.get('change', 'one-day bars')} | {item.get('removed', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | "
            f"{s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {losing_years} | "
            f"{'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")

    lines.append("## Chosen")
    lines.append("")
    lines.append(f"- Name: {chosen['name']} (stage {chosen['stage']})")
    lines.append(f"- Strategy params: {json.dumps(chosen['strategy_params'], sort_keys=True)}")
    lines.append(
        f"- 7 years: {cs['trades']} trades, profit factor {cs['profit_factor']:.3f}, win rate {cs['win_rate'] * 100:.2f}%, "
        f"net {_fmt(cs['pnl_net'])}, 7-year CAGR {chosen['cagr7']:.2f}%, closed drawdown {cs['max_drawdown_peak_pct']:.2f}%, "
        f"marked drawdown {cs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in cs['losing_years']) or 'none'}."
    )
    rob = report["robustness"]
    rs = rob["summary"]
    lines.append(
        f"- Without the best trade: net {_fmt(rs['pnl_net'])}, CAGR {rob['cagr7']:.2f}%, closed drawdown {rs['max_drawdown_peak_pct']:.2f}%, "
        f"marked drawdown {rs['marked_max_drawdown_peak_pct']:.2f}%."
    )
    fr = report["fresh"]["chosen"]
    lines.append(
        f"- 2024-2026 fresh start: {fr['trades']} trades, net {_fmt(fr['pnl_net'])}, closed drawdown {fr['max_drawdown_peak_pct']:.2f}%, "
        f"marked drawdown {fr['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fr['losing_years']) or 'none'}."
    )
    for key, label in (("2026_only", "2026_only"), ("2024_2026", "2024_2026")):
        item = report["engine"][key]
        match = item["match"]
        lines.append(
            f"- Real engine {label}: replay {_fmt(item['replay']['pnl_net'])} / {item['replay']['trades']} trades against the engine "
            f"{_fmt(item['engine']['pnl_net'])} / {item['engine']['trades']} trades (net {match['net_diff_pct']:.2f}%, trades {match['trades_diff_pct']:.2f}%, "
            f"{'accepted' if match['accepted'] else 'rejected'})."
        )
    mc = report["monte_carlo"]
    lines.append(
        f"- Monte Carlo ({mc['runs']:,} draws of one year): median {mc['return_pct']['median']:+.2f}% (p5 {mc['return_pct']['p5']:+.2f}%, p95 {mc['return_pct']['p95']:+.2f}%), "
        f"median max drawdown {mc['max_drawdown_pct']['median']:.2f}% (p95 {mc['max_drawdown_pct']['p95']:.2f}%), "
        f"{mc['chance_losing_year'] * 100:.1f}% chance of a losing year, {mc['chance_ruin'] * 100:.1f}% ruin."
    )
    wf = report["walk_forward"]
    lines.append(f"- Walk-forward: {wf['positive_folds']} of {wf['folds_requested']} folds positive, out-of-sample profit factor {wf['oos_pf']}.")
    mt = report["multiple_testing"]
    lines.append(
        f"- Multiple testing: deflated Sharpe {mt['dsr']} (bar {gate.GATE_BARS['dsr_min']}), Bonferroni p {mt['bonferroni_p']} "
        f"(bar {gate.GATE_BARS['bonferroni_alpha']}), {mt['trials']} trials counted."
    )
    lines.append("")
    lines.append("## Decision")
    lines.append("")
    lines.append(f"- Ship: {'yes' if report['decision']['ship'] else 'no'}.")
    lines.append(f"- Reason: {report['decision']['reason']}.")
    lines.append("")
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
    sun_rows = r309.r308._filter_rows(base_rows, {"weekdays": [6]})
    print(f"loaded {len(base_rows)} single-symbol trades; {len(sun_rows)} after the Sunday fill filter", flush=True)

    cache_path = r309.CACHE_300 / "new_coins.json"
    if not cache_path.is_file():
        raise SystemExit(f"missing 0.3.0 new coins cache: {cache_path}")
    new_rows = r300.normalize_rows(json.loads(cache_path.read_text(encoding="utf-8")))
    rows_28 = sun_rows
    rows_40 = r309.r308._filter_rows(r300.normalize_rows(base_rows + new_rows), {"weekdays": [6]})
    base_replay_trades = r300.rows_to_replay(rows_28)
    print(f"40-coin pool: {len(rows_40)} single-symbol trades after the Sunday fill filter", flush=True)

    bars = {symbol: r300.load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: r300.daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = r300.correlation_lookup(returns)
    print("bars loaded:", len(bars), flush=True)

    profile_bars = {symbol: _load_full_bars(symbol) for symbol in PROFILE_COINS}
    ethbtc = _ethbtc_series(profile_bars["ETH"], profile_bars["BTC"])
    funding = r306._load_funding()
    funding_agg = _funding_aggregate(funding)
    funding_pct = _funding_percentile_series(funding_agg)
    fng = _load_fng()
    onchain = _onchain_series()
    ctx = {
        "profile_bars": profile_bars,
        "ethbtc": ethbtc,
        "funding_pct": funding_pct,
        "fng": fng,
        "onchain": onchain,
        "btc_bars": profile_bars["BTC"],
        "vol_cache": {},
    }
    print(
        f"features: ethbtc {len(ethbtc)} points, funding {len(funding_pct)} percentiles, fng {len(fng)} days, onchain {len(onchain)} days",
        flush=True,
    )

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
        daily = gate.daily_returns(result["rows"])
        if len(daily) >= 3:
            item["daily_sharpe"] = round(float(gate.sharpe_daily(np.asarray(daily, dtype=float))), 6)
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
            raise SystemExit(f"baseline {key}: got {base_summary[key]} expected {expected}")
    fresh_base_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    fresh_base_summary = summary(run_replay(fresh_base_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    print(
        f"fresh baseline: net {fresh_base_summary['pnl_net']:.2f} closedDD {fresh_base_summary['max_drawdown_peak_pct']:.2f}% markedDD {fresh_base_summary['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )

    # --- filter stages on the baseline 28-coin trades ----------------------
    stages = (
        ("breadth", BREADTH_FILTERS),
        ("ethbtc", ETHBTC_FILTERS),
        ("crowd", FUNDING_FILTERS),
        ("sentiment", SENTIMENT_FILTERS),
        ("onchain", ONCHAIN_FILTERS),
        ("vol", VOL_FILTERS),
    )
    stage_out: dict[str, dict[str, dict]] = {}
    stage_rows: dict[str, dict[str, list[dict]]] = {}
    for stage_key, variants in stages:
        out: dict[str, dict] = {}
        kept: dict[str, list[dict]] = {}
        for name, spec in variants.items():
            filtered = _filter_rows(rows_28, spec, ctx)
            kept[name] = filtered
            selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
            fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
            item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(filtered))
            item["filter"] = spec
            item["removed"] = len(rows_28) - len(filtered)
            item["lists"] = lists
            out[name] = item
            print(
                f"{stage_key} {name}: removed {item['removed']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% "
                f"ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% "
                f"passes {item['passes']} ({item['why']})",
                flush=True,
            )
        stage_out[stage_key] = out
        stage_rows[stage_key] = kept

    # --- stage G: one-day timeframe variant --------------------------------
    timeframe_out: dict[str, dict] = {}
    timeframe_rows: dict[str, list[dict]] = {}
    jobs = [
        (name, symbol, {"timeframe": spec["timeframe"], "params": {**BASE_PARAMS, **spec["params"]}})
        for name, spec in TIMEFRAME_VARIANTS.items()
        for symbol in spec["symbols"]
    ]
    print(f"running {len(jobs)} one-day backtests in hidden workers", flush=True)
    _run_jobs(jobs)
    for name, spec in TIMEFRAME_VARIANTS.items():
        rows = _load_rows(name, spec["symbols"])
        timeframe_rows[name] = rows
        trades = r300.rows_to_replay(rows)
        selection = {month: set(spec["symbols"]) for month in r300.months_between(WINDOW_START, WINDOW_END)}
        fresh_selection = {month: set(spec["symbols"]) for month in r300.months_between(FRESH_START, WINDOW_END)}
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["change"] = f"{spec['timeframe']} bars on {', '.join(spec['symbols'])} (fixed core list)"
        item["timeframe"] = spec["timeframe"]
        item["symbols"] = list(spec["symbols"])
        item["removed"] = 0
        timeframe_out[name] = item
        print(
            f"timeframe {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% "
            f"ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% "
            f"passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- re-run passing variants on 28 and 40 coins ------------------------
    passing_candidates: list[dict] = []

    def candidate_from(
        name: str,
        stage: str,
        rows: list[dict],
        symbols: list[str],
        rule: dict,
        rule_name: str,
        changes: dict,
        *,
        filter_spec: dict | None = None,
        cagr7: float = 0.0,
        timeframe: str | None = None,
    ) -> dict:
        params = {**BASE_PARAMS, **(changes.get("params") or {})}
        if filter_spec:
            params = {**params, **_filter_params(filter_spec)}
        return {
            "cagr7": cagr7,
            "name": name,
            "stage": stage,
            "construction": dict(BASE_CONSTRUCTION),
            "brake": dict(BASE_BRAKE),
            "rule": dict(rule),
            "rule_name": rule_name,
            "strategy_id": "channel_trend",
            "params": params,
            "risk": None,
            "timeframe": timeframe,
            "filter": filter_spec,
            "engine_supported": True,
            "rows": rows,
            "trades": r300.rows_to_replay(rows),
            "symbols": list(symbols),
        }

    for stage_key, variants in stages:
        for name, item in stage_out[stage_key].items():
            if not item["passes"]:
                continue
            spec = variants[name]
            filtered = stage_rows[stage_key][name]
            passing_candidates.append(
                candidate_from(name, stage_key, filtered, list(BASE_SYMBOLS), BASE_RULE, "baseline", {"params": {}}, filter_spec=spec, cagr7=item["cagr7"])
            )
            filtered_40 = _filter_rows(rows_40, spec, ctx)
            rule_40 = {**BASE_RULE, "universe": 40}
            selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
            fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
            item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(filtered_40))
            item_40["filter"] = spec
            item_40["removed"] = len(rows_40) - len(filtered_40)
            item_40["lists"] = lists_40
            stage_out[stage_key][name]["full_40"] = item_40
            print(
                f"rerun 40 {stage_key} {name}: removed {item_40['removed']} net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% "
                f"passes {item_40['passes']} ({item_40['why']})",
                flush=True,
            )
            if item_40["passes"]:
                passing_candidates.append(
                    candidate_from(name, stage_key, filtered_40, list(SYMBOLS), rule_40, "universe_40", {"params": {}}, filter_spec=spec, cagr7=item_40["cagr7"])
                )

    for name, item in timeframe_out.items():
        if not item["passes"]:
            continue
        spec = TIMEFRAME_VARIANTS[name]
        passing_candidates.append(
            candidate_from(
                name,
                "timeframe",
                timeframe_rows[name],
                list(spec["symbols"]),
                {**BASE_RULE, "core": list(spec["symbols"])},
                "fixed_core",
                {"params": {**BASE_PARAMS, **spec["params"]}},
                cagr7=item["cagr7"],
                timeframe=spec["timeframe"],
            )
        )

    passing_candidates.sort(key=lambda c: c["cagr7"], reverse=True)
    if passing_candidates:
        final = passing_candidates[0]
        ship = True
        reason = f"{final['name']} passed every replay bar with the highest 7-year CAGR"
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
            "filter": None,
            "engine_supported": True,
            "rows": rows_28,
            "trades": base_replay_trades,
            "symbols": list(BASE_SYMBOLS),
        }
        ship = False
        reason = "no variant passed the pre-registered bars; the strategy stays as in round 0.3.9"
    final_selection, final_lists = r300.build_selection(final["rule"], WINDOW_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_fresh_selection, _ = r300.build_selection(final["rule"], FRESH_START, WINDOW_END, final["rows"], bars=bars, symbols=final["symbols"])
    final_result = run_replay(final_selection, final["construction"], final["brake"], trades=final["trades"])
    final_summary = summary(final_result)
    final_cagr7 = r300.cagr7(final_summary)
    print(f"final: {final['name']} stage {final['stage']} ship {ship} net {final_summary['pnl_net']:.2f} cagr7 {final_cagr7:.2f}%", flush=True)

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
    print(f"robustness w/o best: net {robust_summary['pnl_net']:.2f} cagr7 {robust_item['cagr7']:.2f}%", flush=True)
    print(f"fresh chosen: net {fresh_summary['pnl_net']:.2f} ddC {fresh_summary['max_drawdown_peak_pct']:.2f}% ddM {fresh_summary['marked_max_drawdown_peak_pct']:.2f}%", flush=True)

    # --- engine check -----------------------------------------------------
    engine_out: dict[str, dict] = {}
    engine_match = False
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
    if ship and not engine_match:
        ship = False
        reason = "the variant passed the replay bars but the real engine did not match within 5%"
    print(f"engine match: {engine_match} ship: {ship}", flush=True)

    # --- Monte Carlo, walk-forward and multiple testing -------------------
    final_rows = final_result["rows"]
    per_year = max(1, int(round(len(final_rows) / 7.0)))
    mc_out = gate.research_monte_carlo(
        gate.trade_returns(final_rows),
        float(final["construction"].get("risk_pct", 1.0)),
        per_year,
        runs=int(gate.GATE_BARS["mc_runs"]),
        seed=int(gate.GATE_BARS["mc_seed"]),
    )
    mc_ok = (
        float(mc_out.get("chance_ruin", 1.0)) <= float(gate.GATE_BARS["mc_chance_ruin_max"])
        and float(mc_out.get("chance_losing_year", 1.0)) <= float(gate.GATE_BARS["mc_chance_losing_year_max"])
        and float((mc_out.get("return_pct") or {}).get("median", -1.0)) > 0.0
        and float((mc_out.get("max_drawdown_pct") or {}).get("p95", 100.0)) <= float(gate.GATE_BARS["mc_p95_dd_max"])
    )
    wf_out = gate.walk_forward_folds(
        final_rows,
        folds=int(gate.GATE_BARS["wf_folds"]),
        warmup=float(gate.GATE_BARS["wf_warmup"]),
    )
    wf_ok = (
        int(wf_out["positive_folds"]) >= int(gate.GATE_BARS["wf_min_positive_folds"])
        and wf_out["oos_pf"] is not None
        and float(wf_out["oos_pf"]) >= float(gate.GATE_BARS["wf_min_pf"])
    )
    trial_sharpes: list[float] = []
    for stage_key in ("breadth", "ethbtc", "crowd", "sentiment", "onchain", "vol"):
        for item in stage_out[stage_key].values():
            value = item.get("daily_sharpe")
            if value is not None:
                trial_sharpes.append(float(value))
    for item in timeframe_out.values():
        value = item.get("daily_sharpe")
        if value is not None:
            trial_sharpes.append(float(value))
    mt_out = gate.multiple_testing(final_rows, trial_sharpes, prior_trials=gate.PRIOR_TRIALS)
    print(
        f"monte carlo ok {mc_ok}; walk-forward ok {wf_ok} ({wf_out['positive_folds']}/{wf_out['folds_requested']}, oos PF {wf_out['oos_pf']}); "
        f"multiple testing ok {mt_out['passes']} (dsr {mt_out['dsr']}, bonferroni p {mt_out['bonferroni_p']}, trials {mt_out['trials']})",
        flush=True,
    )
    if ship and not mc_ok:
        ship = False
        reason = "the variant passed the replay bars but the Monte Carlo bar failed"
    if ship and not wf_ok:
        ship = False
        reason = "the variant passed the replay bars but the walk-forward bar failed"
    if ship and not mt_out["passes"]:
        ship = False
        reason = f"the variant passed the replay bars but multiple testing failed: {mt_out['reason']}"
    if ship:
        reason = f"{final['name']} passed every bar with the highest 7-year CAGR"

    data_hashes = {f"{symbol}_4h.csv": r300.sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS}
    data_hashes["fng_daily.csv"] = r300.sha256_file(FNG_CSV)
    data_hashes["btc_adr_act_cnt.csv"] = r300.sha256_file(ONCHAIN_CSV)
    funding_hashes = {name: r300.sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}

    report = {
        "schema": "ezur-bot-round-0.6.0-report",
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
            "breadth": len(BREADTH_FILTERS),
            "ethbtc": len(ETHBTC_FILTERS),
            "crowd": len(FUNDING_FILTERS),
            "sentiment": len(SENTIMENT_FILTERS),
            "onchain": len(ONCHAIN_FILTERS),
            "vol": len(VOL_FILTERS),
            "timeframe": len(TIMEFRAME_VARIANTS),
        },
        "labels": {
            "breadth": "market breadth filters",
            "ethbtc": "ETH/BTC regime filters",
            "crowd": "aggregate funding regime filters",
            "sentiment": "Fear & Greed filters",
            "onchain": "on-chain active address filters",
            "vol": "volatility percentile filters",
            "timeframe": "one-day timeframe variants",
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
        "breadth": stage_out["breadth"],
        "ethbtc": stage_out["ethbtc"],
        "crowd": stage_out["crowd"],
        "sentiment": stage_out["sentiment"],
        "onchain": stage_out["onchain"],
        "vol": stage_out["vol"],
        "timeframe": timeframe_out,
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
            "filter": final.get("filter"),
            "filter_spec": final.get("filter"),
            "engine_supported": True,
            "summary": final_summary,
            "cagr7": final_cagr7,
            "net_without_best": net_without_best(final_result),
            "lists": final_lists,
        },
        "robustness": robust_item,
        "fresh": fresh_item,
        "engine": engine_out,
        "monte_carlo": mc_out,
        "walk_forward": wf_out,
        "multiple_testing": mt_out,
        "decision": {
            "ship": ship,
            "reason": reason,
            "name": final["name"],
            "stage": final["stage"],
            "engine_match": engine_match,
            "monte_carlo_ok": mc_ok,
            "walk_forward_ok": wf_ok,
            "multiple_testing_ok": bool(mt_out["passes"]),
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
