#!/usr/bin/env python3
"""Independent re-check of baseline and break-even 1R on Binance 4h data.

Same split and costs as round 0.2.68 (fit 2020..2023, validation
2024-01-01..2026-12-01; 5 bps and fresh 10 bps). Binance files are cut after
their last intraday hole; no row is repaired. Paper research only.
"""
from __future__ import annotations

import concurrent.futures
import copy
import csv
import json
import random
import shutil
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

END = "2026-12-01"
SPLIT = "2024-01-01"
SYMBOLS = ("BTC", "ETH", "SOL")
CANDIDATES_DONE = ("baseline", "breakeven_1r")
CHANGES = {"baseline": {}, "breakeven_1r": {"risk": {"breakeven_at_r": 1.0}}}
OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "binance"


def clean_slice(symbol: str, work: Path) -> tuple[Path, str | None]:
    origin = DATA / f"{symbol}_4h.csv"
    with origin.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    last_bad: date | None = None
    for first, second in zip(rows, rows[1:], strict=False):
        a = datetime.fromisoformat(first["ts"])
        b = datetime.fromisoformat(second["ts"])
        if a.date() != b.date():
            continue
        if (b - a).total_seconds() / 3600.0 > 6.0:
            last_bad = a.date()
    start = None if last_bad is None else (last_bad + timedelta(days=1)).isoformat()
    if start is None:
        return origin, None
    kept = [row for row in rows if row["ts"] >= start]
    target_dir = work / "slices"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"{symbol}_4h.csv"
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["ts", "symbol", "o", "h", "l", "c", "v"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(kept)
    return target, start


def make_config(base: dict, symbol: str, changes: dict, fees: float) -> dict:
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
    return c


def run_job(job: dict) -> dict:
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.stats import aggregate

    work = Path(job["work"])
    cfg_path = work / f"{job['tag']}.json"
    cfg_path.write_text(json.dumps(job["config"], indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    start = datetime.fromisoformat(job["start"]).replace(tzinfo=timezone.utc) if job["start"] else None
    end = datetime.fromisoformat(job["end"]).replace(tzinfo=timezone.utc) if job["end"] else None
    result = run_backtest(settings, Path(job["dataset"]), start=start, end=end, holdout_study=True, holdout_surface="round268-binance")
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
    equity = peak = dd = 0.0
    for t in trades:
        equity += t["pnl_net"]
        peak = max(peak, equity)
        dd = max(dd, peak - equity)
    pnls = sorted((t["pnl_net"] for t in trades), reverse=True)
    net = sum(t["pnl_net"] for t in trades)
    years: dict[str, list[dict]] = {}
    for t in trades:
        years.setdefault(t["closed_ts"][:4], []).append(t)
    year_out = {}
    for year, items in sorted(years.items()):
        w = sum(t["pnl_net"] for t in items if t["pnl_net"] > 0)
        loss = abs(sum(t["pnl_net"] for t in items if t["pnl_net"] < 0))
        year_out[year] = {"trades": len(items), "profit_factor": (w / loss) if loss else float(w > 0),
                          "pnl_net": round(sum(t["pnl_net"] for t in items), 2)}
    rs = [t["r"] for t in trades]
    rng = random.Random(11)
    n = len(rs)
    means = sorted(sum(rng.choices(rs, k=n)) / n for _ in range(2000))
    return {"trades": n, "profit_factor": (wins / losses) if losses else float(wins > 0), "pnl_net": net,
            "max_drawdown": dd, "expectancy_r": sum(rs) / n,
            "pnl_without_top5": net - sum(v for v in pnls[:5] if v > 0),
            "bootstrap_p": sum(1 for m in means if m <= 0) / len(means), "years": year_out}


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r268-b-"))
    slices = {}
    jobs = []
    try:
        for symbol in SYMBOLS:
            path, start = clean_slice(symbol, work)
            slices[symbol] = {"file": f"data/binance/{symbol}_4h.csv", "clean_start": start}
            for candidate in CANDIDATES_DONE:
                for mode, fees, start_day, end_day in (("split", 5.0, None, END), ("oos_fee2", 10.0, SPLIT, END)):
                    jobs.append({"tag": f"{candidate}_{symbol}_{mode}", "candidate": candidate,
                                 "symbol": symbol, "mode": mode, "start": start_day, "end": end_day,
                                 "config": make_config(base, symbol, CHANGES[candidate], fees),
                                 "dataset": str(path), "work": str(work)})
        results = []
        with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
            for fut in concurrent.futures.as_completed([pool.submit(run_job, j) for j in jobs]):
                row = fut.result()
                results.append(row)
                if row.get("error"):
                    print("ERR", row, flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    order = {name: i for i, name in enumerate(CANDIDATES_DONE)}
    results.sort(key=lambda r: (order.get(r.get("candidate"), 9), r.get("symbol", ""), r.get("mode", "")))
    summary = {}
    for candidate in CANDIDATES_DONE:
        for mode, key in (("split", "out_of_sample"), ("oos_fee2", "metrics")):
            rows = [r for r in results if r.get("candidate") == candidate and r.get("mode") == mode]
            pool_trades = [t for r in rows for t in r.get("trades") or []]
            btc_row = next((r for r in rows if r.get("symbol") == "BTC"), None)
            summary[f"{candidate}|{mode}"] = {"pooled": pooled(pool_trades), "btc": btc_row.get(key) if btc_row else None}
    report = {"schema": "ezur-bot.round268.binance.v1", "window": {"fit": "2020-01-01..2023-12-31 (clean start)", "validation": f"2024-01-01..{END}"},
              "costs": {"fee_taker_bps": 5.0, "fee_x2_taker_bps": 10.0, "slippage_ticks": 1},
              "datasets": slices, "runs": results, "summary": summary}
    (OUT / "round-0.2.68-binance-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("runs", len(results), "errors", sum(1 for r in results if r.get("error")), flush=True)
    for c in CANDIDATES_DONE:
        s = summary[f"{c}|split"]
        f = summary[f"{c}|oos_fee2"]
        p = s["pooled"]
        b = s["btc"] or {}
        fp = f["pooled"]
        fb = f["btc"] or {}
        print(f"{c:<14} pool n={p['trades']} PF={p['profit_factor']:.3f} net={p['pnl_net']:.0f} drop5={p['pnl_without_top5']:.0f} | "
              f"BTC n={b.get('trades')} PF={b.get('profit_factor', 0):.3f} net={b.get('pnl_net', 0):.0f} DD={b.get('max_drawdown', 0):.0f} drop5={b.get('pnl_without_top5', 0):.0f} | "
              f"fee2 pool {fp['profit_factor']:.2f}/{fp['pnl_net']:.0f} btc {fb.get('profit_factor', 0):.2f}/{fb.get('pnl_net', 0):.0f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
