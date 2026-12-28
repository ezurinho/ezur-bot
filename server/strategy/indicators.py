"""Indicator primitives shared by the strategy plugins.

They are plain functions over lists of bars: no state, no pandas, no numpy.
A plugin that needs something else can compute it inside ``evaluate``; nothing
in the engine depends on these.
"""

from __future__ import annotations

import math
from collections import deque
from datetime import datetime, timezone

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


def ema_series(values: list[float], period: int) -> list[float | None]:
    """EMA for each value: None until there are ``period`` values, then SMA seeded."""
    if period <= 0:
        return [None] * len(values)
    out: list[float | None] = [None] * len(values)
    if len(values) < period:
        return out
    alpha = 2.0 / (period + 1)
    current = sum(values[:period]) / period
    out[period - 1] = current
    for index in range(period, len(values)):
        current = alpha * values[index] + (1.0 - alpha) * current
        out[index] = current
    return out


def macd_histogram(bars: list[Bar], fast: int = 12, slow: int = 26, signal: int = 9) -> float | None:
    """MACD line minus its signal line (the histogram) at the last bar."""
    if fast <= 0 or slow <= 0 or signal <= 0 or fast >= slow:
        return None
    if len(bars) < slow + signal:
        return None
    closes = [float(bar.c) for bar in bars]
    fast_series = ema_series(closes, fast)
    slow_series = ema_series(closes, slow)
    macd_line: list[float] = []
    for index in range(slow - 1, len(closes)):
        fast_value = fast_series[index]
        slow_value = slow_series[index]
        if fast_value is None or slow_value is None:
            continue
        macd_line.append(fast_value - slow_value)
    if len(macd_line) < signal:
        return None
    signal_series = ema_series(macd_line, signal)
    signal_value = signal_series[-1]
    if signal_value is None:
        return None
    return macd_line[-1] - signal_value


def stochastic_kd(bars: list[Bar], k: int = 14, d: int = 3) -> tuple[float, float] | None:
    """Stochastic %K and %D at the last bar (0..100)."""
    if k <= 1 or d <= 0 or len(bars) < k + d - 1:
        return None
    window = bars[-(k + d - 1) :]
    values: list[float] = []
    for end in range(k, len(window) + 1):
        chunk = window[end - k : end]
        high = max(float(bar.h) for bar in chunk)
        low = min(float(bar.l) for bar in chunk)
        close = float(chunk[-1].c)
        if high <= low:
            values.append(50.0)
        else:
            values.append((close - low) / (high - low) * 100.0)
    if len(values) < d:
        return None
    return values[-1], sum(values[-d:]) / d


def bollinger_percent_b(bars: list[Bar], period: int = 20, k: float = 2.0) -> float | None:
    """Position of the last close inside the Bollinger bands: 0 at the lower band, 1 at the upper."""
    if period <= 1 or k <= 0 or len(bars) < period:
        return None
    closes = [float(bar.c) for bar in bars[-period:]]
    middle = sum(closes) / period
    variance = sum((value - middle) ** 2 for value in closes) / period
    deviation = variance**0.5
    if deviation <= 0:
        return None
    upper = middle + k * deviation
    lower = middle - k * deviation
    if upper - lower <= 0:
        return None
    return (closes[-1] - lower) / (upper - lower)


def mfi(bars: list[Bar], period: int = 14) -> float | None:
    """Money Flow Index over the last ``period`` changes (0..100)."""
    if period <= 0 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    typical = [(float(bar.h) + float(bar.l) + float(bar.c)) / 3.0 for bar in window]
    positive = 0.0
    negative = 0.0
    for index in range(1, len(window)):
        flow = typical[index] * float(window[index].v)
        if typical[index] > typical[index - 1]:
            positive += flow
        elif typical[index] < typical[index - 1]:
            negative += flow
    if negative <= 0:
        return 100.0 if positive > 0 else 50.0
    ratio = positive / negative
    return 100.0 - 100.0 / (1.0 + ratio)


def cci(bars: list[Bar], period: int = 20) -> float | None:
    """Commodity Channel Index over the last ``period`` bars."""
    if period <= 1 or len(bars) < period:
        return None
    typical = [(float(bar.h) + float(bar.l) + float(bar.c)) / 3.0 for bar in bars[-period:]]
    average = sum(typical) / period
    deviation = sum(abs(value - average) for value in typical) / period
    if deviation <= 0:
        return None
    return (typical[-1] - average) / (0.015 * deviation)


def supertrend_direction(bars: list[Bar], period: int = 10, mult: float = 3.0) -> str | None:
    """Supertrend direction at the last bar: "up" or "down"."""
    if period <= 1 or mult <= 0 or len(bars) < period + 2:
        return None
    atrs = atr_series(bars, period)
    final_upper: float | None = None
    final_lower: float | None = None
    direction: str | None = None
    for index in range(period, len(bars)):
        atr_value = atrs[index]
        if atr_value is None or atr_value <= 0:
            continue
        bar = bars[index]
        hl2 = (float(bar.h) + float(bar.l)) / 2.0
        upper = hl2 + mult * atr_value
        lower = hl2 - mult * atr_value
        close = float(bar.c)
        previous_close = float(bars[index - 1].c)
        if final_upper is None or final_lower is None or direction is None:
            final_upper, final_lower = upper, lower
            direction = "up" if close >= hl2 else "down"
            continue
        final_upper = upper if (upper < final_upper or previous_close > final_upper) else final_upper
        final_lower = lower if (lower > final_lower or previous_close < final_lower) else final_lower
        if direction == "up" and close < final_lower:
            direction = "down"
        elif direction == "down" and close > final_upper:
            direction = "up"
    return direction


def ichimoku_cloud_state(bars: list[Bar], tenkan: int = 9, kijun: int = 26, senkou: int = 52) -> str | None:
    """Where the last close sits against the Ichimoku cloud: "above", "below" or "inside"."""
    if tenkan <= 0 or kijun <= 0 or senkou <= 0 or len(bars) < senkou + kijun:
        return None
    anchor = len(bars) - 1 - kijun
    if anchor < senkou - 1:
        return None

    def midpoint(end: int, span: int) -> float:
        chunk = bars[end - span + 1 : end + 1]
        return (max(float(bar.h) for bar in chunk) + min(float(bar.l) for bar in chunk)) / 2.0

    tenkan_sen = midpoint(anchor, tenkan)
    kijun_sen = midpoint(anchor, kijun)
    span_a = (tenkan_sen + kijun_sen) / 2.0
    span_b = midpoint(anchor, senkou)
    top = max(span_a, span_b)
    bottom = min(span_a, span_b)
    close = float(bars[-1].c)
    if close > top:
        return "above"
    if close < bottom:
        return "below"
    return "inside"


def parabolic_sar(bars: list[Bar], step: float = 0.02, max_step: float = 0.2) -> str | None:
    """Parabolic SAR trend at the last bar: "up" when the SAR sits below the close, "down" above."""
    if step <= 0 or max_step <= 0 or step > max_step or len(bars) < 3:
        return None
    uptrend = float(bars[1].c) >= float(bars[0].c)
    sar = float(bars[0].l) if uptrend else float(bars[0].h)
    ep = float(bars[0].h) if uptrend else float(bars[0].l)
    accel = step
    for index in range(1, len(bars)):
        bar = bars[index]
        high = float(bar.h)
        low = float(bar.l)
        sar = sar + accel * (ep - sar)
        if uptrend:
            sar = min(sar, float(bars[index - 1].l))
            if index >= 2:
                sar = min(sar, float(bars[index - 2].l))
            if low < sar:
                uptrend = False
                sar = ep
                ep = low
                accel = step
            elif high > ep:
                ep = high
                accel = min(max_step, accel + step)
        else:
            sar = max(sar, float(bars[index - 1].h))
            if index >= 2:
                sar = max(sar, float(bars[index - 2].h))
            if high > sar:
                uptrend = True
                sar = ep
                ep = high
                accel = step
            elif low < ep:
                ep = low
                accel = min(max_step, accel + step)
    return "up" if uptrend else "down"


def keltner_percent(bars: list[Bar], period: int = 20, mult: float = 2.0, atr_period: int = 10) -> float | None:
    """Position of the last close inside the Keltner channel: 0 at the lower band, 1 at the upper."""
    if period <= 1 or mult <= 0 or atr_period <= 1 or len(bars) < max(period, atr_period + 1):
        return None
    closes = [float(bar.c) for bar in bars[-period:]]
    middle = sum(closes) / period
    volatility = atr(bars, atr_period)
    if volatility is None or volatility <= 0:
        return None
    upper = middle + mult * volatility
    lower = middle - mult * volatility
    if upper - lower <= 0:
        return None
    return (closes[-1] - lower) / (upper - lower)


def williams_r(bars: list[Bar], period: int = 14) -> float | None:
    """Williams %R at the last bar (-100..0)."""
    if period <= 0 or len(bars) < period:
        return None
    window = bars[-period:]
    high = max(float(bar.h) for bar in window)
    low = min(float(bar.l) for bar in window)
    if high <= low:
        return -50.0
    return (high - float(window[-1].c)) / (high - low) * -100.0


