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

_STAMP_CACHE: dict[int, tuple[list[Bar], list[datetime], datetime, datetime]] = {}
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
    """UTC stamps of the bars, cached across the live list growing or sliding."""
    if not bars:
        return []
    key = id(bars)
    entry = _STAMP_CACHE.get(key)
    if entry is not None and entry[0] is bars:
        stamps = entry[1]
        if len(stamps) == len(bars) and stamps[0] == _utc(bars[0].t) and stamps[-1] == _utc(bars[-1].t):
            return stamps
        if len(stamps) + 1 == len(bars) and stamps[0] == _utc(bars[0].t) and stamps[-1] == _utc(bars[-2].t):
            stamps.append(_utc(bars[-1].t))
            _STAMP_CACHE[key] = (bars, stamps, stamps[0], stamps[-1])
            return stamps
        if (
            len(stamps) == len(bars)
            and len(stamps) > 1
            and stamps[1] == _utc(bars[0].t)
            and stamps[-1] == _utc(bars[-2].t)
        ):
            stamps = stamps[1:] + [_utc(bars[-1].t)]
            _STAMP_CACHE[key] = (bars, stamps, stamps[0], stamps[-1])
            return stamps
    stamps = [_utc(bar.t) for bar in bars]
    if len(_STAMP_CACHE) >= _STAMP_CACHE_MAX:
        _STAMP_CACHE.clear()
    _STAMP_CACHE[key] = (bars, stamps, stamps[0], stamps[-1])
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


CORR_MIN_DAYS = 20


def daily_correlation(
    left_bars: list[Bar] | None,
    right_bars: list[Bar] | None,
    when: datetime | None,
    days: int = 30,
) -> float | None:
    """Correlation of daily returns over the last ``days`` days at or before ``when``."""
    if not left_bars or not right_bars or when is None or days <= 0:
        return None
    left = dict(_daily_closes(_slice(left_bars, when)))
    right = dict(_daily_closes(_slice(right_bars, when)))
    common = sorted(day for day in left if day in right)
    if len(common) < CORR_MIN_DAYS + 1:
        return None
    xs: list[float] = []
    ys: list[float] = []
    for index in range(1, len(common)):
        if (common[index] - common[index - 1]).days != 1:
            continue
        prev_x = left[common[index - 1]]
        prev_y = right[common[index - 1]]
        if prev_x > 0 and prev_y > 0:
            xs.append(left[common[index]] / prev_x - 1.0)
            ys.append(right[common[index]] / prev_y - 1.0)
    xs = xs[-days:]
    ys = ys[-days:]
    if len(xs) < CORR_MIN_DAYS:
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x <= 0 or var_y <= 0:
        return None
    return round(cov / math.sqrt(var_x * var_y), 3)


def _daily_closes(bars: list[Bar]) -> list[tuple[date, float]]:
    closes: dict[date, float] = {}
    for bar, stamp in zip(bars, _stamps(bars), strict=True):
        if stamp is not None:
            closes[stamp.date()] = float(bar.c)
    return sorted(closes.items())


def _vol_at(days: list[tuple[date, float]], index: int) -> float | None:
    if index < VOL_DAYS - 1:
        return None
    values: list[float] = []
    for position in range(index - VOL_DAYS + 1, index + 1):
        prev_day, prev_close = days[position - 1]
        day, close = days[position]
        if (day - prev_day).days != 1 or prev_close <= 0:
            return None
        values.append(close / prev_close - 1.0)
    mean = sum(values) / len(values)
    variance = sum((value - mean) ** 2 for value in values) / len(values)
    return math.sqrt(variance) * math.sqrt(365.0) * 100.0


def _vol_from_days(days: list[tuple[date, float]]) -> list[tuple[date, float]]:
    series: list[tuple[date, float]] = []
    for index in range(VOL_DAYS - 1, len(days)):
        value = _vol_at(days, index)
        if value is not None:
            series.append((days[index][0], value))
    return series


_VOL_CACHE: dict[int, dict] = {}
_VOL_CACHE_MAX = 8


def _vol_entry(bars: list[Bar]) -> dict:
    stamps = _stamps(bars)
    closes: dict[date, float] = {}
    for bar, stamp in zip(bars, stamps, strict=True):
        if stamp is not None:
            closes[stamp.date()] = float(bar.c)
    days = sorted(closes.items())
    return {
        "bars": bars,
        "first_t": stamps[0],
        "last_t": stamps[-1],
        "built": len(bars),
        "closes": closes,
        "days": days,
        "series": _vol_from_days(days),
    }


def _extend_vol(entry: dict, day: date, close: float) -> None:
    closes = entry["closes"]
    days = entry["days"]
    series = entry["series"]
    closes[day] = close
    if days and days[-1][0] == day:
        days[-1] = (day, close)
        value = _vol_at(days, len(days) - 1)
        if series and series[-1][0] == day:
            if value is None:
                series.pop()
            else:
                series[-1] = (day, value)
        elif value is not None:
            series.append((day, value))
        return
    days.append((day, close))
    value = _vol_at(days, len(days) - 1)
    if value is not None:
        series.append((day, value))


def _vol_series(btc_bars: list[Bar]) -> tuple[list[tuple[date, float]], list[tuple[date, float]]]:
    """Daily closes and the 30-day volatility series, cached across live bars."""
    if not btc_bars:
        return [], []
    stamps = _stamps(btc_bars)
    key = id(btc_bars)
    entry = _VOL_CACHE.get(key)
    if entry is not None and entry["bars"] is btc_bars:
        built = entry["built"]
        if len(btc_bars) == built and entry["first_t"] == stamps[0] and entry["last_t"] == stamps[-1]:
            return entry["days"], entry["series"]
        if len(btc_bars) == built + 1 and entry["first_t"] == stamps[0] and entry["last_t"] == stamps[-2]:
            _extend_vol(entry, stamps[-1].date(), float(btc_bars[-1].c))
            entry["built"] = len(btc_bars)
            entry["last_t"] = stamps[-1]
            return entry["days"], entry["series"]
        if (
            len(btc_bars) == built
            and len(btc_bars) > 1
            and entry["first_t"] == stamps[1]
            and entry["last_t"] == stamps[-2]
        ):
            old_day = stamps[0].date()
            if old_day != stamps[1].date():
                entry["closes"].pop(old_day, None)
                if entry["days"] and entry["days"][0][0] == old_day:
                    entry["days"].pop(0)
                    series = entry["series"]
                    if series and len(entry["days"]) >= VOL_DAYS and series[0][0] < entry["days"][VOL_DAYS - 1][0]:
                        series.pop(0)
            _extend_vol(entry, stamps[-1].date(), float(btc_bars[-1].c))
            entry["first_t"] = stamps[0]
            entry["last_t"] = stamps[-1]
            return entry["days"], entry["series"]
    entry = _vol_entry(btc_bars)
    if len(_VOL_CACHE) >= _VOL_CACHE_MAX:
        _VOL_CACHE.clear()
    _VOL_CACHE[key] = entry
    return entry["days"], entry["series"]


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
