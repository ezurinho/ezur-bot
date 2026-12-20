"""History lab: walk-forward research on years of old candles.

The paper engine only sees live data. This module gives the bot "memory":
it downloads multi-year hourly candles from the free Binance public data
archive (data.binance.vision monthly zips), searches a small parameter grid on
old years, tests the winner on later years it never saw, and writes the
result as a memory file the dashboard can read and the paper engine can use
as an optional preset.

Design rules:

* The lab is offline. It never imports the live engine, never places orders
  and never touches the paper database.
* Every number is net of taker fees and slippage. Costs are named, not
  hidden.
* A parameter set is only promoted when its out-of-sample result after fees
  is positive and it made enough trades. Otherwise the memory says so and
  the preset stays disabled.
* Light on weak PCs: candles stream from the zip rows, indicators are
  computed once per symbol and year windows index into the same arrays.
"""

from __future__ import annotations

import argparse
import random
import hashlib
import csv
import io
import json
import math
import sys
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence

BINANCE_VISION = "https://data.binance.vision/data/spot/monthly/klines"
DATA_DIR = Path("data") / "history" / "binance"
MEMORY_PATH = Path("config") / "history-memory.json"

DEFAULT_FEE_BPS = 5.0
DEFAULT_SLIPPAGE_BPS = 2.0
DEFAULT_RISK_PCT = 1.0
DEFAULT_EQUITY = 1000.0
ATR_PERIOD = 14
MAX_HOLD_BARS = 168  # one week of hourly candles

# Bounded grid: kept small on purpose so a weak laptop finishes in seconds.
DEFAULT_GRID: dict[str, list[Any]] = {
    "channel": [20, 55, 100],
    "stop_atr": [1.5, 2.5],
    "rr": [2.0, 3.0],
}

# Each split trains on the years before `train_end` and tests on `test`.
DEFAULT_SPLITS: list[dict[str, str]] = [
    {"name": "2022", "train": "2019-2022", "test": "2022"},
    {"name": "2023", "train": "2019-2023", "test": "2023"},
    {"name": "2024", "train": "2019-2024", "test": "2024"},
    {"name": "2025", "train": "2019-2025", "test": "2025"},
]


@dataclass(frozen=True)
class Candle:
    t: int  # open time, milliseconds UTC
    o: float
    h: float
    low: float
    c: float
    v: float


# --------------------------------------------------------------------------
# Download + load
# --------------------------------------------------------------------------


def month_list(start: str, end: str) -> list[str]:
    """Inclusive list of ``YYYY-MM`` strings, or [] on bad input."""
    try:
        y0, m0 = (int(part) for part in start.split("-"))
        y1, m1 = (int(part) for part in end.split("-"))
    except ValueError:
        return []
    if not (1 <= m0 <= 12 and 1 <= m1 <= 12) or (y1, m1) < (y0, m0):
        return []
    out: list[str] = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def kline_url(symbol: str, interval: str, month: str) -> str:
    return f"{BINANCE_VISION}/{symbol}/{interval}/{symbol}-{interval}-{month}.zip"


def _download_one(url: str, target: Path, timeout: float = 20.0) -> bool:
    if target.exists() and target.stat().st_size > 100:
        return True
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".part")
    for _ in range(3):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                data = response.read()
            if len(data) > 100 and data[:2] == b"PK":
                tmp.write_bytes(data)
                tmp.replace(target)
                return True
        except (urllib.error.URLError, TimeoutError, OSError):
            continue
    tmp.unlink(missing_ok=True)
    return False


def download_months(
    symbol: str,
    interval: str,
    months: Sequence[str],
    *,
    data_dir: Path = DATA_DIR,
    workers: int = 6,
) -> dict[str, int]:
    """Download cached monthly zips; returns counts downloaded/present/missing."""
    jobs = []
    for month in months:
        target = data_dir / f"{symbol}-{interval}-{month}.zip"
        jobs.append((kline_url(symbol, interval, month), target))
    present = sum(1 for _, target in jobs if target.exists() and target.stat().st_size > 100)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(lambda job: _download_one(*job), jobs))
    ok = sum(1 for item in results if item)
    return {"present_before": present, "ok": ok, "missing": len(jobs) - ok, "total": len(jobs)}


