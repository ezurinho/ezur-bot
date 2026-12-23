#!/usr/bin/env python3
"""Round 0.2.76 research: more coins, portfolio, sizing, exits, grid, funding, timeframe, costs.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.2.76-preregistration.md.

Rules:
- data: OKX public 4h CSVs, 28 symbols, 2020-01-01..2026-12-01; the sealed
  holdout 2026-12-01..2027-05-31 is never opened; no row is repaired.
- costs: 5 bps taker per side, explicit commission 0, one tick slippage,
  next-open fills, 25,000 USDT start, real OKX contract sizes from
  data/okx/contract_specs.json.
- funding: Binance funding history for BTC, ETH, SOL and XRP; the other coins
  have no funding file and charge no funding (said in the report).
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
SYMBOLS_275 = ("BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT")
SYMBOLS_NEW = ("TRX", "XLM", "ETC", "ATOM", "NEAR", "FIL", "AAVE", "UNI", "ALGO", "HBAR", "ICP", "SHIB", "APT", "OP", "LDO", "ARB", "SUI")
SYMBOLS = SYMBOLS_275 + SYMBOLS_NEW
SPECS = json.loads((DATA / "contract_specs.json").read_text(encoding="utf-8"))["instruments"]
FUNDING_FILES = {
    "BTC": "data/funding/BTCUSDT_funding_binance.csv",
    "ETH": "data/funding/ETHUSDT_funding_binance.csv",
    "SOL": "data/funding/SOLUSDT_funding_binance.csv",
    "XRP": "data/funding/XRPUSDT_funding_binance.csv",
}
# The funding filter that survived round 0.2.75 and the alt test of this round:
# 3 bps for BTC and ETH, off for SOL and XRP (it cut their net by 19% and 29%).
FUNDING_FILTER_BPS = {"BTC": 3.0, "ETH": 3.0, "SOL": 0.0, "XRP": 0.0}

TRAIL = {"target_mode": "trailing", "trail_atr_k": 4.0}
PYRAMID = {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}
BALANCED_RISK = {**PYRAMID, "risk_per_trade_pct": 1.0}
FUNDING_OFF = {"funding": "none", "funding_csv": None, "funding_instrument": None}


def _c(params=None, risk=None, execution=None, strategy=None, timeframe=None):
    return {
        "params": params or {},
        "risk": risk or {},
        "execution": execution or {},
        "strategy": strategy,
        "timeframe": timeframe,
    }


def _funding_on(symbol: str, filter_bps: float = 3.0) -> dict:
    return {
        "funding": "csv",
        "funding_csv": FUNDING_FILES[symbol],
        "funding_instrument": symbol,
        "max_funding_bps_8h": filter_bps,
    }


def _split_funding(changes: dict) -> tuple[dict, dict]:
    """Move the funding keys of a candidate to the right config section."""
    execution = dict(changes.get("execution") or {})
    risk = dict(changes.get("risk") or {})
    if "max_funding_bps_8h" in execution:
        risk["max_funding_bps_8h"] = execution.pop("max_funding_bps_8h")
    return risk, execution


# Each section is a pre-registered question with its candidates.
SECTIONS: dict[str, dict[str, dict]] = {
    "vol_target": {
        "fixed_r1": _c(params=TRAIL, risk=BALANCED_RISK),
        "vol_15": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "vol_target", "target_vol_annual": 0.15}),
        "vol_20": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "vol_target", "target_vol_annual": 0.20}),
        "vol_25": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "vol_target", "target_vol_annual": 0.25}),
        "vol_30": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "vol_target", "target_vol_annual": 0.30}),
        "vol_40": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "vol_target", "target_vol_annual": 0.40}),
    },
    "kelly": {
        "fixed_r1": _c(params=TRAIL, risk=BALANCED_RISK),
        "kelly_0125": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "kelly", "kelly_fraction": 0.125}),
        "kelly_025": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "kelly", "kelly_fraction": 0.25}),
        "kelly_05": _c(params=TRAIL, risk={**BALANCED_RISK, "sizing": "kelly", "kelly_fraction": 0.5}),
    },
    "short_factor": {
        "fixed_r1": _c(params=TRAIL, risk=BALANCED_RISK),
        "short_05": _c(params=TRAIL, risk={**BALANCED_RISK, "short_risk_factor": 0.5}),
        "short_07": _c(params=TRAIL, risk={**BALANCED_RISK, "short_risk_factor": 0.7}),
        "short_085": _c(params=TRAIL, risk={**BALANCED_RISK, "short_risk_factor": 0.85}),
    },
    "exits": {
        "balanced": _c(params=TRAIL, risk=BALANCED_RISK),
        "partial_2r_50": _c(params=TRAIL, risk={**BALANCED_RISK, "partial_exit_at_r": 2.0, "partial_exit_fraction": 0.5}),
        "partial_3r_50": _c(params=TRAIL, risk={**BALANCED_RISK, "partial_exit_at_r": 3.0, "partial_exit_fraction": 0.5}),
        "time_stop_30": _c(params=TRAIL, risk={**BALANCED_RISK, "max_hold_bars": 30}),
        "time_stop_60": _c(params=TRAIL, risk={**BALANCED_RISK, "max_hold_bars": 60}),
        "time_stop_120": _c(params=TRAIL, risk={**BALANCED_RISK, "max_hold_bars": 120}),
        "reentry_w3": _c(params=TRAIL, risk={**BALANCED_RISK, "reentry_after_stop": 1, "reentry_window_bars": 3}),
        "reentry_w6": _c(params=TRAIL, risk={**BALANCED_RISK, "reentry_after_stop": 1, "reentry_window_bars": 6}),
        "exit_on_opposite": _c(params=TRAIL, risk={**BALANCED_RISK, "exit_on_opposite": True}),
        "breakeven_05": _c(params=TRAIL, risk={**BALANCED_RISK, "breakeven_at_r": 0.5}),
        "breakeven_15": _c(params=TRAIL, risk={**BALANCED_RISK, "breakeven_at_r": 1.5}),
        "trail3_pyr": _c(params={"target_mode": "trailing", "trail_atr_k": 3.0}, risk=BALANCED_RISK),
        "trail5_pyr": _c(params={"target_mode": "trailing", "trail_atr_k": 5.0}, risk=BALANCED_RISK),
        "rr4_trail4": _c(params={**TRAIL, "rr": 4.0}, risk=BALANCED_RISK),
        "rr8_trail4": _c(params={**TRAIL, "rr": 8.0}, risk=BALANCED_RISK),
        "no_pyramid": _c(params=TRAIL, risk={"risk_per_trade_pct": 1.0}),
        "no_adx": _c(params={**TRAIL, "adx_min": 0.0}, risk=BALANCED_RISK),
        "adx30": _c(params={**TRAIL, "adx_min": 30.0}, risk=BALANCED_RISK),
        "no_filter": _c(params={**TRAIL, "filter": 0}, risk=BALANCED_RISK),
        "channel20": _c(params={**TRAIL, "channel": 20}, risk=BALANCED_RISK),
        "channel40": _c(params={**TRAIL, "channel": 40}, risk=BALANCED_RISK),
        "channel50": _c(params={**TRAIL, "channel": 50}, risk=BALANCED_RISK),
        "stop25": _c(params={**TRAIL, "stop_atr": 2.5}, risk=BALANCED_RISK),
        "stop35": _c(params={**TRAIL, "stop_atr": 3.5}, risk=BALANCED_RISK),
        "stop4": _c(params={**TRAIL, "stop_atr": 4.0}, risk=BALANCED_RISK),
    },
    "costs": {
        "balanced_5bps_1tick": _c(params=TRAIL, risk=BALANCED_RISK),
        "balanced_10bps_2ticks": _c(params=TRAIL, risk=BALANCED_RISK, execution={"fee_taker_bps": 10.0, "slippage_ticks": 2}),
        "balanced_15bps_3ticks": _c(params=TRAIL, risk=BALANCED_RISK, execution={"fee_taker_bps": 15.0, "slippage_ticks": 3}),
    },
}

COIN_CANDIDATES = {
    "base": _c(risk={"max_funding_bps_8h": 3.0}),
    "balanced": _c(params=TRAIL, risk=BALANCED_RISK),
}

FUNDING_ALTS = {
    "none": _c(params=TRAIL, risk={**BALANCED_RISK, "max_funding_bps_8h": 0.0}, execution=FUNDING_OFF),
    "csv": _c(params=TRAIL, risk={**BALANCED_RISK, "max_funding_bps_8h": 0.0}),
    "filter3": _c(params=TRAIL, risk={**BALANCED_RISK, "max_funding_bps_8h": 3.0}),
}

TIMEFRAME_CANDIDATES = {
    "base_1d": _c(risk={"max_funding_bps_8h": 3.0}, timeframe="1d"),
    "balanced_1d": _c(params=TRAIL, risk=BALANCED_RISK, timeframe="1d"),
}

# Walk-forward grid: channel x stop x trail around the balanced candidate.
GRID_COMBOS: list[tuple[int, float, float]] = []
for _channel in (20, 30, 40):
    for _stop in (2.5, 3.5):
        for _trail in (3.0, 5.0):
            GRID_COMBOS.append((_channel, _stop, _trail))
GRID_COMBOS.append((30, 3.0, 4.0))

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
    c["strategy"]["timeframe"] = changes.get("timeframe") or "4h"
    c["strategy"]["timeframe_signal"] = None
    if symbol in FUNDING_FILES:
        c["execution"]["funding"] = "csv"
        c["execution"]["funding_csv"] = FUNDING_FILES[symbol]
        c["execution"]["funding_instrument"] = symbol
        c["risk"]["max_funding_bps_8h"] = FUNDING_FILTER_BPS.get(symbol, 3.0)
    else:
        c["execution"].update(FUNDING_OFF)
    if changes.get("strategy"):
        c["strategy"]["id"] = changes["strategy"]
        c["strategy"]["params"] = dict(changes.get("params") or {})
    else:
        for key, value in (changes.get("params") or {}).items():
            c["strategy"]["params"][key] = value
    risk, execution = _split_funding(changes)
    for key, value in risk.items():
        c["risk"][key] = value
    for key, value in execution.items():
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
    dataset = job.get("dataset") or f"{job['symbol']}_4h.csv"
    result = run_backtest(
        settings,
        DATA / dataset,
        start=start,
        end=end,
        holdout_study=True,
        holdout_surface="round276",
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
        "trade_rows": _trade_rows(result.trades, settings),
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


def _trade_rows(trades, settings) -> list[dict]:
    """One row per closed trade with the risk budget of its entry.

    The engine's R multiple divides by the initial risk per unit times the
    total units, which is about twice the risk budget on a pyramid trade. The
    replay needs the P&L per 1R of the budget it sizes at entry, so ``r`` is
    ``pnl_net / budget`` with the budget the single-symbol run used at that
    entry. ``initial_stop`` is rebuilt from the risk total so the marked-to-
    market curve uses the stop the trade opened with, not the trailing one.
    """
    risk_pct = float(settings.risk.risk_per_trade_pct)
    fixed = float(settings.risk.fixed_risk_amount)
    ct_val = float(settings.instruments.items[0].contract_size or 1.0)
    equity = float(settings.risk.initial_capital)
    rows: list[dict] = []
    for trade in sorted(trades, key=lambda item: item.closed_ts):
        pnl = float(trade.pnl_net or 0.0)
        budget = fixed if fixed > 0 else equity * risk_pct / 100.0
        r_budget = pnl / budget if budget > 0 else 0.0
        r_multiple = float(trade.r_multiple or 0.0)
        risk_total = pnl / r_multiple if abs(r_multiple) > 1e-12 else None
        initial_stop = None
        if risk_total is not None and trade.units > 0 and ct_val > 0:
            distance = risk_total / (trade.units * ct_val)
            initial_stop = (
                trade.entry_price - distance
                if trade.side == "long"
                else trade.entry_price + distance
            )
        rows.append(
            {
                "symbol": trade.symbol,
                "side": trade.side,
                "opened_ts": trade.opened_ts.isoformat(),
                "closed_ts": trade.closed_ts.isoformat(),
                "r": round(r_budget, 4),
                "r_multiple": round(r_multiple, 4),
                "entry": float(trade.entry_price),
                "stop": float(trade.stop_price) if trade.stop_price is not None else None,
                "initial_stop": round(initial_stop, 8) if initial_stop is not None else None,
                "budget": round(budget, 2),
                "risk_total": round(risk_total, 2) if risk_total is not None else None,
                "notional": round(float(trade.entry_price) * ct_val * trade.units, 2),
                "pnl_net": round(pnl, 2),
            }
        )
        equity += pnl
    return rows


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


def load_bars(symbol: str) -> list[tuple[datetime, float]]:
    rows: list[tuple[datetime, float]] = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            parts = line.rstrip("\n").split(",")
            if len(parts) < 6:
                continue
            stamp = datetime.fromisoformat(parts[0])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            rows.append((stamp, float(parts[5])))
    rows.sort(key=lambda row: row[0])
    return rows


def monthly_momentum_selection(bars: dict[str, list[tuple[datetime, float]]], top: int, lookback_days: int = 90) -> dict[str, set[str]]:
    """At each month start, the top K coins by trailing close-to-close return."""
    lookback = lookback_days * 6
    months: dict[str, list[tuple[float, str]]] = {}
    for symbol, rows in bars.items():
        if len(rows) <= lookback:
            continue
        stamps = [ts for ts, _ in rows]
        current = None
        for index in range(lookback, len(rows)):
            month = rows[index][0].strftime("%Y-%m")
            if month == current:
                continue
            current = month
            past = rows[index - lookback][1]
            if past <= 0:
                continue
            months.setdefault(month, []).append((rows[index][1] / past - 1.0, symbol))
    return {
        month: {symbol for _, symbol in sorted(values, reverse=True)[:top]}
        for month, values in months.items()
    }


def main() -> int:
    from server.portfolio import ReplayTrade, realized_vol_series, replay, summary, vol_lookup

    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    work = Path(tempfile.mkdtemp(prefix="ezur-r276-"))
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
    for name, changes in FUNDING_ALTS.items():
        for symbol in ("ETH", "SOL", "XRP"):
            jobs.append(
                {
                    "tag": f"funding_alts_{name}_{symbol}",
                    "section": "funding_alts",
                    "candidate": name,
                    "symbol": symbol,
                    "config": make_config(base, changes, symbol),
                    "work": str(work),
                }
            )
    for name, changes in TIMEFRAME_CANDIDATES.items():
        for symbol in ("BTC", "ETH", "SOL"):
            jobs.append(
                {
                    "tag": f"timeframe_{name}_{symbol}",
                    "section": "timeframe",
                    "candidate": name,
                    "symbol": symbol,
                    "dataset": f"{symbol}_1d.csv",
                    "config": make_config(base, changes, symbol),
                    "work": str(work),
                }
            )
    for channel, stop, trail in GRID_COMBOS:
        name = f"c{channel}_s{stop:g}_t{trail:g}"
        changes = _c(params={"channel": channel, "stop_atr": stop, "target_mode": "trailing", "trail_atr_k": trail}, risk=BALANCED_RISK)
        for fit_start, fit_end, test_start, test_end in WALK_WINDOWS:
            jobs.append(
                {
                    "tag": f"grid_{name}_{test_start}",
                    "section": "grid_walk",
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

    # Coins that pass the bar with the balanced candidate.
    balanced_rows = {
        row["symbol"]: row
        for row in by_section.get("coins", [])
        if row["candidate"] == "balanced"
    }
    passing = [
        symbol
        for symbol, row in balanced_rows.items()
        if row["profit_factor"] >= 1.3
        and row["trades"] >= 100
        and row["pnl_net"] > 0
        and row["max_drawdown_pct"] <= 25.0
    ]
    passing.sort()

    # Portfolio replays over the balanced trades of the coins.
    bars = {symbol: load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(rows, days=30, per_day=6) for symbol, rows in bars.items()}
    vol_at = vol_lookup(vol_series)
    selection5 = monthly_momentum_selection(bars, 5)
    selection8 = monthly_momentum_selection(bars, 8)

    def replay_trades(symbols: list[str]) -> list[ReplayTrade]:
        out: list[ReplayTrade] = []
        for symbol in symbols:
            row = balanced_rows.get(symbol)
            if not row:
                continue
            for item in row.get("trade_rows") or []:
                out.append(
                    ReplayTrade(
                        symbol=item["symbol"],
                        side=item["side"],
                        opened_ts=datetime.fromisoformat(item["opened_ts"]),
                        closed_ts=datetime.fromisoformat(item["closed_ts"]),
                        r=float(item["r"]),
                        entry=float(item["entry"]),
                        stop=float(item["stop"]) if item.get("stop") is not None else None,
                        initial_stop=float(item["initial_stop"]) if item.get("initial_stop") is not None else None,
                        budget=float(item["budget"]) if item.get("budget") is not None else None,
                        risk_total=float(item["risk_total"]) if item.get("risk_total") is not None else None,
                        notional=float(item["notional"]) if item.get("notional") is not None else None,
                    )
                )
        return out

    portfolio_variants = [
        ("btc_alone", ["BTC"], dict(max_concurrent=0, max_open_risk_pct=0.0)),
        ("portfolio_11", list(SYMBOLS_275), dict(max_concurrent=3, max_open_risk_pct=6.0)),
        ("portfolio_pass_3", passing, dict(max_concurrent=3, max_open_risk_pct=6.0)),
        ("portfolio_pass_5", passing, dict(max_concurrent=5, max_open_risk_pct=6.0)),
        ("portfolio_pass_8", passing, dict(max_concurrent=8, max_open_risk_pct=8.0)),
        ("portfolio_pass_all", passing, dict(max_concurrent=0, max_open_risk_pct=0.0)),
        ("portfolio_pass_short07", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, short_weight=0.7)),
        ("portfolio_pass_top5", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, selection=selection5)),
        ("portfolio_pass_top8", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, selection=selection8)),
        ("portfolio_pass_vol20", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, vol_target=0.20, vol_at=vol_at)),
        ("portfolio_pass_vol30", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, vol_target=0.30, vol_at=vol_at)),
        ("portfolio_pass_short07_vol20", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, short_weight=0.7, vol_target=0.20, vol_at=vol_at)),
        ("portfolio_pass_cost10", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, extra_cost_bps=5.0)),
        ("portfolio_pass_cost15", passing, dict(max_concurrent=5, max_open_risk_pct=6.0, extra_cost_bps=10.0)),
        ("portfolio_pass_r05", passing, dict(max_concurrent=5, max_open_risk_pct=3.0, risk_pct=0.5)),
        ("portfolio_pass_r2", passing, dict(max_concurrent=5, max_open_risk_pct=12.0, risk_pct=2.0)),
    ]
    portfolio: dict[str, dict] = {}
    for name, symbols, options in portfolio_variants:
        trades = replay_trades(symbols)
        if not trades:
            continue
        risk_pct = float(options.get("risk_pct", 1.0))
        replay_options = {key: value for key, value in options.items() if key != "risk_pct"}
        result = replay(trades, initial_capital=25_000.0, risk_pct=risk_pct, bars=bars, **replay_options)
        portfolio[name] = {
            "symbols": symbols,
            "options": {
                "risk_pct": risk_pct,
                **{key: value for key, value in options.items() if key not in {"vol_at", "selection"}},
            },
            "summary": summary(result),
            "annual": result["annual"],
            "rows": result["rows"],
        }

    # Walk-forward: pick the best combo on the fit window by net profit, then
    # read the next year of that same combo.
    walk_rows = by_section.get("grid_walk", [])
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
    walk_total = sum(row["test_pnl_net"] for row in walk_forward)
    walk_positive = sum(1 for row in walk_forward if row["test_pnl_net"] > 0)

    # Monte Carlo: BTC balanced, the 5-slot portfolio and the vol-target one.
    mc = {}
    btc_row = balanced_rows.get("BTC")
    if btc_row and btc_row.get("returns"):
        per_year = max(1, round(len(btc_row["returns"]) / 7))
        mc["btc_balanced"] = monte_carlo(btc_row["returns"], 1.0, per_year)
    for name in ("portfolio_pass_5", "portfolio_pass_vol20"):
        if name not in portfolio:
            continue
        rows = portfolio[name]["rows"]
        returns = [
            row["pnl"] / row["equity_before"]
            for row in rows
            if row["equity_before"] > 0 and row["pnl"] / row["equity_before"] > -1.0
        ]
        years = max(1, len(portfolio[name]["annual"]["years"]))
        per_year = max(1, round(len(returns) / years))
        mc[name] = monte_carlo(returns, 1.0, per_year)

    # Walk-forward coin selection: at each year, the coins that passed the bar
    # with the trades closed before that year only. No lookahead in the list.
    walk_coins = []
    for year in range(2021, 2027):
        passing_year = []
        for symbol, row in balanced_rows.items():
            prior = [
                item
                for item in (row.get("trade_rows") or [])
                if datetime.fromisoformat(item["closed_ts"]).year < year
            ]
            if len(prior) < 100:
                continue
            pnl = sum(item["pnl_net"] for item in prior)
            wins = sum(item["pnl_net"] for item in prior if item["pnl_net"] > 0)
            losses = -sum(item["pnl_net"] for item in prior if item["pnl_net"] < 0)
            pf = wins / losses if losses > 0 else (1.0 if wins > 0 else 0.0)
            equity = 25_000.0
            peak = equity
            drawdown = 0.0
            for item in sorted(prior, key=lambda value: value["closed_ts"]):
                equity += item["pnl_net"]
                peak = max(peak, equity)
                drawdown = max(drawdown, peak - equity)
            if pf >= 1.3 and pnl > 0 and drawdown / 25_000.0 * 100.0 <= 25.0:
                passing_year.append(symbol)
        year_trades = [
            trade
            for trade in replay_trades(passing_year)
            if trade.closed_ts.year == year
        ]
        if not year_trades:
            walk_coins.append({"year": year, "passing": passing_year, "trades": 0, "pnl": 0.0, "profit_factor": 0.0})
            continue
        result = replay(year_trades, initial_capital=25_000.0, risk_pct=1.0, max_concurrent=5, max_open_risk_pct=6.0)
        item = summary(result)
        walk_coins.append(
            {
                "year": year,
                "passing": passing_year,
                "trades": item["trades"],
                "pnl": item["pnl_net"],
                "profit_factor": item["profit_factor"],
            }
        )

    datasets = {}
    for symbol in SYMBOLS:
        path = DATA / f"{symbol}_4h.csv"
        manifest = json.loads(path.with_suffix(".csv.manifest.json").read_text(encoding="utf-8"))
        datasets[symbol] = {
            "file": f"data/okx/{symbol}_4h.csv",
            "sha256": sha256_file(path),
            "rows": manifest["rows"],
            "first_ts": manifest["first_ts"],
            "last_ts": manifest["last_ts"],
        }
    funding = {
        symbol: {"file": path, "sha256": sha256_file(ROOT / path)}
        for symbol, path in FUNDING_FILES.items()
    }
    report = {
        "schema": "ezur-bot.round276.v1",
        "window": {"start": "2020-01-01", "end": END, "holdout": "2026-12-01..2027-05-31 sealed, never opened"},
        "costs": {"fee_taker_bps": 5.0, "commission_per_unit_side": 0.0, "slippage_ticks": 1, "fill_model": "next_open", "initial_capital": 25000.0},
        "funding": funding,
        "datasets": datasets,
        "contract_specs": {symbol: SPECS[symbol] for symbol in SYMBOLS if symbol in SPECS},
        "sections": SECTIONS,
        "coin_candidates": COIN_CANDIDATES,
        "funding_alts": FUNDING_ALTS,
        "timeframe_candidates": TIMEFRAME_CANDIDATES,
        "grid_combos": [f"c{channel}_s{stop:g}_t{trail:g}" for channel, stop, trail in GRID_COMBOS],
        "runs": results,
        "passing_coins": passing,
        "portfolio": portfolio,
        "walk_forward": walk_forward,
        "walk_forward_total": round(walk_total, 2),
        "walk_forward_positive": walk_positive,
        "walk_forward_coins": walk_coins,
        "monte_carlo": mc,
        "errors": errors,
    }
    (OUT / "round-0.2.76-report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print("runs", len(results), "errors", len(errors), flush=True)
    for section in list(SECTIONS) + ["coins", "funding_alts", "timeframe", "grid_walk"]:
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
    print("\n== passing coins", passing)
    print("\n== portfolio")
    for name, item in portfolio.items():
        s = item["summary"]
        print(f"{name:<28} N={s['trades']:>4} PF={s['profit_factor']:>5.2f} net={s['pnl_net']:>9.0f} DD%={s['max_drawdown_pct']:>5.1f} avg/yr={s['avg_year']:>8.0f} CAGR={s['cagr_pct']:>5.1f} cap24k={s['capital_for_24k']} losing={s['losing_years']} open={s['peak_open']} risk%={s['peak_open_risk_pct']}")
    print("\n== walk_forward")
    for row in walk_forward:
        print(f"fit {row['fit'][0]}..{row['fit'][1]} -> test {row['test'][0]}..{row['test'][1]}: chosen {row['chosen']} test net {row['test_pnl_net']:.0f} PF {row['test_profit_factor']:.2f} trades {row['test_trades']}")
    print("walk total", round(walk_total, 2), "positive", walk_positive)
    print("\n== walk_forward_coins")
    for row in walk_coins:
        print(row)
    print("\n== monte_carlo", json.dumps(mc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
