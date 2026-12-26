"""Indicator primitives shared by the strategy plugins.

They are plain functions over lists of bars: no state, no pandas, no numpy.
A plugin that needs something else can compute it inside ``evaluate``; nothing
in the engine depends on these.
"""

from __future__ import annotations

from ..models import Bar


def sma(values: list[float], period: int) -> float | None:
    if period <= 0 or len(values) < period:
        return None
    return sum(values[-period:]) / period


def stdev(values: list[float], period: int) -> float | None:
    """Population standard deviation of the last ``period`` values."""
    if period <= 1 or len(values) < period:
        return None
    window = values[-period:]
    mean = sum(window) / period
    variance = sum((value - mean) ** 2 for value in window) / period
    return variance**0.5


def atr(bars: list[Bar], period: int) -> float | None:
    if period <= 0 or len(bars) < period + 1:
        return None
    ranges: list[float] = []
    for previous, current in zip(bars[-period - 1 : -1], bars[-period:], strict=True):
        ranges.append(
            max(
                current.h - current.l,
                abs(current.h - previous.c),
                abs(current.l - previous.c),
            )
        )
    return sum(ranges) / len(ranges)


def atr_series(bars: list[Bar], period: int) -> list[float | None]:
    """Simple ATR for each bar: None until there are ``period + 1`` bars."""
    if period <= 0:
        return [None] * len(bars)
    out: list[float | None] = [None] * len(bars)
    ranges: list[float] = []
    for index in range(1, len(bars)):
        previous = bars[index - 1]
        current = bars[index]
        ranges.append(
            max(
                current.h - current.l,
                abs(current.h - previous.c),
                abs(current.l - previous.c),
            )
        )
        if len(ranges) >= period:
            out[index] = sum(ranges[-period:]) / period
    return out


def highest(bars: list[Bar], period: int) -> float | None:
    if period <= 0 or len(bars) < period:
        return None
    return max(bar.h for bar in bars[-period:])


def lowest(bars: list[Bar], period: int) -> float | None:
    if period <= 0 or len(bars) < period:
        return None
    return min(bar.l for bar in bars[-period:])


def ema(values: list[float], period: int) -> float | None:
    """Exponential Moving Average using the standard smoothing factor."""
    if period <= 0 or len(values) < period:
        return None
    alpha = 2.0 / (period + 1)
    # Start with SMA for the first period values
    ema_val = sum(values[:period]) / period
    for value in values[period:]:
        ema_val = alpha * value + (1 - alpha) * ema_val
    return ema_val


def rsi(closes: list[float], period: int) -> float | None:
    """Wilder RSI over the last ``period`` changes (0..100)."""
    if period <= 0 or len(closes) < period + 1:
        return None
    gains = 0.0
    losses = 0.0
    window = closes[-(period + 1) :]
    for previous, current in zip(window[:-1], window[1:], strict=True):
        delta = current - previous
        if delta >= 0:
            gains += delta
        else:
            losses -= delta
    if losses == 0:
        return 100.0 if gains > 0 else 50.0
    rs = gains / losses
    return 100.0 - 100.0 / (1.0 + rs)


def rsi_series(closes: list[float], period: int) -> list[float | None]:
    """RSI for each bar: None until there are ``period + 1`` closes."""
    if period <= 0:
        return [None] * len(closes)
    out: list[float | None] = [None] * len(closes)
    for index in range(period, len(closes)):
        gains = 0.0
        losses = 0.0
        for position in range(index - period, index):
            delta = closes[position + 1] - closes[position]
            if delta >= 0:
                gains += delta
            else:
                losses -= delta
        if losses == 0:
            out[index] = 100.0 if gains > 0 else 50.0
        else:
            rs = gains / losses
            out[index] = 100.0 - 100.0 / (1.0 + rs)
    return out


def rsi_divergence(bars: list[Bar], period: int, lookback: int) -> tuple[str, float] | None:
    """RSI gap at a new extreme over the last ``lookback`` bars.

    Returns ("high", rsi_now - rsi_at_prior_high) when the last bar's high is
    at or above the highest high of the previous ``lookback`` bars, or
    ("low", rsi_now - rsi_at_prior_low) at a new low. None when there is no
    new extreme or not enough history.
    """
    if lookback <= 0 or period <= 0 or len(bars) < lookback + period + 2:
        return None
    window = bars[-(lookback + period + 2) :]
    closes = [float(bar.c) for bar in window]
    series = rsi_series(closes, period)
    last = window[-1]
    prior = window[-lookback - 1 : -1]
    prior_rsi = series[-lookback - 1 : -1]
    now = series[-1]
    if now is None or not prior:
        return None
    high_bar = max(range(len(prior)), key=lambda index: prior[index].h)
    low_bar = min(range(len(prior)), key=lambda index: prior[index].l)
    if last.h > prior[high_bar].h and prior_rsi[high_bar] is not None:
        return "high", now - prior_rsi[high_bar]
    if last.l < prior[low_bar].l and prior_rsi[low_bar] is not None:
        return "low", now - prior_rsi[low_bar]
    return None