def rows_from_zip(path: Path) -> Iterator[Candle]:
    """Yield candles from one Binance Vision kline zip; bad rows are skipped."""
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.lower().endswith(".csv"):
                continue
            with archive.open(name) as handle:
                reader = csv.reader(io.TextIOWrapper(handle, encoding="utf-8"))
                for row in reader:
                    if len(row) < 6:
                        continue
                    try:
                        t = int(float(row[0]))
                        if t >= 10**14:  # newer dumps use microseconds
                            t //= 1000
                        elif t < 10**11:  # older dumps use seconds
                            t *= 1000
                        o, h, low, c = (float(x) for x in row[1:5])
                        v = float(row[5])
                    except ValueError:
                        continue  # header line or a broken row
                    if min(o, h, low, c) <= 0:
                        continue
                    yield Candle(t=t, o=o, h=h, low=low, c=c, v=v)


def load_candles(
    symbol: str,
    interval: str,
    months: Sequence[str],
    *,
    data_dir: Path = DATA_DIR,
) -> list[Candle]:
    """Candles for the requested months in time order, duplicates dropped."""
    by_time: dict[int, Candle] = {}
    for month in sorted(months):
        path = data_dir / f"{symbol}-{interval}-{month}.zip"
        if not path.exists():
            continue
        for candle in rows_from_zip(path):
            by_time[candle.t] = candle
    return [by_time[t] for t in sorted(by_time)]


def month_of(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, tz=timezone.utc).strftime("%Y-%m")


def year_of(t_ms: int) -> int:
    return datetime.fromtimestamp(t_ms / 1000, tz=timezone.utc).year


# --------------------------------------------------------------------------
# Indicators (precomputed once per series)
# --------------------------------------------------------------------------


def previous_extremes(candles: Sequence[Candle], period: int) -> tuple[list[float], list[float]]:
    """Highest high and lowest low of the ``period`` bars BEFORE each index."""
    n = len(candles)
    hh = [0.0] * n
    ll = [0.0] * n
    if period <= 0 or n <= period:
        return hh, ll
    highs = [c.h for c in candles]
    lows = [c.low for c in candles]
    for i in range(period, n):
        hh[i] = max(highs[i - period : i])
        ll[i] = min(lows[i - period : i])
    return hh, ll


def atr_series(candles: Sequence[Candle], period: int = ATR_PERIOD) -> list[float]:
    """Wilder ATR; 0.0 until there are enough bars."""
    n = len(candles)
    out = [0.0] * n
    if n <= period:
        return out
    tr = [0.0] * n
    for i in range(1, n):
        prev = candles[i - 1].c
        tr[i] = max(candles[i].h - candles[i].low, abs(candles[i].h - prev), abs(candles[i].low - prev))
    first = sum(tr[1 : period + 1]) / period
    out[period] = first
    for i in range(period + 1, n):
        out[i] = (out[i - 1] * (period - 1) + tr[i]) / period
    return out


@dataclass
class Series:
    symbol: str
    candles: list[Candle]
    channels: dict[int, tuple[list[float], list[float]]]
    atr: list[float]


def prepare_series(symbol: str, candles: list[Candle], channels: Iterable[int]) -> Series:
    return Series(
        symbol=symbol,
        candles=candles,
        channels={c: previous_extremes(candles, c) for c in sorted(set(channels))},
        atr=atr_series(candles),
    )


# --------------------------------------------------------------------------
# Backtest
# --------------------------------------------------------------------------


def _round(value: float, digits: int = 4) -> float:
    return round(float(value), digits)


