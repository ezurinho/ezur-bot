"""Round 0.13.0 tests: MACD, stochastic, Bollinger %B, MFI, CCI, Supertrend, Ichimoku, WTI oil, AUD/JPY carry, VIX term structure and the halving cycle."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.market.macro import days_since_halving
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    bollinger_percent_b,
    cci,
    ichimoku_cloud_state,
    macd_histogram,
    mfi,
    stochastic_kd,
    supertrend_direction,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1, start: datetime = T0, volume: float = 1.0) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * index), o=c, h=c + width, l=c - width, c=c, v=volume)
        for index, c in enumerate(closes)
    ]


def _md(
    bars: dict[str, list[Bar]],
    primary: str = "PRIMARY",
    *,
    macro: dict | None = None,
    funding_bps: float | None = None,
) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    context: dict = {"tick_size": 0.01}
    if macro is not None:
        context["macro"] = macro
    if funding_bps is not None:
        context["funding_bps"] = funding_bps
    return MarketData(
        session=session,
        clock=bars[primary][-1].t,
        primary=primary,
        bars=bars,
        context=context,
    )


def _breakout(n: int = 260, width: float = 0.1) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    return _bars(closes, width=width)


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _ending(values: list[float], when: datetime) -> list[tuple[datetime, float]]:
    """A daily series whose last value lands on ``when``."""
    start = when - timedelta(days=len(values) - 1)
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def _long_bars(n: int = 2200) -> list[Bar]:
    closes = [100.0 + index * 0.01 for index in range(n - 1)] + [100.0 + (n - 1) * 0.01 + 5.0]
    return _bars(closes)


def _exp_up(n: int = 90) -> list[Bar]:
    return _bars([100.0 * (1.01**index) for index in range(n)])


def _bounce_drop() -> list[Bar]:
    closes = [300.0 - index for index in range(80)]
    last = closes[-1]
    closes += [last + (index + 1) * 1.5 for index in range(3)]
    closes += [closes[-1] - 5.0]
    return _bars(closes)


def _fade() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(100)]
    peak = closes[-1]
    closes += [peak * (0.995**step) for step in range(1, 5)]
    return _bars(closes)


def _wick() -> list[Bar]:
    bars = _bars([300.0 - index for index in range(80)])
    last = bars[-1]
    bars.append(
        Bar(t=last.t + timedelta(hours=4), o=last.c, h=last.c + 0.1, l=last.c - 9.0, c=last.c - 1.0, v=1.0)
    )
    return bars


def _mirror(bars: list[Bar]) -> list[Bar]:
    return _bars([500.0 - bar.c for bar in bars])


# --- indicator helpers ------------------------------------------------------


def test_macd_histogram_reads_the_trend() -> None:
    up = macd_histogram(_exp_up(), 12, 26, 9)
    assert up is not None and up > 0
    down = macd_histogram(_mirror(_exp_up()), 12, 26, 9)
    assert down is not None and down < 0
    assert macd_histogram(_exp_up(20), 12, 26, 9) is None
    assert macd_histogram(_exp_up(), 26, 12, 9) is None


def test_stochastic_kd_reads_the_range() -> None:
    up = stochastic_kd(_breakout(), 14, 3)
    assert up is not None and up[0] > 80 and up[1] > 80
    down = stochastic_kd(_mirror(_breakout()), 14, 3)
    assert down is not None and down[0] < 20 and down[1] < 20
    assert stochastic_kd(_breakout()[:10], 14, 3) is None


def test_bollinger_percent_b_reads_the_bands() -> None:
    stretched = bollinger_percent_b(_breakout(), 20, 2.0)
    assert stretched is not None and stretched > 1.0
    below = bollinger_percent_b(_mirror(_breakout()), 20, 2.0)
    assert below is not None and below < 0.0
    flat = _bars([100.0] * 30, width=0.0)
    assert bollinger_percent_b(flat, 20, 2.0) is None
    assert bollinger_percent_b(_breakout()[:10], 20, 2.0) is None


def test_mfi_reads_the_money_flow() -> None:
    assert mfi(_breakout(), 14) == pytest.approx(100.0)
    assert mfi(_mirror(_breakout()), 14) == pytest.approx(0.0)
    flat = _bars([100.0] * 30, width=0.0)
    assert mfi(flat, 14) == pytest.approx(50.0)
    assert mfi(_breakout()[:10], 14) is None


def test_cci_reads_the_deviation() -> None:
    high = cci(_breakout(), 20)
    assert high is not None and high > 100.0
    low = cci(_mirror(_breakout()), 20)
    assert low is not None and low < -100.0
    flat = _bars([100.0] * 30, width=0.0)
    assert cci(flat, 20) is None
    assert cci(_breakout()[:10], 20) is None


def test_supertrend_direction_flips() -> None:
    assert supertrend_direction(_breakout(), 10, 3.0) == "up"
    assert supertrend_direction(_mirror(_breakout()), 10, 3.0) == "down"
    assert supertrend_direction(_breakout()[:8], 10, 3.0) is None


def test_ichimoku_cloud_state_reads_the_cloud() -> None:
    assert ichimoku_cloud_state(_breakout(), 9, 26, 52) == "above"
    assert ichimoku_cloud_state(_mirror(_breakout()), 9, 26, 52) == "below"
    flat = _bars([100.0] * 120, width=0.1)
    assert ichimoku_cloud_state(flat, 9, 26, 52) == "inside"
    assert ichimoku_cloud_state(_breakout()[:60], 9, 26, 52) is None


def test_days_since_halving_counts_from_the_last_one() -> None:
    assert days_since_halving(datetime(2024, 4, 19, tzinfo=timezone.utc)) == 0
    assert days_since_halving(datetime(2024, 4, 29, tzinfo=timezone.utc)) == 10
    assert days_since_halving(datetime(2020, 5, 10, tzinfo=timezone.utc)) == (datetime(2020, 5, 10) - datetime(2016, 7, 9)).days
    assert days_since_halving(datetime(2026, 12, 26, tzinfo=timezone.utc)) == 981


# --- strategy filters -------------------------------------------------------


def test_macd_filter_blocks_against_the_trade() -> None:
    up = _exp_up()
    market = {"PRIMARY": up}
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "macd_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    down = _mirror(up)
    assert confirm.evaluate(_md({"PRIMARY": down})).signal is not None
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "macd_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": down}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "macd_mode": "below"})
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0" in _blocked(out)
    out = confirm.evaluate(_md({"PRIMARY": _bounce_drop()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_stochastic_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stoch_mode": "below", "stoch_max": 80.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "stochastic %K" in _blocked(out)
    assert "above 80" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stoch_mode": "above", "stoch_min": 20.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below 20" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "stoch_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _wick()}))
    assert out.signal is None
    assert "above %D" in _blocked(out)
    assert "against the short" in _blocked(out)


def test_bollinger_filter_blocks_stretched_closes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "bb_mode": "below", "bb_max": 1.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "Bollinger %B" in _blocked(out)
    assert "above 1" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "bb_mode": "above", "bb_min": 0.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "bb_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None


def test_mfi_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mfi_mode": "below", "mfi_max": 80.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "MFI 100 above 80" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mfi_mode": "above", "mfi_min": 20.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "MFI 0 below 20" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "mfi_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None


def test_cci_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cci_mode": "below", "cci_max": 100.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "CCI" in _blocked(out)
    assert "above 100" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cci_mode": "above", "cci_min": 0.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "cci_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None


def test_supertrend_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    up_only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "supertrend_mode": "above"}
    )
    assert up_only.evaluate(_md(market)).signal is not None
    out = up_only.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Supertrend down" in _blocked(out)
    down_only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "supertrend_mode": "below"}
    )
    out = down_only.evaluate(_md(market))
    assert out.signal is None
    assert "Supertrend up" in _blocked(out)
    confirm = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "supertrend_mode": "confirm"}
    )
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "Supertrend up against the short" in _blocked(out)


def test_ichimoku_filter_blocks_inside_and_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ichi_mode": "above"})
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "close below the Ichimoku cloud" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ichi_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "close above the Ichimoku cloud against the short" in _blocked(out)
    flat = _bars([100.0 + index * 0.5 for index in range(259)] + [100.0 + 259 * 0.5 + 5.0])
    inside = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ichi_mode": "above"})
    assert inside.evaluate(_md({"PRIMARY": flat})).signal is not None


def test_oil_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "oil_mode": "all_above", "oil_days": 50}
    )
    falling = _ending([80.0 - index * 0.2 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"OIL": falling}))
    assert out.signal is None
    assert "WTI oil below its SMA(50)" in _blocked(out)
    rising = _ending([60.0 + index * 0.2 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"OIL": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "oil_mode": "all_below", "oil_days": 50}
    )
    out = below.evaluate(_md(market, macro={"OIL": rising}))
    assert out.signal is None
    assert "WTI oil above its SMA(50)" in _blocked(out)


def test_carry_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "carry_mode": "all_above", "carry_days": 50}
    )
    falling = _ending([110.0 - index * 0.1 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"CARRY": falling}))
    assert out.signal is None
    assert "AUD/JPY below its SMA(50)" in _blocked(out)
    rising = _ending([90.0 + index * 0.1 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"CARRY": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None


def test_vix_term_filter_blocks_backwardation() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vix_term_mode": "below", "vix_term_min": 1.0}
    )
    vix = _ending([20.0] * 300 + [20.0], bars[-1].t)
    vix3m = _ending([15.0] * 300 + [15.0], bars[-1].t)
    out = below.evaluate(_md(market, macro={"VIX": vix, "VIX3M": vix3m}))
    assert out.signal is None
    assert "VIX/VIX3M ratio 1.33 above 1" in _blocked(out)
    calm_vix = _ending([15.0] * 300 + [15.0], bars[-1].t)
    calm_3m = _ending([20.0] * 300 + [20.0], bars[-1].t)
    assert below.evaluate(_md(market, macro={"VIX": calm_vix, "VIX3M": calm_3m})).signal is not None
    assert below.evaluate(_md(market)).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vix_term_mode": "above", "vix_term_min": 1.0}
    )
    out = above.evaluate(_md(market, macro={"VIX": calm_vix, "VIX3M": calm_3m}))
    assert out.signal is None
    assert "VIX/VIX3M ratio 0.75 below 1" in _blocked(out)


def test_halving_filter_blocks_early_and_late() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    days = days_since_halving(bars[-1].t)
    after = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "halving_mode": "above", "halving_days": 1000}
    )
    out = after.evaluate(_md(market))
    assert out.signal is None
    assert f"days since the halving {days} below 1000" in _blocked(out)
    loose = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "halving_mode": "above", "halving_days": 180}
    )
    assert loose.evaluate(_md(market)).signal is not None
    within = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "halving_mode": "below", "halving_days": 540}
    )
    out = within.evaluate(_md(market))
    assert out.signal is None
    assert f"days since the halving {days} above 540" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    macd = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "macd_mode": "confirm"})
    assert macd.warmup_requirements().bars["*"] >= 39
    stoch = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "stoch_mode": "confirm"})
    assert stoch.warmup_requirements().bars["*"] >= 21
    bb = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "bb_mode": "confirm"})
    assert bb.warmup_requirements().bars["*"] >= 24
    mfi_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "mfi_mode": "confirm"})
    assert mfi_strategy.warmup_requirements().bars["*"] >= 18
    cci_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "cci_mode": "confirm"})
    assert cci_strategy.warmup_requirements().bars["*"] >= 24
    supertrend = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "supertrend_mode": "confirm"}
    )
    assert supertrend.warmup_requirements().bars["*"] >= 15
    ichi = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "ichi_mode": "confirm"})
    assert ichi.warmup_requirements().bars["*"] >= 82
    oil = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "oil_mode": "all_above"})
    assert oil.warmup_requirements().bars["*"] == 202


# --- journal features and attribution ---------------------------------------


def test_journal_features_carry_the_new_families() -> None:
    bars = _long_bars()
    when = bars[-1].t
    trade = {
        "symbol": "PRIMARY",
        "side": "long",
        "opened_ts": when,
        "closed_ts": when + timedelta(hours=8),
        "entry_price": bars[-1].c,
        "exit_price": bars[-1].c + 5.0,
        "stop_price": bars[-1].c - 5.0,
        "r_multiple": 1.0,
        "pnl_net": 10.0,
        "exit_reason": "target",
    }
    macro = {
        "OIL": _ending([60.0 + index * 0.2 for index in range(120)], when),
        "CARRY": _ending([110.0 - index * 0.1 for index in range(120)], when),
        "VIX": _ending([20.0] * 300 + [20.0], when),
        "VIX3M": _ending([15.0] * 300 + [15.0], when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["oil_trend"] == "above"
    assert row["carry_trend"] == "below"
    assert row["vix_term"] == pytest.approx(20.0 / 15.0, abs=0.01)
    assert row["halving_days"] == days_since_halving(when)
    assert row["macd_hist"] is not None
    assert row["stoch_k"] is not None
    assert row["stoch_d"] is not None
    assert row["bb_pct_b"] is not None
    assert row["mfi"] is not None
    assert row["cci"] is not None
    assert row["supertrend"] == "up"
    assert row["ichi_cloud"] == "above"
    plain = jf.closed_features(trade, bars=bars)
    assert plain["oil_trend"] is None
    assert plain["carry_trend"] is None
    assert plain["vix_term"] is None
    assert plain["halving_days"] == days_since_halving(when)


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("MACD histogram 1.20 below 0 against the long") == "strategy_filter_macd"
    assert jf.filter_code("stochastic %K 85 above 80") == "strategy_filter_stochastic"
    assert jf.filter_code("Bollinger %B 1.10 above 1") == "strategy_filter_bollinger"
    assert jf.filter_code("MFI 85 above 80") == "strategy_filter_mfi"
    assert jf.filter_code("CCI 120 above 100") == "strategy_filter_cci"
    assert jf.filter_code("Supertrend down against the long") == "strategy_filter_supertrend"
    assert jf.filter_code("close inside the Ichimoku cloud") == "strategy_filter_ichimoku"
    assert jf.filter_code("WTI oil below its SMA(50)") == "strategy_filter_oil"
    assert jf.filter_code("AUD/JPY below its SMA(50)") == "strategy_filter_carry"
    assert jf.filter_code("VIX/VIX3M ratio 1.33 above 1") == "strategy_filter_vix_term"
    assert jf.filter_code("days since the halving 100 below 180") == "strategy_filter_halving"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "macd_hist": -1.2,
            "stoch_k": 85.0,
            "bb_pct_b": 1.1,
            "mfi": 85.0,
            "cci": 120.0,
            "supertrend": "down",
            "ichi_cloud": "inside",
            "oil_trend": "below",
            "carry_trend": "below",
            "vix_term": 1.05,
            "halving_days": 100,
        },
        2: {
            "side": "short",
            "macd_hist": 1.2,
            "stoch_k": 10.0,
            "bb_pct_b": 0.1,
            "mfi": 10.0,
            "cci": -120.0,
            "supertrend": "up",
            "ichi_cloud": "above",
            "oil_trend": "above",
            "carry_trend": "above",
            "vix_term": 0.8,
            "halving_days": 700,
        },
        3: {
            "side": "long",
            "macd_hist": 0.0,
            "stoch_k": 50.0,
            "bb_pct_b": 0.5,
            "mfi": 50.0,
            "cci": 0.0,
            "supertrend": "up",
            "ichi_cloud": "below",
            "oil_trend": "above",
            "carry_trend": "above",
            "vix_term": 0.95,
            "halving_days": 300,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["macd_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["stoch_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["bb_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["mfi_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["cci_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["supertrend_bucket"]["buckets"]} == {"up", "down"}
    assert {bucket["key"] for bucket in groups["ichi_bucket"]["buckets"]} == {"above", "below", "inside"}
    assert {bucket["key"] for bucket in groups["oil_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["carry_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["vix_term_bucket"]["buckets"]} == {"contango", "flat", "backwardation"}
    assert {bucket["key"] for bucket in groups["halving_bucket"]["buckets"]} == {"early", "mid", "late"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "macd_mode": "confirm"}) == "macd"
    assert agent.family_of({**base, "stoch_mode": "confirm"}) == "stochastic"
    assert agent.family_of({**base, "bb_mode": "below", "bb_max": 1.0}) == "bollinger"
    assert agent.family_of({**base, "mfi_mode": "below", "mfi_max": 80.0}) == "mfi"
    assert agent.family_of({**base, "cci_mode": "below", "cci_max": 100.0}) == "cci"
    assert agent.family_of({**base, "supertrend_mode": "confirm"}) == "supertrend"
    assert agent.family_of({**base, "ichi_mode": "confirm"}) == "ichimoku"
    assert agent.family_of({**base, "oil_mode": "all_above", "oil_days": 50}) == "oil_trend"
    assert agent.family_of({**base, "carry_mode": "all_above", "carry_days": 50}) == "carry"
    assert agent.family_of({**base, "vix_term_mode": "below", "vix_term_min": 1.0}) == "vix_term"
    assert agent.family_of({**base, "halving_mode": "above", "halving_days": 180}) == "halving"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_macd,
        agent.rule_stochastic,
        agent.rule_bollinger,
        agent.rule_mfi,
        agent.rule_cci,
        agent.rule_supertrend,
        agent.rule_ichimoku,
        agent.rule_oil,
        agent.rule_carry,
        agent.rule_vix_term,
        agent.rule_halving,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def _bucket(key: str, trades: int = 20, expectancy: float = -0.4, net: float = -500.0) -> dict:
    return {
        "key": key,
        "label": key,
        "trades": trades,
        "wins": 5,
        "losses": trades - 5,
        "win_rate": 0.25,
        "expectancy_r": expectancy,
        "profit_factor": 0.6,
        "net": net,
    }


def test_new_rules_propose_ideas_from_negative_buckets() -> None:
    attribution = {
        "trades": 100,
        "overall": {"trades": 100, "expectancy_r": 0.1, "net": 1000.0},
        "groups": {
            "macd_bucket": {"label": "MACD histogram", "buckets": [_bucket("below")]},
            "stoch_bucket": {"label": "stochastic %K", "buckets": [_bucket("high")]},
            "bb_bucket": {"label": "Bollinger %B", "buckets": [_bucket("high")]},
            "mfi_bucket": {"label": "MFI", "buckets": [_bucket("high")]},
            "cci_bucket": {"label": "CCI", "buckets": [_bucket("high")]},
            "supertrend_bucket": {"label": "Supertrend", "buckets": [_bucket("down")]},
            "ichi_bucket": {"label": "Ichimoku cloud", "buckets": [_bucket("inside")]},
            "oil_bucket": {"label": "WTI oil vs SMA50", "buckets": [_bucket("below")]},
            "carry_bucket": {"label": "AUD/JPY vs SMA50", "buckets": [_bucket("below")]},
            "vix_term_bucket": {"label": "VIX/VIX3M", "buckets": [_bucket("backwardation")]},
            "halving_bucket": {"label": "days since halving", "buckets": [_bucket("early")]},
        },
    }
    memory: list[dict] = []
    proposals = agent.propose(
        attribution, memory, max_proposals=4, baseline_params=gate.BASE_PARAMS
    )
    assert len(proposals) == 4
    families = [item["family"] for item in proposals]
    assert len(set(families)) == 4
    assert set(families) <= {
        "macd",
        "stochastic",
        "bollinger",
        "mfi",
        "cci",
        "supertrend",
        "ichimoku",
        "oil_trend",
        "carry",
        "vix_term",
        "halving",
    }
    for item in proposals:
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != gate.BASE_PARAMS
        assert item["signature"]
    again = agent.propose(
        attribution,
        [
            {"id": "x", "status": "failed", "family": item["family"], "signature": item["signature"], "result": {}}
            for item in proposals
        ],
        max_proposals=4,
        baseline_params=gate.BASE_PARAMS,
    )
    assert not {item["signature"] for item in again} & {item["signature"] for item in proposals}


def test_prior_trials_counts_the_0_12_0_round() -> None:
    assert gate.PRIOR_TRIALS == 258
    assert agent.MAX_PROPOSALS == 4


# --- round 0.13.0 report ----------------------------------------------------


def test_round_1300_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.13.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.13.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.13.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"]["cagr7_min"] == pytest.approx(40.45)
    assert report["bars"]["closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["marked_dd_max"] == pytest.approx(20.0)
    assert report["bars"]["robust_net_min"] == pytest.approx(188730.64)
    assert report["bars"]["fresh_net_min"] == pytest.approx(73631.16)
    assert report["bars"]["fresh_closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["fresh_marked_dd_max"] == pytest.approx(23.11)
    assert report["gate_baseline"]["cagr7"] == pytest.approx(40.45)
    assert report["gate_baseline"]["trades"] == 736
    assert report["memory"]["seeded"] == 97
    assert report["memory"]["prior_trials"] == 147
    assert report["memory"]["rounds"] == [
        "0.3.9",
        "0.4.0",
        "0.5.0",
        "0.6.0",
        "0.7.0",
        "0.8.0",
        "0.9.0",
        "0.10.0",
        "0.11.0",
        "0.12.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/OIL_1d.csv" in report["data_sha256"]
    assert "macro/CARRY_1d.csv" in report["data_sha256"]
    assert "macro/VIX3M_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 11
    families = {item["family"] for item in report["proposals"]}
    assert {
        "macd",
        "stochastic",
        "bollinger",
        "mfi",
        "cci",
        "supertrend",
        "ichimoku",
        "oil_trend",
        "carry",
        "vix_term",
        "halving",
    } <= families
    sources = {item["source"] for item in report["proposals"]}
    assert sources <= {"agent", "probe"}
    assert "probe" in sources
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        result = item["result"]
        assert result["passes"] is False
        assert result["failed"]
    assert any(item["result"]["failed"] == "base_28" for item in report["proposals"])
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["promoted_version"] is None
    assert report["chosen"]["name"] == "baseline"
    note = (ROOT / "docs" / "research" / "round-0.13.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.13.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
