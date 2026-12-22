#!/usr/bin/env python3
"""Round 0.2.69: forward paper quarter and real OKX contract sizes for the alts.

Paper research only. Pre-registration:
docs/research/round-0.2.69-preregistration.md (SHA-256 hashed before this run).

Part A compares the shipped break-even 1R profile with the same profile without
break-even on the latest closed quarter (2026-09-01..2026-12-01 UTC), with the
sealed holdout 2026-12-01..2027-05-31 untouched.

Part B applies the real OKX USDT-SWAP contract value, tick size and lot size
from data/okx/contract_specs.json to DOGE, AVAX, LINK, LTC, ADA and DOT and
re-checks whether each alt has an edge.
"""
from __future__ import annotations

import concurrent.futures
import copy
import hashlib
import json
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
Q_START = "2026-09-01"
Q_WARM = "2026-07-01"
OOS_START = "2024-01-01"
SYMBOLS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT")
ALTS = ("DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT")
CANDIDATES = {"baseline": 0.0, "break_even_1r": 1.0}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_config(base: dict, symbol: str, breakeven: float, fees: float, real_spec: dict | None) -> dict:
    c = copy.deepcopy(base)
    c["instruments"]["primary"] = symbol
    item = copy.deepcopy(c["instruments"]["items"][0])
    item["symbol"] = symbol
    item["venue_symbol"] = f"{symbol}-USDT"
    if real_spec:
        ct_val = float(real_spec["ct_val"])
        tick = float(real_spec["tick_sz"])
        item["tick_size"] = tick
        item["tick_value"] = tick * ct_val
        item["contract_size"] = ct_val
        item["lot_size"] = 1
        item["decimals"] = 6 if tick < 0.001 else 4 if tick < 0.01 else 2
    c["instruments"]["items"] = [item]
    c["execution"]["commission_pct_side"] = 0.0
    c["execution"]["commission_per_unit_side"] = 0.0
    c["execution"]["fee_taker_bps"] = float(fees)
    c["execution"]["slippage_ticks"] = 1
    c["risk"]["max_trades_per_day"] = 6
    c["risk"]["max_hold_bars"] = 1000
    c["risk"]["breakeven_at_r"] = float(breakeven)
    return c


