#!/usr/bin/env python3
"""Round 0.2.65 research: break-even 1R, the user's plan, 1h/1d Binance data,
partial exits, pyramiding, re-entries and walk-forward (paper only).

Rules:
- fit 2020-01-01..2023-12-31 (or the clean start of a timeframe), validation
  2024-01-01..2026-12-01; the sealed holdout from 2026-12-01 is never opened.
- canonical out-of-sample numbers: split.out_of_sample of each split run.
- fee x2: a fresh run on 2024-01-01..2026-12-01 at 10 bps per side.
- drop top 5: pnl_without_top5 of the same object.
- Binance Vision CSVs are real public data; a few days in 2020-2023 have
  intraday holes (exchange outages). Those files are cut to start the day
  after the last intraday hole; the cut is written next to the report. No row
  is repaired or invented.
"""
from __future__ import annotations

import concurrent.futures
import copy
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "research"
END = "2026-12-01"
SPLIT = "2024-01-01"
PLAN_856_START = "2024-07-29"
YEAR_LINE = re.compile(r"^(\d{4})\s+(\d+)\s+([\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([\d.]+)")
SYMBOLS = ("BTC", "ETH", "SOL")

CANDIDATES = {
    "baseline": {},
    "breakeven_1r": {"risk": {"breakeven_at_r": 1.0}},
    "tp_rr4": {"params": {"rr": 4.0}},
    "skip_monday": {"params": {"excluded_weekdays": [0]}},
    "fixed_risk_2500_cap40": {"risk": {"fixed_risk_amount": 2500.0, "max_units_per_trade": 40}},
    "plan_user": {
        "params": {"rr": 4.0, "excluded_weekdays": [0]},
        "risk": {"fixed_risk_amount": 2500.0, "max_units_per_trade": 40},
    },
    "plan_user_breakeven": {
        "params": {"rr": 4.0, "excluded_weekdays": [0]},
        "risk": {"fixed_risk_amount": 2500.0, "max_units_per_trade": 40, "breakeven_at_r": 1.0},
    },
    "partial_1r": {"risk": {"partial_exit_at_r": 1.0, "partial_exit_fraction": 0.5}},
    "partial_2r": {"risk": {"partial_exit_at_r": 2.0, "partial_exit_fraction": 0.5}},
    "pyramid_1r": {"risk": {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}},
    "reentry_stop": {"risk": {"reentry_after_stop": 1, "reentry_window_bars": 3}},
    "be1r_partial_1r": {
        "risk": {"breakeven_at_r": 1.0, "partial_exit_at_r": 1.0, "partial_exit_fraction": 0.5}
    },
    "be1r_reentry": {"risk": {"breakeven_at_r": 1.0, "reentry_after_stop": 1, "reentry_window_bars": 3}},
}

# (dataset source, timeframe, symbols, candidates)
MATRIX = [
    ("okx", "4h", ("BTC", "ETH", "SOL"), ("baseline", "breakeven_1r", "partial_1r", "pyramid_1r", "reentry_stop")),
    ("okx", "4h", ("BTC", "ETH", "SOL"), ("plan_user", "plan_user_breakeven")),
    ("okx", "4h", ("BTC",), ("tp_rr4", "skip_monday", "fixed_risk_2500_cap40")),
    ("binance", "4h", ("BTC", "ETH", "SOL"), ("baseline", "breakeven_1r", "plan_user", "plan_user_breakeven")),
    ("binance", "4h", ("BTC",), ("partial_1r", "partial_2r", "pyramid_1r", "reentry_stop", "be1r_partial_1r", "be1r_reentry")),
    ("binance", "4h", ("BTC",), ("tp_rr4", "skip_monday", "fixed_risk_2500_cap40")),
    ("binance", "1d", ("BTC", "ETH", "SOL"), ("baseline", "breakeven_1r", "plan_user", "plan_user_breakeven")),
    ("binance", "1h", ("BTC",), ("baseline", "breakeven_1r", "plan_user", "plan_user_breakeven", "partial_1r", "pyramid_1r", "reentry_stop")),
]
PLAN_856_CANDIDATES = ("baseline", "plan_user", "plan_user_breakeven")


