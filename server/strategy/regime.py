"""Market regime helpers computed from the bars the engine already keeps.

Pure functions over the candles: no network, no state. The strategy filters
and the journal features read the same numbers, so the research and the live
engine agree.

- ``market_breadth_pct``: share of the symbols whose close at or before
  ``when`` sits above their SMA(200), in percent. Needs at least two symbols
  with enough bars; otherwise None.
- ``ethbtc_regime``: "above" when the ETH/BTC close at or before ``when`` is
  above its SMA(200), "below" when it is below, None when the bars are missing.
- ``btc_vol_percentile``: percentile (0..100) of BTC's 30-day realized
  volatility at ``when`` against the last 365 days of the same measure.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from datetime import date, datetime, timezone

from ..models import Bar

SMA_BARS = 200
VOL_DAYS = 30
VOL_LOOKBACK_DAYS = 365
MIN_HISTORY = 60
# Days of bars the engine needs so the percentile sees a full year of volatility.
VOL_WARMUP_DAYS = VOL_LOOKBACK_DAYS + VOL_DAYS + 5

_STAMP_CACHE: dict[tuple, list[datetime]] = {}
_STAMP_CACHE_MAX = 16


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _bars_key(bars: list[Bar]) -> tuple:
    if not bars:
        return (0, None, None, None, None, None, None)
    middle = bars[len(bars) // 2]
    return (len(bars), bars[0].t, bars[-1].t, middle.t, bars[0].c, bars[-1].c, middle.c)


def _stamps(bars: list[Bar]) -> list[datetime]:
    key = _bars_key(bars)
    cached = _STAMP_CACHE.get(key)
    if cached is not None:
        return cached
    stamps = [_utc(bar.t) for bar in bars]
    if len(_STAMP_CACHE) >= _STAMP_CACHE_MAX:
        _STAMP_CACHE.clear()
    _STAMP_CACHE[key] = stamps
    return stamps


def _slice(bars: list[Bar] | None, when: datetime | None) -> list[Bar]:
    if not bars or when is None:
        return []
    target = _utc(when)
    stamps = _stamps(bars)
    index = bisect_right(stamps, target)
    return bars[:index]


def market_breadth_pct(
    bars_by_symbol: dict[str, list[Bar]] | None,
    when: datetime | None,
    sma_bars: int = SMA_BARS,
) -> float | None:
    """Share of the symbols above their SMA(200) at ``when``, in percent."""
    if not bars_by_symbol or when is None:
        return None
    above = 0
    total = 0
    for bars in bars_by_symbol.values():
        window = _slice(bars, when)
        if len(window) < sma_bars:
            continue
        closes = [float(bar.c) for bar in window[-sma_bars:]]
        tide = sum(closes) / len(closes)
        if tide <= 0:
            continue
        total += 1
        if closes[-1] > tide:
            above += 1
    if total < 2:
        return None
    return round(100.0 * above / total, 1)


def ethbtc_regime(
    bars_by_symbol: dict[str, list[Bar]] | None,
    when: datetime | None,
    sma_bars: int = SMA_BARS,
) -> str | None:
    """ETH/BTC against its SMA(200) at ``when``: "above", "below" or None."""
    if not bars_by_symbol or when is None:
        return None
    eth = _slice(bars_by_symbol.get("ETH"), when)
    btc = _slice(bars_by_symbol.get("BTC"), when)
    if len(eth) < sma_bars or len(btc) < sma_bars:
        return None
    btc_close = {_utc(bar.t): float(bar.c) for bar in btc}
    ratios: list[float] = []
    for bar in eth:
        close = btc_close.get(_utc(bar.t))
        if close and close > 0 and bar.c > 0:
            ratios.append(float(bar.c) / close)
    if len(ratios) < sma_bars:
        return None
    tide = sum(ratios[-sma_bars:]) / sma_bars
    if tide <= 0:
        return None
    return "above" if ratios[-1] > tide else "below"


def _daily_closes(bars: list[Bar]) -> list[tuple[date, float]]:
    closes: dict[date, float] = {}
    for bar, stamp in zip(bars, _stamps(bars), strict=True):
        if stamp is not None:
            closes[stamp.date()] = float(bar.c)
    return sorted(closes.items())


_VOL_CACHE: dict[tuple, tuple[list[tuple[date, float]], list[tuple[date, float]]]] = {}
_VOL_CACHE_MAX = 8


def _vol_series(btc_bars: list[Bar]) -> tuple[list[tuple[date, float]], list[tuple[date, float]]]:
    key = _bars_key(btc_bars)
    cached = _VOL_CACHE.get(key)
    if cached is not None:
        return cached
    days = _daily_closes(btc_bars)
    returns: list[float | None] = [None]
    for index in range(1, len(days)):
        prev_day, prev_close = days[index - 1]
        day, close = days[index]
        if (day - prev_day).days != 1 or prev_close <= 0:
            returns.append(None)
        else:
            returns.append(close / prev_close - 1.0)
    series: list[tuple[date, float]] = []
    for index in range(VOL_DAYS - 1, len(days)):
        chunk = returns[index - VOL_DAYS + 1 : index + 1]
        if any(value is None for value in chunk):
            continue
        values = [float(value) for value in chunk]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / len(values)
        series.append((days[index][0], math.sqrt(variance) * math.sqrt(365.0) * 100.0))
    if len(_VOL_CACHE) >= _VOL_CACHE_MAX:
        _VOL_CACHE.clear()
    _VOL_CACHE[key] = (days, series)
    return days, series


def btc_vol_percentile(
    btc_bars: list[Bar] | None,
    when: datetime | None,
    lookback_days: int = VOL_LOOKBACK_DAYS,
    vol_days: int = VOL_DAYS,
) -> float | None:
    """Percentile (0..100) of BTC's 30-day realized volatility at ``when``."""
    if not btc_bars or when is None:
        return None
    stamps = _stamps(btc_bars)
    index = bisect_right(stamps, _utc(when))
    if index < 2:
        return None
    last = btc_bars[index - 1]
    last_day = _utc(last.t).date()
    days, series = _vol_series(btc_bars)
    if len(days) < vol_days + 2 or len(series) < MIN_HISTORY:
        return None
    day_list = [day for day, _ in days]
    index = bisect_right(day_list, last_day) - 1
    if index < vol_days:
        return None
    start = index - vol_days
    closes = [close for _, close in days[start : index + 1]]
    closes[-1] = float(last.c)
    returns: list[float] = []
    for offset in range(1, len(closes)):
        prev_day = days[start + offset - 1][0]
        day = days[start + offset][0]
        if (day - prev_day).days != 1 or closes[offset - 1] <= 0:
            return None
        returns.append(closes[offset] / closes[offset - 1] - 1.0)
    recent = returns[-vol_days:]
    if len(recent) < vol_days:
        return None
    mean = sum(recent) / len(recent)
    variance = sum((value - mean) ** 2 for value in recent) / len(recent)
    current = math.sqrt(variance) * math.sqrt(365.0) * 100.0
    history = [value for day, value in series if day <= last_day and (last_day - day).days <= lookback_days]
    if len(history) < MIN_HISTORY:
        return None
    below = sum(1 for value in history if value <= current)
    return round(100.0 * below / len(history), 1)
