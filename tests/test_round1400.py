"""Round 0.14.0 tests: Parabolic SAR, Keltner, Williams %R, rate of change, Aroon, Chaikin Money Flow, Awesome Oscillator, Parkinson volatility, MOVE, SKEW, Russell 2000 and ARKK."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    aroon_oscillator,
    awesome_oscillator,
    chaikin_money_flow,
    keltner_percent,
    parabolic_sar,
    parkinson_volatility,
    rate_of_change,
    williams_r,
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


def _flow_bars(closes: list[float], bias: float) -> list[Bar]:
    """Bars whose close sits near the high (bias > 0) or near the low (bias < 0)."""
    out: list[Bar] = []
    for index, close in enumerate(closes):
        if bias > 0:
            high, low = close + 0.1, close - 0.5
        else:
            high, low = close + 0.5, close - 0.1
        out.append(Bar(t=T0 + timedelta(hours=4 * index), o=close, h=high, l=low, c=close, v=1.0))
    return out


def _flow_breakout(bias: float) -> list[Bar]:
    n = 260
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    return _flow_bars(closes, bias)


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


def _fade() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(100)]
    peak = closes[-1]
    closes += [peak * (0.995**step) for step in range(1, 5)]
    return _bars(closes)


def _crash_recover() -> list[Bar]:
    closes = [100 + index * 1.25 for index in range(80)]
    closes += [100.0]
    closes += [160.0, 170.0, 180.0, 185.0, 188.0, 190.0]
    closes += [168.0]
    return _bars(closes)


def _mirror(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=bar.t, o=500.0 - bar.o, h=500.0 - bar.l, l=500.0 - bar.h, c=500.0 - bar.c, v=bar.v)
        for bar in bars
    ]


# --- indicator helpers ------------------------------------------------------


def test_parabolic_sar_reads_the_trend() -> None:
    assert parabolic_sar(_exp_up(), 0.02, 0.2) == "up"
    assert parabolic_sar(_mirror(_exp_up()), 0.02, 0.2) == "down"
    assert parabolic_sar(_exp_up(2), 0.02, 0.2) is None
    assert parabolic_sar(_exp_up(), 0.0, 0.2) is None
    assert parabolic_sar(_exp_up(), 0.3, 0.2) is None


def test_keltner_percent_reads_the_channel() -> None:
    high = keltner_percent(_breakout(), 20, 2.0)
    assert high is not None and high > 1.0
    low = keltner_percent(_mirror(_breakout()), 20, 2.0)
    assert low is not None and low < 0.0
    flat = _bars([100.0] * 30, width=0.0)
    assert keltner_percent(flat, 20, 2.0) is None
    assert keltner_percent(_breakout()[:10], 20, 2.0) is None


def test_williams_r_reads_the_range() -> None:
    high = williams_r(_breakout(), 14)
    assert high is not None and high > -20.0
    low = williams_r(_mirror(_breakout()), 14)
    assert low is not None and low < -80.0
    flat = _bars([100.0] * 30, width=0.0)
    assert williams_r(flat, 14) == pytest.approx(-50.0)
    assert williams_r(_breakout()[:10], 14) is None


def test_rate_of_change_reads_the_move() -> None:
    up = rate_of_change(_exp_up(30), 20)
    assert up is not None and up > 0
    down = rate_of_change(_mirror(_exp_up(30)), 20)
    assert down is not None and down < 0
    assert rate_of_change(_exp_up(20), 20) is None


def test_aroon_oscillator_reads_the_extremes() -> None:
    up = aroon_oscillator(_exp_up(), 25)
    assert up == pytest.approx(100.0)
    down = aroon_oscillator(_mirror(_exp_up()), 25)
    assert down == pytest.approx(-100.0)
    assert aroon_oscillator(_exp_up(25), 25) is None


def test_chaikin_money_flow_reads_the_flow() -> None:
    up = chaikin_money_flow(_flow_bars([100.0 + index * 0.5 for index in range(30)], 1.0), 20)
    assert up == pytest.approx(0.667, abs=0.01)
    down = chaikin_money_flow(_flow_bars([100.0 + index * 0.5 for index in range(30)], -1.0), 20)
    assert down == pytest.approx(-0.667, abs=0.01)
    assert chaikin_money_flow(_bars([100.0] * 30, volume=0.0), 20) is None
    assert chaikin_money_flow(_breakout()[:10], 20) is None


def test_awesome_oscillator_reads_the_medians() -> None:
    up = awesome_oscillator(_exp_up(), 5, 34)
    assert up is not None and up > 0
    down = awesome_oscillator(_mirror(_exp_up()), 5, 34)
    assert down is not None and down < 0
    assert awesome_oscillator(_exp_up(30), 5, 34) is None
    assert awesome_oscillator(_exp_up(), 34, 5) is None


def test_parkinson_volatility_reads_the_range() -> None:
    narrow = parkinson_volatility(_bars([100.0] * 20, width=1.0), 14)
    assert narrow == pytest.approx(1.201, abs=0.01)
    wide = parkinson_volatility(_bars([100.0] * 20, width=2.0), 14)
    assert wide == pytest.approx(2.403, abs=0.01)
    flat = _bars([100.0] * 20, width=0.0)
    assert parkinson_volatility(flat, 14) is None
    assert parkinson_volatility(_bars([100.0] * 10, width=1.0), 14) is None


# --- strategy filters -------------------------------------------------------


def test_psar_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    up_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "psar_mode": "above"})
    assert up_only.evaluate(_md(market)).signal is not None
    out = up_only.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Parabolic SAR down against the long" in _blocked(out)
    down_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "psar_mode": "below"})
    out = down_only.evaluate(_md(market))
    assert out.signal is None
    assert "Parabolic SAR up against the short" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "psar_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _crash_recover()}))
    assert out.signal is None
    assert "Parabolic SAR up against the short" in _blocked(out)


def test_keltner_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "keltner_mode": "below", "keltner_max": 1.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "Keltner %" in _blocked(out)
    assert "above 1" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "keltner_mode": "above", "keltner_min": 0.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "keltner_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0.5 against the short" in _blocked(out)


def test_williams_r_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "willr_mode": "below", "willr_max": -20.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "Williams %R" in _blocked(out)
    assert "above -20" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "willr_mode": "above", "willr_min": -80.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below -80" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "willr_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above -50 against the short" in _blocked(out)


def test_roc_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "roc_mode": "below", "roc_max": 0.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "rate of change" in _blocked(out)
    assert "above 0%" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "roc_mode": "above", "roc_min": 0.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below 0%" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "roc_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_aroon_filter_blocks_extremes() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "aroon_mode": "below", "aroon_min": 50.0}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "Aroon oscillator" in _blocked(out)
    assert "above 50" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "aroon_mode": "above", "aroon_min": -50.0}
    )
    assert floor.evaluate(_md(market)).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "below -50" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "aroon_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_cmf_filter_blocks_the_wrong_flow() -> None:
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "cmf_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": _flow_breakout(1.0)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _flow_breakout(-1.0)}))
    assert out.signal is None
    assert "Chaikin Money Flow" in _blocked(out)
    assert "below 0 against the long" in _blocked(out)
    out = confirm.evaluate(_md({"PRIMARY": _mirror(_flow_breakout(-1.0))}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cmf_mode": "above", "cmf_min": 0.0}
    )
    out = above.evaluate(_md({"PRIMARY": _flow_breakout(-1.0)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cmf_mode": "below", "cmf_max": 0.0}
    )
    out = below.evaluate(_md({"PRIMARY": _flow_breakout(1.0)}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_awesome_oscillator_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ao_mode": "above"})
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Awesome Oscillator" in _blocked(out)
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ao_mode": "below"})
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ao_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_parkinson_filter_blocks_extremes() -> None:
    narrow = _breakout()
    wide = _breakout(width=5.0)
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "parkinson_mode": "below", "parkinson_max": 2.0}
    )
    assert cap.evaluate(_md({"PRIMARY": narrow})).signal is not None
    out = cap.evaluate(_md({"PRIMARY": wide}))
    assert out.signal is None
    assert "Parkinson volatility" in _blocked(out)
    assert "above 2%" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "parkinson_mode": "above", "parkinson_min": 1.0}
    )
    assert floor.evaluate(_md({"PRIMARY": wide})).signal is not None
    out = floor.evaluate(_md({"PRIMARY": narrow}))
    assert out.signal is None
    assert "below 1%" in _blocked(out)


def test_move_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "move_mode": "all_above", "move_days": 50}
    )
    falling = _ending([80.0 - index * 0.2 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"MOVE": falling}))
    assert out.signal is None
    assert "MOVE index below its SMA(50)" in _blocked(out)
    rising = _ending([60.0 + index * 0.2 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"MOVE": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "move_mode": "all_below", "move_days": 50}
    )
    out = below.evaluate(_md(market, macro={"MOVE": rising}))
    assert out.signal is None
    assert "MOVE index above its SMA(50)" in _blocked(out)


def test_skew_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "skew_mode": "all_above", "skew_days": 50}
    )
    falling = _ending([140.0 - index * 0.1 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"SKEW": falling}))
    assert out.signal is None
    assert "SKEW index below its SMA(50)" in _blocked(out)
    rising = _ending([120.0 + index * 0.1 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"SKEW": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "skew_mode": "all_below", "skew_days": 50}
    )
    out = below.evaluate(_md(market, macro={"SKEW": rising}))
    assert out.signal is None
    assert "SKEW index above its SMA(50)" in _blocked(out)


def test_russell_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "rut_mode": "all_above", "rut_days": 200}
    )
    falling = _ending([2400.0 - index * 2.0 for index in range(320)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"RUT": falling}))
    assert out.signal is None
    assert "Russell 2000 below its SMA(200)" in _blocked(out)
    rising = _ending([1800.0 + index * 2.0 for index in range(320)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"RUT": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "rut_mode": "all_below", "rut_days": 200}
    )
    out = below.evaluate(_md(market, macro={"RUT": rising}))
    assert out.signal is None
    assert "Russell 2000 above its SMA(200)" in _blocked(out)


def test_arkk_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "arkk_mode": "all_above", "arkk_days": 50}
    )
    falling = _ending([90.0 - index * 0.2 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"ARKK": falling}))
    assert out.signal is None
    assert "ARKK below its SMA(50)" in _blocked(out)
    rising = _ending([50.0 + index * 0.2 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"ARKK": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "arkk_mode": "all_below", "arkk_days": 50}
    )
    out = below.evaluate(_md(market, macro={"ARKK": rising}))
    assert out.signal is None
    assert "ARKK above its SMA(50)" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    psar = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "psar_mode": "confirm"})
    assert psar.warmup_requirements().bars["*"] >= 5
    keltner = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "keltner_mode": "confirm"})
    assert keltner.warmup_requirements().bars["*"] >= 24
    willr = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "willr_mode": "confirm"})
    assert willr.warmup_requirements().bars["*"] >= 18
    roc = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "roc_mode": "confirm"})
    assert roc.warmup_requirements().bars["*"] >= 24
    aroon = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "aroon_mode": "confirm"})
    assert aroon.warmup_requirements().bars["*"] >= 29
    cmf = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "cmf_mode": "confirm"})
    assert cmf.warmup_requirements().bars["*"] >= 24
    ao = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "ao_mode": "confirm"})
    assert ao.warmup_requirements().bars["*"] >= 38
    parkinson = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "parkinson_mode": "below"}
    )
    assert parkinson.warmup_requirements().bars["*"] >= 18
    move = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "move_mode": "all_above"})
    assert move.warmup_requirements().bars["*"] == 202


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
        "MOVE": _ending([60.0 + index * 0.2 for index in range(120)], when),
        "SKEW": _ending([140.0 - index * 0.1 for index in range(120)], when),
        "RUT": _ending([1800.0 + index * 2.0 for index in range(320)], when),
        "ARKK": _ending([90.0 - index * 0.2 for index in range(120)], when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["move_trend"] == "above"
    assert row["skew_trend"] == "below"
    assert row["rut_trend"] == "above"
    assert row["arkk_trend"] == "below"
    assert row["psar"] == "up"
    assert row["keltner_pct"] is not None
    assert row["willr"] is not None
    assert row["roc"] is not None
    assert row["aroon"] is not None
    assert row["cmf"] is not None
    assert row["ao"] is not None
    assert row["parkinson_vol"] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["move_trend"] is None
    assert plain["skew_trend"] is None
    assert plain["rut_trend"] is None
    assert plain["arkk_trend"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("Parabolic SAR down against the long") == "strategy_filter_psar"
    assert jf.filter_code("Keltner % 1.10 above 1") == "strategy_filter_keltner"
    assert jf.filter_code("Williams %R -10 above -20") == "strategy_filter_williams_r"
    assert jf.filter_code("rate of change 12.00% above 0%") == "strategy_filter_roc"
    assert jf.filter_code("Aroon oscillator 20 below 50") == "strategy_filter_aroon"
    assert jf.filter_code("Chaikin Money Flow -0.200 below 0") == "strategy_filter_cmf"
    assert jf.filter_code("Awesome Oscillator -1.20 below 0") == "strategy_filter_ao"
    assert jf.filter_code("Parkinson volatility 2.50% above 2%") == "strategy_filter_parkinson"
    assert jf.filter_code("MOVE index below its SMA(50)") == "strategy_filter_move"
    assert jf.filter_code("SKEW index above its SMA(50)") == "strategy_filter_skew"
    assert jf.filter_code("Russell 2000 below its SMA(200)") == "strategy_filter_rut"
    assert jf.filter_code("ARKK above its SMA(50)") == "strategy_filter_arkk"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "psar": "down",
            "keltner_pct": 1.1,
            "willr": -10.0,
            "roc": -2.0,
            "aroon": -80.0,
            "cmf": -0.2,
            "ao": -1.5,
            "parkinson_vol": 2.5,
            "move_trend": "below",
            "skew_trend": "below",
            "rut_trend": "below",
            "arkk_trend": "below",
        },
        2: {
            "side": "short",
            "psar": "up",
            "keltner_pct": 0.1,
            "willr": -90.0,
            "roc": 2.0,
            "aroon": 80.0,
            "cmf": 0.2,
            "ao": 1.5,
            "parkinson_vol": 0.5,
            "move_trend": "above",
            "skew_trend": "above",
            "rut_trend": "above",
            "arkk_trend": "above",
        },
        3: {
            "side": "long",
            "psar": "up",
            "keltner_pct": 0.5,
            "willr": -50.0,
            "roc": 0.0,
            "aroon": 0.0,
            "cmf": 0.0,
            "ao": 0.0,
            "parkinson_vol": 1.5,
            "move_trend": "above",
            "skew_trend": "above",
            "rut_trend": "above",
            "arkk_trend": "above",
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["psar_bucket"]["buckets"]} == {"up", "down"}
    assert {bucket["key"] for bucket in groups["keltner_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["willr_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["roc_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["aroon_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["cmf_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["ao_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["parkinson_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["move_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["skew_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["rut_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["arkk_bucket"]["buckets"]} == {"above", "below"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "psar_mode": "confirm"}) == "psar"
    assert agent.family_of({**base, "keltner_mode": "confirm"}) == "keltner"
    assert agent.family_of({**base, "willr_mode": "below", "willr_max": -20.0}) == "williams_r"
    assert agent.family_of({**base, "roc_mode": "confirm"}) == "roc"
    assert agent.family_of({**base, "aroon_mode": "confirm"}) == "aroon"
    assert agent.family_of({**base, "cmf_mode": "confirm"}) == "cmf"
    assert agent.family_of({**base, "ao_mode": "confirm"}) == "awesome_oscillator"
    assert agent.family_of({**base, "parkinson_mode": "below", "parkinson_max": 2.0}) == "parkinson"
    assert agent.family_of({**base, "move_mode": "all_below", "move_days": 50}) == "move_index"
    assert agent.family_of({**base, "skew_mode": "all_below", "skew_days": 50}) == "skew_index"
    assert agent.family_of({**base, "rut_mode": "all_above", "rut_days": 200}) == "russell_2000"
    assert agent.family_of({**base, "arkk_mode": "all_above", "arkk_days": 50}) == "arkk"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_psar,
        agent.rule_keltner,
        agent.rule_williams_r,
        agent.rule_roc,
        agent.rule_aroon,
        agent.rule_cmf,
        agent.rule_ao,
        agent.rule_parkinson,
        agent.rule_move,
        agent.rule_skew,
        agent.rule_rut,
        agent.rule_arkk,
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
            "psar_bucket": {"label": "Parabolic SAR", "buckets": [_bucket("down")]},
            "keltner_bucket": {"label": "Keltner channel position", "buckets": [_bucket("high")]},
            "willr_bucket": {"label": "Williams %R", "buckets": [_bucket("high")]},
            "roc_bucket": {"label": "rate of change", "buckets": [_bucket("below")]},
            "aroon_bucket": {"label": "Aroon oscillator", "buckets": [_bucket("low")]},
            "cmf_bucket": {"label": "Chaikin Money Flow", "buckets": [_bucket("below")]},
            "ao_bucket": {"label": "Awesome Oscillator", "buckets": [_bucket("below")]},
            "parkinson_bucket": {"label": "Parkinson volatility", "buckets": [_bucket("high")]},
            "move_bucket": {"label": "MOVE index vs SMA50", "buckets": [_bucket("above")]},
            "skew_bucket": {"label": "SKEW index vs SMA50", "buckets": [_bucket("above")]},
            "rut_bucket": {"label": "Russell 2000 vs SMA200", "buckets": [_bucket("below")]},
            "arkk_bucket": {"label": "ARKK vs SMA50", "buckets": [_bucket("below")]},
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
        "psar",
        "keltner",
        "williams_r",
        "roc",
        "aroon",
        "cmf",
        "awesome_oscillator",
        "parkinson",
        "move_index",
        "skew_index",
        "russell_2000",
        "arkk",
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


def test_prior_trials_counts_the_0_13_0_round() -> None:
    assert gate.PRIOR_TRIALS == 186
    assert agent.MAX_PROPOSALS == 4


# --- round 0.14.0 report ----------------------------------------------------


def test_round_1400_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.14.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.14.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.14.0-report"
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
    assert report["memory"]["seeded"] == 110
    assert report["memory"]["prior_trials"] == 161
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
        "0.13.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/MOVE_1d.csv" in report["data_sha256"]
    assert "macro/SKEW_1d.csv" in report["data_sha256"]
    assert "macro/RUT_1d.csv" in report["data_sha256"]
    assert "macro/ARKK_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 12
    families = {item["family"] for item in report["proposals"]}
    assert {
        "psar",
        "keltner",
        "williams_r",
        "roc",
        "aroon",
        "cmf",
        "awesome_oscillator",
        "parkinson",
        "move_index",
        "skew_index",
        "russell_2000",
        "arkk",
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
    note = (ROOT / "docs" / "research" / "round-0.14.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.14.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
