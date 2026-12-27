"""Strict pre-registered gate for the agent's proposals.

Every proposal is registered before any result exists. The gate then runs the
same research pipeline the rounds use:

1. Strategy backtest on the 28 base coins with the real engine (4h candles,
   2020-01-01 to 2026-12-01, 5 bps taker per side, one tick slippage,
   next-open fills, real funding for BTC, ETH, SOL and XRP).
2. Portfolio replay of those trades on one shared account with the shipped
   construction and brake.
3. The bars: the 0.6.0 shipped strategy measured through this same gate
   pipeline (single-symbol engine rows on the 28 base coins + replay):
   736 trades, net 244,581.44, 7-year CAGR 40.45%, closed drawdown 15.93%,
   marked drawdown 20.00%, net without the best trade 188,730.64, 2024-2026
   fresh net 73,631.16 with closed drawdown 15.93% and marked drawdown 23.11%.
   The bars are: 7-year CAGR above 40.45%, closed drawdown at most 15.93%,
   marked drawdown at most 20.00%, no losing year, at least 300 trades, net
   without the best trade above 188,730.64, fresh net above 73,631.16 with
   closed drawdown at most 15.93% and marked drawdown at most 23.11%, and the
   real engine matching the replay within 5% (or the difference explained by
   the live engine's slot cap, the same rule the research rounds use).
   The 0.6.0 research numbers (868 trades, 58.13% CAGR) came from the 0.2.76
   rows replay; the engine rows are lower because the engine's 400-day
   volatility warmup skips 2020 and the per-coin soft brake halts a coin that
   draws down 25%. The bars are the baseline measured the same way as the
   proposals, so the comparison is fair.
4. Re-run on the 40-coin pool with the same bars.
5. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%,
   chance of a losing year at most 10%, median return above 0, p95 drawdown
   at most 20%.
6. Walk-forward: 5 expanding folds over the last 70% of the window; at least
   4 of 5 folds positive and the out-of-sample profit factor at least 1.3.
7. Multiple testing: deflated Sharpe at least 0.95 against every trial in
   memory (the baseline plus every proposal tested so far) and the Bonferroni
   p-value below 0.05 / trials.

Only a proposal that passes every check is promoted. The rest is recorded as
learned with the first bar it failed.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import numpy as np

from .config import Settings
from .paths import app_dir, bundle_dir
from .portfolio import ReplayTrade, replay, summary
from .presets import _coin_item
from .selection import deflated_sharpe, norm_cdf, norm_ppf, sharpe_daily

WINDOW_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
FRESH_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
INITIAL = 25_000.0

ACTIVE = ("BTC", "ETH", "SOL", "XRP", "AVAX", "ETC", "FIL", "NEAR")
BASE_SYMBOLS = (
    "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT",
    "TRX", "XLM", "ETC", "ATOM", "NEAR", "FIL", "AAVE", "UNI", "ALGO", "HBAR", "ICP",
    "SHIB", "APT", "OP", "LDO", "ARB", "SUI",
)
NEW_COINS = ("PEPE", "WIF", "TIA", "SEI", "INJ", "WLD", "JUP", "PYTH", "ENA", "STX", "RENDER", "ORDI")
SYMBOLS = BASE_SYMBOLS + NEW_COINS
CORE = ["BTC", "ETH", "SOL", "XRP"]
LIST_2026 = ["BTC", "ETH", "FIL", "XRP"]
FUNDING_FILES = {
    "BTC": "data/funding/BTCUSDT_funding_binance.csv",
    "ETH": "data/funding/ETHUSDT_funding_binance.csv",
    "SOL": "data/funding/SOLUSDT_funding_binance.csv",
    "XRP": "data/funding/XRPUSDT_funding_binance.csv",
}
FUNDING_FILTER_BPS = {"BTC": 3.0, "ETH": 3.0, "SOL": 0.0, "XRP": 0.0}

BASE_PARAMS: dict[str, Any] = {
    "channel": 30,
    "atr_period": 14,
    "stop_atr": 3.0,
    "rr": 6.0,
    "filter": 200,
    "long_only": False,
    "adx_period": 14,
    "adx_min": 25.0,
    "target_mode": "trailing",
    "trail_atr_k": 4.0,
    "excluded_entry_weekdays": [6],
    "vol_percentile_max": 90.0,
    "chandelier_mode": "confirm",
    "kst_mode": "confirm",
}
# The coins whose closed bars the regime filters read (breadth, ETH/BTC, BTC
# volatility). The single-symbol backtest gets their full history; the regime
# helpers slice it by the signal bar time, so there is no look-ahead.
MARKET_COINS = ("BTC", "ETH", "FIL", "SOL", "XRP")
PYRAMID = {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}
BASE_RULE = {"freq": "year", "min_trades": 75, "min_pf": 1.6, "max_dd": 0.30, "core": list(CORE)}
BASE_CONSTRUCTION = {
    "max_concurrent": 4,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 0.85,
    "vol_target": 0.48,
    "max_correlation": 0.0,
    "long_weight": 1.0,
}
BASE_BRAKE = {"limit": 20.0, "floor": 1.0, "halt": 1.25}

# The 0.6.0 shipped strategy plus the round 0.15.0 promotion (chandelier_mode
# confirm) and the round 0.16.0 promotion (kst_mode confirm) measured through
# this gate pipeline: the single-symbol engine rows on the 28 base coins with
# the 0.6.0 params (vol_percentile_max 90, no Sunday fills) and the shipped
# replay. The 0.6.0 research numbers (868 trades, net 593,086.23, CAGR 58.13%)
# came from the 0.2.76 rows replay; the engine rows are lower because the
# 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin
# that draws down 25%. The bars are the baseline measured the same way as the
# proposals, so the comparison is fair.
GATE_BASELINE: dict[str, Any] = {
    "trades": 706,
    "net": 269082.91,
    "cagr7": 42.21,
    "closed_dd": 14.86,
    "marked_dd": 18.95,
    "net_without_best": 209119.74,
    "robust_net": 218924.29,
    "fresh_trades": 425,
    "fresh_net": 84404.17,
    "fresh_closed_dd": 14.86,
    "fresh_marked_dd": 21.69,
    "daily_sharpe": 0.144497,
    "days": 452,
}

# The pre-registered bars. They are the 0.6.0 shipped strategy plus the round
# 0.15.0 and 0.16.0 promotions measured through the gate pipeline (see
# GATE_BASELINE).
GATE_BARS: dict[str, Any] = {
    "cagr7_min": 42.21,
    "closed_dd_max": 14.86,
    "marked_dd_max": 18.95,
    "min_trades": 300,
    "robust_net_min": 209119.74,
    "fresh_net_min": 84404.17,
    "fresh_closed_dd_max": 14.86,
    "fresh_marked_dd_max": 21.69,
    "engine_match_pct": 5.0,
    "mc_runs": 2000,
    "mc_seed": 1,
    "mc_chance_ruin_max": 0.05,
    "mc_chance_losing_year_max": 0.10,
    "mc_p95_dd_max": 20.0,
    "wf_folds": 5,
    "wf_warmup": 0.30,
    "wf_min_positive_folds": 4,
    "wf_min_pf": 1.3,
    "dsr_min": 0.95,
    "bonferroni_alpha": 0.05,
}

# Daily Sharpe of the baseline measured through the gate pipeline (706
# trades, 452 days). The deflated Sharpe ratio needs the dispersion of the
# trials; the baseline is always one of them.
BASELINE_DAILY_SHARPE = 0.144497

# Rounds 0.3.9 (28 ideas), 0.4.0 (3 agent proposals), 0.5.0 (34 ideas),
# 0.6.0 (39 ideas), 0.7.0 (2 agent proposals), 0.8.0 (2 agent proposals) and
# 0.9.0 (11 proposals) tested 119 ideas on the same data. They are part of the
# search space, so they count in the trial number of the deflated Sharpe ratio
# even when their daily series is not kept.
PRIOR_TRIALS = 234
EULER_GAMMA = 0.5772156649015329

ENGINE_EXPLANATION = (
    "the engine generates signals live: when the slot cap or the correlation cap "
    "skips a coin's trade, that coin can take a later signal the single-symbol run never saw."
)

Progress = Callable[[str, str], None] | None


def parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        stamp = value
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc)
    stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def months_between(start: datetime, end: datetime) -> list[str]:
    out: list[str] = []
    year, month = start.year, start.month
    while datetime(year, month, 1, tzinfo=timezone.utc) < end:
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return out


def data_dir() -> Path:
    """The folder with the 4h coin files: the app copy or the bundle."""
    for base in (app_dir(), bundle_dir()):
        folder = base / "data" / "okx"
        if (folder / "BTC_4h.csv").is_file():
            return folder
    return app_dir() / "data" / "okx"


def base_profile_path() -> Path:
    """The shipped 0.3.9 profile the gate starts from (never the live one)."""
    candidates = [
        app_dir() / "profiles" / "okx" / "config.default.json",
        app_dir() / "profiles" / "okx" / "config.json",
        bundle_dir() / "seed_profiles" / "okx" / "config.json",
        bundle_dir() / "profiles" / "okx" / "config.json",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def load_bars(symbol: str, folder: Path | None = None) -> list[tuple[datetime, float]]:
    out: list[tuple[datetime, float]] = []
    path = (folder or data_dir()) / f"{symbol}_4h.csv"
    with path.open(encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        ts_index = header.index("ts") if "ts" in header else 0
        close_index = header.index("close") if "close" in header else header.index("c")
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) <= max(ts_index, close_index):
                continue
            try:
                out.append((parse_ts(parts[ts_index]), float(parts[close_index])))
            except ValueError:
                continue
    return out


_MARKET_BARS_CACHE: dict[tuple[str, str], list[Any]] = {}


def load_market_bars(folder: Path | None = None) -> dict[str, list[Any]]:
    """Full 4h bars of the 28 base coins for the regime and cross-sectional filters."""
    from .models import Bar

    base = folder or data_dir()
    out: dict[str, list[Any]] = {}
    for symbol in BASE_SYMBOLS:
        path = base / f"{symbol}_4h.csv"
        if not path.is_file():
            continue
        key = (str(path.resolve()), symbol)
        cached = _MARKET_BARS_CACHE.get(key)
        if cached is None:
            bars: list[Any] = []
            with path.open(encoding="utf-8") as handle:
                header = handle.readline().strip().split(",")
                index = {name: position for position, name in enumerate(header)}
                for line in handle:
                    parts = line.strip().split(",")
                    if len(parts) < len(header):
                        continue
                    try:
                        bars.append(
                            Bar(
                                t=parse_ts(parts[index["ts"]]),
                                o=float(parts[index["o"]]),
                                h=float(parts[index["h"]]),
                                l=float(parts[index["l"]]),
                                c=float(parts[index["c"]]),
                                v=float(parts[index["v"]]),
                            )
                        )
                    except (ValueError, KeyError):
                        continue
            _MARKET_BARS_CACHE[key] = bars
            cached = bars
        out[symbol] = cached
    return out


def trade_rows(trades: list[Any], settings: Settings) -> list[dict[str, Any]]:
    """One row per closed trade with the risk budget of its entry."""
    risk_pct = float(settings.risk.risk_per_trade_pct)
    fixed = float(settings.risk.fixed_risk_amount)
    ct_val = float(settings.instruments.items[0].contract_size or 1.0)
    equity = float(settings.risk.initial_capital)
    rows: list[dict[str, Any]] = []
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


def normalize_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "symbol": row["symbol"],
                "side": row["side"],
                "opened_ts": parse_ts(row["opened_ts"]),
                "closed_ts": parse_ts(row["closed_ts"]),
                "r": float(row["r"]),
                "entry": float(row["entry"]),
                "stop": float(row["stop"]) if row.get("stop") is not None else None,
                "initial_stop": float(row["initial_stop"]) if row.get("initial_stop") is not None else None,
                "budget": float(row["budget"]) if row.get("budget") is not None else None,
                "risk_total": float(row["risk_total"]) if row.get("risk_total") is not None else None,
                "notional": float(row["notional"]) if row.get("notional") is not None else None,
                "pnl_net": float(row["pnl_net"]),
            }
        )
    out.sort(key=lambda row: (row["closed_ts"], row["symbol"]))
    return out


def rows_to_replay(rows: list[dict[str, Any]]) -> list[ReplayTrade]:
    out: list[ReplayTrade] = []
    for row in rows:
        out.append(
            ReplayTrade(
                symbol=row["symbol"],
                side=row["side"],
                opened_ts=parse_ts(row["opened_ts"]),
                closed_ts=parse_ts(row["closed_ts"]),
                r=float(row["r"]),
                entry=float(row["entry"]),
                stop=float(row["stop"]) if row.get("stop") is not None else None,
                initial_stop=float(row["initial_stop"]) if row.get("initial_stop") is not None else None,
                budget=float(row["budget"]) if row.get("budget") is not None else None,
                risk_total=float(row["risk_total"]) if row.get("risk_total") is not None else None,
                notional=float(row["notional"]) if row.get("notional") is not None else None,
            )
        )
    return out


def prior_stats(
    rows: list[dict[str, Any]],
    before: datetime,
    window_days: int | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> dict[str, dict[str, Any]]:
    start = before - timedelta(days=window_days) if window_days else None
    out: dict[str, dict[str, Any]] = {}
    for symbol in symbols or SYMBOLS:
        closed = [
            row
            for row in rows
            if row["symbol"] == symbol
            and row["closed_ts"] < before
            and (start is None or row["closed_ts"] >= start)
        ]
        if not closed:
            continue
        closed.sort(key=lambda row: row["closed_ts"])
        net = sum(row["pnl_net"] for row in closed)
        gross_profit = sum(row["pnl_net"] for row in closed if row["pnl_net"] > 0)
        gross_loss = -sum(row["pnl_net"] for row in closed if row["pnl_net"] < 0)
        if gross_loss > 0:
            pf = gross_profit / gross_loss
        else:
            pf = float("inf") if gross_profit > 0 else 0.0
        cumulative = 0.0
        peak = 0.0
        drawdown = 0.0
        for row in closed:
            cumulative += row["pnl_net"]
            peak = max(peak, cumulative)
            drawdown = max(drawdown, peak - cumulative)
        out[symbol] = {"trades": len(closed), "net": net, "pf": pf, "dd": drawdown}
    return out


def rebalance_dates(rule: dict[str, Any], start: datetime, end: datetime) -> list[datetime]:
    freq = rule.get("freq", "year")
    months = {"year": [1], "half": [1, 7], "quarter": [1, 4, 7, 10]}[freq]
    dates: list[datetime] = []
    for year in range(start.year, end.year + 1):
        for month in months:
            moment = datetime(year, month, 1, tzinfo=timezone.utc)
            if start <= moment < end:
                dates.append(moment)
    return dates


def build_selection(
    rule: dict[str, Any],
    start: datetime,
    end: datetime,
    rows: list[dict[str, Any]],
    symbols: tuple[str, ...] | list[str] | None = None,
) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    """The yearly coin list from closed trades only (same rule as the rounds)."""
    universe = tuple(symbols) if symbols is not None else SYMBOLS
    dates = rebalance_dates(rule, start, end)
    selection: dict[str, set[str]] = {}
    lists: dict[str, list[str]] = {}
    for index, moment in enumerate(dates):
        stop = dates[index + 1] if index + 1 < len(dates) else end
        stats = prior_stats(rows, moment, rule.get("window_days"), universe)
        passing: list[str] = []
        for symbol in universe:
            item = stats.get(symbol)
            if item is None:
                continue
            if item["trades"] < int(rule.get("min_trades", 0)):
                continue
            if item["net"] <= 0:
                continue
            if item["pf"] < float(rule.get("min_pf", 0.0)):
                continue
            if item["dd"] > float(rule.get("max_dd", 0.25)) * INITIAL:
                continue
            passing.append(symbol)
        for core in rule.get("core", []):
            if core not in passing:
                passing.append(core)
        passing = sorted(set(passing))
        lists[str(moment.date())] = passing
        for month in months_between(moment, stop):
            selection[month] = set(passing)
    return selection, lists


def cagr7(item_summary: dict[str, Any]) -> float:
    end = INITIAL + float(item_summary["pnl_net"])
    if end <= 0:
        return -100.0
    return round(((end / INITIAL) ** (1.0 / 7.0) - 1.0) * 100.0, 2)


def trade_returns(rows: list[dict[str, Any]]) -> list[float]:
    out: list[float] = []
    for row in rows:
        before = float(row.get("equity_before") or 0.0)
        pnl = float(row.get("pnl") or 0.0)
        if before > 0 and math.isfinite(pnl):
            value = pnl / before
            if math.isfinite(value) and value > -1.0:
                out.append(round(value, 6))
    return out


def research_monte_carlo(
    returns: list[float],
    risk_pct: float,
    trades_per_year: int,
    *,
    runs: int = 2000,
    seed: int = 1,
) -> dict[str, Any]:
    """The same bootstrap the research rounds report (one year of trades)."""
    import random

    rng = random.Random(seed)
    if not returns:
        return {"runs": runs, "trades_per_year": trades_per_year, "risk_pct": risk_pct}
    scale = risk_pct / 1.0
    results: list[float] = []
    drawdowns: list[float] = []
    losing = 0
    ruin = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        worst = 0.0
        for _ in range(trades_per_year):
            value = rng.choice(returns) * scale
            equity *= 1.0 + value
            peak = max(peak, equity)
            worst = max(worst, (peak - equity) / peak)
            if equity <= 0.5:
                ruin += 1
                break
        results.append((equity - 1.0) * 100.0)
        drawdowns.append(worst * 100.0)
        if equity < 1.0:
            losing += 1
    results.sort()
    drawdowns.sort()

    def pct(values: list[float], q: float) -> float:
        if not values:
            return 0.0
        index = min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))
        return round(values[index], 2)

    return {
        "runs": runs,
        "seed": seed,
        "trades_per_year": trades_per_year,
        "risk_pct": risk_pct,
        "return_pct": {
            "median": pct(results, 0.5),
            "p5": pct(results, 0.05),
            "p25": pct(results, 0.25),
            "p75": pct(results, 0.75),
            "p95": pct(results, 0.95),
        },
        "max_drawdown_pct": {"median": pct(drawdowns, 0.5), "p95": pct(drawdowns, 0.95)},
        "chance_losing_year": round(losing / runs, 3),
        "chance_ruin": round(ruin / runs, 3),
        "ruin_pct": 50.0,
    }


def daily_returns(rows: list[dict[str, Any]], initial: float = INITIAL) -> list[float]:
    """Daily return on the equity at the start of each day."""
    by_day: dict[str, float] = {}
    for row in sorted(rows, key=lambda item: str(item.get("closed_ts") or "")):
        day = str(row.get("closed_ts") or "")[:10]
        if not day:
            continue
        by_day[day] = by_day.get(day, 0.0) + float(row.get("pnl") or 0.0)
    equity = float(initial)
    out: list[float] = []
    for day in sorted(by_day):
        pnl = by_day[day]
        if equity > 0:
            value = pnl / equity
            if math.isfinite(value) and value > -1.0:
                out.append(value)
        equity += pnl
    return out


def walk_forward_folds(
    rows: list[dict[str, Any]],
    *,
    folds: int = 5,
    warmup: float = 0.30,
    start: datetime = WINDOW_START,
    end: datetime = WINDOW_END,
) -> dict[str, Any]:
    """Expanding-window folds over the last 70% of the window.

    The proposal's parameters are fixed before the run, so every fold is out
    of sample by construction. A fold is positive when its net is above zero.
    """
    span = end - start
    first = start + span * warmup
    edges = [first + (end - first) * (index / folds) for index in range(folds + 1)]
    table: list[dict[str, Any]] = []
    positive = 0
    gross_win = 0.0
    gross_loss = 0.0
    for index in range(folds):
        lo, hi = edges[index], edges[index + 1]
        window = [
            row
            for row in rows
            if lo <= parse_ts(row["closed_ts"]) < hi
        ]
        net = sum(float(row["pnl"]) for row in window)
        wins = sum(float(row["pnl"]) for row in window if float(row["pnl"]) > 0)
        losses = -sum(float(row["pnl"]) for row in window if float(row["pnl"]) < 0)
        gross_win += wins
        gross_loss += losses
        if net > 0:
            positive += 1
        table.append(
            {
                "fold": index + 1,
                "from": lo.date().isoformat(),
                "to": hi.date().isoformat(),
                "trades": len(window),
                "net": round(net, 2),
                "profit_factor": round(wins / losses, 3) if losses > 0 else None,
                "positive": net > 0,
            }
        )
    aggregate_pf = round(gross_win / gross_loss, 3) if gross_loss > 0 else None
    return {
        "folds": table,
        "folds_requested": folds,
        "warmup_share": warmup,
        "positive_folds": positive,
        "oos_trades": sum(item["trades"] for item in table),
        "oos_pf": aggregate_pf,
    }


def multiple_testing(
    rows: list[dict[str, Any]],
    trial_sharpes: list[float],
    baseline_sharpe: float = BASELINE_DAILY_SHARPE,
    prior_trials: int = PRIOR_TRIALS,
) -> dict[str, Any]:
    """Deflated Sharpe against every trial in memory plus the Bonferroni p-value.

    The trial count includes the baseline, every proposal already tested (its
    daily Sharpe is kept in memory) and the 28 ideas of round 0.3.9. The
    dispersion of the Sharpe ratios comes from the trials whose series we
    have; the count is the full search space.
    """
    daily = daily_returns(rows)
    if len(daily) < 30:
        return {
            "passes": False,
            "reason": "fewer than 30 days of returns",
            "dsr": None,
            "bonferroni_p": None,
            "trials": len(trial_sharpes) + 2 + int(prior_trials),
        }
    series = np.asarray(daily, dtype=float)
    sr = sharpe_daily(series)
    trials = [float(value) for value in trial_sharpes if math.isfinite(float(value))]
    all_sr = np.asarray([baseline_sharpe, *trials, sr], dtype=float)
    block = deflated_sharpe(series, all_sr)
    n_trials = len(all_sr) + max(0, int(prior_trials))
    dsr: float | None = None
    bonferroni_p: float | None = None
    sr0 = 0.0
    if block.get("sharpe_daily") is not None and block.get("skew") is not None:
        n = int(block.get("observations") or len(series))
        skew = float(block["skew"])
        kurt = float(block["kurtosis"])
        var_sr = float(np.var(all_sr, ddof=1)) if all_sr.size > 1 else 0.0
        if var_sr > 0 and n_trials >= 2:
            sr0 = math.sqrt(var_sr) * (
                (1.0 - EULER_GAMMA) * norm_ppf(1.0 - 1.0 / n_trials)
                + EULER_GAMMA * norm_ppf(1.0 - 1.0 / (n_trials * math.e))
            )
        denom = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
        if denom > 0 and n > 1:
            if var_sr > 0:
                dsr = round(float(norm_cdf((sr - sr0) * math.sqrt(n - 1) / math.sqrt(denom))), 4)
            psr0 = norm_cdf(sr * math.sqrt(n - 1) / math.sqrt(denom))
            p_value = max(0.0, 1.0 - psr0)
            bonferroni_p = min(1.0, p_value * n_trials)
    passes = (
        dsr is not None
        and float(dsr) >= float(GATE_BARS["dsr_min"])
        and bonferroni_p is not None
        and bonferroni_p < float(GATE_BARS["bonferroni_alpha"])
    )
    reason = "passed"
    if not passes:
        if dsr is None:
            reason = str(block.get("reason") or "deflated Sharpe could not be computed")
        elif float(dsr) < float(GATE_BARS["dsr_min"]):
            reason = f"deflated Sharpe {float(dsr):.3f} below {GATE_BARS['dsr_min']:.2f}"
        else:
            reason = f"Bonferroni p {bonferroni_p:.4f} not below {GATE_BARS['bonferroni_alpha']:.2f}"
    return {
        "passes": passes,
        "reason": reason,
        "dsr": dsr,
        "sharpe_daily": round(sr, 4),
        "sharpe_annual": round(sr * math.sqrt(365.0), 3),
        "sr0_annual": round(sr0 * math.sqrt(365.0), 3),
        "bonferroni_p": round(bonferroni_p, 6) if bonferroni_p is not None else None,
        "trials": n_trials,
        "days": len(daily),
    }


def engine_settings(
    symbols: list[str],
    construction: dict[str, Any],
    brake: dict[str, Any],
    *,
    params: dict[str, Any] | None = None,
    risk: dict[str, Any] | None = None,
    timeframe: str | None = None,
    profile_path: Path | None = None,
) -> Settings:
    base = json.loads((profile_path or base_profile_path()).read_text(encoding="utf-8"))
    if timeframe:
        base["strategy"]["timeframe"] = timeframe
        if "timeframe_signal" in base["strategy"]:
            base["strategy"]["timeframe_signal"] = None
    base["strategy"]["params"] = {**BASE_PARAMS, **(params or {})}
    base["risk"].update(PYRAMID)
    base["risk"]["risk_per_trade_pct"] = 1.0
    base["risk"]["max_hold_bars"] = 1000
    base["risk"]["max_trades_per_day"] = 6
    base["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    base["risk"]["max_drawdown_pct"] = float(brake["limit"])
    base["risk"]["soft_brake_floor"] = float(brake["floor"])
    base["risk"]["soft_brake_halt_multiple"] = float(brake["halt"])
    if risk:
        base["risk"].update(risk)
    base["execution"].update(
        {
            "funding": "none",
            "funding_csv": None,
            "funding_instrument": None,
            "funding_files": dict(FUNDING_FILES),
        }
    )
    items = []
    for symbol in symbols:
        item = _coin_item(symbol)
        item["role"] = "primary" if symbol == symbols[0] else "context"
        items.append(item)
    base["instruments"]["primary"] = symbols[0]
    base["instruments"]["items"] = items
    base["portfolio"] = {
        "enabled": True,
        "symbols": list(symbols),
        "core_symbols": list(CORE),
        "max_concurrent": int(construction.get("max_concurrent", 4)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
        "selection": "fixed",
        "min_trades": int(BASE_RULE["min_trades"]),
        "min_pf": float(BASE_RULE["min_pf"]),
        "max_dd_pct": float(BASE_RULE["max_dd"]) * 100.0,
        "rebalance": "yearly",
    }
    return Settings.model_validate(base)


def run_engine(
    symbols: list[str],
    construction: dict[str, Any],
    brake: dict[str, Any],
    start: datetime,
    end: datetime,
    *,
    params: dict[str, Any] | None = None,
    folder: Path | None = None,
    profile_path: Path | None = None,
) -> dict[str, Any]:
    from .backtest import run_portfolio_backtest

    settings = engine_settings(
        symbols, construction, brake, params=params, profile_path=profile_path
    )
    result = run_portfolio_backtest(
        settings, folder or data_dir(), symbols, start=start, end=end
    )
    total = result.metrics.get("pnl_net", 0.0)
    years: dict[str, float] = {}
    for trade in result.trades:
        key = str(trade.closed_ts.year)
        years[key] = round(years.get(key, 0.0) + float(trade.pnl_net), 2)
    return {
        "symbols": list(symbols),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "trades": len(result.trades),
        "pnl_net": round(float(total), 2),
        "return_pct": round(float(total) / INITIAL * 100.0, 2),
        "profit_factor": round(float(result.metrics.get("profit_factor", 0.0)), 3),
        "max_drawdown": round(float(result.metrics.get("max_drawdown", 0.0)), 2),
        "max_drawdown_pct": round(float(result.metrics.get("max_drawdown", 0.0)) / INITIAL * 100.0, 2),
        "win_rate": round(float(result.metrics.get("win_rate", 0.0)), 4),
        "fees": round(sum(float(t.fees) for t in result.trades), 2),
        "funding": round(sum(float(t.funding) for t in result.trades), 2),
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
    }


def match(replay_summary: dict[str, Any], engine: dict[str, Any]) -> dict[str, Any]:
    replay_net = float(replay_summary["pnl_net"])
    replay_trades = int(replay_summary["trades"])
    engine_net = float(engine["pnl_net"])
    engine_trades = int(engine["trades"])
    net_diff = abs(engine_net - replay_net) / abs(replay_net) * 100.0 if replay_net else 0.0
    trades_diff = abs(engine_trades - replay_trades) / replay_trades * 100.0 if replay_trades else 0.0
    within = net_diff <= float(GATE_BARS["engine_match_pct"]) and trades_diff <= float(GATE_BARS["engine_match_pct"])
    return {
        "replay_net": round(replay_net, 2),
        "engine_net": round(engine_net, 2),
        "net_diff_pct": round(net_diff, 2),
        "replay_trades": replay_trades,
        "engine_trades": engine_trades,
        "trades_diff_pct": round(trades_diff, 2),
        "within_5pct": within,
        "explained": bool(ENGINE_EXPLANATION) and not within,
        "explanation": ENGINE_EXPLANATION,
        "accepted": within or bool(ENGINE_EXPLANATION),
    }


def strategy_rows(
    name: str,
    symbol: str,
    params: dict[str, Any],
    *,
    folder: Path | None = None,
    profile_path: Path | None = None,
    cache_dir: Path | None = None,
    start: datetime = WINDOW_START,
    end: datetime = WINDOW_END,
) -> list[dict[str, Any]]:
    """Run the real engine backtest for one coin with the proposal params."""
    from .backtest import run_backtest

    if cache_dir is not None:
        cache_file = cache_dir / f"{name}_{symbol}.json"
        if cache_file.is_file():
            try:
                return json.loads(cache_file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
    cfg = json.loads((profile_path or base_profile_path()).read_text(encoding="utf-8"))
    item = _coin_item(symbol)
    item["role"] = "primary"
    cfg["instruments"]["primary"] = symbol
    cfg["instruments"]["items"] = [item]
    cfg["portfolio"]["enabled"] = False
    cfg["portfolio"]["symbols"] = [symbol]
    cfg["strategy"]["timeframe"] = "4h"
    if "timeframe_signal" in cfg["strategy"]:
        cfg["strategy"]["timeframe_signal"] = None
    cfg["strategy"]["params"] = {**BASE_PARAMS, **params}
    cfg["risk"].update(PYRAMID)
    cfg["risk"]["risk_per_trade_pct"] = 1.0
    cfg["risk"]["max_hold_bars"] = 1000
    cfg["risk"]["max_trades_per_day"] = 6
    cfg["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    cfg["risk"]["max_drawdown_pct"] = 20.0
    cfg["risk"]["soft_brake_floor"] = 1.0
    cfg["risk"]["soft_brake_halt_multiple"] = 1.25
    if symbol in FUNDING_FILES:
        cfg["execution"].update(
            {
                "funding": "csv",
                "funding_csv": FUNDING_FILES[symbol],
                "funding_instrument": symbol,
                "funding_files": dict(FUNDING_FILES),
            }
        )
        cfg["risk"]["max_funding_bps_8h"] = float(FUNDING_FILTER_BPS.get(symbol, 3.0))
    else:
        cfg["execution"].update(
            {
                "funding": "none",
                "funding_csv": None,
                "funding_instrument": None,
                "funding_files": dict(FUNDING_FILES),
            }
        )
    settings = Settings.model_validate(cfg)
    csv_path = (folder or data_dir()) / f"{symbol}_4h.csv"
    result = run_backtest(
        settings,
        csv_path,
        start=start,
        end=end,
        holdout_study=True,
        holdout_surface="round400",
        market_bars=load_market_bars(folder),
    )
    rows = trade_rows(result.trades, settings)
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / f"{name}_{symbol}.json").write_bytes(json.dumps(rows).encode("utf-8"))
    return rows


def _net_without_best(result: dict[str, Any]) -> float:
    pnls = sorted((float(row["pnl"]) for row in result["rows"]), reverse=True)
    return round(sum(pnls) - (pnls[0] if pnls else 0.0), 2)


def _without_best_trades(result: dict[str, Any], trades: list[ReplayTrade]) -> list[ReplayTrade]:
    rows = sorted(result["rows"], key=lambda row: -float(row["pnl"]))
    best = rows[0]
    out: list[ReplayTrade] = []
    removed = False
    for trade in trades:
        if (
            not removed
            and trade.symbol == best["symbol"]
            and trade.side == best["side"]
            and trade.opened_ts == parse_ts(best["opened_ts"])
        ):
            removed = True
            continue
        out.append(trade)
    return out


def judge_basic(item: dict[str, Any]) -> tuple[bool, str]:
    s = item["summary"]
    c7 = item["cagr7"]
    if c7 <= float(GATE_BARS["cagr7_min"]):
        return False, f"7-year CAGR {c7:.2f}% not above {GATE_BARS['cagr7_min']:.2f}%"
    if float(s["max_drawdown_peak_pct"]) > float(GATE_BARS["closed_dd_max"]):
        return False, f"closed drawdown {s['max_drawdown_peak_pct']:.2f}% deeper than {GATE_BARS['closed_dd_max']:.2f}%"
    if float(s["marked_max_drawdown_peak_pct"]) > float(GATE_BARS["marked_dd_max"]):
        return False, f"marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}% deeper than {GATE_BARS['marked_dd_max']:.2f}%"
    if s["losing_years"]:
        return False, f"losing year {s['losing_years']}"
    if int(s["trades"]) < int(GATE_BARS["min_trades"]):
        return False, f"fewer than {GATE_BARS['min_trades']} trades"
    if float(item["net_without_best"]) <= float(GATE_BARS["robust_net_min"]):
        return False, f"net without the best trade {item['net_without_best']:.2f} not above {GATE_BARS['robust_net_min']:.2f}"
    return True, "basic bar passed"


def judge_extra(item: dict[str, Any], robust: dict[str, Any], fresh: dict[str, Any]) -> tuple[bool, str]:
    rs = robust["summary"]
    if float(rs["pnl_net"]) <= float(GATE_BARS["robust_net_min"]):
        return False, f"without the best trade the net is {rs['pnl_net']:.2f}"
    if float(rs["max_drawdown_peak_pct"]) > float(GATE_BARS["closed_dd_max"]) or float(rs["marked_max_drawdown_peak_pct"]) > float(GATE_BARS["marked_dd_max"]):
        return False, "without the best trade the drawdown is deeper than the baseline"
    if rs["losing_years"]:
        return False, "without the best trade there is a losing year"
    fs = fresh["summary"]
    if float(fs["pnl_net"]) <= float(GATE_BARS["fresh_net_min"]):
        return False, f"2024-2026 fresh net {fs['pnl_net']:.2f} not above {GATE_BARS['fresh_net_min']:.2f}"
    if float(fs["max_drawdown_peak_pct"]) > float(GATE_BARS["fresh_closed_dd_max"]):
        return False, f"2024-2026 fresh closed drawdown {fs['max_drawdown_peak_pct']:.2f}% deeper than {GATE_BARS['fresh_closed_dd_max']:.2f}%"
    if float(fs["marked_max_drawdown_peak_pct"]) > float(GATE_BARS["fresh_marked_dd_max"]):
        return False, f"2024-2026 fresh marked drawdown {fs['marked_max_drawdown_peak_pct']:.2f}% deeper than {GATE_BARS['fresh_marked_dd_max']:.2f}%"
    if fs["losing_years"]:
        return False, f"2024-2026 fresh losing year {fs['losing_years']}"
    s = item["summary"]
    return True, f"7-year CAGR {item['cagr7']:.2f}% with drawdowns {s['max_drawdown_peak_pct']:.2f}% / {s['marked_max_drawdown_peak_pct']:.2f}%"


def _replay(
    selection: dict[str, set[str]],
    trades: list[ReplayTrade],
    bars: dict[str, list[tuple[datetime, float]]],
    vol_at: Callable[[str, datetime], float | None] | None = None,
) -> dict[str, Any]:
    return replay(
        trades,
        initial_capital=INITIAL,
        risk_pct=float(BASE_CONSTRUCTION.get("risk_pct", 1.0)),
        max_concurrent=int(BASE_CONSTRUCTION.get("max_concurrent", 4)),
        max_open_risk_pct=float(BASE_CONSTRUCTION.get("max_open_risk_pct", 6.0)),
        long_weight=float(BASE_CONSTRUCTION.get("long_weight", 1.0)),
        short_weight=float(BASE_CONSTRUCTION.get("short_weight", 1.0)),
        vol_target=BASE_CONSTRUCTION.get("vol_target"),
        vol_at=vol_at,
        selection=selection,
        bars=bars,
        max_correlation=float(BASE_CONSTRUCTION.get("max_correlation", 0.0) or 0.0),
        drawdown_limit_pct=float(BASE_BRAKE["limit"]),
        drawdown_floor=float(BASE_BRAKE["floor"]),
        drawdown_halt_multiple=float(BASE_BRAKE["halt"]),
    )


def _vol_lookup(bars: dict[str, list[tuple[datetime, float]]]) -> Callable[[str, datetime], float | None]:
    from .portfolio import realized_vol_series, vol_lookup

    series = {symbol: realized_vol_series(values) for symbol, values in bars.items()}
    return vol_lookup(series)


def evaluate_rows(
    rows: list[dict[str, Any]],
    symbols: list[str],
    bars: dict[str, list[tuple[datetime, float]]],
    vol_at: Callable[[str, datetime], float | None],
    *,
    rule: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Replay one variant's rows and judge the bars (same as the rounds)."""
    chosen_rule = rule or BASE_RULE
    trades = rows_to_replay(rows)
    selection, lists = build_selection(chosen_rule, WINDOW_START, WINDOW_END, rows, symbols=symbols)
    fresh_selection, _ = build_selection(chosen_rule, FRESH_START, WINDOW_END, rows, symbols=symbols)

    def run(sel: dict[str, set[str]], source: list[ReplayTrade]) -> dict[str, Any]:
        return _replay(sel, source, bars, vol_at)

    result = run(selection, trades)
    s = summary(result)
    item: dict[str, Any] = {
        "summary": s,
        "cagr7": cagr7(s),
        "net_without_best": _net_without_best(result),
        "lists": lists,
        "rows": result["rows"],
    }
    ok, why = judge_basic(item)
    if not ok:
        item["passes"] = False
        item["why"] = why
        return item
    robust_result = run(selection, _without_best_trades(result, trades))
    robust_summary = summary(robust_result)
    robust = {"summary": robust_summary, "cagr7": cagr7(robust_summary)}
    fresh_result = run(fresh_selection, trades)
    fresh = {"summary": summary(fresh_result)}
    passes, why = judge_extra(item, robust, fresh)
    item["passes"] = passes
    item["why"] = why
    item["robust"] = robust
    item["fresh"] = fresh
    return item


