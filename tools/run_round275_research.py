#!/usr/bin/env python3
"""Round 0.2.75 research: what raises the annual profit, and by how much.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.2.75-preregistration.md.

Rules:
- data: OKX public 4h CSVs, 11 symbols, 2020-01-01..2026-12-01; the sealed
  holdout 2026-12-01..2027-05-31 is never opened; no row is repaired.
- costs: 5 bps taker per side, explicit commission 0, one tick slippage,
  next-open fills, 25,000 USDT start, real OKX contract sizes from
  data/okx/contract_specs.json.
- funding: Binance BTCUSDT funding history (data/funding) for BTC; the alt
  runs have no funding file and charge no funding (said in the report).
- every candidate is measured on the same window with the same engine; the
  report keeps the per-year rows so a losing year is visible.
"""
from __future__ import annotations

import concurrent.futures
import copy
import hashlib
import json
import math
import random
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
END = "2026-12-01"
SYMBOLS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT")
SPECS = json.loads((DATA / "contract_specs.json").read_text(encoding="utf-8"))["instruments"]
FUNDING_CSV = "data/funding/BTCUSDT_funding_binance.csv"

TRAIL = {"target_mode": "trailing", "trail_atr_k": 4.0}
PYRAMID = {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}
FUNDING_ON = {"funding": "csv", "funding_csv": FUNDING_CSV, "funding_instrument": "BTC"}
FUNDING_OFF = {"funding": "none", "funding_csv": None, "funding_instrument": None}


def _c(params=None, risk=None, execution=None, strategy=None):
    return {"params": params or {}, "risk": risk or {}, "execution": execution or {}, "strategy": strategy}