def rate_of_change(bars: list[Bar], period: int = 20) -> float | None:
    """Rate of change of the close over ``period`` bars, in percent."""
    if period <= 0 or len(bars) < period + 1:
        return None
    past = float(bars[-1 - period].c)
    if past == 0:
        return None
    return (float(bars[-1].c) - past) / past * 100.0


def aroon_oscillator(bars: list[Bar], period: int = 25) -> float | None:
    """Aroon oscillator (Aroon up minus Aroon down) at the last bar (-100..100)."""
    if period <= 0 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    highs = [float(bar.h) for bar in window]
    lows = [float(bar.l) for bar in window]
    high_index = max(range(len(highs)), key=lambda index: highs[index])
    low_index = min(range(len(lows)), key=lambda index: lows[index])
    since_high = len(window) - 1 - high_index
    since_low = len(window) - 1 - low_index
    up = 100.0 * (period - since_high) / period
    down = 100.0 * (period - since_low) / period
    return up - down


def chaikin_money_flow(bars: list[Bar], period: int = 20) -> float | None:
    """Chaikin Money Flow over the last ``period`` bars (-1..1)."""
    if period <= 0 or len(bars) < period:
        return None
    flow = 0.0
    volume = 0.0
    for bar in bars[-period:]:
        high = float(bar.h)
        low = float(bar.l)
        close = float(bar.c)
        volume += float(bar.v)
        if high > low:
            flow += ((close - low) - (high - close)) / (high - low) * float(bar.v)
    if volume <= 0:
        return None
    return flow / volume


def awesome_oscillator(bars: list[Bar], fast: int = 5, slow: int = 34) -> float | None:
    """Awesome Oscillator at the last bar: SMA(median, fast) minus SMA(median, slow)."""
    if fast <= 0 or slow <= 0 or fast >= slow or len(bars) < slow:
        return None
    medians = [(float(bar.h) + float(bar.l)) / 2.0 for bar in bars]
    fast_avg = sum(medians[-fast:]) / fast
    slow_avg = sum(medians[-slow:]) / slow
    return fast_avg - slow_avg


def parkinson_volatility(bars: list[Bar], period: int = 14) -> float | None:
    """Parkinson range volatility over the last ``period`` bars, in percent per bar."""
    if period <= 1 or len(bars) < period:
        return None
    total = 0.0
    count = 0
    for bar in bars[-period:]:
        high = float(bar.h)
        low = float(bar.l)
        if high <= 0 or low <= 0 or high <= low:
            continue
        total += math.log(high / low) ** 2
        count += 1
    if count == 0:
        return None
    variance = total / (4.0 * math.log(2.0) * count)
    return math.sqrt(variance) * 100.0


def vortex(bars: list[Bar], period: int = 14) -> float | None:
    """Vortex oscillator at the last bar: VI+ minus VI- (-1..1)."""
    if period <= 0 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    plus = 0.0
    minus = 0.0
    true_range = 0.0
    for index in range(1, len(window)):
        bar = window[index]
        prev = window[index - 1]
        plus += abs(float(bar.h) - float(prev.l))
        minus += abs(float(bar.l) - float(prev.h))
        true_range += max(
            float(bar.h) - float(bar.l),
            abs(float(bar.h) - float(prev.c)),
            abs(float(bar.l) - float(prev.c)),
        )
    if true_range <= 0:
        return None
    return (plus - minus) / true_range


def trix(bars: list[Bar], period: int = 15) -> float | None:
    """TRIX: percent change of the triple-smoothed EMA of the close."""
    if period <= 0 or len(bars) < period * 3 + 2:
        return None
    closes = [float(bar.c) for bar in bars]
    first = [value for value in ema_series(closes, period) if value is not None]
    second = [value for value in ema_series(first, period) if value is not None]
    third = [value for value in ema_series(second, period) if value is not None]
    if len(third) < 2 or third[-2] == 0:
        return None
    return (third[-1] - third[-2]) / third[-2] * 100.0


def klinger_volume_oscillator(
    bars: list[Bar], fast: int = 34, slow: int = 55, signal: int = 13
) -> tuple[float, float] | None:
    """Klinger Volume Oscillator and its signal line at the last bar."""
    if fast <= 0 or slow <= 0 or signal <= 0 or fast >= slow or len(bars) < slow + signal + 1:
        return None
    trend = 1
    prev_trend = 1
    cm = 0.0
    prev_dm = float(bars[0].h) - float(bars[0].l)
    volume_force: list[float] = []
    for index in range(1, len(bars)):
        bar = bars[index]
        prev = bars[index - 1]
        hlc = float(bar.h) + float(bar.l) + float(bar.c)
        prev_hlc = float(prev.h) + float(prev.l) + float(prev.c)
        dm = float(bar.h) - float(bar.l)
        if hlc > prev_hlc:
            trend = 1
        elif hlc < prev_hlc:
            trend = -1
        if trend == prev_trend:
            cm += dm
        else:
            cm = prev_dm + dm
        prev_trend = trend
        prev_dm = dm
        if cm <= 0:
            volume_force.append(0.0)
            continue
        volume_force.append(float(bar.v) * abs(2.0 * (dm / cm) - 1.0) * trend * 100.0)
    fast_series = ema_series(volume_force, fast)
    slow_series = ema_series(volume_force, slow)
    kvo: list[float] = []
    for index in range(slow - 1, len(volume_force)):
        fast_value = fast_series[index]
        slow_value = slow_series[index]
        if fast_value is None or slow_value is None:
            continue
        kvo.append(fast_value - slow_value)
    signal_series = ema_series(kvo, signal)
    if not kvo or not signal_series or signal_series[-1] is None:
        return None
    return kvo[-1], signal_series[-1]


def elder_force_index(bars: list[Bar], period: int = 13) -> float | None:
    """Elder Force Index: EMA of (close change x volume) at the last bar."""
    if period <= 0 or len(bars) < period + 2:
        return None
    raw = [(float(bars[i].c) - float(bars[i - 1].c)) * float(bars[i].v) for i in range(1, len(bars))]
    series = ema_series(raw, period)
    if not series or series[-1] is None:
        return None
    return series[-1]


def ease_of_movement(bars: list[Bar], period: int = 14) -> float | None:
    """Ease of Movement in percent per unit of relative volume, averaged over ``period`` bars."""
    if period <= 0 or len(bars) < period + 2:
        return None
    volumes = [float(bar.v) for bar in bars]
    values: list[float] = []
    for index in range(1, len(bars)):
        bar = bars[index]
        prev = bars[index - 1]
        mid = (float(bar.h) + float(bar.l)) / 2.0
        prev_mid = (float(prev.h) + float(prev.l)) / 2.0
        if prev_mid <= 0:
            continue
        window = volumes[max(0, index - period) : index]
        if not window:
            continue
        avg_volume = sum(window) / len(window)
        if avg_volume <= 0:
            continue
        relative = max(float(bar.v) / avg_volume, 0.1)
        values.append(((mid - prev_mid) / prev_mid) * 100.0 / relative)
    if len(values) < period:
        return None
    return sum(values[-period:]) / period


def chandelier_direction(bars: list[Bar], period: int = 22, mult: float = 3.0) -> str | None:
    """Chandelier exit direction: 'up' above the long stop, 'down' below the short stop."""
    if period <= 0 or mult <= 0 or len(bars) < period + 1:
        return None
    direction = "up"
    ranges: deque[float] = deque()
    range_sum = 0.0
    highs: deque[int] = deque()
    lows: deque[int] = deque()
    for index, bar in enumerate(bars):
        if index > 0:
            previous = bars[index - 1]
            true_range = max(
                float(bar.h) - float(bar.l),
                abs(float(bar.h) - float(previous.c)),
                abs(float(bar.l) - float(previous.c)),
            )
            ranges.append(true_range)
            range_sum += true_range
            if len(ranges) > period:
                range_sum -= ranges.popleft()
        while highs and float(bars[highs[-1]].h) <= float(bar.h):
            highs.pop()
        highs.append(index)
        while lows and float(bars[lows[-1]].l) >= float(bar.l):
            lows.pop()
        lows.append(index)
        if index < period:
            continue
        while highs[0] < index - period + 1:
            highs.popleft()
        while lows[0] < index - period + 1:
            lows.popleft()
        if len(ranges) < period:
            continue
        atr_value = range_sum / period
        high = float(bars[highs[0]].h)
        low = float(bars[lows[0]].l)
        close = float(bar.c)
        if close < low + mult * atr_value:
            direction = "down"
        elif close > high - mult * atr_value:
            direction = "up"
    return direction


def efficiency_ratio(bars: list[Bar], period: int = 20) -> float | None:
    """Kaufman efficiency ratio: net move over the sum of bar-to-bar moves (0..1)."""
    if period <= 0 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    change = abs(float(window[-1].c) - float(window[0].c))
    path = sum(abs(float(window[i].c) - float(window[i - 1].c)) for i in range(1, len(window)))
    if path <= 0:
        return None
    return change / path


