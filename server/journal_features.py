"""What the market looked like when a trade opened or a signal was skipped.

Pure functions over the candles the engine already keeps. Nothing here
predicts or scores: it only records the facts the attribution engine groups
later. The agent never reads raw candles; it reads the attribution summary.

Definitions, fixed before the data:

- Entry features are read on the signal bar: the last closed candle at or
  before the trade's open time (or the skipped signal's time).
- ``atr_pct`` is ATR(14) divided by the close, in percent. ``adx`` is ADX(14)
  and ``rsi`` is RSI(14); the strategy's own periods are used when it sets
  them, 14 otherwise, so the column exists even when the filter is off.
- ``tide_distance_pct`` is the close against SMA(200) in percent (or the
  strategy's trend filter when it sets one).
- ``breakout_atr`` is how far the close sits beyond the channel edge, in ATR.
  Zero means the close is inside the channel.
- ``btc_trend`` is BTC's close against its SMA(200): ``above`` or ``below``.
  ``btc_vol_pct`` is the annualized close-to-close volatility of the last 30
  daily closes. ``regime`` joins both: ``above_low``, ``above_normal``,
  ``above_high``, ``below_low``, ``below_normal``, ``below_high``.
- ``mfe_r`` and ``mae_r`` are the best and worst price moves while the trade
  was open, divided by the risk distance (entry to initial stop). The order
  inside one candle is unknown: a candle that touched both counts in both.
  When the kept candles do not cover the whole window the numbers stay null.
- ``capture`` is ``r / mfe_r`` when ``mfe_r > 0``; ``giveback_r`` is
  ``mfe_r - r``: what was left on the table.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .models import Bar
from .market.macro import (
    alt_season_pct,
    change_pct_at,
    days_since_halving,
    dispersion_pct,
    dxy_regime,
    percentile_at,
    ratio_series,
    spx_correlation,
    squeeze_percentile_before,
    sum_at,
    value_at,
    xs_momentum_percentile,
)
from .strategy.indicators import (
    ad_line_slope,
    anchored_vwap,
    adx,
    adxr,
    alma_slope,
    aroon_oscillator,
    atr,
    awesome_oscillator,
    balance_of_power,
    bollinger_bandwidth,
    bollinger_percent_b,
    cci,
    center_of_gravity,
    chaikin_volatility,
    connors_rsi,
    donchian_width,
    elder_ray,
    chaikin_money_flow,
    chaikin_oscillator,
    chande_kroll_stop,
    darvas_box,
    chandelier_direction,
    close_streak,
    cmo,
    coppock_curve,
    dollar_volume_millions,
    dpo,
    ease_of_movement,
    efficiency_ratio,
    elder_force_index,
    elder_impulse,
    fisher_transform,
    garman_klass_volatility,
    high_distance_pct,
    heikin_ashi_trend,
    hma_slope,
    hurst_exponent,
    highest,
    ichimoku_cloud_state,
    kama_slope,
    keltner_percent,
    klinger_volume_oscillator,
    linear_regression_r2,
    kst,
    laguerre_rsi,
    low_distance_pct,
    lowest,
    mcginley_slope,
    moon_phase,
    macd_histogram,
    market_facilitation_index,
    mass_index,
    mfi,
    nvi_slope,
    obv_trend,
    opex_week,
    first_bar_range,
    forecast_oscillator,
    frama_slope,
    parabolic_sar,
    parkinson_volatility,
    pfe,
    ppo_histogram,
    pivot_levels,
    presidential_cycle_year,
    pvi_slope,
    price_volume_trend,
    range_contraction,
    rate_of_change,
    renko_trend,
    realized_skewness,
    realized_volatility_pct,
    relative_vigor_index,
    return_autocorrelation,
    rsi,
    rsi_divergence,
    schaff_trend_cycle,
    shannon_entropy,
    sma,
    smi,
    stochastic_kd,
    stochastic_rsi,
    supertrend_direction,
    t3_slope,
    trix,
    true_strength_index,
    twiggs_money_flow,
    variance_ratio,
    ttm_squeeze,
    ulcer_index,
    ultimate_oscillator,
    vertical_horizontal_filter,
    volume_rank,
    volume_oscillator,
    vortex,
    vwap_distance_pct,
    williams_r,
    yang_zhang_ratio,
    zlema_slope,
    zscore,
)
from .strategy.regime import ethbtc_regime, market_breadth_pct

FEATURE_SCHEMA = 1
REGIME_SMA_BARS = 200
VOL_LOOKBACK_DAYS = 30
CORR_LOOKBACK_DAYS = 90
CORR_MIN_DAYS = 20
DEFAULT_ATR_PERIOD = 14
DEFAULT_ADX_PERIOD = 14
DEFAULT_RSI_PERIOD = 14
VOLUME_PERIOD = 20
VOL_LOW = 40.0
VOL_HIGH = 65.0

# The reasons a signal can be skipped. Strategy filters come from the
# strategy's own confirmation phase; the rest are the engine gates.
SKIP_REASONS = (
    "strategy_filter_adx",
    "strategy_filter_rsi",
    "strategy_filter_volume",
    "strategy_filter_breakout",
    "strategy_filter_atr",
    "strategy_filter_momentum",
    "strategy_filter_slope",
    "strategy_filter_weekday",
    "strategy_filter_month",
    "strategy_filter",
    "outside_window",
    "stale_data",
    "edge_below_cost",
    "funding_too_high",
    "funding_too_low",
    "stale_signal",
    "cooldown_active",
    "not_selected",
)

_MONTH_WORDS = (
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
)


def _utc(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, places: int = 4) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value, places)


def _slice(bars: list[Bar] | None, when: datetime | None) -> list[Bar]:
    if not bars or when is None:
        return []
    out: list[Bar] = []
    for bar in bars:
        stamp = _utc(bar.t)
        if stamp is not None and stamp <= when:
            out.append(bar)
    return out


def _bar_step_minutes(bars: list[Bar]) -> float:
    if len(bars) < 2:
        return 240.0
    first = _utc(bars[-2].t)
    second = _utc(bars[-1].t)
    if first is None or second is None:
        return 240.0
    step = (second - first).total_seconds() / 60.0
    return step if step > 0 else 240.0


def _daily_closes(bars: list[Bar]) -> dict[date, float]:
    closes: dict[date, float] = {}
    for bar in bars:
        stamp = _utc(bar.t)
        if stamp is not None:
            closes[stamp.date()] = float(bar.c)
    return closes


def btc_regime(btc_bars: list[Bar] | None, when: datetime | None) -> dict[str, Any]:
    """BTC against its SMA(200) and its recent volatility, at ``when``."""
    window = _slice(btc_bars, when)
    empty = {
        "btc_trend": "unknown",
        "btc_distance_pct": None,
        "btc_vol_pct": None,
        "btc_vol_bucket": "unknown",
        "regime": "unknown",
    }
    if len(window) < REGIME_SMA_BARS:
        return empty
    closes = [float(bar.c) for bar in window]
    tide = sma(closes, REGIME_SMA_BARS)
    if tide is None or tide <= 0:
        return empty
    close = closes[-1]
    trend = "above" if close > tide else "below"
    distance = (close / tide - 1.0) * 100.0
    days = _daily_closes(window)
    ordered = sorted(days)
    returns: list[float] = []
    for index in range(1, len(ordered)):
        if (ordered[index] - ordered[index - 1]).days != 1:
            continue
        previous = days[ordered[index - 1]]
        if previous > 0:
            returns.append(days[ordered[index]] / previous - 1.0)
    recent = returns[-VOL_LOOKBACK_DAYS:]
    vol: float | None = None
    if len(recent) >= 10:
        mean = sum(recent) / len(recent)
        variance = sum((value - mean) ** 2 for value in recent) / len(recent)
        vol = math.sqrt(variance) * math.sqrt(365.0) * 100.0
    bucket = "unknown"
    if vol is not None:
        bucket = "low" if vol < VOL_LOW else "high" if vol > VOL_HIGH else "normal"
    regime = f"{trend}_{bucket}" if bucket != "unknown" else "unknown"
    return {
        "btc_trend": trend,
        "btc_distance_pct": _round(distance, 2),
        "btc_vol_pct": _round(vol, 2),
        "btc_vol_bucket": bucket,
        "regime": regime,
    }


def indicator_snapshot(
    bars: list[Bar] | None,
    when: datetime | None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """ATR, ADX, RSI, trend distance, breakout size and volume at ``when``."""
    settings = params if isinstance(params, dict) else {}
    window = _slice(bars, when)
    empty = {
        "atr_pct": None,
        "adx": None,
        "rsi": None,
        "tide_distance_pct": None,
        "breakout_atr": None,
        "channel_side": "unknown",
        "volume_ratio": None,
        "body_position": None,
        "upper_wick_pct": None,
        "lower_wick_pct": None,
        "volume_rank": None,
        "dollar_volume_m": None,
        "rsi_div_kind": None,
        "rsi_div_gap": None,
        "momentum_pct": None,
        "momentum_30d_pct": None,
        "streak": None,
        "high_dist_pct": None,
        "obv_trend": None,
        "vwap_dist_pct": None,
        "macd_hist": None,
        "stoch_k": None,
        "stoch_d": None,
        "bb_pct_b": None,
        "mfi": None,
        "cci": None,
        "supertrend": None,
        "ichi_cloud": None,
        "psar": None,
        "keltner_pct": None,
        "willr": None,
        "roc": None,
        "aroon": None,
        "cmf": None,
        "ao": None,
        "parkinson_vol": None,
        "vortex": None,
        "trix": None,
        "klinger": None,
        "klinger_signal": None,
        "force": None,
        "eom": None,
        "chandelier": None,
        "efficiency": None,
        "ulcer": None,
        "ttm": None,
        "chaikin_osc": None,
        "dpo": None,
        "kst": None,
        "kst_signal": None,
        "mass_index": None,
        "bop": None,
        "fisher": None,
        "pvt": None,
        "realized_skew": None,
        "autocorr": None,
        "hurst": None,
        "entropy": None,
        "gk_vol": None,
        "rvi": None,
        "rvi_signal": None,
        "cog": None,
        "cog_signal": None,
        "stochrsi_k": None,
        "stochrsi_d": None,
        "zscore": None,
        "elder_bull": None,
        "elder_bear": None,
        "tsi": None,
        "tsi_signal": None,
        "stc": None,
        "connors": None,
        "uo": None,
        "kama": None,
        "twiggs": None,
        "bbw": None,
        "donch_width": None,
        "cvol": None,
        "bwmfi": None,
        "vhf": None,
        "coppock": None,
        "impulse": None,
        "adxr": None,
        "t3_slope": None,
        "linreg_r2": None,
        "range_ratio": None,
        "hma_slope": None,
        "alma_slope": None,
        "cmo": None,
        "yz_ratio": None,
        "variance_ratio": None,
        "mcginley_slope": None,
        "ha_trend": None,
        "cks_state": None,
        "zlema_slope": None,
        "laguerre_rsi": None,
        "vol_osc": None,
        "ad_slope": None,
        "pivot_state": None,
        "orb_state": None,
        "nvi_slope": None,
        "pvi_slope": None,
        "avwap_dist": None,
        "darvas_state": None,
        "frama_slope": None,
        "ppo_hist": None,
        "smi": None,
        "pfe": None,
        "renko_state": None,
        "cfo": None,
    }
    if not window:
        return empty
    last = window[-1]
    closes = [float(bar.c) for bar in window]
    atr_period = int(settings.get("atr_period") or DEFAULT_ATR_PERIOD)
    atr_value = atr(window, atr_period) if atr_period > 0 else None
    atr_pct = atr_value / last.c * 100.0 if atr_value is not None and last.c > 0 else None
    adx_period = int(settings.get("adx_period") or 0) or DEFAULT_ADX_PERIOD
    adx_value = adx(window, adx_period) if adx_period > 0 else None
    rsi_period = int(settings.get("rsi_period") or 0) or DEFAULT_RSI_PERIOD
    rsi_value = rsi(closes, rsi_period) if rsi_period > 0 else None
    step = _bar_step_minutes(window)
    filter_bars = int(settings.get("filter") or 0)
    filter_days = int(settings.get("filter_days") or 0)
    if filter_days > 0:
        filter_bars = max(1, int(round(filter_days * 1440.0 / step)))
    tide = sma(closes, filter_bars) if filter_bars > 0 else None
    tide_distance = (last.c / tide - 1.0) * 100.0 if tide is not None and tide > 0 else None
    channel = int(settings.get("channel") or 100)
    history = window[:-1]
    upper = highest(history, channel) if channel > 0 else None
    lower = lowest(history, channel) if channel > 0 else None
    channel_side = "unknown"
    breakout_atr: float | None = None
    if upper is not None and lower is not None:
        if last.c > upper:
            channel_side = "above"
            breakout_atr = (last.c - upper) / atr_value if atr_value and atr_value > 0 else None
        elif last.c < lower:
            channel_side = "below"
            breakout_atr = (lower - last.c) / atr_value if atr_value and atr_value > 0 else None
        else:
            channel_side = "inside"
            breakout_atr = 0.0
    volume_ratio: float | None = None
    if len(window) > VOLUME_PERIOD:
        average = sma([float(bar.v) for bar in history], VOLUME_PERIOD)
        if average is not None and average > 0:
            volume_ratio = float(last.v) / average
    span = last.h - last.l
    body_position = (last.c - last.l) / span if span > 0 else None
    upper_wick = (last.h - max(last.o, last.c)) / span * 100.0 if span > 0 else None
    lower_wick = (min(last.o, last.c) - last.l) / span * 100.0 if span > 0 else None
    vol_rank = volume_rank(window, 200)
    dollar_vol = dollar_volume_millions(window, 50)
    div = rsi_divergence(window, rsi_period, 20) if rsi_period > 0 else None
    momentum_pct: float | None = None
    momentum_days = int(settings.get("momentum_days") or 0)
    if momentum_days > 0:
        back = max(1, int(round(momentum_days * 1440.0 / step)))
        if len(window) > back and window[-1 - back].c > 0:
            momentum_pct = (last.c / window[-1 - back].c - 1.0) * 100.0
    momentum_30d_pct: float | None = None
    back_30d = max(1, int(round(30 * 1440.0 / step)))
    if len(window) > back_30d and window[-1 - back_30d].c > 0:
        momentum_30d_pct = (last.c / window[-1 - back_30d].c - 1.0) * 100.0
    streak = close_streak(window)
    back_year = max(1, int(round(365 * 1440.0 / step)))
    high_dist = high_distance_pct(window, back_year)
    low_dist = low_distance_pct(window, back_year)
    high_dist_pct = high_dist if high_dist is not None else low_dist
    obv = obv_trend(window, 20)
    vwap_dist = vwap_distance_pct(window, 120)
    macd_hist = macd_histogram(window, 12, 26, 9)
    kd = stochastic_kd(window, 14, 3)
    bb_pct_b = bollinger_percent_b(window, 20, 2.0)
    mfi_value = mfi(window, 14)
    cci_value = cci(window, 20)
    supertrend = supertrend_direction(window, 10, 3.0)
    ichi_cloud = ichimoku_cloud_state(window, 9, 26, 52)
    psar = parabolic_sar(window, 0.02, 0.2)
    keltner_pct = keltner_percent(window, 20, 2.0)
    willr = williams_r(window, 14)
    roc = rate_of_change(window, 20)
    aroon = aroon_oscillator(window, 25)
    cmf = chaikin_money_flow(window, 20)
    ao = awesome_oscillator(window, 5, 34)
    parkinson_vol = parkinson_volatility(window, 14)
    vortex_value = vortex(window, 14)
    trix_value = trix(window, 15)
    klinger = klinger_volume_oscillator(window, 34, 55, 13)
    force_value = elder_force_index(window, 13)
    eom_value = ease_of_movement(window, 14)
    chandelier = chandelier_direction(window, 22, 3.0)
    efficiency = efficiency_ratio(window, 20)
    ulcer = ulcer_index(window, 14)
    ttm = ttm_squeeze(window, 20, 2.0, 20, 1.5)
    chaikin_osc = chaikin_oscillator(window, 3, 10)
    dpo_value = dpo(window, 20)
    kst_values = kst(window, 9)
    mass_value = mass_index(window, 9, 25)
    bop_value = balance_of_power(window, 14)
    fisher_value = fisher_transform(window, 10)
    pvt_value = price_volume_trend(window, 20)
    skew_value = realized_skewness(window, 20)
    autocorr_value = return_autocorrelation(window, 20)
    hurst_value = hurst_exponent(closes, 100)
    entropy_value = shannon_entropy(closes, 50, 8)
    gk_value = garman_klass_volatility(window, 20)
    rvi_values = relative_vigor_index(window, 10)
    cog_values = center_of_gravity(closes, 10)
    stochrsi_values = stochastic_rsi(closes, 14, 3)
    zscore_value = zscore(closes, 50)
    ray_values = elder_ray(window, 13)
    tsi_values = true_strength_index(window, 25, 13, 13)
    stc_value = schaff_trend_cycle(window, 23, 50, 10)
    connors_value = connors_rsi(window, 3, 2, 100)
    uo_value = ultimate_oscillator(window, 7, 14, 28)
    kama_value = kama_slope(window, 10, 2, 30)
    twiggs_value = twiggs_money_flow(window, 21)
    bbw_value = bollinger_bandwidth(closes, 20, 2.0)
    donch_value = donchian_width(window, 20)
    cvol_value = chaikin_volatility(window, 10, 10)
    bwmfi_value = market_facilitation_index(window, 20)
    vhf_value = vertical_horizontal_filter(closes, 28)
    coppock_value = coppock_curve(window, 14, 11, 10)
    impulse_value = elder_impulse(window)
    adxr_value = adxr(window, 14)
    t3_value = t3_slope(window, 5)
    linreg_value = linear_regression_r2(window, 20)
    range_value = range_contraction(window, 7)
    hma_value = hma_slope(window, 20)
    alma_value = alma_slope(window, 21)
    cmo_value = cmo(window, 14)
    yz_value = yang_zhang_ratio(window, 10, 50)
    vr_value = variance_ratio(window, 100, 5)
    mcginley_value = mcginley_slope(window, 14)
    ha_value = heikin_ashi_trend(window)
    cks_value = chande_kroll_stop(window, 10, 10, 1.0)
    cks_state = None
    if cks_value is not None:
        close = float(window[-1].c)
        if close >= cks_value[0]:
            cks_state = "above_long"
        elif close <= cks_value[1]:
            cks_state = "below_short"
        else:
            cks_state = "inside"
    zlema_value = zlema_slope(window, 20)
    laguerre_value = laguerre_rsi(window, 0.5)
    vol_osc_value = volume_oscillator(window, 5, 20)
    ad_value = ad_line_slope(window, 20)
    levels = pivot_levels(window)
    pivot_state = None
    if levels is not None:
        close = float(window[-1].c)
        if close >= levels[1]:
            pivot_state = "above_r1"
        elif close >= levels[0]:
            pivot_state = "above_p"
        elif close <= levels[2]:
            pivot_state = "below_s1"
        else:
            pivot_state = "below_p"
    opening = first_bar_range(window)
    orb_state = None
    if opening is not None:
        close = float(window[-1].c)
        if close > opening[0]:
            orb_state = "above_high"
        elif close < opening[1]:
            orb_state = "below_low"
        else:
            orb_state = "inside"
    nvi_value = nvi_slope(window, 20)
    pvi_value = pvi_slope(window, 20)
    anchor = anchored_vwap(window)
    avwap_dist = (float(window[-1].c) / anchor - 1.0) * 100.0 if anchor and anchor > 0 else None
    box = darvas_box(window, 20)
    darvas_state = None
    if box is not None:
        close = float(window[-1].c)
        if close > box[0]:
            darvas_state = "above_high"
        elif close < box[1]:
            darvas_state = "below_low"
        else:
            darvas_state = "inside"
    frama_value = frama_slope(window, 16)
    ppo_value = ppo_histogram(window, 12, 26, 9)
    smi_value = smi(window, 14, 3)
    pfe_value = pfe(window, 10)
    renko_value = renko_trend(window, 1.0)
    renko_state = None if renko_value is None else ("up" if renko_value == 1 else "down" if renko_value == -1 else "none")
    cfo_value = forecast_oscillator(window, 14)
    return {
        "atr_pct": _round(atr_pct, 3),
        "adx": _round(adx_value, 2),
        "rsi": _round(rsi_value, 2),
        "tide_distance_pct": _round(tide_distance, 2),
        "breakout_atr": _round(breakout_atr, 3),
        "channel_side": channel_side,
        "volume_ratio": _round(volume_ratio, 3),
        "body_position": _round(body_position, 3),
        "upper_wick_pct": _round(upper_wick, 1),
        "lower_wick_pct": _round(lower_wick, 1),
        "volume_rank": _round(vol_rank, 1),
        "dollar_volume_m": _round(dollar_vol, 3),
        "rsi_div_kind": div[0] if div else None,
        "rsi_div_gap": _round(div[1], 2) if div else None,
        "momentum_pct": _round(momentum_pct, 2),
        "momentum_30d_pct": _round(momentum_30d_pct, 2),
        "streak": streak,
        "high_dist_pct": _round(high_dist_pct, 1),
        "obv_trend": obv,
        "vwap_dist_pct": _round(vwap_dist, 2),
        "macd_hist": _round(macd_hist, 2),
        "stoch_k": _round(kd[0], 1) if kd else None,
        "stoch_d": _round(kd[1], 1) if kd else None,
        "bb_pct_b": _round(bb_pct_b, 3),
        "mfi": _round(mfi_value, 1),
        "cci": _round(cci_value, 1),
        "supertrend": supertrend,
        "ichi_cloud": ichi_cloud,
        "psar": psar,
        "keltner_pct": _round(keltner_pct, 3),
        "willr": _round(willr, 1),
        "roc": _round(roc, 2),
        "aroon": _round(aroon, 1),
        "cmf": _round(cmf, 3),
        "ao": _round(ao, 2),
        "parkinson_vol": _round(parkinson_vol, 3),
        "vortex": _round(vortex_value, 3),
        "trix": _round(trix_value, 3),
        "klinger": _round(klinger[0], 1) if klinger else None,
        "klinger_signal": _round(klinger[1], 1) if klinger else None,
        "force": _round(force_value, 1),
        "eom": _round(eom_value, 3),
        "chandelier": chandelier,
        "efficiency": _round(efficiency, 3),
        "ulcer": _round(ulcer, 3),
        "ttm": ttm,
        "chaikin_osc": _round(chaikin_osc, 1),
        "dpo": _round(dpo_value, 2),
        "kst": _round(kst_values[0], 2) if kst_values else None,
        "kst_signal": _round(kst_values[1], 2) if kst_values else None,
        "mass_index": _round(mass_value, 2),
        "bop": _round(bop_value, 3),
        "fisher": _round(fisher_value, 2),
        "pvt": _round(pvt_value, 2),
        "realized_skew": _round(skew_value, 3),
        "autocorr": _round(autocorr_value, 3),
        "hurst": _round(hurst_value, 3),
        "entropy": _round(entropy_value, 3),
        "gk_vol": _round(gk_value, 3),
        "rvi": _round(rvi_values[0], 3) if rvi_values else None,
        "rvi_signal": _round(rvi_values[1], 3) if rvi_values else None,
        "cog": _round(cog_values[0], 2) if cog_values else None,
        "cog_signal": _round(cog_values[1], 2) if cog_values else None,
        "stochrsi_k": _round(stochrsi_values[0], 1) if stochrsi_values else None,
        "stochrsi_d": _round(stochrsi_values[1], 1) if stochrsi_values else None,
        "zscore": _round(zscore_value, 2),
        "elder_bull": _round(ray_values[0], 2) if ray_values else None,
        "elder_bear": _round(ray_values[1], 2) if ray_values else None,
        "tsi": _round(tsi_values[0], 1) if tsi_values else None,
        "tsi_signal": _round(tsi_values[1], 1) if tsi_values else None,
        "stc": _round(stc_value, 1),
        "connors": _round(connors_value, 1),
        "uo": _round(uo_value, 1),
        "kama": _round(kama_value, 3),
        "twiggs": _round(twiggs_value, 1),
        "bbw": _round(bbw_value, 2),
        "donch_width": _round(donch_value, 2),
        "cvol": _round(cvol_value, 1),
        "bwmfi": _round(bwmfi_value, 4),
        "vhf": _round(vhf_value, 2),
        "coppock": _round(coppock_value, 2),
        "impulse": impulse_value,
        "adxr": _round(adxr_value, 2),
        "t3_slope": _round(t3_value, 4),
        "linreg_r2": _round(linreg_value[0], 3) if linreg_value else None,
        "range_ratio": _round(range_value, 3),
        "hma_slope": _round(hma_value, 4),
        "alma_slope": _round(alma_value, 4),
        "cmo": _round(cmo_value, 2),
        "yz_ratio": _round(yz_value, 3),
        "variance_ratio": _round(vr_value, 3),
        "mcginley_slope": _round(mcginley_value, 4),
        "ha_trend": ha_value,
        "cks_state": cks_state,
        "zlema_slope": _round(zlema_value, 4),
        "laguerre_rsi": _round(laguerre_value, 3),
        "vol_osc": _round(vol_osc_value, 2),
        "ad_slope": _round(ad_value, 2),
        "pivot_state": pivot_state,
        "orb_state": orb_state,
        "nvi_slope": _round(nvi_value, 3),
        "pvi_slope": _round(pvi_value, 3),
        "avwap_dist": _round(avwap_dist, 2),
        "darvas_state": darvas_state,
        "frama_slope": _round(frama_value, 4),
        "ppo_hist": _round(ppo_value, 4),
        "smi": _round(smi_value, 2),
        "pfe": _round(pfe_value, 2),
        "renko_state": renko_state,
        "cfo": _round(cfo_value, 4),
    }


def correlation_to_btc(
    symbol_bars: list[Bar] | None,
    btc_bars: list[Bar] | None,
    when: datetime | None,
    lookback_days: int = CORR_LOOKBACK_DAYS,
) -> float | None:
    """Daily-return correlation with BTC over the last ``lookback_days`` days."""
    left = _daily_closes(_slice(symbol_bars, when))
    right = _daily_closes(_slice(btc_bars, when))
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
    xs = xs[-lookback_days:]
    ys = ys[-lookback_days:]
    if len(xs) < CORR_MIN_DAYS:
        return None
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    var_x = sum((x - mean_x) ** 2 for x in xs)
    var_y = sum((y - mean_y) ** 2 for y in ys)
    if var_x <= 0 or var_y <= 0:
        return None
    return _round(cov / math.sqrt(var_x * var_y), 3)


def _risk_distance(
    side: str,
    entry: float,
    exit_price: float | None,
    stop: float | None,
    r_multiple: float | None,
    pnl_net: float | None,
    pnl_gross: float | None,
) -> float | None:
    if (
        r_multiple is not None
        and abs(r_multiple) > 1e-12
        and pnl_net is not None
        and pnl_gross is not None
        and exit_price is not None
    ):
        move = (exit_price - entry) if side == "long" else (entry - exit_price)
        if abs(move) > 1e-12:
            value_per_price = pnl_gross / move
            risk_total = pnl_net / r_multiple
            if value_per_price > 0 and risk_total > 0:
                distance = risk_total / value_per_price
                if math.isfinite(distance) and distance > 0:
                    return distance
    if stop is not None:
        distance = abs(entry - stop)
        if distance > 0:
            return distance
    return None


def trade_excursions(trade: Any, bars: list[Bar] | None) -> dict[str, Any]:
    """MFE, MAE, capture and giveback for one closed trade."""
    get = trade.get if isinstance(trade, dict) else lambda key, default=None: getattr(trade, key, default)
    side = str(get("side") or "").lower()
    opened = _utc(get("opened_ts"))
    closed = _utc(get("closed_ts"))
    entry = _finite(get("entry_price"))
    exit_price = _finite(get("exit_price"))
    stop = _finite(get("stop_price"))
    realized = _finite(get("r_multiple"))
    pnl_net = _finite(get("pnl_net"))
    pnl_gross = _finite(get("pnl_gross"))
    empty = {
        "mfe_r": None,
        "mae_r": None,
        "capture": None,
        "giveback_r": None,
        "hold_bars": None,
        "mfe_covered": False,
    }
    if side not in ("long", "short") or opened is None or closed is None or entry is None or entry <= 0:
        return empty
    if opened > closed:
        return empty
    candles = [bar for bar in (bars or []) if _utc(bar.t) is not None]
    if not candles:
        return empty
    times = [_utc(bar.t) for bar in candles]
    first = times[0]
    last = times[-1]
    covered = first is not None and last is not None and first <= opened and last >= closed
    window = [bar for bar, stamp in zip(candles, times, strict=True) if stamp is not None and opened <= stamp <= closed]
    if not window:
        return empty
    high = max(float(bar.h) for bar in window)
    low = min(float(bar.l) for bar in window)
    if side == "long":
        favorable = max(0.0, high - entry)
        adverse = max(0.0, entry - low)
    else:
        favorable = max(0.0, entry - low)
        adverse = max(0.0, high - entry)
    risk = _risk_distance(side, entry, exit_price, stop, realized, pnl_net, pnl_gross)
    if risk is None:
        return {**empty, "hold_bars": len(window) if covered else None}
    mfe_r = favorable / risk
    mae_r = adverse / risk
    capture = realized / mfe_r if realized is not None and mfe_r > 0 else None
    giveback = mfe_r - realized if realized is not None else None
    return {
        "mfe_r": _round(mfe_r, 3),
        "mae_r": _round(mae_r, 3),
        "capture": _round(capture, 3),
        "giveback_r": _round(giveback, 3),
        "hold_bars": len(window) if covered else None,
        "mfe_covered": bool(covered),
    }


def _value(source: Any, key: str, default: Any = None) -> Any:
    if isinstance(source, dict):
        return source.get(key, default)
    return getattr(source, key, default)


def market_regime(market_bars: dict[str, list[Bar]] | None, when: datetime | None) -> dict[str, Any]:
    """Market breadth and the ETH/BTC regime at ``when``."""
    return {
        "breadth_pct": market_breadth_pct(market_bars, when),
        "ethbtc_regime": ethbtc_regime(market_bars, when),
    }


def _signal_bar_before(bars: list[Bar] | None, when: datetime | None) -> datetime | None:
    """The signal bar stamp: the last bar that closed at or before `when`."""
    if not bars or when is None:
        return None
    found = None
    for bar in bars:
        stamp = _utc(bar.t)
        if stamp is not None and stamp < when:
            found = stamp
        else:
            break
    return found


def _turn_of_month(when: datetime | None) -> int | None:
    """1 when the day is the last of its month or one of the first three, else 0."""
    if when is None:
        return None
    stamp = _utc(when)
    if stamp is None:
        return None
    next_day = stamp + timedelta(days=1)
    return 1 if next_day.month != stamp.month or stamp.day <= 3 else 0


def closed_features(
    trade: Any,
    *,
    bars: list[Bar] | None,
    btc_bars: list[Bar] | None = None,
    market_bars: dict[str, list[Bar]] | None = None,
    xs_bars: dict[str, list[Bar]] | None = None,
    macro: dict[str, Any] | None = None,
    funding_bps: float | None = None,
    correlation: float | None = None,
    params: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    note: str = "",
) -> dict[str, Any]:
    """The feature row of one closed trade, read at its open time."""
    opened = _utc(_value(trade, "opened_ts"))
    closed = _utc(_value(trade, "closed_ts"))
    entry = _finite(_value(trade, "entry_price"))
    exit_price = _finite(_value(trade, "exit_price"))
    stop = _finite(_value(trade, "stop_price"))
    target = _finite(_value(trade, "target_price"))
    side = str(_value(trade, "side") or "").lower()
    symbol = str(_value(trade, "symbol") or "")
    hold_hours = None
    if opened is not None and closed is not None:
        hold_hours = round(max(0.0, (closed - opened).total_seconds() / 3600.0), 2)
    snapshot = indicator_snapshot(bars, opened, params)
    regime = btc_regime(btc_bars, opened)
    breadth = market_regime(market_bars, opened)
    excursions = trade_excursions(trade, bars)
    macro_map = macro if isinstance(macro, dict) else {}
    signal_ts = _signal_bar_before(bars, opened)
    squeeze_pct = squeeze_percentile_before(bars or [], opened, 20, 200) if opened is not None else None
    xs_pct = (
        xs_momentum_percentile(xs_bars, symbol, signal_ts, 30)
        if xs_bars and signal_ts is not None
        else None
    )
    spx_corr = spx_correlation(bars, macro_map.get("SPX"), opened, 30) if opened is not None else None
    dxy_trend = dxy_regime(macro_map.get("DXY"), opened, 50) if opened is not None else None
    stables_flow = change_pct_at(macro_map.get("STABLES"), opened, 30) if opened is not None else None
    etf_flow = sum_at(macro_map.get("ETF_FLOW"), opened, 5) if opened is not None else None
    oi_change = change_pct_at(macro_map.get("BTC_OI"), opened, 1) if opened is not None else None
    oi_pct = percentile_at(macro_map.get("BTC_OI"), opened, 365) if opened is not None else None
    btc_corr_30d = correlation_to_btc(bars, btc_bars, opened, 30) if opened is not None else None
    eth_btc_corr = (
        correlation_to_btc(
            (market_bars or {}).get("ETH"), (market_bars or {}).get("BTC"), opened, 30
        )
        if opened is not None
        else None
    )
    vix = value_at(macro_map.get("VIX"), opened) if opened is not None else None
    yield_10y = value_at(macro_map.get("TNX"), opened) if opened is not None else None
    yield_trend = dxy_regime(macro_map.get("TNX"), opened, 50) if opened is not None else None
    gold_trend = dxy_regime(macro_map.get("GOLD"), opened, 200) if opened is not None else None
    basis_bps = value_at(macro_map.get("BTC_BASIS"), opened) if opened is not None else None
    taker_ratio = value_at(macro_map.get("TAKER_RATIO"), opened) if opened is not None else None
    top_trader_ratio = value_at(macro_map.get("TOP_TRADER"), opened) if opened is not None else None
    dvol = value_at(macro_map.get("DVOL"), opened) if opened is not None else None
    yield_curve = value_at(macro_map.get("YIELD_CURVE"), opened) if opened is not None else None
    credit_trend = dxy_regime(macro_map.get("CREDIT"), opened, 50) if opened is not None else None
    copper_trend = dxy_regime(macro_map.get("COPPER_GOLD"), opened, 50) if opened is not None else None
    spx_trend = dxy_regime(macro_map.get("SPX"), opened, 200) if opened is not None else None
    alt_season = alt_season_pct(xs_bars, signal_ts, 50) if xs_bars and signal_ts is not None else None
    dispersion = dispersion_pct(xs_bars, signal_ts, 30) if xs_bars and signal_ts is not None else None
    oil_trend = dxy_regime(macro_map.get("OIL"), opened, 50) if opened is not None else None
    carry_trend = dxy_regime(macro_map.get("CARRY"), opened, 50) if opened is not None else None
    vix3m = value_at(macro_map.get("VIX3M"), opened) if opened is not None else None
    vix_term = vix / vix3m if vix is not None and vix3m is not None and vix3m > 0 else None
    halving_days = days_since_halving(opened) if opened is not None else None
    move_trend = dxy_regime(macro_map.get("MOVE"), opened, 50) if opened is not None else None
    skew_trend = dxy_regime(macro_map.get("SKEW"), opened, 50) if opened is not None else None
    rut_trend = dxy_regime(macro_map.get("RUT"), opened, 200) if opened is not None else None
    arkk_trend = dxy_regime(macro_map.get("ARKK"), opened, 50) if opened is not None else None
    eem_trend = dxy_regime(macro_map.get("EEM"), opened, 50) if opened is not None else None
    wgmi_trend = dxy_regime(macro_map.get("WGMI"), opened, 50) if opened is not None else None
    vix9d = value_at(macro_map.get("VIX9D"), opened) if opened is not None else None
    vix9d_ratio = vix9d / vix if vix is not None and vix9d is not None and vix > 0 else None
    vvix_trend = dxy_regime(macro_map.get("VVIX"), opened, 50) if opened is not None else None
    realized_vol = realized_volatility_pct(_slice(bars, opened), 30) if opened is not None else None
    vrp = dvol - realized_vol if dvol is not None and realized_vol is not None else None
    tlt_trend = dxy_regime(macro_map.get("TLT"), opened, 50) if opened is not None else None
    hyg_trend = dxy_regime(macro_map.get("HYG"), opened, 50) if opened is not None else None
    slv_trend = dxy_regime(macro_map.get("SLV"), opened, 50) if opened is not None else None
    smh_trend = dxy_regime(macro_map.get("SMH"), opened, 50) if opened is not None else None
    usdjpy_trend = dxy_regime(macro_map.get("USDJPY"), opened, 50) if opened is not None else None
    vxn = value_at(macro_map.get("VXN"), opened) if opened is not None else None
    vxn_ratio = vxn / vix if vix is not None and vxn is not None and vix > 0 else None
    dbc_trend = dxy_regime(macro_map.get("DBC"), opened, 50) if opened is not None else None
    xle_trend = dxy_regime(macro_map.get("XLE"), opened, 50) if opened is not None else None
    fxi_trend = dxy_regime(macro_map.get("FXI"), opened, 50) if opened is not None else None
    audjpy_trend = dxy_regime(macro_map.get("AUDJPY"), opened, 50) if opened is not None else None
    jnk_trend = dxy_regime(macro_map.get("JNK"), opened, 50) if opened is not None else None
    xlu_trend = dxy_regime(macro_map.get("XLU"), opened, 50) if opened is not None else None
    mstr_trend = dxy_regime(macro_map.get("MSTR"), opened, 50) if opened is not None else None
    coin_trend = dxy_regime(macro_map.get("COIN"), opened, 50) if opened is not None else None
    iwm_trend = dxy_regime(macro_map.get("IWM"), opened, 50) if opened is not None else None
    vgk_trend = dxy_regime(macro_map.get("VGK"), opened, 50) if opened is not None else None
    ung_trend = dxy_regime(macro_map.get("UNG"), opened, 50) if opened is not None else None
    usdcad_trend = dxy_regime(macro_map.get("USDCAD"), opened, 50) if opened is not None else None
    xlf_trend = dxy_regime(macro_map.get("XLF"), opened, 50) if opened is not None else None
    xlk_trend = dxy_regime(macro_map.get("XLK"), opened, 50) if opened is not None else None
    lqd_trend = dxy_regime(macro_map.get("LQD"), opened, 50) if opened is not None else None
    gvz_trend = dxy_regime(macro_map.get("GVZ"), opened, 50) if opened is not None else None
    ewj_trend = dxy_regime(macro_map.get("EWJ"), opened, 50) if opened is not None else None
    xlp_trend = dxy_regime(macro_map.get("XLP"), opened, 50) if opened is not None else None
    cyclicals_trend = (
        dxy_regime(ratio_series(macro_map.get("XLY"), macro_map.get("XLP")), opened, 50)
        if opened is not None
        else None
    )
    energy_health_trend = (
        dxy_regime(ratio_series(macro_map.get("XLE"), macro_map.get("XLV")), opened, 50)
        if opened is not None
        else None
    )
    breakeven_trend = (
        dxy_regime(ratio_series(macro_map.get("TIP"), macro_map.get("TLT")), opened, 50)
        if opened is not None
        else None
    )
    gdx_trend = dxy_regime(macro_map.get("GDX"), opened, 50) if opened is not None else None
    ewg_trend = dxy_regime(macro_map.get("EWG"), opened, 50) if opened is not None else None
    value_growth_trend = (
        dxy_regime(ratio_series(macro_map.get("VTV"), macro_map.get("VUG")), opened, 50)
        if opened is not None
        else None
    )
    nasdaq_trend = (
        dxy_regime(ratio_series(macro_map.get("QQQ"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    credit_ratio_trend = (
        dxy_regime(ratio_series(macro_map.get("HYG"), macro_map.get("LQD")), opened, 50)
        if opened is not None
        else None
    )
    xbi_trend = dxy_regime(macro_map.get("XBI"), opened, 50) if opened is not None else None
    kre_trend = dxy_regime(macro_map.get("KRE"), opened, 50) if opened is not None else None
    presidential_year = presidential_cycle_year(opened) if opened is not None else None
    xlc_trend = (
        dxy_regime(ratio_series(macro_map.get("XLC"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    xli_trend = (
        dxy_regime(ratio_series(macro_map.get("XLI"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    xlb_trend = (
        dxy_regime(ratio_series(macro_map.get("XLB"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    ibit_trend = dxy_regime(macro_map.get("IBIT"), opened, 50) if opened is not None else None
    vnq_trend = (
        dxy_regime(ratio_series(macro_map.get("VNQ"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    moon_phase_value = round(moon_phase(opened), 3) if opened is not None else None
    soxx_trend = (
        dxy_regime(ratio_series(macro_map.get("SOXX"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    itb_trend = (
        dxy_regime(ratio_series(macro_map.get("ITB"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    xrt_trend = (
        dxy_regime(ratio_series(macro_map.get("XRT"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    ewz_trend = (
        dxy_regime(ratio_series(macro_map.get("EWZ"), macro_map.get("SPX")), opened, 50)
        if opened is not None
        else None
    )
    mara_trend = dxy_regime(macro_map.get("MARA"), opened, 50) if opened is not None else None
    opex_week_value = opex_week(opened) if opened is not None else None
    turn_of_month = _turn_of_month(opened)
    return {
        "schema": FEATURE_SCHEMA,
        "kind": "closed",
        "symbol": symbol,
        "side": side,
        "entry": _round(entry, 6),
        "exit": _round(exit_price, 6),
        "stop": _round(stop, 6),
        "target": _round(target, 6),
        "r": _round(_finite(_value(trade, "r_multiple")), 4),
        "pnl_net": _round(_finite(_value(trade, "pnl_net")), 2),
        "exit_reason": str(_value(trade, "exit_reason") or ""),
        "opened_ts": opened.isoformat() if opened else None,
        "closed_ts": closed.isoformat() if closed else None,
        "hold_hours": hold_hours,
        "hold_bars": excursions["hold_bars"],
        "mfe_r": excursions["mfe_r"],
        "mae_r": excursions["mae_r"],
        "capture": excursions["capture"],
        "giveback_r": excursions["giveback_r"],
        "mfe_covered": excursions["mfe_covered"],
        "weekday": opened.weekday() if opened else None,
        "hour": opened.hour if opened else None,
        "month": opened.month if opened else None,
        **snapshot,
        "funding_bps": _round(_finite(funding_bps), 3),
        "correlation": _round(_finite(correlation), 3),
        "squeeze_pct": _round(_finite(squeeze_pct), 1),
        "xs_momentum_pct": _round(_finite(xs_pct), 1),
        "spx_corr": _round(_finite(spx_corr), 3),
        "dxy_trend": dxy_trend,
        "stables_flow_30d": _round(_finite(stables_flow), 3),
        "etf_flow_5d": _round(_finite(etf_flow), 2),
        "oi_change_24h": _round(_finite(oi_change), 3),
        "oi_percentile": _round(_finite(oi_pct), 1),
        "btc_corr_30d": _round(_finite(btc_corr_30d), 3),
        "eth_btc_corr_30d": _round(_finite(eth_btc_corr), 3),
        "vix": _round(_finite(vix), 2),
        "yield_10y": _round(_finite(yield_10y), 3),
        "yield_trend": yield_trend,
        "gold_trend": gold_trend,
        "basis_bps": _round(_finite(basis_bps), 3),
        "day_of_month": opened.day if opened else None,
        "taker_ratio": _round(_finite(taker_ratio), 3),
        "top_trader_ratio": _round(_finite(top_trader_ratio), 3),
        "dvol": _round(_finite(dvol), 2),
        "yield_curve": _round(_finite(yield_curve), 3),
        "credit_trend": credit_trend,
        "copper_trend": copper_trend,
        "spx_trend": spx_trend,
        "alt_season": _round(_finite(alt_season), 2),
        "dispersion": _round(_finite(dispersion), 2),
        "oil_trend": oil_trend,
        "carry_trend": carry_trend,
        "vix_term": _round(_finite(vix_term), 3),
        "halving_days": halving_days,
        "move_trend": move_trend,
        "skew_trend": skew_trend,
        "rut_trend": rut_trend,
        "arkk_trend": arkk_trend,
        "eem_trend": eem_trend,
        "wgmi_trend": wgmi_trend,
        "vix9d_ratio": _round(_finite(vix9d_ratio), 3),
        "vvix_trend": vvix_trend,
        "vrp": _round(_finite(vrp), 2),
        "tlt_trend": tlt_trend,
        "hyg_trend": hyg_trend,
        "slv_trend": slv_trend,
        "smh_trend": smh_trend,
        "usdjpy_trend": usdjpy_trend,
        "vxn_ratio": _round(_finite(vxn_ratio), 3),
        "dbc_trend": dbc_trend,
        "xle_trend": xle_trend,
        "fxi_trend": fxi_trend,
        "audjpy_trend": audjpy_trend,
        "jnk_trend": jnk_trend,
        "xlu_trend": xlu_trend,
        "mstr_trend": mstr_trend,
        "coin_trend": coin_trend,
        "iwm_trend": iwm_trend,
        "vgk_trend": vgk_trend,
        "ung_trend": ung_trend,
        "usdcad_trend": usdcad_trend,
        "xlf_trend": xlf_trend,
        "xlk_trend": xlk_trend,
        "lqd_trend": lqd_trend,
        "gvz_trend": gvz_trend,
        "ewj_trend": ewj_trend,
        "xlp_trend": xlp_trend,
        "cyclicals_trend": cyclicals_trend,
        "energy_health_trend": energy_health_trend,
        "breakeven_trend": breakeven_trend,
        "gdx_trend": gdx_trend,
        "ewg_trend": ewg_trend,
        "turn_of_month": turn_of_month,
        "value_growth_trend": value_growth_trend,
        "nasdaq_trend": nasdaq_trend,
        "credit_ratio_trend": credit_ratio_trend,
        "xbi_trend": xbi_trend,
        "kre_trend": kre_trend,
        "presidential_year": presidential_year,
        "xlc_trend": xlc_trend,
        "xli_trend": xli_trend,
        "xlb_trend": xlb_trend,
        "ibit_trend": ibit_trend,
        "vnq_trend": vnq_trend,
        "moon_phase": moon_phase_value,
        "soxx_trend": soxx_trend,
        "itb_trend": itb_trend,
        "xrt_trend": xrt_trend,
        "ewz_trend": ewz_trend,
        "mara_trend": mara_trend,
        "opex_week": opex_week_value,
        **regime,
        **breadth,
        "tags": [str(tag) for tag in (tags or [])],
        "note": str(note or ""),
        "mode": str(_value(trade, "mode") or ""),
        "signal_key": str(_value(trade, "signal_key") or ""),
    }


def filter_code(detail: str) -> str:
    """Map the strategy's blocked message to one stable reason code."""
    text = (detail or "").lower()
    if "dispersion" in text:
        return "strategy_filter_dispersion"
    if "ttm squeeze" in text:
        return "strategy_filter_ttm"
    if "chaikin oscillator" in text:
        return "strategy_filter_chaikin_osc"
    if "detrended price oscillator" in text:
        return "strategy_filter_dpo"
    if "know sure thing" in text:
        return "strategy_filter_kst"
    if "mass index" in text:
        return "strategy_filter_mass"
    if "balance of power" in text:
        return "strategy_filter_bop"
    if "fisher transform" in text:
        return "strategy_filter_fisher"
    if "price volume trend" in text:
        return "strategy_filter_pvt"
    if "realized skew" in text:
        return "strategy_filter_skew"
    if "variance risk premium" in text:
        return "strategy_filter_vrp"
    if "tlt " in text:
        return "strategy_filter_tlt"
    if "return autocorrelation" in text:
        return "strategy_filter_autocorr"
    if "hurst" in text:
        return "strategy_filter_hurst"
    if "entropy" in text:
        return "strategy_filter_entropy"
    if "garman" in text:
        return "strategy_filter_gk"
    if "relative vigor" in text:
        return "strategy_filter_rvi"
    if "center of gravity" in text:
        return "strategy_filter_cog"
    if "stochastic rsi" in text:
        return "strategy_filter_stochrsi"
    if "z-score" in text:
        return "strategy_filter_zscore"
    if "hyg " in text:
        return "strategy_filter_hyg"
    if "slv " in text:
        return "strategy_filter_slv"
    if "smh " in text:
        return "strategy_filter_smh"
    if "usdjpy " in text:
        return "strategy_filter_usdjpy"
    if "vxn/vix" in text:
        return "strategy_filter_vxn"
    if "twiggs money flow" in text:
        return "strategy_filter_twiggs"
    if "coppock curve" in text:
        return "strategy_filter_coppock"
    if "elder impulse" in text:
        return "strategy_filter_impulse"
    if "adx rating" in text:
        return "strategy_filter_adxr"
    if "t3 slope" in text:
        return "strategy_filter_t3"
    if "linear regression" in text:
        return "strategy_filter_linreg"
    if text.startswith("bar range"):
        return "strategy_filter_range"
    if "hma slope" in text:
        return "strategy_filter_hma"
    if "alma slope" in text:
        return "strategy_filter_alma"
    if "cmo " in text:
        return "strategy_filter_cmo"
    if "yang-zhang" in text:
        return "strategy_filter_yz"
    if "variance ratio" in text:
        return "strategy_filter_variance_ratio"
    if "mcginley" in text:
        return "strategy_filter_mcginley"
    if "cyclicals " in text:
        return "strategy_filter_cyclicals"
    if "energy/health" in text:
        return "strategy_filter_energy_health"
    if "breakeven " in text:
        return "strategy_filter_breakeven"
    if "gdx " in text:
        return "strategy_filter_gdx"
    if "ewg " in text:
        return "strategy_filter_ewg"
    if "turn of month" in text:
        return "strategy_filter_turn_of_month"
    if "heikin-ashi" in text:
        return "strategy_filter_ha"
    if "chande kroll" in text:
        return "strategy_filter_cks"
    if "zlema" in text:
        return "strategy_filter_zlema"
    if "laguerre" in text:
        return "strategy_filter_laguerre"
    if "volume oscillator" in text:
        return "strategy_filter_vol_osc"
    if "a/d line" in text:
        return "strategy_filter_ad"
    if "value/growth" in text:
        return "strategy_filter_value_growth"
    if "nasdaq/spx" in text:
        return "strategy_filter_nasdaq"
    if "credit risk ratio" in text:
        return "strategy_filter_credit_ratio"
    if "xbi " in text:
        return "strategy_filter_xbi"
    if "kre " in text:
        return "strategy_filter_kre"
    if "presidential " in text:
        return "strategy_filter_presidential"
    if "pivot " in text:
        return "strategy_filter_pivot"
    if "opening range" in text:
        return "strategy_filter_orb"
    if "nvi slope" in text:
        return "strategy_filter_nvi"
    if "pvi slope" in text:
        return "strategy_filter_pvi"
    if "anchored vwap" in text:
        return "strategy_filter_avwap"
    if "darvas box" in text:
        return "strategy_filter_darvas"
    if "moon window" in text:
        return "strategy_filter_moon"
    if "xlc/spx " in text:
        return "strategy_filter_xlc"
    if "xli/spx " in text:
        return "strategy_filter_xli"
    if "xlb/spx " in text:
        return "strategy_filter_xlb"
    if "ibit " in text:
        return "strategy_filter_ibit"
    if "vnq/spx " in text:
        return "strategy_filter_vnq"
    if "frama " in text:
        return "strategy_filter_frama"
    if "ppo " in text:
        return "strategy_filter_ppo"
    if "smi " in text:
        return "strategy_filter_smi"
    if "pfe " in text:
        return "strategy_filter_pfe"
    if "renko " in text:
        return "strategy_filter_renko"
    if "cfo " in text:
        return "strategy_filter_cfo"
    if "options expiration" in text:
        return "strategy_filter_opex"
    if "soxx/spx " in text:
        return "strategy_filter_soxx"
    if "itb/spx " in text:
        return "strategy_filter_itb"
    if "xrt/spx " in text:
        return "strategy_filter_xrt"
    if "ewz/spx " in text:
        return "strategy_filter_ewz"
    if "mara " in text:
        return "strategy_filter_mara"
    if "xlf " in text:
        return "strategy_filter_xlf"
    if "xlk " in text:
        return "strategy_filter_xlk"
    if "lqd " in text:
        return "strategy_filter_lqd"
    if "gvz " in text:
        return "strategy_filter_gvz"
    if "ewj " in text:
        return "strategy_filter_ewj"
    if "xlp " in text:
        return "strategy_filter_xlp"
    if "bollinger bandwidth" in text:
        return "strategy_filter_bbw"
    if "donchian width" in text:
        return "strategy_filter_donch"
    if "chaikin volatility" in text:
        return "strategy_filter_cvol"
    if "market facilitation" in text:
        return "strategy_filter_bwmfi"
    if "vertical horizontal filter" in text:
        return "strategy_filter_vhf"
    if "mstr " in text:
        return "strategy_filter_mstr"
    if "coin " in text:
        return "strategy_filter_coin"
    if "iwm " in text:
        return "strategy_filter_iwm"
    if "vgk " in text:
        return "strategy_filter_vgk"
    if "ung " in text:
        return "strategy_filter_ung"
    if "usdcad " in text:
        return "strategy_filter_usdcad"
    if "elder ray" in text:
        return "strategy_filter_elder_ray"
    if "true strength index" in text:
        return "strategy_filter_tsi"
    if "schaff trend" in text:
        return "strategy_filter_stc"
    if "connors rsi" in text:
        return "strategy_filter_connors"
    if "ultimate oscillator" in text:
        return "strategy_filter_uo"
    if "kama slope" in text:
        return "strategy_filter_kama"
    if "dbc " in text:
        return "strategy_filter_dbc"
    if "xle " in text:
        return "strategy_filter_xle"
    if "fxi " in text:
        return "strategy_filter_fxi"
    if "audjpy " in text:
        return "strategy_filter_audjpy"
    if "jnk " in text:
        return "strategy_filter_jnk"
    if "xlu " in text:
        return "strategy_filter_xlu"
    if "adx" in text:
        return "strategy_filter_adx"
    if "divergence" in text:
        return "strategy_filter_rsi_divergence"
    if "rsi" in text:
        return "strategy_filter_rsi"
    if "wick" in text:
        return "strategy_filter_wick"
    if "btc/eth correlation" in text:
        return "strategy_filter_eth_btc_corr"
    if "btc correlation" in text:
        return "strategy_filter_btc_corr"
    if "dollar volume" in text:
        return "strategy_filter_liquidity"
    if "volume percentile" in text:
        return "strategy_filter_volume_rank"
    if "funding" in text:
        return "strategy_filter_funding"
    if "allowed hours" in text:
        return "strategy_filter_hour_allow"
    if "allowed days" in text:
        return "strategy_filter_weekday_allow"
    if "vix9d/vix" in text:
        return "strategy_filter_vix9d"
    if "vvix " in text:
        return "strategy_filter_vvix"
    if "vix/vix3m" in text:
        return "strategy_filter_vix_term"
    if "vix" in text:
        return "strategy_filter_vix"
    if "10-year yield" in text:
        return "strategy_filter_yield"
    if "copper/gold" in text:
        return "strategy_filter_copper_gold"
    if "gold" in text:
        return "strategy_filter_gold"
    if "btc basis" in text:
        return "strategy_filter_basis"
    if "of the month" in text:
        return "strategy_filter_day_of_month"
    if "in a row" in text:
        return "strategy_filter_streak"
    if "365-day" in text:
        return "strategy_filter_high_distance"
    if "obv" in text:
        return "strategy_filter_obv"
    if "taker" in text:
        return "strategy_filter_taker"
    if "top trader" in text:
        return "strategy_filter_top_trader"
    if "dvol" in text:
        return "strategy_filter_dvol"
    if "minus 3-month" in text:
        return "strategy_filter_yield_curve"
    if "credit ratio" in text:
        return "strategy_filter_credit"
    if "s&p 500" in text:
        return "strategy_filter_spx_trend"
    if "alt/btc" in text:
        return "strategy_filter_alt_season"
    if "vwap" in text:
        return "strategy_filter_vwap"
    if "macd" in text:
        return "strategy_filter_macd"
    if "stochastic" in text:
        return "strategy_filter_stochastic"
    if "bollinger" in text:
        return "strategy_filter_bollinger"
    if "mfi" in text:
        return "strategy_filter_mfi"
    if "cci" in text:
        return "strategy_filter_cci"
    if "supertrend" in text:
        return "strategy_filter_supertrend"
    if "ichimoku" in text:
        return "strategy_filter_ichimoku"
    if "wti oil" in text:
        return "strategy_filter_oil"
    if "aud/jpy" in text:
        return "strategy_filter_carry"
    if "halving" in text:
        return "strategy_filter_halving"
    if "parabolic sar" in text:
        return "strategy_filter_psar"
    if "keltner" in text:
        return "strategy_filter_keltner"
    if "williams" in text:
        return "strategy_filter_williams_r"
    if "rate of change" in text:
        return "strategy_filter_roc"
    if "aroon" in text:
        return "strategy_filter_aroon"
    if "chaikin" in text:
        return "strategy_filter_cmf"
    if "awesome oscillator" in text:
        return "strategy_filter_ao"
    if "parkinson" in text:
        return "strategy_filter_parkinson"
    if "move index" in text:
        return "strategy_filter_move"
    if "skew index" in text:
        return "strategy_filter_skew"
    if "russell 2000" in text:
        return "strategy_filter_rut"
    if "arkk" in text:
        return "strategy_filter_arkk"
    if "vortex" in text:
        return "strategy_filter_vortex"
    if "trix" in text:
        return "strategy_filter_trix"
    if "klinger" in text:
        return "strategy_filter_klinger"
    if "force index" in text:
        return "strategy_filter_force"
    if "ease of movement" in text:
        return "strategy_filter_eom"
    if "chandelier" in text:
        return "strategy_filter_chandelier"
    if "efficiency ratio" in text:
        return "strategy_filter_efficiency"
    if "ulcer" in text:
        return "strategy_filter_ulcer"
    if "eem " in text:
        return "strategy_filter_eem"
    if "wgmi " in text:
        return "strategy_filter_wgmi"
    if "volume" in text:
        return "strategy_filter_volume"
    if "breakout" in text:
        return "strategy_filter_breakout"
    if "atr" in text:
        return "strategy_filter_atr"
    if "momentum" in text:
        return "strategy_filter_momentum"
    if "slope" in text:
        return "strategy_filter_slope"
    if "excluded" in text:
        if any(word in text for word in _MONTH_WORDS):
            return "strategy_filter_month"
        return "strategy_filter_weekday"
    return "strategy_filter"