def volume_rank(bars: list[Bar], lookback: int) -> float | None:
    """Percentile (0..100) of the last bar's volume within the last ``lookback`` bars."""
    if lookback <= 1 or len(bars) < lookback:
        return None
    window = [float(bar.v) for bar in bars[-lookback:]]
    last = window[-1]
    below = sum(1 for value in window if value <= last)
    return below / len(window) * 100.0


def dollar_volume_millions(bars: list[Bar], lookback: int) -> float | None:
    """Median close times volume over the last ``lookback`` bars, in millions."""
    if lookback <= 0 or len(bars) < lookback:
        return None
    values = sorted(float(bar.c) * float(bar.v) for bar in bars[-lookback:])
    middle = len(values) // 2
    median = values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2.0
    return median / 1e6


def close_streak(bars: list[Bar]) -> int:
    """Consecutive closes in one direction at the end of the bars.

    Positive when the last closes went up, negative when they went down, 0
    when the last close is unchanged or there is only one bar.
    """
    if len(bars) < 2:
        return 0
    direction = 0
    count = 0
    for index in range(len(bars) - 1, 0, -1):
        delta = float(bars[index].c) - float(bars[index - 1].c)
        step = 1 if delta > 0 else -1 if delta < 0 else 0
        if step == 0:
            break
        if direction == 0:
            direction = step
        elif step != direction:
            break
        count += 1
    return direction * count


def high_distance_pct(bars: list[Bar], lookback: int) -> float | None:
    """Percent the last close sits below the highest high of the last ``lookback`` bars."""
    if lookback <= 0 or len(bars) < lookback:
        return None
    peak = max(float(bar.h) for bar in bars[-lookback:])
    if peak <= 0:
        return None
    return (peak - float(bars[-1].c)) / peak * 100.0


def low_distance_pct(bars: list[Bar], lookback: int) -> float | None:
    """Percent the last close sits above the lowest low of the last ``lookback`` bars."""
    if lookback <= 0 or len(bars) < lookback:
        return None
    trough = min(float(bar.l) for bar in bars[-lookback:])
    if trough <= 0:
        return None
    return (float(bars[-1].c) - trough) / trough * 100.0


def obv_trend(bars: list[Bar], period: int) -> str | None:
    """On-balance volume against its SMA over the last ``period`` bars: "above" or "below"."""
    if period <= 1 or len(bars) < period + 2:
        return None
    window = bars[-(period + 2) :]
    values: list[float] = [0.0]
    for previous, current in zip(window[:-1], window[1:], strict=True):
        delta = float(current.c) - float(previous.c)
        step = float(current.v) if delta > 0 else -float(current.v) if delta < 0 else 0.0
        values.append(values[-1] + step)
    average = sum(values[-period:]) / period
    return "above" if values[-1] > average else "below"


def vwap_distance_pct(bars: list[Bar], period: int) -> float | None:
    """Signed percent the last close sits above (positive) or below (negative) the VWAP over ``period`` bars."""
    if period <= 1 or len(bars) < period:
        return None
    window = bars[-period:]
    volume = sum(float(bar.v) for bar in window)
    if volume <= 0:
        return None
    typical = sum(((float(bar.h) + float(bar.l) + float(bar.c)) / 3.0) * float(bar.v) for bar in window)
    vwap = typical / volume
    if vwap <= 0:
        return None
    return (float(bars[-1].c) / vwap - 1.0) * 100.0


def adx(bars: list[Bar], period: int) -> float | None:
    """Wilder ADX over the last ``2 * period`` bars (trend strength, 0..100).

    Needs ``2 * period + 1`` bars so the smoothed DI window is warm; older
    bars are ignored to keep the cost O(period).
    """
    if period <= 0 or len(bars) < 2 * period + 1:
        return None
    window = bars[-(2 * period + 1) :]
    trs: list[float] = []
    plus_dm: list[float] = []
    minus_dm: list[float] = []
    for previous, current in zip(window[:-1], window[1:], strict=True):
        trs.append(
            max(
                current.h - current.l,
                abs(current.h - previous.c),
                abs(current.l - previous.c),
            )
        )
        up = current.h - previous.h
        down = previous.l - current.l
        plus_dm.append(up if up > down and up > 0 else 0.0)
        minus_dm.append(down if down > up and down > 0 else 0.0)
    dxs: list[float] = []
    for end in range(period, len(trs) + 1):
        tr = sum(trs[end - period : end])
        if tr <= 0:
            dxs.append(0.0)
            continue
        plus = 100.0 * sum(plus_dm[end - period : end]) / tr
        minus = 100.0 * sum(minus_dm[end - period : end]) / tr
        total = plus + minus
        dxs.append(0.0 if total <= 0 else 100.0 * abs(plus - minus) / total)
    if len(dxs) < period:
        return None
    return sum(dxs[-period:]) / period