def ulcer_index(bars: list[Bar], period: int = 14) -> float | None:
    """Ulcer index: root mean square of the drawdown from the rolling high, in percent."""
    if period <= 0 or len(bars) < period:
        return None
    window = bars[-period:]
    peak = float(window[0].c)
    total = 0.0
    for bar in window:
        close = float(bar.c)
        peak = max(peak, close)
        if peak <= 0:
            continue
        drawdown = (close / peak - 1.0) * 100.0
        total += drawdown * drawdown
    return math.sqrt(total / len(window))


def ttm_squeeze(
    bars: list[Bar], bb_bars: int = 20, bb_k: float = 2.0, kc_bars: int = 20, kc_mult: float = 1.5
) -> str | None:
    """TTM squeeze: 'on' when the Bollinger bands sit inside the Keltner channel, else 'off'."""
    if bb_bars <= 1 or kc_bars <= 1 or bb_k <= 0 or kc_mult <= 0:
        return None
    if len(bars) < max(bb_bars, kc_bars) + 1:
        return None
    closes = [float(bar.c) for bar in bars]
    middle = sma(closes, bb_bars)
    deviation = stdev(closes, bb_bars)
    keltner_middle = ema(closes, kc_bars)
    keltner_atr = atr(bars, kc_bars)
    if middle is None or deviation is None or keltner_middle is None or keltner_atr is None:
        return None
    bb_upper = middle + bb_k * deviation
    bb_lower = middle - bb_k * deviation
    kc_upper = keltner_middle + kc_mult * keltner_atr
    kc_lower = keltner_middle - kc_mult * keltner_atr
    return "on" if bb_upper < kc_upper and bb_lower > kc_lower else "off"


def chaikin_oscillator(bars: list[Bar], fast: int = 3, slow: int = 10) -> float | None:
    """Chaikin oscillator: EMA(ADL, fast) minus EMA(ADL, slow)."""
    if fast <= 0 or slow <= 0 or fast >= slow or len(bars) < slow + 1:
        return None
    adl: list[float] = []
    total = 0.0
    for bar in bars:
        high = float(bar.h)
        low = float(bar.l)
        close = float(bar.c)
        if high > low:
            total += ((close - low) - (high - close)) / (high - low) * float(bar.v)
        adl.append(total)
    fast_series = ema_series(adl, fast)
    slow_series = ema_series(adl, slow)
    if fast_series[-1] is None or slow_series[-1] is None:
        return None
    return fast_series[-1] - slow_series[-1]


def dpo(bars: list[Bar], period: int = 20) -> float | None:
    """Detrended price oscillator in percent: the close minus its SMA, shifted back."""
    if period <= 1:
        return None
    shift = period // 2 + 1
    if len(bars) < period + shift:
        return None
    closes = [float(bar.c) for bar in bars]
    index = len(bars) - 1 - shift
    average = sma(closes[: index + 1], period)
    if average is None or average <= 0:
        return None
    return (closes[index] - average) / average * 100.0


def kst(bars: list[Bar], signal: int = 9) -> tuple[float, float] | None:
    """Pring's Know Sure Thing and its signal line at the last bar."""
    if signal <= 0 or len(bars) < 30 + 15 + signal + 1:
        return None
    closes = [float(bar.c) for bar in bars]

    def _roc_series(period: int) -> list[float | None]:
        out: list[float | None] = [None] * len(closes)
        for index in range(period, len(closes)):
            base = closes[index - period]
            if base > 0:
                out[index] = (closes[index] / base - 1.0) * 100.0
        return out

    def _sma_series(values: list[float | None], period: int) -> list[float | None]:
        out: list[float | None] = [None] * len(values)
        for index in range(period - 1, len(values)):
            window = values[index - period + 1 : index + 1]
            if any(item is None for item in window):
                continue
            out[index] = sum(window) / period
        return out

    r1 = _sma_series(_roc_series(10), 10)
    r2 = _sma_series(_roc_series(15), 10)
    r3 = _sma_series(_roc_series(20), 10)
    r4 = _sma_series(_roc_series(30), 15)
    kst_series: list[float | None] = [None] * len(closes)
    for index in range(len(closes)):
        if r1[index] is None or r2[index] is None or r3[index] is None or r4[index] is None:
            continue
        kst_series[index] = r1[index] + 2.0 * r2[index] + 3.0 * r3[index] + 4.0 * r4[index]
    signal_series = _sma_series(kst_series, signal)
    if kst_series[-1] is None or signal_series[-1] is None:
        return None
    return kst_series[-1], signal_series[-1]


def mass_index(bars: list[Bar], ema_bars: int = 9, sum_bars: int = 25) -> float | None:
    """Donald Dorsey's Mass Index: sum of EMA(range, 9) / EMA(EMA(range, 9), 9) over 25 bars."""
    if ema_bars <= 1 or sum_bars <= 1 or len(bars) < ema_bars * 2 + sum_bars:
        return None
    ranges = [float(bar.h) - float(bar.l) for bar in bars]
    first = [value for value in ema_series(ranges, ema_bars) if value is not None]
    second = [value for value in ema_series(first, ema_bars) if value is not None]
    if len(second) < sum_bars:
        return None
    offset = ema_bars - 1
    ratios: list[float] = []
    for index, denominator in enumerate(second):
        if denominator <= 0:
            continue
        ratios.append(first[offset + index] / denominator)
    if len(ratios) < sum_bars:
        return None
    return sum(ratios[-sum_bars:])


def balance_of_power(bars: list[Bar], period: int = 14) -> float | None:
    """Balance of Power: EMA of (close - open) / (high - low)."""
    if period <= 0 or len(bars) < period + 1:
        return None
    values: list[float] = []
    for bar in bars:
        high = float(bar.h)
        low = float(bar.l)
        if high > low:
            values.append((float(bar.c) - float(bar.o)) / (high - low))
        else:
            values.append(0.0)
    series = ema_series(values, period)
    if not series or series[-1] is None:
        return None
    return series[-1]


def fisher_transform(bars: list[Bar], period: int = 10) -> float | None:
    """John Ehlers' Fisher transform of the median price over ``period`` bars."""
    if period <= 1 or len(bars) < period + 1:
        return None
    value = 0.0
    fisher = 0.0
    for index in range(period - 1, len(bars)):
        window = bars[index - period + 1 : index + 1]
        high = max(float(bar.h) for bar in window)
        low = min(float(bar.l) for bar in window)
        if high <= low:
            continue
        price = (float(bars[index].h) + float(bars[index].l)) / 2.0
        x = 2.0 * ((price - low) / (high - low) - 0.5)
        value = 0.33 * x + 0.67 * value
        value = max(-0.999, min(0.999, value))
        fisher = 0.5 * math.log((1.0 + value) / (1.0 - value)) + 0.5 * fisher
    return fisher


def price_volume_trend(bars: list[Bar], period: int = 20) -> float | None:
    """Price Volume Trend against its SMA, in percent."""
    if period <= 1 or len(bars) < period + 1:
        return None
    pvt: list[float] = [0.0]
    total = 0.0
    for index in range(1, len(bars)):
        previous = float(bars[index - 1].c)
        close = float(bars[index].c)
        if previous > 0:
            total += (close - previous) / previous * float(bars[index].v)
        pvt.append(total)
    average = sma(pvt, period)
    if average is None or average == 0:
        return None
    return (pvt[-1] - average) / abs(average) * 100.0


def realized_skewness(bars: list[Bar], period: int = 20) -> float | None:
    """Skewness of the last ``period`` bar-to-bar returns."""
    if period <= 2 or len(bars) < period + 1:
        return None
    returns: list[float] = []
    for index in range(len(bars) - period, len(bars)):
        previous = float(bars[index - 1].c)
        if previous <= 0:
            return None
        returns.append(float(bars[index].c) / previous - 1.0)
    mean = sum(returns) / len(returns)
    variance = sum((value - mean) ** 2 for value in returns) / len(returns)
    if variance <= 0:
        return None
    third = sum((value - mean) ** 3 for value in returns) / len(returns)
    return third / (variance**1.5)


def return_autocorrelation(bars: list[Bar], period: int = 20) -> float | None:
    """Lag-1 autocorrelation of the last ``period`` bar-to-bar returns."""
    if period <= 2 or len(bars) < period + 2:
        return None
    returns: list[float] = []
    for index in range(len(bars) - period - 1, len(bars)):
        previous = float(bars[index - 1].c)
        if previous <= 0:
            return None
        returns.append(float(bars[index].c) / previous - 1.0)
    left = returns[:-1]
    right = returns[1:]
    mean_left = sum(left) / len(left)
    mean_right = sum(right) / len(right)
    covariance = sum((a - mean_left) * (b - mean_right) for a, b in zip(left, right, strict=False))
    variance_left = sum((a - mean_left) ** 2 for a in left)
    variance_right = sum((b - mean_right) ** 2 for b in right)
    if variance_left <= 0 or variance_right <= 0:
        return None
    return covariance / math.sqrt(variance_left * variance_right)