def strategy_filter_skip(
    output: Any,
    bars: list[Bar] | None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """A breakout the strategy saw and its own confirmation filter refused.

    The strategy returns no signal in that case; the confirmation phase keeps
    the sentence that explains why. The side is read from the close against
    the channel edges in the metrics, so the skip is still a long or a short.
    """
    phases = getattr(output, "phases", None) or []
    confirm = next((phase for phase in phases if getattr(phase, "key", "") == "confirm"), None)
    if confirm is None or getattr(confirm, "status", "") != "pending":
        return None
    detail = str(getattr(confirm, "detail", "") or "").strip()
    if not detail or detail in ("passed", "no breakout"):
        return None
    metrics = getattr(output, "metrics", None) or {}
    upper = _finite(getattr(metrics.get("upper"), "value", None))
    lower = _finite(getattr(metrics.get("lower"), "value", None))
    window = list(bars or [])
    if not window or upper is None or lower is None:
        return None
    last = window[-1]
    side = "long" if last.c > upper else "short" if last.c < lower else None
    if side is None:
        return None
    stamp = _utc(last.t)
    return {
        "key": f"filter:{stamp.isoformat() if stamp else ''}:{side}",
        "side": side,
        "entry": float(last.c),
        "stop": None,
        "target": None,
        "ts": stamp,
        "strength": None,
        "reason": filter_code(detail),
        "detail": detail,
        "source": "strategy",
    }


def skipped_features(
    signal: dict[str, Any],
    *,
    bars: list[Bar] | None,
    btc_bars: list[Bar] | None = None,
    market_bars: dict[str, list[Bar]] | None = None,
    funding_bps: float | None = None,
    correlation: float | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """The feature row of one skipped signal, read at its signal bar."""
    when = _utc(signal.get("ts"))
    entry = _finite(signal.get("entry"))
    snapshot = indicator_snapshot(bars, when, params)
    regime = btc_regime(btc_bars, when)
    breadth = market_regime(market_bars, when)
    return {
        "schema": FEATURE_SCHEMA,
        "kind": "skipped",
        "symbol": str(signal.get("symbol") or ""),
        "side": str(signal.get("side") or ""),
        "entry": _round(entry, 6),
        "stop": _round(_finite(signal.get("stop")), 6),
        "target": _round(_finite(signal.get("target")), 6),
        "strength": _round(_finite(signal.get("strength")), 3),
        "reason": str(signal.get("reason") or "unknown"),
        "detail": str(signal.get("detail") or ""),
        "source": str(signal.get("source") or "risk"),
        "signal_key": str(signal.get("key") or ""),
        "signal_ts": when.isoformat() if when else None,
        "weekday": when.weekday() if when else None,
        "hour": when.hour if when else None,
        "month": when.month if when else None,
        **snapshot,
        "funding_bps": _round(_finite(funding_bps), 3),
        "correlation": _round(_finite(correlation), 3),
        **regime,
        **breadth,
    }
