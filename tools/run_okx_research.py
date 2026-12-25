#!/usr/bin/env python3
"""Run the multi-year OKX backtests behind docs/research/round-0.2.62.md.

Uses the real datasets fetched by ``tools/fetch_okx_history.py`` (4H and 1D
candles, 2020-01-01 to 2026-12-20, plus a 15m BTC slice for 2025) and the
engine's own CLI. Every run keeps the shipped risk and the real OKX taker fee
(5 bps per side, explicit commission at zero), ends before the sealed holdout
(2026-12-01) and splits in-sample (2020-2023) from out-of-sample
(2024-2026-11). The 15m reference preset runs on 2025, a year no parameter was
chosen on. Outputs go to docs/research/backtests/ and a compact summary to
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
UNSEEN_YEARS = ("2024", "2025", "2026")
REFERENCE_15M_STRATEGY = {
    "enabled": True,
    "id": "reference",
    "params": {"atr_period": 14, "fast": 7, "rr": 1.2, "slow": 21, "stop_atr": 6.0},
    "timeframe": "15m",
    "timeframe_signal": None,
    "version": "0.1.0",
}
DAILY_STRATEGY = {
    "enabled": True,
    "id": "donchian",
    "params": {"atr_period": 14, "channel": 40, "rr": 2.0, "stop_atr": 1.5},
    "timeframe": "1d",
    "timeframe_signal": None,
    "version": "0.1.0",
}
YEAR_LINE = re.compile(r"^(\d{4})\s+(\d+)\s+([\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([+-][\d.]+)\s+([\d.]+)")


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
    if timeframe == "15m":
        config["strategy"] = copy.deepcopy(REFERENCE_15M_STRATEGY)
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
                "pnl_gross": float(hit.group(6)),
                "fees": float(hit.group(7)),
            }
    return years


def _run(work: Path, out_json: Path, out_txt: Path, dataset: Path, config: dict, *,
         to: str, split: str) -> tuple[int, str]:
    config_path = work / f"{out_json.stem}.json"
    config_path.write_text(json.dumps(config, indent=2, sort_keys=True), encoding="utf-8")
    command = [
        sys.executable, "-m", "server.backtest",
        "--dataset", str(dataset.relative_to(ROOT)),
        "--config", str(config_path),
        "--to", to, "--split", split, "--years",
        "--json", "--out", str(out_json),
    ]
    done = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out_txt.write_text(done.stdout, encoding="utf-8")
    return done.returncode, done.stdout


def main() -> int:
    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="ezur-okx-research-"))
    report: dict = {
        "schema": "ezur-bot.okx-round-report.v2",
        "generated_by": "tools/run_okx_research.py",
        "window": {"from": "2020-01-01", "to": END},
        "split_at": SPLIT,
        "unseen_years": list(UNSEEN_YEARS),
        "costs": {"fee_taker_bps": 5.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1},
        "datasets": [],
        "runs": [],
        "timeframe_check": {},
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
                out_json = OUT / f"{symbol}_{suffix}.json"
                out_txt = OUT / f"{symbol}_{suffix}.txt"
                returncode, output = _run(
                    work, out_json, out_txt, dataset, _config(base, symbol, timeframe),
                    to=END, split=SPLIT,
                )
                if returncode != 0 or not out_json.is_file():
                    print(f"{symbol} {suffix}: FAILED exit {returncode}", flush=True)
                    print(output[-500:], flush=True)
                    continue
                payload = json.loads(out_json.read_text(encoding="utf-8"))
                split = payload.get("split") or {}
                years = _years(output)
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
                    "years": years,
                    "out_of_sample_years": {year: years[year] for year in UNSEEN_YEARS if year in years},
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
        check_dataset = DATA / "BTC_15m.csv"
        if check_dataset.is_file():
            out_json = OUT / "BTC_15m.json"
            out_txt = OUT / "BTC_15m.txt"
            returncode, output = _run(
                work, out_json, out_txt, check_dataset, _config(base, "BTC", "15m"),
                to="2026-01-01", split="2025-01-01",
            )
            if returncode == 0 and out_json.is_file():
                payload = json.loads(out_json.read_text(encoding="utf-8"))
                years = _years(output)
                row = {
                    "symbol": "BTC",
                    "timeframe": "15m",
                    "strategy": payload["strategy"]["id"],
                    "dataset": "data/okx/BTC_15m.csv",
                    "universes": "2025 only (no parameter was fitted on it)",
                    "rows": payload["diagnostics"]["rows"],
                    "gaps": payload["diagnostics"].get("gaps"),
                    "full": _pack(payload["metrics"]),
                    "years": years,
                }
                report["timeframe_check"]["BTC_15m_2025"] = row
                btc_4h_2025 = next((r["years"].get("2025") for r in report["runs"] if r["symbol"] == "BTC" and r["timeframe"] == "4h"), None)
                report["timeframe_check"]["BTC_4h_2025"] = btc_4h_2025
                print(
                    f"BTC 15m reference (2025): n={row['full']['trades']} "
                    f"PF={row['full']['profit_factor']:.2f} net={row['full']['pnl_net']:.0f} "
                    f"fees={row['full']['fees']:.0f}",
                    flush=True,
                )
            else:
                print(f"BTC 15m: FAILED exit {returncode}", flush=True)
                print(output[-500:], flush=True)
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