def realized_volatility_pct(bars: list[Bar], days: int = 30) -> float | None:
    """Annualized close-to-close volatility in percent from daily closes."""
    if days <= 1 or not bars:
        return None
    daily: dict[object, float] = {}
    for bar in bars:
        stamp = bar.t
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(timezone.utc)
        daily[stamp.date()] = float(bar.c)
    closes = [daily[day] for day in sorted(daily)]
    if len(closes) < days + 1:
        return None
    window = closes[-(days + 1) :]
    returns: list[float] = []
    for index in range(1, len(window)):
        if window[index - 1] <= 0:
            return None
        returns.append(math.log(window[index] / window[index - 1]))
    mean = sum(returns) / len(returns)
    variance = sum((value - mean) ** 2 for value in returns) / max(1, len(returns) - 1)
    if variance <= 0:
        return None
    return math.sqrt(variance) * math.sqrt(365.0) * 100.0


def hurst_exponent(closes: list[float], bars: int = 100) -> float | None:
    """Hurst exponent from rescaled range analysis over the last ``bars`` returns.

    Above 0.5 means the series is persistent (moves tend to continue), below
    0.5 means it is anti-persistent (moves tend to fade). None when there is
    not enough history or the range is flat.
    """
    if bars < 32 or len(closes) < bars + 1:
        return None
    window = closes[-(bars + 1) :]
    returns: list[float] = []
    for index in range(1, len(window)):
        if window[index - 1] <= 0 or window[index] <= 0:
            return None
        returns.append(math.log(window[index] / window[index - 1]))
    lags = sorted({max(4, bars // 8), max(4, bars // 4), max(4, bars // 2)})
    xs: list[float] = []
    ys: list[float] = []
    for lag in lags:
        chunks = len(returns) // lag
        if chunks < 1:
            continue
        ratios: list[float] = []
        for chunk in range(chunks):
            piece = returns[chunk * lag : (chunk + 1) * lag]
            mean = sum(piece) / lag
            cumulative = 0.0
            low = 0.0
            high = 0.0
            for value in piece:
                cumulative += value - mean
                low = min(low, cumulative)
                high = max(high, cumulative)
            spread = high - low
            variance = sum((value - mean) ** 2 for value in piece) / lag
            if variance <= 0 or spread <= 0:
                continue
            ratios.append(spread / math.sqrt(variance))
        if not ratios:
            continue
        xs.append(math.log(lag))
        ys.append(math.log(sum(ratios) / len(ratios)))
    if len(xs) < 2:
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denominator = sum((value - mean_x) ** 2 for value in xs)
    if denominator <= 0:
        return None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True)) / denominator
    return max(0.0, min(1.0, slope))


def shannon_entropy(closes: list[float], bars: int = 50, bins: int = 8) -> float | None:
    """Normalized Shannon entropy (0..1) of the last ``bars`` log returns.

    Low values mean the returns sit in a few bins (ordered move); high values
    mean they spread across every bin (random noise).
    """
    if bars < 8 or bins < 2 or len(closes) < bars + 1:
        return None
    window = closes[-(bars + 1) :]
    returns: list[float] = []
    for index in range(1, len(window)):
        if window[index - 1] <= 0 or window[index] <= 0:
            return None
        returns.append(math.log(window[index] / window[index - 1]))
    low = min(returns)
    high = max(returns)
    if high <= low:
        return None
    counts = [0] * bins
    width = (high - low) / bins
    for value in returns:
        slot = int((value - low) / width)
        if slot >= bins:
            slot = bins - 1
        counts[slot] += 1
    total = len(returns)
    entropy = 0.0
    for count in counts:
        if count:
            share = count / total
            entropy -= share * math.log(share)
    return entropy / math.log(bins)


def garman_klass_volatility(bars: list[Bar], period: int = 20) -> float | None:
    """Garman-Klass volatility in percent per bar over the last ``period`` bars."""
    if period < 2 or len(bars) < period:
        return None
    factor = 2.0 * math.log(2.0) - 1.0
    values: list[float] = []
    for bar in bars[-period:]:
        high = float(bar.h)
        low = float(bar.l)
        open_ = float(bar.o)
        close = float(bar.c)
        if high <= 0 or low <= 0 or open_ <= 0 or close <= 0 or high < low:
            return None
        range_log = math.log(high / low)
        close_log = math.log(close / open_)
        value = 0.5 * range_log * range_log - factor * close_log * close_log
        values.append(max(0.0, value))
    mean = sum(values) / len(values)
    return math.sqrt(mean) * 100.0


def relative_vigor_index(bars: list[Bar], period: int = 10) -> tuple[float, float] | None:
    """Relative Vigor Index and its 4-bar weighted signal line."""
    if period < 2 or len(bars) < period + 3:
        return None
    values: list[float] = []
    for end in range(len(bars) - 4, len(bars)):
        window = bars[end - period + 1 : end + 1]
        numerator = sum(float(bar.c) - float(bar.o) for bar in window) / period
        denominator = sum(float(bar.h) - float(bar.l) for bar in window) / period
        if denominator <= 0:
            return None
        values.append(numerator / denominator)
    signal = (values[0] + 2.0 * values[1] + 2.0 * values[2] + values[3]) / 6.0
    return values[3], signal


def center_of_gravity(closes: list[float], bars: int = 10) -> tuple[float, float] | None:
    """Ehlers Center of Gravity oscillator and its 4-bar SMA signal line."""
    if bars < 2 or len(closes) < bars + 3:
        return None
    values: list[float] = []
    for end in range(len(closes) - 4, len(closes)):
        window = closes[end - bars + 1 : end + 1]
        total = sum(window)
        if total <= 0:
            return None
        weighted = sum((index + 1) * window[bars - 1 - index] for index in range(bars))
        values.append(-weighted / total)
    signal = sum(values) / 4.0
    return values[3], signal


def stochastic_rsi(closes: list[float], bars: int = 14, smooth: int = 3) -> tuple[float, float] | None:
    """Stochastic RSI %K and %D (0..100)."""
    if bars < 2 or smooth < 1 or len(closes) < bars * 3 + smooth * 2 - 1:
        return None
    span = bars + smooth * 2
    window = closes[-(span + 2 * bars - 1) :]
    series = rsi_series(window, bars)
    stoch: list[float] = []
    for end in range(len(window) - span, len(window)):
        piece = series[end - bars + 1 : end + 1]
        if any(value is None for value in piece):
            return None
        low = min(piece)  # type: ignore[type-var]
        high = max(piece)  # type: ignore[type-var]
        current = series[end]
        if current is None:
            return None
        if high <= low:
            stoch.append(50.0)
        else:
            stoch.append((current - low) / (high - low) * 100.0)
    if len(stoch) < smooth * 2:
        return None
    k_values: list[float] = []
    for end in range(smooth - 1, len(stoch)):
        k_values.append(sum(stoch[end - smooth + 1 : end + 1]) / smooth)
    if len(k_values) < smooth:
        return None
    k = k_values[-1]
    d = sum(k_values[-smooth:]) / smooth
    return k, d


def zscore(closes: list[float], bars: int = 50) -> float | None:
    """Z-score of the last close against its ``bars`` SMA and standard deviation."""
    if bars < 2 or len(closes) < bars:
        return None
    window = closes[-bars:]
    mean = sum(window) / bars
    variance = sum((value - mean) ** 2 for value in window) / bars
    if variance <= 0:
        return None
    return (window[-1] - mean) / math.sqrt(variance)

def _ema_series(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return out
    alpha = 2.0 / (period + 1)
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    current = seed
    for index in range(period, len(values)):
        current = alpha * values[index] + (1 - alpha) * current
        out[index] = current
    return out


def elder_ray(bars: list[Bar], period: int = 13) -> tuple[float, float] | None:
    """Elder Ray bull power and bear power at the last bar."""
    if period < 2 or len(bars) < period:
        return None
    closes = [float(bar.c) for bar in bars]
    levels = _ema_series(closes, period)
    level = levels[-1]
    if level is None:
        return None
    last = bars[-1]
    return float(last.h) - level, float(last.l) - level


def true_strength_index(
    bars: list[Bar], long: int = 25, short: int = 13, signal: int = 13
) -> tuple[float, float] | None:
    """True Strength Index and its signal line at the last bar."""
    if long < 2 or short < 2 or len(bars) < long + short + 1:
        return None
    closes = [float(bar.c) for bar in bars]
    momentums: list[float] = []
    for index in range(1, len(closes)):
        momentums.append(closes[index] - closes[index - 1])
    if len(momentums) < long:
        return None
    first = _ema_series(momentums, long)
    absolutes = [abs(value) for value in momentums]
    first_abs = _ema_series(absolutes, long)
    clean = [value for value in first if value is not None]
    clean_abs = [value for value in first_abs if value is not None]
    if len(clean) < short or len(clean_abs) < short:
        return None
    second = _ema_series(clean, short)
    second_abs = _ema_series(clean_abs, short)
    pairs = [
        (num, den)
        for num, den in zip(second, second_abs, strict=True)
        if num is not None and den is not None
    ]
    if not pairs:
        return None
    tsi_series: list[float] = []
    for num, den in pairs:
        if den <= 0:
            return None
        tsi_series.append(100.0 * num / den)
    if len(tsi_series) < 2:
        return None
    signal_series = _ema_series(tsi_series, signal) if len(tsi_series) >= signal else [None]
    if signal_series[-1] is None:
        return None
    return tsi_series[-1], float(signal_series[-1])


def _stochastic_series(values: list[float], period: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if period < 2 or len(values) < period:
        return out
    for index in range(period - 1, len(values)):
        window = values[index - period + 1 : index + 1]
        low = min(window)
        high = max(window)
        out[index] = 50.0 if high <= low else (values[index] - low) / (high - low) * 100.0
    return out


def schaff_trend_cycle(
    bars: list[Bar], fast: int = 23, slow: int = 50, cycle: int = 10
) -> float | None:
    """Schaff Trend Cycle oscillator (0..100) at the last bar."""
    if fast < 2 or slow < 2 or cycle < 2 or len(bars) < slow + cycle * 2 + 2:
        return None
    closes = [float(bar.c) for bar in bars]
    fast_line = _ema_series(closes, fast)
    slow_line = _ema_series(closes, slow)
    macd: list[float] = []
    for left, right in zip(fast_line, slow_line, strict=True):
        if left is None or right is None:
            continue
        macd.append(left - right)
    if len(macd) < cycle * 2:
        return None
    first = _stochastic_series(macd, cycle)
    first_clean = [value for value in first if value is not None]
    if len(first_clean) < cycle:
        return None
    first_smooth = [value for value in _ema_series(first_clean, cycle) if value is not None]
    if len(first_smooth) < cycle:
        return None
    second = _stochastic_series(first_smooth, cycle)
    second_clean = [value for value in second if value is not None]
    if len(second_clean) < cycle:
        return None
    smoothed = [value for value in _ema_series(second_clean, cycle) if value is not None]
    return smoothed[-1] if smoothed else None


def connors_rsi(
    bars: list[Bar], rsi_bars: int = 3, streak_bars: int = 2, rank_bars: int = 100
) -> float | None:
    """Connors RSI: average of a fast RSI, an RSI of the streak and the return rank."""
    from server.strategy.indicators import rsi

    if rsi_bars < 2 or streak_bars < 2 or rank_bars < 2 or len(bars) < rank_bars + 2:
        return None
    closes = [float(bar.c) for bar in bars]
    fast = rsi(closes, rsi_bars)
    if fast is None:
        return None
    streaks: list[float] = []
    for index in range(1, len(closes)):
        delta = closes[index] - closes[index - 1]
        if delta > 0:
            streaks.append(1.0 if not streaks or streaks[-1] <= 0 else streaks[-1] + 1)
        elif delta < 0:
            streaks.append(-1.0 if not streaks or streaks[-1] >= 0 else streaks[-1] - 1)
        else:
            streaks.append(0.0)
    if not streaks:
        return None
    streak_series = [float(value) for value in streaks]
    streak_rsi_end = rsi(streak_series, streak_bars)
    if streak_rsi_end is None:
        return None
    window = closes[-rank_bars - 1 :]
    returns = [window[index] / window[index - 1] - 1.0 for index in range(1, len(window))]
    if len(returns) < 2:
        return None
    last_return = returns[-1]
    compared = returns[:-1]
    below = sum(1 for value in compared if value < last_return)
    rank = below / len(compared) * 100.0
    return (fast + streak_rsi_end + rank) / 3.0


def ultimate_oscillator(
    bars: list[Bar], short: int = 7, mid: int = 14, long: int = 28
) -> float | None:
    """Larry Williams' Ultimate Oscillator at the last bar."""
    if short < 2 or mid < 2 or long < 2 or len(bars) < long + 1:
        return None
    window = bars[-(long + 1) :]
    buying: list[float] = []
    ranges: list[float] = []
    for index in range(1, len(window)):
        bar = window[index]
        previous_close = float(window[index - 1].c)
        true_low = min(float(bar.l), previous_close)
        true_high = max(float(bar.h), previous_close)
        buying.append(float(bar.c) - true_low)
        ranges.append(true_high - true_low)
    if not ranges:
        return None

    def average(values: list[float], period: int) -> float | None:
        if len(values) < period:
            return None
        return sum(values[-period:]) / period

    avg_short = average(buying, short)
    avg_mid = average(buying, mid)
    avg_long = average(buying, long)
    tr_short = average(ranges, short)
    tr_mid = average(ranges, mid)
    tr_long = average(ranges, long)
    if None in (avg_short, avg_mid, avg_long, tr_short, tr_mid, tr_long):
        return None
    denominator = 4 * tr_short + 2 * tr_mid + tr_long
    if denominator <= 0:
        return None
    return 100.0 * (4 * avg_short + 2 * avg_mid + avg_long) / denominator


def kama_slope(
    bars: list[Bar], period: int = 10, fast: int = 2, slow: int = 30
) -> float | None:
    """Kaufman adaptive moving average: slope in percent over the last bar."""
    if period < 2 or fast < 2 or slow < 2 or len(bars) < period * 3 + 2:
        return None
    closes = [float(bar.c) for bar in bars]
    if any(value <= 0 for value in closes[-period * 3 - 2 :]):
        return None
    fast_sc = 2.0 / (fast + 1)
    slow_sc = 2.0 / (slow + 1)
    start = len(closes) - period * 3 - 1
    kama = closes[start]
    previous_kama = kama
    for index in range(start + 1, len(closes)):
        change = abs(closes[index] - closes[index - period])
        volatility = sum(
            abs(closes[position] - closes[position - 1])
            for position in range(index - period + 1, index + 1)
        )
        ratio = change / volatility if volatility > 0 else 0.0
        smoothing = (ratio * (fast_sc - slow_sc) + slow_sc) ** 2
        previous_kama = kama
        kama = previous_kama + smoothing * (closes[index] - previous_kama)
    if previous_kama <= 0:
        return None
    return (kama / previous_kama - 1.0) * 100.0

def _ema_of(values: list[float], period: int) -> float | None:
    if period <= 0 or len(values) < period:
        return None
    alpha = 2.0 / (period + 1)
    current = sum(values[:period]) / period
    for value in values[period:]:
        current = alpha * value + (1 - alpha) * current
    return current


def twiggs_money_flow(bars: list[Bar], period: int = 21) -> float | None:
    """Twiggs Money Flow (0..100) at the last bar; 50 is the middle line."""
    if period < 2 or len(bars) < period + 1:
        return None
    flows: list[float] = []
    volumes: list[float] = []
    for index in range(1, len(bars)):
        bar = bars[index]
        previous_close = float(bars[index - 1].c)
        high = max(float(bar.h), previous_close)
        low = min(float(bar.l), previous_close)
        span = high - low
        if span <= 0:
            adj = 0.0
        else:
            adj = ((float(bar.c) - low) - (high - float(bar.c))) / span
        volume = float(bar.v)
        flows.append(adj * volume)
        volumes.append(abs(volume))
    flow_ema = _ema_of(flows, period)
    volume_ema = _ema_of(volumes, period)
    if flow_ema is None or volume_ema is None or volume_ema <= 0:
        return None
    return max(0.0, min(100.0, 50.0 + 50.0 * flow_ema / volume_ema))


def bollinger_bandwidth(closes: list[float], period: int = 20, k: float = 2.0) -> float | None:
    """Bollinger band width in percent of the middle band."""
    if period < 2 or k <= 0 or len(closes) < period:
        return None
    window = closes[-period:]
    middle = sum(window) / period
    if middle <= 0:
        return None
    variance = sum((value - middle) ** 2 for value in window) / period
    deviation = math.sqrt(variance)
    return (2.0 * k * deviation) / middle * 100.0


def donchian_width(bars: list[Bar], period: int = 20) -> float | None:
    """Donchian channel width in percent of the last close."""
    if period < 2 or len(bars) < period:
        return None
    window = bars[-period:]
    high = max(float(bar.h) for bar in window)
    low = min(float(bar.l) for bar in window)
    close = float(bars[-1].c)
    if close <= 0:
        return None
    return (high - low) / close * 100.0


def chaikin_volatility(bars: list[Bar], period: int = 10, roc: int = 10) -> float | None:
    """Chaikin volatility: rate of change of the EMA of the high-low range, in percent."""
    if period < 2 or roc < 1 or len(bars) < period + roc:
        return None
    ranges: list[float] = []
    for bar in bars[-(period + roc) :]:
        ranges.append(max(0.0, float(bar.h) - float(bar.l)))
    ema_now = _ema_of(ranges, period)
    ema_then = _ema_of(ranges[:-roc], period) if len(ranges) - roc >= period else None
    if ema_now is None or ema_then is None or ema_then <= 0:
        return None
    return (ema_now - ema_then) / ema_then * 100.0


def market_facilitation_index(bars: list[Bar], period: int = 20) -> float | None:
    """Bill Williams' Market Facilitation Index: (high - low) / volume of the last bar."""
    if period < 2 or len(bars) < period:
        return None
    last = bars[-1]
    volume = float(last.v)
    if volume <= 0:
        return None
    return max(0.0, float(last.h) - float(last.l)) / volume


def vertical_horizontal_filter(closes: list[float], period: int = 28) -> float | None:
    """Vertical Horizontal Filter: trend (high-low) over the noise (sum of absolute changes)."""
    if period < 2 or len(closes) < period + 1:
        return None
    window = closes[-(period + 1) :]
    span = max(window) - min(window)
    noise = 0.0
    for index in range(1, len(window)):
        noise += abs(window[index] - window[index - 1])
    if noise <= 0:
        return None
    return span / noise

def _wma(values: list[float], period: int) -> float | None:
    if period < 2 or len(values) < period:
        return None
    window = values[-period:]
    weight_sum = period * (period + 1) / 2
    return sum((index + 1) * value for index, value in enumerate(window)) / weight_sum


def coppock_curve(bars: list[Bar], roc_long: int = 14, roc_short: int = 11, wma: int = 10) -> float | None:
    """Coppock curve: the WMA of the sum of two rate-of-change lines."""
    if roc_long < 2 or roc_short < 2 or wma < 2:
        return None
    closes = [float(bar.c) for bar in bars]
    need = max(roc_long, roc_short) + wma
    if len(closes) < need:
        return None
    values: list[float] = []
    for index in range(len(closes) - wma, len(closes)):
        long_base = closes[index - roc_long]
        short_base = closes[index - roc_short]
        if long_base <= 0 or short_base <= 0:
            return None
        values.append((closes[index] / long_base - 1.0) * 100.0 + (closes[index] / short_base - 1.0) * 100.0)
    return _wma(values, wma)


def elder_impulse(bars: list[Bar]) -> str | None:
    """Elder Impulse System: 'up' when the EMA13 rises and the MACD histogram rises."""
    if len(bars) < 40:
        return None
    closes = [float(bar.c) for bar in bars]
    ema_now = _ema_at(closes, 13)
    ema_prev = _ema_at(closes[:-1], 13)
    hist_now = _macd_hist_at(closes)
    hist_prev = _macd_hist_at(closes[:-1])
    if ema_now is None or ema_prev is None or hist_now is None or hist_prev is None:
        return None
    ema_up = ema_now > ema_prev
    hist_up = hist_now > hist_prev
    if ema_up and hist_up:
        return "up"
    if not ema_up and not hist_up:
        return "down"
    return "neutral"


def _ema_at(values: list[float], period: int) -> float | None:
    if period < 2 or len(values) < period:
        return None
    alpha = 2.0 / (period + 1)
    current = sum(values[:period]) / period
    for value in values[period:]:
        current = alpha * value + (1 - alpha) * current
    return current


def _macd_hist_at(closes: list[float]) -> float | None:
    if len(closes) < 26:
        return None
    fast_series = _ema_series(closes, 12)
    slow_series = _ema_series(closes, 26)
    history: list[float] = []
    for index in range(25, len(closes)):
        fast = fast_series[index]
        slow = slow_series[index]
        if fast is None or slow is None:
            continue
        history.append(fast - slow)
    if len(history) < 9:
        return None
    signal = _ema_at(history, 9)
    if signal is None:
        return None
    return history[-1] - signal


def adxr(bars: list[Bar], period: int = 14) -> float | None:
    """ADX rating: the average of today's ADX and the ADX ``period`` bars ago."""
    from server.strategy.indicators import adx

    if period < 2 or len(bars) < period * 3 + 2:
        return None
    now = adx(bars, period)
    past = adx(bars[:-period], period)
    if now is None or past is None:
        return None
    return (now + past) / 2.0


def t3_slope(bars: list[Bar], period: int = 5, vfactor: float = 0.7) -> float | None:
    """Tillson T3 moving average slope over the last bar, in percent."""
    if period < 2 or len(bars) < period * 6 + 2:
        return None
    closes = [float(bar.c) for bar in bars]
    series: list[float] = closes
    for _ in range(6):
        out: list[float] = []
        alpha = 2.0 / (period + 1)
        current = series[0]
        for value in series:
            current = alpha * value + (1 - alpha) * current
            out.append(current)
        series = out
    if len(series) < 2 or series[-2] <= 0:
        return None
    return (series[-1] / series[-2] - 1.0) * 100.0


def linear_regression_r2(bars: list[Bar], period: int = 20) -> tuple[float, float] | None:
    """R squared and slope in percent per bar of the close over the last ``period`` bars."""
    if period < 3 or len(bars) < period:
        return None
    window = [float(bar.c) for bar in bars[-period:]]
    n = period
    mean_x = (n - 1) / 2.0
    mean_y = sum(window) / n
    denominator = sum((index - mean_x) ** 2 for index in range(n))
    if denominator <= 0:
        return None
    slope = sum((index - mean_x) * (window[index] - mean_y) for index in range(n)) / denominator
    intercept = mean_y - slope * mean_x
    ss_tot = sum((value - mean_y) ** 2 for value in window)
    ss_res = sum((window[index] - (intercept + slope * index)) ** 2 for index in range(n))
    if ss_tot <= 0:
        return None
    r2 = max(0.0, 1.0 - ss_res / ss_tot)
    if mean_y <= 0:
        return None
    return r2, slope / mean_y * 100.0


def range_contraction(bars: list[Bar], period: int = 7) -> float | None:
    """The last bar range against the average range of the last ``period`` bars."""
    if period < 2 or len(bars) < period:
        return None
    window = bars[-period:]
    ranges = [max(0.0, float(bar.h) - float(bar.l)) for bar in window]
    average = sum(ranges) / len(ranges)
    if average <= 0:
        return None
    return ranges[-1] / average


def _wma_series(values: list[float], period: int) -> list[float]:
    """Weighted moving average value at each bar from the first full window."""
    if period < 2 or len(values) < period:
        return []
    weights = list(range(1, period + 1))
    total = sum(weights)
    out: list[float] = []
    for index in range(period - 1, len(values)):
        window = values[index - period + 1 : index + 1]
        out.append(sum(value * weight for value, weight in zip(window, weights, strict=False)) / total)
    return out


def hma_slope(bars: list[Bar], period: int = 20) -> float | None:
    """Hull moving average slope over the last bar, in percent."""
    if period < 4 or len(bars) < period + 2:
        return None
    half = max(1, period // 2)
    root = max(1, int(round(period ** 0.5)))
    if len(bars) < period + root:
        return None
    closes = [float(bar.c) for bar in bars[-(period + root) :]]
    half_wma = _wma_series(closes, half)
    full_wma = _wma_series(closes, period)
    if not half_wma or not full_wma:
        return None
    offset = period - half
    raw = [2.0 * half_wma[index + offset] - full_wma[index] for index in range(len(full_wma))]
    hma = _wma_series(raw, root)
    if len(hma) < 2 or hma[-2] <= 0:
        return None
    return (hma[-1] / hma[-2] - 1.0) * 100.0


def alma_slope(bars: list[Bar], period: int = 21, offset: float = 0.85, sigma: float = 6.0) -> float | None:
    """Arnaud Legoux moving average slope over the last bar, in percent."""
    if period < 3 or len(bars) < period + 1 or sigma <= 0:
        return None
    closes = [float(bar.c) for bar in bars[-(period + 1) :]]
    m = offset * (period - 1)
    s = period / sigma
    weights = [math.exp(-((index - m) ** 2) / (2.0 * s * s)) for index in range(period)]
    total = sum(weights)
    if total <= 0:
        return None
    last = sum(value * weight for value, weight in zip(closes[1:], weights, strict=False)) / total
    prev = sum(value * weight for value, weight in zip(closes[:-1], weights, strict=False)) / total
    if prev <= 0:
        return None
    return (last / prev - 1.0) * 100.0


def cmo(bars: list[Bar], period: int = 14) -> float | None:
    """Chande Momentum Oscillator (-100 to 100) at the last bar."""
    if period < 2 or len(bars) < period + 1:
        return None
    closes = [float(bar.c) for bar in bars[-(period + 1) :]]
    gains = 0.0
    losses = 0.0
    for index in range(1, len(closes)):
        change = closes[index] - closes[index - 1]
        if change > 0:
            gains += change
        elif change < 0:
            losses -= change
    total = gains + losses
    if total <= 0:
        return 0.0
    return 100.0 * (gains - losses) / total


def yang_zhang_volatility(bars: list[Bar], period: int = 10) -> float | None:
    """Yang-Zhang volatility estimator over the last ``period`` bars (fraction, not percent)."""
    if period < 2 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    overnight: list[float] = []
    intraday: list[float] = []
    rs: list[float] = []
    for index in range(1, len(window)):
        prev_close = float(window[index - 1].c)
        bar = window[index]
        o, h, low, c = float(bar.o), float(bar.h), float(bar.l), float(bar.c)
        if prev_close <= 0 or o <= 0 or h <= 0 or low <= 0 or c <= 0:
            return None
        overnight.append(math.log(o / prev_close))
        intraday.append(math.log(c / o))
        rs.append(math.log(h / c) * math.log(h / o) + math.log(low / c) * math.log(low / o))
    n = period
    mean_o = sum(overnight) / n
    mean_c = sum(intraday) / n
    var_o = sum((value - mean_o) ** 2 for value in overnight) / (n - 1)
    var_c = sum((value - mean_c) ** 2 for value in intraday) / (n - 1)
    var_rs = sum(rs) / n
    k = 0.34 / (1.34 + (n + 1) / (n - 1))
    variance = var_o + k * var_c + (1.0 - k) * var_rs
    if variance <= 0:
        return 0.0
    return math.sqrt(variance)


def yang_zhang_ratio(bars: list[Bar], short: int = 10, long: int = 50) -> float | None:
    """Short Yang-Zhang volatility against the long one."""
    if short < 2 or long < 2 or short >= long or len(bars) < long + 1:
        return None
    fast = yang_zhang_volatility(bars, short)
    slow = yang_zhang_volatility(bars, long)
    if fast is None or slow is None or slow <= 0:
        return None
    return fast / slow


def variance_ratio(bars: list[Bar], bars_window: int = 100, step: int = 5) -> float | None:
    """Lo-MacKinlay variance ratio: variance of ``step``-bar returns over step times the 1-bar variance."""
    if step < 2 or bars_window < step * 4 or len(bars) < bars_window + 1:
        return None
    closes = [float(bar.c) for bar in bars[-(bars_window + 1) :]]
    if any(value <= 0 for value in closes):
        return None
    logs = [math.log(value) for value in closes]
    one = [logs[index] - logs[index - 1] for index in range(1, len(logs))]
    multi = [logs[index] - logs[index - step] for index in range(step, len(logs))]
    if len(one) < 2 or len(multi) < 2:
        return None
    mean_one = sum(one) / len(one)
    var_one = sum((value - mean_one) ** 2 for value in one) / (len(one) - 1)
    if var_one <= 0:
        return None
    mean_multi = sum(multi) / len(multi)
    var_multi = sum((value - mean_multi) ** 2 for value in multi) / (len(multi) - 1)
    return var_multi / (step * var_one)


def mcginley_slope(bars: list[Bar], period: int = 14) -> float | None:
    """McGinley Dynamic slope over the last bar, in percent."""
    if period < 2 or len(bars) < period + 2:
        return None
    closes = [float(bar.c) for bar in bars[-(period + 1) :]]
    value = closes[0]
    previous = value
    for price in closes[1:]:
        if price <= 0 or value <= 0:
            return None
        ratio = price / value
        denominator = period * (ratio ** 4)
        if denominator == 0:
            return None
        previous = value
        value = value + (price - value) / denominator
    if previous <= 0:
        return None
    return (value / previous - 1.0) * 100.0


def heikin_ashi_trend(bars: list[Bar]) -> str | None:
    """Colour of the last Heikin-Ashi candle: 'up' or 'down'."""
    if len(bars) < 2:
        return None
    ha_open = (float(bars[0].o) + float(bars[0].c)) / 2.0
    ha_close = (float(bars[0].o) + float(bars[0].h) + float(bars[0].l) + float(bars[0].c)) / 4.0
    for bar in bars[1:]:
        o, h, low, c = float(bar.o), float(bar.h), float(bar.l), float(bar.c)
        ha_open = (ha_open + ha_close) / 2.0
        ha_close = (o + h + low + c) / 4.0
    if ha_close > ha_open:
        return "up"
    if ha_close < ha_open:
        return "down"
    return None


def chande_kroll_stop(
    bars: list[Bar], period: int = 10, atr_period: int = 10, mult: float = 1.0
) -> tuple[float, float] | None:
    """Chande Kroll stop: (long stop, short stop) at the last bar."""
    if period < 1 or atr_period < 1 or mult <= 0:
        return None
    if len(bars) < atr_period + 3 * period + 1:
        return None
    atr_values = atr_series(bars, atr_period)
    first_upper: list[float] = []
    first_lower: list[float] = []
    for index in range(len(bars) - 2 * period, len(bars)):
        upper: float | None = None
        lower: float | None = None
        for j in range(index - period + 1, index + 1):
            atr_value = atr_values[j]
            if atr_value is None:
                return None
            high_value = float(bars[j].h) - mult * atr_value
            low_value = float(bars[j].l) + mult * atr_value
            upper = high_value if upper is None else max(upper, high_value)
            lower = low_value if lower is None else min(lower, low_value)
        if upper is None or lower is None:
            return None
        first_upper.append(upper)
        first_lower.append(lower)
    return max(first_upper[-period:]), min(first_lower[-period:])


def zlema_slope(bars: list[Bar], period: int = 20) -> float | None:
    """Zero-lag EMA slope over the last bar, in percent."""
    if period < 2 or len(bars) < period + 2:
        return None
    lag = (period - 1) // 2
    closes = [float(bar.c) for bar in bars[-(period + lag + 1) :]]
    adjusted = [2.0 * closes[index] - closes[index - lag] for index in range(lag, len(closes))]
    series = _ema_series(adjusted, period)
    if len(series) < 2 or series[-1] is None or series[-2] is None or series[-2] <= 0:
        return None
    return (series[-1] / series[-2] - 1.0) * 100.0


def laguerre_rsi(bars: list[Bar], gamma: float = 0.5) -> float | None:
    """Ehlers Laguerre RSI from 0 to 1 at the last bar."""
    if len(bars) < 30 or gamma <= 0 or gamma >= 1:
        return None
    closes = [float(bar.c) for bar in bars[-120:]]
    l0 = l1 = l2 = l3 = closes[0]
    value = 0.0
    for price in closes[1:]:
        prev0, prev1, prev2, prev3 = l0, l1, l2, l3
        l0 = (1.0 - gamma) * price + gamma * prev0
        l1 = -gamma * l0 + prev0 + gamma * prev1
        l2 = -gamma * l1 + prev1 + gamma * prev2
        l3 = -gamma * l2 + prev2 + gamma * prev3
        cu = max(l0 - l1, 0.0) + max(l1 - l2, 0.0) + max(l2 - l3, 0.0)
        cd = max(l1 - l0, 0.0) + max(l2 - l1, 0.0) + max(l3 - l2, 0.0)
        value = cu / (cu + cd) if cu + cd > 0 else 0.0
    return value


def volume_oscillator(bars: list[Bar], short: int = 5, long: int = 20) -> float | None:
    """Volume oscillator: short EMA against long EMA of volume, in percent."""
    if short < 1 or long < 2 or short >= long or len(bars) < long + 1:
        return None
    volumes = [float(bar.v) for bar in bars[-(long + 1) :]]
    fast = _ema_series(volumes, short)
    slow = _ema_series(volumes, long)
    if fast[-1] is None or slow[-1] is None or slow[-1] <= 0:
        return None
    return (fast[-1] - slow[-1]) / slow[-1] * 100.0


def ad_line_slope(bars: list[Bar], period: int = 20) -> float | None:
    """Accumulation/Distribution line change over the last bars, in percent of the volume."""
    if period < 2 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) :]
    line = 0.0
    values: list[float] = []
    for bar in window:
        high, low, close, volume = float(bar.h), float(bar.l), float(bar.c), float(bar.v)
        span = high - low
        multiplier = ((close - low) - (high - close)) / span if span > 0 else 0.0
        line += multiplier * volume
        values.append(line)
    volume_sum = sum(float(bar.v) for bar in window[1:])
    if volume_sum <= 0:
        return None
    return (values[-1] - values[0]) / volume_sum * 100.0


def presidential_cycle_year(when: datetime) -> int:
    """Year of the four-year US presidential term: 1 is the year after the election."""
    return ((when.year - 2025) % 4) + 1


SYNODIC_MONTH = 29.530588853
NEW_MOON_REFERENCE = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)


def _utc_date(value: datetime):
    stamp = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc).date()


