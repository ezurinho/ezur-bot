"""Deterministic attribution of the closed book and the skipped signals.

No AI and no prediction: plain counts and averages over the feature rows the
engine saved. The agent reads this summary; it never reads raw candles and
never computes a metric itself.

Every bucket reports the same columns: trades, win rate, expectancy in R,
profit factor, net, average MFE and MAE in R, what was left on the table
(``mfe_r - r``) and the share of the best move the exit kept. A bucket with
fewer than ``MIN_SAMPLE`` trades is shown but never named a lesson.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Callable

MIN_SAMPLE = 5
TOP_LIMIT = 3
NOTE = (
    "Counts and averages over the saved journal. Small samples are noise: "
    "a bucket needs at least 5 trades to be named a lesson."
)

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _round(value: float | None, places: int = 3) -> float | None:
    if value is None or not math.isfinite(value):
        return None
    return round(value, places)


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _bucket(value: Any, edges: tuple[float, float], names: tuple[str, str, str]) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number < edges[0]:
        return names[0]
    if number > edges[1]:
        return names[2]
    return names[1]


def _hour_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    hour = int(number) % 24
    if hour < 6:
        return "00-06 UTC"
    if hour < 12:
        return "06-12 UTC"
    if hour < 18:
        return "12-18 UTC"
    return "18-24 UTC"


def _hold_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number < 24:
        return "under 1 day"
    if number < 96:
        return "1 to 4 days"
    if number < 240:
        return "4 to 10 days"
    return "over 10 days"


def _funding_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number < -1.0:
        return "shorts pay"
    if number > 1.0:
        return "longs pay"
    return "near zero"


def _breadth_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number < 40.0:
        return "low"
    if number > 70.0:
        return "high"
    return "mid"


def _weekday(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    index = int(number)
    return WEEKDAYS[index] if 0 <= index <= 6 else "unknown"


def _month(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    index = int(number)
    return MONTHS[index - 1] if 1 <= index <= 12 else "unknown"


def _wick_bucket(f: dict[str, Any]) -> str:
    side = str(f.get("side") or "").lower()
    key = "upper_wick_pct" if side == "long" else "lower_wick_pct" if side == "short" else ""
    number = _finite(f.get(key)) if key else None
    if number is None:
        return "unknown"
    if number < 25.0:
        return "small"
    if number < 50.0:
        return "mid"
    return "big"


def _rsi_div_bucket(f: dict[str, Any]) -> str:
    kind = f.get("rsi_div_kind")
    gap = _finite(f.get("rsi_div_gap"))
    side = str(f.get("side") or "").lower()
    if kind not in ("high", "low") or gap is None:
        return "none"
    if side == "long" and kind == "high":
        return "bearish" if gap < 0 else "confirm"
    if side == "short" and kind == "low":
        return "bullish" if gap > 0 else "confirm"
    return "other"


def _funding_oi_bucket(f: dict[str, Any]) -> str:
    funding = _finite(f.get("funding_bps"))
    oi = _finite(f.get("oi_change_24h"))
    if funding is None or oi is None:
        return "unknown"
    if oi > 2.0 and funding > 3.0:
        return "crowded long"
    if oi > 2.0 and funding < -3.0:
        return "crowded short"
    return "calm"


def _day_bucket(value: Any) -> str:
    day = _finite(value)
    if day is None:
        return "unknown"
    if day <= 10:
        return "start"
    if day <= 20:
        return "mid"
    return "end"


def _streak_bucket(f: dict[str, Any]) -> str:
    streak = _finite(f.get("streak"))
    if streak is None:
        return "unknown"
    size = abs(streak)
    if size <= 0:
        return "none"
    if size <= 2:
        return "short"
    return "long"


def _text(value: Any, fallback: str = "unknown") -> str:
    text = str(value or "").strip()
    return text or fallback


def _sign_like(value: Any, middle: float) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number > middle:
        return "above"
    if number < middle:
        return "below"
    return "flat"


def _moon_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    phase = number % 1.0
    distance = min(phase, 1.0 - phase)
    if distance < 0.125:
        return "new"
    if abs(phase - 0.5) < 0.125:
        return "full"
    return "quarter"


def _opex_bucket(value: Any) -> str:
    if value is True:
        return "opex"
    if value is False:
        return "normal"
    return "unknown"


def _sign_bucket(value: Any) -> str:
    number = _finite(value)
    if number is None:
        return "unknown"
    if number > 0:
        return "above"
    if number < 0:
        return "below"
    return "flat"


# (key, label, reader). The reader turns one feature dict into a bucket name.
GROUPS: tuple[tuple[str, str, Callable[[dict[str, Any]], str]], ...] = (
    ("symbol", "coin", lambda f: _text(f.get("symbol"))),
    ("side", "side", lambda f: _text(f.get("side"))),
    ("exit_reason", "exit", lambda f: _text(f.get("exit_reason"))),
    ("weekday", "weekday", lambda f: _weekday(f.get("weekday"))),
    ("hour", "hour of day", lambda f: _hour_bucket(f.get("hour"))),
    ("month", "month", lambda f: _month(f.get("month"))),
    ("regime", "regime", lambda f: _text(f.get("regime"))),
    ("btc_trend", "BTC vs SMA200", lambda f: _text(f.get("btc_trend"))),
    ("btc_vol_bucket", "BTC volatility", lambda f: _text(f.get("btc_vol_bucket"))),
    (
        "atr_bucket",
        "ATR %",
        lambda f: _bucket(f.get("atr_pct"), (1.5, 3.0), ("low", "mid", "high")),
    ),
    ("adx_bucket", "ADX", lambda f: _bucket(f.get("adx"), (20.0, 30.0), ("weak", "mid", "strong"))),
    ("rsi_bucket", "RSI", lambda f: _bucket(f.get("rsi"), (40.0, 60.0), ("low", "mid", "high"))),
    ("funding_bucket", "funding", lambda f: _funding_bucket(f.get("funding_bps"))),
    (
        "correlation_bucket",
        "BTC correlation",
        lambda f: _bucket(f.get("correlation"), (0.5, 0.8), ("low", "mid", "high")),
    ),
    (
        "breakout_bucket",
        "breakout ATR",
        lambda f: _bucket(f.get("breakout_atr"), (0.25, 0.75), ("small", "mid", "big")),
    ),
    (
        "tide_bucket",
        "trend distance",
        lambda f: _bucket(f.get("tide_distance_pct"), (-5.0, 5.0), ("far below", "near", "far above")),
    ),
    ("hold_bucket", "hold time", lambda f: _hold_bucket(f.get("hold_hours"))),
    ("channel_side", "channel side", lambda f: _text(f.get("channel_side"))),
    (
        "volume_bucket",
        "volume",
        lambda f: _bucket(f.get("volume_ratio"), (0.8, 1.5), ("low", "normal", "high")),
    ),
    (
        "body_bucket",
        "close strength",
        lambda f: _bucket(f.get("body_position"), (0.4, 0.7), ("weak", "mid", "strong")),
    ),
    (
        "momentum_bucket",
        "30d momentum",
        lambda f: _bucket(f.get("momentum_30d_pct"), (-5.0, 5.0), ("down", "flat", "up")),
    ),
    ("breadth_bucket", "market breadth", lambda f: _breadth_bucket(f.get("breadth_pct"))),
    ("ethbtc_bucket", "ETH/BTC vs SMA200", lambda f: _text(f.get("ethbtc_regime"))),
    (
        "squeeze_bucket",
        "squeeze percentile",
        lambda f: _bucket(f.get("squeeze_pct"), (33.0, 66.0), ("low", "mid", "high")),
    ),
    (
        "xs_bucket",
        "cross-sectional momentum",
        lambda f: _bucket(f.get("xs_momentum_pct"), (33.0, 66.0), ("low", "mid", "high")),
    ),
    (
        "spx_corr_bucket",
        "SPX correlation",
        lambda f: _bucket(f.get("spx_corr"), (0.2, 0.5), ("low", "mid", "high")),
    ),
    ("dxy_bucket", "DXY vs SMA50", lambda f: _text(f.get("dxy_trend"))),
    (
        "stables_bucket",
        "stablecoin supply",
        lambda f: _bucket(f.get("stables_flow_30d"), (-1.0, 1.0), ("down", "flat", "up")),
    ),
    (
        "etf_bucket",
        "ETF flow",
        lambda f: _bucket(f.get("etf_flow_5d"), (-100.0, 100.0), ("outflow", "flat", "inflow")),
    ),
    (
        "oi_bucket",
        "BTC open interest 24h",
        lambda f: _bucket(f.get("oi_change_24h"), (-1.0, 1.0), ("down", "flat", "up")),
    ),
    (
        "oi_pct_bucket",
        "BTC open interest percentile",
        lambda f: _bucket(f.get("oi_percentile"), (33.0, 66.0), ("low", "mid", "high")),
    ),
    ("wick_bucket", "wick against the trade", lambda f: _wick_bucket(f)),
    ("rsi_div_bucket", "RSI divergence", lambda f: _rsi_div_bucket(f)),
    (
        "btc_corr_bucket",
        "BTC correlation 30d",
        lambda f: _bucket(f.get("btc_corr_30d"), (0.5, 0.8), ("low", "mid", "high")),
    ),
    (
        "eth_btc_corr_bucket",
        "BTC/ETH correlation 30d",
        lambda f: _bucket(f.get("eth_btc_corr_30d"), (0.5, 0.8), ("low", "mid", "high")),
    ),
    (
        "vol_rank_bucket",
        "relative volume",
        lambda f: _bucket(f.get("volume_rank"), (33.0, 66.0), ("low", "mid", "high")),
    ),
    (
        "dollar_vol_bucket",
        "dollar volume",
        lambda f: _bucket(f.get("dollar_volume_m"), (1.0, 10.0), ("thin", "mid", "deep")),
    ),
    ("funding_oi_bucket", "funding and open interest", lambda f: _funding_oi_bucket(f)),
    ("vix_bucket", "VIX", lambda f: _bucket(f.get("vix"), (15.0, 25.0), ("calm", "mid", "high"))),
    ("yield_bucket", "10-year yield vs SMA50", lambda f: _text(f.get("yield_trend"))),
    ("gold_bucket", "gold vs SMA200", lambda f: _text(f.get("gold_trend"))),
    (
        "basis_bucket",
        "BTC basis",
        lambda f: _bucket(f.get("basis_bps"), (2.0, 8.0), ("low", "mid", "high")),
    ),
    ("day_bucket", "day of month", lambda f: _day_bucket(f.get("day_of_month"))),
    ("streak_bucket", "close streak", lambda f: _streak_bucket(f)),
    (
        "high_dist_bucket",
        "distance from 365-day high",
        lambda f: _bucket(f.get("high_dist_pct"), (10.0, 30.0), ("near", "mid", "far")),
    ),
    ("obv_bucket", "OBV vs SMA20", lambda f: _text(f.get("obv_trend"))),
    (
        "taker_bucket",
        "taker buy/sell ratio",
        lambda f: _bucket(f.get("taker_ratio"), (0.8, 1.2), ("low", "mid", "high")),
    ),
    (
        "top_trader_bucket",
        "top trader long/short ratio",
        lambda f: _bucket(f.get("top_trader_ratio"), (1.2, 2.0), ("low", "mid", "high")),
    ),
    (
        "dvol_bucket",
        "BTC implied volatility",
        lambda f: _bucket(f.get("dvol"), (45.0, 70.0), ("low", "mid", "high")),
    ),
    (
        "curve_bucket",
        "10-year minus 3-month yield",
        lambda f: _bucket(f.get("yield_curve"), (0.0, 1.0), ("inverted", "flat", "steep")),
    ),
    ("credit_bucket", "credit HYG/LQD vs SMA50", lambda f: _text(f.get("credit_trend"))),
    ("copper_bucket", "copper/gold vs SMA50", lambda f: _text(f.get("copper_trend"))),
    ("spx_trend_bucket", "S&P 500 vs SMA200", lambda f: _text(f.get("spx_trend"))),
    (
        "alt_season_bucket",
        "alt/BTC 50-day",
        lambda f: _bucket(f.get("alt_season"), (-10.0, 10.0), ("btc season", "flat", "alt season")),
    ),
    (
        "dispersion_bucket",
        "30-day dispersion",
        lambda f: _bucket(f.get("dispersion"), (10.0, 20.0), ("low", "mid", "high")),
    ),
    (
        "vwap_bucket",
        "close vs 20-day VWAP",
        lambda f: _bucket(f.get("vwap_dist_pct"), (-5.0, 5.0), ("below", "near", "above")),
    ),
    ("macd_bucket", "MACD histogram", lambda f: _sign_bucket(f.get("macd_hist"))),
    (
        "stoch_bucket",
        "stochastic %K",
        lambda f: _bucket(f.get("stoch_k"), (20.0, 80.0), ("low", "mid", "high")),
    ),
    (
        "bb_bucket",
        "Bollinger %B",
        lambda f: _bucket(f.get("bb_pct_b"), (0.2, 0.8), ("low", "mid", "high")),
    ),
    ("mfi_bucket", "MFI", lambda f: _bucket(f.get("mfi"), (20.0, 80.0), ("low", "mid", "high"))),
    ("cci_bucket", "CCI", lambda f: _bucket(f.get("cci"), (-100.0, 100.0), ("low", "mid", "high"))),
    ("supertrend_bucket", "Supertrend", lambda f: _text(f.get("supertrend"))),
    ("ichi_bucket", "Ichimoku cloud", lambda f: _text(f.get("ichi_cloud"))),
    ("oil_bucket", "WTI oil vs SMA50", lambda f: _text(f.get("oil_trend"))),
    ("carry_bucket", "AUD/JPY vs SMA50", lambda f: _text(f.get("carry_trend"))),
    (
        "vix_term_bucket",
        "VIX/VIX3M",
        lambda f: _bucket(f.get("vix_term"), (0.9, 1.0), ("contango", "flat", "backwardation")),
    ),
    (
        "halving_bucket",
        "days since halving",
        lambda f: _bucket(f.get("halving_days"), (180.0, 540.0), ("early", "mid", "late")),
    ),
    ("psar_bucket", "Parabolic SAR", lambda f: _text(f.get("psar"))),
    (
        "keltner_bucket",
        "Keltner channel position",
        lambda f: _bucket(f.get("keltner_pct"), (0.2, 0.8), ("low", "mid", "high")),
    ),
    (
        "willr_bucket",
        "Williams %R",
        lambda f: _bucket(f.get("willr"), (-80.0, -20.0), ("low", "mid", "high")),
    ),
    ("roc_bucket", "rate of change", lambda f: _sign_bucket(f.get("roc"))),
    (
        "aroon_bucket",
        "Aroon oscillator",
        lambda f: _bucket(f.get("aroon"), (-50.0, 50.0), ("low", "mid", "high")),
    ),
    ("cmf_bucket", "Chaikin Money Flow", lambda f: _sign_bucket(f.get("cmf"))),
    ("ao_bucket", "Awesome Oscillator", lambda f: _sign_bucket(f.get("ao"))),
    (
        "parkinson_bucket",
        "Parkinson volatility",
        lambda f: _bucket(f.get("parkinson_vol"), (1.0, 2.0), ("low", "mid", "high")),
    ),
    ("move_bucket", "MOVE index vs SMA50", lambda f: _text(f.get("move_trend"))),
    ("skew_bucket", "SKEW index vs SMA50", lambda f: _text(f.get("skew_trend"))),
    ("rut_bucket", "Russell 2000 vs SMA200", lambda f: _text(f.get("rut_trend"))),
    ("arkk_bucket", "ARKK vs SMA50", lambda f: _text(f.get("arkk_trend"))),
    (
        "vortex_bucket",
        "Vortex oscillator",
        lambda f: _bucket(f.get("vortex"), (-0.2, 0.2), ("low", "mid", "high")),
    ),
    ("trix_bucket", "TRIX", lambda f: _sign_bucket(f.get("trix"))),
    ("klinger_bucket", "Klinger oscillator", lambda f: _sign_bucket(f.get("klinger"))),
    ("force_bucket", "Elder Force Index", lambda f: _sign_bucket(f.get("force"))),
    ("eom_bucket", "Ease of Movement", lambda f: _sign_bucket(f.get("eom"))),
    ("chandelier_bucket", "Chandelier exit", lambda f: _text(f.get("chandelier"))),
    (
        "efficiency_bucket",
        "Efficiency ratio",
        lambda f: _bucket(f.get("efficiency"), (0.3, 0.5), ("low", "mid", "high")),
    ),
    (
        "ulcer_bucket",
        "Ulcer index",
        lambda f: _bucket(f.get("ulcer"), (1.0, 3.0), ("low", "mid", "high")),
    ),
    ("eem_bucket", "EEM vs SMA50", lambda f: _text(f.get("eem_trend"))),
    ("wgmi_bucket", "WGMI vs SMA50", lambda f: _text(f.get("wgmi_trend"))),
    (
        "vix9d_bucket",
        "VIX9D/VIX",
        lambda f: _bucket(f.get("vix9d_ratio"), (0.9, 1.0), ("contango", "flat", "backwardation")),
    ),
    ("vvix_bucket", "VVIX vs SMA50", lambda f: _text(f.get("vvix_trend"))),
    ("ttm_bucket", "TTM squeeze", lambda f: _text(f.get("ttm"))),
    ("chaikin_osc_bucket", "Chaikin oscillator", lambda f: _sign_bucket(f.get("chaikin_osc"))),
    ("dpo_bucket", "Detrended price oscillator", lambda f: _sign_bucket(f.get("dpo"))),
    ("kst_bucket", "Know Sure Thing", lambda f: _sign_bucket(f.get("kst"))),
    (
        "mass_bucket",
        "Mass index",
        lambda f: _bucket(f.get("mass_index"), (25.0, 30.0), ("low", "mid", "high")),
    ),
    ("bop_bucket", "Balance of Power", lambda f: _sign_bucket(f.get("bop"))),
    ("fisher_bucket", "Fisher transform", lambda f: _sign_bucket(f.get("fisher"))),
    ("pvt_bucket", "Price Volume Trend", lambda f: _sign_bucket(f.get("pvt"))),
    ("realized_skew_bucket", "Realized skew", lambda f: _sign_bucket(f.get("realized_skew"))),
    ("vrp_bucket", "Variance risk premium", lambda f: _sign_bucket(f.get("vrp"))),
    ("tlt_bucket", "TLT vs SMA50", lambda f: _text(f.get("tlt_trend"))),
    ("autocorr_bucket", "Return autocorrelation", lambda f: _sign_bucket(f.get("autocorr"))),
    (
        "hurst_bucket",
        "Hurst exponent",
        lambda f: _bucket(f.get("hurst"), (0.45, 0.55), ("low", "mid", "high")),
    ),
    (
        "entropy_bucket",
        "Return entropy",
        lambda f: _bucket(f.get("entropy"), (0.8, 0.95), ("low", "mid", "high")),
    ),
    (
        "gk_bucket",
        "Garman-Klass volatility",
        lambda f: _bucket(f.get("gk_vol"), (1.0, 2.5), ("low", "mid", "high")),
    ),
    ("rvi_bucket", "Relative Vigor Index", lambda f: _sign_bucket(f.get("rvi"))),
    (
        "cog_bucket",
        "Center of Gravity",
        lambda f: _bucket(f.get("cog"), (-5.6, -5.4), ("low", "mid", "high")),
    ),
    (
        "stochrsi_bucket",
        "Stochastic RSI",
        lambda f: _bucket(f.get("stochrsi_k"), (20.0, 80.0), ("low", "mid", "high")),
    ),
    (
        "zscore_bucket",
        "Z-score",
        lambda f: _bucket(f.get("zscore"), (-1.0, 1.0), ("low", "mid", "high")),
    ),
    ("hyg_bucket", "HYG vs SMA50", lambda f: _text(f.get("hyg_trend"))),
    ("slv_bucket", "SLV vs SMA50", lambda f: _text(f.get("slv_trend"))),
    ("smh_bucket", "SMH vs SMA50", lambda f: _text(f.get("smh_trend"))),
    ("usdjpy_bucket", "USDJPY vs SMA50", lambda f: _text(f.get("usdjpy_trend"))),
    (
        "vxn_bucket",
        "VXN/VIX",
        lambda f: _bucket(f.get("vxn_ratio"), (0.9, 1.0), ("low", "mid", "high")),
    ),
    ("elder_ray_bucket", "Elder Ray", lambda f: _sign_bucket(f.get("elder_bull"))),
    ("tsi_bucket", "True Strength Index", lambda f: _sign_bucket(f.get("tsi"))),
    (
        "stc_bucket",
        "Schaff Trend Cycle",
        lambda f: _bucket(f.get("stc"), (25.0, 75.0), ("low", "mid", "high")),
    ),
    (
        "connors_bucket",
        "Connors RSI",
        lambda f: _bucket(f.get("connors"), (30.0, 70.0), ("low", "mid", "high")),
    ),
    (
        "uo_bucket",
        "Ultimate Oscillator",
        lambda f: _bucket(f.get("uo"), (30.0, 70.0), ("low", "mid", "high")),
    ),
    ("kama_bucket", "KAMA slope", lambda f: _sign_bucket(f.get("kama"))),
    ("dbc_bucket", "DBC vs SMA50", lambda f: _text(f.get("dbc_trend"))),
    ("xle_bucket", "XLE vs SMA50", lambda f: _text(f.get("xle_trend"))),
    ("fxi_bucket", "FXI vs SMA50", lambda f: _text(f.get("fxi_trend"))),
    ("audjpy_bucket", "AUDJPY vs SMA50", lambda f: _text(f.get("audjpy_trend"))),
    ("jnk_bucket", "JNK vs SMA50", lambda f: _text(f.get("jnk_trend"))),
    ("xlu_bucket", "XLU vs SMA50", lambda f: _text(f.get("xlu_trend"))),
    ("twiggs_bucket", "Twiggs Money Flow", lambda f: _sign_like(f.get("twiggs"), 50.0)),
    ("bbw_bucket", "Bollinger bandwidth", lambda f: _bucket(f.get("bbw"), (4.0, 10.0), ("low", "mid", "high"))),
    ("donch_bucket", "Donchian width", lambda f: _bucket(f.get("donch_width"), (4.0, 10.0), ("low", "mid", "high"))),
    ("cvol_bucket", "Chaikin volatility", lambda f: _sign_bucket(f.get("cvol"))),
    ("bwmfi_bucket", "Market Facilitation Index", lambda f: _sign_bucket(f.get("bwmfi"))),
    ("vhf_bucket", "Vertical Horizontal Filter", lambda f: _bucket(f.get("vhf"), (0.3, 0.5), ("low", "mid", "high"))),
    ("mstr_bucket", "MSTR vs SMA50", lambda f: _text(f.get("mstr_trend"))),
    ("coin_bucket", "COIN vs SMA50", lambda f: _text(f.get("coin_trend"))),
    ("iwm_bucket", "IWM vs SMA50", lambda f: _text(f.get("iwm_trend"))),
    ("vgk_bucket", "VGK vs SMA50", lambda f: _text(f.get("vgk_trend"))),
    ("ung_bucket", "UNG vs SMA50", lambda f: _text(f.get("ung_trend"))),
    ("usdcad_bucket", "USDCAD vs SMA50", lambda f: _text(f.get("usdcad_trend"))),
    ("coppock_bucket", "Coppock curve", lambda f: _sign_bucket(f.get("coppock"))),
    ("impulse_bucket", "Elder Impulse", lambda f: _text(f.get("impulse"))),
    ("adxr_bucket", "ADX rating", lambda f: _bucket(f.get("adxr"), (20.0, 30.0), ("low", "mid", "high"))),
    ("t3_bucket", "T3 slope", lambda f: _sign_bucket(f.get("t3_slope"))),
    ("linreg_bucket", "Linear regression R2", lambda f: _bucket(f.get("linreg_r2"), (0.4, 0.7), ("low", "mid", "high"))),
    ("range_bucket", "Bar range ratio", lambda f: _bucket(f.get("range_ratio"), (0.8, 1.2), ("low", "mid", "high"))),
    ("xlf_bucket", "XLF vs SMA50", lambda f: _text(f.get("xlf_trend"))),
    ("xlk_bucket", "XLK vs SMA50", lambda f: _text(f.get("xlk_trend"))),
    ("lqd_bucket", "LQD vs SMA50", lambda f: _text(f.get("lqd_trend"))),
    ("gvz_bucket", "GVZ vs SMA50", lambda f: _text(f.get("gvz_trend"))),
    ("ewj_bucket", "EWJ vs SMA50", lambda f: _text(f.get("ewj_trend"))),
    ("xlp_bucket", "XLP vs SMA50", lambda f: _text(f.get("xlp_trend"))),
    ("hma_bucket", "HMA slope", lambda f: _sign_bucket(f.get("hma_slope"))),
    ("alma_bucket", "ALMA slope", lambda f: _sign_bucket(f.get("alma_slope"))),
    ("cmo_bucket", "Chande Momentum Oscillator", lambda f: _bucket(f.get("cmo"), (-50.0, 50.0), ("low", "mid", "high"))),
    ("yz_bucket", "Yang-Zhang vol ratio", lambda f: _bucket(f.get("yz_ratio"), (0.9, 1.1), ("low", "mid", "high"))),
    ("variance_ratio_bucket", "Variance ratio", lambda f: _bucket(f.get("variance_ratio"), (0.8, 1.2), ("low", "mid", "high"))),
    ("mcginley_bucket", "McGinley slope", lambda f: _sign_bucket(f.get("mcginley_slope"))),
    ("cyclicals_bucket", "Cyclicals vs defensives", lambda f: _text(f.get("cyclicals_trend"))),
    ("energy_health_bucket", "Energy vs health", lambda f: _text(f.get("energy_health_trend"))),
    ("breakeven_bucket", "Inflation breakeven", lambda f: _text(f.get("breakeven_trend"))),
    ("gdx_bucket", "GDX vs SMA50", lambda f: _text(f.get("gdx_trend"))),
    ("ewg_bucket", "EWG vs SMA50", lambda f: _text(f.get("ewg_trend"))),
    ("turn_of_month_bucket", "Turn of month", lambda f: "in" if f.get("turn_of_month") == 1 else ("out" if f.get("turn_of_month") == 0 else "unknown")),
    ("ha_bucket", "Heikin-Ashi candle", lambda f: _text(f.get("ha_trend"))),
    ("cks_bucket", "Chande Kroll stop", lambda f: _text(f.get("cks_state"))),
    ("zlema_bucket", "ZLEMA slope", lambda f: _sign_bucket(f.get("zlema_slope"))),
    ("laguerre_bucket", "Laguerre RSI", lambda f: _bucket(f.get("laguerre_rsi"), (0.2, 0.8), ("low", "mid", "high"))),
    ("vol_osc_bucket", "Volume oscillator", lambda f: _sign_bucket(f.get("vol_osc"))),
    ("ad_bucket", "A/D line slope", lambda f: _sign_bucket(f.get("ad_slope"))),
    ("value_growth_bucket", "Value vs growth", lambda f: _text(f.get("value_growth_trend"))),
    ("nasdaq_bucket", "Nasdaq vs S&P 500", lambda f: _text(f.get("nasdaq_trend"))),
    ("credit_ratio_bucket", "Credit risk ratio", lambda f: _text(f.get("credit_ratio_trend"))),
    ("xbi_bucket", "XBI vs SMA50", lambda f: _text(f.get("xbi_trend"))),
    ("kre_bucket", "KRE vs SMA50", lambda f: _text(f.get("kre_trend"))),
    ("presidential_bucket", "Presidential year", lambda f: _text(f.get("presidential_year"))),
    ("pivot_bucket", "Pivot state", lambda f: _text(f.get("pivot_state"))),
    ("orb_bucket", "Opening range", lambda f: _text(f.get("orb_state"))),
    ("nvi_bucket", "NVI slope", lambda f: _sign_bucket(f.get("nvi_slope"))),
    ("pvi_bucket", "PVI slope", lambda f: _sign_bucket(f.get("pvi_slope"))),
    ("avwap_bucket", "Anchored VWAP distance", lambda f: _bucket(f.get("avwap_dist"), (-1.0, 1.0), ("below", "near", "above"))),
    ("darvas_bucket", "Darvas box", lambda f: _text(f.get("darvas_state"))),
    ("moon_bucket", "Moon phase", lambda f: _moon_bucket(f.get("moon_phase"))),
    ("xlc_bucket", "XLC/SPX vs SMA50", lambda f: _text(f.get("xlc_trend"))),
    ("xli_bucket", "XLI/SPX vs SMA50", lambda f: _text(f.get("xli_trend"))),
    ("xlb_bucket", "XLB/SPX vs SMA50", lambda f: _text(f.get("xlb_trend"))),
    ("ibit_bucket", "IBIT vs SMA50", lambda f: _text(f.get("ibit_trend"))),
    ("vnq_bucket", "VNQ/SPX vs SMA50", lambda f: _text(f.get("vnq_trend"))),
    ("frama_bucket", "FRAMA slope", lambda f: _sign_bucket(f.get("frama_slope"))),
    ("ppo_bucket", "PPO histogram", lambda f: _sign_bucket(f.get("ppo_hist"))),
    ("smi_bucket", "SMI", lambda f: _bucket(f.get("smi"), (-40.0, 40.0), ("below", "mid", "above"))),
    ("pfe_bucket", "PFE", lambda f: _sign_bucket(f.get("pfe"))),
    ("renko_bucket", "Renko brick", lambda f: _text(f.get("renko_state"))),
    ("cfo_bucket", "Chande forecast oscillator", lambda f: _sign_bucket(f.get("cfo"))),
    ("opex_bucket", "Options expiration week", lambda f: _opex_bucket(f.get("opex_week"))),
    ("soxx_bucket", "SOXX/SPX vs SMA50", lambda f: _text(f.get("soxx_trend"))),
    ("itb_bucket", "ITB/SPX vs SMA50", lambda f: _text(f.get("itb_trend"))),
    ("xrt_bucket", "XRT/SPX vs SMA50", lambda f: _text(f.get("xrt_trend"))),
    ("ewz_bucket", "EWZ/SPX vs SMA50", lambda f: _text(f.get("ewz_trend"))),
    ("mara_bucket", "MARA vs SMA50", lambda f: _text(f.get("mara_trend"))),
)

SKIPPED_GROUPS: tuple[tuple[str, str, Callable[[dict[str, Any]], str]], ...] = (
    ("reason", "reason", lambda f: _text(f.get("reason"))),
    ("symbol", "coin", lambda f: _text(f.get("symbol"))),
    ("side", "side", lambda f: _text(f.get("side"))),
    ("regime", "regime", lambda f: _text(f.get("regime"))),
    ("weekday", "weekday", lambda f: _weekday(f.get("weekday"))),
    ("hour", "hour of day", lambda f: _hour_bucket(f.get("hour"))),
    ("adx_bucket", "ADX", lambda f: _bucket(f.get("adx"), (20.0, 30.0), ("weak", "mid", "strong"))),
    ("rsi_bucket", "RSI", lambda f: _bucket(f.get("rsi"), (40.0, 60.0), ("low", "mid", "high"))),
    ("atr_bucket", "ATR %", lambda f: _bucket(f.get("atr_pct"), (1.5, 3.0), ("low", "mid", "high"))),
    ("btc_trend", "BTC vs SMA200", lambda f: _text(f.get("btc_trend"))),
    ("funding_bucket", "funding", lambda f: _funding_bucket(f.get("funding_bps"))),
    ("breadth_bucket", "market breadth", lambda f: _breadth_bucket(f.get("breadth_pct"))),
    ("ethbtc_bucket", "ETH/BTC vs SMA200", lambda f: _text(f.get("ethbtc_regime"))),
)


def _stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    trades = len(rows)
    pnls = [row["pnl"] for row in rows]
    wins = [value for value in pnls if value > 0]
    losses = [value for value in pnls if value < 0]
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    rs = [row["r"] for row in rows if row["r"] is not None]
    mfe = [row["mfe_r"] for row in rows if row["mfe_r"] is not None]
    mae = [row["mae_r"] for row in rows if row["mae_r"] is not None]
    giveback = [row["giveback_r"] for row in rows if row["giveback_r"] is not None]
    pairs = [(row["r"], row["mfe_r"]) for row in rows if row["r"] is not None and row["mfe_r"] is not None]
    total_r = sum(r for r, _ in pairs)
    total_mfe = sum(m for _, m in pairs)
    profit_factor: float | None = None
    if gross_loss > 0:
        profit_factor = round(gross_win / gross_loss, 3)
    return {
        "trades": trades,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": round(len(wins) / trades, 4) if trades else None,
        "expectancy_r": _round(_mean(rs)),
        "profit_factor": profit_factor,
        "net": round(sum(pnls), 2),
        "avg_mfe_r": _round(_mean(mfe)),
        "avg_mae_r": _round(_mean(mae)),
        "left_on_table_r": _round(_mean(giveback)),
        "capture_pct": round(total_r / total_mfe * 100.0, 1) if pairs and total_mfe > 0 else None,
    }


def _row(trade: dict[str, Any], features: dict[str, Any], journal: dict[str, Any] | None) -> dict[str, Any]:
    entry = journal or {}
    tags = entry.get("tags") if isinstance(entry.get("tags"), list) else features.get("tags") or []
    note = str(entry.get("note") or features.get("note") or "")
    merged = {
        **features,
        "symbol": features.get("symbol") or trade.get("symbol"),
        "side": features.get("side") or trade.get("side"),
        "exit_reason": features.get("exit_reason") or trade.get("exit_reason"),
        "tags": [str(tag) for tag in tags],
        "note": note,
    }
    return {
        "trade_id": trade.get("id"),
        "pnl": _finite(trade.get("pnl_net")) or 0.0,
        "r": _finite(trade.get("r_multiple")),
        "mfe_r": _finite(features.get("mfe_r")),
        "mae_r": _finite(features.get("mae_r")),
        "giveback_r": _finite(features.get("giveback_r")),
        "capture": _finite(features.get("capture")),
        "features": merged,
    }


def _fallback_features(trade: dict[str, Any]) -> dict[str, Any]:
    """Old trades saved before the journal: the basics still count."""
    opened = None
    raw = trade.get("opened_ts")
    if isinstance(raw, str) and raw:
        try:
            opened = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            opened = None
    return {
        "symbol": trade.get("symbol"),
        "side": trade.get("side"),
        "exit_reason": trade.get("exit_reason"),
        "weekday": opened.weekday() if opened else None,
        "hour": opened.hour if opened else None,
        "month": opened.month if opened else None,
    }


def _line(label: str, stats: dict[str, Any]) -> str:
    parts = [f"{stats['trades']} trades"]
    if stats.get("win_rate") is not None:
        parts.append(f"{stats['win_rate'] * 100:.0f}% wins")
    if stats.get("expectancy_r") is not None:
        parts.append(f"{stats['expectancy_r']:+.2f} R each")
    if stats.get("profit_factor") is not None:
        parts.append(f"PF {stats['profit_factor']:.2f}")
    parts.append(f"net {stats['net']:+,.2f}")
    return f"{label}: " + ", ".join(parts)


def summarize_attribution(
    trades: list[dict[str, Any]],
    features: dict[int, dict[str, Any]],
    journal: dict[str, dict[str, Any]] | None = None,
    skipped: list[dict[str, Any]] | None = None,
    *,
    mode: str | None = None,
) -> dict[str, Any]:
    """Group the closed book and the skipped signals by every feature."""
    entries = journal or {}
    rows: list[dict[str, Any]] = []
    for trade in trades:
        ident = trade.get("id")
        feature = features.get(int(ident)) if ident is not None else None
        if not isinstance(feature, dict):
            feature = _fallback_features(trade)
        rows.append(_row(trade, feature, entries.get(str(ident))))
    overall = _stats(rows)
    groups: dict[str, dict[str, Any]] = {}
    for key, label, reader in GROUPS:
        buckets: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            buckets.setdefault(reader(row["features"]), []).append(row)
        groups[key] = {
            "label": label,
            "buckets": [
                {"key": name, "label": name, **_stats(items)}
                for name, items in sorted(buckets.items(), key=lambda item: (-len(item[1]), item[0]))
            ],
        }
    tag_buckets: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        for tag in row["features"].get("tags") or []:
            tag_buckets.setdefault(str(tag), []).append(row)
    groups["tag"] = {
        "label": "tag",
        "buckets": [
            {"key": name, "label": name, **_stats(items)}
            for name, items in sorted(tag_buckets.items(), key=lambda item: (-len(item[1]), item[0]))
        ],
    }
    noted = [row for row in rows if row["features"].get("note")]
    groups["note"] = {
        "label": "note",
        "buckets": [
            {"key": "with note", "label": "with note", **_stats(noted)},
            {"key": "no note", "label": "no note", **_stats([row for row in rows if not row["features"].get("note")])},
        ]
        if rows
        else [],
    }

    candidates: list[dict[str, Any]] = []
    for key, label, _reader in GROUPS:
        if key in ("hold_bucket", "exit_reason"):
            continue
        for bucket in groups[key]["buckets"]:
            if bucket["trades"] < MIN_SAMPLE or bucket["expectancy_r"] is None:
                continue
            candidates.append(
                {
                    "group": key,
                    "group_label": label,
                    "key": bucket["key"],
                    "label": f"{label}: {bucket['key']}",
                    "trades": bucket["trades"],
                    "win_rate": bucket["win_rate"],
                    "expectancy_r": bucket["expectancy_r"],
                    "profit_factor": bucket["profit_factor"],
                    "net": bucket["net"],
                    "left_on_table_r": bucket["left_on_table_r"],
                    "capture_pct": bucket["capture_pct"],
                    "line": _line(f"{label}: {bucket['key']}", bucket),
                }
            )
    wins = sorted(
        (item for item in candidates if item["expectancy_r"] > 0),
        key=lambda item: (-item["expectancy_r"], -item["trades"], item["label"]),
    )[:TOP_LIMIT]
    mistakes = sorted(
        (item for item in candidates if item["expectancy_r"] < -0.05 and item["net"] < 0),
        key=lambda item: (item["expectancy_r"], -item["trades"], item["label"]),
    )[:TOP_LIMIT]

    skipped_rows = [item for item in (skipped or []) if isinstance(item, dict)]
    skipped_features = [
        item.get("features") if isinstance(item.get("features"), dict) else item for item in skipped_rows
    ]
    skipped_groups: dict[str, dict[str, Any]] = {}
    for key, label, reader in SKIPPED_GROUPS:
        counts: dict[str, int] = {}
        for feature in skipped_features:
            name = reader(feature)
            counts[name] = counts.get(name, 0) + 1
        skipped_groups[key] = {
            "label": label,
            "buckets": [
                {"key": name, "label": name, "count": count}
                for name, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
            ],
        }
    skipped_top = [
        {
            "reason": bucket["key"],
            "count": bucket["count"],
            "line": f"{bucket['key']}: {bucket['count']} skipped",
        }
        for bucket in (skipped_groups.get("reason", {}).get("buckets") or [])[:TOP_LIMIT]
    ]
    return {
        "available": bool(rows or skipped_features),
        "generated_ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": mode,
        "trades": len(rows),
        "skipped": len(skipped_features),
        "overall": overall,
        "groups": groups,
        "top_wins": wins,
        "top_mistakes": mistakes,
        "skipped_groups": skipped_groups,
        "skipped_top": skipped_top,
        "note": NOTE,
    }


def build_attribution(store: Any, mode: str | None = None) -> dict[str, Any]:
    """Read the store and return the attribution summary."""
    trades = list(reversed(store.list_trades(limit=1_000_000, mode=mode)))
    feature_rows = store.list_trade_features("closed", limit=1_000_000)
    features: dict[int, dict[str, Any]] = {}
    for row in feature_rows:
        trade_id = row.get("trade_id")
        if trade_id is not None:
            features[int(trade_id)] = row.get("features") or {}
    journal = store.list_journal()
    skipped = store.list_trade_features("skipped", limit=1_000_000)
    return summarize_attribution(trades, features, journal, skipped, mode=mode)
