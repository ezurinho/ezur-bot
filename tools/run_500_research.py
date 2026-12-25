#!/usr/bin/env python3
"""Round 0.5.0 research: hour-of-day entry filters, 30-day momentum filter,
trend filter in days and near-miss refinements.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.5.0-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.3.9 shipped construction (channel_trend with no Sunday fills)
  on the 28 base coins.
- Stage A: hour-of-day entry filters on the baseline 28-coin trades.
- Stage B: 30-day momentum filter, trend filter in days and near-miss
  refinements on the 8 active coins.
- Stage C: pre-registered combinations of an hour filter and a strategy variant.
- a passing variant is re-run on all 28 base coins and on the 40-coin pool.
- the final choice is checked against the real engine, the Monte Carlo, the
  walk-forward folds and the multiple-testing bars (deflated Sharpe and
  Bonferroni).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from server import agent_gate as gate  # noqa: E402
from tools import run_300_research as r300  # noqa: E402
from tools import run_305_research as r305  # noqa: E402
from tools import run_309_research as r309  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
PREREG = OUT / "round-0.5.0-preregistration.md"
REPORT = OUT / "round-0.5.0-report.json"
NOTE = OUT / "round-0.5.0-strategy.md"
WORK = ROOT / ".build" / "round500"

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

BASE_CAGR = 53.79
BASE_CLOSED_DD = 14.97
BASE_MARKED_DD = 15.74
BASE_NET = 483584.25
BASE_ROBUST_NET = 373596.56
BASE_FRESH_NET = 73235.50
BASE_FRESH_CLOSED_DD = 14.97
BASE_FRESH_MARKED_DD = 26.21

HOUR_FILTERS: dict[str, dict] = {
    "skip_00": {"hours": [0]},
    "skip_04": {"hours": [4]},
    "skip_08": {"hours": [8]},
    "skip_12": {"hours": [12]},
    "skip_16": {"hours": [16]},
    "skip_20": {"hours": [20]},
    "skip_funding": {"hours": [0, 8, 16]},
    "skip_00_16": {"hours": [0, 16]},
    "skip_04_20": {"hours": [4, 20]},
    "skip_asia": {"hours": [0, 4, 8]},
    "skip_us": {"hours": [12, 16, 20]},
    "skip_12_16": {"hours": [12, 16]},
}

STRATEGY_VARIANTS: dict[str, dict] = {
    "momentum_30d_5": {"params": {"momentum_days": 30, "momentum_min": 5.0}},
    "momentum_30d_10": {"params": {"momentum_days": 30, "momentum_min": 10.0}},
    "momentum_30d_20": {"params": {"momentum_days": 30, "momentum_min": 20.0}},
    "momentum_90d_10": {"params": {"momentum_days": 90, "momentum_min": 10.0}},
    "momentum_90d_20": {"params": {"momentum_days": 90, "momentum_min": 20.0}},
    "filter_days_30": {"params": {"filter_days": 30}},
    "filter_days_45": {"params": {"filter_days": 45}},
    "filter_days_60": {"params": {"filter_days": 60}},
    "stop_325": {"params": {"stop_atr": 3.25}},
    "stop_350": {"params": {"stop_atr": 3.5}},
    "trail_35": {"params": {"trail_atr_k": 3.5}},
    "channel_26": {"params": {"channel": 26}},
    "channel_34": {"params": {"channel": 34}},
    "filter_250": {"params": {"filter": 250}},
    "adx_min_28": {"params": {"adx_min": 28.0}},
    "adx_min_30": {"params": {"adx_min": 30.0}},
}

COMBO_VARIANTS: dict[str, dict] = {
    "skip_12_trail_35": {"base": "trail_35", "hour": "skip_12"},
    "skip_12_stop_325": {"base": "stop_325", "hour": "skip_12"},
    "skip_12_momentum_30d_10": {"base": "momentum_30d_10", "hour": "skip_12"},
    "skip_funding_trail_35": {"base": "trail_35", "hour": "skip_funding"},
    "skip_12_channel_26": {"base": "channel_26", "hour": "skip_12"},
    "skip_16_momentum_30d_10": {"base": "momentum_30d_10", "hour": "skip_16"},
}

TESTED_LINE = (
    "What was tested: 12 hour-of-day entry filters, 16 strategy variants (30-day momentum filter, "
    "trend filter in days, stop, trail, channel, filter and ADX refinements) and 6 pre-registered combinations."
)

_fmt = r300._fmt


def _filter_hours(rows: list[dict], spec: dict) -> list[dict]:
    hours = set(int(hour) for hour in spec["hours"])
    return [row for row in rows if r300.parse_ts(row["opened_ts"]).hour not in hours]


def _hour_params(spec: dict) -> dict:
    return {"excluded_entry_hours": sorted(set(int(hour) for hour in spec["hours"]))}


def _describe_hours(spec: dict | None) -> str:
    if not spec:
        return "none"
    return "no " + ", ".join(f"{int(hour):02d}:00" for hour in spec["hours"]) + " UTC entries"


def _describe(changes: dict) -> str:
    parts: list[str] = []
    for key, value in (changes.get("params") or {}).items():
        parts.append(f"{key} {value}")
    return ", ".join(parts) or "baseline"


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
            [sys.executable, str(ROOT / "tools" / "run_500_worker.py"), str(chunk_file)],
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
    lines.append(
        "# Round 0.5.0 strategy research: hour-of-day entry filters, 30-day momentum filter, trend filter in days and near-miss refinements"
    )
    lines.append("")
    lines.append(
        "Paper research only. No account, no key, no order. Tests 12 hour-of-day entry filters on the baseline 28-coin trades, 16 strategy variants on the 8 active coins and 6 pre-registered combinations against the shipped 0.3.9 construction. The strategy, the profile and the 2027 coin list stay as they are unless a variant passes every bar below."
    )
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.5.0-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(
        f"- Hypotheses: {report['hypotheses']['hour']} hour-of-day entry filters, {report['hypotheses']['strategy']} strategy variants, {report['hypotheses']['combo']} combinations."
    )
    lines.append("")
    lines.append("## Baseline: the 0.3.9 shipped construction on 7 years")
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
    lines.append("## Stage A: hour-of-day entry filters (baseline 28-coin trades)")
    lines.append("")
    lines.append("| Variant | Rule | Removed | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["hour"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {_describe_hours(item.get('hour'))} | {item.get('removed', 0)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage B: strategy variants (8 active coins)")
    lines.append("")
    lines.append("| Variant | Change | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["strategy"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {item.get('change', '')} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage C: combinations (8 active coins)")
    lines.append("")
    lines.append("| Variant | Base | Hour filter | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["combo"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {item.get('base', '')} | {_describe_hours(item.get('hour'))} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Chosen")
    lines.append("")
    lines.append(f"- Name: {chosen['name']} (stage {chosen['stage']})")
    lines.append(f"- Strategy params: {json.dumps(chosen['strategy_params'], sort_keys=True)}")
    lines.append(
        f"- 7 years: {cs['trades']} trades, profit factor {cs['profit_factor']:.3f}, win rate {cs['win_rate'] * 100:.2f}%, net {_fmt(cs['pnl_net'])}, 7-year CAGR {chosen['cagr7']:.2f}%, closed drawdown {cs['max_drawdown_peak_pct']:.2f}%, marked drawdown {cs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in cs['losing_years']) or 'none'}."
    )
    lines.append(
        f"- Without the best trade: net {_fmt(report['robustness']['summary']['pnl_net'])}, CAGR {report['robustness']['cagr7']:.2f}%, closed drawdown {report['robustness']['summary']['max_drawdown_peak_pct']:.2f}%, marked drawdown {report['robustness']['summary']['marked_max_drawdown_peak_pct']:.2f}%."
    )
    fresh = report["fresh"]["chosen"]
    lines.append(
        f"- 2024-2026 fresh start: {fresh['trades']} trades, net {_fmt(fresh['pnl_net'])}, closed drawdown {fresh['max_drawdown_peak_pct']:.2f}%, marked drawdown {fresh['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fresh['losing_years']) or 'none'}."
    )
    if report.get("engine"):
        for label, block in report["engine"].items():
            lines.append(
                f"- Real engine {label}: replay {_fmt(block['replay']['pnl_net'])} / {block['replay']['trades']} trades against the engine {_fmt(block['engine']['pnl_net'])} / {block['engine']['trades']} trades (net {block['match']['net_diff_pct']:.2f}%, trades {block['match']['trades_diff_pct']:.2f}%, {'accepted' if block['match']['accepted'] else 'rejected'})."
            )
    mc = report.get("monte_carlo") or {}
    if mc:
        lines.append(
            f"- Monte Carlo (2,000 draws of one year): median {mc['return_pct']['median']:+.2f}% (p5 {mc['return_pct']['p5']:+.2f}%, p95 {mc['return_pct']['p95']:+.2f}%), median max drawdown {mc['max_drawdown_pct']['median']:.2f}% (p95 {mc['max_drawdown_pct']['p95']:.2f}%), {mc['chance_losing_year'] * 100:.1f}% chance of a losing year, {mc['chance_ruin'] * 100:.1f}% ruin."
        )
    wf = report.get("walk_forward") or {}
    if wf:
        lines.append(
            f"- Walk-forward: {wf['positive_folds']} of {wf['folds_requested']} folds positive, out-of-sample profit factor {wf['oos_pf']}."
        )
    mt = report.get("multiple_testing") or {}
    if mt:
        lines.append(
            f"- Multiple testing: deflated Sharpe {mt['dsr']} (bar {gate.GATE_BARS['dsr_min']}), Bonferroni p {mt['bonferroni_p']} (bar {gate.GATE_BARS['bonferroni_alpha']}), {mt['trials']} trials counted."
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

    # --- stage A: hour-of-day entry filters --------------------------------
    hour_out: dict[str, dict] = {}
    hour_rows: dict[str, list[dict]] = {}
    for name, spec in HOUR_FILTERS.items():
        filtered = _filter_hours(rows_28, spec)
        hour_rows[name] = filtered
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, filtered, bars=bars, symbols=BASE_SYMBOLS)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(filtered))
        item["hour"] = spec
        item["removed"] = len(rows_28) - len(filtered)
        item["lists"] = lists
        hour_out[name] = item
        print(
            f"hour {name}: removed {item['removed']} net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- stage B: strategy variants on the 8 active coins ------------------
    jobs = [
        (name, symbol, {"params": {**BASE_PARAMS, **changes["params"]}})
        for name, changes in STRATEGY_VARIANTS.items()
        for symbol in ACTIVE
    ]
    print(f"running {len(jobs)} strategy backtests in hidden workers", flush=True)
    _run_jobs(jobs)
    strategy_out: dict[str, dict] = {}
    strategy_rows: dict[str, list[dict]] = {}
    for name, changes in STRATEGY_VARIANTS.items():
        rows = _load_rows(name, ACTIVE)
        strategy_rows[name] = rows
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["changes"] = changes
        item["change"] = _describe(changes)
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
        hour_name = combo["hour"]
        rows = _filter_hours(strategy_rows[base_name], HOUR_FILTERS[hour_name])
        trades = r300.rows_to_replay(rows)
        selection, lists = r300.build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = r300.build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["combo"] = combo
        item["base"] = base_name
        item["hour"] = HOUR_FILTERS[hour_name]
        item["lists"] = lists
        combo_out[name] = item
        print(
            f"combo {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})",
            flush=True,
        )

    # --- re-run passing variants on 28 and 40 coins ------------------------
    rest_base = [symbol for symbol in BASE_SYMBOLS if symbol not in ACTIVE]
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
        hour: str | None = None,
        cagr7: float = 0.0,
    ) -> dict:
        params = {**BASE_PARAMS, **(changes.get("params") or {})}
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
            "timeframe": None,
            "hour": hour,
            "engine_supported": True,
            "rows": rows,
            "trades": r300.rows_to_replay(rows),
            "symbols": list(symbols),
        }

    for name, item in strategy_out.items():
        if not item["passes"]:
            continue
        changes = {"params": {**BASE_PARAMS, **STRATEGY_VARIANTS[name]["params"]}}
        _run_jobs([(name, symbol, changes) for symbol in rest_base + list(NEW_COINS)])
        full_rows = _load_rows(name, list(BASE_SYMBOLS))
        rows_40_variant = _load_rows(name, list(SYMBOLS))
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
                candidate_from(name, "strategy", full_rows, list(BASE_SYMBOLS), BASE_RULE, "baseline", changes, cagr7=full_item["cagr7"])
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
                candidate_from(name, "strategy", rows_40_variant, list(SYMBOLS), rule_40, "universe_40", changes, cagr7=item_40["cagr7"])
            )

    for name, item in hour_out.items():
        if not item["passes"]:
            continue
        spec = HOUR_FILTERS[name]
        filtered = hour_rows[name]
        changes = {"params": _hour_params(spec)}
        passing_candidates.append(
            candidate_from(name, "hour", filtered, list(BASE_SYMBOLS), BASE_RULE, "baseline", changes, hour=name, cagr7=item["cagr7"])
        )
        filtered_40 = _filter_hours(rows_40, spec)
        rule_40 = {**BASE_RULE, "universe": 40}
        selection_40, lists_40 = r300.build_selection(rule_40, WINDOW_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        fresh_40, _ = r300.build_selection(rule_40, FRESH_START, WINDOW_END, filtered_40, bars=bars, symbols=SYMBOLS)
        item_40 = evaluate(selection_40, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_40, trades=r300.rows_to_replay(filtered_40))
        item_40["hour"] = spec
        item_40["removed"] = len(rows_40) - len(filtered_40)
        item_40["lists"] = lists_40
        hour_out[name]["full_40"] = item_40
        print(
            f"rerun 40 {name}: removed {item_40['removed']} net {item_40['summary']['pnl_net']:.2f} cagr7 {item_40['cagr7']:.2f}% ddC {item_40['summary']['max_drawdown_peak_pct']:.2f}% ddM {item_40['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item_40['passes']} ({item_40['why']})",
            flush=True,
        )
        if item_40["passes"]:
            passing_candidates.append(
                candidate_from(name, "hour", filtered_40, list(SYMBOLS), rule_40, "universe_40", changes, hour=name, cagr7=item_40["cagr7"])
            )

    for name, item in combo_out.items():
        if not item["passes"]:
            continue
        combo = COMBO_VARIANTS[name]
        base_name = combo["base"]
        hour_name = combo["hour"]
        changes = {"params": {**BASE_PARAMS, **STRATEGY_VARIANTS[base_name]["params"], **_hour_params(HOUR_FILTERS[hour_name])}}
        _run_jobs([(base_name, symbol, {"params": {**BASE_PARAMS, **STRATEGY_VARIANTS[base_name]["params"]}}) for symbol in rest_base + list(NEW_COINS)])
        full_rows = _filter_hours(_load_rows(base_name, list(BASE_SYMBOLS)), HOUR_FILTERS[hour_name])
        rows_40_variant = _filter_hours(_load_rows(base_name, list(SYMBOLS)), HOUR_FILTERS[hour_name])
        for rows, symbols, rule, rule_name in (
            (full_rows, list(BASE_SYMBOLS), BASE_RULE, "baseline"),
            (rows_40_variant, list(SYMBOLS), {**BASE_RULE, "universe": 40}, "universe_40"),
        ):
            selection, lists = r300.build_selection(rule, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=symbols)
            fresh_selection, _ = r300.build_selection(rule, FRESH_START, WINDOW_END, rows, bars=bars, symbols=symbols)
            rerun_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=r300.rows_to_replay(rows))
            print(
                f"rerun combo {name} {rule_name}: net {rerun_item['summary']['pnl_net']:.2f} cagr7 {rerun_item['cagr7']:.2f}% ddC {rerun_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {rerun_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {rerun_item['passes']} ({rerun_item['why']})",
                flush=True,
            )
            if rerun_item["passes"]:
                passing_candidates.append(
                    candidate_from(name, "combo", rows, symbols, rule, rule_name, changes, hour=hour_name, cagr7=rerun_item["cagr7"])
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
            "hour": None,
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
    for item in list(hour_out.values()) + list(strategy_out.values()) + list(combo_out.values()):
        value = item.get("daily_sharpe")
        if value is not None:
            trial_sharpes.append(float(value))
    mt_out = gate.multiple_testing(final_rows, trial_sharpes, prior_trials=gate.PRIOR_TRIALS)
    print(
        f"monte carlo ok {mc_ok}; walk-forward ok {wf_ok} ({wf_out['positive_folds']}/{wf_out['folds_requested']}, oos PF {wf_out['oos_pf']}); multiple testing ok {mt_out['passes']} (dsr {mt_out['dsr']}, bonferroni p {mt_out['bonferroni_p']}, trials {mt_out['trials']})",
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
    funding_hashes = {name: r300.sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}

    report = {
        "schema": "ezur-bot-round-0.5.0-report",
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
            "hour": len(HOUR_FILTERS),
            "strategy": len(STRATEGY_VARIANTS),
            "combo": len(COMBO_VARIANTS),
        },
        "labels": {
            "hour": "hour-of-day entry filters",
            "strategy": "strategy variants",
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
        "hour": hour_out,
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
            "hour": final.get("hour"),
            "hour_spec": HOUR_FILTERS.get(final["hour"]) if final.get("hour") else None,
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