def pivot_levels(bars: list[Bar]) -> tuple[float, float, float] | None:
    """Classic floor pivots (pivot, R1, S1) from the previous UTC day."""
    if len(bars) < 2:
        return None
    last_day = _utc_date(bars[-1].t)
    day_bars: list[Bar] = []
    for bar in reversed(bars):
        stamp = _utc_date(bar.t)
        if stamp >= last_day:
            continue
        if not day_bars:
            day_bars.append(bar)
            continue
        if stamp == _utc_date(day_bars[-1].t):
            day_bars.append(bar)
        else:
            break
    if not day_bars:
        return None
    high = max(float(bar.h) for bar in day_bars)
    low = min(float(bar.l) for bar in day_bars)
    close = float(day_bars[0].c)
    pivot = (high + low + close) / 3.0
    return pivot, 2.0 * pivot - low, 2.0 * pivot - high


def first_bar_range(bars: list[Bar]) -> tuple[float, float] | None:
    """High and low of the first bar of the last UTC day."""
    if not bars:
        return None
    last_day = _utc_date(bars[-1].t)
    first = bars[-1]
    for bar in reversed(bars):
        if _utc_date(bar.t) != last_day:
            break
        first = bar
    return float(first.h), float(first.l)


def _volume_index_slope(bars: list[Bar], period: int, rising: bool) -> float | None:
    if period < 1 or len(bars) < period + 2:
        return None
    window = bars[-(period + 2) :]
    line = 1000.0
    values: list[float] = [line]
    for index in range(1, len(window)):
        prev = window[index - 1]
        bar = window[index]
        moves = float(bar.v) > float(prev.v) if rising else float(bar.v) < float(prev.v)
        if moves and float(prev.c) > 0:
            line *= float(bar.c) / float(prev.c)
        values.append(line)
    base = values[-1 - period]
    if base <= 0:
        return None
    return (values[-1] / base - 1.0) * 100.0


