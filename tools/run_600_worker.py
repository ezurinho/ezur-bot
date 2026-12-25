#!/usr/bin/env python3
"""Run a batch of round 0.6.0 strategy backtests in one hidden process.

The main research script starts a few of these with CREATE_NO_WINDOW so the
backtests run in parallel without opening a console window on the operator's
PC. Each job writes its rows to .build/round600/jobs/<name>_<symbol>.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

WORK = ROOT / ".build" / "round600"
DATA = ROOT / "data" / "okx"


def strategy_job(name: str, symbol: str, changes: dict) -> list[dict]:
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.presets import _coin_item
    from server.strategy.registry import resolve_strategy
    from tools import run_309_research as r309
    from tools.run_round276_research import _trade_rows

    cache_dir = WORK / "jobs"
    cache_file = cache_dir / f"{name}_{symbol}.json"
    if cache_file.is_file():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    strategy_id = changes.get("strategy") or "channel_trend"
    timeframe = changes.get("timeframe") or "4h"
    cfg = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    item = _coin_item(symbol)
    item["role"] = "primary"
    cfg["instruments"]["primary"] = symbol
    cfg["instruments"]["items"] = [item]
    cfg["portfolio"]["enabled"] = False
    cfg["portfolio"]["symbols"] = [symbol]
    cfg["strategy"]["id"] = strategy_id
    cfg["strategy"]["timeframe"] = timeframe
    if "timeframe_signal" in cfg["strategy"]:
        cfg["strategy"]["timeframe_signal"] = None
    params = dict(changes.get("params") or {})
    if strategy_id == "channel_trend":
        params = {**r309.BASE_PARAMS, **params}
    cfg["strategy"]["params"] = params
    cfg["risk"].update(r309.PYRAMID)
    cfg["risk"]["risk_per_trade_pct"] = 1.0
    cfg["risk"]["max_hold_bars"] = 1000
    cfg["risk"]["max_trades_per_day"] = 6
    cfg["risk"]["funding_filter_bps"] = dict(r309.FUNDING_FILTER_BPS)
    cfg["risk"]["max_drawdown_pct"] = 20.0
    cfg["risk"]["soft_brake_floor"] = 1.0
    cfg["risk"]["soft_brake_halt_multiple"] = 1.25
    cfg["risk"].update(changes.get("risk") or {})
    if symbol in r309.FUNDING_FILES:
        cfg["execution"].update(
            {
                "funding": "csv",
                "funding_csv": r309.FUNDING_FILES[symbol],
                "funding_instrument": symbol,
                "funding_files": dict(r309.FUNDING_FILES),
            }
        )
        cfg["risk"]["max_funding_bps_8h"] = float(r309.FUNDING_FILTER_BPS.get(symbol, 3.0))
    else:
        cfg["execution"].update(
            {
                "funding": "none",
                "funding_csv": None,
                "funding_instrument": None,
                "funding_files": dict(r309.FUNDING_FILES),
            }
        )
    WORK.mkdir(parents=True, exist_ok=True)
    cfg_path = WORK / f"{name}_{symbol}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    csv_path = DATA / f"{symbol}_{timeframe}.csv"
    strategy = resolve_strategy(strategy_id, params)
    result = run_backtest(
        settings,
        csv_path,
        strategy=strategy,
        start=r309.WINDOW_START,
        end=r309.WINDOW_END,
        holdout_study=True,
        holdout_surface="round600",
    )
    rows = _trade_rows(result.trades, settings)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_bytes(json.dumps(rows).encode("utf-8"))
    return rows


def main() -> int:
    jobs_file = Path(sys.argv[1])
    jobs = json.loads(jobs_file.read_text(encoding="utf-8"))
    for job in jobs:
        name, symbol, changes = job
        rows = strategy_job(name, symbol, changes)
        print(f"job {name} {symbol}: {len(rows)} trades", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