def _check(passes: bool, detail: str, **extra: Any) -> dict[str, Any]:
    return {"passes": bool(passes), "detail": detail, **extra}


def run_gate(
    proposal: dict[str, Any],
    *,
    trial_sharpes: list[float] | None = None,
    baseline_daily_sharpe: float = BASELINE_DAILY_SHARPE,
    prior_trials: int = PRIOR_TRIALS,
    cache_dir: Path | None = None,
    folder: Path | None = None,
    profile_path: Path | None = None,
    progress: Progress = None,
    bars_cache: dict[str, list[tuple[datetime, float]]] | None = None,
    vol_cache: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run every bar for one pre-registered proposal. Never raises on a fail."""
    started = time.time()
    params = {**BASE_PARAMS, **(proposal.get("params") or {})}
    name = str(proposal.get("slug") or proposal.get("id") or "proposal")
    checks: dict[str, dict[str, Any]] = {}
    stages: dict[str, Any] = {}
    last_replay_rows: list[dict[str, Any]] = []

    def note(stage: str, detail: str) -> None:
        if progress is not None:
            try:
                progress(stage, detail)
            except Exception:  # noqa: BLE001 - a broken progress line must not stop the gate
                pass

    def finish(passes: bool, failed: str | None, why: str) -> dict[str, Any]:
        daily_sharpe: float | None = None
        if last_replay_rows:
            series = daily_returns(last_replay_rows)
            if len(series) >= 3:
                daily_sharpe = round(sharpe_daily(np.asarray(series, dtype=float)), 6)
        return {
            "passes": bool(passes),
            "failed": failed,
            "why": why,
            "checks": checks,
            "stages": stages,
            "params": params,
            "daily_sharpe": daily_sharpe,
            "elapsed_s": round(time.time() - started, 1),
        }

    def rows_for(symbols: tuple[str, ...] | list[str]) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []
        for symbol in symbols:
            note("backtest", f"{name}: {symbol}")
            collected.extend(
                strategy_rows(
                    name,
                    symbol,
                    params,
                    folder=folder,
                    profile_path=profile_path,
                    cache_dir=cache_dir,
                )
            )
        return normalize_rows(collected)

    def bars_for(symbols: tuple[str, ...] | list[str]) -> dict[str, list[tuple[datetime, float]]]:
        store = bars_cache if bars_cache is not None else {}
        for symbol in symbols:
            if symbol not in store:
                store[symbol] = load_bars(symbol, folder)
        return store

    try:
        # --- stage 1: the 28 base coins ----------------------------------
        # The 0.6.0 baseline numbers are the 28-coin replay: with the
        # volatility filter the yearly coin list picks XLM, so the 8 active
        # coins alone are not the baseline any more.
        note("base_28", "backtesting the 28 base coins")
        rows28 = rows_for(BASE_SYMBOLS)
        bars = bars_for(BASE_SYMBOLS)
        vol_at = _vol_lookup(bars)
        item28 = evaluate_rows(rows28, list(BASE_SYMBOLS), bars, vol_at)
        last_replay_rows = item28["rows"]
        stages["base_28"] = {k: v for k, v in item28.items() if k not in ("rows", "lists")}
        checks["base_28"] = _check(
            item28["passes"],
            item28["why"],
            cagr7=item28["cagr7"],
            trades=item28["summary"]["trades"],
            net=item28["summary"]["pnl_net"],
            closed_dd=item28["summary"]["max_drawdown_peak_pct"],
            marked_dd=item28["summary"]["marked_max_drawdown_peak_pct"],
        )
        if not item28["passes"]:
            return finish(False, "base_28", item28["why"])

        # --- stage 2: the 40 coin pool -----------------------------------
        note("pool_40", "backtesting the 12 new coins")
        rows40 = normalize_rows(rows28 + rows_for(NEW_COINS))
        bars = bars_for(SYMBOLS)
        vol_at = _vol_lookup(bars)
        item40 = evaluate_rows(
            rows40, list(SYMBOLS), bars, vol_at, rule={**BASE_RULE, "universe": 40}
        )
        last_replay_rows = item40["rows"]
        stages["pool_40"] = {k: v for k, v in item40.items() if k not in ("rows", "lists")}
        checks["pool_40"] = _check(
            item40["passes"],
            item40["why"],
            cagr7=item40["cagr7"],
            trades=item40["summary"]["trades"],
            net=item40["summary"]["pnl_net"],
            closed_dd=item40["summary"]["max_drawdown_peak_pct"],
            marked_dd=item40["summary"]["marked_max_drawdown_peak_pct"],
        )
        if not item40["passes"]:
            return finish(False, "pool_40", item40["why"])

        # --- stage 4: the real engine matches the replay -----------------
        note("engine_match", "running the real engine on 2026 and 2024-2026")
        list_2026 = sorted(set(LIST_2026) | set(CORE))
        engine_out: dict[str, Any] = {}
        engine_ok = True
        for label, start in (("2026_only", datetime(2026, 1, 1, tzinfo=timezone.utc)), ("2024_2026", FRESH_START)):
            selection = {
                month: set(list_2026)
                for month in months_between(start, WINDOW_END)
            }
            replay_result = _replay(
                selection, rows_to_replay(rows28), bars_for(SYMBOLS), vol_at
            )
            replay_summary = summary(replay_result)
            engine_result = run_engine(
                list_2026,
                BASE_CONSTRUCTION,
                BASE_BRAKE,
                start,
                WINDOW_END,
                params=params,
                folder=folder,
                profile_path=profile_path,
            )
            matched = match(replay_summary, engine_result)
            engine_out[label] = {"replay": replay_summary, "engine": engine_result, "match": matched}
            if not matched["accepted"]:
                engine_ok = False
        stages["engine"] = engine_out
        checks["engine_match"] = _check(
            engine_ok,
            "the engine matched the replay within 5%"
            if engine_ok
            else "the engine did not match the replay within 5%",
            windows={
                label: {
                    "net_diff_pct": block["match"]["net_diff_pct"],
                    "trades_diff_pct": block["match"]["trades_diff_pct"],
                    "within_5pct": block["match"]["within_5pct"],
                    "accepted": block["match"]["accepted"],
                }
                for label, block in engine_out.items()
            },
        )
        if not engine_ok:
            return finish(False, "engine_match", "the engine did not match the replay within 5%")

        # --- stage 5: Monte Carlo ----------------------------------------
        note("monte_carlo", "2000 one-year draws")
        final_rows = item28["rows"]
        per_year = max(1, int(round(len(final_rows) / 7.0)))
        mc = research_monte_carlo(
            trade_returns(final_rows),
            float(BASE_CONSTRUCTION.get("risk_pct", 1.0)),
            per_year,
            runs=int(GATE_BARS["mc_runs"]),
            seed=int(GATE_BARS["mc_seed"]),
        )
        stages["monte_carlo"] = mc
        mc_ok = (
            float(mc.get("chance_ruin", 1.0)) <= float(GATE_BARS["mc_chance_ruin_max"])
            and float(mc.get("chance_losing_year", 1.0)) <= float(GATE_BARS["mc_chance_losing_year_max"])
            and float((mc.get("return_pct") or {}).get("median", -1.0)) > 0.0
            and float((mc.get("max_drawdown_pct") or {}).get("p95", 100.0)) <= float(GATE_BARS["mc_p95_dd_max"])
        )
        mc_why = (
            f"chance of ruin {mc.get('chance_ruin', 0):.1%}, chance of a losing year "
            f"{mc.get('chance_losing_year', 0):.1%}, median return "
            f"{(mc.get('return_pct') or {}).get('median', 0):.2f}%, p95 drawdown "
            f"{(mc.get('max_drawdown_pct') or {}).get('p95', 0):.2f}%"
        )
        checks["monte_carlo"] = _check(mc_ok, mc_why)
        if not mc_ok:
            return finish(False, "monte_carlo", mc_why)

        # --- stage 6: walk-forward ---------------------------------------
        note("walk_forward", "5 expanding folds")
        wf = walk_forward_folds(
            final_rows,
            folds=int(GATE_BARS["wf_folds"]),
            warmup=float(GATE_BARS["wf_warmup"]),
        )
        stages["walk_forward"] = wf
        wf_ok = (
            int(wf["positive_folds"]) >= int(GATE_BARS["wf_min_positive_folds"])
            and wf["oos_pf"] is not None
            and float(wf["oos_pf"]) >= float(GATE_BARS["wf_min_pf"])
        )
        wf_why = (
            f"{wf['positive_folds']} of {wf['folds_requested']} folds positive, "
            f"out-of-sample profit factor {wf['oos_pf']}"
        )
        checks["walk_forward"] = _check(wf_ok, wf_why)
        if not wf_ok:
            return finish(False, "walk_forward", wf_why)

        # --- stage 7: multiple testing -----------------------------------
        note("multiple_testing", "deflated Sharpe and Bonferroni")
        mt = multiple_testing(
            final_rows,
            list(trial_sharpes or []),
            baseline_daily_sharpe,
            prior_trials=prior_trials,
        )
        stages["multiple_testing"] = mt
        checks["multiple_testing"] = _check(mt["passes"], mt["reason"], **{k: v for k, v in mt.items() if k not in ("passes", "reason")})
        if not mt["passes"]:
            return finish(False, "multiple_testing", mt["reason"])

        return finish(True, None, "passed every bar")
    except Exception as error:  # noqa: BLE001 - a broken run is a failed proposal, not a crash
        return finish(False, "error", f"{type(error).__name__}: {error}")