def nvi_slope(bars: list[Bar], period: int = 20) -> float | None:
    """Negative Volume Index slope over the last bars, in percent."""
    return _volume_index_slope(bars, period, rising=False)


def pvi_slope(bars: list[Bar], period: int = 20) -> float | None:
    """Positive Volume Index slope over the last bars, in percent."""
    return _volume_index_slope(bars, period, rising=True)


def anchored_vwap(bars: list[Bar]) -> float | None:
    """VWAP anchored at the first bar of the last UTC month."""
    if not bars:
        return None
    last = bars[-1].t if bars[-1].t.tzinfo else bars[-1].t.replace(tzinfo=timezone.utc)
    last = last.astimezone(timezone.utc)
    total_pv = 0.0
    total_v = 0.0
    for bar in reversed(bars):
        stamp = bar.t if bar.t.tzinfo else bar.t.replace(tzinfo=timezone.utc)
        stamp = stamp.astimezone(timezone.utc)
        if (stamp.year, stamp.month) != (last.year, last.month):
            break
        typical = (float(bar.h) + float(bar.l) + float(bar.c)) / 3.0
        volume = float(bar.v)
        total_pv += typical * volume
        total_v += volume
    if total_v <= 0:
        return None
    return total_pv / total_v


def darvas_box(bars: list[Bar], period: int = 20) -> tuple[float, float] | None:
    """Darvas box: highest high and lowest low of the bars before the last one."""
    if period < 2 or len(bars) < period + 1:
        return None
    window = bars[-(period + 1) : -1]
    return max(float(bar.h) for bar in window), min(float(bar.l) for bar in window)


