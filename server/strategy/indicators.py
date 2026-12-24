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
