#!/usr/bin/env python3
"""Run the multi-year OKX backtests behind docs/research/round-0.2.61.md.

Uses the real datasets fetched by ``tools/fetch_okx_history.py`` (4H and 1D
candles, 2020-01-01 to 2026-12-20) and the engine's own CLI. Every run keeps
the shipped risk and the real OKX taker fee (5 bps per side, explicit
commission at zero), ends before the sealed holdout (2026-12-01) and splits
in-sample (2020-2023) from out-of-sample (2024-2026-11). Outputs go to
docs/research/backtests/ and a compact summary to
docs/research/okx-round-report.json. No network, no account, paper data only.
"""

from __future__ import annotations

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
OUT = ROOT / "docs" / "research" / "backtests"
SYMBOLS = ("BTC", "ETH", "SOL", "BNB", "XRP")
END = "2026-12-01"
SPLIT = "2024-01-01"
DAILY_STRATEGY = {
    "enabled": True,
    "id": "donchian",
    "params": {"atr_period": 14, "channel": 40, "rr": 2.0, "stop_atr": 1.5},
    "timeframe": "1d",
    "timeframe_signal": None,
    "version": "0.1.0",
}
YEAR_LINE = re.compile(r"^(\d{4})\s+(\d+)\s+([\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)")


def _pack(metrics: dict) -> dict:
    keys = ("trades", "wins", "losses", "win_rate", "profit_factor", "expectancy_r", "pnl_net", "pnl_gross", "fees", "max_drawdown", "max_loss_streak", "expectancy_ci80_low", "top5_share", "first_ts", "last_ts")
    return {key: metrics.get(key) for key in keys}


def _config(base: dict, symbol: str, timeframe: str) -> dict:
    config = copy.deepcopy(base)
    config["instruments"]["primary"] = symbol
    item = copy.deepcopy(config["instruments"]["items"][0])
    item["symbol"] = symbol
    item["venue_symbol"] = f"{symbol}-USDT"
    config["instruments"]["items"] = [item]
    if timeframe == "1d":
        config["strategy"] = copy.deepcopy(DAILY_STRATEGY)
        config["risk"]["max_trades_per_day"] = 1
    config["risk"]["max_hold_bars"] = 1000
    return config


def _years(output: str) -> dict[str, dict]:
    years: dict[str, dict] = {}
    for line in output.splitlines():
        hit = YEAR_LINE.match(line.strip())
        if hit:
            years[hit.group(1)] = {
                "trades": int(hit.group(2)),
                "profit_factor": float(hit.group(3)),
                "expectancy_ci80_low": float(hit.group(4)),
                "pnl_net": float(hit.group(5)),
            }
    return years


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ezur-okx-research-"))
    report: dict = {
        "schema": "ezur-bot.okx-round-report.v1",
        "generated_by": "tools/run_okx_research.py",
        "window": {"from": "2020-01-01", "to": END},
        "split_at": SPLIT,
        "costs": {"fee_taker_bps": 5.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1},
        "datasets": [],
        "runs": [],
    }
    try:
        manifests = []
        for path in sorted(DATA.glob("*.manifest.json")):
            entry = json.loads(path.read_text(encoding="utf-8"))
            manifests.append({
                "path": f"data/okx/{path.name.replace('.manifest.json', '')}",
                "instrument": entry["instrument"],
                "bar": entry["bar"],
                "rows": entry["rows"],
                "first_ts": entry["first_ts"],
                "last_ts": entry["last_ts"],
                "sha256": entry["sha256"],
                "bytes": entry["bytes"],
            })
        report["datasets"] = manifests
        for symbol in SYMBOLS:
            for timeframe, suffix in (("4h", "4h"), ("1d", "1d")):
                dataset = DATA / f"{symbol}_{suffix}.csv"
                if not dataset.is_file():
                    print(f"missing {dataset}, skipped", flush=True)
                    continue
                config_path = work / f"{symbol}_{suffix}.json"
                config_path.write_text(json.dumps(_config(base, symbol, timeframe), indent=2, sort_keys=True), encoding="utf-8")
                out_json = OUT / f"{symbol}_{suffix}.json"
                command = [
                    sys.executable, "-m", "server.backtest",
                    "--dataset", str(dataset.relative_to(ROOT)),
                    "--config", str(config_path),
                    "--to", END, "--split", SPLIT, "--years",
                    "--json", "--out", str(out_json),
                ]
                done = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, check=False)
                (OUT / f"{symbol}_{suffix}.txt").write_text(done.stdout, encoding="utf-8")
                if done.returncode != 0 or not out_json.is_file():
                    print(f"{symbol} {suffix}: FAILED exit {done.returncode}", flush=True)
                    print(done.stdout[-500:], flush=True)
                    continue
                payload = json.loads(out_json.read_text(encoding="utf-8"))
                split = payload.get("split") or {}
                row = {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "strategy": payload["strategy"]["id"],
                    "dataset": f"data/okx/{symbol}_{suffix}.csv",
                    "rows": payload["diagnostics"]["rows"],
                    "gaps": payload["diagnostics"].get("gaps"),
                    "full": _pack(payload["metrics"]),
                    "in_sample": _pack(split.get("in_sample") or {}),
                    "out_of_sample": _pack(split.get("out_of_sample") or {}),
                    "years": _years(done.stdout),
                }
                report["runs"].append(row)
                print(
                    f"{symbol} {timeframe} {row['strategy']}: n={row['full']['trades']} "
                    f"PF={row['full']['profit_factor']:.2f} net={row['full']['pnl_net']:.0f} "
                    f"DD={row['full']['max_drawdown']:.0f} | IS PF={row['in_sample']['profit_factor']:.2f} "
                    f"n={row['in_sample']['trades']} | OOS PF={row['out_of_sample']['profit_factor']:.2f} "
                    f"n={row['out_of_sample']['trades']} net={row['out_of_sample']['pnl_net']:.0f}",
                    flush=True,
                )
    finally:
        shutil.rmtree(work, ignore_errors=True)
    summary_path = ROOT / "docs" / "research" / "okx-round-report.json"
    summary_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest_path = ROOT / "docs" / "research" / "okx-datasets-manifest.json"
    manifest_path.write_text(json.dumps({"schema": "ezur-bot.okx-datasets.v1", "datasets": report["datasets"]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {summary_path} and {manifest_path}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
