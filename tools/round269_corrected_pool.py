#!/usr/bin/env python3
"""Round 0.2.69: pooled forward-quarter metrics for the corrected 7-symbol pool.

The five old symbols (BTC, ETH, SOL, BNB, XRP) keep the shipped profile
contract settings; the kept alts use their real OKX contract specs. All seven
symbols are re-run here with raw trades kept so pooled PF, net, drawdown and
drop-top-5 are exact. Output: docs/research/round-0.2.69-corrected-pool.json.
"""
from __future__ import annotations

import concurrent.futures
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.run_round269_forward import (  # noqa: E402
    CANDIDATES, DATA, END, OUT, Q_START, Q_WARM, make_config, pack, run_job,
)

OLD = ("BTC", "ETH", "SOL", "BNB", "XRP")


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    report_path = OUT / "round-0.2.69-report.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    kept = report["kept_alts"]
    specs = json.loads((DATA / "contract_specs.json").read_text(encoding="utf-8"))["instruments"]
    work = Path(tempfile.mkdtemp(prefix="ezur-r269-pool-"))
    jobs = []
    for symbol in OLD + tuple(kept):
        spec = specs[symbol] if symbol in kept else None
        contract = "okx_swap" if spec else "profile"
        for candidate, be in CANDIDATES.items():
            jobs.append({"tag": f"P_split_{candidate}_{symbol}", "part": "P", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "split_5bps_full_warm", "contract": contract,
                         "start": None, "end": END, "config": make_config(base, symbol, be, 5.0, spec), "work": str(work)})
            jobs.append({"tag": f"P_fee2_{candidate}_{symbol}", "part": "P", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "fee2_10bps", "contract": contract,
                         "start": Q_WARM, "end": END, "config": make_config(base, symbol, be, 10.0, spec), "work": str(work)})
    rows = {}
    try:
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            for fut in concurrent.futures.as_completed([pool.submit(run_job, j) for j in jobs]):
                row = fut.result()
                rows[(row["candidate"], row["mode"], row["symbol"])] = row["trades"]
    finally:
        shutil.rmtree(work, ignore_errors=True)

    out = {}
    for candidate in CANDIDATES:
        for label, mode in (("split", "split_5bps_full_warm"), ("fee2", "fee2_10bps")):
            merged = []
            per = {}
            for s in OLD + tuple(kept):
                m, kept_t = pack(rows[(candidate, mode, s)], Q_START, END)
                per[s] = m
                merged.extend(kept_t)
            pooled, _ = pack(merged, None, None)
            out[f"{candidate}|{label}"] = {"symbols": list(OLD) + list(kept), "per_symbol": per, "pooled": pooled}
    result = {"schema": "ezur-bot.round269.correctedpool.v1", "window": f"{Q_START}..{END} UTC",
              "kept_alts": kept, "candidates": out}
    (OUT / "round-0.2.69-corrected-pool.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for k, v in out.items():
        p = v["pooled"]
        print(f"{k:<28} n={p['trades']:>3} PF={p['profit_factor']:.3f} net={p['pnl_net']:>8.0f} "
              f"DD={p['max_drawdown']:>6.0f} drop5={p['pnl_without_top5']:>7.0f} pR={p['bootstrap_p_r']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
