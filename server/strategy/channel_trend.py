"""Channel breakout with a long-term trend filter.

Entry: the close breaks the previous ``channel`` bars' high (long) or low
(short). Signal in the breakout direction only while the close sits on the same
side of the long moving average (``filter`` bars, 0 turns the filter off;
``filter_days`` sets the same filter in calendar days and overrides ``filter``);
a breakout against the tide is skipped. Stop and target are multiples of ATR.
With ``target_mode="trailing"`` there is no fixed target: the trade is closed by
the trailing stop (``trail_atr_k`` ATR from the best price, or the risk
``trail_after_r`` rule) instead of a take-profit.

Why the filter: on 4h BTC/ETH the raw Donchian breakout bleeds in ranges; only
take breakouts aligned with the 200-bar mean. Numbers live in docs/STRATEGY.md.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import (
    BaseStrategy,
    Marker,
    MarketData,
    Metric,
    Phase,
    Signal,
    StrategyOutput,
    Warmup,
    Zone,
)
from ..models import Bar
from ..market.macro import (
    alt_season_pct,
    change_pct_at,
    days_since_halving,
    dispersion_pct,
    dxy_regime,
    etf_regime,
    flow_regime,
    percentile_at,
    ratio_series,
    spx_correlation,
    squeeze_percentile,
    value_at,
    xs_momentum_percentile,
)
from .indicators import (
    ad_line_slope,
    adx,
    anchored_vwap,
    adxr,
    alma_slope,
    aroon_oscillator,
    atr,
    atr_series,
    awesome_oscillator,
    balance_of_power,
    bollinger_bandwidth,
    bollinger_percent_b,
    cci,
    center_of_gravity,
    chaikin_volatility,
    chaikin_money_flow,
    chaikin_oscillator,
    chande_kroll_stop,
    darvas_box,
    chandelier_direction,
    close_streak,
    cmo,
    coppock_curve,
    dollar_volume_millions,
    connors_rsi,
    donchian_width,
    dpo,
    ease_of_movement,
    elder_ray,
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
    moon_window,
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
    schaff_trend_cycle,
    rsi_divergence,
    shannon_entropy,
    sma,
    smi,
    stochastic_kd,
    stochastic_rsi,
    supertrend_direction,
    trix,
    true_strength_index,
    t3_slope,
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
from .regime import (
    VOL_WARMUP_DAYS,
    btc_vol_percentile,
    daily_correlation,
    ethbtc_regime,
    market_breadth_pct,
)


class ChannelTrendParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: int = Field(default=100, ge=5, le=300, description="Channel bars")
    atr_period: int = Field(default=14, ge=2, le=200, description="ATR period")
    stop_atr: float = Field(default=3.0, gt=0, le=10, description="Stop on multiples of ATR")
    rr: float = Field(default=3.0, gt=0, le=10, description="Target in multiples of risk")
    filter: int = Field(default=200, ge=0, le=500, description="Trend filter bars (0=off)")
    filter_days: int = Field(
        default=0, ge=0, le=400, description="Trend filter in days (0=off; overrides filter bars)"
    )
    long_only: bool = Field(default=False, description="Take long breakouts only")
    rsi_period: int = Field(default=0, ge=0, le=100, description="RSI filter period (0=off)")
    rsi_min: float = Field(default=0.0, ge=0.0, le=100.0, description="Minimum RSI allowed")
    rsi_max: float = Field(default=100.0, ge=0.0, le=100.0, description="Maximum RSI allowed")
    adx_period: int = Field(default=0, ge=0, le=100, description="ADX filter period (0=off)")
    adx_min: float = Field(default=0.0, ge=0.0, le=100.0, description="Minimum ADX allowed")
    adx_max: float = Field(default=0.0, ge=0.0, le=100.0, description="Maximum ADX allowed (0=off)")
    vol_period: int = Field(default=0, ge=0, le=200, description="Volume SMA period (0=off)")
    vol_mult: float = Field(default=0.0, ge=0.0, le=20.0, description="Min volume as multiple of its SMA")
    excluded_weekdays: list[int] = Field(
        default_factory=list, description="UTC weekdays with no new entries (0=Monday .. 6=Sunday)"
    )
    excluded_entry_weekdays: list[int] = Field(
        default_factory=list,
        description="UTC weekdays with no new entries at the fill bar (0=Monday .. 6=Sunday)",
    )
    excluded_entry_months: list[int] = Field(
        default_factory=list,
        description="UTC months with no new entries at the fill bar (1=January .. 12=December)",
    )
    excluded_entry_hours: list[int] = Field(
        default_factory=list,
        description="UTC hours with no new entries at the fill bar (0..23)",
    )
    breadth_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when market breadth (share of coins above SMA(200)) is below this percent (0=off)",
    )
    breadth_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when market breadth is above this percent (0=off)",
    )
    ethbtc_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="ETH/BTC against its SMA(200): which side needs which regime (off=no filter)",
    )
    vol_percentile_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when BTC 30-day realized volatility percentile over 1 year is above this (0=off)",
    )
    vol_percentile_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when BTC 30-day realized volatility percentile over 1 year is below this (0=off)",
    )
    stop_mode: Literal["atr", "structural"] = Field(
        default="atr", description="Stop at a multiple of ATR or at the opposite channel edge"
    )
    atr_pct_min: float = Field(
        default=0.0, ge=0.0, le=20.0, description="Skip entries when ATR/close*100 is below this percent"
    )
    min_breakout_atr: float = Field(
        default=0.0, ge=0.0, le=5.0, description="Minimum close beyond the channel edge, in ATR"
    )
    max_breakout_atr: float = Field(
        default=0.0, ge=0.0, le=10.0, description="Maximum close beyond the channel edge, in ATR (0=off)"
    )
    filter_slope_bars: int = Field(
        default=0, ge=0, le=500, description="Bars back for the trend filter slope check (0=off)"
    )
    ma_sep_fast: int = Field(
        default=50, ge=0, le=1000, description="Fast SMA bars for the MA separation filter"
    )
    ma_sep_min: float = Field(
        default=0.0,
        ge=0.0,
        le=20.0,
        description="Skip entries when the fast SMA is closer than this percent to the trend filter SMA (0=off)",
    )
    atr_pct_max: float = Field(
        default=0.0, ge=0.0, le=20.0, description="Skip entries when ATR/close*100 is above this percent"
    )
    atr_ratio_max: float = Field(
        default=0.0,
        ge=0.0,
        le=5.0,
        description="Skip entries when ATR is above this multiple of its 50-bar average (0=off)",
    )
    body_min: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Minimum close position in the bar range: 0.7 means the top or bottom 30% (0=off)",
    )
    momentum_days: int = Field(
        default=0, ge=0, le=400, description="Momentum lookback in calendar days (0=off)"
    )
    momentum_min: float = Field(
        default=0.0, ge=0.0, le=1000.0, description="Min absolute return % over the momentum lookback"
    )
    target_mode: Literal["fixed", "trailing"] = Field(
        default="fixed",
        description="fixed: exit at the rr target; trailing: no target, the trailing stop closes the trade",
    )
    trail_atr_k: float = Field(
        default=0.0, ge=0.0, le=10.0, description="ATR trailing stop multiple (0=off)"
    )
    squeeze_bars: int = Field(default=0, ge=0, le=200, description="Bars in the squeeze window (0=off)")
    squeeze_lookback: int = Field(
        default=200, ge=20, le=1000, description="Bars of squeeze history for the percentile"
    )
    squeeze_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when the squeeze percentile is above this (0=off)",
    )
    squeeze_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when the squeeze percentile is below this (0=off)",
    )
    xs_momentum_days: int = Field(
        default=0, ge=0, le=400, description="Cross-sectional momentum lookback in days (0=off)"
    )
    xs_momentum_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Min cross-sectional momentum percentile for longs, mirrored for shorts (0=off)",
    )
    xs_mode: Literal["with", "against"] = Field(
        default="with",
        description="with: longs in the top and shorts in the bottom; against: the reverse",
    )
    spx_corr_days: int = Field(
        default=30, ge=5, le=200, description="Days of daily returns for the SPX correlation"
    )
    spx_corr_max: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the SPX correlation is above this (0=off)",
    )
    spx_corr_min: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the SPX correlation is below this (0=off)",
    )
    dxy_days: int = Field(default=50, ge=5, le=400, description="SMA days of the dollar index")
    dxy_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="DXY against its SMA: which side needs which regime (off=no filter)",
    )
    stables_days: int = Field(
        default=30, ge=1, le=400, description="Days of the stablecoin supply change"
    )
    stables_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="Stablecoin supply change over the days: which side needs which regime (off=no filter)",
    )
    etf_days: int = Field(default=5, ge=1, le=60, description="Days of the ETF net flow sum")
    etf_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="ETF net flow over the days: which side needs which regime (off=no filter)",
    )
    oi_change_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when BTC open interest 24h change % is above this (0=off)",
    )
    oi_percentile_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when BTC open interest percentile over a year is above this (0=off)",
    )
    oi_percentile_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when BTC open interest percentile over a year is below this (0=off)",
    )
    funding_max_bps: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip longs when the funding rate is above this many bps and shorts when below minus this (0=off)",
    )
    wick_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when the wick against the trade side is above this percent of the bar range (0=off)",
    )
    rsi_div_bars: int = Field(
        default=0, ge=0, le=200, description="Bars of the RSI divergence window (0=off)"
    )
    rsi_div_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Min RSI gap in points for a divergence to block the entry (0=any gap)",
    )
    btc_corr_days: int = Field(
        default=30, ge=5, le=200, description="Days of daily returns for the BTC correlation"
    )
    btc_corr_max: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the correlation with BTC is above this (0=off)",
    )
    btc_corr_min: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the correlation with BTC is below this (0=off)",
    )
    eth_btc_corr_days: int = Field(
        default=30, ge=5, le=200, description="Days of daily returns for the ETH/BTC correlation"
    )
    eth_btc_corr_max: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the BTC/ETH correlation is above this (0=off)",
    )
    eth_btc_corr_min: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Skip entries when the BTC/ETH correlation is below this (0=off)",
    )
    vol_rank_bars: int = Field(
        default=200, ge=20, le=1000, description="Bars of the relative volume window"
    )
    vol_rank_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when the bar volume percentile is below this (0=off)",
    )
    vol_rank_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip entries when the bar volume percentile is above this (0=off)",
    )
    dollar_vol_bars: int = Field(
        default=50, ge=5, le=500, description="Bars of the dollar volume median"
    )
    dollar_vol_min: float = Field(
        default=0.0,
        ge=0.0,
        le=1_000_000.0,
        description="Skip entries when the median dollar volume is below this many millions (0=off)",
    )
    funding_oi_bps: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Extreme funding in bps for the combined funding and open interest filter (0=off)",
    )
    funding_oi_change: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Min BTC open interest 24h change % for the combined funding and open interest filter (0=off)",
    )
    entry_hours: list[int] = Field(
        default_factory=list,
        description="Only take entries that fill in these UTC hours (empty=all)",
    )
    entry_weekdays: list[int] = Field(
        default_factory=list,
        description="Only take entries that fill on these ISO weekdays 0..6 (empty=all)",
    )
    vix_max: float = Field(
        default=0.0,
        ge=0.0,
        le=200.0,
        description="Skip entries when the VIX close is above this (0=off)",
    )
    yield_days: int = Field(default=50, ge=5, le=400, description="SMA days of the 10-year Treasury yield")
    yield_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="10-year yield against its SMA: which side needs which regime (off=no filter)",
    )
    gold_days: int = Field(default=200, ge=5, le=400, description="SMA days of gold")
    gold_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="Gold against its SMA: which side needs which regime (off=no filter)",
    )
    basis_bps_max: float = Field(
        default=0.0,
        ge=0.0,
        le=1000.0,
        description="Skip longs when the BTC perp basis is above this many bps and shorts when below minus this (0=off)",
    )
    excluded_entry_days: list[int] = Field(
        default_factory=list,
        description="UTC days of the month with no new entries at the fill bar (1..31)",
    )
    streak_max: int = Field(
        default=0,
        ge=0,
        le=20,
        description="Skip entries when the last N bars all closed in the trade direction (0=off)",
    )
    high_dist_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip longs when the close is more than this percent below its 365-day high and shorts when more than this percent above its 365-day low (0=off)",
    )
    obv_bars: int = Field(default=20, ge=2, le=200, description="SMA bars of the on-balance volume")
    obv_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="OBV against its SMA: above or below for all entries, confirm for longs above and shorts below (off=no filter)",
    )
    taker_min: float = Field(
        default=1.0,
        ge=0.1,
        le=10.0,
        description="Taker buy/sell volume ratio threshold: above, below or confirm (longs need at least this, shorts at most its inverse)",
    )
    taker_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Taker buy/sell ratio: above or below for all entries, confirm for longs above and shorts below (off=no filter)",
    )
    top_trader_level: float = Field(
        default=2.0,
        ge=0.0,
        le=20.0,
        description="Top trader long/short ratio threshold for the top_trader_mode filter",
    )
    top_trader_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="Top trader long/short ratio: which side needs which side of the level (off=no filter)",
    )
    dvol_max: float = Field(
        default=0.0,
        ge=0.0,
        le=300.0,
        description="Skip entries when the BTC implied volatility (DVOL) close is above this (0=off)",
    )
    curve_min: float = Field(
        default=0.0,
        ge=-20.0,
        le=20.0,
        description="10-year minus 3-month yield threshold for the curve_mode filter",
    )
    curve_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="10-year minus 3-month yield: which side needs which side of the threshold (off=no filter)",
    )
    credit_days: int = Field(default=50, ge=5, le=400, description="SMA days of the HYG/LQD credit ratio")
    credit_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="Credit ratio (HYG/LQD) against its SMA: which side needs which regime (off=no filter)",
    )
    copper_days: int = Field(default=50, ge=5, le=400, description="SMA days of the copper/gold ratio")
    copper_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="Copper/gold ratio against its SMA: which side needs which regime (off=no filter)",
    )
    spx_days: int = Field(default=200, ge=5, le=400, description="SMA days of the S&P 500")
    spx_mode: Literal[
        "off",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
        "all_above",
        "all_below",
    ] = Field(
        default="off",
        description="S&P 500 against its SMA: which side needs which regime (off=no filter)",
    )
    alt_days: int = Field(default=50, ge=5, le=400, description="Lookback days of the alt/BTC relative return")
    alt_min: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Alt/BTC relative return threshold in percent for the alt_mode filter",
    )
    alt_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="Alt/BTC relative return over alt_days: above or below alt_min (off=no filter)",
    )
    dispersion_days: int = Field(default=30, ge=5, le=400, description="Lookback days of the cross-sectional dispersion")
    dispersion_min: float = Field(
        default=0.0,
        ge=0.0,
        le=200.0,
        description="Cross-sectional dispersion threshold in percent for the dispersion_mode filter",
    )
    dispersion_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="Cross-sectional dispersion over dispersion_days: above or below dispersion_min (off=no filter)",
    )
    vwap_bars: int = Field(default=120, ge=10, le=1000, description="VWAP lookback bars")
    vwap_max: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Skip longs when the close is more than this percent above the VWAP and shorts when more than this percent below (0=off)",
    )
    macd_fast: int = Field(default=12, ge=2, le=100, description="MACD fast EMA bars")
    macd_slow: int = Field(default=26, ge=3, le=200, description="MACD slow EMA bars")
    macd_signal: int = Field(default=9, ge=1, le=100, description="MACD signal EMA bars")
    macd_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="MACD histogram filter: above, below, confirm the trade side, or off",
    )
    stoch_k: int = Field(default=14, ge=2, le=200, description="Stochastic %K bars")
    stoch_d: int = Field(default=3, ge=1, le=50, description="Stochastic %D bars")
    stoch_min: float = Field(default=20.0, ge=0.0, le=100.0, description="Stochastic %K floor for the stoch_mode filter")
    stoch_max: float = Field(default=80.0, ge=0.0, le=100.0, description="Stochastic %K cap for the stoch_mode filter")
    stoch_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Stochastic filter: above the floor, below the cap, confirm the trade side, or off",
    )
    bb_bars: int = Field(default=20, ge=5, le=200, description="Bollinger band bars")
    bb_k: float = Field(default=2.0, ge=0.5, le=5.0, description="Bollinger band standard deviations")
    bb_min: float = Field(default=0.0, ge=-1.0, le=2.0, description="Bollinger %B floor for the bb_mode filter")
    bb_max: float = Field(default=1.0, ge=-1.0, le=2.0, description="Bollinger %B cap for the bb_mode filter")
    bb_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Bollinger %B filter: above the floor, below the cap, confirm the trade side, or off",
    )
    mfi_bars: int = Field(default=14, ge=2, le=200, description="Money Flow Index bars")
    mfi_min: float = Field(default=20.0, ge=0.0, le=100.0, description="MFI floor for the mfi_mode filter")
    mfi_max: float = Field(default=80.0, ge=0.0, le=100.0, description="MFI cap for the mfi_mode filter")
    mfi_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Money Flow Index filter: above the floor, below the cap, confirm the trade side, or off",
    )
    cci_bars: int = Field(default=20, ge=2, le=200, description="Commodity Channel Index bars")
    cci_min: float = Field(default=0.0, ge=-500.0, le=500.0, description="CCI floor for the cci_mode filter")
    cci_max: float = Field(default=100.0, ge=-500.0, le=500.0, description="CCI cap for the cci_mode filter")
    cci_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Commodity Channel Index filter: above the floor, below the cap, confirm the trade side, or off",
    )
    supertrend_bars: int = Field(default=10, ge=2, le=100, description="Supertrend ATR bars")
    supertrend_mult: float = Field(default=3.0, ge=0.5, le=10.0, description="Supertrend ATR multiple")
    supertrend_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Supertrend filter: up only, down only, confirm the trade side, or off",
    )
    ichi_tenkan: int = Field(default=9, ge=2, le=100, description="Ichimoku tenkan bars")
    ichi_kijun: int = Field(default=26, ge=3, le=200, description="Ichimoku kijun bars")
    ichi_senkou: int = Field(default=52, ge=5, le=300, description="Ichimoku senkou span bars")
    ichi_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Ichimoku cloud filter: above the cloud, below the cloud, confirm the trade side, or off",
    )
    oil_days: int = Field(default=50, ge=5, le=400, description="SMA days of WTI crude oil")
    oil_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="WTI oil against its SMA filter")
    carry_days: int = Field(default=50, ge=5, le=400, description="SMA days of the AUD/JPY carry pair")
    carry_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="AUD/JPY against its SMA filter")
    vix_term_min: float = Field(
        default=1.0,
        ge=0.5,
        le=2.0,
        description="VIX/VIX3M ratio threshold for the vix_term_mode filter",
    )
    vix_term_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="VIX term structure filter: skip when the VIX/VIX3M ratio is above or below the threshold",
    )
    halving_days: int = Field(
        default=540,
        ge=0,
        le=2000,
        description="Days since the last halving threshold for the halving_mode filter",
    )
    halving_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="Halving cycle filter: only trade after (above) or within (below) this many days of a halving",
    )
    psar_step: float = Field(default=0.02, gt=0.0, le=0.5, description="Parabolic SAR acceleration step")
    psar_max: float = Field(default=0.2, gt=0.0, le=1.0, description="Parabolic SAR maximum acceleration")
    psar_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Parabolic SAR filter: up only, down only, confirm the trade side, or off",
    )
    keltner_bars: int = Field(default=20, ge=2, le=200, description="Keltner channel EMA bars")
    keltner_mult: float = Field(default=2.0, gt=0.0, le=10.0, description="Keltner channel ATR multiple")
    keltner_min: float = Field(
        default=0.0,
        ge=-1.0,
        le=2.0,
        description="Keltner channel position floor for the keltner_mode filter",
    )
    keltner_max: float = Field(
        default=1.0,
        ge=-1.0,
        le=2.0,
        description="Keltner channel position cap for the keltner_mode filter",
    )
    keltner_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Keltner channel filter: above the floor, below the cap, confirm the trade side, or off",
    )
    willr_bars: int = Field(default=14, ge=2, le=200, description="Williams %R bars")
    willr_min: float = Field(
        default=-80.0,
        ge=-100.0,
        le=0.0,
        description="Williams %R floor for the willr_mode filter",
    )
    willr_max: float = Field(
        default=-20.0,
        ge=-100.0,
        le=0.0,
        description="Williams %R cap for the willr_mode filter",
    )
    willr_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Williams %R filter: above the floor, below the cap, confirm the trade side, or off",
    )
    roc_bars: int = Field(default=20, ge=1, le=500, description="Rate of change bars")
    roc_min: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Rate of change floor in percent for the roc_mode filter",
    )
    roc_max: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Rate of change cap in percent for the roc_mode filter",
    )
    roc_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Rate of change filter: above the floor, below the cap, confirm the trade side, or off",
    )
    aroon_bars: int = Field(default=25, ge=2, le=200, description="Aroon bars")
    aroon_min: float = Field(
        default=0.0,
        ge=-100.0,
        le=100.0,
        description="Aroon oscillator threshold for the aroon_mode filter",
    )
    aroon_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Aroon filter: oscillator above the threshold, below the threshold, confirm the trade side, or off",
    )
    cmf_bars: int = Field(default=20, ge=2, le=200, description="Chaikin Money Flow bars")
    cmf_min: float = Field(
        default=0.0,
        ge=-1.0,
        le=1.0,
        description="Chaikin Money Flow floor for the cmf_mode filter",
    )
    cmf_max: float = Field(
        default=0.0,
        ge=-1.0,
        le=1.0,
        description="Chaikin Money Flow cap for the cmf_mode filter",
    )
    cmf_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Chaikin Money Flow filter: above the floor, below the cap, confirm the trade side, or off",
    )
    ao_fast: int = Field(default=5, ge=2, le=50, description="Awesome Oscillator fast SMA bars")
    ao_slow: int = Field(default=34, ge=3, le=200, description="Awesome Oscillator slow SMA bars")
    ao_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Awesome Oscillator filter: above 0, below 0, confirm the trade side, or off",
    )
    parkinson_bars: int = Field(default=14, ge=2, le=200, description="Parkinson volatility bars")
    parkinson_min: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Parkinson volatility floor in percent for the parkinson_mode filter",
    )
    parkinson_max: float = Field(
        default=2.0,
        ge=0.0,
        le=100.0,
        description="Parkinson volatility cap in percent for the parkinson_mode filter",
    )
    parkinson_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="Parkinson volatility filter: only trade above the floor or below the cap",
    )
    move_days: int = Field(default=50, ge=5, le=400, description="SMA days of the MOVE index")
    move_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="MOVE index against its SMA filter")
    skew_days: int = Field(default=50, ge=5, le=400, description="SMA days of the SKEW index")
    skew_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="SKEW index against its SMA filter")
    rut_days: int = Field(default=200, ge=5, le=400, description="SMA days of the Russell 2000")
    rut_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Russell 2000 against its SMA filter")
    arkk_days: int = Field(default=50, ge=5, le=400, description="SMA days of ARKK")
    arkk_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="ARKK against its SMA filter")
    vortex_bars: int = Field(default=14, ge=2, le=200, description="Vortex oscillator bars")
    vortex_min: float = Field(
        default=0.0, ge=-1.0, le=1.0, description="Vortex oscillator threshold for the vortex_mode filter"
    )
    vortex_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Vortex filter: oscillator above the threshold, below the threshold, confirm the trade side, or off",
    )
    trix_bars: int = Field(default=15, ge=2, le=200, description="TRIX triple EMA bars")
    trix_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="TRIX floor in percent for the trix_mode filter")
    trix_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="TRIX filter: above the floor, below the floor, confirm the trade side, or off",
    )
    klinger_fast: int = Field(default=34, ge=2, le=200, description="Klinger volume oscillator fast EMA bars")
    klinger_slow: int = Field(default=55, ge=3, le=300, description="Klinger volume oscillator slow EMA bars")
    klinger_signal: int = Field(default=13, ge=1, le=100, description="Klinger volume oscillator signal EMA bars")
    klinger_min: float = Field(
        default=0.0, ge=-1e9, le=1e9, description="Klinger oscillator threshold for the klinger_mode filter"
    )
    klinger_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Klinger volume oscillator filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    force_bars: int = Field(default=13, ge=2, le=200, description="Elder Force Index EMA bars")
    force_min: float = Field(
        default=0.0, ge=-1e12, le=1e12, description="Elder Force Index threshold for the force_mode filter"
    )
    force_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Elder Force Index filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    eom_bars: int = Field(default=14, ge=2, le=200, description="Ease of Movement bars")
    eom_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="Ease of Movement threshold for the eom_mode filter"
    )
    eom_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Ease of Movement filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    chandelier_bars: int = Field(default=22, ge=2, le=200, description="Chandelier exit bars")
    chandelier_mult: float = Field(default=3.0, gt=0.0, le=10.0, description="Chandelier exit ATR multiple")
    chandelier_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Chandelier exit filter: up only, down only, confirm the trade side, or off",
    )
    er_bars: int = Field(default=20, ge=2, le=200, description="Kaufman efficiency ratio bars")
    er_min: float = Field(default=0.0, ge=0.0, le=1.0, description="Efficiency ratio floor for the er_mode filter")
    er_max: float = Field(default=1.0, ge=0.0, le=1.0, description="Efficiency ratio cap for the er_mode filter")
    er_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Kaufman efficiency ratio filter: above the floor or below the cap"
    )
    ulcer_bars: int = Field(default=14, ge=2, le=200, description="Ulcer index bars")
    ulcer_min: float = Field(default=0.0, ge=0.0, le=100.0, description="Ulcer index floor for the ulcer_mode filter")
    ulcer_max: float = Field(default=5.0, ge=0.0, le=100.0, description="Ulcer index cap for the ulcer_mode filter")
    ulcer_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Ulcer index filter: above the floor or below the cap"
    )
    eem_days: int = Field(default=50, ge=5, le=400, description="SMA days of the emerging markets ETF")
    eem_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="EEM against its SMA filter")
    wgmi_days: int = Field(default=50, ge=5, le=400, description="SMA days of the crypto miners ETF")
    wgmi_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="WGMI against its SMA filter")
    vix9d_min: float = Field(
        default=1.0, ge=0.5, le=2.0, description="VIX9D/VIX ratio threshold for the vix9d_mode filter"
    )
    vix9d_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="VIX9D term structure filter: skip when the VIX9D/VIX ratio is above or below the threshold",
    )
    vvix_days: int = Field(default=50, ge=5, le=400, description="SMA days of the VVIX index")
    vvix_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="VVIX against its SMA filter")
    ttm_bars: int = Field(default=20, ge=2, le=200, description="TTM squeeze Bollinger and Keltner bars")
    ttm_k: float = Field(default=2.0, gt=0.0, le=5.0, description="TTM squeeze Bollinger standard deviation multiple")
    ttm_kc_mult: float = Field(default=1.5, gt=0.0, le=5.0, description="TTM squeeze Keltner ATR multiple")
    ttm_mode: Literal["off", "on", "off_only"] = Field(
        default="off", description="TTM squeeze filter: only trade while the squeeze is on, only when it is off, or off"
    )
    chaikin_fast: int = Field(default=3, ge=1, le=100, description="Chaikin oscillator fast EMA bars")
    chaikin_slow: int = Field(default=10, ge=2, le=200, description="Chaikin oscillator slow EMA bars")
    chaikin_min: float = Field(
        default=0.0, ge=-1e12, le=1e12, description="Chaikin oscillator threshold for the chaikin_mode filter"
    )
    chaikin_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Chaikin oscillator filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    dpo_bars: int = Field(default=20, ge=2, le=200, description="Detrended price oscillator bars")
    dpo_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="Detrended price oscillator threshold in percent for the dpo_mode filter"
    )
    dpo_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Detrended price oscillator filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    kst_signal: int = Field(default=9, ge=1, le=100, description="Know Sure Thing signal SMA bars")
    kst_min: float = Field(default=0.0, ge=-1e6, le=1e6, description="Know Sure Thing threshold for the kst_mode filter")
    kst_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Know Sure Thing filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    mass_bars: int = Field(default=25, ge=2, le=200, description="Mass index sum bars")
    mass_min: float = Field(default=27.0, ge=0.0, le=200.0, description="Mass index floor for the mass_mode filter")
    mass_max: float = Field(default=27.0, ge=0.0, le=200.0, description="Mass index cap for the mass_mode filter")
    mass_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Mass index filter: above the floor or below the cap"
    )
    bop_bars: int = Field(default=14, ge=2, le=200, description="Balance of Power EMA bars")
    bop_min: float = Field(default=0.0, ge=-1.0, le=1.0, description="Balance of Power threshold for the bop_mode filter")
    bop_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Balance of Power filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    fisher_bars: int = Field(default=10, ge=2, le=200, description="Fisher transform bars")
    fisher_min: float = Field(
        default=0.0, ge=-10.0, le=10.0, description="Fisher transform threshold for the fisher_mode filter"
    )
    fisher_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Fisher transform filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    pvt_bars: int = Field(default=20, ge=2, le=200, description="Price Volume Trend SMA bars")
    pvt_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="Price Volume Trend threshold in percent for the pvt_mode filter"
    )
    pvt_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Price Volume Trend filter: above the threshold, below the threshold, confirm the trade side, or off",
    )
    realized_skew_bars: int = Field(default=20, ge=3, le=200, description="Realized skewness bars")
    realized_skew_min: float = Field(
        default=0.0, ge=-10.0, le=10.0, description="Realized skewness threshold for the realized_skew_mode filter"
    )
    realized_skew_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Realized skewness filter: above the threshold or below it"
    )
    vrp_days: int = Field(default=30, ge=5, le=200, description="Days of realized volatility for the variance risk premium")
    vrp_min: float = Field(
        default=0.0, ge=-100.0, le=200.0, description="Variance risk premium threshold in vol points for the vrp_mode filter"
    )
    vrp_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Variance risk premium filter: above the threshold or below it"
    )
    tlt_days: int = Field(default=50, ge=5, le=400, description="SMA days of the long bond ETF")
    tlt_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="TLT against its SMA filter")
    autocorr_bars: int = Field(default=20, ge=3, le=200, description="Return autocorrelation bars")
    autocorr_min: float = Field(
        default=0.0, ge=-1.0, le=1.0, description="Return autocorrelation threshold for the autocorr_mode filter"
    )
    autocorr_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Return autocorrelation filter: above the threshold or below it"
    )
    elder_ray_bars: int = Field(default=13, ge=2, le=100, description="Elder Ray EMA bars")
    elder_ray_mode: Literal["off", "confirm", "above", "below"] = Field(
        default="off",
        description="Elder Ray filter: confirm the trade (bull and bear power on its side), above or below the bull power threshold, or off",
    )
    elder_ray_min: float = Field(
        default=0.0, ge=-1e9, le=1e9, description="Elder Ray bull power threshold for the elder_ray_mode filter"
    )
    tsi_long: int = Field(default=25, ge=2, le=100, description="True Strength Index long EMA bars")
    tsi_short: int = Field(default=13, ge=2, le=100, description="True Strength Index short EMA bars")
    tsi_signal: int = Field(default=13, ge=2, le=100, description="True Strength Index signal EMA bars")
    tsi_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="True Strength Index threshold for the tsi_mode filter"
    )
    tsi_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="True Strength Index filter: above the threshold, below it, confirm the trade side, or off",
    )
    stc_fast: int = Field(default=23, ge=2, le=200, description="Schaff Trend Cycle fast EMA bars")
    stc_slow: int = Field(default=50, ge=2, le=400, description="Schaff Trend Cycle slow EMA bars")
    stc_cycle: int = Field(default=10, ge=2, le=100, description="Schaff Trend Cycle stochastic bars")
    stc_low: float = Field(default=25.0, ge=0.0, le=100.0, description="Schaff Trend Cycle low line")
    stc_high: float = Field(default=75.0, ge=0.0, le=100.0, description="Schaff Trend Cycle high line")
    stc_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Schaff Trend Cycle filter: above the low line, below the high line, confirm the trade side, or off",
    )
    connors_rsi_bars: int = Field(default=3, ge=2, le=100, description="Connors RSI fast RSI bars")
    connors_streak_bars: int = Field(default=2, ge=2, le=100, description="Connors RSI streak RSI bars")
    connors_rank_bars: int = Field(default=100, ge=10, le=400, description="Connors RSI return rank bars")
    connors_min: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Connors RSI floor for the connors_mode filter"
    )
    connors_max: float = Field(
        default=70.0, ge=0.0, le=100.0, description="Connors RSI cap for the connors_mode filter"
    )
    connors_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Connors RSI filter: above the floor or below the cap"
    )
    uo_short: int = Field(default=7, ge=2, le=100, description="Ultimate Oscillator short bars")
    uo_mid: int = Field(default=14, ge=2, le=100, description="Ultimate Oscillator middle bars")
    uo_long: int = Field(default=28, ge=2, le=400, description="Ultimate Oscillator long bars")
    uo_min: float = Field(
        default=50.0, ge=0.0, le=100.0, description="Ultimate Oscillator threshold for the uo_mode filter"
    )
    uo_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Ultimate Oscillator filter: above the threshold, below it, confirm the trade side, or off",
    )
    kama_bars: int = Field(default=10, ge=2, le=100, description="Kaufman adaptive moving average bars")
    kama_fast: int = Field(default=2, ge=2, le=100, description="Kaufman adaptive moving average fast period")
    kama_slow: int = Field(default=30, ge=2, le=400, description="Kaufman adaptive moving average slow period")
    kama_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="KAMA slope threshold in percent for the kama_mode filter"
    )
    kama_mode: Literal["off", "above", "below"] = Field(
        default="off", description="KAMA slope filter: above the threshold or below it"
    )
    dbc_days: int = Field(default=50, ge=5, le=400, description="SMA days of the broad commodity ETF")
    dbc_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="DBC against its SMA filter")
    xle_days: int = Field(default=50, ge=5, le=400, description="SMA days of the energy ETF")
    xle_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="XLE against its SMA filter")
    fxi_days: int = Field(default=50, ge=5, le=400, description="SMA days of the China large-cap ETF")
    fxi_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="FXI against its SMA filter")
    audjpy_days: int = Field(default=50, ge=5, le=400, description="SMA days of the AUDJPY pair")
    audjpy_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="AUDJPY against its SMA filter")
    jnk_days: int = Field(default=50, ge=5, le=400, description="SMA days of the high yield bond ETF")
    jnk_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="JNK against its SMA filter")
    xlu_days: int = Field(default=50, ge=5, le=400, description="SMA days of the utilities ETF")
    xlu_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="XLU against its SMA filter")
    twiggs_bars: int = Field(default=21, ge=2, le=200, description="Twiggs Money Flow EMA bars")
    twiggs_min: float = Field(default=50.0, ge=0.0, le=100.0, description="Twiggs Money Flow threshold for the twiggs_mode filter")
    twiggs_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Twiggs Money Flow filter: above the threshold, below it, confirm the trade side, or off",
    )
    bbw_bars: int = Field(default=20, ge=2, le=200, description="Bollinger bandwidth bars")
    bbw_k: float = Field(default=2.0, gt=0.0, le=5.0, description="Bollinger bandwidth standard deviation multiple")
    bbw_min: float = Field(default=0.0, ge=0.0, le=100.0, description="Bollinger bandwidth floor in percent for the bbw_mode filter")
    bbw_max: float = Field(default=10.0, ge=0.0, le=100.0, description="Bollinger bandwidth cap in percent for the bbw_mode filter")
    bbw_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Bollinger bandwidth filter: above the floor or below the cap"
    )
    donch_bars: int = Field(default=20, ge=2, le=200, description="Donchian channel width bars")
    donch_min: float = Field(default=0.0, ge=0.0, le=100.0, description="Donchian width floor in percent for the donch_mode filter")
    donch_max: float = Field(default=100.0, ge=0.0, le=100.0, description="Donchian width cap in percent for the donch_mode filter")
    donch_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Donchian width filter: above the floor or below the cap"
    )
    cvol_bars: int = Field(default=10, ge=2, le=100, description="Chaikin volatility EMA bars")
    cvol_roc: int = Field(default=10, ge=1, le=100, description="Chaikin volatility rate of change bars")
    cvol_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="Chaikin volatility floor in percent for the cvol_mode filter")
    cvol_max: float = Field(default=100.0, ge=-100.0, le=100.0, description="Chaikin volatility cap in percent for the cvol_mode filter")
    cvol_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Chaikin volatility filter: above the floor or below the cap"
    )
    bwmfi_bars: int = Field(default=20, ge=2, le=200, description="Market Facilitation Index bars")
    bwmfi_min: float = Field(default=0.0, ge=0.0, le=1e9, description="Market Facilitation Index floor for the bwmfi_mode filter")
    bwmfi_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Market Facilitation Index filter: above the floor or below it"
    )
    vhf_bars: int = Field(default=28, ge=2, le=200, description="Vertical Horizontal Filter bars")
    vhf_min: float = Field(default=0.3, ge=0.0, le=10.0, description="Vertical Horizontal Filter threshold for the vhf_mode filter")
    vhf_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Vertical Horizontal Filter filter: above the threshold or below it"
    )
    mstr_days: int = Field(default=50, ge=5, le=400, description="SMA days of the MSTR series")
    mstr_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="MSTR against its SMA filter")
    coin_days: int = Field(default=50, ge=5, le=400, description="SMA days of the COIN series")
    coin_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="COIN against its SMA filter")
    iwm_days: int = Field(default=50, ge=5, le=400, description="SMA days of the IWM series")
    iwm_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="IWM against its SMA filter")
    vgk_days: int = Field(default=50, ge=5, le=400, description="SMA days of the VGK series")
    vgk_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="VGK against its SMA filter")
    ung_days: int = Field(default=50, ge=5, le=400, description="SMA days of the UNG series")
    ung_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="UNG against its SMA filter")
    usdcad_days: int = Field(default=50, ge=5, le=400, description="SMA days of the USDCAD series")
    usdcad_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="USDCAD against its SMA filter")
    coppock_long: int = Field(default=14, ge=2, le=100, description="Coppock curve long rate of change bars")
    coppock_short: int = Field(default=11, ge=2, le=100, description="Coppock curve short rate of change bars")
    coppock_wma: int = Field(default=10, ge=2, le=100, description="Coppock curve weighted average bars")
    coppock_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="Coppock curve threshold for the coppock_mode filter")
    coppock_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Coppock curve filter: above the threshold, below it, confirm the trade side, or off",
    )
    impulse_mode: Literal["off", "confirm"] = Field(
        default="off", description="Elder Impulse filter: confirm the trade side or off"
    )
    adxr_period: int = Field(default=14, ge=2, le=100, description="ADX rating ADX period")
    adxr_min: float = Field(default=25.0, ge=0.0, le=100.0, description="ADX rating threshold for the adxr_mode filter")
    adxr_mode: Literal["off", "above", "below"] = Field(
        default="off", description="ADX rating filter: above the threshold or below it"
    )
    t3_period: int = Field(default=5, ge=2, le=100, description="T3 moving average bars")
    t3_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="T3 slope threshold in percent for the t3_mode filter")
    t3_mode: Literal["off", "above", "below"] = Field(
        default="off", description="T3 slope filter: above the threshold or below it"
    )
    linreg_bars: int = Field(default=20, ge=3, le=200, description="Linear regression bars")
    linreg_r2_min: float = Field(default=0.5, ge=0.0, le=1.0, description="Linear regression R squared floor for the linreg_mode filter")
    linreg_mode: Literal["off", "above"] = Field(
        default="off", description="Linear regression filter: R squared above the floor or off"
    )
    range_bars: int = Field(default=7, ge=2, le=100, description="Range contraction bars")
    range_max: float = Field(default=0.8, ge=0.0, le=10.0, description="Last bar range cap against the average for the range_mode filter")
    range_mode: Literal["off", "below"] = Field(
        default="off", description="Range contraction filter: last bar range below the cap or off"
    )
    xlf_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLF series")
    xlf_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="XLF against its SMA filter")
    xlk_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLK series")
    xlk_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="XLK against its SMA filter")
    lqd_days: int = Field(default=50, ge=5, le=400, description="SMA days of the LQD series")
    lqd_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="LQD against its SMA filter")
    gvz_days: int = Field(default=50, ge=5, le=400, description="SMA days of the GVZ series")
    gvz_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="GVZ against its SMA filter")
    ewj_days: int = Field(default=50, ge=5, le=400, description="SMA days of the EWJ series")
    ewj_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="EWJ against its SMA filter")
    xlp_days: int = Field(default=50, ge=5, le=400, description="SMA days of the USDCAD series")
    xlp_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="USDCAD against its SMA filter")
    hma_bars: int = Field(default=20, ge=4, le=200, description="Hull moving average bars")
    hma_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="HMA slope threshold in percent for the hma_mode filter")
    hma_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Hull moving average slope filter: above the threshold or below it"
    )
    alma_bars: int = Field(default=21, ge=3, le=200, description="Arnaud Legoux moving average bars")
    alma_offset: float = Field(default=0.85, ge=0.0, le=1.0, description="ALMA offset")
    alma_sigma: float = Field(default=6.0, ge=0.5, le=20.0, description="ALMA sigma")
    alma_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="ALMA slope threshold in percent for the alma_mode filter")
    alma_mode: Literal["off", "above", "below"] = Field(
        default="off", description="ALMA slope filter: above the threshold or below it"
    )
    cmo_bars: int = Field(default=14, ge=2, le=100, description="Chande Momentum Oscillator bars")
    cmo_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="CMO threshold for the cmo_mode filter")
    cmo_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Chande Momentum Oscillator filter: above the threshold or below it"
    )
    yz_short: int = Field(default=10, ge=2, le=100, description="Yang-Zhang short volatility bars")
    yz_long: int = Field(default=50, ge=5, le=300, description="Yang-Zhang long volatility bars")
    yz_ratio: float = Field(default=1.0, ge=0.0, le=10.0, description="Yang-Zhang short/long volatility threshold for the yz_mode filter")
    yz_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Yang-Zhang volatility ratio filter: above the threshold or below it"
    )
    variance_ratio_bars: int = Field(default=100, ge=20, le=400, description="Variance ratio window bars")
    variance_ratio_step: int = Field(default=5, ge=2, le=20, description="Variance ratio return step bars")
    variance_ratio_min: float = Field(default=1.0, ge=0.0, le=10.0, description="Variance ratio threshold for the variance_ratio_mode filter")
    variance_ratio_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Variance ratio filter: above the threshold or below it"
    )
    mcginley_bars: int = Field(default=14, ge=2, le=100, description="McGinley Dynamic bars")
    mcginley_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="McGinley Dynamic slope threshold in percent for the mcginley_mode filter")
    mcginley_mode: Literal["off", "above", "below"] = Field(
        default="off", description="McGinley Dynamic slope filter: above the threshold or below it"
    )
    cyclicals_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLY/XLP ratio")
    cyclicals_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Cyclicals against defensives (XLY/XLP) against its SMA filter")
    energy_health_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLE/XLV ratio")
    energy_health_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Energy against health (XLE/XLV) against its SMA filter")
    breakeven_days: int = Field(default=50, ge=5, le=400, description="SMA days of the TIP/TLT ratio")
    breakeven_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Inflation breakeven (TIP/TLT) against its SMA filter")
    gdx_days: int = Field(default=50, ge=5, le=400, description="SMA days of the GDX series")
    gdx_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Gold miners (GDX) against its SMA filter")
    ewg_days: int = Field(default=50, ge=5, le=400, description="SMA days of the EWG series")
    ewg_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="Germany (EWG) against its SMA filter")
    turn_of_month_days: int = Field(default=3, ge=1, le=10, description="First days of the month in the turn-of-month window")
    turn_of_month_mode: Literal["off", "only", "skip"] = Field(
        default="off", description="Turn-of-month filter: only trade the window, skip it, or off"
    )
    ha_mode: Literal["off", "confirm"] = Field(
        default="off", description="Heikin-Ashi filter: longs need a green candle, shorts a red one"
    )
    cks_bars: int = Field(default=10, ge=2, le=100, description="Chande Kroll stop bars")
    cks_atr: int = Field(default=10, ge=2, le=100, description="Chande Kroll stop ATR bars")
    cks_mult: float = Field(default=1.0, ge=0.1, le=10.0, description="Chande Kroll stop ATR multiple")
    cks_mode: Literal["off", "confirm"] = Field(
        default="off", description="Chande Kroll stop filter: longs above the long stop, shorts below the short stop"
    )
    zlema_bars: int = Field(default=20, ge=2, le=200, description="Zero-lag EMA bars")
    zlema_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="ZLEMA slope threshold in percent for the zlema_mode filter"
    )
    zlema_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Zero-lag EMA slope filter: above the threshold or below it"
    )
    laguerre_gamma: float = Field(default=0.5, ge=0.05, le=0.95, description="Laguerre RSI gamma")
    laguerre_min: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Laguerre RSI threshold for the laguerre_mode filter"
    )
    laguerre_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Laguerre RSI filter: above the threshold or below it"
    )
    vol_osc_short: int = Field(default=5, ge=1, le=50, description="Volume oscillator short EMA bars")
    vol_osc_long: int = Field(default=20, ge=2, le=200, description="Volume oscillator long EMA bars")
    vol_osc_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="Volume oscillator threshold in percent for the vol_osc_mode filter"
    )
    vol_osc_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Volume oscillator filter: above the threshold or below it"
    )
    ad_bars: int = Field(default=20, ge=2, le=200, description="Accumulation/Distribution line slope bars")
    ad_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="A/D line slope threshold in percent for the ad_mode filter"
    )
    ad_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Accumulation/Distribution line slope filter: above the threshold or below it"
    )
    value_growth_days: int = Field(default=50, ge=5, le=400, description="SMA days of the VTV/VUG ratio")
    value_growth_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Value against growth (VTV/VUG) against its SMA filter")
    nasdaq_days: int = Field(default=50, ge=5, le=400, description="SMA days of the QQQ/SPX ratio")
    nasdaq_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Tech leadership (QQQ/SPX) against its SMA filter")
    credit_ratio_days: int = Field(default=50, ge=5, le=400, description="SMA days of the HYG/LQD ratio")
    credit_ratio_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Credit risk ratio (HYG/LQD) against its SMA filter")
    xbi_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XBI series")
    xbi_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Biotech (XBI) against its SMA filter")
    kre_days: int = Field(default=50, ge=5, le=400, description="SMA days of the KRE series")
    kre_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Regional banks (KRE) against its SMA filter")
    presidential_year: int = Field(default=1, ge=1, le=4, description="Year of the four-year term for the presidential_mode filter")
    presidential_mode: Literal["off", "only", "skip"] = Field(
        default="off", description="Presidential cycle filter: only trade that year, skip it, or off"
    )
    pivot_level: Literal["p", "r1", "s1"] = Field(default="p", description="Pivot level: p, r1 or s1")
    pivot_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Pivot point filter: close above or below the level"
    )
    orb_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Opening range filter: close above the range high or below the range low"
    )
    nvi_bars: int = Field(default=20, ge=2, le=200, description="Negative Volume Index slope bars")
    nvi_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="NVI slope threshold in percent for the nvi_mode filter"
    )
    nvi_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Negative Volume Index slope filter: above the threshold or below it"
    )
    pvi_bars: int = Field(default=20, ge=2, le=200, description="Positive Volume Index slope bars")
    pvi_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="PVI slope threshold in percent for the pvi_mode filter"
    )
    pvi_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Positive Volume Index slope filter: above the threshold or below it"
    )
    avwap_min: float = Field(
        default=0.0, ge=-100.0, le=100.0, description="Anchored VWAP distance threshold in percent for the avwap_mode filter"
    )
    avwap_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Monthly anchored VWAP filter: close above or below the anchored VWAP"
    )
    darvas_bars: int = Field(default=20, ge=2, le=200, description="Darvas box bars")
    darvas_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Darvas box filter: close above the box high or below the box low"
    )
    moon_phase: Literal["new", "full"] = Field(default="new", description="Moon phase for the moon_mode filter")
    moon_days: int = Field(default=2, ge=0, le=10, description="Days around the moon phase for the moon_mode filter")
    moon_mode: Literal["off", "only", "skip"] = Field(
        default="off", description="Moon phase filter: only trade the window, skip it, or off"
    )
    xlc_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLC/SPX ratio")
    xlc_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Communication services (XLC/SPX) against its SMA filter")
    xli_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLI/SPX ratio")
    xli_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Industrials (XLI/SPX) against its SMA filter")
    xlb_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XLB/SPX ratio")
    xlb_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Materials (XLB/SPX) against its SMA filter")
    ibit_days: int = Field(default=50, ge=5, le=400, description="SMA days of the IBIT series")
    ibit_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Spot Bitcoin ETF (IBIT) against its SMA filter")
    vnq_days: int = Field(default=50, ge=5, le=400, description="SMA days of the VNQ/SPX ratio")
    vnq_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Real estate (VNQ/SPX) against its SMA filter")
    frama_bars: int = Field(default=16, ge=4, le=200, description="FRAMA bars")
    frama_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Fractal Adaptive Moving Average slope filter: above or below 0"
    )
    ppo_fast: int = Field(default=12, ge=2, le=100, description="PPO fast EMA bars")
    ppo_slow: int = Field(default=26, ge=3, le=200, description="PPO slow EMA bars")
    ppo_signal: int = Field(default=9, ge=1, le=100, description="PPO signal EMA bars")
    ppo_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Percentage Price Oscillator histogram filter: above or below 0"
    )
    smi_bars: int = Field(default=14, ge=2, le=100, description="Stochastic Momentum Index bars")
    smi_smooth: int = Field(default=3, ge=1, le=20, description="Stochastic Momentum Index smoothing")
    smi_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="SMI threshold for the smi_mode filter")
    smi_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Stochastic Momentum Index filter: above or below the threshold"
    )
    pfe_bars: int = Field(default=10, ge=2, le=100, description="Polarized Fractal Efficiency bars")
    pfe_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="PFE threshold for the pfe_mode filter")
    pfe_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Polarized Fractal Efficiency filter: above or below the threshold"
    )
    renko_atr: float = Field(default=1.0, ge=0.1, le=10.0, description="Renko brick size in ATR")
    renko_mode: Literal["off", "up", "down"] = Field(
        default="off", description="Renko brick filter: only trade when the last brick is up or down"
    )
    cfo_bars: int = Field(default=14, ge=2, le=100, description="Chande Forecast Oscillator bars")
    cfo_min: float = Field(default=0.0, ge=-100.0, le=100.0, description="CFO threshold for the cfo_mode filter")
    cfo_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Chande Forecast Oscillator filter: above or below the threshold"
    )
    opex_mode: Literal["off", "only", "skip"] = Field(
        default="off", description="Options expiration week filter: only trade it, skip it, or off"
    )
    soxx_days: int = Field(default=50, ge=5, le=400, description="SMA days of the SOXX/SPX ratio")
    soxx_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Semiconductors (SOXX/SPX) against its SMA filter")
    itb_days: int = Field(default=50, ge=5, le=400, description="SMA days of the ITB/SPX ratio")
    itb_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Home construction (ITB/SPX) against its SMA filter")
    xrt_days: int = Field(default=50, ge=5, le=400, description="SMA days of the XRT/SPX ratio")
    xrt_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Retail (XRT/SPX) against its SMA filter")
    ewz_days: int = Field(default=50, ge=5, le=400, description="SMA days of the EWZ/SPX ratio")
    ewz_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Brazil (EWZ/SPX) against its SMA filter")
    mara_days: int = Field(default=50, ge=5, le=400, description="SMA days of the MARA series")
    mara_mode: Literal[
        "off", "all_above", "all_below", "longs_above", "longs_below", "shorts_above", "shorts_below"
    ] = Field(default="off", description="Crypto miner (MARA) against its SMA filter")
    hurst_bars: int = Field(default=100, ge=32, le=400, description="Hurst exponent bars")
    hurst_min: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Hurst exponent threshold for the hurst_mode filter"
    )
    hurst_max: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Hurst exponent cap for the hurst_mode filter"
    )
    hurst_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Hurst exponent filter: above the threshold, below the cap, confirm a persistent tape, or off",
    )
    entropy_bars: int = Field(default=50, ge=8, le=400, description="Return entropy bars")
    entropy_min: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Return entropy floor for the entropy_mode filter"
    )
    entropy_max: float = Field(
        default=0.9, ge=0.0, le=1.0, description="Return entropy cap for the entropy_mode filter"
    )
    entropy_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Return entropy filter: above the floor, below the cap, confirm an ordered tape, or off",
    )
    gk_bars: int = Field(default=20, ge=2, le=200, description="Garman-Klass volatility bars")
    gk_min: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Garman-Klass volatility floor in percent for the gk_mode filter"
    )
    gk_max: float = Field(
        default=100.0, ge=0.0, le=100.0, description="Garman-Klass volatility cap in percent for the gk_mode filter"
    )
    gk_mode: Literal["off", "above", "below"] = Field(
        default="off", description="Garman-Klass volatility filter: above the floor or below the cap"
    )
    rvi_bars: int = Field(default=10, ge=2, le=100, description="Relative Vigor Index bars")
    rvi_min: float = Field(
        default=0.0, ge=-1.0, le=1.0, description="Relative Vigor Index threshold for the rvi_mode filter"
    )
    rvi_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Relative Vigor Index filter: above the threshold, below it, confirm the trade side, or off",
    )
    cog_bars: int = Field(default=10, ge=2, le=100, description="Center of Gravity bars")
    cog_min: float = Field(
        default=-5.0, ge=-100.0, le=0.0, description="Center of Gravity floor for the cog_mode filter"
    )
    cog_max: float = Field(
        default=-5.0, ge=-100.0, le=0.0, description="Center of Gravity cap for the cog_mode filter"
    )
    cog_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Center of Gravity filter: above the floor, below the cap, confirm the trade side, or off",
    )
    stochrsi_bars: int = Field(default=14, ge=2, le=100, description="Stochastic RSI bars")
    stochrsi_min: float = Field(
        default=20.0, ge=0.0, le=100.0, description="Stochastic RSI floor for the stochrsi_mode filter"
    )
    stochrsi_max: float = Field(
        default=80.0, ge=0.0, le=100.0, description="Stochastic RSI cap for the stochrsi_mode filter"
    )
    stochrsi_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Stochastic RSI filter: above the floor, below the cap, confirm the trade side, or off",
    )
    zscore_bars: int = Field(default=50, ge=2, le=400, description="Z-score bars")
    zscore_min: float = Field(
        default=0.0, ge=-10.0, le=10.0, description="Z-score floor for the zscore_mode filter"
    )
    zscore_max: float = Field(
        default=0.0, ge=-10.0, le=10.0, description="Z-score cap for the zscore_mode filter"
    )
    zscore_mode: Literal["off", "above", "below", "confirm"] = Field(
        default="off",
        description="Z-score filter: above the floor, below the cap, confirm the trade side, or off",
    )
    hyg_days: int = Field(default=50, ge=5, le=400, description="SMA days of the high yield credit ETF")
    hyg_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="HYG against its SMA filter")
    slv_days: int = Field(default=50, ge=5, le=400, description="SMA days of the silver ETF")
    slv_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="SLV against its SMA filter")
    smh_days: int = Field(default=50, ge=5, le=400, description="SMA days of the semiconductor ETF")
    smh_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="SMH against its SMA filter")
    usdjpy_days: int = Field(default=50, ge=5, le=400, description="SMA days of the dollar-yen pair")
    usdjpy_mode: Literal[
        "off",
        "all_above",
        "all_below",
        "longs_above",
        "longs_below",
        "shorts_above",
        "shorts_below",
    ] = Field(default="off", description="USDJPY against its SMA filter")
    vxn_min: float = Field(
        default=1.0, ge=0.5, le=2.0, description="VXN/VIX ratio threshold for the vxn_mode filter"
    )
    vxn_mode: Literal["off", "above", "below"] = Field(
        default="off",
        description="VXN/VIX ratio filter: skip when the tech implied volatility ratio is above or below the threshold",
    )

    @field_validator("excluded_weekdays", "excluded_entry_weekdays", "entry_weekdays")
    @classmethod
    def _valid_excluded_weekdays(cls, value: list[int]) -> list[int]:
        if any(day < 0 or day > 6 for day in value):
            raise ValueError("excluded weekdays must contain ISO days 0..6")
        if len(value) != len(set(value)):
            raise ValueError("duplicate excluded weekday")
        return sorted(value)

    @field_validator("excluded_entry_days")
    @classmethod
    def _valid_excluded_days(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 31 for day in value):
            raise ValueError("excluded days must contain days of the month 1..31")
        if len(value) != len(set(value)):
            raise ValueError("duplicate excluded day")
        return sorted(value)

    @field_validator("excluded_entry_months")
    @classmethod
    def _valid_excluded_months(cls, value: list[int]) -> list[int]:
        if any(month < 1 or month > 12 for month in value):
            raise ValueError("excluded months must contain months 1..12")
        if len(value) != len(set(value)):
            raise ValueError("duplicate excluded month")
        return sorted(value)

    @field_validator("excluded_entry_hours", "entry_hours")
    @classmethod
    def _valid_excluded_hours(cls, value: list[int]) -> list[int]:
        if any(hour < 0 or hour > 23 for hour in value):
            raise ValueError("excluded hours must contain hours 0..23")
        if len(value) != len(set(value)):
            raise ValueError("duplicate excluded hour")
        return sorted(value)


class ChannelTrendStrategy(BaseStrategy):
    id = "channel_trend"
    name = "Channel breakout with trend filter"
    version = "0.1.0"
    params_model = ChannelTrendParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = ChannelTrendParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        filter_bars = self.params.filter
        if self.params.filter_days > 0:
            # The real bar count depends on the timeframe; 6 bars a day (4h) is
            # the default profile. evaluate() enforces the exact count once the
            # bar timestamps are known.
            filter_bars = self.params.filter_days * 6
        momentum_bars = self.params.momentum_days * 6 if self.params.momentum_days > 0 else 0
        vol_bars = 0
        if self.params.vol_percentile_max > 0 or self.params.vol_percentile_min > 0:
            # Same 4h default as filter_days: the percentile needs a full year
            # of daily closes plus the 30-day window.
            vol_bars = VOL_WARMUP_DAYS * 6
        needed = max(
            self.params.channel,
            self.params.atr_period,
            filter_bars + (self.params.filter_slope_bars if self.params.filter_slope_bars > 0 else 0),
            self.params.ma_sep_fast if (self.params.ma_sep_min > 0 and self.params.ma_sep_fast > 0) else 0,
            momentum_bars + 1 if momentum_bars > 0 else 0,
            vol_bars,
            _extra_bars(self.params),
        ) + 2
        return Warmup(bars={"*": needed}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        filter_bars = _filter_bars(p, bars)
        momentum_bars = _momentum_bars(p, bars)
        needed = _needed(p, filter_bars, momentum_bars)
        phases = [
            Phase(
                key="warmup",
                label="Warmup",
                status="done" if len(bars) >= needed else "active",
                ts=bars[-1].t if bars else None,
                detail=f"{min(len(bars), needed)}/{needed} candles",
            )
        ]
        if len(bars) < needed:
            return StrategyOutput(
                state="warmup",
                state_label="Warming up",
                phases=phases,
                metrics={"bars": Metric(label="Bars", value=len(bars), format="number", unit="bars")},
            )

        last = bars[-1]
        history = bars[:-1]
        upper = highest(history, p.channel)
        lower = lowest(history, p.channel)
        volatility = atr(bars, p.atr_period)
        closes = [bar.c for bar in bars]
        tide = sma(closes, filter_bars) if filter_bars > 0 else None
        if upper is None or lower is None or volatility is None or volatility <= 0:
            return StrategyOutput(state="warmup", state_label="Warming up", phases=phases)

        tick_size = md.context.get("tick_size")
        buffer = 0.0
        if isinstance(tick_size, (int, float)) and math.isfinite(tick_size) and tick_size > 0:
            buffer = 0.0

        broke_up = last.c > upper + buffer
        broke_down = last.c < lower - buffer
        if tide is not None:
            if broke_up and last.c <= tide:
                broke_up = False
            if broke_down and last.c >= tide:
                broke_down = False
        if p.long_only:
            broke_down = False
        slope_block = False
        if tide is not None and p.filter_slope_bars > 0:
            earlier = closes[: -p.filter_slope_bars]
            tide_earlier = sma(earlier, filter_bars)
            if tide_earlier is None:
                slope_block = True
            elif broke_up and tide <= tide_earlier:
                slope_block = True
            elif broke_down and tide >= tide_earlier:
                slope_block = True
        if slope_block:
            broke_up = False
            broke_down = False
        sep_block = False
        sep_gap = 0.0
        if tide is not None and p.ma_sep_min > 0 and p.ma_sep_fast > 0:
            fast_tide = sma(closes, p.ma_sep_fast)
            if fast_tide is None or tide <= 0:
                sep_block = True
            else:
                sep_gap = (fast_tide - tide) / tide * 100.0
                if broke_up and sep_gap < p.ma_sep_min:
                    sep_block = True
                elif broke_down and sep_gap > -p.ma_sep_min:
                    sep_block = True
            if sep_block:
                broke_up = False
                broke_down = False
        rsi_value = rsi(closes, p.rsi_period) if p.rsi_period > 0 else None
        adx_value = adx(bars, p.adx_period) if p.adx_period > 0 else None
        vol_ratio: float | None = None
        if p.vol_period > 0 and p.vol_mult > 0:
            avg_vol = sma([bar.v for bar in bars[:-1]], p.vol_period)
            if avg_vol is not None and avg_vol > 0:
                vol_ratio = last.v / avg_vol
        blocked = None
        if (broke_up or broke_down) and rsi_value is not None and not (p.rsi_min <= rsi_value <= p.rsi_max):
            blocked = f"RSI {rsi_value:.0f} outside {p.rsi_min:g}-{p.rsi_max:g}"
        if blocked is None and (broke_up or broke_down) and adx_value is not None and adx_value < p.adx_min:
            blocked = f"ADX {adx_value:.0f} below {p.adx_min:g}"
        if blocked is None and (broke_up or broke_down) and adx_value is not None and p.adx_max > 0 and adx_value > p.adx_max:
            blocked = f"ADX {adx_value:.0f} above {p.adx_max:g}"
        if blocked is None and (broke_up or broke_down) and vol_ratio is not None and vol_ratio < p.vol_mult:
            blocked = f"volume {vol_ratio:.2f}x below {p.vol_mult:g}x"
        if blocked is None and slope_block:
            blocked = f"SMA({filter_bars}) slope not aligned over {p.filter_slope_bars} bars"
        if blocked is None and sep_block:
            blocked = f"SMA({p.ma_sep_fast}) separation {sep_gap:.2f}% below {p.ma_sep_min:g}%"
        if blocked is not None:
            broke_up = False
            broke_down = False
        side = "long" if broke_up else "short" if broke_down else None
        if side is not None and p.min_breakout_atr > 0:
            edge = upper if side == "long" else lower
            breakout_atr = abs(last.c - edge) / volatility
            if breakout_atr < p.min_breakout_atr:
                blocked = f"breakout {breakout_atr:.2f} ATR below {p.min_breakout_atr:g} ATR"
                side = None
        if side is not None and p.max_breakout_atr > 0:
            edge = upper if side == "long" else lower
            breakout_atr = abs(last.c - edge) / volatility
            if breakout_atr > p.max_breakout_atr:
                blocked = f"breakout {breakout_atr:.2f} ATR above {p.max_breakout_atr:g} ATR"
                side = None
        if side is not None and (p.atr_pct_min > 0 or p.atr_pct_max > 0):
            atr_pct = volatility / last.c * 100.0 if last.c > 0 else 0.0
            if p.atr_pct_min > 0 and atr_pct < p.atr_pct_min:
                blocked = f"ATR {atr_pct:.2f}% below {p.atr_pct_min:g}%"
                side = None
            elif p.atr_pct_max > 0 and atr_pct > p.atr_pct_max:
                blocked = f"ATR {atr_pct:.2f}% above {p.atr_pct_max:g}%"
                side = None
        if side is not None and p.atr_ratio_max > 0:
            series = [value for value in atr_series(bars, p.atr_period) if value is not None]
            baseline = sma(series, 50)
            if baseline is not None and baseline > 0:
                ratio = volatility / baseline
                if ratio > p.atr_ratio_max:
                    blocked = f"ATR ratio {ratio:.2f} above {p.atr_ratio_max:g}"
                    side = None
        if side is not None and p.body_min > 0:
            span = last.h - last.l
            if span > 0:
                position = (last.c - last.l) / span if side == "long" else (last.h - last.c) / span
                if position < p.body_min:
                    blocked = f"close at {position:.0%} of the bar range below {p.body_min:.0%}"
                    side = None
        if side is not None and p.excluded_weekdays:
            day = _weekday(last.t)
            if day in p.excluded_weekdays:
                blocked = f"{WEEKDAYS[day]} excluded"
                side = None
        if side is not None and p.excluded_entry_weekdays and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_day = _weekday(last.t + step)
            if fill_day in p.excluded_entry_weekdays:
                blocked = f"{WEEKDAYS[fill_day]} entry excluded"
                side = None
        if side is not None and p.excluded_entry_months and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_month = (last.t + step).month
            if fill_month in p.excluded_entry_months:
                blocked = f"{MONTHS[fill_month - 1]} entry excluded"
                side = None
        if side is not None and p.excluded_entry_hours and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_hour = (last.t + step).hour
            if fill_hour in p.excluded_entry_hours:
                blocked = f"{fill_hour:02d}:00 UTC entry excluded"
                side = None
        if side is not None and (p.breadth_min > 0 or p.breadth_max > 0):
            breadth = market_breadth_pct(md.bars, last.t)
            if breadth is not None:
                if p.breadth_min > 0 and breadth < p.breadth_min:
                    blocked = f"breadth {breadth:.0f}% below {p.breadth_min:g}%"
                    side = None
                elif p.breadth_max > 0 and breadth > p.breadth_max:
                    blocked = f"breadth {breadth:.0f}% above {p.breadth_max:g}%"
                    side = None
        if side is not None and p.ethbtc_mode != "off":
            regime = ethbtc_regime(md.bars, last.t)
            if regime is not None:
                scope, want = p.ethbtc_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"ETH/BTC {regime} its SMA(200)"
                    side = None
        if side is not None and (p.vol_percentile_min > 0 or p.vol_percentile_max > 0):
            percentile = btc_vol_percentile(md.bars.get("BTC") or [], last.t)
            if percentile is not None:
                if p.vol_percentile_max > 0 and percentile > p.vol_percentile_max:
                    blocked = f"BTC volatility percentile {percentile:.0f} above {p.vol_percentile_max:g}"
                    side = None
                elif p.vol_percentile_min > 0 and percentile < p.vol_percentile_min:
                    blocked = f"BTC volatility percentile {percentile:.0f} below {p.vol_percentile_min:g}"
                    side = None
        if side is not None and momentum_bars > 0 and len(bars) > momentum_bars:
            past = bars[-1 - momentum_bars].c
            if past > 0:
                change = (last.c / past - 1.0) * 100.0
                if side == "long" and change < p.momentum_min:
                    blocked = f"momentum {change:.1f}% over {p.momentum_days} days below {p.momentum_min:g}%"
                    side = None
                elif side == "short" and change > -p.momentum_min:
                    blocked = f"momentum {change:.1f}% over {p.momentum_days} days above -{p.momentum_min:g}%"
                    side = None
        macro = md.context.get("macro") if isinstance(md.context, dict) else None
        macro = macro if isinstance(macro, dict) else {}
        if side is not None and p.squeeze_bars > 0 and (p.squeeze_max > 0 or p.squeeze_min > 0):
            squeeze = squeeze_percentile(history, p.squeeze_bars, p.squeeze_lookback)
            if squeeze is not None:
                if p.squeeze_max > 0 and squeeze > p.squeeze_max:
                    blocked = f"squeeze percentile {squeeze:.0f} above {p.squeeze_max:g}"
                    side = None
                elif p.squeeze_min > 0 and squeeze < p.squeeze_min:
                    blocked = f"squeeze percentile {squeeze:.0f} below {p.squeeze_min:g}"
                    side = None
        if side is not None and p.xs_momentum_days > 0 and p.xs_momentum_min > 0:
            rank = xs_momentum_percentile(md.bars, md.primary, last.t, p.xs_momentum_days)
            if rank is not None:
                want = rank if p.xs_mode == "with" else 100.0 - rank
                if side == "long" and want < p.xs_momentum_min:
                    blocked = f"cross-sectional momentum percentile {rank:.0f} below {p.xs_momentum_min:g}"
                    side = None
                elif side == "short" and want > 100.0 - p.xs_momentum_min:
                    blocked = f"cross-sectional momentum percentile {rank:.0f} above {100.0 - p.xs_momentum_min:g}"
                    side = None
        if side is not None and (p.spx_corr_max > 0 or p.spx_corr_min > 0):
            corr = spx_correlation(bars, macro.get("SPX"), last.t, p.spx_corr_days)
            if corr is not None:
                if p.spx_corr_max > 0 and corr > p.spx_corr_max:
                    blocked = f"SPX correlation {corr:.2f} above {p.spx_corr_max:g}"
                    side = None
                elif p.spx_corr_min > 0 and corr < p.spx_corr_min:
                    blocked = f"SPX correlation {corr:.2f} below {p.spx_corr_min:g}"
                    side = None
        if side is not None and p.dxy_mode != "off":
            regime = dxy_regime(macro.get("DXY"), last.t, p.dxy_days)
            if regime is not None:
                scope, want = p.dxy_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"DXY {regime} its SMA({p.dxy_days})"
                    side = None
        if side is not None and p.stables_mode != "off":
            regime = flow_regime(macro.get("STABLES"), last.t, p.stables_days)
            if regime is not None:
                scope, want = p.stables_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"stablecoin supply {regime} over {p.stables_days} days"
                    side = None
        if side is not None and p.etf_mode != "off":
            regime = etf_regime(macro.get("ETF_FLOW"), last.t, p.etf_days)
            if regime is not None:
                scope, want = p.etf_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"ETF net flow {regime} over {p.etf_days} days"
                    side = None
        if side is not None and (p.oi_change_max > 0 or p.oi_percentile_max > 0 or p.oi_percentile_min > 0):
            oi = macro.get("BTC_OI")
            if p.oi_change_max > 0:
                oi_change = change_pct_at(oi, last.t, 1)
                if oi_change is not None and oi_change > p.oi_change_max:
                    blocked = f"BTC open interest 24h change {oi_change:.1f}% above {p.oi_change_max:g}%"
                    side = None
            if side is not None and p.oi_percentile_max > 0:
                oi_rank = percentile_at(oi, last.t, 365)
                if oi_rank is not None and oi_rank > p.oi_percentile_max:
                    blocked = f"BTC open interest percentile {oi_rank:.0f} above {p.oi_percentile_max:g}"
                    side = None
            if side is not None and p.oi_percentile_min > 0:
                oi_rank = percentile_at(oi, last.t, 365)
                if oi_rank is not None and oi_rank < p.oi_percentile_min:
                    blocked = f"BTC open interest percentile {oi_rank:.0f} below {p.oi_percentile_min:g}"
                    side = None
        if side is not None and p.funding_max_bps > 0:
            funding = md.context.get("funding_bps") if isinstance(md.context, dict) else None
            if isinstance(funding, (int, float)):
                if side == "long" and funding > p.funding_max_bps:
                    blocked = f"funding {funding:.1f} bps above {p.funding_max_bps:g} bps"
                    side = None
                elif side == "short" and funding < -p.funding_max_bps:
                    blocked = f"funding {funding:.1f} bps below -{p.funding_max_bps:g} bps"
                    side = None
        if side is not None and p.wick_max > 0:
            span = last.h - last.l
            if span > 0:
                if side == "long":
                    wick = (last.h - max(last.o, last.c)) / span * 100.0
                else:
                    wick = (min(last.o, last.c) - last.l) / span * 100.0
                if wick > p.wick_max:
                    blocked = f"wick against the trade {wick:.0f}% of the bar range above {p.wick_max:g}%"
                    side = None
        if side is not None and p.rsi_div_bars > 0:
            div = rsi_divergence(bars, p.rsi_period if p.rsi_period > 0 else 14, p.rsi_div_bars)
            if div is not None:
                kind, gap = div
                if side == "long" and kind == "high" and gap < -p.rsi_div_min:
                    blocked = f"bearish RSI divergence {gap:.1f} points at the new high"
                    side = None
                elif side == "short" and kind == "low" and gap > p.rsi_div_min:
                    blocked = f"bullish RSI divergence {gap:.1f} points at the new low"
                    side = None
        if side is not None and (p.btc_corr_max > 0 or p.btc_corr_min > 0):
            corr = daily_correlation(bars, md.bars.get("BTC") or [], last.t, p.btc_corr_days)
            if corr is not None:
                if p.btc_corr_max > 0 and corr > p.btc_corr_max:
                    blocked = f"BTC correlation {corr:.2f} above {p.btc_corr_max:g}"
                    side = None
                elif p.btc_corr_min > 0 and corr < p.btc_corr_min:
                    blocked = f"BTC correlation {corr:.2f} below {p.btc_corr_min:g}"
                    side = None
        if side is not None and (p.eth_btc_corr_max > 0 or p.eth_btc_corr_min > 0):
            corr = daily_correlation(
                md.bars.get("ETH") or [], md.bars.get("BTC") or [], last.t, p.eth_btc_corr_days
            )
            if corr is not None:
                if p.eth_btc_corr_max > 0 and corr > p.eth_btc_corr_max:
                    blocked = f"BTC/ETH correlation {corr:.2f} above {p.eth_btc_corr_max:g}"
                    side = None
                elif p.eth_btc_corr_min > 0 and corr < p.eth_btc_corr_min:
                    blocked = f"BTC/ETH correlation {corr:.2f} below {p.eth_btc_corr_min:g}"
                    side = None
        if side is not None and (p.vol_rank_min > 0 or p.vol_rank_max > 0):
            rank = volume_rank(bars, p.vol_rank_bars)
            if rank is not None:
                if p.vol_rank_max > 0 and rank > p.vol_rank_max:
                    blocked = f"volume percentile {rank:.0f} above {p.vol_rank_max:g}"
                    side = None
                elif p.vol_rank_min > 0 and rank < p.vol_rank_min:
                    blocked = f"volume percentile {rank:.0f} below {p.vol_rank_min:g}"
                    side = None
        if side is not None and p.dollar_vol_min > 0:
            median = dollar_volume_millions(bars, p.dollar_vol_bars)
            if median is not None and median < p.dollar_vol_min:
                blocked = f"median dollar volume {median:.1f}M below {p.dollar_vol_min:g}M"
                side = None
        if side is not None and p.funding_oi_bps > 0 and p.funding_oi_change > 0:
            funding = md.context.get("funding_bps") if isinstance(md.context, dict) else None
            oi_change = change_pct_at(macro.get("BTC_OI"), last.t, 1)
            if (
                isinstance(funding, (int, float))
                and oi_change is not None
                and oi_change > p.funding_oi_change
            ):
                if side == "long" and funding > p.funding_oi_bps:
                    blocked = (
                        f"funding {funding:.1f} bps and open interest +{oi_change:.1f}% crowded the long side"
                    )
                    side = None
                elif side == "short" and funding < -p.funding_oi_bps:
                    blocked = (
                        f"funding {funding:.1f} bps and open interest +{oi_change:.1f}% crowded the short side"
                    )
                    side = None
        if side is not None and p.entry_hours and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_hour = (last.t + step).hour
            if fill_hour not in p.entry_hours:
                blocked = f"{fill_hour:02d}:00 UTC entry outside the allowed hours"
                side = None
        if side is not None and p.entry_weekdays and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_day = _weekday(last.t + step)
            if fill_day not in p.entry_weekdays:
                blocked = f"{WEEKDAYS[fill_day]} entry outside the allowed days"
                side = None
        if side is not None and p.vix_max > 0:
            vix = value_at(macro.get("VIX"), last.t)
            if vix is not None and vix > p.vix_max:
                blocked = f"VIX {vix:.1f} above {p.vix_max:g}"
                side = None
        if side is not None and p.yield_mode != "off":
            regime = dxy_regime(macro.get("TNX"), last.t, p.yield_days)
            if regime is not None:
                scope, want = p.yield_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"10-year yield {regime} its SMA({p.yield_days})"
                    side = None
        if side is not None and p.gold_mode != "off":
            regime = dxy_regime(macro.get("GOLD"), last.t, p.gold_days)
            if regime is not None:
                scope, want = p.gold_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"gold {regime} its SMA({p.gold_days})"
                    side = None
        if side is not None and p.basis_bps_max > 0:
            basis = value_at(macro.get("BTC_BASIS"), last.t)
            if basis is not None:
                if side == "long" and basis > p.basis_bps_max:
                    blocked = f"BTC basis {basis:.1f} bps above {p.basis_bps_max:g} bps"
                    side = None
                elif side == "short" and basis < -p.basis_bps_max:
                    blocked = f"BTC basis {basis:.1f} bps below -{p.basis_bps_max:g} bps"
                    side = None
        if side is not None and p.excluded_entry_days and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_day_of_month = (last.t + step).day
            if fill_day_of_month in p.excluded_entry_days:
                blocked = f"day {fill_day_of_month} of the month entry excluded"
                side = None
        if side is not None and p.turn_of_month_mode != "off" and len(bars) >= 2:
            step = last.t - bars[-2].t
            fill_stamp = last.t + step
            next_day = fill_stamp + step
            in_window = fill_stamp.month != next_day.month or fill_stamp.day <= p.turn_of_month_days
            if p.turn_of_month_mode == "only" and not in_window:
                blocked = f"turn of month day {fill_stamp.day} outside the window"
                side = None
            elif p.turn_of_month_mode == "skip" and in_window:
                blocked = f"turn of month day {fill_stamp.day} skipped"
                side = None
        if side is not None and p.streak_max > 0:
            streak = close_streak(bars)
            if side == "long" and streak >= p.streak_max:
                blocked = f"{streak} up closes in a row at or above {p.streak_max}"
                side = None
            elif side == "short" and -streak >= p.streak_max:
                blocked = f"{-streak} down closes in a row at or above {p.streak_max}"
                side = None
        if side is not None and p.high_dist_max > 0:
            lookback = _days_bars(bars, 365)
            if side == "long":
                distance = high_distance_pct(bars, lookback)
                if distance is not None and distance > p.high_dist_max:
                    blocked = f"close {distance:.0f}% below the 365-day high above {p.high_dist_max:g}%"
                    side = None
            else:
                distance = low_distance_pct(bars, lookback)
                if distance is not None and distance > p.high_dist_max:
                    blocked = f"close {distance:.0f}% above the 365-day low above {p.high_dist_max:g}%"
                    side = None
        if side is not None and p.obv_mode != "off":
            trend = obv_trend(bars, p.obv_bars)
            if trend is not None:
                if p.obv_mode == "above" and trend != "above":
                    blocked = f"OBV {trend} its SMA({p.obv_bars})"
                    side = None
                elif p.obv_mode == "below" and trend != "below":
                    blocked = f"OBV {trend} its SMA({p.obv_bars})"
                    side = None
                elif p.obv_mode == "confirm":
                    if side == "long" and trend != "above":
                        blocked = f"OBV {trend} its SMA({p.obv_bars}) against the long"
                        side = None
                    elif side == "short" and trend != "below":
                        blocked = f"OBV {trend} its SMA({p.obv_bars}) against the short"
                        side = None
        if side is not None and p.taker_mode != "off":
            ratio = value_at(macro.get("TAKER_RATIO"), last.t)
            if ratio is not None:
                if p.taker_mode == "above" and ratio < p.taker_min:
                    blocked = f"taker buy/sell ratio {ratio:.2f} below {p.taker_min:g}"
                    side = None
                elif p.taker_mode == "below" and ratio > p.taker_min:
                    blocked = f"taker buy/sell ratio {ratio:.2f} above {p.taker_min:g}"
                    side = None
                elif p.taker_mode == "confirm":
                    if side == "long" and ratio < p.taker_min:
                        blocked = f"taker buy/sell ratio {ratio:.2f} below {p.taker_min:g} against the long"
                        side = None
                    elif side == "short" and ratio > 1.0 / p.taker_min:
                        blocked = f"taker buy/sell ratio {ratio:.2f} above {1.0 / p.taker_min:g} against the short"
                        side = None
        if side is not None and p.top_trader_mode != "off":
            ratio = value_at(macro.get("TOP_TRADER"), last.t)
            if ratio is not None:
                scope, want = p.top_trader_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                ok = ratio >= p.top_trader_level if want == "above" else ratio <= p.top_trader_level
                if in_scope and not ok:
                    blocked = f"top trader long/short ratio {ratio:.2f} {'below' if want == 'above' else 'above'} {p.top_trader_level:g}"
                    side = None
        if side is not None and p.dvol_max > 0:
            dvol = value_at(macro.get("DVOL"), last.t)
            if dvol is not None and dvol > p.dvol_max:
                blocked = f"DVOL {dvol:.1f} above {p.dvol_max:g}"
                side = None
        if side is not None and p.curve_mode != "off":
            spread = value_at(macro.get("YIELD_CURVE"), last.t)
            if spread is not None:
                scope, want = p.curve_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                ok = spread >= p.curve_min if want == "above" else spread <= p.curve_min
                if in_scope and not ok:
                    blocked = f"10-year minus 3-month yield {spread:.2f} {'below' if want == 'above' else 'above'} {p.curve_min:g}"
                    side = None
        if side is not None and p.credit_mode != "off":
            regime = dxy_regime(macro.get("CREDIT"), last.t, p.credit_days)
            if regime is not None:
                scope, want = p.credit_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"credit ratio {regime} its SMA({p.credit_days})"
                    side = None
        if side is not None and p.copper_mode != "off":
            regime = dxy_regime(macro.get("COPPER_GOLD"), last.t, p.copper_days)
            if regime is not None:
                scope, want = p.copper_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"copper/gold {regime} its SMA({p.copper_days})"
                    side = None
        if side is not None and p.spx_mode != "off":
            regime = dxy_regime(macro.get("SPX"), last.t, p.spx_days)
            if regime is not None:
                scope, want = p.spx_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"S&P 500 {regime} its SMA({p.spx_days})"
                    side = None
        if side is not None and p.alt_mode != "off":
            perf = alt_season_pct(md.bars, last.t, p.alt_days)
            if perf is not None:
                ok = perf >= p.alt_min if p.alt_mode == "above" else perf <= p.alt_min
                if not ok:
                    blocked = f"alt/BTC {p.alt_days}-day relative return {perf:.1f}% {'below' if p.alt_mode == 'above' else 'above'} {p.alt_min:g}%"
                    side = None
        if side is not None and p.dispersion_mode != "off":
            disp = dispersion_pct(md.bars, last.t, p.dispersion_days)
            if disp is not None:
                ok = disp >= p.dispersion_min if p.dispersion_mode == "above" else disp <= p.dispersion_min
                if not ok:
                    blocked = f"{p.dispersion_days}-day dispersion {disp:.1f}% {'below' if p.dispersion_mode == 'above' else 'above'} {p.dispersion_min:g}%"
                    side = None
        if side is not None and p.vwap_max > 0:
            distance = vwap_distance_pct(bars, p.vwap_bars)
            if distance is not None:
                if side == "long" and distance > p.vwap_max:
                    blocked = f"close {distance:.1f}% above the {p.vwap_bars}-bar VWAP above {p.vwap_max:g}%"
                    side = None
                elif side == "short" and distance < -p.vwap_max:
                    blocked = f"close {-distance:.1f}% below the {p.vwap_bars}-bar VWAP above {p.vwap_max:g}%"
                    side = None
        if side is not None and p.macd_mode != "off":
            hist = macd_histogram(bars, p.macd_fast, p.macd_slow, p.macd_signal)
            if hist is not None:
                if p.macd_mode == "above" and hist <= 0:
                    blocked = f"MACD histogram {hist:.2f} below 0"
                    side = None
                elif p.macd_mode == "below" and hist >= 0:
                    blocked = f"MACD histogram {hist:.2f} above 0"
                    side = None
                elif p.macd_mode == "confirm":
                    if side == "long" and hist <= 0:
                        blocked = f"MACD histogram {hist:.2f} below 0 against the long"
                        side = None
                    elif side == "short" and hist >= 0:
                        blocked = f"MACD histogram {hist:.2f} above 0 against the short"
                        side = None
        if side is not None and p.stoch_mode != "off":
            kd = stochastic_kd(bars, p.stoch_k, p.stoch_d)
            if kd is not None:
                k_value, d_value = kd
                if p.stoch_mode == "above" and k_value < p.stoch_min:
                    blocked = f"stochastic %K {k_value:.0f} below {p.stoch_min:g}"
                    side = None
                elif p.stoch_mode == "below" and k_value > p.stoch_max:
                    blocked = f"stochastic %K {k_value:.0f} above {p.stoch_max:g}"
                    side = None
                elif p.stoch_mode == "confirm":
                    if side == "long" and k_value <= d_value:
                        blocked = f"stochastic %K {k_value:.0f} below %D {d_value:.0f} against the long"
                        side = None
                    elif side == "short" and k_value >= d_value:
                        blocked = f"stochastic %K {k_value:.0f} above %D {d_value:.0f} against the short"
                        side = None
        if side is not None and p.bb_mode != "off":
            pct_b = bollinger_percent_b(bars, p.bb_bars, p.bb_k)
            if pct_b is not None:
                if p.bb_mode == "above" and pct_b < p.bb_min:
                    blocked = f"Bollinger %B {pct_b:.2f} below {p.bb_min:g}"
                    side = None
                elif p.bb_mode == "below" and pct_b > p.bb_max:
                    blocked = f"Bollinger %B {pct_b:.2f} above {p.bb_max:g}"
                    side = None
                elif p.bb_mode == "confirm":
                    if side == "long" and pct_b < 0.5:
                        blocked = f"Bollinger %B {pct_b:.2f} below 0.5 against the long"
                        side = None
                    elif side == "short" and pct_b > 0.5:
                        blocked = f"Bollinger %B {pct_b:.2f} above 0.5 against the short"
                        side = None
        if side is not None and p.mfi_mode != "off":
            mfi_value = mfi(bars, p.mfi_bars)
            if mfi_value is not None:
                if p.mfi_mode == "above" and mfi_value < p.mfi_min:
                    blocked = f"MFI {mfi_value:.0f} below {p.mfi_min:g}"
                    side = None
                elif p.mfi_mode == "below" and mfi_value > p.mfi_max:
                    blocked = f"MFI {mfi_value:.0f} above {p.mfi_max:g}"
                    side = None
                elif p.mfi_mode == "confirm":
                    if side == "long" and mfi_value < 50.0:
                        blocked = f"MFI {mfi_value:.0f} below 50 against the long"
                        side = None
                    elif side == "short" and mfi_value > 50.0:
                        blocked = f"MFI {mfi_value:.0f} above 50 against the short"
                        side = None
        if side is not None and p.cci_mode != "off":
            cci_value = cci(bars, p.cci_bars)
            if cci_value is not None:
                if p.cci_mode == "above" and cci_value < p.cci_min:
                    blocked = f"CCI {cci_value:.0f} below {p.cci_min:g}"
                    side = None
                elif p.cci_mode == "below" and cci_value > p.cci_max:
                    blocked = f"CCI {cci_value:.0f} above {p.cci_max:g}"
                    side = None
                elif p.cci_mode == "confirm":
                    if side == "long" and cci_value <= 0:
                        blocked = f"CCI {cci_value:.0f} below 0 against the long"
                        side = None
                    elif side == "short" and cci_value >= 0:
                        blocked = f"CCI {cci_value:.0f} above 0 against the short"
                        side = None
        if side is not None and p.supertrend_mode != "off":
            trend = supertrend_direction(bars, p.supertrend_bars, p.supertrend_mult)
            if trend is not None:
                if p.supertrend_mode == "above" and trend != "up":
                    blocked = f"Supertrend {trend} against the long"
                    side = None
                elif p.supertrend_mode == "below" and trend != "down":
                    blocked = f"Supertrend {trend} against the short"
                    side = None
                elif p.supertrend_mode == "confirm":
                    if side == "long" and trend != "up":
                        blocked = f"Supertrend {trend} against the long"
                        side = None
                    elif side == "short" and trend != "down":
                        blocked = f"Supertrend {trend} against the short"
                        side = None
        if side is not None and p.ichi_mode != "off":
            cloud = ichimoku_cloud_state(bars, p.ichi_tenkan, p.ichi_kijun, p.ichi_senkou)
            if cloud is not None:
                if p.ichi_mode == "above" and cloud != "above":
                    blocked = f"close {cloud} the Ichimoku cloud"
                    side = None
                elif p.ichi_mode == "below" and cloud != "below":
                    blocked = f"close {cloud} the Ichimoku cloud"
                    side = None
                elif p.ichi_mode == "confirm":
                    if side == "long" and cloud != "above":
                        blocked = f"close {cloud} the Ichimoku cloud against the long"
                        side = None
                    elif side == "short" and cloud != "below":
                        blocked = f"close {cloud} the Ichimoku cloud against the short"
                        side = None
        if side is not None and p.oil_mode != "off":
            regime = dxy_regime(macro.get("OIL"), last.t, p.oil_days)
            if regime is not None:
                scope, want = p.oil_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"WTI oil {regime} its SMA({p.oil_days})"
                    side = None
        if side is not None and p.carry_mode != "off":
            regime = dxy_regime(macro.get("CARRY"), last.t, p.carry_days)
            if regime is not None:
                scope, want = p.carry_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"AUD/JPY {regime} its SMA({p.carry_days})"
                    side = None
        if side is not None and p.vix_term_mode != "off":
            vix = value_at(macro.get("VIX"), last.t)
            vix3m = value_at(macro.get("VIX3M"), last.t)
            if vix is not None and vix3m is not None and vix3m > 0:
                ratio = vix / vix3m
                if p.vix_term_mode == "above" and ratio <= p.vix_term_min:
                    blocked = f"VIX/VIX3M ratio {ratio:.2f} below {p.vix_term_min:g}"
                    side = None
                elif p.vix_term_mode == "below" and ratio >= p.vix_term_min:
                    blocked = f"VIX/VIX3M ratio {ratio:.2f} above {p.vix_term_min:g}"
                    side = None
        if side is not None and p.halving_mode != "off":
            days = days_since_halving(last.t)
            if p.halving_mode == "above" and days < p.halving_days:
                blocked = f"days since the halving {days} below {p.halving_days}"
                side = None
            elif p.halving_mode == "below" and days > p.halving_days:
                blocked = f"days since the halving {days} above {p.halving_days}"
                side = None
        if side is not None and p.psar_mode != "off":
            trend = parabolic_sar(bars, p.psar_step, p.psar_max)
            if trend is not None:
                if p.psar_mode == "above" and trend != "up":
                    blocked = f"Parabolic SAR {trend} against the long"
                    side = None
                elif p.psar_mode == "below" and trend != "down":
                    blocked = f"Parabolic SAR {trend} against the short"
                    side = None
                elif p.psar_mode == "confirm":
                    if side == "long" and trend != "up":
                        blocked = f"Parabolic SAR {trend} against the long"
                        side = None
                    elif side == "short" and trend != "down":
                        blocked = f"Parabolic SAR {trend} against the short"
                        side = None
        if side is not None and p.keltner_mode != "off":
            kpct = keltner_percent(bars, p.keltner_bars, p.keltner_mult)
            if kpct is not None:
                if p.keltner_mode == "above" and kpct < p.keltner_min:
                    blocked = f"Keltner % {kpct:.2f} below {p.keltner_min:g}"
                    side = None
                elif p.keltner_mode == "below" and kpct > p.keltner_max:
                    blocked = f"Keltner % {kpct:.2f} above {p.keltner_max:g}"
                    side = None
                elif p.keltner_mode == "confirm":
                    if side == "long" and kpct < 0.5:
                        blocked = f"Keltner % {kpct:.2f} below 0.5 against the long"
                        side = None
                    elif side == "short" and kpct > 0.5:
                        blocked = f"Keltner % {kpct:.2f} above 0.5 against the short"
                        side = None
        if side is not None and p.willr_mode != "off":
            wr = williams_r(bars, p.willr_bars)
            if wr is not None:
                if p.willr_mode == "above" and wr < p.willr_min:
                    blocked = f"Williams %R {wr:.0f} below {p.willr_min:g}"
                    side = None
                elif p.willr_mode == "below" and wr > p.willr_max:
                    blocked = f"Williams %R {wr:.0f} above {p.willr_max:g}"
                    side = None
                elif p.willr_mode == "confirm":
                    if side == "long" and wr < -50.0:
                        blocked = f"Williams %R {wr:.0f} below -50 against the long"
                        side = None
                    elif side == "short" and wr > -50.0:
                        blocked = f"Williams %R {wr:.0f} above -50 against the short"
                        side = None
        if side is not None and p.roc_mode != "off":
            roc = rate_of_change(bars, p.roc_bars)
            if roc is not None:
                if p.roc_mode == "above" and roc < p.roc_min:
                    blocked = f"rate of change {roc:.2f}% below {p.roc_min:g}%"
                    side = None
                elif p.roc_mode == "below" and roc > p.roc_max:
                    blocked = f"rate of change {roc:.2f}% above {p.roc_max:g}%"
                    side = None
                elif p.roc_mode == "confirm":
                    if side == "long" and roc <= 0:
                        blocked = f"rate of change {roc:.2f}% below 0 against the long"
                        side = None
                    elif side == "short" and roc >= 0:
                        blocked = f"rate of change {roc:.2f}% above 0 against the short"
                        side = None
        if side is not None and p.aroon_mode != "off":
            osc = aroon_oscillator(bars, p.aroon_bars)
            if osc is not None:
                if p.aroon_mode == "above" and osc < p.aroon_min:
                    blocked = f"Aroon oscillator {osc:.0f} below {p.aroon_min:g}"
                    side = None
                elif p.aroon_mode == "below" and osc > p.aroon_min:
                    blocked = f"Aroon oscillator {osc:.0f} above {p.aroon_min:g}"
                    side = None
                elif p.aroon_mode == "confirm":
                    if side == "long" and osc <= 0:
                        blocked = f"Aroon oscillator {osc:.0f} below 0 against the long"
                        side = None
                    elif side == "short" and osc >= 0:
                        blocked = f"Aroon oscillator {osc:.0f} above 0 against the short"
                        side = None
        if side is not None and p.cmf_mode != "off":
            cmf = chaikin_money_flow(bars, p.cmf_bars)
            if cmf is not None:
                if p.cmf_mode == "above" and cmf < p.cmf_min:
                    blocked = f"Chaikin Money Flow {cmf:.3f} below {p.cmf_min:g}"
                    side = None
                elif p.cmf_mode == "below" and cmf > p.cmf_max:
                    blocked = f"Chaikin Money Flow {cmf:.3f} above {p.cmf_max:g}"
                    side = None
                elif p.cmf_mode == "confirm":
                    if side == "long" and cmf <= 0:
                        blocked = f"Chaikin Money Flow {cmf:.3f} below 0 against the long"
                        side = None
                    elif side == "short" and cmf >= 0:
                        blocked = f"Chaikin Money Flow {cmf:.3f} above 0 against the short"
                        side = None
        if side is not None and p.ao_mode != "off":
            ao = awesome_oscillator(bars, p.ao_fast, p.ao_slow)
            if ao is not None:
                if p.ao_mode == "above" and ao <= 0:
                    blocked = f"Awesome Oscillator {ao:.2f} below 0"
                    side = None
                elif p.ao_mode == "below" and ao >= 0:
                    blocked = f"Awesome Oscillator {ao:.2f} above 0"
                    side = None
                elif p.ao_mode == "confirm":
                    if side == "long" and ao <= 0:
                        blocked = f"Awesome Oscillator {ao:.2f} below 0 against the long"
                        side = None
                    elif side == "short" and ao >= 0:
                        blocked = f"Awesome Oscillator {ao:.2f} above 0 against the short"
                        side = None
        if side is not None and p.parkinson_mode != "off":
            vol = parkinson_volatility(bars, p.parkinson_bars)
            if vol is not None:
                if p.parkinson_mode == "above" and vol < p.parkinson_min:
                    blocked = f"Parkinson volatility {vol:.2f}% below {p.parkinson_min:g}%"
                    side = None
                elif p.parkinson_mode == "below" and vol > p.parkinson_max:
                    blocked = f"Parkinson volatility {vol:.2f}% above {p.parkinson_max:g}%"
                    side = None
        if side is not None and p.move_mode != "off":
            regime = dxy_regime(macro.get("MOVE"), last.t, p.move_days)
            if regime is not None:
                scope, want = p.move_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"MOVE index {regime} its SMA({p.move_days})"
                    side = None
        if side is not None and p.skew_mode != "off":
            regime = dxy_regime(macro.get("SKEW"), last.t, p.skew_days)
            if regime is not None:
                scope, want = p.skew_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"SKEW index {regime} its SMA({p.skew_days})"
                    side = None
        if side is not None and p.rut_mode != "off":
            regime = dxy_regime(macro.get("RUT"), last.t, p.rut_days)
            if regime is not None:
                scope, want = p.rut_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Russell 2000 {regime} its SMA({p.rut_days})"
                    side = None
        if side is not None and p.arkk_mode != "off":
            regime = dxy_regime(macro.get("ARKK"), last.t, p.arkk_days)
            if regime is not None:
                scope, want = p.arkk_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"ARKK {regime} its SMA({p.arkk_days})"
                    side = None
        if side is not None and p.vortex_mode != "off":
            osc = vortex(bars, p.vortex_bars)
            if osc is not None:
                if p.vortex_mode == "above" and osc < p.vortex_min:
                    blocked = f"Vortex oscillator {osc:.2f} below {p.vortex_min:g}"
                    side = None
                elif p.vortex_mode == "below" and osc > p.vortex_min:
                    blocked = f"Vortex oscillator {osc:.2f} above {p.vortex_min:g}"
                    side = None
                elif p.vortex_mode == "confirm":
                    if side == "long" and osc <= 0:
                        blocked = f"Vortex oscillator {osc:.2f} below 0 against the long"
                        side = None
                    elif side == "short" and osc >= 0:
                        blocked = f"Vortex oscillator {osc:.2f} above 0 against the short"
                        side = None
        if side is not None and p.trix_mode != "off":
            value = trix(bars, p.trix_bars)
            if value is not None:
                if p.trix_mode == "above" and value < p.trix_min:
                    blocked = f"TRIX {value:.3f}% below {p.trix_min:g}%"
                    side = None
                elif p.trix_mode == "below" and value > p.trix_min:
                    blocked = f"TRIX {value:.3f}% above {p.trix_min:g}%"
                    side = None
                elif p.trix_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"TRIX {value:.3f}% below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"TRIX {value:.3f}% above 0 against the short"
                        side = None
        if side is not None and p.klinger_mode != "off":
            klinger = klinger_volume_oscillator(bars, p.klinger_fast, p.klinger_slow, p.klinger_signal)
            if klinger is not None:
                kvo, signal_line = klinger
                if p.klinger_mode == "above" and kvo < p.klinger_min:
                    blocked = f"Klinger oscillator {kvo:.1f} below {p.klinger_min:g}"
                    side = None
                elif p.klinger_mode == "below" and kvo > p.klinger_min:
                    blocked = f"Klinger oscillator {kvo:.1f} above {p.klinger_min:g}"
                    side = None
                elif p.klinger_mode == "confirm":
                    if side == "long" and kvo <= signal_line:
                        blocked = f"Klinger oscillator {kvo:.1f} below its signal {signal_line:.1f} against the long"
                        side = None
                    elif side == "short" and kvo >= signal_line:
                        blocked = f"Klinger oscillator {kvo:.1f} above its signal {signal_line:.1f} against the short"
                        side = None
        if side is not None and p.force_mode != "off":
            force = elder_force_index(bars, p.force_bars)
            if force is not None:
                if p.force_mode == "above" and force < p.force_min:
                    blocked = f"Elder Force Index {force:.0f} below {p.force_min:g}"
                    side = None
                elif p.force_mode == "below" and force > p.force_min:
                    blocked = f"Elder Force Index {force:.0f} above {p.force_min:g}"
                    side = None
                elif p.force_mode == "confirm":
                    if side == "long" and force <= 0:
                        blocked = f"Elder Force Index {force:.0f} below 0 against the long"
                        side = None
                    elif side == "short" and force >= 0:
                        blocked = f"Elder Force Index {force:.0f} above 0 against the short"
                        side = None
        if side is not None and p.eom_mode != "off":
            eom = ease_of_movement(bars, p.eom_bars)
            if eom is not None:
                if p.eom_mode == "above" and eom < p.eom_min:
                    blocked = f"Ease of Movement {eom:.3f} below {p.eom_min:g}"
                    side = None
                elif p.eom_mode == "below" and eom > p.eom_min:
                    blocked = f"Ease of Movement {eom:.3f} above {p.eom_min:g}"
                    side = None
                elif p.eom_mode == "confirm":
                    if side == "long" and eom <= 0:
                        blocked = f"Ease of Movement {eom:.3f} below 0 against the long"
                        side = None
                    elif side == "short" and eom >= 0:
                        blocked = f"Ease of Movement {eom:.3f} above 0 against the short"
                        side = None
        if side is not None and p.chandelier_mode != "off":
            direction = chandelier_direction(bars, p.chandelier_bars, p.chandelier_mult)
            if direction is not None:
                if p.chandelier_mode == "above" and direction != "up":
                    blocked = f"Chandelier exit {direction}"
                    side = None
                elif p.chandelier_mode == "below" and direction != "down":
                    blocked = f"Chandelier exit {direction}"
                    side = None
                elif p.chandelier_mode == "confirm":
                    if side == "long" and direction != "up":
                        blocked = f"Chandelier exit {direction} against the long"
                        side = None
                    elif side == "short" and direction != "down":
                        blocked = f"Chandelier exit {direction} against the short"
                        side = None
        if side is not None and p.er_mode != "off":
            ratio = efficiency_ratio(bars, p.er_bars)
            if ratio is not None:
                if p.er_mode == "above" and ratio < p.er_min:
                    blocked = f"Efficiency ratio {ratio:.2f} below {p.er_min:g}"
                    side = None
                elif p.er_mode == "below" and ratio > p.er_max:
                    blocked = f"Efficiency ratio {ratio:.2f} above {p.er_max:g}"
                    side = None
        if side is not None and p.ulcer_mode != "off":
            ulcer = ulcer_index(bars, p.ulcer_bars)
            if ulcer is not None:
                if p.ulcer_mode == "above" and ulcer < p.ulcer_min:
                    blocked = f"Ulcer index {ulcer:.2f} below {p.ulcer_min:g}"
                    side = None
                elif p.ulcer_mode == "below" and ulcer > p.ulcer_max:
                    blocked = f"Ulcer index {ulcer:.2f} above {p.ulcer_max:g}"
                    side = None
        if side is not None and p.eem_mode != "off":
            regime = dxy_regime(macro.get("EEM"), last.t, p.eem_days)
            if regime is not None:
                scope, want = p.eem_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"EEM {regime} its SMA({p.eem_days})"
                    side = None
        if side is not None and p.wgmi_mode != "off":
            regime = dxy_regime(macro.get("WGMI"), last.t, p.wgmi_days)
            if regime is not None:
                scope, want = p.wgmi_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"WGMI {regime} its SMA({p.wgmi_days})"
                    side = None
        if side is not None and p.vix9d_mode != "off":
            vix = value_at(macro.get("VIX"), last.t)
            vix9d = value_at(macro.get("VIX9D"), last.t)
            if vix is not None and vix9d is not None and vix > 0:
                ratio = vix9d / vix
                if p.vix9d_mode == "above" and ratio <= p.vix9d_min:
                    blocked = f"VIX9D/VIX ratio {ratio:.2f} below {p.vix9d_min:g}"
                    side = None
                elif p.vix9d_mode == "below" and ratio >= p.vix9d_min:
                    blocked = f"VIX9D/VIX ratio {ratio:.2f} above {p.vix9d_min:g}"
                    side = None
        if side is not None and p.vvix_mode != "off":
            regime = dxy_regime(macro.get("VVIX"), last.t, p.vvix_days)
            if regime is not None:
                scope, want = p.vvix_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"VVIX {regime} its SMA({p.vvix_days})"
                    side = None
        if side is not None and p.ttm_mode != "off":
            state = ttm_squeeze(bars, p.ttm_bars, p.ttm_k, p.ttm_bars, p.ttm_kc_mult)
            if state is not None:
                if p.ttm_mode == "on" and state != "on":
                    blocked = "TTM squeeze off"
                    side = None
                elif p.ttm_mode == "off_only" and state != "off":
                    blocked = "TTM squeeze on"
                    side = None
        if side is not None and p.chaikin_mode != "off":
            value = chaikin_oscillator(bars, p.chaikin_fast, p.chaikin_slow)
            if value is not None:
                if p.chaikin_mode == "above" and value < p.chaikin_min:
                    blocked = f"Chaikin oscillator {value:.1f} below {p.chaikin_min:g}"
                    side = None
                elif p.chaikin_mode == "below" and value > p.chaikin_min:
                    blocked = f"Chaikin oscillator {value:.1f} above {p.chaikin_min:g}"
                    side = None
                elif p.chaikin_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Chaikin oscillator {value:.1f} below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Chaikin oscillator {value:.1f} above 0 against the short"
                        side = None
        if side is not None and p.dpo_mode != "off":
            value = dpo(bars, p.dpo_bars)
            if value is not None:
                if p.dpo_mode == "above" and value < p.dpo_min:
                    blocked = f"Detrended price oscillator {value:.2f}% below {p.dpo_min:g}%"
                    side = None
                elif p.dpo_mode == "below" and value > p.dpo_min:
                    blocked = f"Detrended price oscillator {value:.2f}% above {p.dpo_min:g}%"
                    side = None
                elif p.dpo_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Detrended price oscillator {value:.2f}% below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Detrended price oscillator {value:.2f}% above 0 against the short"
                        side = None
        if side is not None and p.kst_mode != "off":
            values = kst(bars, p.kst_signal)
            if values is not None:
                kst_line, signal_line = values
                if p.kst_mode == "above" and kst_line < p.kst_min:
                    blocked = f"Know Sure Thing {kst_line:.1f} below {p.kst_min:g}"
                    side = None
                elif p.kst_mode == "below" and kst_line > p.kst_min:
                    blocked = f"Know Sure Thing {kst_line:.1f} above {p.kst_min:g}"
                    side = None
                elif p.kst_mode == "confirm":
                    if side == "long" and kst_line <= signal_line:
                        blocked = f"Know Sure Thing {kst_line:.1f} below its signal {signal_line:.1f} against the long"
                        side = None
                    elif side == "short" and kst_line >= signal_line:
                        blocked = f"Know Sure Thing {kst_line:.1f} above its signal {signal_line:.1f} against the short"
                        side = None
        if side is not None and p.mass_mode != "off":
            value = mass_index(bars, 9, p.mass_bars)
            if value is not None:
                if p.mass_mode == "above" and value < p.mass_min:
                    blocked = f"Mass index {value:.1f} below {p.mass_min:g}"
                    side = None
                elif p.mass_mode == "below" and value > p.mass_max:
                    blocked = f"Mass index {value:.1f} above {p.mass_max:g}"
                    side = None
        if side is not None and p.bop_mode != "off":
            value = balance_of_power(bars, p.bop_bars)
            if value is not None:
                if p.bop_mode == "above" and value < p.bop_min:
                    blocked = f"Balance of Power {value:.3f} below {p.bop_min:g}"
                    side = None
                elif p.bop_mode == "below" and value > p.bop_min:
                    blocked = f"Balance of Power {value:.3f} above {p.bop_min:g}"
                    side = None
                elif p.bop_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Balance of Power {value:.3f} below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Balance of Power {value:.3f} above 0 against the short"
                        side = None
        if side is not None and p.fisher_mode != "off":
            value = fisher_transform(bars, p.fisher_bars)
            if value is not None:
                if p.fisher_mode == "above" and value < p.fisher_min:
                    blocked = f"Fisher transform {value:.2f} below {p.fisher_min:g}"
                    side = None
                elif p.fisher_mode == "below" and value > p.fisher_min:
                    blocked = f"Fisher transform {value:.2f} above {p.fisher_min:g}"
                    side = None
                elif p.fisher_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Fisher transform {value:.2f} below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Fisher transform {value:.2f} above 0 against the short"
                        side = None
        if side is not None and p.pvt_mode != "off":
            value = price_volume_trend(bars, p.pvt_bars)
            if value is not None:
                if p.pvt_mode == "above" and value < p.pvt_min:
                    blocked = f"Price Volume Trend {value:.2f}% below {p.pvt_min:g}%"
                    side = None
                elif p.pvt_mode == "below" and value > p.pvt_min:
                    blocked = f"Price Volume Trend {value:.2f}% above {p.pvt_min:g}%"
                    side = None
                elif p.pvt_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Price Volume Trend {value:.2f}% below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Price Volume Trend {value:.2f}% above 0 against the short"
                        side = None
        if side is not None and p.realized_skew_mode != "off":
            value = realized_skewness(bars, p.realized_skew_bars)
            if value is not None:
                if p.realized_skew_mode == "above" and value < p.realized_skew_min:
                    blocked = f"Realized skew {value:.2f} below {p.realized_skew_min:g}"
                    side = None
                elif p.realized_skew_mode == "below" and value > p.realized_skew_min:
                    blocked = f"Realized skew {value:.2f} above {p.realized_skew_min:g}"
                    side = None
        if side is not None and p.vrp_mode != "off":
            dvol = value_at(macro.get("DVOL"), last.t)
            realized = realized_volatility_pct(bars, p.vrp_days)
            if dvol is not None and realized is not None:
                vrp = dvol - realized
                if p.vrp_mode == "above" and vrp < p.vrp_min:
                    blocked = f"Variance risk premium {vrp:.1f} below {p.vrp_min:g}"
                    side = None
                elif p.vrp_mode == "below" and vrp > p.vrp_min:
                    blocked = f"Variance risk premium {vrp:.1f} above {p.vrp_min:g}"
                    side = None
        if side is not None and p.tlt_mode != "off":
            regime = dxy_regime(macro.get("TLT"), last.t, p.tlt_days)
            if regime is not None:
                scope, want = p.tlt_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"TLT {regime} its SMA({p.tlt_days})"
                    side = None
        if side is not None and p.autocorr_mode != "off":
            value = return_autocorrelation(bars, p.autocorr_bars)
            if value is not None:
                if p.autocorr_mode == "above" and value < p.autocorr_min:
                    blocked = f"Return autocorrelation {value:.2f} below {p.autocorr_min:g}"
                    side = None
                elif p.autocorr_mode == "below" and value > p.autocorr_min:
                    blocked = f"Return autocorrelation {value:.2f} above {p.autocorr_min:g}"
                    side = None
        if side is not None and p.hurst_mode != "off":
            value = hurst_exponent(closes, p.hurst_bars)
            if value is not None:
                if p.hurst_mode == "above" and value < p.hurst_min:
                    blocked = f"Hurst exponent {value:.2f} below {p.hurst_min:g}"
                    side = None
                elif p.hurst_mode == "below" and value > p.hurst_max:
                    blocked = f"Hurst exponent {value:.2f} above {p.hurst_max:g}"
                    side = None
                elif p.hurst_mode == "confirm" and value < p.hurst_min:
                    blocked = f"Hurst exponent {value:.2f} below {p.hurst_min:g} (not persistent)"
                    side = None
        if side is not None and p.entropy_mode != "off":
            value = shannon_entropy(closes, p.entropy_bars, 8)
            if value is not None:
                if p.entropy_mode == "above" and value < p.entropy_min:
                    blocked = f"Return entropy {value:.2f} below {p.entropy_min:g}"
                    side = None
                elif p.entropy_mode == "below" and value > p.entropy_max:
                    blocked = f"Return entropy {value:.2f} above {p.entropy_max:g}"
                    side = None
                elif p.entropy_mode == "confirm" and value > p.entropy_max:
                    blocked = f"Return entropy {value:.2f} above {p.entropy_max:g} (noisy tape)"
                    side = None
        if side is not None and p.gk_mode != "off":
            value = garman_klass_volatility(bars, p.gk_bars)
            if value is not None:
                if p.gk_mode == "above" and value < p.gk_min:
                    blocked = f"Garman-Klass volatility {value:.2f}% below {p.gk_min:g}%"
                    side = None
                elif p.gk_mode == "below" and value > p.gk_max:
                    blocked = f"Garman-Klass volatility {value:.2f}% above {p.gk_max:g}%"
                    side = None
        if side is not None and p.rvi_mode != "off":
            values = relative_vigor_index(bars, p.rvi_bars)
            if values is not None:
                rvi_line, signal_line = values
                if p.rvi_mode == "above" and rvi_line < p.rvi_min:
                    blocked = f"Relative Vigor Index {rvi_line:.3f} below {p.rvi_min:g}"
                    side = None
                elif p.rvi_mode == "below" and rvi_line > p.rvi_min:
                    blocked = f"Relative Vigor Index {rvi_line:.3f} above {p.rvi_min:g}"
                    side = None
                elif p.rvi_mode == "confirm":
                    if side == "long" and rvi_line <= signal_line:
                        blocked = f"Relative Vigor Index {rvi_line:.3f} below its signal {signal_line:.3f} against the long"
                        side = None
                    elif side == "short" and rvi_line >= signal_line:
                        blocked = f"Relative Vigor Index {rvi_line:.3f} above its signal {signal_line:.3f} against the short"
                        side = None
        if side is not None and p.cog_mode != "off":
            values = center_of_gravity(closes, p.cog_bars)
            if values is not None:
                cog_line, signal_line = values
                if p.cog_mode == "above" and cog_line < p.cog_min:
                    blocked = f"Center of Gravity {cog_line:.2f} below {p.cog_min:g}"
                    side = None
                elif p.cog_mode == "below" and cog_line > p.cog_max:
                    blocked = f"Center of Gravity {cog_line:.2f} above {p.cog_max:g}"
                    side = None
                elif p.cog_mode == "confirm":
                    if side == "long" and cog_line <= signal_line:
                        blocked = f"Center of Gravity {cog_line:.2f} below its signal {signal_line:.2f} against the long"
                        side = None
                    elif side == "short" and cog_line >= signal_line:
                        blocked = f"Center of Gravity {cog_line:.2f} above its signal {signal_line:.2f} against the short"
                        side = None
        if side is not None and p.stochrsi_mode != "off":
            values = stochastic_rsi(closes, p.stochrsi_bars, 3)
            if values is not None:
                k_line, d_line = values
                if p.stochrsi_mode == "above" and k_line < p.stochrsi_min:
                    blocked = f"Stochastic RSI {k_line:.1f} below {p.stochrsi_min:g}"
                    side = None
                elif p.stochrsi_mode == "below" and k_line > p.stochrsi_max:
                    blocked = f"Stochastic RSI {k_line:.1f} above {p.stochrsi_max:g}"
                    side = None
                elif p.stochrsi_mode == "confirm":
                    if side == "long" and k_line <= d_line:
                        blocked = f"Stochastic RSI {k_line:.1f} below its signal {d_line:.1f} against the long"
                        side = None
                    elif side == "short" and k_line >= d_line:
                        blocked = f"Stochastic RSI {k_line:.1f} above its signal {d_line:.1f} against the short"
                        side = None
        if side is not None and p.zscore_mode != "off":
            value = zscore(closes, p.zscore_bars)
            if value is not None:
                if p.zscore_mode == "above" and value < p.zscore_min:
                    blocked = f"Z-score {value:.2f} below {p.zscore_min:g}"
                    side = None
                elif p.zscore_mode == "below" and value > p.zscore_max:
                    blocked = f"Z-score {value:.2f} above {p.zscore_max:g}"
                    side = None
                elif p.zscore_mode == "confirm":
                    if side == "long" and value <= 0:
                        blocked = f"Z-score {value:.2f} below 0 against the long"
                        side = None
                    elif side == "short" and value >= 0:
                        blocked = f"Z-score {value:.2f} above 0 against the short"
                        side = None
        if side is not None and p.hyg_mode != "off":
            regime = dxy_regime(macro.get("HYG"), last.t, p.hyg_days)
            if regime is not None:
                scope, want = p.hyg_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"HYG {regime} its SMA({p.hyg_days})"
                    side = None
        if side is not None and p.slv_mode != "off":
            regime = dxy_regime(macro.get("SLV"), last.t, p.slv_days)
            if regime is not None:
                scope, want = p.slv_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"SLV {regime} its SMA({p.slv_days})"
                    side = None
        if side is not None and p.smh_mode != "off":
            regime = dxy_regime(macro.get("SMH"), last.t, p.smh_days)
            if regime is not None:
                scope, want = p.smh_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"SMH {regime} its SMA({p.smh_days})"
                    side = None
        if side is not None and p.usdjpy_mode != "off":
            regime = dxy_regime(macro.get("USDJPY"), last.t, p.usdjpy_days)
            if regime is not None:
                scope, want = p.usdjpy_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"USDJPY {regime} its SMA({p.usdjpy_days})"
                    side = None
        if side is not None and p.vxn_mode != "off":
            vix = value_at(macro.get("VIX"), last.t)
            vxn = value_at(macro.get("VXN"), last.t)
            if vix is not None and vxn is not None and vix > 0:
                ratio = vxn / vix
                if p.vxn_mode == "above" and ratio <= p.vxn_min:
                    blocked = f"VXN/VIX ratio {ratio:.2f} below {p.vxn_min:g}"
                    side = None
                elif p.vxn_mode == "below" and ratio >= p.vxn_min:
                    blocked = f"VXN/VIX ratio {ratio:.2f} above {p.vxn_min:g}"
                    side = None
        if side is not None and p.elder_ray_mode != "off":
            values = elder_ray(bars, p.elder_ray_bars)
            if values is not None:
                bull, bear = values
                if p.elder_ray_mode == "above" and bull < p.elder_ray_min:
                    blocked = f"Elder Ray bull power {bull:.2f} below {p.elder_ray_min:g}"
                    side = None
                elif p.elder_ray_mode == "below" and bull > p.elder_ray_min:
                    blocked = f"Elder Ray bull power {bull:.2f} above {p.elder_ray_min:g}"
                    side = None
                elif p.elder_ray_mode == "confirm":
                    if side == "long" and (bull <= 0 or bear <= 0):
                        blocked = f"Elder Ray bull {bull:.2f} / bear {bear:.2f} against the long"
                        side = None
                    elif side == "short" and (bull >= 0 or bear >= 0):
                        blocked = f"Elder Ray bull {bull:.2f} / bear {bear:.2f} against the short"
                        side = None
        if side is not None and p.tsi_mode != "off":
            values = true_strength_index(bars, p.tsi_long, p.tsi_short, p.tsi_signal)
            if values is not None:
                tsi_line, signal_line = values
                if p.tsi_mode == "above" and tsi_line < p.tsi_min:
                    blocked = f"True Strength Index {tsi_line:.1f} below {p.tsi_min:g}"
                    side = None
                elif p.tsi_mode == "below" and tsi_line > p.tsi_min:
                    blocked = f"True Strength Index {tsi_line:.1f} above {p.tsi_min:g}"
                    side = None
                elif p.tsi_mode == "confirm":
                    if side == "long" and tsi_line <= signal_line:
                        blocked = f"True Strength Index {tsi_line:.1f} below its signal {signal_line:.1f} against the long"
                        side = None
                    elif side == "short" and tsi_line >= signal_line:
                        blocked = f"True Strength Index {tsi_line:.1f} above its signal {signal_line:.1f} against the short"
                        side = None
        if side is not None and p.stc_mode != "off":
            value = schaff_trend_cycle(bars, p.stc_fast, p.stc_slow, p.stc_cycle)
            if value is not None:
                if p.stc_mode == "above" and value < p.stc_low:
                    blocked = f"Schaff Trend Cycle {value:.1f} below {p.stc_low:g}"
                    side = None
                elif p.stc_mode == "below" and value > p.stc_high:
                    blocked = f"Schaff Trend Cycle {value:.1f} above {p.stc_high:g}"
                    side = None
                elif p.stc_mode == "confirm":
                    if side == "long" and value <= p.stc_low:
                        blocked = f"Schaff Trend Cycle {value:.1f} below {p.stc_low:g} against the long"
                        side = None
                    elif side == "short" and value >= p.stc_high:
                        blocked = f"Schaff Trend Cycle {value:.1f} above {p.stc_high:g} against the short"
                        side = None
        if side is not None and p.connors_mode != "off":
            value = connors_rsi(bars, p.connors_rsi_bars, p.connors_streak_bars, p.connors_rank_bars)
            if value is not None:
                if p.connors_mode == "above" and value < p.connors_min:
                    blocked = f"Connors RSI {value:.1f} below {p.connors_min:g}"
                    side = None
                elif p.connors_mode == "below" and value > p.connors_max:
                    blocked = f"Connors RSI {value:.1f} above {p.connors_max:g}"
                    side = None
        if side is not None and p.uo_mode != "off":
            value = ultimate_oscillator(bars, p.uo_short, p.uo_mid, p.uo_long)
            if value is not None:
                if p.uo_mode == "above" and value < p.uo_min:
                    blocked = f"Ultimate Oscillator {value:.1f} below {p.uo_min:g}"
                    side = None
                elif p.uo_mode == "below" and value > p.uo_min:
                    blocked = f"Ultimate Oscillator {value:.1f} above {p.uo_min:g}"
                    side = None
                elif p.uo_mode == "confirm":
                    if side == "long" and value <= p.uo_min:
                        blocked = f"Ultimate Oscillator {value:.1f} below {p.uo_min:g} against the long"
                        side = None
                    elif side == "short" and value >= p.uo_min:
                        blocked = f"Ultimate Oscillator {value:.1f} above {p.uo_min:g} against the short"
                        side = None
        if side is not None and p.kama_mode != "off":
            value = kama_slope(bars, p.kama_bars, p.kama_fast, p.kama_slow)
            if value is not None:
                if p.kama_mode == "above" and value < p.kama_min:
                    blocked = f"KAMA slope {value:.3f}% below {p.kama_min:g}%"
                    side = None
                elif p.kama_mode == "below" and value > p.kama_min:
                    blocked = f"KAMA slope {value:.3f}% above {p.kama_min:g}%"
                    side = None
        if side is not None and p.dbc_mode != "off":
            regime = dxy_regime(macro.get("DBC"), last.t, p.dbc_days)
            if regime is not None:
                scope, want = p.dbc_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"DBC {regime} its SMA({p.dbc_days})"
                    side = None
        if side is not None and p.xle_mode != "off":
            regime = dxy_regime(macro.get("XLE"), last.t, p.xle_days)
            if regime is not None:
                scope, want = p.xle_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLE {regime} its SMA({p.xle_days})"
                    side = None
        if side is not None and p.fxi_mode != "off":
            regime = dxy_regime(macro.get("FXI"), last.t, p.fxi_days)
            if regime is not None:
                scope, want = p.fxi_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"FXI {regime} its SMA({p.fxi_days})"
                    side = None
        if side is not None and p.audjpy_mode != "off":
            regime = dxy_regime(macro.get("AUDJPY"), last.t, p.audjpy_days)
            if regime is not None:
                scope, want = p.audjpy_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"AUDJPY {regime} its SMA({p.audjpy_days})"
                    side = None
        if side is not None and p.jnk_mode != "off":
            regime = dxy_regime(macro.get("JNK"), last.t, p.jnk_days)
            if regime is not None:
                scope, want = p.jnk_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"JNK {regime} its SMA({p.jnk_days})"
                    side = None
        if side is not None and p.xlu_mode != "off":
            regime = dxy_regime(macro.get("XLU"), last.t, p.xlu_days)
            if regime is not None:
                scope, want = p.xlu_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLU {regime} its SMA({p.xlu_days})"
                    side = None
        if side is not None and p.twiggs_mode != "off":
            value = twiggs_money_flow(bars, p.twiggs_bars)
            if value is not None:
                if p.twiggs_mode == "above" and value < p.twiggs_min:
                    blocked = f"Twiggs Money Flow {value:.1f} below {p.twiggs_min:g}"
                    side = None
                elif p.twiggs_mode == "below" and value > p.twiggs_min:
                    blocked = f"Twiggs Money Flow {value:.1f} above {p.twiggs_min:g}"
                    side = None
                elif p.twiggs_mode == "confirm":
                    if side == "long" and value <= p.twiggs_min:
                        blocked = f"Twiggs Money Flow {value:.1f} below {p.twiggs_min:g} against the long"
                        side = None
                    elif side == "short" and value >= p.twiggs_min:
                        blocked = f"Twiggs Money Flow {value:.1f} above {p.twiggs_min:g} against the short"
                        side = None
        if side is not None and p.bbw_mode != "off":
            value = bollinger_bandwidth(closes, p.bbw_bars, p.bbw_k)
            if value is not None:
                if p.bbw_mode == "above" and value < p.bbw_min:
                    blocked = f"Bollinger bandwidth {value:.2f}% below {p.bbw_min:g}%"
                    side = None
                elif p.bbw_mode == "below" and value > p.bbw_max:
                    blocked = f"Bollinger bandwidth {value:.2f}% above {p.bbw_max:g}%"
                    side = None
        if side is not None and p.donch_mode != "off":
            value = donchian_width(bars, p.donch_bars)
            if value is not None:
                if p.donch_mode == "above" and value < p.donch_min:
                    blocked = f"Donchian width {value:.2f}% below {p.donch_min:g}%"
                    side = None
                elif p.donch_mode == "below" and value > p.donch_max:
                    blocked = f"Donchian width {value:.2f}% above {p.donch_max:g}%"
                    side = None
        if side is not None and p.cvol_mode != "off":
            value = chaikin_volatility(bars, p.cvol_bars, p.cvol_roc)
            if value is not None:
                if p.cvol_mode == "above" and value < p.cvol_min:
                    blocked = f"Chaikin volatility {value:.1f}% below {p.cvol_min:g}%"
                    side = None
                elif p.cvol_mode == "below" and value > p.cvol_max:
                    blocked = f"Chaikin volatility {value:.1f}% above {p.cvol_max:g}%"
                    side = None
        if side is not None and p.bwmfi_mode != "off":
            value = market_facilitation_index(bars, p.bwmfi_bars)
            if value is not None:
                if p.bwmfi_mode == "above" and value < p.bwmfi_min:
                    blocked = f"Market Facilitation Index {value:.4f} below {p.bwmfi_min:g}"
                    side = None
                elif p.bwmfi_mode == "below" and value > p.bwmfi_min:
                    blocked = f"Market Facilitation Index {value:.4f} above {p.bwmfi_min:g}"
                    side = None
        if side is not None and p.vhf_mode != "off":
            value = vertical_horizontal_filter(closes, p.vhf_bars)
            if value is not None:
                if p.vhf_mode == "above" and value < p.vhf_min:
                    blocked = f"Vertical Horizontal Filter {value:.2f} below {p.vhf_min:g}"
                    side = None
                elif p.vhf_mode == "below" and value > p.vhf_min:
                    blocked = f"Vertical Horizontal Filter {value:.2f} above {p.vhf_min:g}"
                    side = None
        if side is not None and p.mstr_mode != "off":
            regime = dxy_regime(macro.get("MSTR"), last.t, p.mstr_days)
            if regime is not None:
                scope, want = p.mstr_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"MSTR {regime} its SMA({p.mstr_days})"
                    side = None
        if side is not None and p.coin_mode != "off":
            regime = dxy_regime(macro.get("COIN"), last.t, p.coin_days)
            if regime is not None:
                scope, want = p.coin_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"COIN {regime} its SMA({p.coin_days})"
                    side = None
        if side is not None and p.iwm_mode != "off":
            regime = dxy_regime(macro.get("IWM"), last.t, p.iwm_days)
            if regime is not None:
                scope, want = p.iwm_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"IWM {regime} its SMA({p.iwm_days})"
                    side = None
        if side is not None and p.vgk_mode != "off":
            regime = dxy_regime(macro.get("VGK"), last.t, p.vgk_days)
            if regime is not None:
                scope, want = p.vgk_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"VGK {regime} its SMA({p.vgk_days})"
                    side = None
        if side is not None and p.ung_mode != "off":
            regime = dxy_regime(macro.get("UNG"), last.t, p.ung_days)
            if regime is not None:
                scope, want = p.ung_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"UNG {regime} its SMA({p.ung_days})"
                    side = None
        if side is not None and p.usdcad_mode != "off":
            regime = dxy_regime(macro.get("USDCAD"), last.t, p.usdcad_days)
            if regime is not None:
                scope, want = p.usdcad_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"USDCAD {regime} its SMA({p.usdcad_days})"
                    side = None
        if side is not None and p.coppock_mode != "off":
            value = coppock_curve(bars, p.coppock_long, p.coppock_short, p.coppock_wma)
            if value is not None:
                if p.coppock_mode == "above" and value < p.coppock_min:
                    blocked = f"Coppock curve {value:.2f} below {p.coppock_min:g}"
                    side = None
                elif p.coppock_mode == "below" and value > p.coppock_min:
                    blocked = f"Coppock curve {value:.2f} above {p.coppock_min:g}"
                    side = None
                elif p.coppock_mode == "confirm":
                    if side == "long" and value <= p.coppock_min:
                        blocked = f"Coppock curve {value:.2f} below {p.coppock_min:g} against the long"
                        side = None
                    elif side == "short" and value >= p.coppock_min:
                        blocked = f"Coppock curve {value:.2f} above {p.coppock_min:g} against the short"
                        side = None
        if side is not None and p.impulse_mode != "off":
            state = elder_impulse(bars)
            if state is not None:
                if side == "long" and state != "up":
                    blocked = f"Elder Impulse {state} against the long"
                    side = None
                elif side == "short" and state != "down":
                    blocked = f"Elder Impulse {state} against the short"
                    side = None
        if side is not None and p.adxr_mode != "off":
            value = adxr(bars, p.adxr_period)
            if value is not None:
                if p.adxr_mode == "above" and value < p.adxr_min:
                    blocked = f"ADX rating {value:.1f} below {p.adxr_min:g}"
                    side = None
                elif p.adxr_mode == "below" and value > p.adxr_min:
                    blocked = f"ADX rating {value:.1f} above {p.adxr_min:g}"
                    side = None
        if side is not None and p.t3_mode != "off":
            value = t3_slope(bars, p.t3_period)
            if value is not None:
                if p.t3_mode == "above" and value < p.t3_min:
                    blocked = f"T3 slope {value:.3f}% below {p.t3_min:g}%"
                    side = None
                elif p.t3_mode == "below" and value > p.t3_min:
                    blocked = f"T3 slope {value:.3f}% above {p.t3_min:g}%"
                    side = None
        if side is not None and p.linreg_mode != "off":
            values = linear_regression_r2(bars, p.linreg_bars)
            if values is not None:
                r2, _slope = values
                if p.linreg_mode == "above" and r2 < p.linreg_r2_min:
                    blocked = f"Linear regression R2 {r2:.2f} below {p.linreg_r2_min:g}"
                    side = None
        if side is not None and p.range_mode != "off":
            value = range_contraction(bars, p.range_bars)
            if value is not None:
                if p.range_mode == "below" and value > p.range_max:
                    blocked = f"Bar range {value:.2f} above the average cap {p.range_max:g}"
                    side = None
        if side is not None and p.xlf_mode != "off":
            regime = dxy_regime(macro.get("XLF"), last.t, p.xlf_days)
            if regime is not None:
                scope, want = p.xlf_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLF {regime} its SMA({p.xlf_days})"
                    side = None
        if side is not None and p.xlk_mode != "off":
            regime = dxy_regime(macro.get("XLK"), last.t, p.xlk_days)
            if regime is not None:
                scope, want = p.xlk_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLK {regime} its SMA({p.xlk_days})"
                    side = None
        if side is not None and p.lqd_mode != "off":
            regime = dxy_regime(macro.get("LQD"), last.t, p.lqd_days)
            if regime is not None:
                scope, want = p.lqd_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"LQD {regime} its SMA({p.lqd_days})"
                    side = None
        if side is not None and p.gvz_mode != "off":
            regime = dxy_regime(macro.get("GVZ"), last.t, p.gvz_days)
            if regime is not None:
                scope, want = p.gvz_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"GVZ {regime} its SMA({p.gvz_days})"
                    side = None
        if side is not None and p.ewj_mode != "off":
            regime = dxy_regime(macro.get("EWJ"), last.t, p.ewj_days)
            if regime is not None:
                scope, want = p.ewj_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"EWJ {regime} its SMA({p.ewj_days})"
                    side = None
        if side is not None and p.xlp_mode != "off":
            regime = dxy_regime(macro.get("XLP"), last.t, p.xlp_days)
            if regime is not None:
                scope, want = p.xlp_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLP {regime} its SMA({p.xlp_days})"
                    side = None
        if side is not None and p.hma_mode != "off":
            value = hma_slope(bars, p.hma_bars)
            if value is not None:
                if p.hma_mode == "above" and value < p.hma_min:
                    blocked = f"HMA slope {value:.3f}% below {p.hma_min:g}%"
                    side = None
                elif p.hma_mode == "below" and value > p.hma_min:
                    blocked = f"HMA slope {value:.3f}% above {p.hma_min:g}%"
                    side = None
        if side is not None and p.alma_mode != "off":
            value = alma_slope(bars, p.alma_bars, p.alma_offset, p.alma_sigma)
            if value is not None:
                if p.alma_mode == "above" and value < p.alma_min:
                    blocked = f"ALMA slope {value:.3f}% below {p.alma_min:g}%"
                    side = None
                elif p.alma_mode == "below" and value > p.alma_min:
                    blocked = f"ALMA slope {value:.3f}% above {p.alma_min:g}%"
                    side = None
        if side is not None and p.cmo_mode != "off":
            value = cmo(bars, p.cmo_bars)
            if value is not None:
                if p.cmo_mode == "above" and value < p.cmo_min:
                    blocked = f"CMO {value:.1f} below {p.cmo_min:g}"
                    side = None
                elif p.cmo_mode == "below" and value > p.cmo_min:
                    blocked = f"CMO {value:.1f} above {p.cmo_min:g}"
                    side = None
        if side is not None and p.yz_mode != "off":
            value = yang_zhang_ratio(bars, p.yz_short, p.yz_long)
            if value is not None:
                if p.yz_mode == "above" and value < p.yz_ratio:
                    blocked = f"Yang-Zhang vol ratio {value:.2f} below {p.yz_ratio:g}"
                    side = None
                elif p.yz_mode == "below" and value > p.yz_ratio:
                    blocked = f"Yang-Zhang vol ratio {value:.2f} above {p.yz_ratio:g}"
                    side = None
        if side is not None and p.variance_ratio_mode != "off":
            value = variance_ratio(bars, p.variance_ratio_bars, p.variance_ratio_step)
            if value is not None:
                if p.variance_ratio_mode == "above" and value < p.variance_ratio_min:
                    blocked = f"Variance ratio {value:.2f} below {p.variance_ratio_min:g}"
                    side = None
                elif p.variance_ratio_mode == "below" and value > p.variance_ratio_min:
                    blocked = f"Variance ratio {value:.2f} above {p.variance_ratio_min:g}"
                    side = None
        if side is not None and p.mcginley_mode != "off":
            value = mcginley_slope(bars, p.mcginley_bars)
            if value is not None:
                if p.mcginley_mode == "above" and value < p.mcginley_min:
                    blocked = f"McGinley slope {value:.3f}% below {p.mcginley_min:g}%"
                    side = None
                elif p.mcginley_mode == "below" and value > p.mcginley_min:
                    blocked = f"McGinley slope {value:.3f}% above {p.mcginley_min:g}%"
                    side = None
        if side is not None and p.cyclicals_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XLY"), macro.get("XLP")), last.t, p.cyclicals_days)
            if regime is not None:
                scope, want = p.cyclicals_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Cyclicals {regime} its SMA({p.cyclicals_days})"
                    side = None
        if side is not None and p.energy_health_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XLE"), macro.get("XLV")), last.t, p.energy_health_days)
            if regime is not None:
                scope, want = p.energy_health_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Energy/health {regime} its SMA({p.energy_health_days})"
                    side = None
        if side is not None and p.breakeven_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("TIP"), macro.get("TLT")), last.t, p.breakeven_days)
            if regime is not None:
                scope, want = p.breakeven_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Breakeven {regime} its SMA({p.breakeven_days})"
                    side = None
        if side is not None and p.gdx_mode != "off":
            regime = dxy_regime(macro.get("GDX"), last.t, p.gdx_days)
            if regime is not None:
                scope, want = p.gdx_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"GDX {regime} its SMA({p.gdx_days})"
                    side = None
        if side is not None and p.ewg_mode != "off":
            regime = dxy_regime(macro.get("EWG"), last.t, p.ewg_days)
            if regime is not None:
                scope, want = p.ewg_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"EWG {regime} its SMA({p.ewg_days})"
                    side = None

        if side is not None and p.ha_mode != "off":
            colour = heikin_ashi_trend(bars)
            if colour is not None:
                if side == "long" and colour != "up":
                    blocked = f"Heikin-Ashi candle {colour} against the long"
                    side = None
                elif side == "short" and colour != "down":
                    blocked = f"Heikin-Ashi candle {colour} against the short"
                    side = None
        if side is not None and p.cks_mode != "off":
            stops = chande_kroll_stop(bars, p.cks_bars, p.cks_atr, p.cks_mult)
            if stops is not None:
                long_stop, short_stop = stops
                if side == "long" and float(last.c) < long_stop:
                    blocked = f"Close {float(last.c):.2f} below the Chande Kroll long stop {long_stop:.2f}"
                    side = None
                elif side == "short" and float(last.c) > short_stop:
                    blocked = f"Close {float(last.c):.2f} above the Chande Kroll short stop {short_stop:.2f}"
                    side = None
        if side is not None and p.zlema_mode != "off":
            value = zlema_slope(bars, p.zlema_bars)
            if value is not None:
                if p.zlema_mode == "above" and value < p.zlema_min:
                    blocked = f"ZLEMA slope {value:.3f}% below {p.zlema_min:g}%"
                    side = None
                elif p.zlema_mode == "below" and value > p.zlema_min:
                    blocked = f"ZLEMA slope {value:.3f}% above {p.zlema_min:g}%"
                    side = None
        if side is not None and p.laguerre_mode != "off":
            value = laguerre_rsi(bars, p.laguerre_gamma)
            if value is not None:
                if p.laguerre_mode == "above" and value < p.laguerre_min:
                    blocked = f"Laguerre RSI {value:.2f} below {p.laguerre_min:g}"
                    side = None
                elif p.laguerre_mode == "below" and value > p.laguerre_min:
                    blocked = f"Laguerre RSI {value:.2f} above {p.laguerre_min:g}"
                    side = None
        if side is not None and p.vol_osc_mode != "off":
            value = volume_oscillator(bars, p.vol_osc_short, p.vol_osc_long)
            if value is not None:
                if p.vol_osc_mode == "above" and value < p.vol_osc_min:
                    blocked = f"Volume oscillator {value:.1f}% below {p.vol_osc_min:g}%"
                    side = None
                elif p.vol_osc_mode == "below" and value > p.vol_osc_min:
                    blocked = f"Volume oscillator {value:.1f}% above {p.vol_osc_min:g}%"
                    side = None
        if side is not None and p.ad_mode != "off":
            value = ad_line_slope(bars, p.ad_bars)
            if value is not None:
                if p.ad_mode == "above" and value < p.ad_min:
                    blocked = f"A/D line slope {value:.1f}% below {p.ad_min:g}%"
                    side = None
                elif p.ad_mode == "below" and value > p.ad_min:
                    blocked = f"A/D line slope {value:.1f}% above {p.ad_min:g}%"
                    side = None
        if side is not None and p.value_growth_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("VTV"), macro.get("VUG")), last.t, p.value_growth_days)
            if regime is not None:
                scope, want = p.value_growth_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Value/growth {regime} its SMA({p.value_growth_days})"
                    side = None
        if side is not None and p.nasdaq_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("QQQ"), macro.get("SPX")), last.t, p.nasdaq_days)
            if regime is not None:
                scope, want = p.nasdaq_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Nasdaq/SPX {regime} its SMA({p.nasdaq_days})"
                    side = None
        if side is not None and p.credit_ratio_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("HYG"), macro.get("LQD")), last.t, p.credit_ratio_days)
            if regime is not None:
                scope, want = p.credit_ratio_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"Credit risk ratio {regime} its SMA({p.credit_ratio_days})"
                    side = None
        if side is not None and p.xbi_mode != "off":
            regime = dxy_regime(macro.get("XBI"), last.t, p.xbi_days)
            if regime is not None:
                scope, want = p.xbi_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XBI {regime} its SMA({p.xbi_days})"
                    side = None
        if side is not None and p.kre_mode != "off":
            regime = dxy_regime(macro.get("KRE"), last.t, p.kre_days)
            if regime is not None:
                scope, want = p.kre_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"KRE {regime} its SMA({p.kre_days})"
                    side = None
        if side is not None and p.presidential_mode != "off":
            year = presidential_cycle_year(last.t)
            if p.presidential_mode == "only" and year != p.presidential_year:
                blocked = f"presidential year {year} outside the window"
                side = None
            elif p.presidential_mode == "skip" and year == p.presidential_year:
                blocked = f"presidential year {year} skipped"
                side = None
        if side is not None and p.pivot_mode != "off":
            levels = pivot_levels(bars)
            if levels is not None:
                level = {"p": levels[0], "r1": levels[1], "s1": levels[2]}[p.pivot_level]
                name = {"p": "pivot", "r1": "R1", "s1": "S1"}[p.pivot_level]
                if p.pivot_mode == "above" and float(last.c) < level:
                    blocked = f"Close {float(last.c):.2f} below the pivot {name} {level:.2f}"
                    side = None
                elif p.pivot_mode == "below" and float(last.c) > level:
                    blocked = f"Close {float(last.c):.2f} above the pivot {name} {level:.2f}"
                    side = None
        if side is not None and p.orb_mode != "off":
            opening = first_bar_range(bars)
            if opening is not None:
                high, low = opening
                if p.orb_mode == "above" and float(last.c) < high:
                    blocked = f"Close {float(last.c):.2f} below the opening range high {high:.2f}"
                    side = None
                elif p.orb_mode == "below" and float(last.c) > low:
                    blocked = f"Close {float(last.c):.2f} above the opening range low {low:.2f}"
                    side = None
        if side is not None and p.nvi_mode != "off":
            value = nvi_slope(bars, p.nvi_bars)
            if value is not None:
                if p.nvi_mode == "above" and value < p.nvi_min:
                    blocked = f"NVI slope {value:.3f}% below {p.nvi_min:g}%"
                    side = None
                elif p.nvi_mode == "below" and value > p.nvi_min:
                    blocked = f"NVI slope {value:.3f}% above {p.nvi_min:g}%"
                    side = None
        if side is not None and p.pvi_mode != "off":
            value = pvi_slope(bars, p.pvi_bars)
            if value is not None:
                if p.pvi_mode == "above" and value < p.pvi_min:
                    blocked = f"PVI slope {value:.3f}% below {p.pvi_min:g}%"
                    side = None
                elif p.pvi_mode == "below" and value > p.pvi_min:
                    blocked = f"PVI slope {value:.3f}% above {p.pvi_min:g}%"
                    side = None
        if side is not None and p.avwap_mode != "off":
            anchor = anchored_vwap(bars)
            if anchor is not None and anchor > 0:
                value = (float(last.c) / anchor - 1.0) * 100.0
                if p.avwap_mode == "above" and value < p.avwap_min:
                    blocked = f"Close {value:.2f}% below the monthly anchored VWAP"
                    side = None
                elif p.avwap_mode == "below" and value > p.avwap_min:
                    blocked = f"Close {value:.2f}% above the monthly anchored VWAP"
                    side = None
        if side is not None and p.darvas_mode != "off":
            box = darvas_box(bars, p.darvas_bars)
            if box is not None:
                high, low = box
                if p.darvas_mode == "above" and float(last.c) < high:
                    blocked = f"Close {float(last.c):.2f} below the Darvas box high {high:.2f}"
                    side = None
                elif p.darvas_mode == "below" and float(last.c) > low:
                    blocked = f"Close {float(last.c):.2f} above the Darvas box low {low:.2f}"
                    side = None
        if side is not None and p.moon_mode != "off":
            inside = moon_window(last.t, p.moon_phase, p.moon_days)
            if p.moon_mode == "only" and not inside:
                blocked = f"outside the {p.moon_phase} moon window"
                side = None
            elif p.moon_mode == "skip" and inside:
                blocked = f"{p.moon_phase} moon window skipped"
                side = None
        if side is not None and p.xlc_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XLC"), macro.get("SPX")), last.t, p.xlc_days)
            if regime is not None:
                scope, want = p.xlc_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLC/SPX {regime} its SMA({p.xlc_days})"
                    side = None
        if side is not None and p.xli_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XLI"), macro.get("SPX")), last.t, p.xli_days)
            if regime is not None:
                scope, want = p.xli_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLI/SPX {regime} its SMA({p.xli_days})"
                    side = None
        if side is not None and p.xlb_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XLB"), macro.get("SPX")), last.t, p.xlb_days)
            if regime is not None:
                scope, want = p.xlb_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XLB/SPX {regime} its SMA({p.xlb_days})"
                    side = None
        if side is not None and p.ibit_mode != "off":
            regime = dxy_regime(macro.get("IBIT"), last.t, p.ibit_days)
            if regime is not None:
                scope, want = p.ibit_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"IBIT {regime} its SMA({p.ibit_days})"
                    side = None
        if side is not None and p.vnq_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("VNQ"), macro.get("SPX")), last.t, p.vnq_days)
            if regime is not None:
                scope, want = p.vnq_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"VNQ/SPX {regime} its SMA({p.vnq_days})"
                    side = None
        if side is not None and p.frama_mode != "off":
            value = frama_slope(bars, p.frama_bars)
            if value is not None:
                if p.frama_mode == "above" and value < 0:
                    blocked = f"FRAMA slope {value:.3f}% below 0"
                    side = None
                elif p.frama_mode == "below" and value > 0:
                    blocked = f"FRAMA slope {value:.3f}% above 0"
                    side = None
        if side is not None and p.ppo_mode != "off":
            value = ppo_histogram(bars, p.ppo_fast, p.ppo_slow, p.ppo_signal)
            if value is not None:
                if p.ppo_mode == "above" and value < 0:
                    blocked = f"PPO histogram {value:.3f} below 0"
                    side = None
                elif p.ppo_mode == "below" and value > 0:
                    blocked = f"PPO histogram {value:.3f} above 0"
                    side = None
        if side is not None and p.smi_mode != "off":
            value = smi(bars, p.smi_bars, p.smi_smooth)
            if value is not None:
                if p.smi_mode == "above" and value < p.smi_min:
                    blocked = f"SMI {value:.1f} below {p.smi_min:g}"
                    side = None
                elif p.smi_mode == "below" and value > p.smi_min:
                    blocked = f"SMI {value:.1f} above {p.smi_min:g}"
                    side = None
        if side is not None and p.pfe_mode != "off":
            value = pfe(bars, p.pfe_bars)
            if value is not None:
                if p.pfe_mode == "above" and value < p.pfe_min:
                    blocked = f"PFE {value:.1f} below {p.pfe_min:g}"
                    side = None
                elif p.pfe_mode == "below" and value > p.pfe_min:
                    blocked = f"PFE {value:.1f} above {p.pfe_min:g}"
                    side = None
        if side is not None and p.renko_mode != "off":
            value = renko_trend(bars, p.renko_atr)
            if value is not None:
                if p.renko_mode == "up" and value != 1:
                    blocked = "Renko brick is not up"
                    side = None
                elif p.renko_mode == "down" and value != -1:
                    blocked = "Renko brick is not down"
                    side = None
        if side is not None and p.cfo_mode != "off":
            value = forecast_oscillator(bars, p.cfo_bars)
            if value is not None:
                if p.cfo_mode == "above" and value < p.cfo_min:
                    blocked = f"CFO {value:.3f}% below {p.cfo_min:g}%"
                    side = None
                elif p.cfo_mode == "below" and value > p.cfo_min:
                    blocked = f"CFO {value:.3f}% above {p.cfo_min:g}%"
                    side = None
        if side is not None and p.opex_mode != "off":
            inside = opex_week(last.t)
            if p.opex_mode == "only" and not inside:
                blocked = "outside the options expiration week"
                side = None
            elif p.opex_mode == "skip" and inside:
                blocked = "options expiration week skipped"
                side = None
        if side is not None and p.soxx_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("SOXX"), macro.get("SPX")), last.t, p.soxx_days)
            if regime is not None:
                scope, want = p.soxx_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"SOXX/SPX {regime} its SMA({p.soxx_days})"
                    side = None
        if side is not None and p.itb_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("ITB"), macro.get("SPX")), last.t, p.itb_days)
            if regime is not None:
                scope, want = p.itb_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"ITB/SPX {regime} its SMA({p.itb_days})"
                    side = None
        if side is not None and p.xrt_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("XRT"), macro.get("SPX")), last.t, p.xrt_days)
            if regime is not None:
                scope, want = p.xrt_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"XRT/SPX {regime} its SMA({p.xrt_days})"
                    side = None
        if side is not None and p.ewz_mode != "off":
            regime = dxy_regime(ratio_series(macro.get("EWZ"), macro.get("SPX")), last.t, p.ewz_days)
            if regime is not None:
                scope, want = p.ewz_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"EWZ/SPX {regime} its SMA({p.ewz_days})"
                    side = None
        if side is not None and p.mara_mode != "off":
            regime = dxy_regime(macro.get("MARA"), last.t, p.mara_days)
            if regime is not None:
                scope, want = p.mara_mode.split("_", 1)
                in_scope = scope == "all" or (scope == "longs" and side == "long") or (scope == "shorts" and side == "short")
                if in_scope and regime != want:
                    blocked = f"MARA {regime} its SMA({p.mara_days})"
                    side = None

        phases.append(
            Phase(key="channel", label="Channel", status="done", ts=last.t, detail=f"{lower:.2f} – {upper:.2f}")
        )
        phases.append(
            Phase(key="trigger", label="Breakout", status="active" if side else "pending", ts=last.t, detail=side or "no breakout")
        )
        if blocked is not None or rsi_value is not None or adx_value is not None or vol_ratio is not None:
            phases.append(
                Phase(
                    key="confirm",
                    label="Confirmation",
                    status="done" if side else "pending",
                    ts=last.t,
                    detail=blocked or "passed",
                )
            )
        metrics = {
            "upper": Metric(label="Upper band", value=round(upper, 4), format="price"),
            "lower": Metric(label="Lower band", value=round(lower, 4), format="price"),
            "atr": Metric(label=f"ATR({p.atr_period})", value=round(volatility, 4), format="price"),
            "tide": Metric(label=f"SMA({filter_bars})", value=round(tide, 4) if tide is not None else "off", format="price" if tide is not None else "text"),
        }
        if rsi_value is not None:
            metrics["rsi"] = Metric(label=f"RSI({p.rsi_period})", value=round(rsi_value, 2), format="number")
        if adx_value is not None:
            metrics["adx"] = Metric(label=f"ADX({p.adx_period})", value=round(adx_value, 2), format="number")
        if vol_ratio is not None:
            metrics["volume"] = Metric(label="Volume x", value=round(vol_ratio, 2), format="number")
        output = StrategyOutput(
            state="armed" if side else "scanning",
            state_label="Breakout detected" if side else "Waiting for breakout",
            phases=phases,
            metrics=metrics,
            zones=[
                Zone(
                    id=f"channel-{md.session.id}",
                    kind="band",
                    label="Donchian channel",
                    from_ts=last.t,
                    price_low=round(lower, 4),
                    price_high=round(upper, 4),
                    style={"color": "#8b949e", "opacity": 0.10, "line": "dashed"},
                    active=True,
                )
            ],
        )
        if side is None:
            return output

        distance = volatility * p.stop_atr
        if p.stop_mode == "structural":
            # The market structure that invalidates the breakout: the opposite
            # edge of the channel the close just broke.
            structural = (last.c - lower) if side == "long" else (upper - last.c)
            if structural > 0:
                distance = structural
        stop_price = last.c - distance if side == "long" else last.c + distance
        target_price = None
        if p.target_mode == "fixed":
            target_price = last.c + distance * p.rr if side == "long" else last.c - distance * p.rr
        output.signal = Signal(
            key=f"{md.session.id}:{side}:{_stamp(last.t)}",
            side=side,
            reason=f"channel breakout {p.channel} with trend filter {filter_bars}" + (_confirm_note(p, filter_bars) or ""),
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4) if target_price is not None else None,
            strength=min(1.0, abs(last.c - (upper if broke_up else lower)) / volatility),
        )
        if target_price is not None:
            output.zones.append(
                Zone(
                    id=f"risk-{_stamp(last.t)}",
                    kind="box",
                    label="Risk/objective",
                    from_ts=last.t,
                    price_low=min(stop_price, target_price),
                    price_high=max(stop_price, target_price),
                    style={"color": "#2ea043" if side == "long" else "#f85149", "opacity": 0.1},
                    active=True,
                )
            )
        output.markers.append(
            Marker(
                id=f"marker-{_stamp(last.t)}",
                ts=last.t,
                price=last.c,
                kind="entry",
                side=side,
                label=f"Breakout {side}",
            )
        )
        return output


def _filter_bars(p: ChannelTrendParams, bars: list[Bar]) -> int:
    """Filter length in bars: ``filter_days`` converted with the bar step, else ``filter``."""
    if p.filter_days <= 0:
        return p.filter
    step_minutes = _step_minutes(bars)
    if step_minutes <= 0:
        return p.filter
    return max(1, int(round(p.filter_days * 1440.0 / step_minutes)))


def _momentum_bars(p: ChannelTrendParams, bars: list[Bar]) -> int:
    """Momentum lookback in bars: ``momentum_days`` converted with the bar step."""
    if p.momentum_days <= 0:
        return 0
    step_minutes = _step_minutes(bars)
    if step_minutes <= 0:
        return 0
    return max(1, int(round(p.momentum_days * 1440.0 / step_minutes)))


def _days_bars(bars: list[Bar], days: int) -> int:
    """Calendar days converted to bars with the bar step (6 bars a day when unknown)."""
    step_minutes = _step_minutes(bars)
    if step_minutes <= 0:
        return max(1, int(days) * 6)
    return max(1, int(round(days * 1440.0 / step_minutes)))


def _step_minutes(bars: list[Bar]) -> float:
    """Median minutes between consecutive bars of the tail (0 when unknown)."""
    deltas: list[float] = []
    start = max(1, len(bars) - 60)
    for index in range(start, len(bars)):
        delta = (bars[index].t - bars[index - 1].t).total_seconds() / 60.0
        if delta > 0:
            deltas.append(delta)
    if not deltas:
        return 0.0
    deltas.sort()
    return deltas[len(deltas) // 2]


def _extra_bars(p: ChannelTrendParams) -> int:
    """Bars the newer filters need: squeeze history, cross-sectional and correlation lookbacks."""
    squeeze = 0
    if p.squeeze_bars > 0 and (p.squeeze_max > 0 or p.squeeze_min > 0):
        squeeze = p.squeeze_lookback + p.squeeze_bars + 1
    xs = p.xs_momentum_days * 6 + 2 if (p.xs_momentum_days > 0 and p.xs_momentum_min > 0) else 0
    corr = (p.spx_corr_days + 2) * 6 if (p.spx_corr_max > 0 or p.spx_corr_min > 0) else 0
    btc_corr = (p.btc_corr_days + 2) * 6 if (p.btc_corr_max > 0 or p.btc_corr_min > 0) else 0
    eth_btc = (p.eth_btc_corr_days + 2) * 6 if (p.eth_btc_corr_max > 0 or p.eth_btc_corr_min > 0) else 0
    vol_rank = p.vol_rank_bars if (p.vol_rank_min > 0 or p.vol_rank_max > 0) else 0
    dollar_vol = p.dollar_vol_bars if p.dollar_vol_min > 0 else 0
    rsi_div = (
        (p.rsi_period if p.rsi_period > 0 else 14) + p.rsi_div_bars + 2 if p.rsi_div_bars > 0 else 0
    )
    high_dist = 365 * 6 if p.high_dist_max > 0 else 0
    obv = p.obv_bars + 2 if p.obv_mode != "off" else 0
    streak = p.streak_max + 1 if p.streak_max > 0 else 0
    alt = p.alt_days * 6 + 2 if p.alt_mode != "off" else 0
    dispersion = p.dispersion_days * 6 + 2 if p.dispersion_mode != "off" else 0
    vwap = p.vwap_bars + 1 if p.vwap_max > 0 else 0
    macd = p.macd_slow + p.macd_signal + 2 if p.macd_mode != "off" else 0
    stoch = p.stoch_k + p.stoch_d + 2 if p.stoch_mode != "off" else 0
    bb = p.bb_bars + 2 if p.bb_mode != "off" else 0
    mfi_bars = p.mfi_bars + 2 if p.mfi_mode != "off" else 0
    cci_bars = p.cci_bars + 2 if p.cci_mode != "off" else 0
    supertrend = p.supertrend_bars + 3 if p.supertrend_mode != "off" else 0
    ichi = p.ichi_senkou + p.ichi_kijun + 2 if p.ichi_mode != "off" else 0
    psar = 3 if p.psar_mode != "off" else 0
    keltner = max(p.keltner_bars, 11) + 2 if p.keltner_mode != "off" else 0
    willr = p.willr_bars + 2 if p.willr_mode != "off" else 0
    roc = p.roc_bars + 2 if p.roc_mode != "off" else 0
    aroon = p.aroon_bars + 2 if p.aroon_mode != "off" else 0
    cmf = p.cmf_bars + 2 if p.cmf_mode != "off" else 0
    ao = p.ao_slow + 2 if p.ao_mode != "off" else 0
    parkinson = p.parkinson_bars + 2 if p.parkinson_mode != "off" else 0
    vortex_bars = p.vortex_bars + 2 if p.vortex_mode != "off" else 0
    trix_bars = p.trix_bars * 3 + 2 if p.trix_mode != "off" else 0
    klinger = p.klinger_slow + p.klinger_signal + 3 if p.klinger_mode != "off" else 0
    force = p.force_bars + 3 if p.force_mode != "off" else 0
    eom = p.eom_bars * 2 + 2 if p.eom_mode != "off" else 0
    chandelier = p.chandelier_bars + 2 if p.chandelier_mode != "off" else 0
    er = p.er_bars + 2 if p.er_mode != "off" else 0
    ulcer = p.ulcer_bars + 1 if p.ulcer_mode != "off" else 0
    ttm = p.ttm_bars + 2 if p.ttm_mode != "off" else 0
    chaikin = p.chaikin_slow + 2 if p.chaikin_mode != "off" else 0
    dpo_bars = p.dpo_bars + p.dpo_bars // 2 + 3 if p.dpo_mode != "off" else 0
    kst_bars = 30 + 15 + p.kst_signal + 2 if p.kst_mode != "off" else 0
    mass = 9 * 2 + p.mass_bars + 2 if p.mass_mode != "off" else 0
    bop = p.bop_bars + 2 if p.bop_mode != "off" else 0
    fisher = p.fisher_bars + 2 if p.fisher_mode != "off" else 0
    pvt = p.pvt_bars + 2 if p.pvt_mode != "off" else 0
    skew = p.realized_skew_bars + 2 if p.realized_skew_mode != "off" else 0
    vrp = p.vrp_days * 6 + 2 if p.vrp_mode != "off" else 0
    hurst = p.hurst_bars + 2 if p.hurst_mode != "off" else 0
    entropy = p.entropy_bars + 2 if p.entropy_mode != "off" else 0
    gk = p.gk_bars + 1 if p.gk_mode != "off" else 0
    rvi = p.rvi_bars + 4 if p.rvi_mode != "off" else 0
    cog = p.cog_bars + 4 if p.cog_mode != "off" else 0
    stochrsi = p.stochrsi_bars * 3 + 6 if p.stochrsi_mode != "off" else 0
    elder_ray_bars = p.elder_ray_bars + 2 if p.elder_ray_mode != "off" else 0
    tsi = p.tsi_long + p.tsi_short + p.tsi_signal + 2 if p.tsi_mode != "off" else 0
    stc = p.stc_slow + p.stc_cycle * 4 + 2 if p.stc_mode != "off" else 0
    connors = p.connors_rank_bars + p.connors_streak_bars + p.connors_rsi_bars + 4 if p.connors_mode != "off" else 0
    uo = p.uo_long + 2 if p.uo_mode != "off" else 0
    twiggs = p.twiggs_bars + 2 if p.twiggs_mode != "off" else 0
    bbw = p.bbw_bars + 2 if p.bbw_mode != "off" else 0
    donch = p.donch_bars + 2 if p.donch_mode != "off" else 0
    cvol = p.cvol_bars + p.cvol_roc + 2 if p.cvol_mode != "off" else 0
    bwmfi = p.bwmfi_bars + 1 if p.bwmfi_mode != "off" else 0
    vhf = p.vhf_bars + 2 if p.vhf_mode != "off" else 0
    coppock = p.coppock_long + p.coppock_wma + 2 if p.coppock_mode != "off" else 0
    impulse = 40 if p.impulse_mode != "off" else 0
    adxr_bars = p.adxr_period * 3 + 2 if p.adxr_mode != "off" else 0
    t3 = p.t3_period * 6 + 2 if p.t3_mode != "off" else 0
    linreg = p.linreg_bars + 1 if p.linreg_mode != "off" else 0
    rng = p.range_bars + 1 if p.range_mode != "off" else 0
    hma = p.hma_bars + 4 if p.hma_mode != "off" else 0
    alma = p.alma_bars + 2 if p.alma_mode != "off" else 0
    cmo_bars = p.cmo_bars + 2 if p.cmo_mode != "off" else 0
    yz = p.yz_long + 2 if p.yz_mode != "off" else 0
    variance_ratio_bars = p.variance_ratio_bars + 2 if p.variance_ratio_mode != "off" else 0
    mcginley = p.mcginley_bars + 3 if p.mcginley_mode != "off" else 0
    ha = 2 if p.ha_mode != "off" else 0
    cks = p.cks_atr + 3 * p.cks_bars + 2 if p.cks_mode != "off" else 0
    zlema = p.zlema_bars + (p.zlema_bars - 1) // 2 + 2 if p.zlema_mode != "off" else 0
    laguerre = 121 if p.laguerre_mode != "off" else 0
    vol_osc = p.vol_osc_long + 2 if p.vol_osc_mode != "off" else 0
    ad = p.ad_bars + 2 if p.ad_mode != "off" else 0
    pivot = 12 if p.pivot_mode != "off" else 0
    orb = 6 if p.orb_mode != "off" else 0
    nvi = p.nvi_bars + 3 if p.nvi_mode != "off" else 0
    pvi = p.pvi_bars + 3 if p.pvi_mode != "off" else 0
    avwap = 200 if p.avwap_mode != "off" else 0
    darvas = p.darvas_bars + 2 if p.darvas_mode != "off" else 0
    frama = p.frama_bars + 2 if p.frama_mode != "off" else 0
    ppo = p.ppo_slow + p.ppo_signal + 2 if p.ppo_mode != "off" else 0
    smi_bars = p.smi_bars + p.smi_smooth * 2 + 2 if p.smi_mode != "off" else 0
    pfe_bars = p.pfe_bars + 2 if p.pfe_mode != "off" else 0
    renko = 20 if p.renko_mode != "off" else 0
    cfo = p.cfo_bars + 2 if p.cfo_mode != "off" else 0
    kama = p.kama_bars * 3 + p.kama_slow + 4 if p.kama_mode != "off" else 0
    zscore_bars = p.zscore_bars + 1 if p.zscore_mode != "off" else 0
    autocorr = p.autocorr_bars + 3 if p.autocorr_mode != "off" else 0
    return max(
        squeeze,
        xs,
        pivot,
        orb,
        nvi,
        pvi,
        avwap,
        darvas,
        frama,
        ppo,
        smi_bars,
        pfe_bars,
        renko,
        cfo,
        ha,
        cks,
        zlema,
        laguerre,
        vol_osc,
        ad,
        corr,
        btc_corr,
        eth_btc,
        vol_rank,
        dollar_vol,
        rsi_div,
        high_dist,
        obv,
        streak,
        alt,
        dispersion,
        vwap,
        macd,
        stoch,
        bb,
        mfi_bars,
        cci_bars,
        supertrend,
        ichi,
        psar,
        keltner,
        willr,
        roc,
        aroon,
        cmf,
        ao,
        parkinson,
        vortex_bars,
        trix_bars,
        klinger,
        force,
        eom,
        chandelier,
        er,
        ulcer,
        ttm,
        chaikin,
        dpo_bars,
        kst_bars,
        mass,
        bop,
        fisher,
        pvt,
        skew,
        vrp,
        autocorr,
        hurst,
        entropy,
        gk,
        rvi,
        cog,
        stochrsi,
        zscore_bars,
        elder_ray_bars,
        tsi,
        stc,
        connors,
        uo,
        kama,
        twiggs,
        bbw,
        donch,
        cvol,
        bwmfi,
        vhf,
        coppock,
        impulse,
        adxr_bars,
        t3,
        linreg,
        rng,
        hma,
        alma,
        cmo_bars,
        yz,
        variance_ratio_bars,
        mcginley,
    )


def _needed(p: ChannelTrendParams, filter_bars: int, momentum_bars: int = 0) -> int:
    return max(
        p.channel,
        p.atr_period,
        filter_bars + (p.filter_slope_bars if p.filter_slope_bars > 0 else 0),
        p.ma_sep_fast if (p.ma_sep_min > 0 and p.ma_sep_fast > 0) else 0,
        p.rsi_period + 1 if p.rsi_period > 0 else 0,
        2 * p.adx_period + 1 if p.adx_period > 0 else 0,
        p.vol_period + 1 if p.vol_period > 0 else 0,
        momentum_bars + 1 if momentum_bars > 0 else 0,
        p.atr_period + 50 if p.atr_ratio_max > 0 else 0,
        _extra_bars(p),
    ) + 2


def _weekday(value: datetime) -> int:
    """UTC weekday of a bar stamp (0=Monday .. 6=Sunday)."""
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc)
    return value.weekday()


WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


def _confirm_note(p: ChannelTrendParams, filter_bars: int) -> str:
    parts = []
    if p.rsi_period > 0:
        parts.append(f"RSI({p.rsi_period}) {p.rsi_min:g}-{p.rsi_max:g}")
    if p.adx_period > 0:
        if p.adx_max > 0:
            parts.append(f"ADX({p.adx_period}) {p.adx_min:g}-{p.adx_max:g}")
        else:
            parts.append(f"ADX({p.adx_period})>={p.adx_min:g}")
    if p.vol_period > 0 and p.vol_mult > 0:
        parts.append(f"volume>={p.vol_mult:g}x SMA({p.vol_period})")
    if p.min_breakout_atr > 0:
        parts.append(f"breakout>={p.min_breakout_atr:g} ATR")
    if p.max_breakout_atr > 0:
        parts.append(f"breakout<={p.max_breakout_atr:g} ATR")
    if p.atr_pct_min > 0:
        parts.append(f"ATR>={p.atr_pct_min:g}%")
    if p.atr_pct_max > 0:
        parts.append(f"ATR<={p.atr_pct_max:g}%")
    if p.atr_ratio_max > 0:
        parts.append(f"ATR<={p.atr_ratio_max:g}x its 50-bar average")
    if p.body_min > 0:
        parts.append(f"close in the top/bottom {1 - p.body_min:.0%} of the bar")
    if p.filter_slope_bars > 0:
        parts.append(f"SMA({filter_bars}) slope {p.filter_slope_bars} bars")
    if p.ma_sep_min > 0 and p.ma_sep_fast > 0:
        parts.append(f"SMA({p.ma_sep_fast}) separation>={p.ma_sep_min:g}% from SMA({filter_bars})")
    if p.momentum_days > 0:
        parts.append(f"momentum {p.momentum_min:g}% over {p.momentum_days} days")
    if p.target_mode == "trailing":
        parts.append(f"trailing stop {p.trail_atr_k:g} ATR" if p.trail_atr_k > 0 else "trailing stop")
    if p.excluded_weekdays:
        parts.append("no " + ", ".join(WEEKDAYS[d] for d in p.excluded_weekdays))
    if p.excluded_entry_weekdays:
        parts.append("no " + ", ".join(WEEKDAYS[d] for d in p.excluded_entry_weekdays) + " entries")
    if p.excluded_entry_months:
        parts.append("no " + ", ".join(MONTHS[m - 1] for m in p.excluded_entry_months) + " entries")
    if p.excluded_entry_hours:
        parts.append("no " + ", ".join(f"{hour:02d}:00" for hour in p.excluded_entry_hours) + " UTC entries")
    if p.breadth_min > 0:
        parts.append(f"breadth>={p.breadth_min:g}%")
    if p.breadth_max > 0:
        parts.append(f"breadth<={p.breadth_max:g}%")
    if p.ethbtc_mode != "off":
        parts.append("ETH/BTC " + p.ethbtc_mode.replace("_", " "))
    if p.vol_percentile_max > 0:
        parts.append(f"BTC vol percentile<={p.vol_percentile_max:g}")
    if p.vol_percentile_min > 0:
        parts.append(f"BTC vol percentile>={p.vol_percentile_min:g}")
    if p.stop_mode == "structural":
        parts.append("structural stop")
    if p.squeeze_bars > 0 and p.squeeze_max > 0:
        parts.append(f"squeeze percentile<={p.squeeze_max:g}")
    if p.squeeze_bars > 0 and p.squeeze_min > 0:
        parts.append(f"squeeze percentile>={p.squeeze_min:g}")
    if p.xs_momentum_days > 0 and p.xs_momentum_min > 0:
        parts.append(f"cross-sectional momentum {p.xs_mode} {p.xs_momentum_min:g}% over {p.xs_momentum_days} days")
    if p.spx_corr_max > 0:
        parts.append(f"SPX correlation<={p.spx_corr_max:g}")
    if p.spx_corr_min > 0:
        parts.append(f"SPX correlation>={p.spx_corr_min:g}")
    if p.dxy_mode != "off":
        parts.append("DXY " + p.dxy_mode.replace("_", " "))
    if p.stables_mode != "off":
        parts.append("stablecoin supply " + p.stables_mode.replace("_", " "))
    if p.etf_mode != "off":
        parts.append("ETF flow " + p.etf_mode.replace("_", " "))
    if p.oi_change_max > 0:
        parts.append(f"BTC OI 24h change<={p.oi_change_max:g}%")
    if p.oi_percentile_max > 0:
        parts.append(f"BTC OI percentile<={p.oi_percentile_max:g}")
    if p.oi_percentile_min > 0:
        parts.append(f"BTC OI percentile>={p.oi_percentile_min:g}")
    if p.funding_max_bps > 0:
        parts.append(f"funding<={p.funding_max_bps:g} bps")
    if p.wick_max > 0:
        parts.append(f"wick against the trade<={p.wick_max:g}% of the bar")
    if p.rsi_div_bars > 0:
        parts.append(f"no RSI divergence over {p.rsi_div_bars} bars")
    if p.btc_corr_max > 0:
        parts.append(f"BTC correlation<={p.btc_corr_max:g}")
    if p.btc_corr_min > 0:
        parts.append(f"BTC correlation>={p.btc_corr_min:g}")
    if p.eth_btc_corr_max > 0:
        parts.append(f"BTC/ETH correlation<={p.eth_btc_corr_max:g}")
    if p.eth_btc_corr_min > 0:
        parts.append(f"BTC/ETH correlation>={p.eth_btc_corr_min:g}")
    if p.vol_rank_min > 0:
        parts.append(f"volume percentile>={p.vol_rank_min:g}")
    if p.vol_rank_max > 0:
        parts.append(f"volume percentile<={p.vol_rank_max:g}")
    if p.dollar_vol_min > 0:
        parts.append(f"median dollar volume>={p.dollar_vol_min:g}M")
    if p.funding_oi_bps > 0 and p.funding_oi_change > 0:
        parts.append(f"no extreme funding with open interest +{p.funding_oi_change:g}%")
    if p.entry_hours:
        parts.append("entries only at " + ", ".join(f"{hour:02d}:00" for hour in p.entry_hours) + " UTC")
    if p.entry_weekdays:
        parts.append("entries only on " + ", ".join(WEEKDAYS[d] for d in p.entry_weekdays))
    if p.vix_max > 0:
        parts.append(f"VIX<={p.vix_max:g}")
    if p.yield_mode != "off":
        parts.append("10-year yield " + p.yield_mode.replace("_", " "))
    if p.gold_mode != "off":
        parts.append("gold " + p.gold_mode.replace("_", " "))
    if p.basis_bps_max > 0:
        parts.append(f"BTC basis<={p.basis_bps_max:g} bps")
    if p.excluded_entry_days:
        parts.append("no " + ", ".join(str(day) for day in p.excluded_entry_days) + " entries")
    if p.streak_max > 0:
        parts.append(f"streak<{p.streak_max} bars")
    if p.high_dist_max > 0:
        parts.append(f"within {p.high_dist_max:g}% of the 365-day high/low")
    if p.obv_mode != "off":
        parts.append("OBV " + p.obv_mode.replace("_", " ") + f" SMA({p.obv_bars})")
    if p.taker_mode != "off":
        parts.append(f"taker ratio {p.taker_mode} {p.taker_min:g}")
    if p.top_trader_mode != "off":
        parts.append(f"top trader ratio {p.top_trader_mode.replace('_', ' ')} {p.top_trader_level:g}")
    if p.dvol_max > 0:
        parts.append(f"DVOL<={p.dvol_max:g}")
    if p.curve_mode != "off":
        parts.append(f"yield curve {p.curve_mode.replace('_', ' ')} {p.curve_min:g}")
    if p.credit_mode != "off":
        parts.append(f"credit {p.credit_mode.replace('_', ' ')} SMA({p.credit_days})")
    if p.copper_mode != "off":
        parts.append(f"copper/gold {p.copper_mode.replace('_', ' ')} SMA({p.copper_days})")
    if p.spx_mode != "off":
        parts.append(f"S&P 500 {p.spx_mode.replace('_', ' ')} SMA({p.spx_days})")
    if p.alt_mode != "off":
        parts.append(f"alt/BTC {p.alt_mode} {p.alt_min:g}% over {p.alt_days} days")
    if p.dispersion_mode != "off":
        parts.append(f"dispersion {p.dispersion_mode} {p.dispersion_min:g}% over {p.dispersion_days} days")
    if p.vwap_max > 0:
        parts.append(f"close within {p.vwap_max:g}% of VWAP({p.vwap_bars})")
    if p.macd_mode != "off":
        parts.append(f"MACD {p.macd_mode} {p.macd_fast}/{p.macd_slow}/{p.macd_signal}")
    if p.stoch_mode != "off":
        parts.append(f"stochastic {p.stoch_mode} {p.stoch_min:g}-{p.stoch_max:g} ({p.stoch_k},{p.stoch_d})")
    if p.bb_mode != "off":
        parts.append(f"Bollinger %B {p.bb_mode} {p.bb_min:g}-{p.bb_max:g} ({p.bb_bars},{p.bb_k:g})")
    if p.mfi_mode != "off":
        parts.append(f"MFI {p.mfi_mode} {p.mfi_min:g}-{p.mfi_max:g} ({p.mfi_bars})")
    if p.cci_mode != "off":
        parts.append(f"CCI {p.cci_mode} {p.cci_min:g}-{p.cci_max:g} ({p.cci_bars})")
    if p.supertrend_mode != "off":
        parts.append(f"Supertrend {p.supertrend_mode} ({p.supertrend_bars},{p.supertrend_mult:g})")
    if p.ichi_mode != "off":
        parts.append(f"Ichimoku {p.ichi_mode} ({p.ichi_tenkan},{p.ichi_kijun},{p.ichi_senkou})")
    if p.oil_mode != "off":
        parts.append(f"WTI oil {p.oil_mode.replace('_', ' ')} SMA({p.oil_days})")
    if p.carry_mode != "off":
        parts.append(f"AUD/JPY {p.carry_mode.replace('_', ' ')} SMA({p.carry_days})")
    if p.vix_term_mode != "off":
        parts.append(f"VIX/VIX3M {p.vix_term_mode} {p.vix_term_min:g}")
    if p.halving_mode != "off":
        parts.append(f"halving {p.halving_mode} {p.halving_days} days")
    if p.psar_mode != "off":
        parts.append(f"Parabolic SAR {p.psar_mode} ({p.psar_step:g},{p.psar_max:g})")
    if p.keltner_mode != "off":
        parts.append(f"Keltner {p.keltner_mode} {p.keltner_min:g}-{p.keltner_max:g} ({p.keltner_bars},{p.keltner_mult:g})")
    if p.willr_mode != "off":
        parts.append(f"Williams %R {p.willr_mode} {p.willr_min:g}..{p.willr_max:g} ({p.willr_bars})")
    if p.roc_mode != "off":
        parts.append(f"rate of change {p.roc_mode} {p.roc_min:g}..{p.roc_max:g}% ({p.roc_bars})")
    if p.aroon_mode != "off":
        parts.append(f"Aroon {p.aroon_mode} {p.aroon_min:g} ({p.aroon_bars})")
    if p.cmf_mode != "off":
        parts.append(f"Chaikin Money Flow {p.cmf_mode} {p.cmf_min:g}..{p.cmf_max:g} ({p.cmf_bars})")
    if p.ao_mode != "off":
        parts.append(f"Awesome Oscillator {p.ao_mode} ({p.ao_fast},{p.ao_slow})")
    if p.parkinson_mode != "off":
        parts.append(f"Parkinson volatility {p.parkinson_mode} {p.parkinson_min:g}-{p.parkinson_max:g}% ({p.parkinson_bars})")
    if p.move_mode != "off":
        parts.append(f"MOVE index {p.move_mode.replace('_', ' ')} SMA({p.move_days})")
    if p.skew_mode != "off":
        parts.append(f"SKEW index {p.skew_mode.replace('_', ' ')} SMA({p.skew_days})")
    if p.rut_mode != "off":
        parts.append(f"Russell 2000 {p.rut_mode.replace('_', ' ')} SMA({p.rut_days})")
    if p.arkk_mode != "off":
        parts.append(f"ARKK {p.arkk_mode.replace('_', ' ')} SMA({p.arkk_days})")
    if p.vortex_mode != "off":
        parts.append(f"Vortex {p.vortex_mode} {p.vortex_min:g} ({p.vortex_bars})")
    if p.trix_mode != "off":
        parts.append(f"TRIX {p.trix_mode} {p.trix_min:g}% ({p.trix_bars})")
    if p.klinger_mode != "off":
        parts.append(f"Klinger {p.klinger_mode} {p.klinger_min:g} ({p.klinger_fast},{p.klinger_slow},{p.klinger_signal})")
    if p.force_mode != "off":
        parts.append(f"Elder Force Index {p.force_mode} {p.force_min:g} ({p.force_bars})")
    if p.eom_mode != "off":
        parts.append(f"Ease of Movement {p.eom_mode} {p.eom_min:g} ({p.eom_bars})")
    if p.chandelier_mode != "off":
        parts.append(f"Chandelier exit {p.chandelier_mode} ({p.chandelier_bars},{p.chandelier_mult:g})")
    if p.er_mode != "off":
        parts.append(f"Efficiency ratio {p.er_mode} {p.er_min:g}-{p.er_max:g} ({p.er_bars})")
    if p.ulcer_mode != "off":
        parts.append(f"Ulcer index {p.ulcer_mode} {p.ulcer_min:g}-{p.ulcer_max:g} ({p.ulcer_bars})")
    if p.eem_mode != "off":
        parts.append(f"EEM {p.eem_mode.replace('_', ' ')} SMA({p.eem_days})")
    if p.wgmi_mode != "off":
        parts.append(f"WGMI {p.wgmi_mode.replace('_', ' ')} SMA({p.wgmi_days})")
    if p.vix9d_mode != "off":
        parts.append(f"VIX9D/VIX {p.vix9d_mode} {p.vix9d_min:g}")
    if p.vvix_mode != "off":
        parts.append(f"VVIX {p.vvix_mode.replace('_', ' ')} SMA({p.vvix_days})")
    if p.ttm_mode != "off":
        parts.append(f"TTM squeeze {p.ttm_mode.replace('_', ' ')} ({p.ttm_bars},{p.ttm_k:g},{p.ttm_kc_mult:g})")
    if p.chaikin_mode != "off":
        parts.append(f"Chaikin oscillator {p.chaikin_mode} {p.chaikin_min:g} ({p.chaikin_fast},{p.chaikin_slow})")
    if p.dpo_mode != "off":
        parts.append(f"Detrended price oscillator {p.dpo_mode} {p.dpo_min:g}% ({p.dpo_bars})")
    if p.kst_mode != "off":
        parts.append(f"Know Sure Thing {p.kst_mode} {p.kst_min:g} ({p.kst_signal})")
    if p.mass_mode != "off":
        parts.append(f"Mass index {p.mass_mode} {p.mass_min:g}-{p.mass_max:g} ({p.mass_bars})")
    if p.bop_mode != "off":
        parts.append(f"Balance of Power {p.bop_mode} {p.bop_min:g} ({p.bop_bars})")
    if p.fisher_mode != "off":
        parts.append(f"Fisher transform {p.fisher_mode} {p.fisher_min:g} ({p.fisher_bars})")
    if p.pvt_mode != "off":
        parts.append(f"Price Volume Trend {p.pvt_mode} {p.pvt_min:g}% ({p.pvt_bars})")
    if p.realized_skew_mode != "off":
        parts.append(
            f"Realized skew {p.realized_skew_mode} {p.realized_skew_min:g} ({p.realized_skew_bars})"
        )
    if p.vrp_mode != "off":
        parts.append(f"Variance risk premium {p.vrp_mode} {p.vrp_min:g} ({p.vrp_days})")
    if p.tlt_mode != "off":
        parts.append(f"TLT {p.tlt_mode.replace('_', ' ')} SMA({p.tlt_days})")
    if p.autocorr_mode != "off":
        parts.append(f"Return autocorrelation {p.autocorr_mode} {p.autocorr_min:g} ({p.autocorr_bars})")
    if p.hurst_mode != "off":
        parts.append(f"Hurst exponent {p.hurst_mode} {p.hurst_min:g}-{p.hurst_max:g} ({p.hurst_bars})")
    if p.entropy_mode != "off":
        parts.append(f"Return entropy {p.entropy_mode} {p.entropy_min:g}-{p.entropy_max:g} ({p.entropy_bars})")
    if p.gk_mode != "off":
        parts.append(f"Garman-Klass volatility {p.gk_mode} {p.gk_min:g}-{p.gk_max:g}% ({p.gk_bars})")
    if p.rvi_mode != "off":
        parts.append(f"Relative Vigor Index {p.rvi_mode} {p.rvi_min:g} ({p.rvi_bars})")
    if p.cog_mode != "off":
        parts.append(f"Center of Gravity {p.cog_mode} {p.cog_min:g}-{p.cog_max:g} ({p.cog_bars})")
    if p.stochrsi_mode != "off":
        parts.append(f"Stochastic RSI {p.stochrsi_mode} {p.stochrsi_min:g}-{p.stochrsi_max:g} ({p.stochrsi_bars})")
    if p.zscore_mode != "off":
        parts.append(f"Z-score {p.zscore_mode} {p.zscore_min:g}-{p.zscore_max:g} ({p.zscore_bars})")
    if p.hyg_mode != "off":
        parts.append(f"HYG {p.hyg_mode.replace('_', ' ')} SMA({p.hyg_days})")
    if p.slv_mode != "off":
        parts.append(f"SLV {p.slv_mode.replace('_', ' ')} SMA({p.slv_days})")
    if p.smh_mode != "off":
        parts.append(f"SMH {p.smh_mode.replace('_', ' ')} SMA({p.smh_days})")
    if p.usdjpy_mode != "off":
        parts.append(f"USDJPY {p.usdjpy_mode.replace('_', ' ')} SMA({p.usdjpy_days})")
    if p.vxn_mode != "off":
        parts.append(f"VXN/VIX {p.vxn_mode} {p.vxn_min:g}")
    if p.elder_ray_mode != "off":
        parts.append(f"Elder Ray {p.elder_ray_mode} {p.elder_ray_min:g} ({p.elder_ray_bars})")
    if p.tsi_mode != "off":
        parts.append(f"True Strength Index {p.tsi_mode} {p.tsi_min:g} ({p.tsi_long},{p.tsi_short},{p.tsi_signal})")
    if p.stc_mode != "off":
        parts.append(f"Schaff Trend Cycle {p.stc_mode} {p.stc_low:g}-{p.stc_high:g} ({p.stc_fast},{p.stc_slow},{p.stc_cycle})")
    if p.connors_mode != "off":
        parts.append(f"Connors RSI {p.connors_mode} {p.connors_min:g}-{p.connors_max:g} ({p.connors_rsi_bars},{p.connors_streak_bars},{p.connors_rank_bars})")
    if p.uo_mode != "off":
        parts.append(f"Ultimate Oscillator {p.uo_mode} {p.uo_min:g} ({p.uo_short},{p.uo_mid},{p.uo_long})")
    if p.kama_mode != "off":
        parts.append(f"KAMA slope {p.kama_mode} {p.kama_min:g}% ({p.kama_bars},{p.kama_fast},{p.kama_slow})")
    if p.dbc_mode != "off":
        parts.append(f"DBC {p.dbc_mode.replace('_', ' ')} SMA({p.dbc_days})")
    if p.xle_mode != "off":
        parts.append(f"XLE {p.xle_mode.replace('_', ' ')} SMA({p.xle_days})")
    if p.fxi_mode != "off":
        parts.append(f"FXI {p.fxi_mode.replace('_', ' ')} SMA({p.fxi_days})")
    if p.audjpy_mode != "off":
        parts.append(f"AUDJPY {p.audjpy_mode.replace('_', ' ')} SMA({p.audjpy_days})")
    if p.jnk_mode != "off":
        parts.append(f"JNK {p.jnk_mode.replace('_', ' ')} SMA({p.jnk_days})")
    if p.xlu_mode != "off":
        parts.append(f"XLU {p.xlu_mode.replace('_', ' ')} SMA({p.xlu_days})")
    if p.twiggs_mode != "off":
        parts.append(f"Twiggs Money Flow {p.twiggs_mode} {p.twiggs_min:g} ({p.twiggs_bars})")
    if p.bbw_mode != "off":
        parts.append(f"Bollinger bandwidth {p.bbw_mode} {p.bbw_min:g}-{p.bbw_max:g}% ({p.bbw_bars})")
    if p.donch_mode != "off":
        parts.append(f"Donchian width {p.donch_mode} {p.donch_min:g}-{p.donch_max:g}% ({p.donch_bars})")
    if p.cvol_mode != "off":
        parts.append(f"Chaikin volatility {p.cvol_mode} {p.cvol_min:g}-{p.cvol_max:g}% ({p.cvol_bars},{p.cvol_roc})")
    if p.bwmfi_mode != "off":
        parts.append(f"Market Facilitation Index {p.bwmfi_mode} {p.bwmfi_min:g} ({p.bwmfi_bars})")
    if p.vhf_mode != "off":
        parts.append(f"Vertical Horizontal Filter {p.vhf_mode} {p.vhf_min:g} ({p.vhf_bars})")
    if p.mstr_mode != "off":
        parts.append(f"MSTR {p.mstr_mode.replace('_', ' ')} SMA({p.mstr_days})")
    if p.coin_mode != "off":
        parts.append(f"COIN {p.coin_mode.replace('_', ' ')} SMA({p.coin_days})")
    if p.iwm_mode != "off":
        parts.append(f"IWM {p.iwm_mode.replace('_', ' ')} SMA({p.iwm_days})")
    if p.vgk_mode != "off":
        parts.append(f"VGK {p.vgk_mode.replace('_', ' ')} SMA({p.vgk_days})")
    if p.ung_mode != "off":
        parts.append(f"UNG {p.ung_mode.replace('_', ' ')} SMA({p.ung_days})")
    if p.usdcad_mode != "off":
        parts.append(f"USDCAD {p.usdcad_mode.replace('_', ' ')} SMA({p.usdcad_days})")
    if p.coppock_mode != "off":
        parts.append(f"Coppock curve {p.coppock_mode} {p.coppock_min:g} ({p.coppock_long},{p.coppock_short},{p.coppock_wma})")
    if p.impulse_mode != "off":
        parts.append(f"Elder Impulse {p.impulse_mode}")
    if p.adxr_mode != "off":
        parts.append(f"ADX rating {p.adxr_mode} {p.adxr_min:g} ({p.adxr_period})")
    if p.t3_mode != "off":
        parts.append(f"T3 slope {p.t3_mode} {p.t3_min:g}% ({p.t3_period})")
    if p.linreg_mode != "off":
        parts.append(f"Linear regression R2 {p.linreg_mode} {p.linreg_r2_min:g} ({p.linreg_bars})")
    if p.range_mode != "off":
        parts.append(f"Range contraction {p.range_mode} {p.range_max:g} ({p.range_bars})")
    if p.xlf_mode != "off":
        parts.append(f"XLF {p.xlf_mode.replace('_', ' ')} SMA({p.xlf_days})")
    if p.xlk_mode != "off":
        parts.append(f"XLK {p.xlk_mode.replace('_', ' ')} SMA({p.xlk_days})")
    if p.lqd_mode != "off":
        parts.append(f"LQD {p.lqd_mode.replace('_', ' ')} SMA({p.lqd_days})")
    if p.gvz_mode != "off":
        parts.append(f"GVZ {p.gvz_mode.replace('_', ' ')} SMA({p.gvz_days})")
    if p.ewj_mode != "off":
        parts.append(f"EWJ {p.ewj_mode.replace('_', ' ')} SMA({p.ewj_days})")
    if p.xlp_mode != "off":
        parts.append(f"USDCAD {p.xlp_mode.replace('_', ' ')} SMA({p.xlp_days})")
    if p.hma_mode != "off":
        parts.append(f"HMA slope {p.hma_mode} {p.hma_min:g}% ({p.hma_bars})")
    if p.alma_mode != "off":
        parts.append(f"ALMA slope {p.alma_mode} {p.alma_min:g}% ({p.alma_bars})")
    if p.cmo_mode != "off":
        parts.append(f"CMO {p.cmo_mode} {p.cmo_min:g} ({p.cmo_bars})")
    if p.yz_mode != "off":
        parts.append(f"Yang-Zhang ratio {p.yz_mode} {p.yz_ratio:g} ({p.yz_short}/{p.yz_long})")
    if p.variance_ratio_mode != "off":
        parts.append(f"Variance ratio {p.variance_ratio_mode} {p.variance_ratio_min:g} ({p.variance_ratio_bars}/{p.variance_ratio_step})")
    if p.mcginley_mode != "off":
        parts.append(f"McGinley slope {p.mcginley_mode} {p.mcginley_min:g}% ({p.mcginley_bars})")
    if p.cyclicals_mode != "off":
        parts.append(f"Cyclicals {p.cyclicals_mode.replace('_', ' ')} SMA({p.cyclicals_days})")
    if p.energy_health_mode != "off":
        parts.append(f"Energy/health {p.energy_health_mode.replace('_', ' ')} SMA({p.energy_health_days})")
    if p.breakeven_mode != "off":
        parts.append(f"Breakeven {p.breakeven_mode.replace('_', ' ')} SMA({p.breakeven_days})")
    if p.gdx_mode != "off":
        parts.append(f"GDX {p.gdx_mode.replace('_', ' ')} SMA({p.gdx_days})")
    if p.ewg_mode != "off":
        parts.append(f"EWG {p.ewg_mode.replace('_', ' ')} SMA({p.ewg_days})")
    if p.turn_of_month_mode != "off":
        parts.append(f"Turn of month {p.turn_of_month_mode} ({p.turn_of_month_days})")
    if p.ha_mode != "off":
        parts.append(f"Heikin-Ashi {p.ha_mode}")
    if p.cks_mode != "off":
        parts.append(f"Chande Kroll stop {p.cks_mode} ({p.cks_bars}/{p.cks_atr}/{p.cks_mult:g})")
    if p.zlema_mode != "off":
        parts.append(f"ZLEMA slope {p.zlema_mode} {p.zlema_min:g}% ({p.zlema_bars})")
    if p.laguerre_mode != "off":
        parts.append(f"Laguerre RSI {p.laguerre_mode} {p.laguerre_min:g} ({p.laguerre_gamma:g})")
    if p.vol_osc_mode != "off":
        parts.append(f"Volume oscillator {p.vol_osc_mode} {p.vol_osc_min:g}% ({p.vol_osc_short}/{p.vol_osc_long})")
    if p.ad_mode != "off":
        parts.append(f"A/D slope {p.ad_mode} {p.ad_min:g}% ({p.ad_bars})")
    if p.value_growth_mode != "off":
        parts.append(f"Value/growth {p.value_growth_mode.replace('_', ' ')} SMA({p.value_growth_days})")
    if p.nasdaq_mode != "off":
        parts.append(f"Nasdaq/SPX {p.nasdaq_mode.replace('_', ' ')} SMA({p.nasdaq_days})")
    if p.credit_ratio_mode != "off":
        parts.append(f"Credit ratio {p.credit_ratio_mode.replace('_', ' ')} SMA({p.credit_ratio_days})")
    if p.xbi_mode != "off":
        parts.append(f"XBI {p.xbi_mode.replace('_', ' ')} SMA({p.xbi_days})")
    if p.kre_mode != "off":
        parts.append(f"KRE {p.kre_mode.replace('_', ' ')} SMA({p.kre_days})")
    if p.presidential_mode != "off":
        parts.append(f"Presidential {p.presidential_mode} year {p.presidential_year}")
    if p.pivot_mode != "off":
        parts.append(f"Pivot {p.pivot_mode} {p.pivot_level.upper()}")
    if p.orb_mode != "off":
        parts.append(f"Opening range {p.orb_mode}")
    if p.nvi_mode != "off":
        parts.append(f"NVI slope {p.nvi_mode} {p.nvi_min:g}% ({p.nvi_bars})")
    if p.pvi_mode != "off":
        parts.append(f"PVI slope {p.pvi_mode} {p.pvi_min:g}% ({p.pvi_bars})")
    if p.avwap_mode != "off":
        parts.append(f"Anchored VWAP {p.avwap_mode} {p.avwap_min:g}%")
    if p.darvas_mode != "off":
        parts.append(f"Darvas box {p.darvas_mode} ({p.darvas_bars})")
    if p.moon_mode != "off":
        parts.append(f"Moon {p.moon_mode} {p.moon_phase} ({p.moon_days})")
    if p.xlc_mode != "off":
        parts.append(f"XLC/SPX {p.xlc_mode.replace('_', ' ')} SMA({p.xlc_days})")
    if p.xli_mode != "off":
        parts.append(f"XLI/SPX {p.xli_mode.replace('_', ' ')} SMA({p.xli_days})")
    if p.xlb_mode != "off":
        parts.append(f"XLB/SPX {p.xlb_mode.replace('_', ' ')} SMA({p.xlb_days})")
    if p.ibit_mode != "off":
        parts.append(f"IBIT {p.ibit_mode.replace('_', ' ')} SMA({p.ibit_days})")
    if p.vnq_mode != "off":
        parts.append(f"VNQ/SPX {p.vnq_mode.replace('_', ' ')} SMA({p.vnq_days})")
    if p.frama_mode != "off":
        parts.append(f"FRAMA slope {p.frama_mode} 0 ({p.frama_bars})")
    if p.ppo_mode != "off":
        parts.append(f"PPO hist {p.ppo_mode} 0 ({p.ppo_fast}/{p.ppo_slow}/{p.ppo_signal})")
    if p.smi_mode != "off":
        parts.append(f"SMI {p.smi_mode} {p.smi_min:g} ({p.smi_bars}/{p.smi_smooth})")
    if p.pfe_mode != "off":
        parts.append(f"PFE {p.pfe_mode} {p.pfe_min:g} ({p.pfe_bars})")
    if p.renko_mode != "off":
        parts.append(f"Renko {p.renko_mode} ({p.renko_atr:g} ATR)")
    if p.cfo_mode != "off":
        parts.append(f"CFO {p.cfo_mode} {p.cfo_min:g}% ({p.cfo_bars})")
    if p.opex_mode != "off":
        parts.append(f"OpEx week {p.opex_mode}")
    if p.soxx_mode != "off":
        parts.append(f"SOXX/SPX {p.soxx_mode.replace('_', ' ')} SMA({p.soxx_days})")
    if p.itb_mode != "off":
        parts.append(f"ITB/SPX {p.itb_mode.replace('_', ' ')} SMA({p.itb_days})")
    if p.xrt_mode != "off":
        parts.append(f"XRT/SPX {p.xrt_mode.replace('_', ' ')} SMA({p.xrt_days})")
    if p.ewz_mode != "off":
        parts.append(f"EWZ/SPX {p.ewz_mode.replace('_', ' ')} SMA({p.ewz_days})")
    if p.mara_mode != "off":
        parts.append(f"MARA {p.mara_mode.replace('_', ' ')} SMA({p.mara_days})")
    return " + " + " + ".join(parts) if parts else ""


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