def run_job(job: dict) -> dict:
    from server.backtest import run_backtest
    from server.config import load_settings

    work = Path(job["work"])
    cfg_path = work / f"{job['tag']}.json"
    cfg_path.write_text(json.dumps(job["config"], indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    start = datetime.fromisoformat(job["start"]).replace(tzinfo=timezone.utc) if job["start"] else None
    end = datetime.fromisoformat(job["end"]).replace(tzinfo=timezone.utc) if job["end"] else None
    result = run_backtest(settings, DATA / f"{job['symbol']}_4h.csv", start=start, end=end,
                          holdout_study=True, holdout_surface="round269")
    rows = [{"symbol": t.symbol, "closed_ts": t.closed_ts.isoformat(), "pnl_net": t.pnl_net,
             "r": t.r_multiple, "fees": t.fees} for t in result.trades]
    return {"tag": job["tag"], "part": job["part"], "window": job["window"], "candidate": job["candidate"],
            "symbol": job["symbol"], "mode": job["mode"], "contract": job["contract"], "rc": 0, "trades": rows}


def pack(rows: list[dict], start: str | None, end: str | None) -> tuple[dict, list[dict]]:
    kept = [t for t in rows if (start is None or t["closed_ts"] >= start) and (end is None or t["closed_ts"] < end)]
    kept.sort(key=lambda t: t["closed_ts"])
    if not kept:
        return {"trades": 0, "profit_factor": 0.0, "pnl_net": 0.0, "max_drawdown": 0.0,
                "pnl_without_top5": 0.0, "win_rate": 0.0, "expectancy_r": 0.0, "fees": 0.0, "months": {}}, kept
    wins = sum(t["pnl_net"] for t in kept if t["pnl_net"] > 0)
    losses = abs(sum(t["pnl_net"] for t in kept if t["pnl_net"] < 0))
    equity = peak = dd = 0.0
    for t in kept:
        equity += t["pnl_net"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    pnls = sorted((t["pnl_net"] for t in kept), reverse=True)
    net = sum(t["pnl_net"] for t in kept)
    months: dict[str, list[dict]] = {}
    for t in kept:
        months.setdefault(t["closed_ts"][:7], []).append(t)
    month_out = {}
    for month, items in sorted(months.items()):
        w = sum(t["pnl_net"] for t in items if t["pnl_net"] > 0)
        loss = abs(sum(t["pnl_net"] for t in items if t["pnl_net"] < 0))
        month_out[month] = {"trades": len(items), "profit_factor": (w / loss) if loss else float(w > 0),
                            "pnl_net": round(sum(t["pnl_net"] for t in items), 2)}
    rs = [t["r"] for t in kept]
    n = len(rs)
    rng = random.Random(11)
    means = sorted(sum(rng.choices(rs, k=n)) / n for _ in range(2000))
    metrics = {"trades": n, "profit_factor": (wins / losses) if losses else float(wins > 0),
               "pnl_net": round(net, 2), "max_drawdown": round(dd, 2),
               "pnl_without_top5": round(net - sum(v for v in pnls[:5] if v > 0), 2),
               "win_rate": round(sum(1 for t in kept if t["pnl_net"] > 0) / n, 4),
               "expectancy_r": round(sum(rs) / n, 4), "fees": round(sum(t["fees"] for t in kept), 2),
               "bootstrap_p_r": sum(1 for m in means if m <= 0) / len(means), "months": month_out}
    return metrics, kept


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    specs = json.loads((DATA / "contract_specs.json").read_text(encoding="utf-8"))["instruments"]
    work = Path(tempfile.mkdtemp(prefix="ezur-r269-"))
    jobs = []
    for symbol in SYMBOLS:
        for candidate, be in CANDIDATES.items():
            jobs.append({"tag": f"A_split_{candidate}_{symbol}", "part": "A", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "split_5bps_full_warm", "contract": "profile",
                         "start": None, "end": END, "config": make_config(base, symbol, be, 5.0, None), "work": str(work)})
            jobs.append({"tag": f"A_fee2_{candidate}_{symbol}", "part": "A", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "fee2_10bps", "contract": "profile",
                         "start": Q_WARM, "end": END, "config": make_config(base, symbol, be, 10.0, None), "work": str(work)})
    for symbol in ALTS:
        spec = specs[symbol]
        for candidate, be in CANDIDATES.items():
            jobs.append({"tag": f"B_oos_{candidate}_{symbol}", "part": "B", "window": "oos", "candidate": candidate,
                         "symbol": symbol, "mode": "split_5bps_full_warm", "contract": "okx_swap",
                         "start": None, "end": END, "config": make_config(base, symbol, be, 5.0, spec), "work": str(work)})
            jobs.append({"tag": f"B_oos_fee2_{candidate}_{symbol}", "part": "B", "window": "oos", "candidate": candidate,
                         "symbol": symbol, "mode": "fee2_10bps", "contract": "okx_swap",
                         "start": OOS_START, "end": END, "config": make_config(base, symbol, be, 10.0, spec), "work": str(work)})
            jobs.append({"tag": f"B_fwd_{candidate}_{symbol}", "part": "B", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "split_5bps_full_warm", "contract": "okx_swap",
                         "start": None, "end": END, "config": make_config(base, symbol, be, 5.0, spec), "work": str(work)})
            jobs.append({"tag": f"B_fwd_fee2_{candidate}_{symbol}", "part": "B", "window": "quarter", "candidate": candidate,
                         "symbol": symbol, "mode": "fee2_10bps", "contract": "okx_swap",
                         "start": Q_WARM, "end": END, "config": make_config(base, symbol, be, 10.0, spec), "work": str(work)})
    results = []
    try:
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            futs = [pool.submit(run_job, job) for job in jobs]
            for fut in concurrent.futures.as_completed(futs):
                try:
                    row = fut.result()
                except Exception as error:  # noqa: BLE001
                    row = {"rc": 1, "error": f"{type(error).__name__}: {error}"}
                results.append(row)
                if row.get("error"):
                    print("ERR", row, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # Pack each run for its window.
    packed = {}
    for row in results:
        if row.get("error"):
            continue
        key = row["tag"]
        if row["window"] == "quarter":
            window = (Q_START, END)
        else:
            window = (OOS_START if row["mode"] == "fee2_10bps" else OOS_START, END)
        metrics, kept = pack(row["trades"], *window)
        packed[key] = {**{k: row[k] for k in ("part", "window", "candidate", "symbol", "mode", "contract")},
                       "metrics": metrics, "trades": kept}

    # Summaries.
    def collect(part: str, window: str, mode: str, candidate: str, symbols: tuple[str, ...]) -> dict:
        keys = [k for k, v in packed.items() if v["part"] == part and v["window"] == window and v["mode"] == mode
                and v["candidate"] == candidate and v["symbol"] in symbols]
        per = {packed[k]["symbol"]: {m: packed[k]["metrics"][m] for m in
                                     ("trades", "profit_factor", "pnl_net", "max_drawdown", "pnl_without_top5",
                                      "win_rate", "expectancy_r", "fees", "months")} for k in keys}
        all_trades = sorted([t for k in keys for t in packed[k]["trades"]], key=lambda t: t["closed_ts"])
        pooled_metrics, _ = pack(all_trades, None, None)
        return {"per_symbol": per, "pooled": pooled_metrics}

    part_a = {}
    for label, mode, window in (("split", "split_5bps_full_warm", "quarter"), ("fee2", "fee2_10bps", "quarter")):
        for candidate in CANDIDATES:
            part_a[f"{candidate}|{label}"] = {
                "btc": collect("A", window, mode, candidate, ("BTC",))["per_symbol"].get("BTC"),
                "eth": collect("A", window, mode, candidate, ("ETH",))["per_symbol"].get("ETH"),
                "pool11": collect("A", window, mode, candidate, SYMBOLS),
            }
    part_b = {}
    for label, mode, window in (("oos_split", "split_5bps_full_warm", "oos"), ("oos_fee2", "fee2_10bps", "oos"),
                                ("fwd_split", "split_5bps_full_warm", "quarter"), ("fwd_fee2", "fee2_10bps", "quarter")):
        for candidate in CANDIDATES:
            part_b[f"{candidate}|{label}"] = collect("B", window, mode, candidate, ALTS)
    # Corrected pool = five old symbols (A profile runs on the quarter only) + kept alts.
    keep = []
    for alt in ALTS:
        m = part_b["break_even_1r|oos_split"]["per_symbol"][alt]
        f = part_b["break_even_1r|oos_fee2"]["per_symbol"][alt]
        ok = (m["trades"] >= 20 and m["profit_factor"] > 1.10 and m["pnl_net"] > 0
              and f["profit_factor"] > 1.00 and f["pnl_net"] > 0)
        if ok:
            keep.append(alt)
    report = {
        "schema": "ezur-bot.round269.v1",
        "forward": {
            "live_forward_trades": 0,
            "quarter_window": f"{Q_START}..{END} UTC",
            "kind": "historical closed quarter before the sealed holdout; no live forward trades exist yet",
            "sealed_holdout": "2026-12-01..2027-05-31 never opened",
        },
        "pre_registration_sha256": "b2cf8e7a5952af32b94618d4c56e7175ddbca360ff8dab59bc9a676adc80a73f",
        "costs": {"fee_taker_bps": 5.0, "fee_x2_taker_bps": 10.0, "slippage_ticks": 1},
        "contract_specs_sha256": sha256_file(DATA / "contract_specs.json"),
        "datasets": {s: {"file": f"data/okx/{s}_4h.csv", "sha256": sha256_file(DATA / f"{s}_4h.csv")} for s in SYMBOLS},
        "part_a": part_a,
        "part_b": part_b,
        "alt_pool_rule": "keep alt if break_even_1r OOS n>=20, PF>1.10, net>0, fee2 PF>1.00, fee2 net>0",
        "kept_alts": keep,
        "dropped_alts": [a for a in ALTS if a not in keep],
    }
    (OUT / "round-0.2.69-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("runs", len(results), "errors", sum(1 for r in results if r.get("error")), flush=True)
    print("\nPART A forward quarter (2026-09-01..2026-12-01)")
    for cand in CANDIDATES:
        for label in ("split", "fee2"):
            x = part_a[f"{cand}|{label}"]
            for key in ("btc", "eth"):
                m = x[key] or {}
                print(f"{cand:<14} {label:<5} {key:<4} n={m.get('trades',0):>3} PF={m.get('profit_factor',0):.3f} "
                      f"net={m.get('pnl_net',0):>8.0f} DD={m.get('max_drawdown',0):>6.0f} drop5={m.get('pnl_without_top5',0):>7.0f}")
            p = x["pool11"]["pooled"]
            print(f"{cand:<14} {label:<5} pool n={p['trades']:>3} PF={p['profit_factor']:.3f} net={p['pnl_net']:>8.0f} "
                  f"DD={p['max_drawdown']:>6.0f} drop5={p['pnl_without_top5']:>7.0f}")
    print("\nPART B alts with real OKX contract specs (OOS 2024..2026-12)")
    for alt in ALTS:
        b = part_b["baseline|oos_split"]["per_symbol"][alt]
        e = part_b["break_even_1r|oos_split"]["per_symbol"][alt]
        ef = part_b["break_even_1r|oos_fee2"]["per_symbol"][alt]
        print(f"{alt:<5} base n={b['trades']:>3} PF={b['profit_factor']:.2f} net={b['pnl_net']:>7.0f} | "
              f"be n={e['trades']:>3} PF={e['profit_factor']:.2f} net={e['pnl_net']:>7.0f} DD={e['max_drawdown']:>5.0f} "
              f"drop5={e['pnl_without_top5']:>7.0f} | fee2 PF={ef['profit_factor']:.2f} net={ef['pnl_net']:>7.0f}")
    print("kept", keep, "dropped", report["dropped_alts"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