# Each section is a pre-registered question with its candidates.
SECTIONS: dict[str, dict[str, dict]] = {
    "trend_filter": {
        "base": _c(),
        "filter_days_100": _c(params={"filter_days": 100}),
        "filter_days_200": _c(params={"filter_days": 200}),
        "filter_days_200_slope20": _c(params={"filter_days": 200, "filter_slope_bars": 20}),
    },
    "trailing": {
        "base": _c(),
        "trail_atr_2": _c(params={"target_mode": "trailing", "trail_atr_k": 2.0}),
        "trail_atr_3": _c(params={"target_mode": "trailing", "trail_atr_k": 3.0}),
        "trail_atr_4": _c(params={"target_mode": "trailing", "trail_atr_k": 4.0}),
        "trail_atr_5": _c(params={"target_mode": "trailing", "trail_atr_k": 5.0}),
        "trail_r_1_1": _c(params={"target_mode": "trailing"}, risk={"trail_after_r": 1.0, "trail_gap_r": 1.0}),
        "trail_r_2_1": _c(params={"target_mode": "trailing"}, risk={"trail_after_r": 2.0, "trail_gap_r": 1.0}),
        "rr10_trail3": _c(params={"rr": 10.0, "trail_atr_k": 3.0}),
    },
    "risk": {
        "base_r05": _c(risk={"risk_per_trade_pct": 0.5}),
        "base_r1": _c(risk={"risk_per_trade_pct": 1.0}),
        "base_r1_5": _c(risk={"risk_per_trade_pct": 1.5}),
        "base_r2": _c(risk={"risk_per_trade_pct": 2.0}),
        "trail4_pyr_r05": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 0.5}),
        "trail4_pyr_r1": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0}),
        "trail4_pyr_r1_5": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.5}),
        "trail4_pyr_r2": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 2.0}),
    },
    "compounding": {
        "trail4_pyr_r1_compound": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0}),
        "trail4_pyr_r1_fixed250": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "fixed_risk_amount": 250.0}),
        "trail4_pyr_r1_5_compound": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.5}),
        "trail4_pyr_r1_5_fixed375": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.5, "fixed_risk_amount": 375.0}),
        "trail4_pyr_r2_compound": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 2.0}),
        "trail4_pyr_r2_fixed500": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 2.0, "fixed_risk_amount": 500.0}),
    },
    "funding": {
        "trail4_pyr_r1_none": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0}, execution=FUNDING_OFF),
        "trail4_pyr_r1_csv": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "max_funding_bps_8h": 0.0}),
        "trail4_pyr_r1_filter1": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "max_funding_bps_8h": 1.0}),
        "trail4_pyr_r1_filter2": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "max_funding_bps_8h": 2.0}),
        "trail4_pyr_r1_filter3": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "max_funding_bps_8h": 3.0}),
        "trail4_pyr_r1_filter5": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0, "max_funding_bps_8h": 5.0}),
        "base_r05_none": _c(risk={"risk_per_trade_pct": 0.5}, execution=FUNDING_OFF),
        "base_r05_csv": _c(risk={"risk_per_trade_pct": 0.5, "max_funding_bps_8h": 0.0}),
        "base_r05_filter3": _c(risk={"risk_per_trade_pct": 0.5, "max_funding_bps_8h": 3.0}),
    },
    "grid_dca": {
        "grid_default": _c(strategy="grid", params={}),
        "grid_step3_take3_stop10": _c(strategy="grid", params={"step_pct": 3.0, "take_pct": 3.0, "stop_pct": 10.0}),
        "grid_slope2": _c(strategy="grid", params={"step_pct": 2.0, "take_pct": 2.0, "stop_pct": 6.0, "max_slope_pct": 2.0}),
        "grid_both_sides": _c(strategy="grid", params={"step_pct": 2.0, "take_pct": 2.0, "stop_pct": 6.0, "long_only": False}),
        "dca_tp10_stop20_r05": _c(strategy="dca", params={"interval_days": 7, "take_profit_pct": 10.0, "stop_pct": 20.0}, risk={"risk_per_trade_pct": 0.5}, execution=FUNDING_OFF),
        "dca_tp10_stop10_r1": _c(strategy="dca", params={"interval_days": 7, "take_profit_pct": 10.0, "stop_pct": 10.0}, risk={"risk_per_trade_pct": 1.0}, execution=FUNDING_OFF),
        "dca_tp5_stop20_r1": _c(strategy="dca", params={"interval_days": 7, "take_profit_pct": 5.0, "stop_pct": 20.0}, risk={"risk_per_trade_pct": 1.0}, execution=FUNDING_OFF),
        "dca_below200_tp20": _c(strategy="dca", params={"interval_days": 7, "buy_below_days": 200, "take_profit_pct": 20.0, "stop_pct": 30.0}, execution=FUNDING_OFF),
    },
}

COIN_CANDIDATES = {
    "base": _c(),
    "trail4_pyr_r1": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0}),
}