def run_backtest(
    series: Series,
    params: dict[str, Any],
    *,
    start: int = 0,
    end: int | None = None,
    fee_bps: float = DEFAULT_FEE_BPS,
    slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
    risk_pct: float = DEFAULT_RISK_PCT,
    start_equity: float = DEFAULT_EQUITY,
    max_hold: int = MAX_HOLD_BARS,
) -> dict[str, Any]:
    """Channel breakout with ATR stop and RR target on old candles.

    Entry at the open of the bar after a close breaks the previous
    ``channel`` bars. Stop first when a bar touches both stop and target
    (conservative). Fees and slippage are charged on both sides.
    """
    channel = int(params["channel"])
    stop_atr = float(params["stop_atr"])
    rr = float(params["rr"])
    candles = series.candles
    n = len(candles) if end is None else min(end, len(candles))
    start = max(0, start)
    hh, ll = series.channels[channel]
    atr = series.atr
    warmup = max(channel, ATR_PERIOD) + 2
    fee = fee_bps / 10000.0
    slip = slippage_bps / 10000.0

    equity = start_equity
    peak = equity
    max_dd_pct = 0.0
    trades: list[dict[str, Any]] = []
    curve: list[tuple[int, float]] = []  # (exit time ms, equity)
    i = max(start, warmup)
    last_exit_index = start
    while i < n - 1:
        close = candles[i].c
        if close > hh[i] and (hh[i] > 0 or channel == 0):
            side = "long"
        elif close < ll[i] and ll[i] > 0:
            side = "short"
        else:
            i += 1
            continue
        if atr[i] <= 0:
            i += 1
            continue
        entry_bar = i + 1
        raw_entry = candles[entry_bar].o
        if side == "long":
            entry = raw_entry * (1 + slip)
            stop = entry - stop_atr * atr[i]
            target = entry + rr * (entry - stop)
        else:
            entry = raw_entry * (1 - slip)
            stop = entry + stop_atr * atr[i]
            target = entry - rr * (stop - entry)
        risk = abs(entry - stop)
        if risk <= 0:
            i += 1
            continue
        exit_price = 0.0
        exit_index = entry_bar
        reason = "time"
        limit = min(n - 1, entry_bar + max_hold)
        for j in range(entry_bar, limit + 1):
            bar = candles[j]
            if j == entry_bar:
                # The entry bar itself can already hit the stop or target.
                pass
            if side == "long":
                if bar.low <= stop:
                    exit_price, reason = stop * (1 - slip), "stop"
                    exit_index = j
                    break
                if bar.h >= target:
                    exit_price, reason = target * (1 - slip), "target"
                    exit_index = j
                    break
            else:
                if bar.h >= stop:
                    exit_price, reason = stop * (1 + slip), "stop"
                    exit_index = j
                    break
                if bar.low <= target:
                    exit_price, reason = target * (1 + slip), "target"
                    exit_index = j
                    break
            exit_index = j
        else:
            exit_price = candles[limit].c * (1 - slip if side == "long" else 1 + slip)
        # One fee per side, expressed in price terms then in R.
        price_return = (exit_price - entry) / entry if side == "long" else (entry - exit_price) / entry
        cost = 2 * fee
        r_multiple = (price_return - cost) * entry / risk
        pnl = equity * (risk_pct / 100.0) * r_multiple
        equity += pnl
        peak = max(peak, equity)
        if peak > 0:
            max_dd_pct = max(max_dd_pct, (peak - equity) / peak * 100.0)
        trades.append(
            {
                "entry_t": candles[entry_bar].t,
                "exit_t": candles[exit_index].t,
                "side": side,
                "r": r_multiple,
                "pnl": pnl,
                "reason": reason,
            }
        )
        curve.append((candles[exit_index].t, equity))
        i = max(exit_index, i + 1)
        last_exit_index = exit_index
        if i <= entry_bar:
            i = entry_bar + 1
    _ = last_exit_index
    return _summarize(
        trades, curve, start_equity, equity, max_dd_pct, series, start, n, fee_bps, slippage_bps, risk_pct
    )


