#!/usr/bin/env python3
"""Round 0.2.64: risk, exit and filter candidates on OKX 4h data (paper only).

Every candidate runs on the committed CSVs with the real OKX taker fee (5 bps
per side unless the candidate doubles it), chronological fit 2020-2023 and
validation 2024-01-01..2026-12-01; the sealed holdout from 2026-12-01 is never
opened. No account, no key, no order.

Canonical out-of-sample numbers come from the split run:
`out_of_sample` (trades closed from 2024-01-01 to 2026-12-01, indicators warmed
from 2020). A second pass repeats every candidate at 10 bps per side (fee x2)
on the same validation window, starting fresh on 2024-01-01; those rows live in
`oos_fee2` and are kept apart from the canonical split numbers.
"""
from __future__ import annotations

import concurrent.futures
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "okx"
OUT = ROOT / "docs" / "research"
SYMBOLS = ("BTC", "ETH", "SOL")
END = "2026-12-01"
SPLIT = "2024-01-01"
YEAR_LINE = re.compile(r"^(\d{4})\s+(\d+)\s+([\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([\d.]+)")

CANDIDATES = {
    "baseline": {},
    "risk_1pct": {"risk": {"risk_per_trade_pct": 1.0}},
    "fee_x2": {"fee": 10.0},
    "trail_2r": {"risk": {"trail_after_r": 2.0, "trail_gap_r": 0.5}},
    "breakeven_1r": {"risk": {"breakeven_at_r": 1.0}},
    "trend_vol_filter": {"params": {"adx_min": 35.0, "atr_pct_min": 0.5, "vol_period": 20, "vol_mult": 1.0}},
    "channel50_rr4": {"params": {"channel": 50, "rr": 4.0}},
    "risk1_trail_2r": {"risk": {"risk_per_trade_pct": 1.0, "trail_after_r": 2.0, "trail_gap_r": 0.5}},
}


def make_config(base: dict, symbol: str, changes: dict) -> dict:
    c = copy.deepcopy(base)
    c["instruments"]["primary"] = symbol
    item = copy.deepcopy(c["instruments"]["items"][0])
    item["symbol"] = symbol
    item["venue_symbol"] = f"{symbol}-USDT"
    c["instruments"]["items"] = [item]
    c["execution"]["commission_pct_side"] = 0.0
    c["execution"]["commission_per_unit_side"] = 0.0
    c["execution"]["fee_taker_bps"] = float(changes.get("fee", 5.0))
    c["execution"]["slippage_ticks"] = 1
    c["risk"]["max_trades_per_day"] = 6
    c["risk"]["max_hold_bars"] = 1000
    for key, value in (changes.get("risk") or {}).items():
        c["risk"][key] = value
    for key, value in (changes.get("params") or {}).items():
        c["strategy"]["params"][key] = value
    return c


def run_one(work: Path, candidate: str, symbol: str, mode: str, config: dict) -> dict:
    name = f"{candidate}_{symbol}_{mode}"
    cfg = work / f"{name}.json"
    out = work / f"{name}.out.json"
    data = copy.deepcopy(config)
    if mode == "oos_fee2":
        data["execution"]["fee_taker_bps"] = 10.0
    cfg.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    cmd = [sys.executable, "-m", "server.backtest", "--dataset", f"data/okx/{symbol}_4h.csv",
           "--config", str(cfg), "--to", END, "--split", SPLIT, "--years", "--json", "--out", str(out)]
    if mode == "oos_fee2":
        cmd = [sys.executable, "-m", "server.backtest", "--dataset", f"data/okx/{symbol}_4h.csv",
               "--config", str(cfg), "--from", SPLIT, "--to", END, "--json", "--out", str(out)]
    done = subprocess.run(cmd, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    row = {"candidate": candidate, "symbol": symbol, "mode": mode, "rc": done.returncode, "error": ""}
    if done.returncode != 0 or not out.is_file():
        row["error"] = done.stdout[-300:]
        return row
    payload = json.loads(out.read_text(encoding="utf-8"))
    years = {}
    for line in done.stdout.splitlines():
        hit = YEAR_LINE.match(line.strip())
        if hit:
            years[hit.group(1)] = {"trades": int(hit.group(2)), "profit_factor": float(hit.group(3)),
                                   "pnl_net": float(hit.group(5)), "fees": float(hit.group(7))}

    def pack(m):
        keys = ("trades", "profit_factor", "pnl_net", "pnl_gross", "fees", "max_drawdown", "win_rate",
                "expectancy_r", "pnl_without_top5", "top5_share", "max_loss_streak")
        return {k: m.get(k) for k in keys}

    if mode == "split":
        row["in_sample"] = pack(payload.get("split", {}).get("in_sample") or {})
        row["out_of_sample"] = pack(payload.get("split", {}).get("out_of_sample") or {})
        row["years"] = years
    else:
        row["oos_fee2"] = pack(payload["metrics"])
    return row


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r264-"))
    jobs = []
    for cand, changes in CANDIDATES.items():
        for sym in SYMBOLS:
            jobs.append((cand, sym, "split", make_config(base, sym, changes)))
            # fee_x2 already runs at 10 bps, so its split row is the fee x2 result.
            if cand != "fee_x2":
                jobs.append((cand, sym, "oos_fee2", make_config(base, sym, changes)))
    results = []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(run_one, work, c, s, m, cfg) for c, s, m, cfg in jobs]
            for fut in concurrent.futures.as_completed(futs):
                results.append(fut.result())
    finally:
        shutil.rmtree(work, ignore_errors=True)
    results.sort(key=lambda r: (r["candidate"], r["symbol"], r["mode"]))
    report = {"schema": "ezur-bot.round264.v2",
              "window": {"fit": "2020-01-01..2023-12-31", "validation": "2024-01-01..2026-12-01", "holdout": "sealed from 2026-12-01"},
              "costs": {"fee_taker_bps": 5.0, "fee_x2_taker_bps": 10.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1},
              "canonical_oos": "split.out_of_sample (trades closed 2024-01-01..2026-12-01, indicators warmed from 2020-01)",
              "fee_x2_note": "oos_fee2 rows restart on 2024-01-01 at 10 bps per side; compare them with each other, not with the warmed split rows",
              "symbols": list(SYMBOLS), "timeframe": "4h", "candidates": CANDIDATES, "runs": results,
              "missing": {"1h": "OKX public endpoint returned HTTP 403 from this machine; no 1h/2h datasets available",
                          "2h": "no 2h dataset; not fabricated"}}
    (OUT / "round-0.2.64-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("runs", len(results), "errors", sum(1 for r in results if r.get("error")))
    for r in results:
        if r.get("error"):
            print("ERR", r["candidate"], r["symbol"], r["mode"], r["error"][-120:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
