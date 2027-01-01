"""The native research agent: learns from the journal and proposes one evolution at a time.

The agent is deterministic and local. It reads:

- the attribution summary (counts and averages over the saved journal),
- the proposal memory (what was tried, what happened, what failed),
- the baseline bars (the 0.3.9 shipped numbers).

It never computes a metric: the attribution engine does the counts and the
gate does the backtests. The agent only writes hypotheses in plain JSON:
name, rule, params, why, expected.

Guardrails:

- at most ``MAX_PROPOSALS`` proposals per round (default 3),
- never touches risk settings or real money: only strategy params are proposed,
- every proposal is pre-registered before the gate runs,
- a signature already tried is never proposed again, and a family that failed
  twice is left alone,
- only a proposal that passes every gate bar is promoted; the rest is learned,
- every promotion saves a strategy version and can be rolled back.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import threading
import time
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from .agent_gate import (
    BASE_PARAMS,
    GATE_BARS,
    PRIOR_TRIALS,
    run_gate,
)
from .attribution import MIN_SAMPLE, WEEKDAYS, MONTHS, build_attribution
from .config import Settings, apply_settings, save_settings
from .strategy.registry import resolve_strategy

MAX_PROPOSALS = 4
DEFAULT_PROPOSALS = 3
MAX_FAMILY_FAILURES = 2
SCHEDULE_ENV = "EZUR_AGENT_SCHEDULE"
DEFAULT_SCHEDULE = "weekly"
SCHEDULE_MODES = ("off", "daily", "weekly")
SCHEDULE_HOUR_UTC = 6
HOUR_BUCKETS: dict[str, list[int]] = {
    "00-06 UTC": [0, 1, 2, 3, 4, 5],
    "06-12 UTC": [6, 7, 8, 9, 10, 11],
    "12-18 UTC": [12, 13, 14, 15, 16, 17],
    "18-24 UTC": [18, 19, 20, 21, 22, 23],
}
BARS_TEXT = (
    f"the 7-year CAGR above {GATE_BARS['cagr7_min']:.2f}% with drawdowns at or below "
    f"{GATE_BARS['closed_dd_max']:.2f}% / {GATE_BARS['marked_dd_max']:.2f}%"
)
NOTE = (
    "The agent reads the journal and the memory. The engine computes every number; "
    "the gate decides. Paper only: it never touches risk settings or real money."
)

_RUN_LOCK = threading.Lock()
_PROGRESS: dict[str, Any] = {"running": False, "stage": "", "detail": "", "started_ts": None}


# --------------------------------------------------------------------------- #
# signatures and expected effects
# --------------------------------------------------------------------------- #


def signature(params: dict[str, Any]) -> str:
    """Stable id of one full parameter set: the same idea has the same id."""
    canonical = json.dumps(params, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]


def family_of(params: dict[str, Any]) -> str:
    """The knob a parameter set turns, read from what differs from the baseline."""
    changed = {key for key, value in params.items() if BASE_PARAMS.get(key) != value}
    if "excluded_entry_weekdays" in changed:
        return "weekday_exclude"
    if "excluded_entry_months" in changed:
        return "month_exclude"
    if "excluded_entry_hours" in changed:
        return "hour_exclude"
    if "momentum_min" in changed or "momentum_days" in changed:
        return "momentum_min"
    if "breadth_min" in changed or "breadth_max" in changed:
        return "breadth"
    if "ethbtc_mode" in changed:
        return "ethbtc"
    if "vol_percentile_max" in changed or "vol_percentile_min" in changed:
        return "vol_percentile"
    if "squeeze_bars" in changed or "squeeze_max" in changed or "squeeze_min" in changed:
        return "squeeze"
    if "xs_momentum_days" in changed or "xs_momentum_min" in changed or "xs_mode" in changed:
        return "xs_momentum"
    if "spx_corr_max" in changed or "spx_corr_min" in changed or "spx_corr_days" in changed:
        return "spx_corr"
    if "dxy_mode" in changed or "dxy_days" in changed:
        return "dxy"
    if "stables_mode" in changed or "stables_days" in changed:
        return "stables"
    if "etf_mode" in changed or "etf_days" in changed:
        return "etf_flow"
    if "oi_change_max" in changed or "oi_percentile_max" in changed or "oi_percentile_min" in changed:
        return "oi"
    if "funding_max_bps" in changed:
        return "funding_extreme"
    if "wick_max" in changed:
        return "wick"
    if "rsi_div_bars" in changed or "rsi_div_min" in changed:
        return "rsi_divergence"
    if "btc_corr_max" in changed or "btc_corr_min" in changed or "btc_corr_days" in changed:
        return "btc_corr"
    if "eth_btc_corr_max" in changed or "eth_btc_corr_min" in changed or "eth_btc_corr_days" in changed:
        return "eth_btc_corr"
    if "vol_rank_min" in changed or "vol_rank_max" in changed or "vol_rank_bars" in changed:
        return "vol_rank"
    if "dollar_vol_min" in changed or "dollar_vol_bars" in changed:
        return "liquidity"
    if "funding_oi_bps" in changed or "funding_oi_change" in changed:
        return "funding_oi"
    if "entry_hours" in changed:
        return "hour_allow"
    if "entry_weekdays" in changed:
        return "weekday_allow"
    if "vix_max" in changed:
        return "vix"
    if "yield_mode" in changed or "yield_days" in changed:
        return "yields"
    if "gold_mode" in changed or "gold_days" in changed:
        return "gold"
    if "basis_bps_max" in changed:
        return "basis"
    if "excluded_entry_days" in changed:
        return "day_of_month"
    if "streak_max" in changed:
        return "streak"
    if "high_dist_max" in changed:
        return "high_distance"
    if "obv_mode" in changed or "obv_bars" in changed:
        return "obv"
    if "taker_mode" in changed or "taker_min" in changed:
        return "taker_flow"
    if "top_trader_mode" in changed or "top_trader_level" in changed:
        return "top_trader"
    if "dvol_max" in changed:
        return "dvol"
    if "curve_mode" in changed or "curve_min" in changed:
        return "yield_curve"
    if "credit_mode" in changed or "credit_days" in changed:
        return "credit"
    if "copper_mode" in changed or "copper_days" in changed:
        return "copper_gold"
    if "spx_mode" in changed or "spx_days" in changed:
        return "spx_trend"
    if "alt_mode" in changed or "alt_min" in changed or "alt_days" in changed:
        return "alt_season"
    if "dispersion_mode" in changed or "dispersion_min" in changed or "dispersion_days" in changed:
        return "dispersion"
    if "vwap_max" in changed or "vwap_bars" in changed:
        return "vwap"
    if "macd_mode" in changed or "macd_fast" in changed or "macd_slow" in changed or "macd_signal" in changed:
        return "macd"
    if "stoch_mode" in changed or "stoch_k" in changed or "stoch_d" in changed or "stoch_min" in changed or "stoch_max" in changed:
        return "stochastic"
    if "bb_mode" in changed or "bb_bars" in changed or "bb_k" in changed or "bb_min" in changed or "bb_max" in changed:
        return "bollinger"
    if "mfi_mode" in changed or "mfi_bars" in changed or "mfi_min" in changed or "mfi_max" in changed:
        return "mfi"
    if "cci_mode" in changed or "cci_bars" in changed or "cci_min" in changed or "cci_max" in changed:
        return "cci"
    if "supertrend_mode" in changed or "supertrend_bars" in changed or "supertrend_mult" in changed:
        return "supertrend"
    if "ichi_mode" in changed or "ichi_tenkan" in changed or "ichi_kijun" in changed or "ichi_senkou" in changed:
        return "ichimoku"
    if "oil_mode" in changed or "oil_days" in changed:
        return "oil_trend"
    if "carry_mode" in changed or "carry_days" in changed:
        return "carry"
    if "vix_term_mode" in changed or "vix_term_min" in changed:
        return "vix_term"
    if "halving_mode" in changed or "halving_days" in changed:
        return "halving"
    if "psar_mode" in changed or "psar_step" in changed or "psar_max" in changed:
        return "psar"
    if (
        "keltner_mode" in changed
        or "keltner_bars" in changed
        or "keltner_mult" in changed
        or "keltner_min" in changed
        or "keltner_max" in changed
    ):
        return "keltner"
    if "willr_mode" in changed or "willr_bars" in changed or "willr_min" in changed or "willr_max" in changed:
        return "williams_r"
    if "roc_mode" in changed or "roc_bars" in changed or "roc_min" in changed or "roc_max" in changed:
        return "roc"
    if "aroon_mode" in changed or "aroon_bars" in changed or "aroon_min" in changed:
        return "aroon"
    if "cmf_mode" in changed or "cmf_bars" in changed or "cmf_min" in changed or "cmf_max" in changed:
        return "cmf"
    if "ao_mode" in changed or "ao_fast" in changed or "ao_slow" in changed:
        return "awesome_oscillator"
    if (
        "parkinson_mode" in changed
        or "parkinson_bars" in changed
        or "parkinson_min" in changed
        or "parkinson_max" in changed
    ):
        return "parkinson"
    if "move_mode" in changed or "move_days" in changed:
        return "move_index"
    if "skew_mode" in changed or "skew_days" in changed:
        return "skew_index"
    if "rut_mode" in changed or "rut_days" in changed:
        return "russell_2000"
    if "arkk_mode" in changed or "arkk_days" in changed:
        return "arkk"
    if "vortex_mode" in changed or "vortex_bars" in changed or "vortex_min" in changed:
        return "vortex"
    if "trix_mode" in changed or "trix_bars" in changed or "trix_min" in changed:
        return "trix"
    if (
        "klinger_mode" in changed
        or "klinger_fast" in changed
        or "klinger_slow" in changed
        or "klinger_signal" in changed
        or "klinger_min" in changed
    ):
        return "klinger"
    if "force_mode" in changed or "force_bars" in changed or "force_min" in changed:
        return "force_index"
    if "eom_mode" in changed or "eom_bars" in changed or "eom_min" in changed:
        return "eom"
    if "chandelier_mode" in changed or "chandelier_bars" in changed or "chandelier_mult" in changed:
        return "chandelier"
    if "er_mode" in changed or "er_bars" in changed or "er_min" in changed or "er_max" in changed:
        return "efficiency_ratio"
    if "ulcer_mode" in changed or "ulcer_bars" in changed or "ulcer_min" in changed or "ulcer_max" in changed:
        return "ulcer"
    if "eem_mode" in changed or "eem_days" in changed:
        return "eem"
    if "wgmi_mode" in changed or "wgmi_days" in changed:
        return "wgmi"
    if "vix9d_mode" in changed or "vix9d_min" in changed:
        return "vix9d"
    if "vvix_mode" in changed or "vvix_days" in changed:
        return "vvix"
    if "ttm_mode" in changed or "ttm_bars" in changed or "ttm_k" in changed or "ttm_kc_mult" in changed:
        return "ttm_squeeze"
    if (
        "chaikin_mode" in changed
        or "chaikin_fast" in changed
        or "chaikin_slow" in changed
        or "chaikin_min" in changed
    ):
        return "chaikin_oscillator"
    if "dpo_mode" in changed or "dpo_bars" in changed or "dpo_min" in changed:
        return "dpo"
    if "kst_mode" in changed or "kst_signal" in changed or "kst_min" in changed:
        return "kst"
    if "mass_mode" in changed or "mass_bars" in changed or "mass_min" in changed or "mass_max" in changed:
        return "mass_index"
    if "bop_mode" in changed or "bop_bars" in changed or "bop_min" in changed:
        return "bop"
    if "fisher_mode" in changed or "fisher_bars" in changed or "fisher_min" in changed:
        return "fisher"
    if "pvt_mode" in changed or "pvt_bars" in changed or "pvt_min" in changed:
        return "pvt"
    if (
        "realized_skew_mode" in changed
        or "realized_skew_bars" in changed
        or "realized_skew_min" in changed
    ):
        return "realized_skew"
    if "vrp_mode" in changed or "vrp_days" in changed or "vrp_min" in changed:
        return "vrp"
    if "tlt_mode" in changed or "tlt_days" in changed:
        return "tlt"
    if "autocorr_mode" in changed or "autocorr_bars" in changed or "autocorr_min" in changed:
        return "autocorr"
    if "hurst_mode" in changed or "hurst_bars" in changed or "hurst_min" in changed or "hurst_max" in changed:
        return "hurst"
    if "entropy_mode" in changed or "entropy_bars" in changed or "entropy_min" in changed or "entropy_max" in changed:
        return "entropy"
    if "gk_mode" in changed or "gk_bars" in changed or "gk_min" in changed or "gk_max" in changed:
        return "gk"
    if "rvi_mode" in changed or "rvi_bars" in changed or "rvi_min" in changed:
        return "rvi"
    if "cog_mode" in changed or "cog_bars" in changed or "cog_min" in changed or "cog_max" in changed:
        return "cog"
    if (
        "stochrsi_mode" in changed
        or "stochrsi_bars" in changed
        or "stochrsi_min" in changed
        or "stochrsi_max" in changed
    ):
        return "stochrsi"
    if "zscore_mode" in changed or "zscore_bars" in changed or "zscore_min" in changed or "zscore_max" in changed:
        return "zscore"
    if "hyg_mode" in changed or "hyg_days" in changed:
        return "hyg"
    if "slv_mode" in changed or "slv_days" in changed:
        return "slv"
    if "smh_mode" in changed or "smh_days" in changed:
        return "smh"
    if "usdjpy_mode" in changed or "usdjpy_days" in changed:
        return "usdjpy"
    if "vxn_mode" in changed or "vxn_min" in changed:
        return "vxn"
    if "elder_ray_mode" in changed or "elder_ray_bars" in changed or "elder_ray_min" in changed:
        return "elder_ray"
    if "tsi_mode" in changed or "tsi_long" in changed or "tsi_short" in changed or "tsi_signal" in changed or "tsi_min" in changed:
        return "tsi"
    if "stc_mode" in changed or "stc_fast" in changed or "stc_slow" in changed or "stc_cycle" in changed or "stc_low" in changed or "stc_high" in changed:
        return "stc"
    if (
        "connors_mode" in changed
        or "connors_rsi_bars" in changed
        or "connors_streak_bars" in changed
        or "connors_rank_bars" in changed
        or "connors_min" in changed
        or "connors_max" in changed
    ):
        return "connors_rsi"
    if "uo_mode" in changed or "uo_short" in changed or "uo_mid" in changed or "uo_long" in changed or "uo_min" in changed:
        return "ultimate_oscillator"
    if "kama_mode" in changed or "kama_bars" in changed or "kama_fast" in changed or "kama_slow" in changed or "kama_min" in changed:
        return "kama"
    if "dbc_mode" in changed or "dbc_days" in changed:
        return "dbc"
    if "xle_mode" in changed or "xle_days" in changed:
        return "xle"
    if "fxi_mode" in changed or "fxi_days" in changed:
        return "fxi"
    if "audjpy_mode" in changed or "audjpy_days" in changed:
        return "audjpy"
    if "jnk_mode" in changed or "jnk_days" in changed:
        return "jnk"
    if "xlu_mode" in changed or "xlu_days" in changed:
        return "xlu"
    if "twiggs_mode" in changed or "twiggs_bars" in changed or "twiggs_min" in changed:
        return "twiggs"
    if "bbw_mode" in changed or "bbw_bars" in changed or "bbw_k" in changed or "bbw_min" in changed or "bbw_max" in changed:
        return "bbw"
    if "donch_mode" in changed or "donch_bars" in changed or "donch_min" in changed or "donch_max" in changed:
        return "donch"
    if "cvol_mode" in changed or "cvol_bars" in changed or "cvol_roc" in changed or "cvol_min" in changed or "cvol_max" in changed:
        return "cvol"
    if "bwmfi_mode" in changed or "bwmfi_bars" in changed or "bwmfi_min" in changed:
        return "bwmfi"
    if "vhf_mode" in changed or "vhf_bars" in changed or "vhf_min" in changed:
        return "vhf"
    if "mstr_mode" in changed or "mstr_days" in changed:
        return "mstr"
    if "coin_mode" in changed or "coin_days" in changed:
        return "coin"
    if "iwm_mode" in changed or "iwm_days" in changed:
        return "iwm"
    if "vgk_mode" in changed or "vgk_days" in changed:
        return "vgk"
    if "ung_mode" in changed or "ung_days" in changed:
        return "ung"
    if "usdcad_mode" in changed or "usdcad_days" in changed:
        return "usdcad"
    if "coppock_mode" in changed or "coppock_long" in changed or "coppock_short" in changed or "coppock_wma" in changed or "coppock_min" in changed:
        return "coppock"
    if "impulse_mode" in changed:
        return "impulse"
    if "adxr_mode" in changed or "adxr_period" in changed or "adxr_min" in changed:
        return "adxr"
    if "t3_mode" in changed or "t3_period" in changed or "t3_min" in changed:
        return "t3"
    if "linreg_mode" in changed or "linreg_bars" in changed or "linreg_r2_min" in changed:
        return "linreg"
    if "range_mode" in changed or "range_bars" in changed or "range_max" in changed:
        return "range"
    if "xlf_mode" in changed or "xlf_days" in changed:
        return "xlf"
    if "xlk_mode" in changed or "xlk_days" in changed:
        return "xlk"
    if "lqd_mode" in changed or "lqd_days" in changed:
        return "lqd"
    if "gvz_mode" in changed or "gvz_days" in changed:
        return "gvz"
    if "ewj_mode" in changed or "ewj_days" in changed:
        return "ewj"
    if "xlp_mode" in changed or "xlp_days" in changed:
        return "xlp"
    if "hma_mode" in changed or "hma_bars" in changed or "hma_min" in changed:
        return "hma"
    if "alma_mode" in changed or "alma_bars" in changed or "alma_offset" in changed or "alma_sigma" in changed or "alma_min" in changed:
        return "alma"
    if "cmo_mode" in changed or "cmo_bars" in changed or "cmo_min" in changed:
        return "cmo"
    if "yz_mode" in changed or "yz_short" in changed or "yz_long" in changed or "yz_ratio" in changed:
        return "yz_ratio"
    if "variance_ratio_mode" in changed or "variance_ratio_bars" in changed or "variance_ratio_step" in changed or "variance_ratio_min" in changed:
        return "variance_ratio"
    if "mcginley_mode" in changed or "mcginley_bars" in changed or "mcginley_min" in changed:
        return "mcginley"
    if "cyclicals_mode" in changed or "cyclicals_days" in changed:
        return "cyclicals"
    if "energy_health_mode" in changed or "energy_health_days" in changed:
        return "energy_health"
    if "breakeven_mode" in changed or "breakeven_days" in changed:
        return "breakeven"
    if "gdx_mode" in changed or "gdx_days" in changed:
        return "gdx"
    if "ewg_mode" in changed or "ewg_days" in changed:
        return "ewg"
    if "turn_of_month_mode" in changed or "turn_of_month_days" in changed:
        return "turn_of_month"
    if "ha_mode" in changed:
        return "ha"
    if "cks_mode" in changed or "cks_bars" in changed or "cks_atr" in changed or "cks_mult" in changed:
        return "cks"
    if "zlema_mode" in changed or "zlema_bars" in changed or "zlema_min" in changed:
        return "zlema"
    if "laguerre_mode" in changed or "laguerre_gamma" in changed or "laguerre_min" in changed:
        return "laguerre"
    if "vol_osc_mode" in changed or "vol_osc_short" in changed or "vol_osc_long" in changed or "vol_osc_min" in changed:
        return "vol_osc"
    if "ad_mode" in changed or "ad_bars" in changed or "ad_min" in changed:
        return "ad"
    if "value_growth_mode" in changed or "value_growth_days" in changed:
        return "value_growth"
    if "nasdaq_mode" in changed or "nasdaq_days" in changed:
        return "nasdaq"
    if "credit_ratio_mode" in changed or "credit_ratio_days" in changed:
        return "credit_ratio"
    if "xbi_mode" in changed or "xbi_days" in changed:
        return "xbi"
    if "kre_mode" in changed or "kre_days" in changed:
        return "kre"
    if "presidential_mode" in changed or "presidential_year" in changed:
        return "presidential"
    if "pivot_mode" in changed or "pivot_level" in changed:
        return "pivot"
    if "orb_mode" in changed:
        return "orb"
    if "nvi_mode" in changed or "nvi_bars" in changed or "nvi_min" in changed:
        return "nvi"
    if "pvi_mode" in changed or "pvi_bars" in changed or "pvi_min" in changed:
        return "pvi"
    if "avwap_mode" in changed or "avwap_min" in changed:
        return "avwap"
    if "darvas_mode" in changed or "darvas_bars" in changed:
        return "darvas"
    if "moon_mode" in changed or "moon_phase" in changed or "moon_days" in changed:
        return "moon"
    if "xlc_mode" in changed or "xlc_days" in changed:
        return "xlc"
    if "xli_mode" in changed or "xli_days" in changed:
        return "xli"
    if "xlb_mode" in changed or "xlb_days" in changed:
        return "xlb"
    if "ibit_mode" in changed or "ibit_days" in changed:
        return "ibit"
    if "vnq_mode" in changed or "vnq_days" in changed:
        return "vnq"
    if "frama_mode" in changed or "frama_bars" in changed:
        return "frama"
    if "ppo_mode" in changed or "ppo_fast" in changed or "ppo_slow" in changed or "ppo_signal" in changed:
        return "ppo"
    if "smi_mode" in changed or "smi_bars" in changed or "smi_smooth" in changed or "smi_min" in changed:
        return "smi"
    if "pfe_mode" in changed or "pfe_bars" in changed or "pfe_min" in changed:
        return "pfe"
    if "renko_mode" in changed or "renko_atr" in changed:
        return "renko"
    if "cfo_mode" in changed or "cfo_bars" in changed or "cfo_min" in changed:
        return "cfo"
    if "opex_mode" in changed:
        return "opex"
    if "soxx_mode" in changed or "soxx_days" in changed:
        return "soxx"
    if "itb_mode" in changed or "itb_days" in changed:
        return "itb"
    if "xrt_mode" in changed or "xrt_days" in changed:
        return "xrt"
    if "ewz_mode" in changed or "ewz_days" in changed:
        return "ewz"
    if "mara_mode" in changed or "mara_days" in changed:
        return "mara"
    if "rsi_min" in changed and "rsi_max" in changed:
        return "rsi_band"
    if "rsi_max" in changed:
        return "rsi_max"
    if "rsi_min" in changed:
        return "rsi_min"
    if "ma_sep_min" in changed or "ma_sep_fast" in changed:
        return "ma_sep"
    if "filter" in changed or "filter_days" in changed:
        return "filter"
    for key in (
        "adx_min",
        "adx_max",
        "atr_pct_max",
        "atr_pct_min",
        "atr_ratio_max",
        "max_breakout_atr",
        "min_breakout_atr",
        "trail_atr_k",
        "stop_atr",
        "channel",
        "filter_slope_bars",
        "long_only",
        "vol_mult",
        "vol_period",
        "body_min",
        "atr_period",
        "rsi_period",
        "stop_mode",
        "target_mode",
        "rr",
    ):
        if key in changed:
            return key
    return "other"


def _memory_family(item: dict[str, Any]) -> str:
    family = item.get("family")
    if family:
        return str(family)
    result = item.get("result") if isinstance(item.get("result"), dict) else {}
    return str(result.get("family") or "")


def _expected(statement: str, evidence: str) -> dict[str, Any]:
    return {
        "statement": statement,
        "direction": "higher 7-year CAGR with the same or lower drawdown",
        "evidence": evidence,
        "bars": {
            "cagr7_above": GATE_BARS["cagr7_min"],
            "closed_dd_at_most": GATE_BARS["closed_dd_max"],
            "marked_dd_at_most": GATE_BARS["marked_dd_max"],
            "trades_at_least": GATE_BARS["min_trades"],
            "net_without_best_above": GATE_BARS["robust_net_min"],
            "fresh_net_above": GATE_BARS["fresh_net_min"],
            "engine_match_pct": GATE_BARS["engine_match_pct"],
            "monte_carlo": "ruin at most 5%, losing year at most 10%, p95 drawdown at most 20%",
            "walk_forward": "at least 4 of 5 folds positive, out-of-sample PF at least 1.3",
            "multiple_testing": "deflated Sharpe at least 0.95 and Bonferroni p below 0.05 / trials",
        },
    }


def _bucket(attribution: dict[str, Any], group: str, key: str) -> dict[str, Any] | None:
    for bucket in (attribution.get("groups", {}).get(group, {}).get("buckets") or []):
        if bucket.get("key") == key:
            return bucket
    return None


def _negative(
    bucket: dict[str, Any] | None,
    *,
    min_trades: int = MIN_SAMPLE,
    max_expectancy: float = -0.05,
    max_net: float = 0.0,
) -> bool:
    if not bucket or int(bucket.get("trades") or 0) < min_trades:
        return False
    expectancy = bucket.get("expectancy_r")
    if expectancy is None or float(expectancy) > max_expectancy:
        return False
    return float(bucket.get("net") or 0.0) < max_net


def _line(bucket: dict[str, Any]) -> str:
    parts = [f"{bucket.get('trades', 0)} trades"]
    if bucket.get("win_rate") is not None:
        parts.append(f"{float(bucket['win_rate']) * 100:.0f}% wins")
    if bucket.get("expectancy_r") is not None:
        parts.append(f"{float(bucket['expectancy_r']):+.2f} R each")
    if bucket.get("profit_factor") is not None:
        parts.append(f"PF {float(bucket['profit_factor']):.2f}")
    parts.append(f"net {float(bucket.get('net') or 0.0):+,.2f}")
    return ", ".join(parts)


def _score(bucket: dict[str, Any], weight: float) -> float:
    expectancy = abs(float(bucket.get("expectancy_r") or 0.0))
    trades = int(bucket.get("trades") or 0)
    return round(expectancy * math.sqrt(max(1, trades)) * weight, 4)


def _candidate(
    family: str,
    name: str,
    rule: str,
    params: dict[str, Any],
    why: str,
    statement: str,
    score: float,
) -> dict[str, Any]:
    return {
        "family": family,
        "name": name,
        "rule": rule,
        "params": params,
        "why": why,
        "expected": _expected(statement, why),
        "score": score,
    }


# --------------------------------------------------------------------------- #
# the hypothesis catalog: every rule maps one attribution finding to one
# engine-supported strategy parameter. No risk settings, no new mechanisms.
# --------------------------------------------------------------------------- #


def rule_weekday(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = [int(day) for day in (base.get("excluded_entry_weekdays") or [])]
    for index, name in enumerate(WEEKDAYS):
        bucket = _bucket(attribution, "weekday", name)
        if not _negative(bucket) or index in current:
            continue
        assert bucket is not None
        params = {"excluded_entry_weekdays": sorted(set(current + [index]))}
        out.append(
            _candidate(
                "weekday_exclude",
                f"Skip {name} entries",
                f"No new entries that fill on {name} UTC (excluded_entry_weekdays adds {index}).",
                params,
                f"Entries opened on {name} lost money: {_line(bucket)}.",
                f"Skipping {name} entries raises {BARS_TEXT}.",
                _score(bucket, 10.0),
            )
        )
    return out


def rule_month(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = [int(month) for month in (base.get("excluded_entry_months") or [])]
    for index, name in enumerate(MONTHS):
        bucket = _bucket(attribution, "month", name)
        if not _negative(bucket) or (index + 1) in current:
            continue
        assert bucket is not None
        params = {"excluded_entry_months": sorted(set(current + [index + 1]))}
        out.append(
            _candidate(
                "month_exclude",
                f"Skip {name} entries",
                f"No new entries that fill in {name} UTC (excluded_entry_months adds {index + 1}).",
                params,
                f"Entries opened in {name} lost money: {_line(bucket)}.",
                f"Skipping {name} entries raises {BARS_TEXT}.",
                _score(bucket, 8.0),
            )
        )
    return out


def rule_hour(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = [int(hour) for hour in (base.get("excluded_entry_hours") or [])]
    for name, hours in HOUR_BUCKETS.items():
        bucket = _bucket(attribution, "hour", name)
        if not _negative(bucket):
            continue
        assert bucket is not None
        if all(hour in current for hour in hours):
            continue
        params = {"excluded_entry_hours": sorted(set(current + hours))}
        out.append(
            _candidate(
                "hour_exclude",
                f"Skip {name} entries",
                f"No new entries that fill between {name} (excluded_entry_hours adds {hours[0]}..{hours[-1]}).",
                params,
                f"Entries opened between {name} lost money: {_line(bucket)}.",
                f"Skipping {name} entries raises {BARS_TEXT}.",
                _score(bucket, 7.0),
            )
        )
    return out


def rule_adx_min(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = float(base.get("adx_min") or 0.0)
    weak = _bucket(attribution, "adx_bucket", "weak")
    mid = _bucket(attribution, "adx_bucket", "mid")
    if not _negative(weak):
        return out
    assert weak is not None
    targets = [target for target in (30.0, 35.0) if target > current]
    for target in targets:
        if target == 35.0 and not _negative(mid):
            continue
        out.append(
            _candidate(
                "adx_min",
                f"ADX floor {target:g}",
                f"Only take breakouts when ADX(14) is at least {target:g}.",
                {"adx_min": target},
                f"Weak ADX trades lost money: {_line(weak)}.",
                f"Raising the ADX floor to {target:g} raises {BARS_TEXT}.",
                _score(weak, 6.0),
            )
        )
    return out


def rule_adx_max(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = float(base.get("adx_max") or 0.0)
    strong = _bucket(attribution, "adx_bucket", "strong")
    if not _negative(strong):
        return out
    assert strong is not None
    for target in (40.0, 35.0):
        if current > 0 and target >= current:
            continue
        out.append(
            _candidate(
                "adx_max",
                f"ADX cap {target:g}",
                f"Skip breakouts when ADX(14) is above {target:g}.",
                {"adx_max": target},
                f"Strong ADX trades lost money: {_line(strong)}.",
                f"Capping ADX at {target:g} raises {BARS_TEXT}.",
                _score(strong, 5.0),
            )
        )
    return out


def rule_rsi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "rsi_bucket", "high")
    low = _bucket(attribution, "rsi_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (70.0, 75.0):
            out.append(
                _candidate(
                    "rsi_max",
                    f"RSI cap {target:g}",
                    f"Only take breakouts when RSI(14) is at most {target:g}.",
                    {"rsi_period": 14, "rsi_max": target},
                    f"High RSI trades lost money: {_line(high)}.",
                    f"Capping RSI at {target:g} raises {BARS_TEXT}.",
                    _score(high, 5.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (40.0, 45.0):
            out.append(
                _candidate(
                    "rsi_min",
                    f"RSI floor {target:g}",
                    f"Only take breakouts when RSI(14) is at least {target:g}.",
                    {"rsi_period": 14, "rsi_min": target},
                    f"Low RSI trades lost money: {_line(low)}.",
                    f"Raising the RSI floor to {target:g} raises {BARS_TEXT}.",
                    _score(low, 5.0),
                )
            )
    if _negative(high) and _negative(low):
        assert high is not None and low is not None
        out.append(
            _candidate(
                "rsi_band",
                "RSI band 40-70",
                "Only take breakouts when RSI(14) is between 40 and 70.",
                {"rsi_period": 14, "rsi_min": 40.0, "rsi_max": 70.0},
                f"Both RSI tails lost money: high {_line(high)}; low {_line(low)}.",
                f"Keeping RSI inside 40-70 raises {BARS_TEXT}.",
                _score(high, 4.0) + _score(low, 4.0),
            )
        )
    mid = _bucket(attribution, "rsi_bucket", "mid")
    if _negative(mid) and not _negative(high) and not _negative(low):
        assert mid is not None
        if high is not None and float(high.get("expectancy_r") or 0.0) > 0:
            out.append(
                _candidate(
                    "rsi_min",
                    "RSI floor 60",
                    "Only take breakouts when RSI(14) is at least 60: keep the strong momentum, skip the middle.",
                    {"rsi_period": 14, "rsi_min": 60.0},
                    f"Middle RSI trades lost money: {_line(mid)}; high RSI trades did well: {_line(high)}.",
                    f"Taking only strong RSI breakouts raises {BARS_TEXT}.",
                    _score(mid, 5.0),
                )
            )
    return out


def rule_atr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "atr_bucket", "high")
    low = _bucket(attribution, "atr_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (4.0, 3.0):
            out.append(
                _candidate(
                    "atr_pct_max",
                    f"ATR cap {target:g}%",
                    f"Skip entries when ATR(14) is above {target:g}% of the close.",
                    {"atr_pct_max": target},
                    f"High ATR trades lost money: {_line(high)}.",
                    f"Capping ATR at {target:g}% raises {BARS_TEXT}.",
                    _score(high, 5.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (1.0, 1.5):
            out.append(
                _candidate(
                    "atr_pct_min",
                    f"ATR floor {target:g}%",
                    f"Skip entries when ATR(14) is below {target:g}% of the close.",
                    {"atr_pct_min": target},
                    f"Quiet ATR trades lost money: {_line(low)}.",
                    f"Raising the ATR floor to {target:g}% raises {BARS_TEXT}.",
                    _score(low, 5.0),
                )
            )
    return out


def rule_breakout(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    big = _bucket(attribution, "breakout_bucket", "big")
    small = _bucket(attribution, "breakout_bucket", "small")
    if _negative(big):
        assert big is not None
        for target in (1.0, 1.5):
            out.append(
                _candidate(
                    "max_breakout_atr",
                    f"Breakout cap {target:g} ATR",
                    f"Skip entries when the close is more than {target:g} ATR beyond the channel edge.",
                    {"max_breakout_atr": target},
                    f"Extended breakouts lost money: {_line(big)}.",
                    f"Capping the breakout at {target:g} ATR raises {BARS_TEXT}.",
                    _score(big, 5.0),
                )
            )
    if _negative(small):
        assert small is not None
        for target in (0.25, 0.5):
            out.append(
                _candidate(
                    "min_breakout_atr",
                    f"Breakout floor {target:g} ATR",
                    f"Skip entries when the close is less than {target:g} ATR beyond the channel edge.",
                    {"min_breakout_atr": target},
                    f"Tiny breakouts lost money: {_line(small)}.",
                    f"Requiring {target:g} ATR beyond the edge raises {BARS_TEXT}.",
                    _score(small, 5.0),
                )
            )
    return out


def rule_trail(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    overall = attribution.get("overall") or {}
    capture = overall.get("capture_pct")
    left = overall.get("left_on_table_r")
    current = float(base.get("trail_atr_k") or 0.0)
    if capture is None or left is None or float(capture) >= 50.0 or float(left) <= 0.5:
        return out
    for target in (3.0, 3.5):
        if current > 0 and target >= current:
            continue
        out.append(
            _candidate(
                "trail_atr_k",
                f"Trailing stop {target:g} ATR",
                f"Trail the stop {target:g} ATR behind the best price instead of {current:g} ATR.",
                {"trail_atr_k": target},
                f"Exits left {float(left):.2f} R on the table on average: the book kept {float(capture):.0f}% of the best move.",
                f"A tighter trail keeps more of each move and raises {BARS_TEXT}.",
                round((50.0 - float(capture)) * 0.5 + float(left) * 10.0, 4),
            )
        )
    return out


def rule_stop(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    stop = _bucket(attribution, "exit_reason", "stop")
    current = float(base.get("stop_atr") or 0.0)
    if not _negative(stop, max_expectancy=-0.5):
        return out
    assert stop is not None
    for target in (3.5, 4.0):
        if current > 0 and target <= current:
            continue
        out.append(
            _candidate(
                "stop_atr",
                f"Stop {target:g} ATR",
                f"Place the initial stop {target:g} ATR from the entry instead of {current:g} ATR.",
                {"stop_atr": target},
                f"Stop exits lost money: {_line(stop)}.",
                f"A wider stop gives the trade room and raises {BARS_TEXT}.",
                _score(stop, 4.0),
            )
        )
    return out


def rule_channel(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = int(base.get("channel") or 30)
    big = _bucket(attribution, "breakout_bucket", "big")
    small = _bucket(attribution, "breakout_bucket", "small")
    if _negative(big) and current > 20:
        assert big is not None
        out.append(
            _candidate(
                "channel",
                "Channel 20 bars",
                "Use a 20-bar channel instead of 30: enter earlier, before the breakout is extended.",
                {"channel": 20},
                f"Extended breakouts lost money: {_line(big)}.",
                f"A shorter channel enters earlier and raises {BARS_TEXT}.",
                _score(big, 3.0),
            )
        )
    if _negative(small) and current < 40:
        assert small is not None
        out.append(
            _candidate(
                "channel",
                "Channel 40 bars",
                "Use a 40-bar channel instead of 30: only the bigger breakouts count.",
                {"channel": 40},
                f"Tiny breakouts lost money: {_line(small)}.",
                f"A longer channel skips tiny breakouts and raises {BARS_TEXT}.",
                _score(small, 3.0),
            )
        )
    return out


def rule_filter(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = int(base.get("filter") or 200)
    below = _bucket(attribution, "btc_trend", "below")
    above = _bucket(attribution, "btc_trend", "above")
    if _negative(below) and current < 300:
        assert below is not None
        for target in (300, 250):
            if target <= current:
                continue
            out.append(
                _candidate(
                    "filter",
                    f"Trend filter {target} bars",
                    f"Use a {target}-bar SMA as the trend filter instead of {current} bars.",
                    {"filter": target},
                    f"Trades with BTC below its SMA(200) lost money: {_line(below)}.",
                    f"A longer trend filter raises {BARS_TEXT}.",
                    _score(below, 3.0),
                )
            )
    if _negative(above) and current > 100:
        assert above is not None
        for target in (100, 150):
            if target >= current:
                continue
            out.append(
                _candidate(
                    "filter",
                    f"Trend filter {target} bars",
                    f"Use a {target}-bar SMA as the trend filter instead of {current} bars.",
                    {"filter": target},
                    f"Trades with BTC above its SMA(200) lost money: {_line(above)}.",
                    f"A shorter trend filter raises {BARS_TEXT}.",
                    _score(above, 3.0),
                )
            )
    return out


def rule_long_only(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if base.get("long_only"):
        return out
    short = _bucket(attribution, "side", "short")
    if not _negative(short):
        return out
    assert short is not None
    out.append(
        _candidate(
            "long_only",
            "Long only",
            "Take long breakouts only (long_only: true).",
            {"long_only": True},
            f"Short trades lost money: {_line(short)}.",
            f"Long-only raises {BARS_TEXT}.",
            _score(short, 4.0),
        )
    )
    return out


def rule_volume(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "volume_bucket", "low")
    if not _negative(low):
        return out
    assert low is not None
    for target in (1.0, 1.2):
        out.append(
            _candidate(
                "vol_mult",
                f"Volume filter {target:g}x",
                f"Only take breakouts when volume is at least {target:g} times its 20-bar average.",
                {"vol_period": 20, "vol_mult": target},
                f"Low volume breakouts lost money: {_line(low)}.",
                f"Requiring {target:g}x volume raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    return out


def rule_body(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    weak = _bucket(attribution, "body_bucket", "weak")
    if not _negative(weak):
        return out
    assert weak is not None
    for target in (0.5, 0.6):
        out.append(
            _candidate(
                "body_min",
                f"Close strength {target:g}",
                f"Only take breakouts when the close sits in the top {int(round((1 - target) * 100))}% of the bar range (body_min {target:g}).",
                {"body_min": target},
                f"Weak closes lost money: {_line(weak)}.",
                f"Requiring a stronger close raises {BARS_TEXT}.",
                _score(weak, 4.0),
            )
        )
    return out


def rule_momentum(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    current = float(base.get("momentum_min") or 0.0)
    current_days = int(base.get("momentum_days") or 0)
    down = _bucket(attribution, "momentum_bucket", "down")
    if not _negative(down):
        return out
    assert down is not None
    for target in (10.0, 20.0):
        if current_days == 30 and current >= target:
            continue
        out.append(
            _candidate(
                "momentum_min",
                f"30-day momentum filter {target:g}%",
                f"Only take a trade when the 30-day move agrees with it by at least {target:g}% (momentum_days 30, momentum_min {target:g}).",
                {"momentum_days": 30, "momentum_min": target},
                f"Entries after a 30-day drop lost money: {_line(down)}.",
                f"Requiring a 30-day move of at least {target:g}% in the trade direction raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
    return out


def rule_atr_ratio(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    """Quiet entries did much better: cap ATR against its 50-bar average."""
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "atr_bucket", "low")
    mid = _bucket(attribution, "atr_bucket", "mid")
    high = _bucket(attribution, "atr_bucket", "high")
    if not low or int(low.get("trades") or 0) < MIN_SAMPLE:
        return out
    low_exp = float(low.get("expectancy_r") or 0.0)
    others = [float(item.get("expectancy_r") or 0.0) for item in (mid, high) if item]
    if low_exp < 0.5 or not others or low_exp < 1.5 * max(others):
        return out
    for target in (1.0, 1.2):
        out.append(
            _candidate(
                "atr_ratio_max",
                f"ATR ratio cap {target:g}",
                f"Skip entries when ATR(14) is above {target:g} times its 50-bar average (atr_ratio_max {target:g}).",
                {"atr_ratio_max": target},
                f"Quiet ATR entries did much better: low ATR {_line(low)}; mid {_line(mid) if mid else 'n/a'}; high {_line(high) if high else 'n/a'}.",
                f"Skipping entries when ATR jumps above {target:g} times its average raises {BARS_TEXT}.",
                _score(low, 5.0),
            )
        )
    return out


def rule_filter_slope(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    """Entries far below the trend filter did worse: require the filter to slope the right way."""
    out: list[dict[str, Any]] = []
    far_below = _bucket(attribution, "tide_bucket", "far below")
    near = _bucket(attribution, "tide_bucket", "near")
    if not far_below or not near:
        return out
    if int(far_below.get("trades") or 0) < MIN_SAMPLE:
        return out
    far_exp = float(far_below.get("expectancy_r") or 0.0)
    near_exp = float(near.get("expectancy_r") or 0.0)
    if far_exp >= 0.25 or near_exp <= 0 or far_exp >= 0.6 * near_exp:
        return out
    for target in (10, 20):
        out.append(
            _candidate(
                "filter_slope_bars",
                f"Trend filter slope {target} bars",
                f"Only take a trade when the trend filter slopes the same way over the last {target} bars (filter_slope_bars {target}).",
                {"filter_slope_bars": target},
                f"Entries far below the trend filter did worse: {_line(far_below)} vs {_line(near)} near it.",
                f"Requiring the trend filter to slope the right way over {target} bars raises {BARS_TEXT}.",
                _score(far_below, 5.0),
            )
        )
    return out


def rule_long_only_weak(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    """Shorts did much worse than longs: take long breakouts only."""
    out: list[dict[str, Any]] = []
    if base.get("long_only"):
        return out
    short = _bucket(attribution, "side", "short")
    long = _bucket(attribution, "side", "long")
    if not short or not long:
        return out
    if int(short.get("trades") or 0) < MIN_SAMPLE or int(long.get("trades") or 0) < MIN_SAMPLE:
        return out
    short_exp = float(short.get("expectancy_r") or 0.0)
    long_exp = float(long.get("expectancy_r") or 0.0)
    if long_exp <= 0.3 or short_exp >= 0.2 or short_exp >= 0.4 * long_exp:
        return out
    out.append(
        _candidate(
            "long_only",
            "Long only",
            "Take long breakouts only (long_only: true).",
            {"long_only": True},
            f"Shorts did much worse than longs: {_line(short)} vs {_line(long)}.",
            f"Long-only raises {BARS_TEXT}.",
            _score(short, 4.0),
        )
    )
    return out


def rule_volume_weak(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    """Low volume breakouts did worse than high volume ones: require volume above its average."""
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "volume_bucket", "low")
    high = _bucket(attribution, "volume_bucket", "high")
    if not low or not high:
        return out
    if int(low.get("trades") or 0) < MIN_SAMPLE:
        return out
    low_exp = float(low.get("expectancy_r") or 0.0)
    high_exp = float(high.get("expectancy_r") or 0.0)
    if high_exp <= 0 or low_exp >= 0.3 or low_exp >= 0.75 * high_exp:
        return out
    for target in (1.0, 1.2):
        out.append(
            _candidate(
                "vol_mult",
                f"Volume filter {target:g}x",
                f"Only take breakouts when volume is at least {target:g} times its 20-bar average.",
                {"vol_period": 20, "vol_mult": target},
                f"Low volume breakouts did worse: {_line(low)} vs {_line(high)} on high volume.",
                f"Requiring {target:g}x volume raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    return out


def rule_breadth(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "breadth_bucket", "low")
    high = _bucket(attribution, "breadth_bucket", "high")
    current_min = float(base.get("breadth_min") or 0.0)
    current_max = float(base.get("breadth_max") or 0.0)
    if _negative(low):
        assert low is not None
        for target in (30.0, 50.0):
            if current_min >= target:
                continue
            out.append(
                _candidate(
                    "breadth",
                    f"Market breadth floor {target:g}%",
                    f"Only take a trade when at least {target:g}% of the coins sit above their SMA(200) (breadth_min {target:g}).",
                    {"breadth_min": target},
                    f"Entries when market breadth was low lost money: {_line(low)}.",
                    f"Requiring breadth of at least {target:g}% raises {BARS_TEXT}.",
                    _score(low, 5.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (70.0, 90.0):
            if current_max > 0 and current_max <= target:
                continue
            out.append(
                _candidate(
                    "breadth",
                    f"Market breadth cap {target:g}%",
                    f"Skip a trade when more than {target:g}% of the coins sit above their SMA(200) (breadth_max {target:g}).",
                    {"breadth_max": target},
                    f"Entries when market breadth was high lost money: {_line(high)}.",
                    f"Skipping entries above {target:g}% breadth raises {BARS_TEXT}.",
                    _score(high, 5.0),
                )
            )
    return out


def rule_ethbtc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ethbtc_bucket", "below")
    above = _bucket(attribution, "ethbtc_bucket", "above")
    current = str(base.get("ethbtc_mode") or "off")
    if _negative(below):
        assert below is not None
        for mode, name, rule in (
            ("longs_above", "Longs only when ETH/BTC is above its SMA(200)", "Only take long breakouts when ETH/BTC trades above its SMA(200) (ethbtc_mode longs_above)."),
            ("all_above", "All entries only when ETH/BTC is above its SMA(200)", "Only take a trade when ETH/BTC trades above its SMA(200) (ethbtc_mode all_above)."),
        ):
            if current == mode:
                continue
            out.append(
                _candidate(
                    "ethbtc",
                    name,
                    rule,
                    {"ethbtc_mode": mode},
                    f"Entries when ETH/BTC was below its SMA(200) lost money: {_line(below)}.",
                    f"Requiring ETH/BTC above its SMA(200) raises {BARS_TEXT}.",
                    _score(below, 5.0),
                )
            )
    if _negative(above):
        assert above is not None
        for mode, name, rule in (
            ("longs_below", "Longs only when ETH/BTC is below its SMA(200)", "Only take long breakouts when ETH/BTC trades below its SMA(200) (ethbtc_mode longs_below)."),
            ("all_below", "All entries only when ETH/BTC is below its SMA(200)", "Only take a trade when ETH/BTC trades below its SMA(200) (ethbtc_mode all_below)."),
        ):
            if current == mode:
                continue
            out.append(
                _candidate(
                    "ethbtc",
                    name,
                    rule,
                    {"ethbtc_mode": mode},
                    f"Entries when ETH/BTC was above its SMA(200) lost money: {_line(above)}.",
                    f"Requiring ETH/BTC below its SMA(200) raises {BARS_TEXT}.",
                    _score(above, 5.0),
                )
            )
    return out


def rule_squeeze(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "squeeze_bucket", "high")
    low = _bucket(attribution, "squeeze_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (30.0, 20.0):
            out.append(
                _candidate(
                    "squeeze",
                    f"Squeeze cap {target:g}",
                    f"Only take breakouts when the 20-bar range is in the lowest {target:g}% of the last 200 bars.",
                    {"squeeze_bars": 20, "squeeze_max": target},
                    f"Breakouts after an expanded range lost money: {_line(high)}.",
                    f"Taking only compressed breakouts raises {BARS_TEXT}.",
                    _score(high, 5.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (50.0, 70.0):
            out.append(
                _candidate(
                    "squeeze",
                    f"Squeeze floor {target:g}",
                    f"Only take breakouts when the 20-bar range is in the top {100 - target:g}% of the last 200 bars.",
                    {"squeeze_bars": 20, "squeeze_min": target},
                    f"Breakouts after a compressed range lost money: {_line(low)}.",
                    f"Taking only expanded breakouts raises {BARS_TEXT}.",
                    _score(low, 5.0),
                )
            )
    return out


def rule_xs_momentum(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "xs_bucket", "low")
    high = _bucket(attribution, "xs_bucket", "high")
    if _negative(low):
        assert low is not None
        for target in (50.0, 70.0):
            out.append(
                _candidate(
                    "xs_momentum",
                    f"Cross-sectional momentum top {target:g}%",
                    f"Only take longs in the top and shorts in the bottom of the 28 coins by 30-day return (min {target:g}%).",
                    {"xs_momentum_days": 30, "xs_momentum_min": target, "xs_mode": "with"},
                    f"Weak coins' breakouts lost money: {_line(low)}.",
                    f"Taking only the strong side raises {BARS_TEXT}.",
                    _score(low, 5.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (50.0, 70.0):
            out.append(
                _candidate(
                    "xs_momentum",
                    f"Cross-sectional momentum against top {target:g}%",
                    f"Only take longs in the bottom and shorts in the top of the 28 coins by 30-day return (min {target:g}%).",
                    {"xs_momentum_days": 30, "xs_momentum_min": target, "xs_mode": "against"},
                    f"Strong coins' breakouts lost money: {_line(high)}.",
                    f"Taking the other side raises {BARS_TEXT}.",
                    _score(high, 5.0),
                )
            )
    return out


def rule_spx_corr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "spx_corr_bucket", "high")
    low = _bucket(attribution, "spx_corr_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (0.5, 0.3):
            out.append(
                _candidate(
                    "spx_corr",
                    f"SPX correlation cap {target:g}",
                    f"Skip breakouts when the 30-day correlation with the S&P 500 is above {target:g}.",
                    {"spx_corr_days": 30, "spx_corr_max": target},
                    f"Trades when the coin moved with the S&P 500 lost money: {_line(high)}.",
                    f"Capping the SPX correlation at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (0.3, 0.5):
            out.append(
                _candidate(
                    "spx_corr",
                    f"SPX correlation floor {target:g}",
                    f"Skip breakouts when the 30-day correlation with the S&P 500 is below {target:g}.",
                    {"spx_corr_days": 30, "spx_corr_min": target},
                    f"Trades when the coin was decoupled from the S&P 500 lost money: {_line(low)}.",
                    f"Raising the SPX correlation floor to {target:g} raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    return out


def rule_dxy(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "dxy_bucket", "above")
    below = _bucket(attribution, "dxy_bucket", "below")
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "dxy",
                "Longs only with DXY below its SMA50",
                "Only take longs when the dollar index is below its 50-day average.",
                {"dxy_days": 50, "dxy_mode": "longs_below"},
                f"Trades when the dollar index was above its SMA50 lost money: {_line(above)}.",
                f"Taking longs only with a weak dollar raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
        out.append(
            _candidate(
                "dxy",
                "No entries with DXY above its SMA50",
                "Skip every entry when the dollar index is above its 50-day average.",
                {"dxy_days": 50, "dxy_mode": "all_below"},
                f"Trades when the dollar index was above its SMA50 lost money: {_line(above)}.",
                f"Taking entries only with a weak dollar raises {BARS_TEXT}.",
                _score(above, 3.5),
            )
        )
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "dxy",
                "Longs only with DXY above its SMA50",
                "Only take longs when the dollar index is above its 50-day average.",
                {"dxy_days": 50, "dxy_mode": "longs_above"},
                f"Trades when the dollar index was below its SMA50 lost money: {_line(below)}.",
                f"Taking longs only with a strong dollar raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "dxy",
                "No entries with DXY below its SMA50",
                "Skip every entry when the dollar index is below its 50-day average.",
                {"dxy_days": 50, "dxy_mode": "all_above"},
                f"Trades when the dollar index was below its SMA50 lost money: {_line(below)}.",
                f"Taking entries only with a strong dollar raises {BARS_TEXT}.",
                _score(below, 3.5),
            )
        )
    return out


def rule_stables(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    down = _bucket(attribution, "stables_bucket", "down")
    up = _bucket(attribution, "stables_bucket", "up")
    if _negative(down):
        assert down is not None
        out.append(
            _candidate(
                "stables",
                "Longs only while stablecoin supply grows",
                "Only take longs when the total stablecoin supply grew over 30 days.",
                {"stables_days": 30, "stables_mode": "longs_above"},
                f"Trades when the stablecoin supply shrank lost money: {_line(down)}.",
                f"Taking longs only while supply grows raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
        out.append(
            _candidate(
                "stables",
                "No entries while stablecoin supply shrinks",
                "Skip every entry when the total stablecoin supply fell over 30 days.",
                {"stables_days": 30, "stables_mode": "all_above"},
                f"Trades when the stablecoin supply shrank lost money: {_line(down)}.",
                f"Taking entries only while supply grows raises {BARS_TEXT}.",
                _score(down, 3.5),
            )
        )
    if _negative(up):
        assert up is not None
        out.append(
            _candidate(
                "stables",
                "Longs only while stablecoin supply shrinks",
                "Only take longs when the total stablecoin supply fell over 30 days.",
                {"stables_days": 30, "stables_mode": "longs_below"},
                f"Trades when the stablecoin supply grew lost money: {_line(up)}.",
                f"Taking longs only while supply shrinks raises {BARS_TEXT}.",
                _score(up, 4.0),
            )
        )
        out.append(
            _candidate(
                "stables",
                "No entries while stablecoin supply grows",
                "Skip every entry when the total stablecoin supply grew over 30 days.",
                {"stables_days": 30, "stables_mode": "all_below"},
                f"Trades when the stablecoin supply grew lost money: {_line(up)}.",
                f"Taking entries only while supply shrinks raises {BARS_TEXT}.",
                _score(up, 3.5),
            )
        )
    return out


def rule_etf(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    outflow = _bucket(attribution, "etf_bucket", "outflow")
    inflow = _bucket(attribution, "etf_bucket", "inflow")
    if _negative(outflow):
        assert outflow is not None
        out.append(
            _candidate(
                "etf_flow",
                "Longs only during ETF inflows",
                "Only take longs when the 5-day US spot Bitcoin ETF net flow is positive.",
                {"etf_days": 5, "etf_mode": "longs_above"},
                f"Trades during ETF outflows lost money: {_line(outflow)}.",
                f"Taking longs only during ETF inflows raises {BARS_TEXT}.",
                _score(outflow, 4.0),
            )
        )
        out.append(
            _candidate(
                "etf_flow",
                "No entries during ETF outflows",
                "Skip every entry when the 5-day US spot Bitcoin ETF net flow is negative.",
                {"etf_days": 5, "etf_mode": "all_above"},
                f"Trades during ETF outflows lost money: {_line(outflow)}.",
                f"Taking entries only during ETF inflows raises {BARS_TEXT}.",
                _score(outflow, 3.5),
            )
        )
    if _negative(inflow):
        assert inflow is not None
        out.append(
            _candidate(
                "etf_flow",
                "Longs only during ETF outflows",
                "Only take longs when the 5-day US spot Bitcoin ETF net flow is negative.",
                {"etf_days": 5, "etf_mode": "longs_below"},
                f"Trades during ETF inflows lost money: {_line(inflow)}.",
                f"Taking longs only during ETF outflows raises {BARS_TEXT}.",
                _score(inflow, 4.0),
            )
        )
        out.append(
            _candidate(
                "etf_flow",
                "No entries during ETF inflows",
                "Skip every entry when the 5-day US spot Bitcoin ETF net flow is positive.",
                {"etf_days": 5, "etf_mode": "all_below"},
                f"Trades during ETF inflows lost money: {_line(inflow)}.",
                f"Taking entries only during ETF outflows raises {BARS_TEXT}.",
                _score(inflow, 3.5),
            )
        )
    return out


def rule_oi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    up = _bucket(attribution, "oi_bucket", "up")
    high = _bucket(attribution, "oi_pct_bucket", "high")
    low = _bucket(attribution, "oi_pct_bucket", "low")
    if _negative(up):
        assert up is not None
        for target in (3.0, 5.0):
            out.append(
                _candidate(
                    "oi",
                    f"BTC open interest 24h cap {target:g}%",
                    f"Skip breakouts when BTC open interest rose more than {target:g}% in 24 hours.",
                    {"oi_change_max": target},
                    f"Trades when open interest jumped lost money: {_line(up)}.",
                    f"Capping the open interest jump at {target:g}% raises {BARS_TEXT}.",
                    _score(up, 4.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (90.0, 80.0):
            out.append(
                _candidate(
                    "oi",
                    f"BTC open interest percentile cap {target:g}",
                    f"Skip breakouts when BTC open interest is above the {target:g}th percentile of the last year.",
                    {"oi_percentile_max": target},
                    f"Trades when open interest was crowded lost money: {_line(high)}.",
                    f"Capping the open interest percentile at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "oi",
                "BTC open interest above its median",
                "Skip breakouts when BTC open interest is below the 50th percentile of the last year.",
                {"oi_percentile_min": 50.0},
                f"Trades when open interest was low lost money: {_line(low)}.",
                f"Taking only entries with open interest above its median raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    return out


def rule_funding_extreme(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    longs_pay = _bucket(attribution, "funding_bucket", "longs pay")
    shorts_pay = _bucket(attribution, "funding_bucket", "shorts pay")
    if _negative(longs_pay):
        assert longs_pay is not None
        for target in (3.0, 5.0):
            out.append(
                _candidate(
                    "funding_extreme",
                    f"Funding cap {target:g} bps",
                    f"Skip longs when the funding rate is above {target:g} bps and shorts when below minus {target:g} bps.",
                    {"funding_max_bps": target},
                    f"Trades when longs paid funding lost money: {_line(longs_pay)}.",
                    f"Capping extreme funding at {target:g} bps raises {BARS_TEXT}.",
                    _score(longs_pay, 4.0),
                )
            )
    if _negative(shorts_pay):
        assert shorts_pay is not None
        for target in (3.0, 5.0):
            out.append(
                _candidate(
                    "funding_extreme",
                    f"Funding cap {target:g} bps",
                    f"Skip longs when the funding rate is above {target:g} bps and shorts when below minus {target:g} bps.",
                    {"funding_max_bps": target},
                    f"Trades when shorts paid funding lost money: {_line(shorts_pay)}.",
                    f"Capping extreme funding at {target:g} bps raises {BARS_TEXT}.",
                    _score(shorts_pay, 4.0),
                )
            )
    return out


def rule_wick(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    big = _bucket(attribution, "wick_bucket", "big")
    if _negative(big):
        assert big is not None
        for target in (50.0, 35.0):
            out.append(
                _candidate(
                    "wick",
                    f"Wick cap {target:g}%",
                    f"Skip entries when the wick against the trade side is above {target:g}% of the bar range.",
                    {"wick_max": target},
                    f"Breakout bars with a long rejection wick lost money: {_line(big)}.",
                    f"Capping the rejection wick at {target:g}% raises {BARS_TEXT}.",
                    _score(big, 5.0),
                )
            )
    return out


def rule_rsi_divergence(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bearish = _bucket(attribution, "rsi_div_bucket", "bearish")
    bullish = _bucket(attribution, "rsi_div_bucket", "bullish")
    if _negative(bearish):
        assert bearish is not None
        for bars in (20, 10):
            out.append(
                _candidate(
                    "rsi_divergence",
                    f"Skip bearish RSI divergence over {bars} bars",
                    f"Skip longs when the bar makes a new high over the last {bars} bars but RSI(14) is lower than at the prior high.",
                    {"rsi_div_bars": bars},
                    f"Longs at a bearish RSI divergence lost money: {_line(bearish)}.",
                    f"Skipping bearish divergences raises {BARS_TEXT}.",
                    _score(bearish, 4.0),
                )
            )
    if _negative(bullish):
        assert bullish is not None
        for bars in (20, 10):
            out.append(
                _candidate(
                    "rsi_divergence",
                    f"Skip bullish RSI divergence over {bars} bars",
                    f"Skip shorts when the bar makes a new low over the last {bars} bars but RSI(14) is higher than at the prior low.",
                    {"rsi_div_bars": bars},
                    f"Shorts at a bullish RSI divergence lost money: {_line(bullish)}.",
                    f"Skipping bullish divergences raises {BARS_TEXT}.",
                    _score(bullish, 4.0),
                )
            )
    return out


def rule_btc_corr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "btc_corr_bucket", "high")
    low = _bucket(attribution, "btc_corr_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (0.8, 0.6):
            out.append(
                _candidate(
                    "btc_corr",
                    f"BTC correlation cap {target:g}",
                    f"Skip entries when the 30-day correlation with BTC is above {target:g}.",
                    {"btc_corr_days": 30, "btc_corr_max": target},
                    f"Trades when the coin moved with BTC lost money: {_line(high)}.",
                    f"Capping the BTC correlation at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (0.5, 0.7):
            out.append(
                _candidate(
                    "btc_corr",
                    f"BTC correlation floor {target:g}",
                    f"Skip entries when the 30-day correlation with BTC is below {target:g}.",
                    {"btc_corr_days": 30, "btc_corr_min": target},
                    f"Trades when the coin was decoupled from BTC lost money: {_line(low)}.",
                    f"Raising the BTC correlation floor to {target:g} raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    return out


def rule_eth_btc_corr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "eth_btc_corr_bucket", "high")
    low = _bucket(attribution, "eth_btc_corr_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (0.8, 0.6):
            out.append(
                _candidate(
                    "eth_btc_corr",
                    f"BTC/ETH correlation cap {target:g}",
                    f"Skip entries when the 30-day correlation between BTC and ETH is above {target:g}.",
                    {"eth_btc_corr_days": 30, "eth_btc_corr_max": target},
                    f"Trades when BTC and ETH moved as one lost money: {_line(high)}.",
                    f"Capping the BTC/ETH correlation at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (0.3, 0.5):
            out.append(
                _candidate(
                    "eth_btc_corr",
                    f"BTC/ETH correlation floor {target:g}",
                    f"Skip entries when the 30-day correlation between BTC and ETH is below {target:g}.",
                    {"eth_btc_corr_days": 30, "eth_btc_corr_min": target},
                    f"Trades when BTC and ETH moved apart lost money: {_line(low)}.",
                    f"Raising the BTC/ETH correlation floor to {target:g} raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    return out


def rule_vol_rank(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "vol_rank_bucket", "low")
    high = _bucket(attribution, "vol_rank_bucket", "high")
    if _negative(low):
        assert low is not None
        for target in (50.0, 33.0):
            out.append(
                _candidate(
                    "vol_rank",
                    f"Relative volume floor {target:g}%",
                    f"Only take breakouts when the bar volume is above the {target:g}th percentile of the last 200 bars.",
                    {"vol_rank_bars": 200, "vol_rank_min": target},
                    f"Breakouts on quiet volume lost money: {_line(low)}.",
                    f"Requiring relative volume above {target:g}% raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (90.0, 80.0):
            out.append(
                _candidate(
                    "vol_rank",
                    f"Relative volume cap {target:g}%",
                    f"Skip breakouts when the bar volume is above the {target:g}th percentile of the last 200 bars.",
                    {"vol_rank_bars": 200, "vol_rank_max": target},
                    f"Breakouts on volume spikes lost money: {_line(high)}.",
                    f"Capping relative volume at {target:g}% raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    return out


def rule_liquidity(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    thin = _bucket(attribution, "dollar_vol_bucket", "thin")
    if _negative(thin):
        assert thin is not None
        for target in (1.0, 2.0):
            out.append(
                _candidate(
                    "liquidity",
                    f"Dollar volume floor {target:g}M",
                    f"Skip entries when the median 50-bar dollar volume is below {target:g} million USDT.",
                    {"dollar_vol_bars": 50, "dollar_vol_min": target},
                    f"Breakouts in thin markets lost money: {_line(thin)}.",
                    f"Requiring at least {target:g}M of median dollar volume raises {BARS_TEXT}.",
                    _score(thin, 3.0),
                )
            )
    return out


def rule_funding_oi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    crowded_long = _bucket(attribution, "funding_oi_bucket", "crowded long")
    crowded_short = _bucket(attribution, "funding_oi_bucket", "crowded short")
    if _negative(crowded_long):
        assert crowded_long is not None
        for bps, change in ((3.0, 2.0), (5.0, 3.0)):
            out.append(
                _candidate(
                    "funding_oi",
                    f"Funding {bps:g} bps with open interest +{change:g}%",
                    f"Skip longs when the funding rate is above {bps:g} bps and BTC open interest grew more than {change:g}% in 24 hours.",
                    {"funding_oi_bps": bps, "funding_oi_change": change},
                    f"Longs when funding was high and open interest was rising lost money: {_line(crowded_long)}.",
                    f"Skipping crowded longs raises {BARS_TEXT}.",
                    _score(crowded_long, 4.0),
                )
            )
    if _negative(crowded_short):
        assert crowded_short is not None
        for bps, change in ((3.0, 2.0), (5.0, 3.0)):
            out.append(
                _candidate(
                    "funding_oi",
                    f"Funding -{bps:g} bps with open interest +{change:g}%",
                    f"Skip shorts when the funding rate is below minus {bps:g} bps and BTC open interest grew more than {change:g}% in 24 hours.",
                    {"funding_oi_bps": bps, "funding_oi_change": change},
                    f"Shorts when funding was negative and open interest was rising lost money: {_line(crowded_short)}.",
                    f"Skipping crowded shorts raises {BARS_TEXT}.",
                    _score(crowded_short, 4.0),
                )
            )
    return out


def rule_vix(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "vix_bucket", "high")
    if _negative(high):
        assert high is not None
        for target in (25.0, 20.0):
            out.append(
                _candidate(
                    "vix",
                    f"VIX cap {target:g}",
                    f"Skip entries when the VIX close is above {target:g}.",
                    {"vix_max": target},
                    f"Trades when the VIX was high lost money: {_line(high)}.",
                    f"Capping the VIX at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    return out


def rule_yield(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "yield_bucket", "above")
    below = _bucket(attribution, "yield_bucket", "below")
    if _negative(above):
        assert above is not None
        for days in (50, 100):
            out.append(
                _candidate(
                    "yields",
                    f"Only trade when the 10-year yield is below its SMA({days})",
                    f"Skip entries when the 10-year Treasury yield is above its SMA({days}).",
                    {"yield_mode": "all_below", "yield_days": days},
                    f"Trades when the 10-year yield was above its SMA lost money: {_line(above)}.",
                    f"Trading only below the yield SMA({days}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    if _negative(below):
        assert below is not None
        for days in (50, 100):
            out.append(
                _candidate(
                    "yields",
                    f"Only trade when the 10-year yield is above its SMA({days})",
                    f"Skip entries when the 10-year Treasury yield is below its SMA({days}).",
                    {"yield_mode": "all_above", "yield_days": days},
                    f"Trades when the 10-year yield was below its SMA lost money: {_line(below)}.",
                    f"Trading only above the yield SMA({days}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    return out


def rule_gold(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "gold_bucket", "above")
    below = _bucket(attribution, "gold_bucket", "below")
    if _negative(above):
        assert above is not None
        for days in (200, 100):
            out.append(
                _candidate(
                    "gold",
                    f"Only trade when gold is below its SMA({days})",
                    f"Skip entries when gold is above its SMA({days}).",
                    {"gold_mode": "all_below", "gold_days": days},
                    f"Trades when gold was above its SMA lost money: {_line(above)}.",
                    f"Trading only below the gold SMA({days}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    if _negative(below):
        assert below is not None
        for days in (200, 100):
            out.append(
                _candidate(
                    "gold",
                    f"Only trade when gold is above its SMA({days})",
                    f"Skip entries when gold is below its SMA({days}).",
                    {"gold_mode": "all_above", "gold_days": days},
                    f"Trades when gold was below its SMA lost money: {_line(below)}.",
                    f"Trading only above the gold SMA({days}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    return out


def rule_basis(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "basis_bucket", "high")
    low = _bucket(attribution, "basis_bucket", "low")
    if _negative(high):
        assert high is not None
        for target in (5.0, 3.0):
            out.append(
                _candidate(
                    "basis",
                    f"BTC basis cap {target:g} bps",
                    f"Skip longs when the BTC perp basis is above {target:g} bps.",
                    {"basis_bps_max": target},
                    f"Longs when the perp basis was high lost money: {_line(high)}.",
                    f"Capping the BTC basis at {target:g} bps raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        for target in (5.0, 3.0):
            out.append(
                _candidate(
                    "basis",
                    f"BTC basis floor -{target:g} bps",
                    f"Skip shorts when the BTC perp basis is below minus {target:g} bps.",
                    {"basis_bps_max": target},
                    f"Shorts when the perp basis was deeply negative lost money: {_line(low)}.",
                    f"Flooring the BTC basis at -{target:g} bps raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    return out


def rule_day_of_month(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    start = _bucket(attribution, "day_bucket", "start")
    end = _bucket(attribution, "day_bucket", "end")
    if _negative(start):
        assert start is not None
        for days in ([1, 2, 3], [1, 2, 3, 4, 5]):
            out.append(
                _candidate(
                    "day_of_month",
                    f"Skip the first {len(days)} days of the month",
                    f"Skip entries that fill on day {days[0]} to {days[-1]} of the month.",
                    {"excluded_entry_days": days},
                    f"Trades in the first days of the month lost money: {_line(start)}.",
                    f"Skipping the first {len(days)} days of the month raises {BARS_TEXT}.",
                    _score(start, 3.0),
                )
            )
    if _negative(end):
        assert end is not None
        for days in ([29, 30, 31], [28, 29, 30, 31]):
            out.append(
                _candidate(
                    "day_of_month",
                    f"Skip the last {len(days)} days of the month",
                    f"Skip entries that fill on day {days[0]} to {days[-1]} of the month.",
                    {"excluded_entry_days": days},
                    f"Trades in the last days of the month lost money: {_line(end)}.",
                    f"Skipping the last {len(days)} days of the month raises {BARS_TEXT}.",
                    _score(end, 3.0),
                )
            )
    return out


def rule_streak(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    long_streak = _bucket(attribution, "streak_bucket", "long")
    if _negative(long_streak):
        assert long_streak is not None
        for target in (3, 2):
            out.append(
                _candidate(
                    "streak",
                    f"Streak cap {target} bars",
                    f"Skip entries when the last {target} bars all closed in the trade direction.",
                    {"streak_max": target},
                    f"Trades after a long run of closes in the same direction lost money: {_line(long_streak)}.",
                    f"Capping the close streak at {target} bars raises {BARS_TEXT}.",
                    _score(long_streak, 4.0),
                )
            )
    return out


def rule_high_distance(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    far = _bucket(attribution, "high_dist_bucket", "far")
    if _negative(far):
        assert far is not None
        for target in (30.0, 20.0):
            out.append(
                _candidate(
                    "high_distance",
                    f"365-day high distance cap {target:g}%",
                    f"Skip longs when the close is more than {target:g}% below its 365-day high and shorts when more than {target:g}% above its 365-day low.",
                    {"high_dist_max": target},
                    f"Trades far from the 365-day extreme lost money: {_line(far)}.",
                    f"Capping the distance from the 365-day high at {target:g}% raises {BARS_TEXT}.",
                    _score(far, 4.0),
                )
            )
    return out


def rule_obv(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "obv_bucket", "above")
    below = _bucket(attribution, "obv_bucket", "below")
    if _negative(above):
        assert above is not None
        for bars in (20, 10):
            out.append(
                _candidate(
                    "obv",
                    f"Only trade when OBV is below its SMA({bars})",
                    f"Skip entries when on-balance volume is above its SMA({bars}).",
                    {"obv_mode": "below", "obv_bars": bars},
                    f"Trades when OBV was above its SMA lost money: {_line(above)}.",
                    f"Trading only below the OBV SMA({bars}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    if _negative(below):
        assert below is not None
        for bars in (20, 10):
            out.append(
                _candidate(
                    "obv",
                    f"Only trade when OBV is above its SMA({bars})",
                    f"Skip entries when on-balance volume is below its SMA({bars}).",
                    {"obv_mode": "above", "obv_bars": bars},
                    f"Trades when OBV was below its SMA lost money: {_line(below)}.",
                    f"Trading only above the OBV SMA({bars}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    return out


def rule_taker(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "taker_bucket", "low")
    mid = _bucket(attribution, "taker_bucket", "mid")
    high = _bucket(attribution, "taker_bucket", "high")
    if _negative(low):
        assert low is not None
        for target in (1.0, 0.9):
            out.append(
                _candidate(
                    "taker_flow",
                    f"Only trade when the taker buy/sell ratio is above {target:g}",
                    f"Skip entries when the taker buy/sell volume ratio is below {target:g}.",
                    {"taker_mode": "above", "taker_min": target},
                    f"Trades when the taker ratio was low lost money: {_line(low)}.",
                    f"Trading only above a taker ratio of {target:g} raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (1.0, 1.2):
            out.append(
                _candidate(
                    "taker_flow",
                    f"Only trade when the taker buy/sell ratio is below {target:g}",
                    f"Skip entries when the taker buy/sell volume ratio is above {target:g}.",
                    {"taker_mode": "below", "taker_min": target},
                    f"Trades when the taker ratio was high lost money: {_line(high)}.",
                    f"Trading only below a taker ratio of {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "taker_flow",
                "Taker buy/sell ratio confirms the trade",
                "Longs need a taker buy/sell ratio of at least 1; shorts need at most 1.",
                {"taker_mode": "confirm", "taker_min": 1.0},
                f"Trades when the taker ratio was mixed lost money: {_line(mid)}.",
                f"Trading only with the taker flow on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_top_trader(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "top_trader_bucket", "low")
    high = _bucket(attribution, "top_trader_bucket", "high")
    if _negative(high):
        assert high is not None
        for level in (2.0, 1.5):
            out.append(
                _candidate(
                    "top_trader",
                    f"Top trader long/short ratio cap {level:g}",
                    f"Skip longs when the top trader long/short ratio is above {level:g}.",
                    {"top_trader_mode": "longs_below", "top_trader_level": level},
                    f"Longs when top traders were crowded long lost money: {_line(high)}.",
                    f"Capping the top trader ratio at {level:g} for longs raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(low):
        assert low is not None
        for level in (1.2, 1.0):
            out.append(
                _candidate(
                    "top_trader",
                    f"Only take longs when the top trader long/short ratio is above {level:g}",
                    f"Skip longs when the top trader long/short ratio is below {level:g}.",
                    {"top_trader_mode": "longs_above", "top_trader_level": level},
                    f"Longs when top traders were not long lost money: {_line(low)}.",
                    f"Taking longs only above a top trader ratio of {level:g} raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    return out


def rule_dvol(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "dvol_bucket", "high")
    mid = _bucket(attribution, "dvol_bucket", "mid")
    if _negative(high):
        assert high is not None
        for target in (70.0, 60.0):
            out.append(
                _candidate(
                    "dvol",
                    f"DVOL cap {target:g}",
                    f"Skip entries when the BTC implied volatility (DVOL) close is above {target:g}.",
                    {"dvol_max": target},
                    f"Trades when implied volatility was high lost money: {_line(high)}.",
                    f"Capping DVOL at {target:g} raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "dvol",
                "DVOL cap 45",
                "Skip entries when the BTC implied volatility (DVOL) close is above 45.",
                {"dvol_max": 45.0},
                f"Trades when implied volatility was mid lost money: {_line(mid)}.",
                f"Capping DVOL at 45 raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_yield_curve(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    inverted = _bucket(attribution, "curve_bucket", "inverted")
    flat = _bucket(attribution, "curve_bucket", "flat")
    steep = _bucket(attribution, "curve_bucket", "steep")
    if _negative(inverted):
        assert inverted is not None
        for target in (0.0, -0.5):
            out.append(
                _candidate(
                    "yield_curve",
                    f"Only trade when the 10-year minus 3-month yield is above {target:g}",
                    f"Skip entries when the 10-year minus 3-month yield is below {target:g}.",
                    {"curve_mode": "all_above", "curve_min": target},
                    f"Trades when the yield curve was inverted lost money: {_line(inverted)}.",
                    f"Trading only above a curve of {target:g} raises {BARS_TEXT}.",
                    _score(inverted, 4.0),
                )
            )
    if _negative(flat):
        assert flat is not None
        out.append(
            _candidate(
                "yield_curve",
                "Only trade when the 10-year minus 3-month yield is above 0.5",
                "Skip entries when the 10-year minus 3-month yield is below 0.5.",
                {"curve_mode": "all_above", "curve_min": 0.5},
                f"Trades when the yield curve was flat lost money: {_line(flat)}.",
                f"Trading only above a curve of 0.5 raises {BARS_TEXT}.",
                _score(flat, 4.0),
            )
        )
    if _negative(steep):
        assert steep is not None
        out.append(
            _candidate(
                "yield_curve",
                "Only trade when the 10-year minus 3-month yield is below 1",
                "Skip entries when the 10-year minus 3-month yield is above 1.",
                {"curve_mode": "all_below", "curve_min": 1.0},
                f"Trades when the yield curve was steep lost money: {_line(steep)}.",
                f"Trading only below a curve of 1 raises {BARS_TEXT}.",
                _score(steep, 4.0),
            )
        )
    return out


def rule_credit(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "credit_bucket", "above")
    below = _bucket(attribution, "credit_bucket", "below")
    if _negative(below):
        assert below is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "credit",
                    f"Only trade when HYG/LQD is above its SMA({days})",
                    f"Skip entries when the HYG/LQD credit ratio is below its SMA({days}).",
                    {"credit_mode": "all_above", "credit_days": days},
                    f"Trades when credit was weak lost money: {_line(below)}.",
                    f"Trading only above the credit SMA({days}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    if _negative(above):
        assert above is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "credit",
                    f"Only trade when HYG/LQD is below its SMA({days})",
                    f"Skip entries when the HYG/LQD credit ratio is above its SMA({days}).",
                    {"credit_mode": "all_below", "credit_days": days},
                    f"Trades when credit was strong lost money: {_line(above)}.",
                    f"Trading only below the credit SMA({days}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    return out


def rule_copper_gold(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "copper_bucket", "above")
    below = _bucket(attribution, "copper_bucket", "below")
    if _negative(below):
        assert below is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "copper_gold",
                    f"Only trade when copper/gold is above its SMA({days})",
                    f"Skip entries when the copper/gold ratio is below its SMA({days}).",
                    {"copper_mode": "all_above", "copper_days": days},
                    f"Trades when copper/gold was weak lost money: {_line(below)}.",
                    f"Trading only above the copper/gold SMA({days}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    if _negative(above):
        assert above is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "copper_gold",
                    f"Only trade when copper/gold is below its SMA({days})",
                    f"Skip entries when the copper/gold ratio is above its SMA({days}).",
                    {"copper_mode": "all_below", "copper_days": days},
                    f"Trades when copper/gold was strong lost money: {_line(above)}.",
                    f"Trading only below the copper/gold SMA({days}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    return out


def rule_spx_trend(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "spx_trend_bucket", "above")
    below = _bucket(attribution, "spx_trend_bucket", "below")
    if _negative(below):
        assert below is not None
        for days in (200, 100):
            out.append(
                _candidate(
                    "spx_trend",
                    f"Only trade when the S&P 500 is above its SMA({days})",
                    f"Skip entries when the S&P 500 is below its SMA({days}).",
                    {"spx_mode": "all_above", "spx_days": days},
                    f"Trades when the S&P 500 was below its SMA lost money: {_line(below)}.",
                    f"Trading only above the S&P 500 SMA({days}) raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    if _negative(above):
        assert above is not None
        for days in (200, 100):
            out.append(
                _candidate(
                    "spx_trend",
                    f"Only trade when the S&P 500 is below its SMA({days})",
                    f"Skip entries when the S&P 500 is above its SMA({days}).",
                    {"spx_mode": "all_below", "spx_days": days},
                    f"Trades when the S&P 500 was above its SMA lost money: {_line(above)}.",
                    f"Trading only below the S&P 500 SMA({days}) raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    return out


def rule_alt_season(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    btc_season = _bucket(attribution, "alt_season_bucket", "btc season")
    alt_season = _bucket(attribution, "alt_season_bucket", "alt season")
    if _negative(btc_season):
        assert btc_season is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "alt_season",
                    f"Only trade when alts beat BTC over {days} days",
                    f"Skip entries when the equal-weight alt basket underperformed BTC over the last {days} days.",
                    {"alt_mode": "above", "alt_min": 0.0, "alt_days": days},
                    f"Trades when BTC beat the alts lost money: {_line(btc_season)}.",
                    f"Trading only in alt season over {days} days raises {BARS_TEXT}.",
                    _score(btc_season, 4.0),
                )
            )
    if _negative(alt_season):
        assert alt_season is not None
        for days in (50, 20):
            out.append(
                _candidate(
                    "alt_season",
                    f"Only trade when BTC beats alts over {days} days",
                    f"Skip entries when the equal-weight alt basket outperformed BTC over the last {days} days.",
                    {"alt_mode": "below", "alt_min": 0.0, "alt_days": days},
                    f"Trades when the alts beat BTC lost money: {_line(alt_season)}.",
                    f"Trading only in BTC season over {days} days raises {BARS_TEXT}.",
                    _score(alt_season, 4.0),
                )
            )
    return out


def rule_dispersion(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "dispersion_bucket", "low")
    high = _bucket(attribution, "dispersion_bucket", "high")
    if _negative(low):
        assert low is not None
        for target in (15.0, 10.0):
            out.append(
                _candidate(
                    "dispersion",
                    f"Only trade when the 30-day dispersion is above {target:g}%",
                    f"Skip entries when the 30-day cross-sectional dispersion is below {target:g}%.",
                    {"dispersion_mode": "above", "dispersion_min": target, "dispersion_days": 30},
                    f"Trades when the coins moved together lost money: {_line(low)}.",
                    f"Trading only above a dispersion of {target:g}% raises {BARS_TEXT}.",
                    _score(low, 4.0),
                )
            )
    if _negative(high):
        assert high is not None
        for target in (10.0, 20.0):
            out.append(
                _candidate(
                    "dispersion",
                    f"Only trade when the 30-day dispersion is below {target:g}%",
                    f"Skip entries when the 30-day cross-sectional dispersion is above {target:g}%.",
                    {"dispersion_mode": "below", "dispersion_min": target, "dispersion_days": 30},
                    f"Trades when the coins were very dispersed lost money: {_line(high)}.",
                    f"Trading only below a dispersion of {target:g}% raises {BARS_TEXT}.",
                    _score(high, 4.0),
                )
            )
    return out


def rule_vwap(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    above = _bucket(attribution, "vwap_bucket", "above")
    below = _bucket(attribution, "vwap_bucket", "below")
    if _negative(above):
        assert above is not None
        for target in (10.0, 5.0):
            out.append(
                _candidate(
                    "vwap",
                    f"Close within {target:g}% of the 20-day VWAP",
                    f"Skip longs when the close is more than {target:g}% above the 120-bar VWAP and shorts when more than {target:g}% below.",
                    {"vwap_max": target, "vwap_bars": 120},
                    f"Trades when the close was far above the VWAP lost money: {_line(above)}.",
                    f"Capping the distance from the VWAP at {target:g}% raises {BARS_TEXT}.",
                    _score(above, 4.0),
                )
            )
    if _negative(below):
        assert below is not None
        for target in (10.0, 5.0):
            out.append(
                _candidate(
                    "vwap",
                    f"Close within {target:g}% of the 20-day VWAP",
                    f"Skip longs when the close is more than {target:g}% above the 120-bar VWAP and shorts when more than {target:g}% below.",
                    {"vwap_max": target, "vwap_bars": 120},
                    f"Trades when the close was far below the VWAP lost money: {_line(below)}.",
                    f"Capping the distance from the VWAP at {target:g}% raises {BARS_TEXT}.",
                    _score(below, 4.0),
                )
            )
    return out




def rule_macd(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "macd_bucket", "below")
    above = _bucket(attribution, "macd_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "macd",
                "Only trade when the MACD histogram is above 0",
                "Skip entries when the MACD histogram (12, 26, 9) is below 0.",
                {"macd_mode": "above"},
                f"Trades when the MACD histogram was below 0 lost money: {_line(below)}.",
                f"Trading only when the MACD histogram is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "macd",
                "MACD confirms the trade",
                "Longs need the MACD histogram (12, 26, 9) above 0; shorts need it below 0.",
                {"macd_mode": "confirm"},
                f"Trades when the MACD histogram was below 0 lost money: {_line(below)}.",
                f"Trading only with the MACD histogram on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "macd",
                "Only trade when the MACD histogram is below 0",
                "Skip entries when the MACD histogram (12, 26, 9) is above 0.",
                {"macd_mode": "below"},
                f"Trades when the MACD histogram was above 0 lost money: {_line(above)}.",
                f"Trading only when the MACD histogram is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_stochastic(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "stoch_bucket", "low")
    mid = _bucket(attribution, "stoch_bucket", "mid")
    high = _bucket(attribution, "stoch_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "stochastic",
                "Only trade when stochastic %K is above 20",
                "Skip entries when the stochastic %K (14, 3) is below 20.",
                {"stoch_mode": "above", "stoch_min": 20.0},
                f"Trades when stochastic %K was low lost money: {_line(low)}.",
                f"Trading only above a stochastic %K of 20 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "stochastic",
                "Only trade when stochastic %K is below 80",
                "Skip entries when the stochastic %K (14, 3) is above 80.",
                {"stoch_mode": "below", "stoch_max": 80.0},
                f"Trades when stochastic %K was high lost money: {_line(high)}.",
                f"Trading only below a stochastic %K of 80 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "stochastic",
                "Stochastic confirms the trade",
                "Longs need stochastic %K above %D; shorts need %K below %D.",
                {"stoch_mode": "confirm"},
                f"Trades when stochastic %K was mid lost money: {_line(mid)}.",
                f"Trading only with the stochastic on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_bollinger(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "bb_bucket", "low")
    mid = _bucket(attribution, "bb_bucket", "mid")
    high = _bucket(attribution, "bb_bucket", "high")
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "bollinger",
                "Only trade when Bollinger %B is below 1",
                "Skip entries when the close is above the upper Bollinger band (20 bars, 2 sigma).",
                {"bb_mode": "below", "bb_max": 1.0},
                f"Trades when the close was above the upper band lost money: {_line(high)}.",
                f"Capping Bollinger %B at 1 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "bollinger",
                "Only trade when Bollinger %B is above 0",
                "Skip entries when the close is below the lower Bollinger band (20 bars, 2 sigma).",
                {"bb_mode": "above", "bb_min": 0.0},
                f"Trades when the close was below the lower band lost money: {_line(low)}.",
                f"Floors Bollinger %B at 0 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "bollinger",
                "Bollinger %B confirms the trade",
                "Longs need Bollinger %B at or above 0.5; shorts need it at or below 0.5.",
                {"bb_mode": "confirm"},
                f"Trades when Bollinger %B was mid lost money: {_line(mid)}.",
                f"Trading only with Bollinger %B on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_mfi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "mfi_bucket", "low")
    mid = _bucket(attribution, "mfi_bucket", "mid")
    high = _bucket(attribution, "mfi_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "mfi",
                "Only trade when MFI is above 20",
                "Skip entries when the Money Flow Index (14) is below 20.",
                {"mfi_mode": "above", "mfi_min": 20.0},
                f"Trades when MFI was low lost money: {_line(low)}.",
                f"Trading only above an MFI of 20 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "mfi",
                "Only trade when MFI is below 80",
                "Skip entries when the Money Flow Index (14) is above 80.",
                {"mfi_mode": "below", "mfi_max": 80.0},
                f"Trades when MFI was high lost money: {_line(high)}.",
                f"Trading only below an MFI of 80 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "mfi",
                "MFI confirms the trade",
                "Longs need MFI at or above 50; shorts need MFI at or below 50.",
                {"mfi_mode": "confirm"},
                f"Trades when MFI was mid lost money: {_line(mid)}.",
                f"Trading only with MFI on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_cci(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "cci_bucket", "low")
    mid = _bucket(attribution, "cci_bucket", "mid")
    high = _bucket(attribution, "cci_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "cci",
                "Only trade when CCI is above 0",
                "Skip entries when the CCI (20) is below 0.",
                {"cci_mode": "above", "cci_min": 0.0},
                f"Trades when CCI was low lost money: {_line(low)}.",
                f"Trading only above a CCI of 0 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "cci",
                "Only trade when CCI is below 100",
                "Skip entries when the CCI (20) is above 100.",
                {"cci_mode": "below", "cci_max": 100.0},
                f"Trades when CCI was high lost money: {_line(high)}.",
                f"Trading only below a CCI of 100 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "cci",
                "CCI confirms the trade",
                "Longs need CCI above 0; shorts need CCI below 0.",
                {"cci_mode": "confirm"},
                f"Trades when CCI was mid lost money: {_line(mid)}.",
                f"Trading only with CCI on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_supertrend(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    down = _bucket(attribution, "supertrend_bucket", "down")
    up = _bucket(attribution, "supertrend_bucket", "up")
    if _negative(down):
        assert down is not None
        out.append(
            _candidate(
                "supertrend",
                "Only trade when Supertrend is up",
                "Skip entries when the Supertrend (10, 3) points down.",
                {"supertrend_mode": "above"},
                f"Trades when Supertrend pointed down lost money: {_line(down)}.",
                f"Trading only when Supertrend points up raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
        out.append(
            _candidate(
                "supertrend",
                "Supertrend confirms the trade",
                "Longs need the Supertrend (10, 3) up; shorts need it down.",
                {"supertrend_mode": "confirm"},
                f"Trades when Supertrend pointed down lost money: {_line(down)}.",
                f"Trading only with Supertrend on the trade side raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
    if _negative(up):
        assert up is not None
        out.append(
            _candidate(
                "supertrend",
                "Only trade when Supertrend is down",
                "Skip entries when the Supertrend (10, 3) points up.",
                {"supertrend_mode": "below"},
                f"Trades when Supertrend pointed up lost money: {_line(up)}.",
                f"Trading only when Supertrend points down raises {BARS_TEXT}.",
                _score(up, 4.0),
            )
        )
    return out


def rule_ichimoku(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    inside = _bucket(attribution, "ichi_bucket", "inside")
    below = _bucket(attribution, "ichi_bucket", "below")
    above = _bucket(attribution, "ichi_bucket", "above")
    if _negative(inside):
        assert inside is not None
        out.append(
            _candidate(
                "ichimoku",
                "Only trade when the close is above the Ichimoku cloud",
                "Skip entries when the close is not above the Ichimoku cloud (9, 26, 52).",
                {"ichi_mode": "above"},
                f"Trades when the close was inside the cloud lost money: {_line(inside)}.",
                f"Trading only above the Ichimoku cloud raises {BARS_TEXT}.",
                _score(inside, 4.0),
            )
        )
        out.append(
            _candidate(
                "ichimoku",
                "Ichimoku confirms the trade",
                "Longs need the close above the Ichimoku cloud (9, 26, 52); shorts need it below.",
                {"ichi_mode": "confirm"},
                f"Trades when the close was inside the cloud lost money: {_line(inside)}.",
                f"Trading only with the close outside the Ichimoku cloud on the trade side raises {BARS_TEXT}.",
                _score(inside, 4.0),
            )
        )
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "ichimoku",
                "Only trade when the close is above the Ichimoku cloud",
                "Skip entries when the close is below the Ichimoku cloud (9, 26, 52).",
                {"ichi_mode": "above"},
                f"Trades when the close was below the cloud lost money: {_line(below)}.",
                f"Trading only above the Ichimoku cloud raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "ichimoku",
                "Only trade when the close is below the Ichimoku cloud",
                "Skip entries when the close is above the Ichimoku cloud (9, 26, 52).",
                {"ichi_mode": "below"},
                f"Trades when the close was above the cloud lost money: {_line(above)}.",
                f"Trading only below the Ichimoku cloud raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_oil(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "oil_bucket", "below")
    above = _bucket(attribution, "oil_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "oil_trend",
                "Only trade when WTI oil is above its SMA(50)",
                "Skip entries when WTI crude oil is below its SMA(50).",
                {"oil_mode": "all_above", "oil_days": 50},
                f"Trades when WTI oil was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while WTI oil is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "oil_trend",
                "Only trade when WTI oil is below its SMA(50)",
                "Skip entries when WTI crude oil is above its SMA(50).",
                {"oil_mode": "all_below", "oil_days": 50},
                f"Trades when WTI oil was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while WTI oil is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_carry(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "carry_bucket", "below")
    above = _bucket(attribution, "carry_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "carry",
                "Only trade when AUD/JPY is above its SMA(50)",
                "Skip entries when the AUD/JPY carry pair is below its SMA(50).",
                {"carry_mode": "all_above", "carry_days": 50},
                f"Trades when AUD/JPY was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while AUD/JPY is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "carry",
                "Only trade when AUD/JPY is below its SMA(50)",
                "Skip entries when the AUD/JPY carry pair is above its SMA(50).",
                {"carry_mode": "all_below", "carry_days": 50},
                f"Trades when AUD/JPY was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while AUD/JPY is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vix_term(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    backwardation = _bucket(attribution, "vix_term_bucket", "backwardation")
    contango = _bucket(attribution, "vix_term_bucket", "contango")
    if _negative(backwardation):
        assert backwardation is not None
        out.append(
            _candidate(
                "vix_term",
                "Only trade when the VIX/VIX3M ratio is below 1",
                "Skip entries when the VIX is above the 3-month VIX (inverted term structure).",
                {"vix_term_mode": "below", "vix_term_min": 1.0},
                f"Trades when the VIX term structure was inverted lost money: {_line(backwardation)}.",
                f"Trading only while the VIX/VIX3M ratio is below 1 raises {BARS_TEXT}.",
                _score(backwardation, 4.0),
            )
        )
    if _negative(contango):
        assert contango is not None
        out.append(
            _candidate(
                "vix_term",
                "Only trade when the VIX/VIX3M ratio is above 0.9",
                "Skip entries when the VIX/VIX3M ratio is below 0.9.",
                {"vix_term_mode": "above", "vix_term_min": 0.9},
                f"Trades when the VIX term structure was calm lost money: {_line(contango)}.",
                f"Trading only while the VIX/VIX3M ratio is above 0.9 raises {BARS_TEXT}.",
                _score(contango, 4.0),
            )
        )
    return out


def rule_halving(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    early = _bucket(attribution, "halving_bucket", "early")
    mid = _bucket(attribution, "halving_bucket", "mid")
    late = _bucket(attribution, "halving_bucket", "late")
    if _negative(early):
        assert early is not None
        out.append(
            _candidate(
                "halving",
                "Only trade 180 days after a halving",
                "Skip entries in the first 180 days after a Bitcoin halving.",
                {"halving_mode": "above", "halving_days": 180},
                f"Trades in the first 180 days after a halving lost money: {_line(early)}.",
                f"Trading only 180 days after a halving raises {BARS_TEXT}.",
                _score(early, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "halving",
                "Only trade within 540 days of a halving",
                "Skip entries more than 540 days after a Bitcoin halving.",
                {"halving_mode": "below", "halving_days": 540},
                f"Trades 180 to 540 days after a halving lost money: {_line(mid)}.",
                f"Trading only within 540 days of a halving raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    if _negative(late):
        assert late is not None
        out.append(
            _candidate(
                "halving",
                "Only trade within 720 days of a halving",
                "Skip entries more than 720 days after a Bitcoin halving.",
                {"halving_mode": "below", "halving_days": 720},
                f"Trades more than 540 days after a halving lost money: {_line(late)}.",
                f"Trading only within 720 days of a halving raises {BARS_TEXT}.",
                _score(late, 4.0),
            )
        )
    return out


def rule_psar(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    down = _bucket(attribution, "psar_bucket", "down")
    up = _bucket(attribution, "psar_bucket", "up")
    if _negative(down):
        assert down is not None
        out.append(
            _candidate(
                "psar",
                "Only trade when Parabolic SAR is up",
                "Skip entries when the Parabolic SAR (0.02, 0.2) points down.",
                {"psar_mode": "above"},
                f"Trades when Parabolic SAR pointed down lost money: {_line(down)}.",
                f"Trading only when Parabolic SAR points up raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
        out.append(
            _candidate(
                "psar",
                "Parabolic SAR confirms the trade",
                "Longs need the Parabolic SAR (0.02, 0.2) below the close; shorts need it above.",
                {"psar_mode": "confirm"},
                f"Trades when Parabolic SAR pointed down lost money: {_line(down)}.",
                f"Trading only with Parabolic SAR on the trade side raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
    if _negative(up):
        assert up is not None
        out.append(
            _candidate(
                "psar",
                "Only trade when Parabolic SAR is down",
                "Skip entries when the Parabolic SAR (0.02, 0.2) points up.",
                {"psar_mode": "below"},
                f"Trades when Parabolic SAR pointed up lost money: {_line(up)}.",
                f"Trading only when Parabolic SAR points down raises {BARS_TEXT}.",
                _score(up, 4.0),
            )
        )
    return out


def rule_keltner(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "keltner_bucket", "low")
    mid = _bucket(attribution, "keltner_bucket", "mid")
    high = _bucket(attribution, "keltner_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "keltner",
                "Only trade when the close is above the lower Keltner band",
                "Skip entries when the close sits below the lower Keltner band (20 bars, 2 ATR).",
                {"keltner_mode": "above", "keltner_min": 0.0},
                f"Trades when the close was below the lower Keltner band lost money: {_line(low)}.",
                f"Floors the Keltner position at 0 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "keltner",
                "Only trade when the close is below the upper Keltner band",
                "Skip entries when the close sits above the upper Keltner band (20 bars, 2 ATR).",
                {"keltner_mode": "below", "keltner_max": 1.0},
                f"Trades when the close was above the upper Keltner band lost money: {_line(high)}.",
                f"Capping the Keltner position at 1 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "keltner",
                "Keltner channel confirms the trade",
                "Longs need the close at or above the Keltner midline; shorts need it at or below.",
                {"keltner_mode": "confirm"},
                f"Trades when the close was mid channel lost money: {_line(mid)}.",
                f"Trading only with the Keltner position on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_williams_r(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "willr_bucket", "low")
    mid = _bucket(attribution, "willr_bucket", "mid")
    high = _bucket(attribution, "willr_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "williams_r",
                "Only trade when Williams %R is above -80",
                "Skip entries when Williams %R (14) is below -80.",
                {"willr_mode": "above", "willr_min": -80.0},
                f"Trades when Williams %R was low lost money: {_line(low)}.",
                f"Trading only above a Williams %R of -80 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "williams_r",
                "Only trade when Williams %R is below -20",
                "Skip entries when Williams %R (14) is above -20.",
                {"willr_mode": "below", "willr_max": -20.0},
                f"Trades when Williams %R was high lost money: {_line(high)}.",
                f"Trading only below a Williams %R of -20 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "williams_r",
                "Williams %R confirms the trade",
                "Longs need Williams %R (14) at or above -50; shorts need it at or below -50.",
                {"willr_mode": "confirm"},
                f"Trades when Williams %R was mid lost money: {_line(mid)}.",
                f"Trading only with Williams %R on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_roc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "roc_bucket", "below")
    above = _bucket(attribution, "roc_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "roc",
                "Only trade when the 20-bar rate of change is above 0",
                "Skip entries when the 20-bar rate of change is below 0%.",
                {"roc_mode": "above", "roc_min": 0.0},
                f"Trades when the rate of change was negative lost money: {_line(below)}.",
                f"Trading only above a 0% rate of change raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "roc",
                "Rate of change confirms the trade",
                "Longs need the 20-bar rate of change above 0%; shorts need it below 0%.",
                {"roc_mode": "confirm"},
                f"Trades when the rate of change was negative lost money: {_line(below)}.",
                f"Trading only with the rate of change on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "roc",
                "Only trade when the 20-bar rate of change is below 0",
                "Skip entries when the 20-bar rate of change is above 0%.",
                {"roc_mode": "below", "roc_max": 0.0},
                f"Trades when the rate of change was positive lost money: {_line(above)}.",
                f"Trading only below a 0% rate of change raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_aroon(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "aroon_bucket", "low")
    mid = _bucket(attribution, "aroon_bucket", "mid")
    high = _bucket(attribution, "aroon_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "aroon",
                "Only trade when the Aroon oscillator is above -50",
                "Skip entries when the Aroon oscillator (25) is below -50.",
                {"aroon_mode": "above", "aroon_min": -50.0},
                f"Trades when the Aroon oscillator was low lost money: {_line(low)}.",
                f"Trading only above an Aroon oscillator of -50 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "aroon",
                "Only trade when the Aroon oscillator is below 50",
                "Skip entries when the Aroon oscillator (25) is above 50.",
                {"aroon_mode": "below", "aroon_min": 50.0},
                f"Trades when the Aroon oscillator was high lost money: {_line(high)}.",
                f"Trading only below an Aroon oscillator of 50 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(mid):
        assert mid is not None
        out.append(
            _candidate(
                "aroon",
                "Aroon confirms the trade",
                "Longs need the Aroon oscillator (25) above 0; shorts need it below 0.",
                {"aroon_mode": "confirm"},
                f"Trades when the Aroon oscillator was mid lost money: {_line(mid)}.",
                f"Trading only with the Aroon oscillator on the trade side raises {BARS_TEXT}.",
                _score(mid, 4.0),
            )
        )
    return out


def rule_cmf(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "cmf_bucket", "below")
    above = _bucket(attribution, "cmf_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "cmf",
                "Only trade when Chaikin Money Flow is above 0",
                "Skip entries when Chaikin Money Flow (20) is below 0.",
                {"cmf_mode": "above", "cmf_min": 0.0},
                f"Trades when Chaikin Money Flow was negative lost money: {_line(below)}.",
                f"Trading only above a 0 Chaikin Money Flow raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "cmf",
                "Chaikin Money Flow confirms the trade",
                "Longs need Chaikin Money Flow (20) above 0; shorts need it below 0.",
                {"cmf_mode": "confirm"},
                f"Trades when Chaikin Money Flow was negative lost money: {_line(below)}.",
                f"Trading only with Chaikin Money Flow on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "cmf",
                "Only trade when Chaikin Money Flow is below 0",
                "Skip entries when Chaikin Money Flow (20) is above 0.",
                {"cmf_mode": "below", "cmf_max": 0.0},
                f"Trades when Chaikin Money Flow was positive lost money: {_line(above)}.",
                f"Trading only below a 0 Chaikin Money Flow raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ao(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ao_bucket", "below")
    above = _bucket(attribution, "ao_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "awesome_oscillator",
                "Only trade when the Awesome Oscillator is above 0",
                "Skip entries when the Awesome Oscillator (5, 34) is below 0.",
                {"ao_mode": "above"},
                f"Trades when the Awesome Oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only above a 0 Awesome Oscillator raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "awesome_oscillator",
                "Awesome Oscillator confirms the trade",
                "Longs need the Awesome Oscillator (5, 34) above 0; shorts need it below 0.",
                {"ao_mode": "confirm"},
                f"Trades when the Awesome Oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only with the Awesome Oscillator on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "awesome_oscillator",
                "Only trade when the Awesome Oscillator is below 0",
                "Skip entries when the Awesome Oscillator (5, 34) is above 0.",
                {"ao_mode": "below"},
                f"Trades when the Awesome Oscillator was above 0 lost money: {_line(above)}.",
                f"Trading only below a 0 Awesome Oscillator raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_parkinson(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    high = _bucket(attribution, "parkinson_bucket", "high")
    low = _bucket(attribution, "parkinson_bucket", "low")
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "parkinson",
                "Only trade when Parkinson volatility is below 2%",
                "Skip entries when the 14-bar Parkinson range volatility is above 2% per bar.",
                {"parkinson_mode": "below", "parkinson_max": 2.0},
                f"Trades when Parkinson volatility was high lost money: {_line(high)}.",
                f"Capping Parkinson volatility at 2% raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "parkinson",
                "Only trade when Parkinson volatility is above 1%",
                "Skip entries when the 14-bar Parkinson range volatility is below 1% per bar.",
                {"parkinson_mode": "above", "parkinson_min": 1.0},
                f"Trades when Parkinson volatility was low lost money: {_line(low)}.",
                f"Flooring Parkinson volatility at 1% raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    return out


def rule_move(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "move_bucket", "below")
    above = _bucket(attribution, "move_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "move_index",
                "Only trade when the MOVE index is above its SMA(50)",
                "Skip entries when the MOVE bond volatility index is below its SMA(50).",
                {"move_mode": "all_above", "move_days": 50},
                f"Trades when the MOVE index was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the MOVE index is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "move_index",
                "Only trade when the MOVE index is below its SMA(50)",
                "Skip entries when the MOVE bond volatility index is above its SMA(50).",
                {"move_mode": "all_below", "move_days": 50},
                f"Trades when the MOVE index was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the MOVE index is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_skew(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "skew_bucket", "below")
    above = _bucket(attribution, "skew_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "skew_index",
                "Only trade when the SKEW index is above its SMA(50)",
                "Skip entries when the CBOE SKEW index is below its SMA(50).",
                {"skew_mode": "all_above", "skew_days": 50},
                f"Trades when the SKEW index was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the SKEW index is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "skew_index",
                "Only trade when the SKEW index is below its SMA(50)",
                "Skip entries when the CBOE SKEW index is above its SMA(50).",
                {"skew_mode": "all_below", "skew_days": 50},
                f"Trades when the SKEW index was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the SKEW index is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_rut(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "rut_bucket", "below")
    above = _bucket(attribution, "rut_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "russell_2000",
                "Only trade when the Russell 2000 is above its SMA(200)",
                "Skip entries when the Russell 2000 small caps index is below its SMA(200).",
                {"rut_mode": "all_above", "rut_days": 200},
                f"Trades when the Russell 2000 was below its SMA(200) lost money: {_line(below)}.",
                f"Trading only while the Russell 2000 is above its SMA(200) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "russell_2000",
                "Only trade when the Russell 2000 is below its SMA(200)",
                "Skip entries when the Russell 2000 small caps index is above its SMA(200).",
                {"rut_mode": "all_below", "rut_days": 200},
                f"Trades when the Russell 2000 was above its SMA(200) lost money: {_line(above)}.",
                f"Trading only while the Russell 2000 is below its SMA(200) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_arkk(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "arkk_bucket", "below")
    above = _bucket(attribution, "arkk_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "arkk",
                "Only trade when ARKK is above its SMA(50)",
                "Skip entries when the ARK Innovation ETF is below its SMA(50).",
                {"arkk_mode": "all_above", "arkk_days": 50},
                f"Trades when ARKK was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while ARKK is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "arkk",
                "Only trade when ARKK is below its SMA(50)",
                "Skip entries when the ARK Innovation ETF is above its SMA(50).",
                {"arkk_mode": "all_below", "arkk_days": 50},
                f"Trades when ARKK was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while ARKK is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vortex(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "vortex_bucket", "low")
    high = _bucket(attribution, "vortex_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "vortex",
                "Only trade when the Vortex oscillator is above -0.2",
                "Skip entries when the Vortex oscillator (14 bars) sits below -0.2.",
                {"vortex_mode": "above", "vortex_min": -0.2},
                f"Trades when the Vortex oscillator was below -0.2 lost money: {_line(low)}.",
                f"Trading only while the Vortex oscillator is above -0.2 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "vortex",
                "Only trade when the Vortex oscillator is below 0.2",
                "Skip entries when the Vortex oscillator (14 bars) sits above 0.2.",
                {"vortex_mode": "below", "vortex_min": 0.2},
                f"Trades when the Vortex oscillator was above 0.2 lost money: {_line(high)}.",
                f"Trading only while the Vortex oscillator is below 0.2 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_trix(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "trix_bucket", "below")
    above = _bucket(attribution, "trix_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "trix",
                "Only trade when TRIX is above 0",
                "Skip entries when the TRIX (15 bars) sits below 0.",
                {"trix_mode": "above", "trix_min": 0.0},
                f"Trades when TRIX was below 0 lost money: {_line(below)}.",
                f"Trading only while TRIX is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "trix",
                "TRIX confirms the trade",
                "Longs need TRIX (15 bars) above 0; shorts need it below 0.",
                {"trix_mode": "confirm"},
                f"Trades when TRIX was below 0 lost money: {_line(below)}.",
                f"Trading only with TRIX on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "trix",
                "Only trade when TRIX is below 0",
                "Skip entries when the TRIX (15 bars) sits above 0.",
                {"trix_mode": "below", "trix_min": 0.0},
                f"Trades when TRIX was above 0 lost money: {_line(above)}.",
                f"Trading only while TRIX is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_klinger(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "klinger_bucket", "below")
    above = _bucket(attribution, "klinger_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "klinger",
                "Only trade when the Klinger oscillator is above 0",
                "Skip entries when the Klinger volume oscillator (34, 55, 13) sits below 0.",
                {"klinger_mode": "above", "klinger_min": 0.0},
                f"Trades when the Klinger oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only while the Klinger oscillator is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "klinger",
                "Klinger oscillator confirms the trade",
                "Longs need the Klinger oscillator above its signal line; shorts need it below.",
                {"klinger_mode": "confirm"},
                f"Trades when the Klinger oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only with the Klinger oscillator on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "klinger",
                "Only trade when the Klinger oscillator is below 0",
                "Skip entries when the Klinger volume oscillator (34, 55, 13) sits above 0.",
                {"klinger_mode": "below", "klinger_min": 0.0},
                f"Trades when the Klinger oscillator was above 0 lost money: {_line(above)}.",
                f"Trading only while the Klinger oscillator is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_force(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "force_bucket", "below")
    above = _bucket(attribution, "force_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "force_index",
                "Only trade when the Elder Force Index is above 0",
                "Skip entries when the Elder Force Index (13 bars) sits below 0.",
                {"force_mode": "above", "force_min": 0.0},
                f"Trades when the Elder Force Index was below 0 lost money: {_line(below)}.",
                f"Trading only while the Elder Force Index is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "force_index",
                "Elder Force Index confirms the trade",
                "Longs need the Elder Force Index (13 bars) above 0; shorts need it below 0.",
                {"force_mode": "confirm"},
                f"Trades when the Elder Force Index was below 0 lost money: {_line(below)}.",
                f"Trading only with the Elder Force Index on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "force_index",
                "Only trade when the Elder Force Index is below 0",
                "Skip entries when the Elder Force Index (13 bars) sits above 0.",
                {"force_mode": "below", "force_min": 0.0},
                f"Trades when the Elder Force Index was above 0 lost money: {_line(above)}.",
                f"Trading only while the Elder Force Index is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_eom(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "eom_bucket", "below")
    above = _bucket(attribution, "eom_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "eom",
                "Only trade when Ease of Movement is above 0",
                "Skip entries when Ease of Movement (14 bars) sits below 0.",
                {"eom_mode": "above", "eom_min": 0.0},
                f"Trades when Ease of Movement was below 0 lost money: {_line(below)}.",
                f"Trading only while Ease of Movement is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "eom",
                "Ease of Movement confirms the trade",
                "Longs need Ease of Movement (14 bars) above 0; shorts need it below 0.",
                {"eom_mode": "confirm"},
                f"Trades when Ease of Movement was below 0 lost money: {_line(below)}.",
                f"Trading only with Ease of Movement on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "eom",
                "Only trade when Ease of Movement is below 0",
                "Skip entries when Ease of Movement (14 bars) sits above 0.",
                {"eom_mode": "below", "eom_min": 0.0},
                f"Trades when Ease of Movement was above 0 lost money: {_line(above)}.",
                f"Trading only while Ease of Movement is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_chandelier(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    down = _bucket(attribution, "chandelier_bucket", "down")
    up = _bucket(attribution, "chandelier_bucket", "up")
    if _negative(down):
        assert down is not None
        out.append(
            _candidate(
                "chandelier",
                "Only trade when the Chandelier exit is up",
                "Skip entries when the Chandelier exit (22 bars, 3 ATR) points down.",
                {"chandelier_mode": "above"},
                f"Trades when the Chandelier exit pointed down lost money: {_line(down)}.",
                f"Trading only when the Chandelier exit points up raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
        out.append(
            _candidate(
                "chandelier",
                "Chandelier exit confirms the trade",
                "Longs need the Chandelier exit (22 bars, 3 ATR) up; shorts need it down.",
                {"chandelier_mode": "confirm"},
                f"Trades when the Chandelier exit pointed down lost money: {_line(down)}.",
                f"Trading only with the Chandelier exit on the trade side raises {BARS_TEXT}.",
                _score(down, 4.0),
            )
        )
    if _negative(up):
        assert up is not None
        out.append(
            _candidate(
                "chandelier",
                "Only trade when the Chandelier exit is down",
                "Skip entries when the Chandelier exit (22 bars, 3 ATR) points up.",
                {"chandelier_mode": "below"},
                f"Trades when the Chandelier exit pointed up lost money: {_line(up)}.",
                f"Trading only when the Chandelier exit points down raises {BARS_TEXT}.",
                _score(up, 4.0),
            )
        )
    return out


def rule_efficiency(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "efficiency_bucket", "low")
    high = _bucket(attribution, "efficiency_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "efficiency_ratio",
                "Only trade when the efficiency ratio is above 0.3",
                "Skip entries when the Kaufman efficiency ratio (20 bars) sits below 0.3.",
                {"er_mode": "above", "er_min": 0.3},
                f"Trades when the efficiency ratio was below 0.3 lost money: {_line(low)}.",
                f"Trading only while the efficiency ratio is above 0.3 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "efficiency_ratio",
                "Only trade when the efficiency ratio is below 0.5",
                "Skip entries when the Kaufman efficiency ratio (20 bars) sits above 0.5.",
                {"er_mode": "below", "er_max": 0.5},
                f"Trades when the efficiency ratio was above 0.5 lost money: {_line(high)}.",
                f"Trading only while the efficiency ratio is below 0.5 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_ulcer(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "ulcer_bucket", "low")
    high = _bucket(attribution, "ulcer_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "ulcer",
                "Only trade when the Ulcer index is above 1",
                "Skip entries when the Ulcer index (14 bars) sits below 1.",
                {"ulcer_mode": "above", "ulcer_min": 1.0},
                f"Trades when the Ulcer index was below 1 lost money: {_line(low)}.",
                f"Trading only while the Ulcer index is above 1 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "ulcer",
                "Only trade when the Ulcer index is below 3",
                "Skip entries when the Ulcer index (14 bars) sits above 3.",
                {"ulcer_mode": "below", "ulcer_max": 3.0},
                f"Trades when the Ulcer index was above 3 lost money: {_line(high)}.",
                f"Trading only while the Ulcer index is below 3 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_eem(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "eem_bucket", "below")
    above = _bucket(attribution, "eem_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "eem",
                "Only trade when EEM is above its SMA(50)",
                "Skip entries when the emerging markets ETF is below its SMA(50).",
                {"eem_mode": "all_above", "eem_days": 50},
                f"Trades when EEM was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while EEM is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "eem",
                "Only trade when EEM is below its SMA(50)",
                "Skip entries when the emerging markets ETF is above its SMA(50).",
                {"eem_mode": "all_below", "eem_days": 50},
                f"Trades when EEM was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while EEM is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_wgmi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "wgmi_bucket", "below")
    above = _bucket(attribution, "wgmi_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "wgmi",
                "Only trade when WGMI is above its SMA(50)",
                "Skip entries when the crypto miners ETF is below its SMA(50).",
                {"wgmi_mode": "all_above", "wgmi_days": 50},
                f"Trades when WGMI was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while WGMI is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "wgmi",
                "Only trade when WGMI is below its SMA(50)",
                "Skip entries when the crypto miners ETF is above its SMA(50).",
                {"wgmi_mode": "all_below", "wgmi_days": 50},
                f"Trades when WGMI was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while WGMI is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vix9d(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    backwardation = _bucket(attribution, "vix9d_bucket", "backwardation")
    contango = _bucket(attribution, "vix9d_bucket", "contango")
    if _negative(backwardation):
        assert backwardation is not None
        out.append(
            _candidate(
                "vix9d",
                "Only trade when the VIX9D/VIX ratio is below 1",
                "Skip entries when the 9-day VIX sits above the 30-day VIX.",
                {"vix9d_mode": "below", "vix9d_min": 1.0},
                f"Trades when the VIX9D/VIX ratio was above 1 lost money: {_line(backwardation)}.",
                f"Trading only while the VIX9D/VIX ratio is below 1 raises {BARS_TEXT}.",
                _score(backwardation, 4.0),
            )
        )
    if _negative(contango):
        assert contango is not None
        out.append(
            _candidate(
                "vix9d",
                "Only trade when the VIX9D/VIX ratio is above 1",
                "Skip entries when the 9-day VIX sits below the 30-day VIX.",
                {"vix9d_mode": "above", "vix9d_min": 1.0},
                f"Trades when the VIX9D/VIX ratio was below 1 lost money: {_line(contango)}.",
                f"Trading only while the VIX9D/VIX ratio is above 1 raises {BARS_TEXT}.",
                _score(contango, 4.0),
            )
        )
    return out


def rule_vvix(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "vvix_bucket", "below")
    above = _bucket(attribution, "vvix_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "vvix",
                "Only trade when VVIX is above its SMA(50)",
                "Skip entries when the VVIX volatility-of-volatility index is below its SMA(50).",
                {"vvix_mode": "all_above", "vvix_days": 50},
                f"Trades when VVIX was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while VVIX is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "vvix",
                "Only trade when VVIX is below its SMA(50)",
                "Skip entries when the VVIX volatility-of-volatility index is above its SMA(50).",
                {"vvix_mode": "all_below", "vvix_days": 50},
                f"Trades when VVIX was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while VVIX is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ttm(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    on = _bucket(attribution, "ttm_bucket", "on")
    off = _bucket(attribution, "ttm_bucket", "off")
    if _negative(on):
        assert on is not None
        out.append(
            _candidate(
                "ttm_squeeze",
                "Only trade when the TTM squeeze is off",
                "Skip entries while the TTM squeeze (20 bars, 2.0 Bollinger, 1.5 Keltner) is on.",
                {"ttm_mode": "off_only"},
                f"Trades when the TTM squeeze was on lost money: {_line(on)}.",
                f"Trading only while the TTM squeeze is off raises {BARS_TEXT}.",
                _score(on, 4.0),
            )
        )
    if _negative(off):
        assert off is not None
        out.append(
            _candidate(
                "ttm_squeeze",
                "Only trade when the TTM squeeze is on",
                "Skip entries while the TTM squeeze (20 bars, 2.0 Bollinger, 1.5 Keltner) is off.",
                {"ttm_mode": "on"},
                f"Trades when the TTM squeeze was off lost money: {_line(off)}.",
                f"Trading only while the TTM squeeze is on raises {BARS_TEXT}.",
                _score(off, 4.0),
            )
        )
    return out


def rule_chaikin_osc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "chaikin_osc_bucket", "below")
    above = _bucket(attribution, "chaikin_osc_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "chaikin_oscillator",
                "Only trade when the Chaikin oscillator is above 0",
                "Skip entries when the Chaikin oscillator (3, 10) sits below 0.",
                {"chaikin_mode": "above", "chaikin_min": 0.0},
                f"Trades when the Chaikin oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only while the Chaikin oscillator is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "chaikin_oscillator",
                "Chaikin oscillator confirms the trade",
                "Longs need the Chaikin oscillator (3, 10) above 0; shorts need it below 0.",
                {"chaikin_mode": "confirm"},
                f"Trades when the Chaikin oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only with the Chaikin oscillator on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "chaikin_oscillator",
                "Only trade when the Chaikin oscillator is below 0",
                "Skip entries when the Chaikin oscillator (3, 10) sits above 0.",
                {"chaikin_mode": "below", "chaikin_min": 0.0},
                f"Trades when the Chaikin oscillator was above 0 lost money: {_line(above)}.",
                f"Trading only while the Chaikin oscillator is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_dpo(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "dpo_bucket", "below")
    above = _bucket(attribution, "dpo_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "dpo",
                "Only trade when the Detrended price oscillator is above 0",
                "Skip entries when the Detrended price oscillator (20 bars) sits below 0.",
                {"dpo_mode": "above", "dpo_min": 0.0},
                f"Trades when the Detrended price oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only while the Detrended price oscillator is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "dpo",
                "Detrended price oscillator confirms the trade",
                "Longs need the Detrended price oscillator (20 bars) above 0; shorts need it below 0.",
                {"dpo_mode": "confirm"},
                f"Trades when the Detrended price oscillator was below 0 lost money: {_line(below)}.",
                f"Trading only with the Detrended price oscillator on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "dpo",
                "Only trade when the Detrended price oscillator is below 0",
                "Skip entries when the Detrended price oscillator (20 bars) sits above 0.",
                {"dpo_mode": "below", "dpo_min": 0.0},
                f"Trades when the Detrended price oscillator was above 0 lost money: {_line(above)}.",
                f"Trading only while the Detrended price oscillator is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_kst(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "kst_bucket", "below")
    above = _bucket(attribution, "kst_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "kst",
                "Only trade when the Know Sure Thing is above 0",
                "Skip entries when the Know Sure Thing (9-bar signal) sits below 0.",
                {"kst_mode": "above", "kst_min": 0.0},
                f"Trades when the Know Sure Thing was below 0 lost money: {_line(below)}.",
                f"Trading only while the Know Sure Thing is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "kst",
                "Know Sure Thing confirms the trade",
                "Longs need the Know Sure Thing above its signal line; shorts need it below.",
                {"kst_mode": "confirm"},
                f"Trades when the Know Sure Thing was below 0 lost money: {_line(below)}.",
                f"Trading only with the Know Sure Thing on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "kst",
                "Only trade when the Know Sure Thing is below 0",
                "Skip entries when the Know Sure Thing (9-bar signal) sits above 0.",
                {"kst_mode": "below", "kst_min": 0.0},
                f"Trades when the Know Sure Thing was above 0 lost money: {_line(above)}.",
                f"Trading only while the Know Sure Thing is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_mass(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "mass_bucket", "low")
    high = _bucket(attribution, "mass_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "mass_index",
                "Only trade when the Mass index is above 25",
                "Skip entries when the Mass index (25 bars) sits below 25.",
                {"mass_mode": "above", "mass_min": 25.0},
                f"Trades when the Mass index was below 25 lost money: {_line(low)}.",
                f"Trading only while the Mass index is above 25 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "mass_index",
                "Only trade when the Mass index is below 30",
                "Skip entries when the Mass index (25 bars) sits above 30.",
                {"mass_mode": "below", "mass_max": 30.0},
                f"Trades when the Mass index was above 30 lost money: {_line(high)}.",
                f"Trading only while the Mass index is below 30 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_bop(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "bop_bucket", "below")
    above = _bucket(attribution, "bop_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "bop",
                "Only trade when the Balance of Power is above 0",
                "Skip entries when the Balance of Power (14 bars) sits below 0.",
                {"bop_mode": "above", "bop_min": 0.0},
                f"Trades when the Balance of Power was below 0 lost money: {_line(below)}.",
                f"Trading only while the Balance of Power is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "bop",
                "Balance of Power confirms the trade",
                "Longs need the Balance of Power (14 bars) above 0; shorts need it below 0.",
                {"bop_mode": "confirm"},
                f"Trades when the Balance of Power was below 0 lost money: {_line(below)}.",
                f"Trading only with the Balance of Power on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "bop",
                "Only trade when the Balance of Power is below 0",
                "Skip entries when the Balance of Power (14 bars) sits above 0.",
                {"bop_mode": "below", "bop_min": 0.0},
                f"Trades when the Balance of Power was above 0 lost money: {_line(above)}.",
                f"Trading only while the Balance of Power is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_fisher(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "fisher_bucket", "below")
    above = _bucket(attribution, "fisher_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "fisher",
                "Only trade when the Fisher transform is above 0",
                "Skip entries when the Fisher transform (10 bars) sits below 0.",
                {"fisher_mode": "above", "fisher_min": 0.0},
                f"Trades when the Fisher transform was below 0 lost money: {_line(below)}.",
                f"Trading only while the Fisher transform is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "fisher",
                "Fisher transform confirms the trade",
                "Longs need the Fisher transform (10 bars) above 0; shorts need it below 0.",
                {"fisher_mode": "confirm"},
                f"Trades when the Fisher transform was below 0 lost money: {_line(below)}.",
                f"Trading only with the Fisher transform on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "fisher",
                "Only trade when the Fisher transform is below 0",
                "Skip entries when the Fisher transform (10 bars) sits above 0.",
                {"fisher_mode": "below", "fisher_min": 0.0},
                f"Trades when the Fisher transform was above 0 lost money: {_line(above)}.",
                f"Trading only while the Fisher transform is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_pvt(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "pvt_bucket", "below")
    above = _bucket(attribution, "pvt_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "pvt",
                "Only trade when the Price Volume Trend is above 0",
                "Skip entries when the Price Volume Trend (20 bars) sits below 0.",
                {"pvt_mode": "above", "pvt_min": 0.0},
                f"Trades when the Price Volume Trend was below 0 lost money: {_line(below)}.",
                f"Trading only while the Price Volume Trend is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
        out.append(
            _candidate(
                "pvt",
                "Price Volume Trend confirms the trade",
                "Longs need the Price Volume Trend (20 bars) above 0; shorts need it below 0.",
                {"pvt_mode": "confirm"},
                f"Trades when the Price Volume Trend was below 0 lost money: {_line(below)}.",
                f"Trading only with the Price Volume Trend on the trade side raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "pvt",
                "Only trade when the Price Volume Trend is below 0",
                "Skip entries when the Price Volume Trend (20 bars) sits above 0.",
                {"pvt_mode": "below", "pvt_min": 0.0},
                f"Trades when the Price Volume Trend was above 0 lost money: {_line(above)}.",
                f"Trading only while the Price Volume Trend is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_realized_skew(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "realized_skew_bucket", "below")
    above = _bucket(attribution, "realized_skew_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "realized_skew",
                "Only trade when the realized skew is above 0",
                "Skip entries when the 20-bar realized skewness of returns sits below 0.",
                {"realized_skew_mode": "above", "realized_skew_min": 0.0},
                f"Trades when the realized skew was below 0 lost money: {_line(below)}.",
                f"Trading only while the realized skew is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "realized_skew",
                "Only trade when the realized skew is below 0",
                "Skip entries when the 20-bar realized skewness of returns sits above 0.",
                {"realized_skew_mode": "below", "realized_skew_min": 0.0},
                f"Trades when the realized skew was above 0 lost money: {_line(above)}.",
                f"Trading only while the realized skew is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vrp(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "vrp_bucket", "below")
    above = _bucket(attribution, "vrp_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "vrp",
                "Only trade when the variance risk premium is above 0",
                "Skip entries when the DVOL index sits below its 30-day realized volatility.",
                {"vrp_mode": "above", "vrp_min": 0.0},
                f"Trades when the variance risk premium was below 0 lost money: {_line(below)}.",
                f"Trading only while the variance risk premium is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "vrp",
                "Only trade when the variance risk premium is below 0",
                "Skip entries when the DVOL index sits above its 30-day realized volatility.",
                {"vrp_mode": "below", "vrp_min": 0.0},
                f"Trades when the variance risk premium was above 0 lost money: {_line(above)}.",
                f"Trading only while the variance risk premium is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_tlt(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "tlt_bucket", "below")
    above = _bucket(attribution, "tlt_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "tlt",
                "Only trade when TLT is above its SMA(50)",
                "Skip entries when the long bond ETF is below its SMA(50).",
                {"tlt_mode": "all_above", "tlt_days": 50},
                f"Trades when TLT was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while TLT is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "tlt",
                "Only trade when TLT is below its SMA(50)",
                "Skip entries when the long bond ETF is above its SMA(50).",
                {"tlt_mode": "all_below", "tlt_days": 50},
                f"Trades when TLT was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while TLT is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_autocorr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "autocorr_bucket", "below")
    above = _bucket(attribution, "autocorr_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "autocorr",
                "Only trade when the return autocorrelation is above 0",
                "Skip entries when the 20-bar return autocorrelation sits below 0.",
                {"autocorr_mode": "above", "autocorr_min": 0.0},
                f"Trades when the return autocorrelation was below 0 lost money: {_line(below)}.",
                f"Trading only while the return autocorrelation is above 0 raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "autocorr",
                "Only trade when the return autocorrelation is below 0",
                "Skip entries when the 20-bar return autocorrelation sits above 0.",
                {"autocorr_mode": "below", "autocorr_min": 0.0},
                f"Trades when the return autocorrelation was above 0 lost money: {_line(above)}.",
                f"Trading only while the return autocorrelation is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out




def rule_hurst(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "hurst_bucket", "low")
    high = _bucket(attribution, "hurst_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "hurst",
                "Only trade when the Hurst exponent is above 0.5",
                "Skip entries when the 100-bar Hurst exponent of returns sits below 0.5 (anti-persistent tape).",
                {"hurst_mode": "confirm", "hurst_bars": 100, "hurst_min": 0.5},
                f"Trades when the Hurst exponent was low lost money: {_line(low)}.",
                f"Trading only while the Hurst exponent is above 0.5 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "hurst",
                "Only trade when the Hurst exponent is below 0.5",
                "Skip entries when the 100-bar Hurst exponent of returns sits above 0.5 (persistent tape).",
                {"hurst_mode": "below", "hurst_bars": 100, "hurst_max": 0.5},
                f"Trades when the Hurst exponent was high lost money: {_line(high)}.",
                f"Trading only while the Hurst exponent is below 0.5 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_entropy(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "entropy_bucket", "low")
    high = _bucket(attribution, "entropy_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "entropy",
                "Only trade when the return entropy is above 0.8",
                "Skip entries when the 50-bar return entropy sits below 0.8 (ordered tape).",
                {"entropy_mode": "above", "entropy_bars": 50, "entropy_min": 0.8},
                f"Trades when the return entropy was low lost money: {_line(low)}.",
                f"Trading only while the return entropy is above 0.8 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "entropy",
                "Only trade when the return entropy is below 0.9",
                "Skip entries when the 50-bar return entropy sits above 0.9 (noisy tape).",
                {"entropy_mode": "confirm", "entropy_bars": 50, "entropy_max": 0.9},
                f"Trades when the return entropy was high lost money: {_line(high)}.",
                f"Trading only while the return entropy is below 0.9 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_gk(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "gk_bucket", "low")
    high = _bucket(attribution, "gk_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "gk",
                "Only trade when the Garman-Klass volatility is above 1%",
                "Skip entries when the 20-bar Garman-Klass volatility sits below 1% per bar.",
                {"gk_mode": "above", "gk_bars": 20, "gk_min": 1.0},
                f"Trades when the Garman-Klass volatility was low lost money: {_line(low)}.",
                f"Trading only while the Garman-Klass volatility is above 1% raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "gk",
                "Only trade when the Garman-Klass volatility is below 2.5%",
                "Skip entries when the 20-bar Garman-Klass volatility sits above 2.5% per bar.",
                {"gk_mode": "below", "gk_bars": 20, "gk_max": 2.5},
                f"Trades when the Garman-Klass volatility was high lost money: {_line(high)}.",
                f"Trading only while the Garman-Klass volatility is below 2.5% raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_rvi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "rvi_bucket", "below")
    above = _bucket(attribution, "rvi_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "rvi",
                "Relative Vigor Index confirms the trade",
                "Longs need the Relative Vigor Index (10 bars) above its signal line; shorts need it below.",
                {"rvi_mode": "confirm", "rvi_bars": 10},
                f"Trades when the Relative Vigor Index was below 0 lost money: {_line(below)}.",
                f"Trading only while the Relative Vigor Index confirms the trade raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "rvi",
                "Only trade when the Relative Vigor Index is below 0",
                "Skip entries when the Relative Vigor Index (10 bars) sits above 0.",
                {"rvi_mode": "below", "rvi_bars": 10, "rvi_min": 0.0},
                f"Trades when the Relative Vigor Index was above 0 lost money: {_line(above)}.",
                f"Trading only while the Relative Vigor Index is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_cog(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "cog_bucket", "low")
    high = _bucket(attribution, "cog_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "cog",
                "Center of Gravity confirms the trade",
                "Longs need the Center of Gravity (10 bars) above its signal line; shorts need it below.",
                {"cog_mode": "confirm", "cog_bars": 10},
                f"Trades when the Center of Gravity was low lost money: {_line(low)}.",
                f"Trading only while the Center of Gravity confirms the trade raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "cog",
                "Only trade when the Center of Gravity is below -5.4",
                "Skip entries when the Center of Gravity (10 bars) sits above -5.4.",
                {"cog_mode": "below", "cog_bars": 10, "cog_max": -5.4},
                f"Trades when the Center of Gravity was high lost money: {_line(high)}.",
                f"Trading only while the Center of Gravity is below -5.4 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_stochrsi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "stochrsi_bucket", "low")
    high = _bucket(attribution, "stochrsi_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "stochrsi",
                "Stochastic RSI confirms the trade",
                "Longs need the Stochastic RSI %K above its %D; shorts need it below.",
                {"stochrsi_mode": "confirm", "stochrsi_bars": 14},
                f"Trades when the Stochastic RSI was low lost money: {_line(low)}.",
                f"Trading only while the Stochastic RSI confirms the trade raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "stochrsi",
                "Only trade when the Stochastic RSI is below 80",
                "Skip entries when the Stochastic RSI %K sits above 80.",
                {"stochrsi_mode": "below", "stochrsi_bars": 14, "stochrsi_max": 80.0},
                f"Trades when the Stochastic RSI was high lost money: {_line(high)}.",
                f"Trading only while the Stochastic RSI is below 80 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_zscore(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "zscore_bucket", "low")
    high = _bucket(attribution, "zscore_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "zscore",
                "Z-score confirms the trade side",
                "Longs need the close above its 50-bar mean (z-score above 0); shorts need it below.",
                {"zscore_mode": "confirm", "zscore_bars": 50},
                f"Trades when the z-score was low lost money: {_line(low)}.",
                f"Trading only while the z-score confirms the trade side raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "zscore",
                "Only trade when the z-score is below 1",
                "Skip entries when the close sits more than one standard deviation above its 50-bar mean.",
                {"zscore_mode": "below", "zscore_bars": 50, "zscore_max": 1.0},
                f"Trades when the z-score was high lost money: {_line(high)}.",
                f"Trading only while the z-score is below 1 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_hyg(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "hyg_bucket", "below")
    above = _bucket(attribution, "hyg_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "hyg",
                "Only trade when HYG is above its SMA(50)",
                "Skip entries when the high yield credit ETF is below its SMA(50).",
                {"hyg_mode": "all_above", "hyg_days": 50},
                f"Trades when HYG was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while HYG is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "hyg",
                "Only trade when HYG is below its SMA(50)",
                "Skip entries when the high yield credit ETF is above its SMA(50).",
                {"hyg_mode": "all_below", "hyg_days": 50},
                f"Trades when HYG was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while HYG is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_slv(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "slv_bucket", "below")
    above = _bucket(attribution, "slv_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "slv",
                "Only trade when SLV is above its SMA(50)",
                "Skip entries when the silver ETF is below its SMA(50).",
                {"slv_mode": "all_above", "slv_days": 50},
                f"Trades when SLV was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while SLV is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "slv",
                "Only trade when SLV is below its SMA(50)",
                "Skip entries when the silver ETF is above its SMA(50).",
                {"slv_mode": "all_below", "slv_days": 50},
                f"Trades when SLV was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while SLV is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_smh(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "smh_bucket", "below")
    above = _bucket(attribution, "smh_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "smh",
                "Only trade when SMH is above its SMA(50)",
                "Skip entries when the semiconductor ETF is below its SMA(50).",
                {"smh_mode": "all_above", "smh_days": 50},
                f"Trades when SMH was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while SMH is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "smh",
                "Only trade when SMH is below its SMA(50)",
                "Skip entries when the semiconductor ETF is above its SMA(50).",
                {"smh_mode": "all_below", "smh_days": 50},
                f"Trades when SMH was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while SMH is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_usdjpy(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "usdjpy_bucket", "below")
    above = _bucket(attribution, "usdjpy_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "usdjpy",
                "Only trade when USDJPY is above its SMA(50)",
                "Skip entries when the dollar-yen pair is below its SMA(50).",
                {"usdjpy_mode": "all_above", "usdjpy_days": 50},
                f"Trades when USDJPY was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while USDJPY is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "usdjpy",
                "Only trade when USDJPY is below its SMA(50)",
                "Skip entries when the dollar-yen pair is above its SMA(50).",
                {"usdjpy_mode": "all_below", "usdjpy_days": 50},
                f"Trades when USDJPY was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while USDJPY is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vxn(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "vxn_bucket", "low")
    high = _bucket(attribution, "vxn_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "vxn",
                "Only trade when the VXN/VIX ratio is above 0.9",
                "Skip entries when the tech implied volatility ratio sits below 0.9.",
                {"vxn_mode": "above", "vxn_min": 0.9},
                f"Trades when the VXN/VIX ratio was low lost money: {_line(low)}.",
                f"Trading only while the VXN/VIX ratio is above 0.9 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "vxn",
                "Only trade when the VXN/VIX ratio is below 1",
                "Skip entries when the tech implied volatility ratio sits above 1.",
                {"vxn_mode": "below", "vxn_min": 1.0},
                f"Trades when the VXN/VIX ratio was high lost money: {_line(high)}.",
                f"Trading only while the VXN/VIX ratio is below 1 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out




def rule_elder_ray(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "elder_ray_bucket", "below")
    above = _bucket(attribution, "elder_ray_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "elder_ray",
                "Elder Ray confirms the trade",
                "Longs need Bull Power and Bear Power above 0; shorts need both below 0.",
                {"elder_ray_mode": "confirm", "elder_ray_bars": 13},
                f"Trades when the Elder Ray bull power was below 0 lost money: {_line(below)}.",
                f"Trading only while Elder Ray confirms the trade raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "elder_ray",
                "Only trade when the Elder Ray bull power is below 0",
                "Skip entries when Bull Power sits above 0.",
                {"elder_ray_mode": "below", "elder_ray_min": 0.0},
                f"Trades when the Elder Ray bull power was above 0 lost money: {_line(above)}.",
                f"Trading only while the Elder Ray bull power is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_tsi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "tsi_bucket", "below")
    above = _bucket(attribution, "tsi_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "tsi",
                "True Strength Index confirms the trade",
                "Longs need the TSI above its signal line; shorts need it below.",
                {"tsi_mode": "confirm", "tsi_long": 25, "tsi_short": 13, "tsi_signal": 13},
                f"Trades when the True Strength Index was below 0 lost money: {_line(below)}.",
                f"Trading only while the True Strength Index confirms the trade raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "tsi",
                "Only trade when the True Strength Index is below 0",
                "Skip entries when the TSI sits above 0.",
                {"tsi_mode": "below", "tsi_min": 0.0},
                f"Trades when the True Strength Index was above 0 lost money: {_line(above)}.",
                f"Trading only while the True Strength Index is below 0 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_stc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "stc_bucket", "low")
    high = _bucket(attribution, "stc_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "stc",
                "Schaff Trend Cycle confirms the trade",
                "Longs need the STC above 25; shorts need it below 75.",
                {"stc_mode": "confirm", "stc_low": 25.0, "stc_high": 75.0},
                f"Trades when the Schaff Trend Cycle was low lost money: {_line(low)}.",
                f"Trading only while the Schaff Trend Cycle confirms the trade raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "stc",
                "Only trade when the Schaff Trend Cycle is below 75",
                "Skip entries when the STC sits above 75.",
                {"stc_mode": "below", "stc_high": 75.0},
                f"Trades when the Schaff Trend Cycle was high lost money: {_line(high)}.",
                f"Trading only while the Schaff Trend Cycle is below 75 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_connors_rsi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "connors_bucket", "low")
    high = _bucket(attribution, "connors_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "connors_rsi",
                "Only trade when Connors RSI is above 30",
                "Skip entries when Connors RSI sits below 30.",
                {"connors_mode": "above", "connors_min": 30.0},
                f"Trades when Connors RSI was low lost money: {_line(low)}.",
                f"Trading only while Connors RSI is above 30 raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "connors_rsi",
                "Connors RSI stays below 70",
                "Skip entries when Connors RSI sits above 70.",
                {"connors_mode": "below", "connors_max": 70.0},
                f"Trades when Connors RSI was high lost money: {_line(high)}.",
                f"Trading only while Connors RSI is below 70 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_ultimate_oscillator(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    low = _bucket(attribution, "uo_bucket", "low")
    high = _bucket(attribution, "uo_bucket", "high")
    if _negative(low):
        assert low is not None
        out.append(
            _candidate(
                "ultimate_oscillator",
                "Ultimate Oscillator confirms the trade",
                "Longs need the Ultimate Oscillator above 50; shorts need it below 50.",
                {"uo_mode": "confirm", "uo_min": 50.0},
                f"Trades when the Ultimate Oscillator was low lost money: {_line(low)}.",
                f"Trading only while the Ultimate Oscillator confirms the trade raises {BARS_TEXT}.",
                _score(low, 4.0),
            )
        )
    if _negative(high):
        assert high is not None
        out.append(
            _candidate(
                "ultimate_oscillator",
                "Only trade when the Ultimate Oscillator is below 70",
                "Skip entries when the Ultimate Oscillator sits above 70.",
                {"uo_mode": "below", "uo_min": 70.0},
                f"Trades when the Ultimate Oscillator was high lost money: {_line(high)}.",
                f"Trading only while the Ultimate Oscillator is below 70 raises {BARS_TEXT}.",
                _score(high, 4.0),
            )
        )
    return out


def rule_kama(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "kama_bucket", "below")
    above = _bucket(attribution, "kama_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "kama",
                "Only trade when KAMA is rising",
                "Skip entries when the KAMA slope over the last bar is not positive.",
                {"kama_mode": "above", "kama_min": 0.0},
                f"Trades when the KAMA slope was negative lost money: {_line(below)}.",
                f"Trading only while the KAMA slope is positive raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "kama",
                "Only trade when KAMA is falling",
                "Skip entries when the KAMA slope over the last bar is positive.",
                {"kama_mode": "below", "kama_min": 0.0},
                f"Trades when the KAMA slope was positive lost money: {_line(above)}.",
                f"Trading only while the KAMA slope is negative raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_dbc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "dbc_bucket", "below")
    above = _bucket(attribution, "dbc_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "dbc",
                "Only trade when DBC is above its SMA(50)",
                "Skip entries when the broad commodity ETF is below its SMA(50).",
                {"dbc_mode": "all_above", "dbc_days": 50},
                f"Trades when DBC was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while DBC is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "dbc",
                "Only trade when DBC is below its SMA(50)",
                "Skip entries when the broad commodity ETF is above its SMA(50).",
                {"dbc_mode": "all_below", "dbc_days": 50},
                f"Trades when DBC was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while DBC is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xle(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xle_bucket", "below")
    above = _bucket(attribution, "xle_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xle",
                "Only trade when XLE is above its SMA(50)",
                "Skip entries when the energy ETF is below its SMA(50).",
                {"xle_mode": "all_above", "xle_days": 50},
                f"Trades when XLE was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while XLE is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xle",
                "Only trade when XLE is below its SMA(50)",
                "Skip entries when the energy ETF is above its SMA(50).",
                {"xle_mode": "all_below", "xle_days": 50},
                f"Trades when XLE was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while XLE is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_fxi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "fxi_bucket", "below")
    above = _bucket(attribution, "fxi_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "fxi",
                "Only trade when FXI is above its SMA(50)",
                "Skip entries when the China large-cap ETF is below its SMA(50).",
                {"fxi_mode": "all_above", "fxi_days": 50},
                f"Trades when FXI was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while FXI is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "fxi",
                "Only trade when FXI is below its SMA(50)",
                "Skip entries when the China large-cap ETF is above its SMA(50).",
                {"fxi_mode": "all_below", "fxi_days": 50},
                f"Trades when FXI was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while FXI is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_audjpy(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "audjpy_bucket", "below")
    above = _bucket(attribution, "audjpy_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "audjpy",
                "Only trade when AUDJPY is above its SMA(50)",
                "Skip entries when the AUD/JPY pair is below its SMA(50).",
                {"audjpy_mode": "all_above", "audjpy_days": 50},
                f"Trades when AUDJPY was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while AUDJPY is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "audjpy",
                "Only trade when AUDJPY is below its SMA(50)",
                "Skip entries when the AUD/JPY pair is above its SMA(50).",
                {"audjpy_mode": "all_below", "audjpy_days": 50},
                f"Trades when AUDJPY was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while AUDJPY is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_jnk(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "jnk_bucket", "below")
    above = _bucket(attribution, "jnk_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "jnk",
                "Only trade when JNK is above its SMA(50)",
                "Skip entries when the high yield bond ETF is below its SMA(50).",
                {"jnk_mode": "all_above", "jnk_days": 50},
                f"Trades when JNK was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while JNK is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "jnk",
                "Only trade when JNK is below its SMA(50)",
                "Skip entries when the high yield bond ETF is above its SMA(50).",
                {"jnk_mode": "all_below", "jnk_days": 50},
                f"Trades when JNK was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while JNK is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xlu(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlu_bucket", "below")
    above = _bucket(attribution, "xlu_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlu",
                "Only trade when XLU is above its SMA(50)",
                "Skip entries when the utilities ETF is below its SMA(50).",
                {"xlu_mode": "all_above", "xlu_days": 50},
                f"Trades when XLU was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while XLU is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlu",
                "Only trade when XLU is below its SMA(50)",
                "Skip entries when the utilities ETF is above its SMA(50).",
                {"xlu_mode": "all_below", "xlu_days": 50},
                f"Trades when XLU was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while XLU is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out




def rule_twiggs(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "twiggs_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "twiggs",
                "Twiggs Money Flow confirms the trade",
                "Longs need Twiggs Money Flow above 50; shorts need it below 50.",
                {"twiggs_mode": "confirm", "twiggs_bars": 21},
                f"Trades when the twiggs bucket was below lost money: {_line(bad)}.",
                f"Trading only while the twiggs rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_bbw(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "bbw_bucket", "high")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "bbw",
                "Only trade when the Bollinger bandwidth is below 10%",
                "Skip entries when the Bollinger bandwidth sits above 10%.",
                {"bbw_mode": "below", "bbw_max": 10.0},
                f"Trades when the bbw bucket was high lost money: {_line(bad)}.",
                f"Trading only while the bbw rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_donch(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "donch_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "donch",
                "Only trade when the Donchian width is above 4%",
                "Skip entries when the Donchian width sits below 4%.",
                {"donch_mode": "above", "donch_min": 4.0},
                f"Trades when the donch bucket was low lost money: {_line(bad)}.",
                f"Trading only while the donch rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_cvol(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "cvol_bucket", "above")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "cvol",
                "Only trade when the Chaikin volatility is below 50%",
                "Skip entries when the Chaikin volatility sits above 50%.",
                {"cvol_mode": "below", "cvol_max": 50.0},
                f"Trades when the cvol bucket was above lost money: {_line(bad)}.",
                f"Trading only while the cvol rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_bwmfi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "bwmfi_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "bwmfi",
                "Only trade when the Market Facilitation Index is above 0",
                "Skip entries when the Market Facilitation Index sits at zero.",
                {"bwmfi_mode": "above", "bwmfi_min": 0.0},
                f"Trades when the bwmfi bucket was below lost money: {_line(bad)}.",
                f"Trading only while the bwmfi rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_vhf(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "vhf_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "vhf",
                "Only trade when the Vertical Horizontal Filter is above 0.3",
                "Skip entries when the VHF sits below 0.3.",
                {"vhf_mode": "above", "vhf_min": 0.3},
                f"Trades when the vhf bucket was low lost money: {_line(bad)}.",
                f"Trading only while the vhf rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_mstr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "mstr_bucket", "below")
    above = _bucket(attribution, "mstr_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "mstr",
                "Only trade when MSTR is above its SMA(50)",
                "Skip entries when MSTR is below its SMA(50).",
                {"mstr_mode": "all_above", "mstr_days": 50},
                f"Trades when MSTR was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while MSTR is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "mstr",
                "Only trade when MSTR is below its SMA(50)",
                "Skip entries when MSTR is above its SMA(50).",
                {"mstr_mode": "all_below", "mstr_days": 50},
                f"Trades when MSTR was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while MSTR is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_coin(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "coin_bucket", "below")
    above = _bucket(attribution, "coin_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "coin",
                "Only trade when COIN is above its SMA(50)",
                "Skip entries when COIN is below its SMA(50).",
                {"coin_mode": "all_above", "coin_days": 50},
                f"Trades when COIN was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while COIN is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "coin",
                "Only trade when COIN is below its SMA(50)",
                "Skip entries when COIN is above its SMA(50).",
                {"coin_mode": "all_below", "coin_days": 50},
                f"Trades when COIN was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while COIN is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_iwm(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "iwm_bucket", "below")
    above = _bucket(attribution, "iwm_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "iwm",
                "Only trade when IWM is above its SMA(50)",
                "Skip entries when IWM is below its SMA(50).",
                {"iwm_mode": "all_above", "iwm_days": 50},
                f"Trades when IWM was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while IWM is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "iwm",
                "Only trade when IWM is below its SMA(50)",
                "Skip entries when IWM is above its SMA(50).",
                {"iwm_mode": "all_below", "iwm_days": 50},
                f"Trades when IWM was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while IWM is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vgk(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "vgk_bucket", "below")
    above = _bucket(attribution, "vgk_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "vgk",
                "Only trade when VGK is above its SMA(50)",
                "Skip entries when VGK is below its SMA(50).",
                {"vgk_mode": "all_above", "vgk_days": 50},
                f"Trades when VGK was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while VGK is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "vgk",
                "Only trade when VGK is below its SMA(50)",
                "Skip entries when VGK is above its SMA(50).",
                {"vgk_mode": "all_below", "vgk_days": 50},
                f"Trades when VGK was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while VGK is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ung(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ung_bucket", "below")
    above = _bucket(attribution, "ung_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "ung",
                "Only trade when UNG is above its SMA(50)",
                "Skip entries when UNG is below its SMA(50).",
                {"ung_mode": "all_above", "ung_days": 50},
                f"Trades when UNG was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while UNG is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "ung",
                "Only trade when UNG is below its SMA(50)",
                "Skip entries when UNG is above its SMA(50).",
                {"ung_mode": "all_below", "ung_days": 50},
                f"Trades when UNG was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while UNG is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_usdcad(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "usdcad_bucket", "below")
    above = _bucket(attribution, "usdcad_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "usdcad",
                "Only trade when USDCAD is above its SMA(50)",
                "Skip entries when USDCAD is below its SMA(50).",
                {"usdcad_mode": "all_above", "usdcad_days": 50},
                f"Trades when USDCAD was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while USDCAD is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "usdcad",
                "Only trade when USDCAD is below its SMA(50)",
                "Skip entries when USDCAD is above its SMA(50).",
                {"usdcad_mode": "all_below", "usdcad_days": 50},
                f"Trades when USDCAD was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while USDCAD is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out




def rule_coppock(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "coppock_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "coppock",
                "Coppock curve confirms the trade",
                "Longs need the Coppock curve above 0; shorts need it below 0.",
                {"coppock_mode": "confirm", "coppock_long": 14, "coppock_short": 11, "coppock_wma": 10},
                f"Trades when the coppock bucket was below lost money: {_line(bad)}.",
                f"Trading only while the coppock rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_impulse(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "impulse_bucket", "neutral")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "impulse",
                "Elder Impulse confirms the trade",
                "Longs need the impulse up; shorts need it down.",
                {"impulse_mode": "confirm"},
                f"Trades when the impulse bucket was neutral lost money: {_line(bad)}.",
                f"Trading only while the impulse rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_adxr(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "adxr_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "adxr",
                "Only trade when the ADX rating is above 25",
                "Skip entries when the ADX rating sits below 25.",
                {"adxr_mode": "above", "adxr_min": 25.0},
                f"Trades when the adxr bucket was low lost money: {_line(bad)}.",
                f"Trading only while the adxr rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_t3(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "t3_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "t3",
                "Only trade when the T3 slope is above 0",
                "Skip entries when the T3 moving average slope is negative.",
                {"t3_mode": "above", "t3_min": 0.0},
                f"Trades when the t3 bucket was below lost money: {_line(bad)}.",
                f"Trading only while the t3 rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_linreg(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "linreg_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "linreg",
                "Only trade when the linear regression R2 is above 0.5",
                "Skip entries when the 20-bar R2 sits below 0.5.",
                {"linreg_mode": "above", "linreg_r2_min": 0.5},
                f"Trades when the linreg bucket was low lost money: {_line(bad)}.",
                f"Trading only while the linreg rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_range(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "range_bucket", "high")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "range",
                "Only trade when the bar range is below the average",
                "Skip entries when the last bar range is above 0.8 times the 7-bar average.",
                {"range_mode": "below", "range_max": 0.8},
                f"Trades when the range bucket was high lost money: {_line(bad)}.",
                f"Trading only while the range rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_xlf(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlf_bucket", "below")
    above = _bucket(attribution, "xlf_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlf",
                "Only trade when XLF is above its SMA(50)",
                "Skip entries when XLF is below its SMA(50).",
                {"xlf_mode": "all_above", "xlf_days": 50},
                f"Trades when XLF was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while XLF is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlf",
                "Only trade when XLF is below its SMA(50)",
                "Skip entries when XLF is above its SMA(50).",
                {"xlf_mode": "all_below", "xlf_days": 50},
                f"Trades when XLF was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while XLF is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xlk(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlk_bucket", "below")
    above = _bucket(attribution, "xlk_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlk",
                "Only trade when XLK is above its SMA(50)",
                "Skip entries when XLK is below its SMA(50).",
                {"xlk_mode": "all_above", "xlk_days": 50},
                f"Trades when XLK was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while XLK is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlk",
                "Only trade when XLK is below its SMA(50)",
                "Skip entries when XLK is above its SMA(50).",
                {"xlk_mode": "all_below", "xlk_days": 50},
                f"Trades when XLK was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while XLK is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_lqd(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "lqd_bucket", "below")
    above = _bucket(attribution, "lqd_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "lqd",
                "Only trade when LQD is above its SMA(50)",
                "Skip entries when LQD is below its SMA(50).",
                {"lqd_mode": "all_above", "lqd_days": 50},
                f"Trades when LQD was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while LQD is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "lqd",
                "Only trade when LQD is below its SMA(50)",
                "Skip entries when LQD is above its SMA(50).",
                {"lqd_mode": "all_below", "lqd_days": 50},
                f"Trades when LQD was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while LQD is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_gvz(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "gvz_bucket", "below")
    above = _bucket(attribution, "gvz_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "gvz",
                "Only trade when GVZ is above its SMA(50)",
                "Skip entries when GVZ is below its SMA(50).",
                {"gvz_mode": "all_above", "gvz_days": 50},
                f"Trades when GVZ was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while GVZ is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "gvz",
                "Only trade when GVZ is below its SMA(50)",
                "Skip entries when GVZ is above its SMA(50).",
                {"gvz_mode": "all_below", "gvz_days": 50},
                f"Trades when GVZ was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while GVZ is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ewj(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ewj_bucket", "below")
    above = _bucket(attribution, "ewj_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "ewj",
                "Only trade when EWJ is above its SMA(50)",
                "Skip entries when EWJ is below its SMA(50).",
                {"ewj_mode": "all_above", "ewj_days": 50},
                f"Trades when EWJ was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while EWJ is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "ewj",
                "Only trade when EWJ is below its SMA(50)",
                "Skip entries when EWJ is above its SMA(50).",
                {"ewj_mode": "all_below", "ewj_days": 50},
                f"Trades when EWJ was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while EWJ is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xlp(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlp_bucket", "below")
    above = _bucket(attribution, "xlp_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlp",
                "Only trade when USDCAD is above its SMA(50)",
                "Skip entries when USDCAD is below its SMA(50).",
                {"xlp_mode": "all_above", "xlp_days": 50},
                f"Trades when USDCAD was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while USDCAD is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlp",
                "Only trade when USDCAD is below its SMA(50)",
                "Skip entries when USDCAD is above its SMA(50).",
                {"xlp_mode": "all_below", "xlp_days": 50},
                f"Trades when USDCAD was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while USDCAD is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_hma(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "hma_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "hma",
                "Only trade when the Hull moving average slope is above 0",
                "Skip entries when the HMA(20) slope is negative.",
                {"hma_mode": "above", "hma_bars": 20, "hma_min": 0.0},
                f"Trades when the hma bucket was below lost money: {_line(bad)}.",
                f"Trading only while the hma rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_alma(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "alma_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "alma",
                "Only trade when the ALMA slope is above 0",
                "Skip entries when the ALMA(21) slope is negative.",
                {"alma_mode": "above", "alma_bars": 21, "alma_offset": 0.85, "alma_sigma": 6.0, "alma_min": 0.0},
                f"Trades when the alma bucket was below lost money: {_line(bad)}.",
                f"Trading only while the alma rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_cmo(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "cmo_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "cmo",
                "Only trade when the Chande Momentum Oscillator is above 0",
                "Skip entries when CMO(14) sits below 0.",
                {"cmo_mode": "above", "cmo_bars": 14, "cmo_min": 0.0},
                f"Trades when the cmo bucket was low lost money: {_line(bad)}.",
                f"Trading only while the cmo rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_yz(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "yz_bucket", "high")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "yz_ratio",
                "Only trade when the Yang-Zhang volatility ratio is below 1",
                "Skip entries when the 10-bar Yang-Zhang volatility is above the 50-bar one.",
                {"yz_mode": "below", "yz_short": 10, "yz_long": 50, "yz_ratio": 1.0},
                f"Trades when the yz bucket was high lost money: {_line(bad)}.",
                f"Trading only while the yz rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_variance_ratio(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "variance_ratio_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "variance_ratio",
                "Only trade when the variance ratio is above 1",
                "Skip entries when the 5-bar variance ratio sits below 1 (mean reverting).",
                {"variance_ratio_mode": "above", "variance_ratio_bars": 100, "variance_ratio_step": 5, "variance_ratio_min": 1.0},
                f"Trades when the variance_ratio bucket was low lost money: {_line(bad)}.",
                f"Trading only while the variance_ratio rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_mcginley(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "mcginley_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "mcginley",
                "Only trade when the McGinley Dynamic slope is above 0",
                "Skip entries when the McGinley(14) slope is negative.",
                {"mcginley_mode": "above", "mcginley_bars": 14, "mcginley_min": 0.0},
                f"Trades when the mcginley bucket was below lost money: {_line(bad)}.",
                f"Trading only while the mcginley rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_cyclicals(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "cyclicals_bucket", "below")
    above = _bucket(attribution, "cyclicals_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "cyclicals",
                "Only trade when cyclicals beat defensives (XLY/XLP above its SMA(50))",
                "Skip entries when the XLY/XLP ratio is below its SMA(50).",
                {"cyclicals_mode": "all_above", "cyclicals_days": 50},
                f"Trades when the cyclicals ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the cyclicals ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "cyclicals",
                "Only trade when cyclicals lag defensives (XLY/XLP below its SMA(50))",
                "Skip entries when the XLY/XLP ratio is above its SMA(50).",
                {"cyclicals_mode": "all_below", "cyclicals_days": 50},
                f"Trades when the cyclicals ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the cyclicals ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_energy_health(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "energy_health_bucket", "below")
    above = _bucket(attribution, "energy_health_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "energy_health",
                "Only trade when energy beats health (XLE/XLV above its SMA(50))",
                "Skip entries when the XLE/XLV ratio is below its SMA(50).",
                {"energy_health_mode": "all_above", "energy_health_days": 50},
                f"Trades when the energy/health ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the energy/health ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "energy_health",
                "Only trade when energy lags health (XLE/XLV below its SMA(50))",
                "Skip entries when the XLE/XLV ratio is above its SMA(50).",
                {"energy_health_mode": "all_below", "energy_health_days": 50},
                f"Trades when the energy/health ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the energy/health ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_breakeven(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "breakeven_bucket", "below")
    above = _bucket(attribution, "breakeven_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "breakeven",
                "Only trade when the inflation breakeven (TIP/TLT) is above its SMA(50)",
                "Skip entries when the TIP/TLT ratio is below its SMA(50).",
                {"breakeven_mode": "all_above", "breakeven_days": 50},
                f"Trades when the breakeven ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the breakeven ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "breakeven",
                "Only trade when the inflation breakeven (TIP/TLT) is below its SMA(50)",
                "Skip entries when the TIP/TLT ratio is above its SMA(50).",
                {"breakeven_mode": "all_below", "breakeven_days": 50},
                f"Trades when the breakeven ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the breakeven ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_gdx(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "gdx_bucket", "below")
    above = _bucket(attribution, "gdx_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "gdx",
                "Only trade when GDX is above its SMA(50)",
                "Skip entries when the gold miners ETF is below its SMA(50).",
                {"gdx_mode": "all_above", "gdx_days": 50},
                f"Trades when GDX was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while GDX is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "gdx",
                "Only trade when GDX is below its SMA(50)",
                "Skip entries when the gold miners ETF is above its SMA(50).",
                {"gdx_mode": "all_below", "gdx_days": 50},
                f"Trades when GDX was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while GDX is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ewg(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ewg_bucket", "below")
    above = _bucket(attribution, "ewg_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "ewg",
                "Only trade when EWG is above its SMA(50)",
                "Skip entries when the Germany ETF is below its SMA(50).",
                {"ewg_mode": "all_above", "ewg_days": 50},
                f"Trades when EWG was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while EWG is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "ewg",
                "Only trade when EWG is below its SMA(50)",
                "Skip entries when the Germany ETF is above its SMA(50).",
                {"ewg_mode": "all_below", "ewg_days": 50},
                f"Trades when EWG was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while EWG is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_turn_of_month(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    inside = _bucket(attribution, "turn_of_month_bucket", "in")
    outside = _bucket(attribution, "turn_of_month_bucket", "out")
    if _negative(inside):
        assert inside is not None
        out.append(
            _candidate(
                "turn_of_month",
                "Skip the turn of the month",
                "Skip entries on the last day of a month and the first three days of the next.",
                {"turn_of_month_mode": "skip", "turn_of_month_days": 3},
                f"Trades at the turn of the month lost money: {_line(inside)}.",
                f"Skipping the turn of the month raises {BARS_TEXT}.",
                _score(inside, 4.0),
            )
        )
    if _negative(outside):
        assert outside is not None
        out.append(
            _candidate(
                "turn_of_month",
                "Only trade the turn of the month",
                "Enter only on the last day of a month and the first three days of the next.",
                {"turn_of_month_mode": "only", "turn_of_month_days": 3},
                f"Trades outside the turn of the month lost money: {_line(outside)}.",
                f"Trading only the turn of the month raises {BARS_TEXT}.",
                _score(outside, 4.0),
            )
        )
    return out


def rule_ha(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "ha_bucket", "down")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "ha",
                "Only trade with the Heikin-Ashi candle colour",
                "Longs need a green Heikin-Ashi candle and shorts need a red one.",
                {"ha_mode": "confirm"},
                f"Trades when the Heikin-Ashi candle was red lost money: {_line(bad)}.",
                f"Trading only with the Heikin-Ashi candle colour raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_cks(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "cks_bucket", "below_short")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "cks",
                "Only trade with the Chande Kroll stop",
                "Longs need a close above the long stop and shorts need a close below the short stop.",
                {"cks_mode": "confirm", "cks_bars": 10, "cks_atr": 10, "cks_mult": 1.0},
                f"Trades when the close was below the Chande Kroll short stop lost money: {_line(bad)}.",
                f"Trading only with the Chande Kroll stop raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_zlema(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "zlema_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "zlema",
                "Only trade when the zero-lag EMA slope is above 0",
                "Skip entries when the ZLEMA(20) slope is negative.",
                {"zlema_mode": "above", "zlema_bars": 20, "zlema_min": 0.0},
                f"Trades when the zlema bucket was below lost money: {_line(bad)}.",
                f"Trading only while the zlema rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_laguerre(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "laguerre_bucket", "low")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "laguerre",
                "Only trade when the Laguerre RSI is above 0.5",
                "Skip entries when the Laguerre RSI with gamma 0.5 is below 0.5.",
                {"laguerre_mode": "above", "laguerre_gamma": 0.5, "laguerre_min": 0.5},
                f"Trades when the laguerre bucket was low lost money: {_line(bad)}.",
                f"Trading only while the laguerre rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_vol_osc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "vol_osc_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "vol_osc",
                "Only trade when the volume oscillator is above 0",
                "Skip entries when the 5/20 volume oscillator is below 0%.",
                {"vol_osc_mode": "above", "vol_osc_short": 5, "vol_osc_long": 20, "vol_osc_min": 0.0},
                f"Trades when the vol_osc bucket was below lost money: {_line(bad)}.",
                f"Trading only while the vol_osc rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_ad(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "ad_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "ad",
                "Only trade when the A/D line slope is above 0",
                "Skip entries when the 20-bar accumulation/distribution line slope is negative.",
                {"ad_mode": "above", "ad_bars": 20, "ad_min": 0.0},
                f"Trades when the ad bucket was below lost money: {_line(bad)}.",
                f"Trading only while the ad rule holds raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_value_growth(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "value_growth_bucket", "below")
    above = _bucket(attribution, "value_growth_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "value_growth",
                "Only trade when value beats growth (VTV/VUG above its SMA(50))",
                "Skip entries when the VTV/VUG ratio is below its SMA(50).",
                {"value_growth_mode": "all_above", "value_growth_days": 50},
                f"Trades when the value/growth ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the value/growth ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "value_growth",
                "Only trade when growth beats value (VTV/VUG below its SMA(50))",
                "Skip entries when the VTV/VUG ratio is above its SMA(50).",
                {"value_growth_mode": "all_below", "value_growth_days": 50},
                f"Trades when the value/growth ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the value/growth ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_nasdaq(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "nasdaq_bucket", "below")
    above = _bucket(attribution, "nasdaq_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "nasdaq",
                "Only trade when tech leads (QQQ/SPX above its SMA(50))",
                "Skip entries when the QQQ/SPX ratio is below its SMA(50).",
                {"nasdaq_mode": "all_above", "nasdaq_days": 50},
                f"Trades when the Nasdaq/S&P 500 ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the Nasdaq/S&P 500 ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "nasdaq",
                "Only trade when tech lags (QQQ/SPX below its SMA(50))",
                "Skip entries when the QQQ/SPX ratio is above its SMA(50).",
                {"nasdaq_mode": "all_below", "nasdaq_days": 50},
                f"Trades when the Nasdaq/S&P 500 ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the Nasdaq/S&P 500 ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_credit_ratio(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "credit_ratio_bucket", "below")
    above = _bucket(attribution, "credit_ratio_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "credit_ratio",
                "Only trade when credit risk is calm (HYG/LQD above its SMA(50))",
                "Skip entries when the HYG/LQD ratio is below its SMA(50).",
                {"credit_ratio_mode": "all_above", "credit_ratio_days": 50},
                f"Trades when the credit ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the credit ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "credit_ratio",
                "Only trade when credit risk is high (HYG/LQD below its SMA(50))",
                "Skip entries when the HYG/LQD ratio is above its SMA(50).",
                {"credit_ratio_mode": "all_below", "credit_ratio_days": 50},
                f"Trades when the credit ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the credit ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xbi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xbi_bucket", "below")
    above = _bucket(attribution, "xbi_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xbi",
                "Only trade when biotech is above its SMA(50)",
                "Skip entries when XBI is below its SMA(50).",
                {"xbi_mode": "all_above", "xbi_days": 50},
                f"Trades when XBI was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while XBI is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xbi",
                "Only trade when biotech is below its SMA(50)",
                "Skip entries when XBI is above its SMA(50).",
                {"xbi_mode": "all_below", "xbi_days": 50},
                f"Trades when XBI was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while XBI is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_kre(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "kre_bucket", "below")
    above = _bucket(attribution, "kre_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "kre",
                "Only trade when regional banks are above their SMA(50)",
                "Skip entries when KRE is below its SMA(50).",
                {"kre_mode": "all_above", "kre_days": 50},
                f"Trades when KRE was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while KRE is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "kre",
                "Only trade when regional banks are below their SMA(50)",
                "Skip entries when KRE is above its SMA(50).",
                {"kre_mode": "all_below", "kre_days": 50},
                f"Trades when KRE was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while KRE is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_presidential(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for year in (1, 2, 3, 4):
        bad = _bucket(attribution, "presidential_bucket", str(year))
        if _negative(bad):
            assert bad is not None
            out.append(
                _candidate(
                    "presidential",
                    f"Skip year {year} of the presidential term",
                    f"Skip entries in year {year} of the four-year US presidential term.",
                    {"presidential_mode": "skip", "presidential_year": year},
                    f"Trades in year {year} of the presidential term lost money: {_line(bad)}.",
                    f"Skipping year {year} of the presidential term raises {BARS_TEXT}.",
                    _score(bad, 4.0),
                )
            )
    return out


def rule_pivot(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "pivot_bucket", "below_p")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "pivot",
                "Only trade when the close is above the daily pivot",
                "Skip entries when the close is below the classic pivot point of the previous day.",
                {"pivot_mode": "above", "pivot_level": "p"},
                f"Trades when the close was below the pivot lost money: {_line(below)}.",
                f"Trading only above the daily pivot raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    above = _bucket(attribution, "pivot_bucket", "above_r1")
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "pivot",
                "Only trade when the close is below R1",
                "Skip entries when the close is above the first resistance of the previous day.",
                {"pivot_mode": "below", "pivot_level": "r1"},
                f"Trades when the close was above R1 lost money: {_line(above)}.",
                f"Trading only below R1 raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_orb(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "orb_bucket", "inside")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "orb",
                "Only trade when the close is above the opening range high",
                "Skip entries when the close is inside the first 4h bar range of the UTC day.",
                {"orb_mode": "above"},
                f"Trades inside the opening range lost money: {_line(bad)}.",
                f"Trading only above the opening range high raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_nvi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "nvi_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "nvi",
                "Only trade when the Negative Volume Index slope is above 0",
                "Skip entries when the 20-bar NVI slope is negative.",
                {"nvi_mode": "above", "nvi_bars": 20, "nvi_min": 0.0},
                f"Trades when the NVI slope was below 0 lost money: {_line(bad)}.",
                f"Trading only while the NVI slope is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_pvi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "pvi_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "pvi",
                "Only trade when the Positive Volume Index slope is above 0",
                "Skip entries when the 20-bar PVI slope is negative.",
                {"pvi_mode": "above", "pvi_bars": 20, "pvi_min": 0.0},
                f"Trades when the PVI slope was below 0 lost money: {_line(bad)}.",
                f"Trading only while the PVI slope is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_avwap(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "avwap_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "avwap",
                "Only trade when the close is above the monthly anchored VWAP",
                "Skip entries when the close is more than 0% below the VWAP anchored at the start of the month.",
                {"avwap_mode": "above", "avwap_min": 0.0},
                f"Trades below the monthly anchored VWAP lost money: {_line(bad)}.",
                f"Trading only above the monthly anchored VWAP raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_darvas(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "darvas_bucket", "inside")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "darvas",
                "Only trade when the close is above the Darvas box high",
                "Skip entries when the close is inside the 20-bar Darvas box.",
                {"darvas_mode": "above", "darvas_bars": 20},
                f"Trades inside the Darvas box lost money: {_line(bad)}.",
                f"Trading only above the Darvas box high raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_moon(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for phase in ("new", "full"):
        bad = _bucket(attribution, "moon_bucket", phase)
        if _negative(bad):
            assert bad is not None
            out.append(
                _candidate(
                    "moon",
                    f"Skip the {phase} moon window",
                    f"Skip entries within 2 days of the {phase} moon.",
                    {"moon_mode": "skip", "moon_phase": phase, "moon_days": 2},
                    f"Trades in the {phase} moon window lost money: {_line(bad)}.",
                    f"Skipping the {phase} moon window raises {BARS_TEXT}.",
                    _score(bad, 4.0),
                )
            )
    return out


def rule_xlc(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlc_bucket", "below")
    above = _bucket(attribution, "xlc_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlc",
                "Only trade when communication services lead (XLC/SPX above its SMA(50))",
                "Skip entries when the XLC/SPX ratio is below its SMA(50).",
                {"xlc_mode": "all_above", "xlc_days": 50},
                f"Trades when the XLC/SPX ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the XLC/SPX ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlc",
                "Only trade when communication services lag (XLC/SPX below its SMA(50))",
                "Skip entries when the XLC/SPX ratio is above its SMA(50).",
                {"xlc_mode": "all_below", "xlc_days": 50},
                f"Trades when the XLC/SPX ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the XLC/SPX ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xli(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xli_bucket", "below")
    above = _bucket(attribution, "xli_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xli",
                "Only trade when industrials lead (XLI/SPX above its SMA(50))",
                "Skip entries when the XLI/SPX ratio is below its SMA(50).",
                {"xli_mode": "all_above", "xli_days": 50},
                f"Trades when the XLI/SPX ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the XLI/SPX ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xli",
                "Only trade when industrials lag (XLI/SPX below its SMA(50))",
                "Skip entries when the XLI/SPX ratio is above its SMA(50).",
                {"xli_mode": "all_below", "xli_days": 50},
                f"Trades when the XLI/SPX ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the XLI/SPX ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_xlb(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "xlb_bucket", "below")
    above = _bucket(attribution, "xlb_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "xlb",
                "Only trade when materials lead (XLB/SPX above its SMA(50))",
                "Skip entries when the XLB/SPX ratio is below its SMA(50).",
                {"xlb_mode": "all_above", "xlb_days": 50},
                f"Trades when the XLB/SPX ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the XLB/SPX ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "xlb",
                "Only trade when materials lag (XLB/SPX below its SMA(50))",
                "Skip entries when the XLB/SPX ratio is above its SMA(50).",
                {"xlb_mode": "all_below", "xlb_days": 50},
                f"Trades when the XLB/SPX ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the XLB/SPX ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_ibit(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "ibit_bucket", "below")
    above = _bucket(attribution, "ibit_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "ibit",
                "Only trade when IBIT is above its SMA(50)",
                "Skip entries when the spot Bitcoin ETF is below its SMA(50).",
                {"ibit_mode": "all_above", "ibit_days": 50},
                f"Trades when IBIT was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while IBIT is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "ibit",
                "Only trade when IBIT is below its SMA(50)",
                "Skip entries when the spot Bitcoin ETF is above its SMA(50).",
                {"ibit_mode": "all_below", "ibit_days": 50},
                f"Trades when IBIT was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while IBIT is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_vnq(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, "vnq_bucket", "below")
    above = _bucket(attribution, "vnq_bucket", "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                "vnq",
                "Only trade when real estate leads (VNQ/SPX above its SMA(50))",
                "Skip entries when the VNQ/SPX ratio is below its SMA(50).",
                {"vnq_mode": "all_above", "vnq_days": 50},
                f"Trades when the VNQ/SPX ratio was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the VNQ/SPX ratio is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                "vnq",
                "Only trade when real estate lags (VNQ/SPX below its SMA(50))",
                "Skip entries when the VNQ/SPX ratio is above its SMA(50).",
                {"vnq_mode": "all_below", "vnq_days": 50},
                f"Trades when the VNQ/SPX ratio was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the VNQ/SPX ratio is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_frama(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "frama_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "frama",
                "Only trade when the FRAMA slope is above 0",
                "Skip entries when the 16-bar Fractal Adaptive Moving Average slope is negative.",
                {"frama_mode": "above", "frama_bars": 16},
                f"Trades when the FRAMA slope was below 0 lost money: {_line(bad)}.",
                f"Trading only while the FRAMA slope is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_ppo(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "ppo_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "ppo",
                "Only trade when the PPO histogram is above 0",
                "Skip entries when the Percentage Price Oscillator histogram is negative.",
                {"ppo_mode": "above", "ppo_fast": 12, "ppo_slow": 26, "ppo_signal": 9},
                f"Trades when the PPO histogram was below 0 lost money: {_line(bad)}.",
                f"Trading only while the PPO histogram is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_smi(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "smi_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "smi",
                "Only trade when the SMI is above -40",
                "Skip entries when the Stochastic Momentum Index is below -40.",
                {"smi_mode": "above", "smi_bars": 14, "smi_smooth": 3, "smi_min": -40.0},
                f"Trades when the SMI was below -40 lost money: {_line(bad)}.",
                f"Trading only while the SMI is above -40 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_pfe(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "pfe_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "pfe",
                "Only trade when the PFE is above 0",
                "Skip entries when the Polarized Fractal Efficiency is negative.",
                {"pfe_mode": "above", "pfe_bars": 10, "pfe_min": 0.0},
                f"Trades when the PFE was below 0 lost money: {_line(bad)}.",
                f"Trading only while the PFE is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_renko(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "renko_bucket", "down")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "renko",
                "Only trade when the Renko brick is up",
                "Skip entries when the last Renko brick is down.",
                {"renko_mode": "up", "renko_atr": 1.0},
                f"Trades when the Renko brick was down lost money: {_line(bad)}.",
                f"Trading only while the Renko brick is up raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_cfo(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    bad = _bucket(attribution, "cfo_bucket", "below")
    if _negative(bad):
        assert bad is not None
        out.append(
            _candidate(
                "cfo",
                "Only trade when the Chande forecast oscillator is above 0",
                "Skip entries when the 14-bar Chande Forecast Oscillator is negative.",
                {"cfo_mode": "above", "cfo_bars": 14, "cfo_min": 0.0},
                f"Trades when the CFO was below 0 lost money: {_line(bad)}.",
                f"Trading only while the CFO is above 0 raises {BARS_TEXT}.",
                _score(bad, 4.0),
            )
        )
    return out


def rule_opex(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    opex = _bucket(attribution, "opex_bucket", "opex")
    if _negative(opex):
        assert opex is not None
        out.append(
            _candidate(
                "opex",
                "Skip the options expiration week",
                "Skip entries in the Monday to Friday week of the third Friday of the month.",
                {"opex_mode": "skip"},
                f"Trades in the options expiration week lost money: {_line(opex)}.",
                f"Skipping the options expiration week raises {BARS_TEXT}.",
                _score(opex, 4.0),
            )
        )
    normal = _bucket(attribution, "opex_bucket", "normal")
    if _negative(normal):
        assert normal is not None
        out.append(
            _candidate(
                "opex",
                "Only trade in the options expiration week",
                "Skip entries outside the Monday to Friday week of the third Friday of the month.",
                {"opex_mode": "only"},
                f"Trades outside the options expiration week lost money: {_line(normal)}.",
                f"Trading only in the options expiration week raises {BARS_TEXT}.",
                _score(normal, 4.0),
            )
        )
    return out


def _macro_rule(
    attribution: dict[str, Any],
    family: str,
    bucket: str,
    label: str,
    above_name: str,
    above_rule: str,
    below_name: str,
    below_rule: str,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    below = _bucket(attribution, bucket, "below")
    above = _bucket(attribution, bucket, "above")
    if _negative(below):
        assert below is not None
        out.append(
            _candidate(
                family,
                above_name,
                above_rule,
                {f"{family}_mode": "all_above", f"{family}_days": 50},
                f"Trades when the {label} was below its SMA(50) lost money: {_line(below)}.",
                f"Trading only while the {label} is above its SMA(50) raises {BARS_TEXT}.",
                _score(below, 4.0),
            )
        )
    if _negative(above):
        assert above is not None
        out.append(
            _candidate(
                family,
                below_name,
                below_rule,
                {f"{family}_mode": "all_below", f"{family}_days": 50},
                f"Trades when the {label} was above its SMA(50) lost money: {_line(above)}.",
                f"Trading only while the {label} is below its SMA(50) raises {BARS_TEXT}.",
                _score(above, 4.0),
            )
        )
    return out


def rule_soxx(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    return _macro_rule(
        attribution,
        "soxx",
        "soxx_bucket",
        "SOXX/SPX ratio",
        "Only trade when semiconductors lead (SOXX/SPX above its SMA(50))",
        "Skip entries when the SOXX/SPX ratio is below its SMA(50).",
        "Only trade when semiconductors lag (SOXX/SPX below its SMA(50))",
        "Skip entries when the SOXX/SPX ratio is above its SMA(50).",
    )


def rule_itb(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    return _macro_rule(
        attribution,
        "itb",
        "itb_bucket",
        "ITB/SPX ratio",
        "Only trade when home construction leads (ITB/SPX above its SMA(50))",
        "Skip entries when the ITB/SPX ratio is below its SMA(50).",
        "Only trade when home construction lags (ITB/SPX below its SMA(50))",
        "Skip entries when the ITB/SPX ratio is above its SMA(50).",
    )


def rule_xrt(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    return _macro_rule(
        attribution,
        "xrt",
        "xrt_bucket",
        "XRT/SPX ratio",
        "Only trade when retail leads (XRT/SPX above its SMA(50))",
        "Skip entries when the XRT/SPX ratio is below its SMA(50).",
        "Only trade when retail lags (XRT/SPX below its SMA(50))",
        "Skip entries when the XRT/SPX ratio is above its SMA(50).",
    )


def rule_ewz(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    return _macro_rule(
        attribution,
        "ewz",
        "ewz_bucket",
        "EWZ/SPX ratio",
        "Only trade when Brazil leads (EWZ/SPX above its SMA(50))",
        "Skip entries when the EWZ/SPX ratio is below its SMA(50).",
        "Only trade when Brazil lags (EWZ/SPX below its SMA(50))",
        "Skip entries when the EWZ/SPX ratio is above its SMA(50).",
    )


def rule_mara(attribution: dict[str, Any], base: dict[str, Any]) -> list[dict[str, Any]]:
    return _macro_rule(
        attribution,
        "mara",
        "mara_bucket",
        "MARA",
        "Only trade when the crypto miner MARA is above its SMA(50)",
        "Skip entries when MARA is below its SMA(50).",
        "Only trade when the crypto miner MARA is below its SMA(50)",
        "Skip entries when MARA is above its SMA(50).",
    )


RULES: tuple[Callable[[dict[str, Any], dict[str, Any]], list[dict[str, Any]]], ...] = (
    rule_weekday,
    rule_month,
    rule_hour,
    rule_adx_min,
    rule_adx_max,
    rule_rsi,
    rule_atr,
    rule_breakout,
    rule_trail,
    rule_stop,
    rule_channel,
    rule_filter,
    rule_long_only,
    rule_volume,
    rule_volume_weak,
    rule_body,
    rule_momentum,
    rule_atr_ratio,
    rule_filter_slope,
    rule_long_only_weak,
    rule_breadth,
    rule_ethbtc,
    rule_squeeze,
    rule_xs_momentum,
    rule_spx_corr,
    rule_dxy,
    rule_stables,
    rule_etf,
    rule_oi,
    rule_funding_extreme,
    rule_wick,
    rule_rsi_divergence,
    rule_btc_corr,
    rule_eth_btc_corr,
    rule_vol_rank,
    rule_liquidity,
    rule_funding_oi,
    rule_vix,
    rule_yield,
    rule_gold,
    rule_basis,
    rule_day_of_month,
    rule_streak,
    rule_high_distance,
    rule_obv,
    rule_taker,
    rule_top_trader,
    rule_dvol,
    rule_yield_curve,
    rule_credit,
    rule_copper_gold,
    rule_spx_trend,
    rule_alt_season,
    rule_dispersion,
    rule_vwap,
    rule_macd,
    rule_stochastic,
    rule_bollinger,
    rule_mfi,
    rule_cci,
    rule_supertrend,
    rule_ichimoku,
    rule_oil,
    rule_carry,
    rule_vix_term,
    rule_halving,
    rule_psar,
    rule_keltner,
    rule_williams_r,
    rule_roc,
    rule_aroon,
    rule_cmf,
    rule_ao,
    rule_parkinson,
    rule_move,
    rule_skew,
    rule_rut,
    rule_arkk,
    rule_vortex,
    rule_trix,
    rule_klinger,
    rule_force,
    rule_eom,
    rule_chandelier,
    rule_efficiency,
    rule_ulcer,
    rule_eem,
    rule_wgmi,
    rule_vix9d,
    rule_vvix,
    rule_ttm,
    rule_chaikin_osc,
    rule_dpo,
    rule_kst,
    rule_mass,
    rule_bop,
    rule_fisher,
    rule_pvt,
    rule_realized_skew,
    rule_vrp,
    rule_tlt,
    rule_autocorr,
    rule_hurst,
    rule_entropy,
    rule_gk,
    rule_rvi,
    rule_cog,
    rule_stochrsi,
    rule_zscore,
    rule_hyg,
    rule_slv,
    rule_smh,
    rule_usdjpy,
    rule_vxn,
    rule_elder_ray,
    rule_tsi,
    rule_stc,
    rule_connors_rsi,
    rule_ultimate_oscillator,
    rule_kama,
    rule_dbc,
    rule_xle,
    rule_fxi,
    rule_audjpy,
    rule_jnk,
    rule_xlu,
    rule_twiggs,
    rule_bbw,
    rule_donch,
    rule_cvol,
    rule_bwmfi,
    rule_vhf,
    rule_mstr,
    rule_coin,
    rule_iwm,
    rule_vgk,
    rule_ung,
    rule_usdcad,
    rule_coppock,
    rule_impulse,
    rule_adxr,
    rule_t3,
    rule_linreg,
    rule_range,
    rule_xlf,
    rule_xlk,
    rule_lqd,
    rule_gvz,
    rule_ewj,
    rule_xlp,
    rule_hma,
    rule_alma,
    rule_cmo,
    rule_yz,
    rule_variance_ratio,
    rule_mcginley,
    rule_cyclicals,
    rule_energy_health,
    rule_breakeven,
    rule_gdx,
    rule_ewg,
    rule_turn_of_month,
    rule_ha,
    rule_cks,
    rule_zlema,
    rule_laguerre,
    rule_vol_osc,
    rule_ad,
    rule_value_growth,
    rule_nasdaq,
    rule_credit_ratio,
    rule_xbi,
    rule_kre,
    rule_presidential,
    rule_pivot,
    rule_orb,
    rule_nvi,
    rule_pvi,
    rule_avwap,
    rule_darvas,
    rule_moon,
    rule_xlc,
    rule_xli,
    rule_xlb,
    rule_ibit,
    rule_vnq,
    rule_frama,
    rule_ppo,
    rule_smi,
    rule_pfe,
    rule_renko,
    rule_cfo,
    rule_opex,
    rule_soxx,
    rule_itb,
    rule_xrt,
    rule_ewz,
    rule_mara,
)


# --------------------------------------------------------------------------- #
# memory and proposals
# --------------------------------------------------------------------------- #


def propose(
    attribution: dict[str, Any],
    memory: list[dict[str, Any]],
    *,
    max_proposals: int = DEFAULT_PROPOSALS,
    baseline_params: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Deterministic hypotheses from the attribution and the memory."""
    base = {**BASE_PARAMS, **(baseline_params or {})}
    limit = max(1, min(MAX_PROPOSALS, int(max_proposals)))
    seen = {str(item.get("signature") or "") for item in memory if item.get("signature")}
    family_failures = Counter(
        _memory_family(item)
        for item in memory
        if item.get("status") == "failed" and _memory_family(item)
    )
    candidates: list[dict[str, Any]] = []
    for rule in RULES:
        for item in rule(attribution, base):
            full = {**base, **item["params"]}
            if full == base:
                continue
            sig = signature(full)
            if sig in seen:
                continue
            if family_failures.get(item["family"], 0) >= MAX_FAMILY_FAILURES:
                continue
            candidates.append({**item, "signature": sig, "full_params": full})
    candidates.sort(key=lambda item: (-float(item["score"]), item["family"], item["name"]))
    chosen: list[dict[str, Any]] = []
    used_families: set[str] = set()
    used_signatures: set[str] = set()
    for item in candidates:
        if item["family"] in used_families or item["signature"] in used_signatures:
            continue
        chosen.append(item)
        used_families.add(item["family"])
        used_signatures.add(item["signature"])
        if len(chosen) >= limit:
            break
    return chosen