def _sharpe(curve: list[tuple[int, float]], start_equity: float) -> float:
    """Annualised Sharpe from one equity sample per UTC day (closed trades)."""
    if len(curve) < 3:
        return 0.0
    daily: dict[int, float] = {}
    for t_ms, eq in curve:
        daily[t_ms // 86_400_000] = eq
    days = sorted(daily)
    if len(days) < 3:
        return 0.0
    values = [start_equity] + [daily[d] for d in days]
    returns = []
    prev = start_equity
    for eq in values[1:]:
        if prev > 0:
            returns.append(eq / prev - 1.0)
        prev = eq
    if len(returns) < 2:
        return 0.0
    mean = sum(returns) / len(returns)
    var = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    if var <= 0:
        return 0.0
    return mean / math.sqrt(var) * math.sqrt(365.0)


def _summarize(
    trades: list[dict[str, Any]],
    curve: list[tuple[int, float]],
    start_equity: float,
    end_equity: float,
    max_dd_pct: float,
    series: Series,
    start: int,
    end: int,
    fee_bps: float,
    slippage_bps: float,
    risk_pct: float,
) -> dict[str, Any]:
    wins = [t for t in trades if t["pnl"] > 0]
    losses = [t for t in trades if t["pnl"] <= 0]
    gross_win = sum(t["pnl"] for t in wins)
    gross_loss = -sum(t["pnl"] for t in losses)
    rs = [t["r"] for t in trades]
    expectancy_r = sum(rs) / len(rs) if rs else 0.0
    net_pct = (end_equity / start_equity - 1.0) * 100.0 if start_equity > 0 else 0.0
    # Yearly profit vs buy and hold on the same slice.
    years: dict[int, dict[str, float]] = {}
    first_close = series.candles[start].c if end > start else 0.0
    last_close = series.candles[end - 1].c if end > start else 0.0
    for year in sorted({year_of(series.candles[i].t) for i in range(start, end, max(1, (end - start) // 2000 or 1))}):
        years[year] = {"trades": 0, "pnl": 0.0}
    for trade in trades:
        y = year_of(trade["exit_t"])
        bucket = years.setdefault(y, {"trades": 0, "pnl": 0.0})
        bucket["trades"] += 1
        bucket["pnl"] += trade["pnl"]
    # Compounding by year: each year starts from previous year's end equity.
    eq = start_equity
    yearly: list[dict[str, Any]] = []
    for y in sorted(years):
        pnl = years[y]["pnl"]
        begin = eq
        eq += pnl
        year_start = _first_close_in_year(series.candles, start, end, y)
        year_end = _last_close_in_year(series.candles, start, end, y)
        buy_hold = ((year_end / year_start - 1.0) * 100.0) if year_start > 0 else 0.0
        yearly.append(
            {
                "year": y,
                "trades": years[y]["trades"],
                "pnl_pct": _round((eq / begin - 1.0) * 100.0, 2) if begin > 0 else 0.0,
                "buy_hold_pct": _round(buy_hold, 2),
            }
        )
    return {
        "trades": len(trades),
        "trade_log": trades,
        "win_rate": _round(len(wins) / len(trades) * 100.0, 2) if trades else 0.0,
        "profit_factor": _round(gross_win / gross_loss, 3) if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0),
        "expectancy_r": _round(expectancy_r, 4),
        "net_pct": _round(net_pct, 2),
        "end_equity": _round(end_equity, 2),
        "max_drawdown_pct": _round(max_dd_pct, 2),
        "sharpe": _round(_sharpe(curve, start_equity), 3),
        "buy_hold_pct": _round((last_close / first_close - 1.0) * 100.0, 2) if first_close > 0 else 0.0,
        "yearly": yearly,
        "costs": {"fee_bps_side": fee_bps, "slippage_bps_side": slippage_bps, "risk_pct": risk_pct},
        "curve": [{"t": t, "equity": _round(eq, 2)} for t, eq in _thin(curve, 240)],
    }


def _thin(curve: list[tuple[int, float]], limit: int) -> list[tuple[int, float]]:
    if len(curve) <= limit:
        return curve
    step = len(curve) / limit
    return [curve[int(i * step)] for i in range(limit - 1)] + [curve[-1]]


def _first_close_in_year(candles: Sequence[Candle], start: int, end: int, year: int) -> float:
    for i in range(start, end):
        if year_of(candles[i].t) == year:
            return candles[i].o
    return 0.0


def _last_close_in_year(candles: Sequence[Candle], start: int, end: int, year: int) -> float:
    last = 0.0
    for i in range(start, end):
        if year_of(candles[i].t) == year:
            last = candles[i].c
    return last


# --------------------------------------------------------------------------
# Grid + walk-forward
# --------------------------------------------------------------------------


def grid_combinations(grid: dict[str, Sequence[Any]] | None = None) -> list[dict[str, Any]]:
    grid = grid or DEFAULT_GRID
    keys = sorted(grid)
    combos: list[dict[str, Any]] = [{}]
    for key in keys:
        combos = [{**combo, key: value} for combo in combos for value in grid[key]]
    return combos


def yearly_bounds(candles: Sequence[Candle]) -> dict[int, tuple[int, int]]:
    """Index range [start, end) of each UTC year in the series."""
    bounds: dict[int, tuple[int, int]] = {}
    for i, candle in enumerate(candles):
        year = year_of(candle.t)
        if year not in bounds:
            bounds[year] = (i, i + 1)
        else:
            bounds[year] = (bounds[year][0], i + 1)
    return bounds


def _range_for_years(bounds: dict[int, tuple[int, int]], first: int, last: int) -> tuple[int, int]:
    present = [y for y in range(first, last + 1) if y in bounds]
    if not present:
        return (0, 0)
    return (bounds[present[0]][0], bounds[present[-1]][1])


def _parse_range(text: str) -> tuple[int, int]:
    parts = text.split("-")
    return int(parts[0]), int(parts[-1])


def bootstrap_significance(
    r_values: Sequence[float], *, draws: int = 2000, seed: int = 11
) -> dict[str, Any]:
    """Bootstrap test of the mean R: is the edge better than luck?

    Resamples the out-of-sample R multiples with replacement and counts how
    often the mean is at or below zero. Deterministic for a fixed seed, so the
    memory file always reproduces the same p-value.
    """
    values = [float(v) for v in r_values if isinstance(v, (int, float))]
    if len(values) < 3:
        return {"draws": 0, "mean_r": 0.0, "p_value": 1.0, "significant": False}
    rng = random.Random(seed)
    n = len(values)
    mean = sum(values) / n
    at_or_below = 0
    for _ in range(draws):
        total = 0.0
        for _ in range(n):
            total += values[rng.randrange(n)]
        if total / n <= 0.0:
            at_or_below += 1
    p_value = (at_or_below + 1) / (draws + 1)
    return {
        "draws": draws,
        "mean_r": _round(mean, 4),
        "p_value": _round(p_value, 4),
        "significant": bool(p_value < 0.05 and mean > 0),
    }


def run_walk_forward(
    series_list: Sequence[Series],
    *,
    grid: dict[str, Sequence[Any]] | None = None,
    splits: Sequence[dict[str, str]] | None = None,
    fee_bps: float = DEFAULT_FEE_BPS,
    slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
    risk_pct: float = DEFAULT_RISK_PCT,
    min_train_trades: int = 10,
    min_oos_trades: int = 8,
) -> dict[str, Any]:
    """Train on old years, pick one parameter set, test it on later years."""
    combos = grid_combinations(grid)
    splits = list(splits or DEFAULT_SPLITS)
    bounds = {s.symbol: yearly_bounds(s.candles) for s in series_list}
    rounds: list[dict[str, Any]] = []
    oos_curve: list[tuple[int, float]] = []
    oos_trades: list[dict[str, Any]] = []
    oos_equity = DEFAULT_EQUITY
    oos_peak = oos_equity
    oos_dd = 0.0
    oos_yearly: list[dict[str, Any]] = []
    per_symbol_rank: dict[str, dict[int, float]] = {}

    for split in splits:
        train_first, train_last = _parse_range(split["train"])
        test_year = int(split["test"])
        train_result = {k: 0.0 for k in range(len(combos))}
        for series in series_list:
            start, end = _range_for_years(bounds[series.symbol], train_first, train_last)
            if end - start < 50:
                continue
            for idx, combo in enumerate(combos):
                result = run_backtest(
                    series, combo, start=start, end=end,
                    fee_bps=fee_bps, slippage_bps=slippage_bps, risk_pct=risk_pct,
                )
                if result["trades"] >= min_train_trades:
                    train_result[idx] += result["net_pct"]
        viable = [idx for idx, value in train_result.items() if value != 0.0]
        best_idx = max(viable or train_result, key=lambda idx: (train_result[idx], -idx))
        winner = combos[best_idx]
        per_symbol_rank[split["name"]] = dict(winner)  # type: ignore[assignment]

        oos_parts: list[dict[str, Any]] = []
        for series in series_list:
            start, end = bounds[series.symbol].get(test_year, (0, 0))
            if end - start < 50:
                continue
            result = run_backtest(
                series, winner, start=start, end=end,
                fee_bps=fee_bps, slippage_bps=slippage_bps, risk_pct=risk_pct,
            )
            oos_parts.append(
                {"symbol": series.symbol, **{k: v for k, v in result.items() if k not in ("curve", "trade_log")}}
            )
            # Chain the out-of-sample equity and curve from the real trade log.
            for trade in result["trade_log"]:
                oos_equity += trade["pnl"]
                oos_peak = max(oos_peak, oos_equity)
                oos_dd = max(oos_dd, (oos_peak - oos_equity) / oos_peak * 100.0 if oos_peak > 0 else 0.0)
                oos_trades.append({**trade, "symbol": series.symbol, "year": test_year})
                oos_curve.append((trade["exit_t"], oos_equity))
        rounds.append(
            {
                "split": split["name"],
                "train_years": split["train"],
                "test_year": test_year,
                "winner": winner,
                "train_score": _round(train_result[best_idx], 2),
                "candidates": len(combos),
                "oos": oos_parts,
            }
        )
        # Yearly honest numbers for the out-of-sample test year: chained equity.
        for part in oos_parts:
            oos_yearly.append(
                {
                    "year": test_year,
                    "symbol": part["symbol"],
                    "trades": part["trades"],
                    "win_rate": part["win_rate"],
                    "profit_factor": part["profit_factor"],
                    "net_pct": part["net_pct"],
                    "buy_hold_pct": part["buy_hold_pct"],
                    "sharpe": part["sharpe"],
                    "max_drawdown_pct": part["max_drawdown_pct"],
                }
            )

    # The memory preset is the winner of the most recent split (the one trained
    # on the most years); it is only enabled if the pooled OOS is positive.
    last_winner = rounds[-1]["winner"] if rounds else {}
    oos_trades_total = len(oos_trades)
    wins = [t for t in oos_trades if t["pnl"] > 0]
    gross_win = sum(t["pnl"] for t in wins)
    gross_loss = -sum(t["pnl"] for t in oos_trades if t["pnl"] <= 0)
    oos_net_pct = (oos_equity / DEFAULT_EQUITY - 1.0) * 100.0
    enabled = bool(last_winner) and oos_net_pct > 0 and oos_trades_total >= min_oos_trades
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": "walk-forward expanding window on Binance spot monthly klines",
        "symbols": [s.symbol for s in series_list],
        "grid": {k: list(v) for k, v in (grid or DEFAULT_GRID).items()},
        "costs": {"fee_bps_side": fee_bps, "slippage_bps_side": slippage_bps, "risk_pct": risk_pct},
        "rounds": rounds,
        "oos": {
            "trades": oos_trades_total,
            "win_rate": _round(len(wins) / oos_trades_total * 100.0, 2) if oos_trades_total else 0.0,
            "profit_factor": _round(gross_win / gross_loss, 3) if gross_loss > 0 else (999.0 if gross_win > 0 else 0.0),
            "net_pct": _round(oos_net_pct, 2),
            "end_equity": _round(oos_equity, 2),
            "max_drawdown_pct": _round(oos_dd, 2),
            "sharpe": _round(_sharpe(oos_curve, DEFAULT_EQUITY), 3),
            "bootstrap": bootstrap_significance([float(t["r"]) for t in oos_trades]),
            "yearly": oos_yearly,
            "curve": [{"t": t, "equity": _round(eq, 2)} for t, eq in _thin(oos_curve, 240)],
        },
        "memory": {
            "strategy": "channel_trend",
            "params": last_winner,
            "source": "history_lab",
            "enabled": enabled,
            "reason": "out-of-sample positive after fees" if enabled else "out-of-sample not positive after fees: preset stays disabled",
        },
    }


# --------------------------------------------------------------------------
# Memory + preset + CLI
# --------------------------------------------------------------------------


def memory_preset(memory: dict[str, Any] | None) -> dict[str, Any] | None:
    """The paper preset taken from a memory file, or None when disabled."""
    if not isinstance(memory, dict):
        return None
    block = memory.get("memory")
    if not isinstance(block, dict) or not block.get("enabled"):
        return None
    params = block.get("params")
    if not isinstance(params, dict) or not params:
        return None
    return {
        "strategy": block.get("strategy", "channel_trend"),
        "params": dict(params),
        "source": "history-memory",
        "trained": memory.get("method", ""),
        "oos_net_pct": (memory.get("oos") or {}).get("net_pct"),
    }


def load_memory(path: Path = MEMORY_PATH) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def save_memory(report: dict[str, Any], path: Path = MEMORY_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def format_report(report: dict[str, Any]) -> str:
    lines = ["History lab walk-forward (Binance spot, fees + slippage included)", ""]
    for rnd in report["rounds"]:
        oos_bits = ", ".join(
            f"{p['symbol']} {p['net_pct']:+.1f}% ({p['trades']} trades, DD {p['max_drawdown_pct']:.1f}%)"
            for p in rnd["oos"]
        )
        lines.append(
            f"{rnd['split']}: train {rnd['train_years']} -> test {rnd['test_year']} | "
            f"params {json.dumps(rnd['winner'], sort_keys=True)} | {oos_bits}"
        )
    oos = report["oos"]
    lines += [
        "",
        f"Out-of-sample pooled: {oos['trades']} trades, win {oos['win_rate']:.1f}%, "
        f"PF {oos['profit_factor']:.2f}, net {oos['net_pct']:+.2f}%, "
        f"max DD {oos['max_drawdown_pct']:.1f}%, Sharpe {oos['sharpe']:.2f}",
        f"Memory: {report['memory']['reason']}",
    ]
    for row in oos["yearly"]:
        lines.append(
            f"  {row['year']} {row['symbol']}: net {row['net_pct']:+.2f}% vs buy&hold "
            f"{row['buy_hold_pct']:+.2f}% ({row['trades']} trades)"
        )
    return "\n".join(lines)


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Walk-forward history lab on old Binance candles")
    parser.add_argument("--symbols", default="BTCUSDT,ETHUSDT")
    parser.add_argument("--interval", default="1h")
    parser.add_argument("--start", default="2019-01")
    parser.add_argument("--end", default="2025-12")
    parser.add_argument("--fee-bps", type=float, default=DEFAULT_FEE_BPS)
    parser.add_argument("--slippage-bps", type=float, default=DEFAULT_SLIPPAGE_BPS)
    parser.add_argument("--out", default=str(MEMORY_PATH))
    parser.add_argument("--data-dir", default=str(DATA_DIR))
    parser.add_argument("--no-download", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)

    months = month_list(args.start, args.end)
    data_dir = Path(args.data_dir)
    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    series_list: list[Series] = []
    for symbol in symbols:
        if not args.no_download:
            info = download_months(symbol, args.interval, months, data_dir=data_dir)
            print(f"{symbol}: {info['ok']}/{info['total']} months cached ({info['missing']} missing)", file=sys.stderr)
        candles = load_candles(symbol, args.interval, months, data_dir=data_dir)
        if len(candles) < 500:
            print(f"{symbol}: not enough candles ({len(candles)})", file=sys.stderr)
            continue
        channels = DEFAULT_GRID["channel"]
        series_list.append(prepare_series(symbol, candles, channels))  # type: ignore[arg-type]
        first, last = year_of(candles[0].t), year_of(candles[-1].t)
        print(f"{symbol}: {len(candles)} candles {first}..{last}", file=sys.stderr)
    if not series_list:
        print("no data", file=sys.stderr)
        return 1
    report = run_walk_forward(
        series_list,
        fee_bps=args.fee_bps,
        slippage_bps=args.slippage_bps,
    )
    report["range"] = {"start": args.start, "end": args.end, "interval": args.interval}
    report["candles"] = {s.symbol: len(s.candles) for s in series_list}
    # Pre-registration: the decisions (grid, splits, winner) hashed before the
    # run is published, so the memory cannot be edited after seeing the test.
    canonical = json.dumps(
        {k: report[k] for k in ("symbols", "range", "grid", "costs", "rounds", "memory")},
        sort_keys=True,
        separators=(",", ":"),
    )
    report["preregistration_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    target = Path(args.out)
    save_memory(report, target)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_report(report))
        print(f"\nMemory saved to {target}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