def make_config(base: dict, symbol: str, changes: dict, fees: float = 5.0) -> dict:
    c = copy.deepcopy(base)
    c["instruments"]["primary"] = symbol
    item = copy.deepcopy(c["instruments"]["items"][0])
    item["symbol"] = symbol
    item["venue_symbol"] = f"{symbol}-USDT"
    c["instruments"]["items"] = [item]
    c["execution"]["commission_pct_side"] = 0.0
    c["execution"]["commission_per_unit_side"] = 0.0
    c["execution"]["fee_taker_bps"] = float(fees)
    c["execution"]["slippage_ticks"] = 1
    c["risk"]["max_trades_per_day"] = 6
    c["risk"]["max_hold_bars"] = 1000
    for key, value in (changes.get("risk") or {}).items():
        c["risk"][key] = value
    for key, value in (changes.get("params") or {}).items():
        c["strategy"]["params"][key] = value
    return c


def clean_slice(source: str, symbol: str, timeframe: str, work: Path) -> tuple[Path, str | None]:
    """Copy a Binance CSV after its last intraday hole into the work folder."""
    origin = ROOT / "data" / source / f"{symbol}_{timeframe}.csv"
    if source == "okx":
        return origin, None
    with origin.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    step = {"1h": 1.0, "2h": 2.0, "4h": 4.0, "1d": 24.0}[timeframe]
    last_bad: date | None = None
    for first, second in zip(rows, rows[1:], strict=False):
        a = datetime.fromisoformat(first["ts"])
        b = datetime.fromisoformat(second["ts"])
        if a.date() != b.date():
            continue
        delta = (b - a).total_seconds() / 3600.0
        if delta > step * 1.5:
            last_bad = a.date()
    start = None if last_bad is None else (last_bad + timedelta(days=1)).isoformat()
    if start is None:
        return origin, None
    kept = [row for row in rows if row["ts"] >= start]
    target_dir = work / "slices"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{symbol}_{timeframe}.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["ts", "symbol", "o", "h", "l", "c", "v"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(kept)
    return target, start


def run_one(work: Path, dataset: Path, source: str, timeframe: str, candidate: str, symbol: str, mode: str, config: dict) -> dict:
    name = f"{source}_{timeframe}_{candidate}_{symbol}_{mode}"
    cfg = work / f"{name}.json"
    out = work / f"{name}.out.json"
    cfg.write_text(json.dumps(config, indent=2, sort_keys=True), encoding="utf-8")
    if mode == "split":
        cmd = [sys.executable, "-m", "server.backtest", "--dataset", str(dataset), "--config", str(cfg),
               "--to", END, "--split", SPLIT, "--years", "--json", "--out", str(out)]
    elif mode == "oos_fee2":
        cmd = [sys.executable, "-m", "server.backtest", "--dataset", str(dataset), "--config", str(cfg),
               "--from", SPLIT, "--to", END, "--json", "--out", str(out)]
    else:  # plan856_5 / plan856_10: fresh run on the 856-session window
        cmd = [sys.executable, "-m", "server.backtest", "--dataset", str(dataset), "--config", str(cfg),
               "--from", PLAN_856_START, "--to", END, "--json", "--out", str(out)]
    done = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=1800, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    row = {"source": source, "timeframe": timeframe, "candidate": candidate, "symbol": symbol, "mode": mode, "rc": done.returncode, "error": ""}
    if done.returncode != 0 or not out.is_file():
        row["error"] = done.stdout[-500:]
        return row
    payload = json.loads(out.read_text(encoding="utf-8"))
    years = {}
    for line in done.stdout.splitlines():
        hit = YEAR_LINE.match(line.strip())
        if hit:
            years[hit.group(1)] = {"trades": int(hit.group(2)), "profit_factor": float(hit.group(3)),
                                   "pnl_net": float(hit.group(5)), "fees": float(hit.group(7))}

    def pack(metrics: dict) -> dict:
        keys = ("trades", "profit_factor", "pnl_net", "pnl_gross", "fees", "max_drawdown", "win_rate",
                "expectancy_r", "pnl_without_top5", "top5_share", "max_loss_streak", "sessions")
        return {key: metrics.get(key) for key in keys}

    if mode == "split":
        split = payload.get("split") or {}
        row["in_sample"] = pack(split.get("in_sample") or {})
        row["out_of_sample"] = pack(split.get("out_of_sample") or {})
        row["years"] = years
    else:
        row["metrics"] = pack(payload.get("metrics") or {})
        row["years"] = years
    return row


def walk_forward(rows: list[dict]) -> dict:
    """Pick a candidate each year from prior years' PF on Binance BTC 4h."""
    pool = [r for r in rows if r["source"] == "binance" and r["timeframe"] == "4h" and r["symbol"] == "BTC" and r["mode"] == "split" and not r.get("error")]
    candidates = sorted({r["candidate"] for r in pool})
    series: dict[str, dict[str, dict]] = {}
    for r in pool:
        series[r["candidate"]] = r.get("years") or {}
    picks = []
    for year in ("2021", "2022", "2023", "2024", "2025", "2026"):
        history_years = [str(y) for y in range(2020, int(year))]
        best = None
        for candidate in candidates:
            yearly = series[candidate]
            usable = [yearly[y]["profit_factor"] for y in history_years if y in yearly and yearly[y]["trades"] > 0]
            if not usable:
                continue
            score = sum(usable) / len(usable)
            if best is None or score > best[0]:
                best = (score, candidate)
        chosen = best[1] if best else "baseline"
        current = (series.get(chosen) or {}).get(year)
        picks.append({"year": year, "chosen": chosen, "prior_score": round(best[0], 4) if best else None,
                      "trades": current["trades"] if current else 0,
                      "profit_factor": current["profit_factor"] if current else None,
                      "pnl_net": current["pnl_net"] if current else None})
    return {"rule": "each year picks the candidate with the highest mean PF over all prior years (2020..year-1) on Binance BTC 4h",
            "picks": picks, "total_pnl_net": round(sum(p["pnl_net"] or 0 for p in picks), 2),
            "positive_years": sum(1 for p in picks if (p["pnl_net"] or 0) > 0)}


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r265-"))
    jobs = []
    slices: dict[tuple[str, str, str], dict] = {}
    try:
        for source, timeframe, symbols, candidates in MATRIX:
            for symbol in symbols:
                dataset, start = clean_slice(source, symbol, timeframe, work)
                slices[f"{source}_{symbol}_{timeframe}"] = {"file": f"data/{source}/{symbol}_{timeframe}.csv",
                                                             "clean_start": start, "dataset": str(dataset)}
                for candidate in candidates:
                    for mode in ("split", "oos_fee2"):
                        jobs.append((dataset, source, timeframe, candidate, symbol, mode, make_config(base, symbol, CANDIDATES[candidate])))
        for source, timeframe, symbols, candidates in [("binance", "4h", ("BTC", "ETH", "SOL"), PLAN_856_CANDIDATES)]:
            for symbol in symbols:
                dataset, start = clean_slice(source, symbol, timeframe, work)
                slices.setdefault(f"{source}_{symbol}_{timeframe}", {"file": f"data/{source}/{symbol}_{timeframe}.csv", "clean_start": start, "dataset": str(dataset)})
                for candidate in candidates:
                    for mode, fees in (("plan856_5", 5.0), ("plan856_10", 10.0)):
                        jobs.append((dataset, source, timeframe, candidate, symbol, mode, make_config(base, symbol, CANDIDATES[candidate], fees=fees)))
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(run_one, work, d, s, tf, c, sym, m, cfg) for d, s, tf, c, sym, m, cfg in jobs]
            for fut in concurrent.futures.as_completed(futs):
                row = fut.result()
                results.append(row)
                if row.get("error"):
                    print("ERR", row["source"], row["timeframe"], row["candidate"], row["symbol"], row["mode"], row["error"][-160:], flush=True)
        order = {name: index for index, name in enumerate(CANDIDATES)}
        results.sort(key=lambda r: (r["source"], r["timeframe"], r["symbol"], order.get(r["candidate"], 99), r["mode"]))
        report = {
            "schema": "ezur-bot.round265.v1",
            "window": {"fit": "2020-01-01..2023-12-31 (or clean start)", "validation": "2024-01-01..2026-12-01",
                       "plan_856": f"{PLAN_856_START}..{END} (856 sessions)", "holdout": "sealed from 2026-12-01"},
            "costs": {"fee_taker_bps": 5.0, "fee_x2_taker_bps": 10.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1},
            "canonical_oos": "split.out_of_sample (trades closed 2024-01-01..2026-12-01, indicators warmed before)",
            "fee_x2_note": "oos_fee2 rows restart on 2024-01-01 at 10 bps per side; compare them with each other",
            "candidates": CANDIDATES,
            "datasets": slices,
            "runs": results,
            "walk_forward": walk_forward(results),
        }
        (OUT / "round-0.2.65-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("runs", len(results), "errors", sum(1 for r in results if r.get("error")), flush=True)
        print("walk_forward", json.dumps(report["walk_forward"]), flush=True)
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
