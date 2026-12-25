#!/usr/bin/env python3
"""Round 0.4.0 research: the native research agent's first round.

Paper research only. No account, no key, no order.

The tool does what the in-app agent does, on the baseline book:

1. Reads the 922 baseline trades of the 0.3.9 shipped construction and builds
   the enriched journal features from the 4h candles (weekday, month, ADX,
   RSI, ATR%, breakout ATR, volume, close strength, BTC regime, correlation,
   funding, MFE/MAE).
2. Runs the deterministic attribution over those features.
3. Loads the memory of round 0.3.9 (28 ideas already tested and failed) and
   asks the agent for its proposals.
4. Writes the pre-registration (hypothesis + expected effect) BEFORE running
   the gate, hashes it, and then runs the strict gate on every proposal.
5. Writes the report JSON and the results note.

Pre-registration: docs/research/round-0.4.0-preregistration.md.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import agent  # noqa: E402
from server import agent_gate as gate  # noqa: E402
from server import attribution as attr  # noqa: E402
from server import journal_features as jf  # noqa: E402
from server.execution import FundingSchedule  # noqa: E402
from server.portfolio import realized_vol_series, replay, summary, vol_lookup  # noqa: E402
from server.selection import sharpe_daily  # noqa: E402
from tools import run_300_research as r300  # noqa: E402
from tools import run_308_research as r308  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_309 = OUT / "round-0.3.9-report.json"
PREREG = OUT / "round-0.4.0-preregistration.md"
REPORT = OUT / "round-0.4.0-report.json"
NOTE = OUT / "round-0.4.0-strategy.md"
WORK = ROOT / ".build" / "round400"

MAX_PROPOSALS = 3


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def baseline_rows() -> list[dict]:
    report = json.loads(REPORT_276.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in r300.BASE_SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")
    rows: list[dict] = []
    for symbol in r300.BASE_SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = dict(row)
            item["symbol"] = symbol
            rows.append(item)
    multiples = {
        (row["symbol"], row["side"], r300.parse_ts(row["opened_ts"])): float(row["r_multiple"])
        for row in rows
        if row.get("r_multiple") is not None
    }
    rows = r300.normalize_rows(rows)
    for row in rows:
        row["r_multiple"] = multiples.get((row["symbol"], row["side"], row["opened_ts"]))
    return r308._filter_rows(rows, {"weekdays": [6]})


def baseline_replay(rows: list[dict], bars: dict) -> dict:
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in r300.SYMBOLS}
    vol_at = vol_lookup(vol_series)
    selection, lists = r300.build_selection(
        r300.BASE_RULE, r300.WINDOW_START, r300.WINDOW_END, rows, bars=bars, symbols=r300.BASE_SYMBOLS
    )
    result = replay(
        r300.rows_to_replay(rows),
        initial_capital=r300.INITIAL,
        risk_pct=1.0,
        max_concurrent=4,
        max_open_risk_pct=6.0,
        long_weight=1.0,
        short_weight=0.85,
        vol_target=0.48,
        vol_at=vol_at,
        selection=selection,
        bars=bars,
        max_correlation=0.0,
        drawdown_limit_pct=20.0,
        drawdown_floor=1.0,
        drawdown_halt_multiple=1.25,
    )
    fresh_selection, _ = r300.build_selection(
        r300.BASE_RULE, r300.FRESH_START, r300.WINDOW_END, rows, bars=bars, symbols=r300.BASE_SYMBOLS
    )
    fresh = replay(
        r300.rows_to_replay(rows),
        initial_capital=r300.INITIAL,
        risk_pct=1.0,
        max_concurrent=4,
        max_open_risk_pct=6.0,
        long_weight=1.0,
        short_weight=0.85,
        vol_target=0.48,
        vol_at=vol_at,
        selection=fresh_selection,
        bars=bars,
        max_correlation=0.0,
        drawdown_limit_pct=20.0,
        drawdown_floor=1.0,
        drawdown_halt_multiple=1.25,
    )
    return {
        "result": result,
        "summary": summary(result),
        "fresh": summary(fresh),
        "lists": lists,
        "selection": selection,
    }


def load_feature_bars(symbol: str) -> list:
    from server.models import Bar

    out = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        index = {name: position for position, name in enumerate(header)}
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) < len(header):
                continue
            try:
                out.append(
                    Bar(
                        t=r300.parse_ts(parts[index["ts"]]),
                        o=float(parts[index["o"]]),
                        h=float(parts[index["h"]]),
                        l=float(parts[index["l"]]),
                        c=float(parts[index["c"]]),
                        v=float(parts[index["v"]]),
                    )
                )
            except (ValueError, KeyError):
                continue
    return out


def trade_dict(row: dict) -> dict:
    return {
        "symbol": row["symbol"],
        "side": row["side"],
        "entry_price": row["entry"],
        "exit_price": None,
        "stop_price": row.get("initial_stop") or row.get("stop"),
        "target_price": None,
        "r_multiple": row.get("r_multiple") or row.get("r"),
        "pnl_net": row.get("pnl_net"),
        "pnl_gross": None,
        "exit_reason": "unknown",
        "opened_ts": row["opened_ts"],
        "closed_ts": row["closed_ts"],
        "mode": "paper",
        "signal_key": "",
    }


def build_attribution(taken: list[dict], rows: list[dict], bars: dict) -> dict:
    """Attribution over the trades the baseline replay actually took."""
    btc_bars = bars["BTC"]
    lookup = {(row["symbol"], row["side"], row["opened_ts"]): row for row in rows}
    funding: dict[str, FundingSchedule] = {}
    for symbol, path in r300.FUNDING_FILES.items():
        file = ROOT / path
        if file.is_file():
            funding[symbol] = FundingSchedule.from_csv(file, instrument=symbol)
    trades: list[dict] = []
    features: dict[int, dict] = {}
    for index, item in enumerate(taken, start=1):
        symbol = item["symbol"]
        opened = r300.parse_ts(item["opened_ts"])
        original = lookup.get((symbol, item["side"], opened))
        if original is None:
            continue
        schedule = funding.get(symbol)
        rate = schedule.rate_at(opened) if schedule is not None else None
        funding_bps = rate * 1e4 if rate is not None else None
        correlation = 1.0 if symbol == "BTC" else jf.correlation_to_btc(bars[symbol], btc_bars, opened)
        feature = jf.closed_features(
            trade_dict(original),
            bars=bars[symbol],
            btc_bars=btc_bars,
            funding_bps=funding_bps,
            correlation=correlation,
            params=gate.BASE_PARAMS,
        )
        trades.append(
            {
                "id": index,
                "symbol": symbol,
                "side": item["side"],
                "pnl_net": item["pnl"],
                "r_multiple": original.get("r_multiple") if original.get("r_multiple") is not None else item["r"],
                "exit_reason": "unknown",
                "opened_ts": item["opened_ts"],
                "closed_ts": item["closed_ts"],
            }
        )
        features[index] = feature
    return attr.summarize_attribution(trades, features, {}, [], mode="paper")


def render_preregistration(
    *,
    baseline: dict,
    attribution: dict,
    proposals: list[dict],
    memory_count: int,
    data_hashes: dict[str, str],
    funding_hashes: dict[str, str],
) -> str:
    s = baseline["summary"]
    fresh = baseline["fresh"]
    lines: list[str] = []
    lines.append("# Round 0.4.0 pre-registration: the native research agent")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order. Written before the gate runs.")
    lines.append("")
    lines.append("- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to")
    lines.append("  2027-05-31 is never opened.")
    lines.append("- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,")
    lines.append("  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.")
    lines.append("- Baseline: the 0.3.9 shipped construction (channel_trend channel 30, stop 3 ATR,")
    lines.append("  trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1% risk, ADX 14 above 25,")
    lines.append("  200-bar trend filter, no Sunday fills; rule year_pf16_n75_dd30_core; construction")
    lines.append("  corr0_vol048_085; brake 20/100/125).")
    lines.append(
        f"  - 7 years: {s['trades']} trades, profit factor {s['profit_factor']:.3f}, net "
        f"{s['pnl_net']:,.2f}, 7-year CAGR {baseline['cagr7']:.2f}%, closed drawdown "
        f"{s['max_drawdown_peak_pct']:.2f}%, marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}%, "
        f"losing years {s['losing_years'] or 'none'}."
    )
    lines.append(
        f"  - Without the best trade: net {baseline['net_without_best']:,.2f} (replay without it: "
        f"{baseline['robust']['summary']['pnl_net']:,.2f})."
    )
    lines.append(
        f"  - 2024-2026 fresh: {fresh['trades']} trades, net {fresh['pnl_net']:,.2f}, closed drawdown "
        f"{fresh['max_drawdown_peak_pct']:.2f}%, marked drawdown {fresh['marked_max_drawdown_peak_pct']:.2f}%, "
        f"losing years {fresh['losing_years'] or 'none'}."
    )
    lines.append(f"  - Daily Sharpe of the baseline replay: {baseline['daily_sharpe']:.4f} (600 days).")
    lines.append("")
    lines.append("## What the agent read")
    lines.append("")
    lines.append(
        f"- The deterministic attribution over {attribution['trades']} closed trades. Every feature is "
        "read on the entry bar from the 4h candles: weekday, month, ADX(14), RSI(14), ATR(14) as a "
        "percent of the close, breakout distance in ATR, volume against its 20-bar average, close "
        "strength in the bar range, BTC against its SMA(200), BTC 30-day volatility, correlation "
        "with BTC, funding at entry, MFE and MAE in R."
    )
    lines.append(
        f"- The memory: {memory_count} ideas from round 0.3.9 already tested and failed. The agent "
        "never proposes a signature already in memory, and leaves a family alone after two failures."
    )
    lines.append("")
    lines.append("### Top mistakes in the baseline book")
    lines.append("")
    for item in attribution.get("top_mistakes") or []:
        lines.append(f"- {item['line']}")
    if not attribution.get("top_mistakes"):
        lines.append("- None with at least 5 trades.")
    lines.append("")
    lines.append("### Top wins in the baseline book")
    lines.append("")
    for item in attribution.get("top_wins") or []:
        lines.append(f"- {item['line']}")
    if not attribution.get("top_wins"):
        lines.append("- None with at least 5 trades.")
    lines.append("")
    lines.append("## Proposals (pre-registered before the gate)")
    lines.append("")
    if not proposals:
        lines.append("No hypothesis in the catalog had evidence in the journal.")
    for index, item in enumerate(proposals, start=1):
        lines.append(f"### {index}. {item['name']}")
        lines.append("")
        lines.append(f"- Rule: {item['rule']}")
        lines.append(f"- Params: `{json.dumps(item['params'], sort_keys=True)}`")
        lines.append(f"- Why: {item['why']}")
        lines.append(f"- Expected: {item['expected']['statement']}")
        lines.append(f"- Signature: `{item['signature']}`")
        lines.append("")
    lines.append("## The gate (every bar must pass)")
    lines.append("")
    lines.append(
        "1. Strategy backtest on the 8 active coins (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR) "
        "with the real engine."
    )
    lines.append("2. Portfolio replay with the shipped construction and brake.")
    lines.append(
        "3. Bars: 7-year CAGR above 53.79%; closed drawdown at most 14.97%; marked drawdown at "
        "most 15.74%; no losing year; at least 300 trades; net without the best trade above "
        "373,596.56; 2024-2026 fresh net above 73,235.50 with closed drawdown at most 14.97% and "
        "marked drawdown at most 26.21%; no fresh losing year."
    )
    lines.append("4. Re-run on the 28 base coins and on the 40-coin pool with the same bars.")
    lines.append(
        "5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% "
        "(or the difference is explained by the live engine's slot cap, the same rule the research "
        "rounds use)."
    )
    lines.append(
        "6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing "
        "year at most 10%, median return above 0, p95 drawdown at most 20%."
    )
    lines.append(
        "7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds "
        "positive and the out-of-sample profit factor at least 1.3."
    )
    lines.append(
        "8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal "
        "tested and the 28 ideas of round 0.3.9 (30 or more trials); Bonferroni p below 0.05 / trials."
    )
    lines.append("")
    lines.append(
        "Only a proposal that passes every bar is promoted to the live paper profile (strategy "
        "params only; risk is never touched). The rest is recorded as learned in the agent's memory."
    )
    lines.append("")
    lines.append("## Data hashes")
    lines.append("")
    for name, digest in sorted(data_hashes.items()):
        lines.append(f"- `{name}`: `{digest}`")
    for name, digest in sorted(funding_hashes.items()):
        lines.append(f"- `{name}`: `{digest}`")
    lines.append("")
    return "\n".join(lines)


def _gate_job(job: tuple[dict, list[float], int]) -> tuple[str, dict]:
    proposal, trial_sharpes, prior_trials = job
    result = gate.run_gate(
        proposal,
        trial_sharpes=trial_sharpes,
        prior_trials=prior_trials,
        cache_dir=WORK / "jobs",
        folder=DATA,
        profile_path=ROOT / "profiles" / "okx" / "config.json",
    )
    return proposal["id"], result


def render_note(report: dict) -> str:
    lines: list[str] = []
    lines.append("# Round 0.4.0 strategy note: the native research agent's first round")
    lines.append("")
    lines.append(f"Generated {report['generated_utc']}. Paper research only.")
    lines.append("")
    lines.append(f"- Baseline: {report['baseline']['summary']['trades']} trades, net "
                 f"{report['baseline']['summary']['pnl_net']:,.2f}, 7-year CAGR "
                 f"{report['baseline']['cagr7']:.2f}%, closed drawdown "
                 f"{report['baseline']['summary']['max_drawdown_peak_pct']:.2f}%, marked drawdown "
                 f"{report['baseline']['summary']['marked_max_drawdown_peak_pct']:.2f}%.")
    lines.append(f"- Attribution: {report['attribution']['trades']} closed trades, "
                 f"{report['attribution']['skipped']} skipped signals.")
    lines.append(f"- Memory: {report['memory']['seeded']} ideas from round 0.3.9, "
                 f"{report['memory']['prior_trials']} prior trials counted in the deflated Sharpe.")
    lines.append("")
    lines.append("## Proposals")
    lines.append("")
    for item in report["proposals"]:
        result = item["result"]
        lines.append(f"### {item['name']}")
        lines.append("")
        lines.append(f"- Rule: {item['rule']}")
        lines.append(f"- Why: {item['why']}")
        lines.append(f"- Result: {'PASSED' if result['passes'] else 'FAILED'} — {result['why']}")
        for stage in ("active_8", "base_28", "pool_40"):
            block = result.get(stage)
            if isinstance(block, dict):
                lines.append(
                    f"- {stage}: CAGR {block.get('cagr7')}%, trades {block.get('trades')}, "
                    f"net {block.get('net')}, closed DD {block.get('closed_dd')}%, marked DD "
                    f"{block.get('marked_dd')}%, without best {block.get('net_without_best')}"
                )
        if result.get("monte_carlo"):
            mc = result["monte_carlo"]
            lines.append(
                f"- Monte Carlo: ruin {mc.get('chance_ruin')}, losing year "
                f"{mc.get('chance_losing_year')}, median return {mc.get('median_return_pct')}%, "
                f"p95 drawdown {mc.get('p95_drawdown_pct')}%"
            )
        if result.get("walk_forward"):
            wf = result["walk_forward"]
            lines.append(
                f"- Walk-forward: {wf.get('positive_folds')} of {wf.get('folds')} folds positive, "
                f"out-of-sample PF {wf.get('oos_pf')}"
            )
        if result.get("multiple_testing"):
            mt = result["multiple_testing"]
            lines.append(
                f"- Multiple testing: deflated Sharpe {mt.get('dsr')}, Bonferroni p "
                f"{mt.get('bonferroni_p')}, trials {mt.get('trials')}"
            )
        lines.append("")
    decision = report["decision"]
    lines.append("## Decision")
    lines.append("")
    lines.append(f"- Ship: {decision['ship']} — {decision['reason']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    started = time.time()
    rows = baseline_rows()
    print(f"loaded {len(rows)} baseline trades after the Sunday fill filter", flush=True)
    bars = {symbol: r300.load_bars(symbol) for symbol in r300.SYMBOLS}
    print("bars loaded", flush=True)
    base = baseline_replay(rows, bars)
    s = base["summary"]
    print(
        f"baseline: trades {s['trades']} net {s['pnl_net']:.2f} cagr7 {r300.cagr7(s):.2f}% "
        f"ddC {s['max_drawdown_peak_pct']:.2f}% ddM {s['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )
    for key, expected in (
        ("trades", 922),
        ("pnl_net", 483584.25),
        ("max_drawdown_peak_pct", 14.97),
        ("marked_max_drawdown_peak_pct", 15.74),
    ):
        if abs(float(s[key]) - float(expected)) > 0.01:
            raise SystemExit(f"baseline {key}: got {s[key]} expected {expected}")
    fresh = base["fresh"]
    if abs(float(fresh["pnl_net"]) - 73235.50) > 0.01:
        raise SystemExit(f"fresh baseline net: got {fresh['pnl_net']} expected 73235.50")
    daily = gate.daily_returns(base["result"]["rows"])
    baseline_sharpe = round(sharpe_daily(__import__("numpy").asarray(daily, dtype=float)), 6)
    print(f"baseline daily Sharpe {baseline_sharpe} over {len(daily)} days", flush=True)
    robust_result = replay(
        gate._without_best_trades(base["result"], r300.rows_to_replay(rows)),
        initial_capital=r300.INITIAL,
        risk_pct=1.0,
        max_concurrent=4,
        max_open_risk_pct=6.0,
        long_weight=1.0,
        short_weight=0.85,
        vol_target=0.48,
        vol_at=vol_lookup({symbol: realized_vol_series(bars[symbol]) for symbol in r300.SYMBOLS}),
        selection=base["selection"],
        bars=bars,
        max_correlation=0.0,
        drawdown_limit_pct=20.0,
        drawdown_floor=1.0,
        drawdown_halt_multiple=1.25,
    )
    baseline = {
        "summary": s,
        "cagr7": r300.cagr7(s),
        "fresh": fresh,
        "daily_sharpe": baseline_sharpe,
        "net_without_best": gate._net_without_best(base["result"]),
        "robust": {"summary": summary(robust_result)},
    }
    print("building the attribution over the baseline book", flush=True)
    feature_bars = {symbol: load_feature_bars(symbol) for symbol in r300.SYMBOLS}
    attribution = build_attribution(base["result"]["rows"], rows, feature_bars)
    print(
        f"attribution: {attribution['trades']} trades; top mistakes "
        f"{[item['label'] for item in attribution['top_mistakes']]}; top wins "
        f"{[item['label'] for item in attribution['top_wins']]}",
        flush=True,
    )
    memory: list[dict] = []
    seeded = 0
    if REPORT_309.is_file():
        report_309 = json.loads(REPORT_309.read_text(encoding="utf-8"))
        for family in ("strategy", "month"):
            for name, item in (report_309.get(family) or {}).items():
                if family == "strategy":
                    params = {**gate.BASE_PARAMS, **((item.get("changes") or {}).get("params") or {})}
                else:
                    months = ((item.get("month") or {}).get("months")) or []
                    params = {**gate.BASE_PARAMS, "excluded_entry_months": [int(month) for month in months]}
                memory.append(
                    {
                        "id": f"seed-039-{family}-{name}",
                        "status": "failed",
                        "family": agent.family_of(params),
                        "signature": agent.signature(params),
                        "result": {"family": agent.family_of(params), "why": item.get("why")},
                    }
                )
                seeded += 1
    candidates = agent.propose(
        attribution,
        memory,
        max_proposals=MAX_PROPOSALS,
        baseline_params=gate.BASE_PARAMS,
    )
    print(f"proposals: {[item['name'] for item in candidates]}", flush=True)
    data_hashes = {f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in r300.SYMBOLS}
    funding_hashes = {name: sha256_file(ROOT / path) for name, path in r300.FUNDING_FILES.items()}
    prereg_text = render_preregistration(
        baseline=baseline,
        attribution=attribution,
        proposals=candidates,
        memory_count=seeded,
        data_hashes=data_hashes,
        funding_hashes=funding_hashes,
    )
    PREREG.write_bytes((prereg_text + "\n").encode("utf-8"))
    prereg_hash = sha256_file(PREREG)
    print(f"wrote {PREREG.name} sha256 {prereg_hash[:16]}", flush=True)

    proposals: list[dict] = []
    if candidates:
        jobs = [
            (
                {
                    "id": f"r040-{index}-{item['family']}",
                    "slug": f"r040-{item['family']}",
                    "name": item["name"],
                    "params": item["params"],
                },
                [],
                gate.PRIOR_TRIALS + max(0, len(candidates) - 1),
            )
            for index, item in enumerate(candidates, start=1)
        ]
        results: dict[str, dict] = {}
        for job in jobs:
            key, value = _gate_job(job)
            results[key] = value
            print(f"gate {key}: passes {value['passes']} ({value['why']})", flush=True)
        for index, item in enumerate(candidates, start=1):
            key = f"r040-{index}-{item['family']}"
            result = results.get(key) or {"passes": False, "why": "the gate did not run"}
            proposals.append(
                {
                    "id": key,
                    "name": item["name"],
                    "family": item["family"],
                    "rule": item["rule"],
                    "params": item["params"],
                    "full_params": item["full_params"],
                    "why": item["why"],
                    "expected": item["expected"],
                    "signature": item["signature"],
                    "score": item["score"],
                    "result": agent._gate_summary(result),
                }
            )
    passed = [item for item in proposals if item["result"]["passes"]]
    if passed:
        best = max(passed, key=lambda item: float((item["result"].get("base_28") or {}).get("cagr7") or 0.0))
        ship = True
        reason = f"{best['name']} passed every bar with the highest 7-year CAGR"
        chosen = best["name"]
    else:
        ship = False
        chosen = "baseline"
        if proposals:
            reason = "no proposal passed every bar; the strategy stays as in round 0.3.9"
        else:
            reason = "no hypothesis in the catalog had evidence in the journal"
    report = {
        "schema": "ezur-bot-round-0.4.0-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": r300.WINDOW_START.isoformat(), "end": r300.WINDOW_END.isoformat()},
        "initial_capital": r300.INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {
            "strategy": "channel_trend",
            "params": gate.BASE_PARAMS,
            "risk": {**r300.PYRAMID, "risk_per_trade_pct": 1.0},
        },
        "funding": {"files": r300.FUNDING_FILES, "filter_bps": r300.FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "bars": gate.GATE_BARS,
        "baseline": baseline,
        "attribution": {
            "trades": attribution["trades"],
            "skipped": attribution["skipped"],
            "overall": attribution["overall"],
            "top_wins": attribution["top_wins"],
            "top_mistakes": attribution["top_mistakes"],
            "skipped_top": attribution["skipped_top"],
            "groups": attribution["groups"],
            "note": attribution["note"],
        },
        "memory": {
            "seeded": seeded,
            "prior_trials": gate.PRIOR_TRIALS,
            "families": sorted({item["family"] for item in memory}),
        },
        "proposals": proposals,
        "decision": {
            "ship": ship,
            "reason": reason,
            "name": chosen,
            "promoted_version": "agent-round-0.4.0" if ship else None,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s", flush=True)
    print(f"decision: ship {ship} — {reason}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
