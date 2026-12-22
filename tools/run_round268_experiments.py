#!/usr/bin/env python3
"""Round 0.2.68 research: broader OKX 4h universe and new filter/exit candidates.

Paper research only. No account, no key, no order.

Rules (pre-registered in docs/research/round-0.2.68-preregistration.md):
- data: OKX public 4h CSVs, 11 symbols (the 5 shipped symbols plus DOGE, AVAX,
  LINK, LTC, ADA, DOT fetched in this round); fit 2020-01-01..2023-12-31,
  validation 2024-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is never opened; no row is repaired.
- canonical out-of-sample numbers: trades closed on/after 2024-01-01 of a run
  that warmed up from 2020 (split run); fee x2 repeats each candidate fresh on
  2024-01-01..2026-12-01 at 10 bps per side.
- costs: 5 bps taker per side, explicit commission 0, one tick slippage,
  next-open fills, 25,000 USDT start.
- pooled numbers sum the per-symbol runs; PF, expectancy in R and bootstrap
  are scale-free; sum of net across symbols is a rough guide because each
  symbol keeps its own 25,000 book.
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
SPLIT = "2024-01-01"
SYMBOLS = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT")

CANDIDATES = {
    "baseline": {},
    "breakeven_1r": {"risk": {"breakeven_at_r": 1.0}},
    "slope20": {"params": {"filter_slope_bars": 20}},
    "slope60": {"params": {"filter_slope_bars": 60}},
    "atr_cap3": {"params": {"atr_pct_max": 3.0}},
    "atr_cap5": {"params": {"atr_pct_max": 5.0}},
    "time_stop60": {"risk": {"max_hold_bars": 60}},
    "time_stop120": {"risk": {"max_hold_bars": 120}},
    "exit_opposite": {"risk": {"exit_on_opposite": True}},
    "be1r_slope20": {"risk": {"breakeven_at_r": 1.0}, "params": {"filter_slope_bars": 20}},
    "be1r_atrcap3": {"risk": {"breakeven_at_r": 1.0}, "params": {"atr_pct_max": 3.0}},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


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


def run_job(job: dict) -> dict:
    """One backtest in a worker process; returns trades and summary."""
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.stats import aggregate

    work = Path(job["work"])
    cfg_path = work / f"{job['tag']}.json"
    cfg_path.write_text(json.dumps(job["config"], indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    start = datetime.fromisoformat(job["start"]).replace(tzinfo=timezone.utc) if job["start"] else None
    end = datetime.fromisoformat(job["end"]).replace(tzinfo=timezone.utc) if job["end"] else None
    result = run_backtest(settings, DATA / f"{job['symbol']}_4h.csv", start=start, end=end, holdout_study=True, holdout_surface="round268")
    tz = settings.instruments.template_for(job["symbol"]).timezone
    split_at = datetime.fromisoformat(SPLIT).replace(tzinfo=timezone.utc)

    def pack(trades):
        rows = [{"symbol": t.symbol, "closed_ts": t.closed_ts.isoformat(), "pnl_net": t.pnl_net,
                 "r": t.r_multiple, "fees": t.fees} for t in trades]
        stats = aggregate(trades, settings.risk.initial_capital, timezone_name=tz)["closed"]
        keep = ("trades", "profit_factor", "pnl_net", "pnl_gross", "fees", "max_drawdown", "win_rate",
                "expectancy_r", "pnl_without_top5", "top5_share", "max_loss_streak", "sessions")
        return {k: stats.get(k) for k in keep}, rows

    out = {"candidate": job["candidate"], "symbol": job["symbol"], "mode": job["mode"], "rc": 0, "error": ""}
    if job["mode"] == "split":
        inside = [t for t in result.trades if t.closed_ts < split_at]
        outside = [t for t in result.trades if t.closed_ts >= split_at]
        out["in_sample"], _ = pack(inside)
        out["out_of_sample"], out["trades"] = pack(outside)
    else:
        out["metrics"], out["trades"] = pack(list(result.trades))
    return out


def pooled(rows: list[dict]) -> dict:
    trades = sorted(rows, key=lambda r: r["closed_ts"])
    if not trades:
        return {"trades": 0}
    wins = sum(t["pnl_net"] for t in trades if t["pnl_net"] > 0)
    losses = abs(sum(t["pnl_net"] for t in trades if t["pnl_net"] < 0))
    equity = 0.0
    peak = 0.0
    dd = 0.0
    for t in trades:
        equity += t["pnl_net"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    pnls = sorted((t["pnl_net"] for t in trades), reverse=True)
    net = sum(t["pnl_net"] for t in trades)
    by_year: dict[str, list[dict]] = {}
    for t in trades:
        by_year.setdefault(t["closed_ts"][:4], []).append(t)
    years = {}
    for year, items in sorted(by_year.items()):
        w = sum(t["pnl_net"] for t in items if t["pnl_net"] > 0)
        loss = abs(sum(t["pnl_net"] for t in items if t["pnl_net"] < 0))
        years[year] = {"trades": len(items), "profit_factor": (w / loss) if loss else float(w > 0),
                       "pnl_net": round(sum(t["pnl_net"] for t in items), 2)}
    rs = [t["r"] for t in trades]
    rng = random.Random(11)
    n = len(rs)
    means = sorted(sum(rng.choices(rs, k=n)) / n for _ in range(2000))
    p = sum(1 for m in means if m <= 0) / len(means)
    return {"trades": n, "profit_factor": (wins / losses) if losses else float(wins > 0),
            "pnl_net": net, "max_drawdown": dd, "expectancy_r": sum(rs) / n,
            "pnl_without_top5": net - sum(v for v in pnls[:5] if v > 0),
            "bootstrap_p": p, "years": years}


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r268-"))
    jobs = []
    try:
        for candidate, changes in CANDIDATES.items():
            for symbol in SYMBOLS:
                jobs.append({"tag": f"{candidate}_{symbol}_split", "candidate": candidate, "symbol": symbol,
                             "mode": "split", "start": None, "end": END,
                             "config": make_config(base, symbol, changes), "work": str(work)})
                jobs.append({"tag": f"{candidate}_{symbol}_fee2", "candidate": candidate, "symbol": symbol,
                             "mode": "oos_fee2", "start": SPLIT, "end": END,
                             "config": make_config(base, symbol, changes, fees=10.0), "work": str(work)})
        results = []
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

    order = {name: index for index, name in enumerate(CANDIDATES)}
    results.sort(key=lambda r: (order.get(r.get("candidate"), 99), r.get("symbol", ""), r.get("mode", "")))
    report = {
        "schema": "ezur-bot.round268.v1",
        "window": {"fit": "2020-01-01..2023-12-31 (or first candle)", "validation": f"2024-01-01..{END}", "note": "fresh data through 2026-12-21"},
        "costs": {"fee_taker_bps": 5.0, "fee_x2_taker_bps": 10.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1},
        "symbols": list(SYMBOLS),
        "candidates": CANDIDATES,
        "datasets": {s: {"file": f"data/okx/{s}_4h.csv", "sha256": sha256_file(DATA / f"{s}_4h.csv"),
                         "rows": sum(1 for _ in (DATA / f"{s}_4h.csv").open(encoding="utf-8")) - 1}
                     for s in SYMBOLS},
        "runs": results,
    }
    # Per-candidate summaries: pooled and BTC only, split OOS and fee x2.
    summary = {}
    for candidate in CANDIDATES:
        for mode, key in (("split", "out_of_sample"), ("oos_fee2", "metrics")):
            rows = [r for r in results if r.get("candidate") == candidate and r.get("mode") == mode]
            pool_trades = [t for r in rows for t in r.get("trades") or []]
            btc_row = next((r for r in rows if r.get("symbol") == "BTC"), None)
            summary[f"{candidate}|{mode}"] = {
                "pooled": pooled(pool_trades),
                "btc": btc_row.get(key) if btc_row else None,
            }
    report["summary"] = summary
    (OUT / "round-0.2.68-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("runs", len(results), "errors", sum(1 for r in results if r.get("error")), flush=True)
    print(f"{'candidate':<16} {'Npool':>6} {'PFpool':>7} {'Netpool':>9} {'Drop5':>9} {'p':>6} | {'Nbtc':>4} {'PFbtc':>6} {'Netbtc':>8} {'DDbtc':>7} {'Drop5btc':>9} | {'fee2 PF/net':>15}")
    for c in CANDIDATES:
        s = summary[f"{c}|split"]
        f = summary[f"{c}|oos_fee2"]
        p = s["pooled"]
        b = s["btc"] or {}
        fp = f["pooled"]
        fb = f["btc"] or {}
        print(f"{c:<16} {p.get('trades',0):>6} {p.get('profit_factor',0):>7.3f} {p.get('pnl_net',0):>9.0f} {p.get('pnl_without_top5',0):>9.0f} {p.get('bootstrap_p',0):>6.3f} | "
              f"{b.get('trades',0):>4} {b.get('profit_factor',0):>6.3f} {b.get('pnl_net',0):>8.0f} {b.get('max_drawdown',0):>7.0f} {b.get('pnl_without_top5',0):>9.0f} | "
              f"{fp.get('profit_factor',0):>5.2f}/{fp.get('pnl_net',0):>7.0f} btc {fb.get('profit_factor',0):.2f}/{fb.get('pnl_net',0):.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