def _seed_060_ideas(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Ideas from the 0.6.0 report that map to strategy params (all sides)."""
    out: list[dict[str, Any]] = []
    for family in ("vol", "breadth", "ethbtc"):
        items = report.get(family) or {}
        if not isinstance(items, dict):
            continue
        for name, item in items.items():
            if not isinstance(item, dict):
                continue
            if item.get("passes"):
                # A passing idea is not a failure: the chosen one is the
                # baseline and the other passing one stays a known option.
                continue
            spec = item.get("filter") if isinstance(item.get("filter"), dict) else {}
            kind = str(spec.get("kind") or "")
            if str(spec.get("side") or "all") != "all":
                continue
            params: dict[str, Any] = {}
            if kind == "vol_pct":
                op = str(spec.get("op") or "")
                value = float(spec.get("value") or 0.0)
                if op == "gt":
                    params = {"vol_percentile_max": value}
                elif op == "lt":
                    params = {"vol_percentile_min": value}
            elif kind == "breadth":
                op = str(spec.get("op") or "")
                value = float(spec.get("value") or 0.0)
                if op == "gt":
                    params = {"breadth_max": value}
                elif op == "lt":
                    params = {"breadth_min": value}
            elif kind == "ethbtc":
                want = str(spec.get("want") or "")
                if want in ("above", "below"):
                    params = {"ethbtc_mode": f"all_{want}"}
            if not params:
                continue
            full = {**BASE_PARAMS, **params}
            out.append(
                {
                    "name": name,
                    "family": family_of(full),
                    "params": full,
                    "why": str(item.get("why") or ""),
                    "cagr7": item.get("cagr7"),
                }
            )
    return out


def seed_memory_from_report(store: Any, report_path: str | Path) -> int:
    """Load the ideas round 0.3.9 already tested so the agent never repeats them."""
    path = Path(report_path)
    if not path.is_file():
        return 0
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    created = str(report.get("generated_utc") or datetime.now(timezone.utc).isoformat())
    added = 0
    for family in ("strategy", "month"):
        items = report.get(family) or {}
        if not isinstance(items, dict):
            continue
        for name, item in items.items():
            if not isinstance(item, dict):
                continue
            if family == "strategy":
                changes = item.get("changes") or {}
                params = changes.get("params") if isinstance(changes, dict) else None
                if not isinstance(params, dict):
                    continue
                full = {**BASE_PARAMS, **params}
                rule_text = str(item.get("change") or name)
                kind = family_of(full)
            else:
                spec = item.get("month") or {}
                months = spec.get("months") if isinstance(spec, dict) else None
                if not isinstance(months, list):
                    continue
                full = {**BASE_PARAMS, "excluded_entry_months": [int(month) for month in months]}
                rule_text = f"Skip entries that fill in months {months}."
                kind = "month_exclude"
            proposal_id = f"seed-039-{family}-{name}"
            store.save_agent_proposal(
                {
                    "id": proposal_id,
                    "round_id": "round-0.3.9",
                    "created_ts": created,
                    "name": name,
                    "rule": rule_text,
                    "params": full,
                    "why": str(item.get("why") or ""),
                    "expected": {},
                    "signature": signature(full),
                    "status": "failed",
                    "result": {
                        "why": str(item.get("why") or ""),
                        "cagr7": item.get("cagr7"),
                        "source": "round-0.3.9",
                        "family": kind,
                    },
                    "decided_ts": created,
                }
            )
            added += 1
    for item in _seed_060_ideas(report):
        full = item["params"]
        store.save_agent_proposal(
            {
                "id": f"seed-060-{item['family']}-{item['name']}",
                "round_id": "round-0.6.0",
                "created_ts": created,
                "name": item["name"],
                "rule": f"0.6.0 research idea {item['name']}.",
                "params": full,
                "why": item["why"],
                "expected": {},
                "signature": signature(full),
                "status": "failed",
                "result": {
                    "why": item["why"],
                    "cagr7": item["cagr7"],
                    "source": "round-0.6.0",
                    "family": item["family"],
                },
                "decided_ts": created,
            }
        )
        added += 1
    return added


def ensure_baseline_version(store: Any, settings: Settings) -> dict[str, Any]:
    """Record the shipped strategy as the first version when the book is empty."""
    active = store.active_strategy_version()
    if active is not None:
        return active
    params = {**BASE_PARAMS, **dict(settings.strategy.params)}
    version = "baseline-0.3.9"
    store.save_strategy_version(
        version=version,
        created_ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status="active",
        source="baseline",
        proposal_id="",
        strategy_id=settings.strategy.id,
        params=params,
        note="Shipped 0.3.9 strategy before the agent",
        metrics={},
    )
    active = store.active_strategy_version()
    return active or {"version": version, "params": params, "status": "active"}


def _proposal_row(
    round_id: str,
    candidate: dict[str, Any],
    created_ts: str,
) -> dict[str, Any]:
    return {
        "id": f"{round_id}-{candidate['family']}-{candidate['signature'][:6]}",
        "round_id": round_id,
        "created_ts": created_ts,
        "name": candidate["name"],
        "rule": candidate["rule"],
        "params": candidate["full_params"],
        "why": candidate["why"],
        "expected": candidate["expected"],
        "signature": candidate["signature"],
        "status": "proposed",
        "result": {"family": candidate["family"], "changes": candidate["params"], "score": candidate["score"]},
        "decided_ts": None,
    }


def _gate_summary(gate: dict[str, Any]) -> dict[str, Any]:
    """The small result kept in memory: enough to learn, not the whole report."""
    checks = gate.get("checks") or {}
    stages = gate.get("stages") or {}
    summary: dict[str, Any] = {
        "passes": bool(gate.get("passes")),
        "failed": gate.get("failed"),
        "why": gate.get("why"),
        "daily_sharpe": gate.get("daily_sharpe"),
        "elapsed_s": gate.get("elapsed_s"),
        "checks": {
            name: {"passes": bool(check.get("passes")), "detail": check.get("detail")}
            for name, check in checks.items()
        },
    }
    for stage in ("active_8", "base_28", "pool_40"):
        item = stages.get(stage)
        if isinstance(item, dict) and isinstance(item.get("summary"), dict):
            s = item["summary"]
            summary[stage] = {
                "cagr7": item.get("cagr7"),
                "trades": s.get("trades"),
                "net": s.get("pnl_net"),
                "profit_factor": s.get("profit_factor"),
                "win_rate": s.get("win_rate"),
                "closed_dd": s.get("max_drawdown_peak_pct"),
                "marked_dd": s.get("marked_max_drawdown_peak_pct"),
                "losing_years": s.get("losing_years"),
                "net_without_best": item.get("net_without_best"),
            }
    if isinstance(stages.get("monte_carlo"), dict):
        mc = stages["monte_carlo"]
        summary["monte_carlo"] = {
            "chance_ruin": mc.get("chance_ruin"),
            "chance_losing_year": mc.get("chance_losing_year"),
            "median_return_pct": (mc.get("return_pct") or {}).get("median"),
            "p95_drawdown_pct": (mc.get("max_drawdown_pct") or {}).get("p95"),
        }
    if isinstance(stages.get("walk_forward"), dict):
        wf = stages["walk_forward"]
        summary["walk_forward"] = {
            "positive_folds": wf.get("positive_folds"),
            "folds": wf.get("folds_requested"),
            "oos_pf": wf.get("oos_pf"),
        }
    if isinstance(stages.get("multiple_testing"), dict):
        mt = stages["multiple_testing"]
        summary["multiple_testing"] = {
            "dsr": mt.get("dsr"),
            "bonferroni_p": mt.get("bonferroni_p"),
            "trials": mt.get("trials"),
            "sharpe_annual": mt.get("sharpe_annual"),
        }
    return summary


# --------------------------------------------------------------------------- #
# promotion and rollback
# --------------------------------------------------------------------------- #


def apply_strategy_params(settings: Settings, params: dict[str, Any]) -> Settings:
    """A copy with only the strategy params changed. Risk is never touched."""
    updated = apply_settings(settings, {"strategy": {"params": dict(params)}})
    resolve_strategy(updated.strategy.id, updated.strategy.params)
    return updated


def _apply_live(
    updated: Settings,
    *,
    config_path: str | Path | None,
    engine: Any | None,
    app_state: Any | None,
) -> None:
    from .promotion import effective_settings_and_verdict

    effective, verdict = effective_settings_and_verdict(updated)
    if engine is not None:
        engine.update_settings(effective)
    if config_path is not None:
        save_settings(updated, config_path)
    if app_state is not None:
        app_state.settings = effective
        app_state.configured_settings = updated
        app_state.promotion_verdict = verdict
    if engine is not None:
        engine.base_risk = float(updated.risk.risk_per_trade_pct)
        engine.base_trades = int(updated.risk.max_trades_per_day)
        engine.base_daily_loss = float(updated.risk.max_daily_loss_pct)


def promote(
    store: Any,
    *,
    proposal: dict[str, Any],
    gate: dict[str, Any],
    configured_settings: Settings,
    config_path: str | Path | None = None,
    engine: Any | None = None,
    app_state: Any | None = None,
) -> dict[str, Any]:
    """Apply a passing proposal as a new strategy version (strategy params only)."""
    params = dict(proposal.get("params") or {})
    updated = apply_strategy_params(configured_settings, params)
    _apply_live(updated, config_path=config_path, engine=engine, app_state=app_state)
    previous = store.active_strategy_version()
    if previous is not None:
        store.update_strategy_version_status(int(previous["id"]), "superseded")
    version = f"agent-{proposal['round_id']}"
    metrics = _gate_summary(gate)
    store.save_strategy_version(
        version=version,
        created_ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status="active",
        source="agent",
        proposal_id=str(proposal["id"]),
        strategy_id=updated.strategy.id,
        params=params,
        note=str(proposal.get("name") or ""),
        metrics=metrics,
    )
    active = store.active_strategy_version()
    return active or {"version": version, "params": params, "status": "active", "metrics": metrics}


def rollback(
    store: Any,
    *,
    version_id: int,
    configured_settings: Settings,
    config_path: str | Path | None = None,
    engine: Any | None = None,
    app_state: Any | None = None,
) -> dict[str, Any]:
    """Return the strategy to an earlier version. Risk is never touched."""
    versions = store.list_strategy_versions(limit=200)
    target = next((item for item in versions if int(item["id"]) == int(version_id)), None)
    if target is None:
        raise ValueError(f"unknown strategy version {version_id}")
    params = dict(target.get("params") or {})
    updated = apply_strategy_params(configured_settings, params)
    _apply_live(updated, config_path=config_path, engine=engine, app_state=app_state)
    current = store.active_strategy_version()
    if current is not None:
        store.update_strategy_version_status(int(current["id"]), "rolled_back")
    version = f"rollback-{target['version']}"
    store.save_strategy_version(
        version=version,
        created_ts=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        status="active",
        source="rollback",
        proposal_id=str(target.get("proposal_id") or ""),
        strategy_id=updated.strategy.id,
        params=params,
        note=f"Rolled back to {target['version']}",
        metrics={},
    )
    active = store.active_strategy_version()
    return active or {"version": version, "params": params, "status": "active"}


# --------------------------------------------------------------------------- #
# the round
# --------------------------------------------------------------------------- #


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def run_round(
    store: Any,
    *,
    settings: Settings | None = None,
    config_path: str | Path | None = None,
    trigger: str = "manual",
    mode: str = "paper",
    max_proposals: int = DEFAULT_PROPOSALS,
    progress: Callable[[str, str], None] | None = None,
    gate_runner: Callable[..., dict[str, Any]] | None = None,
    apply_promotion: bool = True,
    engine: Any | None = None,
    app_state: Any | None = None,
    cache_dir: Path | None = None,
    folder: Path | None = None,
    profile_path: Path | None = None,
    baseline_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One agent round: read, propose, pre-register, gate, promote or learn."""
    started = time.time()
    round_id = f"r{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}-{uuid.uuid4().hex[:6]}"
    created_ts = _now_iso()

    def note(stage: str, detail: str) -> None:
        if progress is not None:
            try:
                progress(stage, detail)
            except Exception:  # noqa: BLE001
                pass

    note("read", "reading the journal and the memory")
    attribution = build_attribution(store, mode=mode)
    memory = store.list_agent_proposals(limit=1000)
    base_params = dict(baseline_params) if baseline_params is not None else None
    if base_params is None and settings is not None:
        base_params = {**BASE_PARAMS, **dict(settings.strategy.params)}
    active_version = ensure_baseline_version(store, settings) if settings is not None else store.active_strategy_version()

    proposals: list[dict[str, Any]] = []
    promoted: dict[str, Any] | None = None
    decision = "no new hypothesis"
    if int(attribution.get("trades") or 0) < MIN_SAMPLE:
        decision = "not enough closed trades yet"
    else:
        note("propose", "looking for a hypothesis in the journal")
        candidates = propose(
            attribution,
            memory,
            max_proposals=max_proposals,
            baseline_params=base_params,
        )
        if not candidates:
            decision = "every idea in the catalog was already tried or has no evidence"
        else:
            trial_sharpes = [
                float(item["result"]["daily_sharpe"])
                for item in memory
                if isinstance(item.get("result"), dict)
                and item["result"].get("daily_sharpe") is not None
            ]
            runner = gate_runner or run_gate
            for index, candidate in enumerate(candidates, start=1):
                proposal = _proposal_row(round_id, candidate, created_ts)
                store.save_agent_proposal(proposal)
                note("gate", f"proposal {index} of {len(candidates)}: {proposal['name']}")
                gate = runner(
                    {
                        "id": proposal["id"],
                        "slug": f"{round_id}-{candidate['family']}",
                        "name": proposal["name"],
                        "params": candidate["params"],
                    },
                    trial_sharpes=trial_sharpes,
                    cache_dir=cache_dir,
                    folder=folder,
                    profile_path=profile_path,
                    progress=progress,
                )
                result = _gate_summary(gate)
                result["family"] = candidate["family"]
                result["changes"] = candidate["params"]
                result["score"] = candidate["score"]
                status = "passed" if gate.get("passes") else "failed"
                store.update_agent_proposal(
                    proposal["id"],
                    status=status,
                    result=result,
                    decided_ts=_now_iso(),
                )
                proposal["status"] = status
                proposal["result"] = result
                proposal["decided_ts"] = _now_iso()
                proposals.append(proposal)
                if result.get("daily_sharpe") is not None:
                    trial_sharpes.append(float(result["daily_sharpe"]))
                if status == "passed" and promoted is None and apply_promotion and settings is not None:
                    promoted = promote(
                        store,
                        proposal=proposal,
                        gate=gate,
                        configured_settings=settings,
                        config_path=config_path,
                        engine=engine,
                        app_state=app_state,
                    )
                    decision = f"{proposal['name']} passed every bar and is now the active strategy"
                elif status == "passed" and promoted is None:
                    decision = f"{proposal['name']} passed every bar"
            if promoted is None and proposals:
                failed = [item for item in proposals if item["status"] == "failed"]
                if failed:
                    decision = f"no proposal passed every bar; {len(failed)} learned"
                elif any(item["status"] == "passed" for item in proposals):
                    decision = "a proposal passed every bar"
    passed = sum(1 for item in proposals if item["status"] == "passed")
    summary = {
        "round_id": round_id,
        "created_ts": created_ts,
        "trigger": trigger,
        "trades": int(attribution.get("trades") or 0),
        "skipped": int(attribution.get("skipped") or 0),
        "proposals": len(proposals),
        "passed": passed,
        "promoted": promoted["version"] if promoted else None,
        "decision": decision,
        "top_wins": attribution.get("top_wins") or [],
        "top_mistakes": attribution.get("top_mistakes") or [],
        "skipped_top": attribution.get("skipped_top") or [],
        "overall": attribution.get("overall") or {},
        "version": (store.active_strategy_version() or active_version or {}).get("version"),
        "elapsed_s": round(time.time() - started, 1),
    }
    report = {
        "round_id": round_id,
        "created_ts": created_ts,
        "trigger": trigger,
        "mode": mode,
        "decision": decision,
        "promoted": promoted,
        "proposals": proposals,
        "attribution": {
            "trades": attribution.get("trades"),
            "skipped": attribution.get("skipped"),
            "overall": attribution.get("overall"),
            "top_wins": attribution.get("top_wins"),
            "top_mistakes": attribution.get("top_mistakes"),
            "skipped_top": attribution.get("skipped_top"),
            "groups": attribution.get("groups"),
            "skipped_groups": attribution.get("skipped_groups"),
            "note": attribution.get("note"),
        },
        "memory": {
            "total": len(memory) + len(proposals),
            "failed": sum(1 for item in memory if item.get("status") == "failed")
            + sum(1 for item in proposals if item["status"] == "failed"),
            "passed": sum(1 for item in memory if item.get("status") == "passed")
            + passed,
            "prior_trials": PRIOR_TRIALS,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    store.save_agent_round(
        round_id,
        created_ts=created_ts,
        trigger=trigger,
        status="done",
        summary=summary,
        report=report,
    )
    note("done", decision)
    return {"summary": summary, "report": report}


# --------------------------------------------------------------------------- #
# schedule and background runner
# --------------------------------------------------------------------------- #


def schedule_mode() -> str:
    value = (os.getenv(SCHEDULE_ENV) or DEFAULT_SCHEDULE).strip().lower()
    return value if value in SCHEDULE_MODES else DEFAULT_SCHEDULE


def _parse_iso(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def last_round_at(store: Any) -> datetime | None:
    rounds = store.list_agent_rounds(limit=1)
    if not rounds:
        return None
    return _parse_iso(rounds[0].get("created_ts"))


def next_round_at(
    store: Any,
    *,
    mode: str | None = None,
    now: datetime | None = None,
) -> datetime | None:
    """When the next scheduled round is due. Manual rounds count as a round."""
    chosen = mode or schedule_mode()
    if chosen == "off":
        return None
    moment = now or datetime.now(timezone.utc)
    last = last_round_at(store)
    if chosen == "daily":
        if last is None:
            candidate = moment.replace(hour=SCHEDULE_HOUR_UTC, minute=0, second=0, microsecond=0)
            if candidate <= moment:
                candidate += timedelta(days=1)
            return candidate
        return last + timedelta(days=1)
    if last is None:
        days_ahead = (6 - moment.weekday()) % 7
        candidate = (moment + timedelta(days=days_ahead)).replace(
            hour=SCHEDULE_HOUR_UTC, minute=0, second=0, microsecond=0
        )
        if candidate <= moment:
            candidate += timedelta(days=7)
        return candidate
    return last + timedelta(days=7)


def round_due(store: Any, *, now: datetime | None = None) -> bool:
    moment = now or datetime.now(timezone.utc)
    due = next_round_at(store, now=moment)
    return due is not None and due <= moment


def round_status() -> dict[str, Any]:
    return dict(_PROGRESS)


def start_round_thread(
    store: Any,
    *,
    settings: Settings,
    config_path: str | Path | None,
    trigger: str = "manual",
    mode: str = "paper",
    max_proposals: int = DEFAULT_PROPOSALS,
    engine: Any | None = None,
    app_state: Any | None = None,
    cache_dir: Path | None = None,
) -> bool:
    """Run one round in a background thread. Returns False when one is running."""
    if not _RUN_LOCK.acquire(blocking=False):
        return False
    _PROGRESS.update(
        {"running": True, "stage": "start", "detail": "round started", "started_ts": _now_iso()}
    )

    def progress(stage: str, detail: str) -> None:
        _PROGRESS.update({"running": True, "stage": stage, "detail": detail})

    def work() -> None:
        try:
            run_round(
                store,
                settings=settings,
                config_path=config_path,
                trigger=trigger,
                mode=mode,
                max_proposals=max_proposals,
                progress=progress,
                engine=engine,
                app_state=app_state,
                cache_dir=cache_dir,
            )
        except Exception as error:  # noqa: BLE001 - a failed round must stay visible in the UI
            _PROGRESS.update({"stage": "error", "detail": f"{type(error).__name__}: {error}"})
        finally:
            _PROGRESS["running"] = False
            _RUN_LOCK.release()

    thread = threading.Thread(target=work, name="ezur-agent-round", daemon=True)
    thread.start()
    return True


# --------------------------------------------------------------------------- #
# the payload the dashboard reads
# --------------------------------------------------------------------------- #


def agent_payload(store: Any, *, mode: str | None = None) -> dict[str, Any]:
    """Everything the AI research card needs in one small object."""
    progress = round_status()
    running = bool(progress.get("running"))
    rounds = store.list_agent_rounds(limit=10)
    latest = rounds[0] if rounds else None
    proposals = store.list_agent_proposals(round_id=latest["id"]) if latest else []
    memory = store.list_agent_proposals(limit=1000)
    versions = store.list_strategy_versions(limit=20)
    active = store.active_strategy_version()
    attribution = build_attribution(store, mode=mode)
    families: dict[str, dict[str, int]] = {}
    for item in memory:
        family = str((item.get("result") or {}).get("family") or "")
        if not family:
            continue
        bucket = families.setdefault(family, {"failed": 0, "passed": 0})
        if item.get("status") == "failed":
            bucket["failed"] += 1
        elif item.get("status") == "passed":
            bucket["passed"] += 1
    due = next_round_at(store)
    blocked_families = sorted(
        family for family, counts in families.items() if counts["failed"] >= MAX_FAMILY_FAILURES
    )
    failed_items = [item for item in memory if item.get("status") == "failed"]
    closest: dict[str, Any] | None = None
    if failed_items:
        best = max(
            failed_items,
            key=lambda item: float(((item.get("result") or {}).get("score") or 0.0)),
        )
        best_result = best.get("result") or {}
        closest = {
            "name": best.get("name"),
            "why": best_result.get("why") or "",
            "family": best_result.get("family") or "",
            "score": best_result.get("score"),
        }
    return {
        "available": True,
        "round": latest["summary"] if latest else None,
        "round_id": latest["id"] if latest else None,
        "rounds": [
            {
                "id": item["id"],
                "created_ts": item["created_ts"],
                "trigger": item["trigger"],
                "decision": item["summary"].get("decision"),
                "proposals": item["summary"].get("proposals"),
                "passed": item["summary"].get("passed"),
                "promoted": item["summary"].get("promoted"),
            }
            for item in rounds
        ],
        "proposals": [
            {
                "id": item["id"],
                "name": item["name"],
                "rule": item["rule"],
                "why": item["why"],
                "expected": item["expected"],
                "params": (item.get("result") or {}).get("changes") or {},
                "status": item["status"],
                "result": item["result"],
                "created_ts": item["created_ts"],
                "decided_ts": item["decided_ts"],
            }
            for item in proposals
        ],
        "attribution": {
            "trades": attribution.get("trades"),
            "skipped": attribution.get("skipped"),
            "overall": attribution.get("overall"),
            "top_wins": attribution.get("top_wins"),
            "top_mistakes": attribution.get("top_mistakes"),
            "skipped_top": attribution.get("skipped_top"),
            "note": attribution.get("note"),
        },
        "memory": {
            "total": len(memory),
            "failed": sum(1 for item in memory if item.get("status") == "failed"),
            "passed": sum(1 for item in memory if item.get("status") == "passed"),
            "families": families,
            "blocked_families": blocked_families,
            "closest": closest,
            "prior_trials": PRIOR_TRIALS,
        },
        "versions": versions,
        "active_version": active,
        "running": running,
        "progress": {"stage": progress.get("stage") or "", "detail": progress.get("detail") or ""},
        "schedule": {
            "mode": schedule_mode(),
            "next_due": due.isoformat() if due else None,
            "last_round": last_round_at(store).isoformat() if last_round_at(store) else None,
        },
        "note": NOTE,
    }