def moon_phase(when: datetime) -> float:
    """Moon phase from 0 to 1: 0 is the new moon and 0.5 the full moon."""
    stamp = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    days = (stamp - NEW_MOON_REFERENCE).total_seconds() / 86400.0
    return (days % SYNODIC_MONTH) / SYNODIC_MONTH


def moon_window(when: datetime, phase: str = "new", days: int = 2) -> bool:
    """True when the date is within ``days`` of the new or full moon."""
    value = moon_phase(when)
    target = 0.0 if phase == "new" else 0.5
    distance = abs(value - target)
    distance = min(distance, 1.0 - distance)
    return distance * SYNODIC_MONTH <= days


def _frama_value(window: list[Bar]) -> float | None:
    """FRAMA value over one window of an even number of bars."""
    n = len(window)
    if n < 4 or n % 2:
        return None
    half = n // 2

    def span(part: list[Bar]) -> float:
        return max(float(bar.h) for bar in part) - min(float(bar.l) for bar in part)

    n1 = span(window[:half]) / half
    n2 = span(window[half:]) / half
    n3 = span(window) / n
    if n1 + n2 <= 0 or n3 <= 0:
        return None
    dimension = (math.log(n1 + n2) - math.log(n3)) / math.log(2.0)
    alpha = math.exp(-4.6 * (dimension - 1.0))
    alpha = min(max(alpha, 0.01), 1.0)
    value = float(window[0].c)
    for bar in window[1:]:
        value = alpha * float(bar.c) + (1.0 - alpha) * value
    return value