# Walk-forward: four variants, rolling 2-year fit / 1-year test.
WALK_VARIANTS = {
    "base": _c(),
    "trail4_r1": _c(params=TRAIL, risk={"risk_per_trade_pct": 1.0}),
    "trail4_pyr_r1": _c(params=TRAIL, risk={**PYRAMID, "risk_per_trade_pct": 1.0}),
    "trail4_pyr_filter100_r1": _c(params={**TRAIL, "filter_days": 100}, risk={**PYRAMID, "risk_per_trade_pct": 1.0}),
}
WALK_WINDOWS = [
    ("2020-01-01", "2021-12-31", "2022-01-01", "2022-12-31"),
    ("2021-01-01", "2022-12-31", "2023-01-01", "2023-12-31"),
    ("2022-01-01", "2023-12-31", "2024-01-01", "2024-12-31"),
    ("2023-01-01", "2024-12-31", "2025-01-01", "2025-12-31"),
    ("2024-01-01", "2025-12-31", "2026-01-01", "2026-12-01"),
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_config(base: dict, changes: dict, symbol: str) -> dict:
    c = copy.deepcopy(base)
    c["instruments"]["primary"] = symbol
    item = copy.deepcopy(c["instruments"]["items"][0])
    item["symbol"] = symbol
    item["venue_symbol"] = f"{symbol}-USDT-SWAP"
    spec = SPECS.get(symbol)
    if spec:
        ct_val = float(spec["ct_val"])
        tick = float(spec["tick_sz"])
        item["tick_size"] = tick
        item["tick_value"] = tick * ct_val
        item["contract_size"] = ct_val
        item["lot_size"] = 1
        item["decimals"] = 6 if tick < 0.001 else 4 if tick < 0.01 else 2 if tick < 1 else 1
    c["instruments"]["items"] = [item]
    c["execution"]["commission_pct_side"] = 0.0
    c["execution"]["commission_per_unit_side"] = 0.0
    c["execution"]["fee_taker_bps"] = 5.0
    c["execution"]["slippage_ticks"] = 1
    c["risk"]["max_trades_per_day"] = 6
    c["risk"]["max_hold_bars"] = 1000
    if changes.get("strategy"):
        c["strategy"]["id"] = changes["strategy"]
        c["strategy"]["params"] = dict(changes.get("params") or {})
    else:
        for key, value in (changes.get("params") or {}).items():
            c["strategy"]["params"][key] = value
    for key, value in (changes.get("risk") or {}).items():
        c["risk"][key] = value
    for key, value in (changes.get("execution") or {}).items():
        c["execution"][key] = value
    return c


def run_job(job: dict) -> dict:
    from server.annual import annual_report
    from server.backtest import run_backtest
    from server.config import load_settings

    work = Path(job["work"])
    cfg_path = work / f"{job['tag']}.json"
    cfg_path.write_text(json.dumps(job["config"], indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    start = datetime.fromisoformat(job["start"]).replace(tzinfo=timezone.utc) if job.get("start") else None
    end = datetime.fromisoformat(job.get("end") or END).replace(tzinfo=timezone.utc)
    result = run_backtest(
        settings,
        DATA / f"{job['symbol']}_4h.csv",
        start=start,
        end=end,
        holdout_study=True,
        holdout_surface="round275",
    )
    report = annual_report(result.trades, settings.risk.initial_capital, equity=result.equity)
    total = report["total"]
    avg = report["average"]
    out = {
        "section": job["section"],
        "candidate": job["candidate"],
        "symbol": job["symbol"],
        "window": job.get("window"),
        "trades": total["trades"],
        "win_rate": total["win_rate"],
        "profit_factor": total["profit_factor"],
        "pnl_net": total["pnl_net"],
        "return_pct": total["return_pct"],
        "max_drawdown": total["max_drawdown"],
        "max_drawdown_pct": total["max_drawdown_pct"],
        "avg_year": avg["pnl_net"],
        "avg_return_pct": avg["return_pct"],
        "cagr_pct": avg["cagr_pct"],
        "losing_years": report["losing_years"],
        "fees": total["fees"],
        "years": {str(row["year"]): row["pnl_net"] for row in report["years"]},
        "r_multiples": [round(float(t.r_multiple), 4) for t in result.trades],
        "returns": _trade_returns(result.trades, settings.risk.initial_capital),
        "funding": round(sum(float(t.funding) for t in result.trades), 2),
    }
    if job.get("window"):
        test_start = datetime.fromisoformat(job["window"]["test"][0]).replace(tzinfo=timezone.utc)
        fit_trades = [t for t in result.trades if t.closed_ts < test_start]
        test_trades = [t for t in result.trades if t.closed_ts >= test_start]
        fit_report = annual_report(fit_trades, settings.risk.initial_capital)
        test_report = annual_report(test_trades, settings.risk.initial_capital)
        out["fit"] = {
            "trades": fit_report["total"]["trades"],
            "pnl_net": fit_report["total"]["pnl_net"],
            "profit_factor": fit_report["total"]["profit_factor"],
            "max_drawdown": fit_report["total"]["max_drawdown"],
        }
        out["test"] = {
            "trades": test_report["total"]["trades"],
            "pnl_net": test_report["total"]["pnl_net"],
            "profit_factor": test_report["total"]["profit_factor"],
            "max_drawdown": test_report["total"]["max_drawdown"],
        }
    return out


def _trade_returns(trades, initial_capital: float) -> list[float]:
    """Return on equity of each closed trade, in the order they closed."""
    out: list[float] = []
    equity = float(initial_capital)
    for trade in sorted(trades, key=lambda item: item.closed_ts):
        pnl = float(trade.pnl_net or 0.0)
        if equity > 0 and math.isfinite(pnl):
            value = pnl / equity
            if math.isfinite(value) and value > -1.0:
                out.append(round(value, 6))
        equity += pnl
    return out


def monte_carlo(returns: list[float], risk_pct: float, trades_per_year: int, *, runs: int = 2000, seed: int = 1) -> dict:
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
        "return_pct": {"p5": q(finals, 0.05), "p25": q(finals, 0.25), "median": q(finals, 0.5), "p75": q(finals, 0.75), "p95": q(finals, 0.95)},
        "max_drawdown_pct": {"median": q(drawdowns, 0.5), "p95": q(drawdowns, 0.95)},
        "chance_losing_year": round(sum(1 for value in finals if value < 0) / runs, 3),
        "chance_drawdown_over_20": round(sum(1 for value in drawdowns if value > 20) / runs, 3),
        "chance_ruin": round(ruined / runs, 3),
        "ruin_pct": 50.0,
    }


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r275-"))
    jobs: list[dict] = []
    for section, candidates in SECTIONS.items():
        for name, changes in candidates.items():
            jobs.append(
                {
                    "tag": f"{section}_{name}_BTC",
                    "section": section,
                    "candidate": name,
                    "symbol": "BTC",
                    "config": make_config(base, changes, "BTC"),
                    "work": str(work),
                }
            )
    for name, changes in COIN_CANDIDATES.items():
        for symbol in SYMBOLS:
            jobs.append(
                {
                    "tag": f"coins_{name}_{symbol}",
                    "section": "coins",
                    "candidate": name,
                    "symbol": symbol,
                    "config": make_config(base, changes, symbol),
                    "work": str(work),
                }
            )
    for name, changes in WALK_VARIANTS.items():
        for fit_start, fit_end, test_start, test_end in WALK_WINDOWS:
            jobs.append(
                {
                    "tag": f"walk_{name}_{test_start}",
                    "section": "walk_forward",
                    "candidate": name,
                    "symbol": "BTC",
                    "window": {"fit": [fit_start, fit_end], "test": [test_start, test_end]},
                    "start": fit_start,
                    "end": test_end,
                    "config": make_config(base, changes, "BTC"),
                    "work": str(work),
                }
            )
    results: list[dict] = []
    try:
        with concurrent.futures.ProcessPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(run_job, job) for job in jobs]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    results.append(fut.result())
                except Exception as error:  # noqa: BLE001
                    results.append({"section": "error", "candidate": "ERR", "error": f"{type(error).__name__}: {error}"})
    finally:
        shutil.rmtree(work, ignore_errors=True)

    errors = [row for row in results if row.get("error")]
    by_section: dict[str, list[dict]] = {}
    for row in results:
        if row.get("error"):
            continue
        by_section.setdefault(row["section"], []).append(row)
    for rows in by_section.values():
        rows.sort(key=lambda row: (row["candidate"], row["symbol"], str(row.get("window"))))

    # Walk-forward: pick the best variant on the fit window by net profit, then
    # read the next year of that same variant.
    walk_rows = by_section.get("walk_forward", [])
    walk_forward = []
    for fit_start, fit_end, test_start, test_end in WALK_WINDOWS:
        window_rows = [row for row in walk_rows if row["window"]["test"] == [test_start, test_end]]
        if not window_rows:
            continue
        chosen = max(window_rows, key=lambda row: row["fit"]["pnl_net"])
        walk_forward.append(
            {
                "fit": [fit_start, fit_end],
                "test": [test_start, test_end],
                "chosen": chosen["candidate"],
                "fit_pnl_net": chosen["fit"]["pnl_net"],
                "fit_trades": chosen["fit"]["trades"],
                "fit_profit_factor": chosen["fit"]["profit_factor"],
                "test_pnl_net": chosen["test"]["pnl_net"],
                "test_trades": chosen["test"]["trades"],
                "test_profit_factor": chosen["test"]["profit_factor"],
                "test_max_drawdown": chosen["test"]["max_drawdown"],
                "variants": {
                    row["candidate"]: {
                        "fit_pnl_net": row["fit"]["pnl_net"],
                        "fit_profit_factor": row["fit"]["profit_factor"],
                        "test_pnl_net": row["test"]["pnl_net"],
                        "test_trades": row["test"]["trades"],
                        "test_profit_factor": row["test"]["profit_factor"],
                        "test_max_drawdown": row["test"]["max_drawdown"],
                    }
                    for row in window_rows
                },
            }
        )

    # Monte Carlo on the balanced candidate (trail4_pyr at 1% risk).
    balanced = next(
        (row for row in by_section.get("risk", []) if row["candidate"] == "trail4_pyr_r1"),
        None,
    )
    mc = None
    if balanced and balanced.get("returns"):
        per_year = max(1, round(len(balanced["returns"]) / 7))
        mc = monte_carlo(balanced["returns"], 1.0, per_year)

    report = {
        "schema": "ezur-bot.round275.v1",
        "window": {"start": "2020-01-01", "end": END, "holdout": "2026-12-01..2027-05-31 sealed, never opened"},
        "costs": {"fee_taker_bps": 5.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1, "fill_model": "next_open", "initial_capital": 25000.0},
        "funding": {"file": FUNDING_CSV, "sha256": sha256_file(ROOT / FUNDING_CSV), "note": "BTC only; alt runs have no funding file and charge no funding"},
        "datasets": {symbol: {"file": f"data/okx/{symbol}_4h.csv", "sha256": sha256_file(DATA / f"{symbol}_4h.csv"), "rows": sum(1 for _ in (DATA / f"{symbol}_4h.csv").open(encoding="utf-8")) - 1} for symbol in SYMBOLS},
        "contract_specs": {symbol: SPECS[symbol] for symbol in SYMBOLS if symbol in SPECS},
        "sections": SECTIONS,
        "walk_forward_variants": WALK_VARIANTS,
        "runs": results,
        "walk_forward": walk_forward,
        "monte_carlo": mc,
        "errors": errors,
    }
    (OUT / "round-0.2.75-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print("runs", len(results), "errors", len(errors), flush=True)
    for section in list(SECTIONS) + ["coins", "walk_forward"]:
        rows = by_section.get(section, [])
        if not rows:
            continue
        print(f"\n== {section}")
        print(f"{'candidate':<28} {'sym':<5} {'N':>4} {'win%':>5} {'PF':>5} {'net':>9} {'ret%':>7} {'DD':>7} {'DD%':>6} {'avg/yr':>8} {'CAGR':>6} losing")
        for row in rows:
            print(
                f"{row['candidate']:<28} {row['symbol']:<5} {row['trades']:>4} {row['win_rate']*100:>5.1f} "
                f"{row['profit_factor']:>5.2f} {row['pnl_net']:>9.0f} {row['return_pct']:>7.1f} "
                f"{row['max_drawdown']:>7.0f} {row['max_drawdown_pct']:>6.1f} {row['avg_year']:>8.0f} "
                f"{row['cagr_pct']:>6.1f} {row['losing_years']}"
            )
    print("\n== walk_forward")
    for row in walk_forward:
        print(f"fit {row['fit'][0]}..{row['fit'][1]} -> test {row['test'][0]}..{row['test'][1]}: chosen {row['chosen']} test net {row['test_pnl_net']:.0f} PF {row['test_profit_factor']:.2f} trades {row['test_trades']}")
    if mc:
        print("\n== monte_carlo", json.dumps(mc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