def frama_slope(bars: list[Bar], period: int = 16) -> float | None:
    """Fractal Adaptive Moving Average slope over the last bar, in percent."""
    if period < 4 or period % 2:
        period = 16
    if len(bars) < period + 1:
        return None
    now = _frama_value(bars[-period:])
    prev = _frama_value(bars[-(period + 1) : -1])
    if now is None or prev is None or prev <= 0:
        return None
    return (now / prev - 1.0) * 100.0


def ppo_histogram(bars: list[Bar], fast: int = 12, slow: int = 26, signal: int = 9) -> float | None:
    """Percentage Price Oscillator histogram: PPO minus its signal line."""
    if fast < 1 or slow <= fast or signal < 1:
        return None
    closes = [float(bar.c) for bar in bars]
    if len(closes) < slow + signal:
        return None
    fast_series = ema_series(closes, fast)
    slow_series = ema_series(closes, slow)
    ppo: list[float] = []
    for index in range(len(closes)):
        f = fast_series[index]
        s = slow_series[index]
        if f is None or s is None or s == 0:
            continue
        ppo.append((f - s) / s * 100.0)
    if len(ppo) < signal:
        return None
    line = ema(ppo, signal)
    if line is None:
        return None
    return ppo[-1] - line


def _ema_list(values: list[float], period: int) -> list[float]:
    k = 2.0 / (period + 1.0)
    out: list[float] = []
    value: float | None = None
    for item in values:
        value = item if value is None else item * k + value * (1.0 - k)
        out.append(value)
    return out


def smi(bars: list[Bar], period: int = 14, smooth: int = 3) -> float | None:
    """Stochastic Momentum Index from -100 to 100."""
    if period < 2 or smooth < 1 or len(bars) < period + smooth * 2:
        return None
    closes = [float(bar.c) for bar in bars]
    highs = [float(bar.h) for bar in bars]
    lows = [float(bar.l) for bar in bars]
    distances: list[float] = []
    ranges: list[float] = []
    for index in range(period - 1, len(bars)):
        hh = max(highs[index - period + 1 : index + 1])
        ll = min(lows[index - period + 1 : index + 1])
        middle = (hh + ll) / 2.0
        distances.append(closes[index] - middle)
        ranges.append(hh - ll)
    if not distances:
        return None
    d = _ema_list(_ema_list(distances, smooth), smooth)
    r = _ema_list(_ema_list(ranges, smooth), smooth)
    if r[-1] <= 0:
        return None
    value = 100.0 * d[-1] / (0.5 * r[-1])
    return min(max(value, -100.0), 100.0)


def pfe(bars: list[Bar], period: int = 10) -> float | None:
    """Polarized Fractal Efficiency from -100 to 100."""
    if period < 2 or len(bars) < period + 1:
        return None
    closes = [float(bar.c) for bar in bars[-(period + 1) :]]
    net = closes[-1] - closes[0]
    path = 0.0
    for index in range(1, len(closes)):
        path += math.hypot(closes[index] - closes[index - 1], 1.0)
    if path <= 0:
        return None
    straight = math.hypot(net, float(period))
    value = 100.0 * straight / path
    return value if net >= 0 else -value


def renko_trend(bars: list[Bar], brick_atr: float = 1.0, atr_period: int = 14) -> int | None:
    """Renko brick direction: 1 up, -1 down, 0 no brick yet."""
    if brick_atr <= 0 or len(bars) < atr_period + 2:
        return None
    size = atr(bars, atr_period)
    if size is None or size <= 0:
        return None
    brick = size * brick_atr
    closes = [float(bar.c) for bar in bars[-(atr_period + 2) :]]
    up = closes[0] + brick
    down = closes[0] - brick
    direction = 0
    for close in closes[1:]:
        while close >= up:
            direction = 1
            up += brick
            down = up - brick
        while close <= down:
            direction = -1
            down -= brick
            up = down + brick
    return direction


def forecast_oscillator(bars: list[Bar], period: int = 14) -> float | None:
    """Chande Forecast Oscillator: linear regression forecast against the close, in percent."""
    if period < 2 or len(bars) < period:
        return None
    closes = [float(bar.c) for bar in bars[-period:]]
    n = len(closes)
    mean_x = (n - 1) / 2.0
    mean_y = sum(closes) / n
    denom = sum((index - mean_x) ** 2 for index in range(n))
    if denom <= 0 or closes[-1] == 0:
        return None
    slope = sum((index - mean_x) * (closes[index] - mean_y) for index in range(n)) / denom
    intercept = mean_y - slope * mean_x
    forecast = intercept + slope * n
    return (forecast - closes[-1]) / closes[-1] * 100.0


def opex_week(when: datetime) -> bool:
    """True on the Monday to Friday week of the third Friday of the month."""
    stamp = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    day = stamp.astimezone(timezone.utc).date()
    first = day.replace(day=1)
    offset = (4 - first.weekday()) % 7
    third_friday = first.replace(day=1 + offset + 14)
    monday = third_friday.fromordinal(third_friday.toordinal() - 4)
    return monday <= day <= third_friday
