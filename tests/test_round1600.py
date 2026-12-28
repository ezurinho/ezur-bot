"""Round 0.16.0 tests: TTM squeeze, Chaikin oscillator, DPO, KST, Mass index, Balance of Power, Fisher transform, PVT, realized skew, variance risk premium, TLT and return autocorrelation."""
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
    balance_of_power,
    chaikin_oscillator,
    dpo,
    fisher_transform,
    kst,
    mass_index,
    price_volume_trend,
    realized_skewness,
    realized_volatility_pct,
    return_autocorrelation,
    ttm_squeeze,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(
    closes: list[float],
    width: float = 0.1,
    start: datetime = T0,
    volume: float = 1.0,
    volumes: list[float] | None = None,
    opens: list[float] | None = None,
    widths: list[float] | None = None,
) -> list[Bar]:
    vols = volumes if volumes is not None else [volume] * len(closes)
    out: list[Bar] = []
    for index, c in enumerate(closes):
        o = opens[index] if opens is not None else c
        w = widths[index] if widths is not None else width
        out.append(
            Bar(
                t=start + timedelta(hours=4 * index),
                o=o,
                h=max(o, c) + w,
                l=min(o, c) - w,
                c=c,
                v=vols[index],
            )
        )
    return out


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


def _breakout(n: int = 260, width: float = 0.1, volumes: list[float] | None = None) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    return _bars(closes, width=width, volumes=volumes)


def _trend(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _chop(n: int = 40) -> list[Bar]:
    closes = [100.0 + (1.0 if index % 2 else 0.0) for index in range(n - 1)] + [105.0]
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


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


def _fade() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(100)]
    peak = closes[-1]
    closes += [peak * (0.995**step) for step in range(1, 5)]
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _mirror(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=bar.t, o=500.0 - bar.o, h=500.0 - bar.l, l=500.0 - bar.h, c=500.0 - bar.c, v=bar.v)
        for bar in bars
    ]


def _squeeze_on() -> list[Bar]:
    base = [100 + i * 0.5 for i in range(199)]
    flat = base[-1]
    closes = base + [flat] * 40 + [flat + 0.15]
    return _bars(closes, width=0.05)


def _drop() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(100)]
    closes.append(closes[-1] * 0.95)
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _kst_long_blocked() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(80)]
    for _ in range(5):
        closes.append(closes[-1] * 0.99)
    for _ in range(3):
        closes.append(closes[-1] * 1.02)
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _kst_short_blocked() -> list[Bar]:
    closes = [100.0]
    for index in range(99):
        closes.append(closes[-1] * (1 + 0.001 * (1.008**index)))
    closes.append(closes[-1] * 0.99)
    return _bars(closes)


def _mass_high(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    widths = [0.05] * (n - 60) + [0.05 * (1.08**step) for step in range(60)]
    return _bars(closes, widths=widths)


def _mass_low(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    widths = [0.05] * (n - 60) + [0.05 * (1.08 ** (60 - step)) for step in range(60)]
    return _bars(closes, widths=widths)


# --- indicator helpers ------------------------------------------------------


def test_ttm_squeeze_reads_the_range() -> None:
    assert ttm_squeeze(_breakout(), 20, 2.0, 20, 1.5) == "off"
    assert ttm_squeeze(_squeeze_on(), 20, 2.0, 20, 1.5) == "on"
    assert ttm_squeeze(_breakout()[:10], 20, 2.0, 20, 1.5) is None


def test_chaikin_oscillator_reads_the_flow() -> None:
    up = chaikin_oscillator(_trend(), 3, 10)
    down = chaikin_oscillator(_mirror(_trend()), 3, 10)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert chaikin_oscillator(_trend()[:5], 3, 10) is None


def test_dpo_reads_the_cycle() -> None:
    up = dpo(_trend(), 20)
    down = dpo(_mirror(_trend()), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert dpo(_trend()[:10], 20) is None


def test_kst_reads_the_trend() -> None:
    up = kst(_trend(), 9)
    down = kst(_mirror(_trend()), 9)
    assert up is not None and up[0] > up[1]
    assert down is not None and down[0] < down[1]
    assert kst(_trend()[:20], 9) is None


def test_mass_index_reads_the_range() -> None:
    high = mass_index(_mass_high(), 9, 25)
    low = mass_index(_mass_low(), 9, 25)
    flat = mass_index(_breakout(), 9, 25)
    assert high is not None and high > 30
    assert low is not None and low < 25
    assert flat == pytest.approx(25.0)
    assert mass_index(_breakout()[:10], 9, 25) is None


def test_balance_of_power_reads_the_bars() -> None:
    up = balance_of_power(_trend(), 14)
    down = balance_of_power(_mirror(_trend()), 14)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert balance_of_power(_breakout(), 14) == pytest.approx(0.0)
    assert balance_of_power(_trend()[:5], 14) is None


def test_fisher_transform_reads_the_range() -> None:
    up = fisher_transform(_trend(), 10)
    down = fisher_transform(_mirror(_trend()), 10)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert fisher_transform(_trend()[:5], 10) is None


def test_price_volume_trend_reads_volume() -> None:
    up = price_volume_trend(_trend(), 20)
    down = price_volume_trend(_mirror(_trend()), 20)
    spiked = price_volume_trend(_breakout(volumes=[1.0] * 259 + [50.0]), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert spiked is not None and spiked > up
    assert price_volume_trend(_trend()[:5], 20) is None


def test_realized_skewness_reads_the_tail() -> None:
    up = realized_skewness(_trend(), 20)
    down = realized_skewness(_mirror(_trend()), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert realized_skewness(_trend()[:5], 20) is None


def test_return_autocorrelation_reads_persistence() -> None:
    trend = return_autocorrelation(_trend(), 20)
    mirrored = return_autocorrelation(_mirror(_trend()), 20)
    fading = return_autocorrelation(_fade(), 20)
    assert trend is not None and trend < 0
    assert mirrored is not None and mirrored > 0
    assert fading is not None and fading > 0.5
    assert return_autocorrelation(_trend()[:5], 20) is None


def test_realized_volatility_pct_reads_the_days() -> None:
    value = realized_volatility_pct(_trend(), 30)
    assert value is not None and value > 0
    assert realized_volatility_pct(_trend()[:50], 30) is None


# --- strategy filters -------------------------------------------------------


def test_ttm_filter_blocks_the_squeeze() -> None:
    off_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ttm_mode": "off_only"})
    assert off_only.evaluate(_md({"PRIMARY": _breakout()})).signal is not None
    out = off_only.evaluate(_md({"PRIMARY": _squeeze_on()}))
    assert out.signal is None
    assert "TTM squeeze on" in _blocked(out)
    on_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "ttm_mode": "on"})
    assert on_only.evaluate(_md({"PRIMARY": _squeeze_on()})).signal is not None
    out = on_only.evaluate(_md({"PRIMARY": _breakout()}))
    assert out.signal is None
    assert "TTM squeeze off" in _blocked(out)


def test_chaikin_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chaikin_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Chaikin oscillator" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chaikin_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chaikin_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_dpo_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "dpo_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Detrended price oscillator" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "dpo_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "dpo_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_kst_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "kst_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _kst_long_blocked()}))
    assert out.signal is None
    assert "Know Sure Thing" in _blocked(out)
    assert "below its signal" in _blocked(out)
    assert "against the long" in _blocked(out)
    out = confirm.evaluate(_md({"PRIMARY": _kst_short_blocked()}))
    assert out.signal is None
    assert "above its signal" in _blocked(out)
    assert "against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "kst_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "kst_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_mass_filter_blocks_extremes() -> None:
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mass_mode": "below", "mass_max": 27.0}
    )
    assert cap.evaluate(_md({"PRIMARY": _breakout()})).signal is not None
    out = cap.evaluate(_md({"PRIMARY": _mass_high()}))
    assert out.signal is None
    assert "Mass index" in _blocked(out)
    assert "above 27" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mass_mode": "above", "mass_min": 25.0}
    )
    assert floor.evaluate(_md({"PRIMARY": _breakout()})).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _mass_low()}))
    assert out.signal is None
    assert "below 25" in _blocked(out)


def test_bop_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "bop_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Balance of Power" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "bop_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "bop_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_fisher_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "fisher_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Fisher transform" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "fisher_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "fisher_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_pvt_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "pvt_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Price Volume Trend" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "pvt_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "pvt_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_realized_skew_filter_blocks_extremes() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "realized_skew_mode": "above", "realized_skew_min": 0.0}
    )
    assert above.evaluate(_md({"PRIMARY": trend})).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "Realized skew" in _blocked(out)
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "realized_skew_mode": "below", "realized_skew_min": 0.0}
    )
    assert below.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_vrp_filter_blocks_extremes() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    when = bars[-1].t
    high = _ending([80.0] * 120, when)
    low = _ending([2.0] * 120, when)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vrp_mode": "above", "vrp_min": 0.0}
    )
    assert above.evaluate(_md(market, macro={"DVOL": high})).signal is not None
    out = above.evaluate(_md(market, macro={"DVOL": low}))
    assert out.signal is None
    assert "Variance risk premium" in _blocked(out)
    assert "below 0" in _blocked(out)
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vrp_mode": "below", "vrp_min": 0.0}
    )
    assert below.evaluate(_md(market, macro={"DVOL": low})).signal is not None
    out = below.evaluate(_md(market, macro={"DVOL": high}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_tlt_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "tlt_mode": "all_above", "tlt_days": 50}
    )
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"TLT": falling}))
    assert out.signal is None
    assert "TLT below its SMA(50)" in _blocked(out)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"TLT": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "tlt_mode": "all_below", "tlt_days": 50}
    )
    out = below.evaluate(_md(market, macro={"TLT": rising}))
    assert out.signal is None
    assert "TLT above its SMA(50)" in _blocked(out)


def test_autocorr_filter_blocks_extremes() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "autocorr_mode": "above", "autocorr_min": 0.0}
    )
    assert above.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Return autocorrelation" in _blocked(out)
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "autocorr_mode": "below", "autocorr_min": 0.0}
    )
    assert below.evaluate(_md({"PRIMARY": trend})).signal is not None
    out = below.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    ttm = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "ttm_mode": "off_only"})
    assert ttm.warmup_requirements().bars["*"] >= 22
    chaikin = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "chaikin_mode": "confirm"})
    assert chaikin.warmup_requirements().bars["*"] >= 12
    dpo_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "dpo_mode": "confirm"})
    assert dpo_strategy.warmup_requirements().bars["*"] >= 33
    kst_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "kst_mode": "confirm"})
    assert kst_strategy.warmup_requirements().bars["*"] >= 56
    mass = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "mass_mode": "below"})
    assert mass.warmup_requirements().bars["*"] >= 45
    bop = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "bop_mode": "confirm"})
    assert bop.warmup_requirements().bars["*"] >= 16
    fisher = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "fisher_mode": "confirm"})
    assert fisher.warmup_requirements().bars["*"] >= 12
    pvt = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "pvt_mode": "confirm"})
    assert pvt.warmup_requirements().bars["*"] >= 22
    skew = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "realized_skew_mode": "above"}
    )
    assert skew.warmup_requirements().bars["*"] >= 22
    vrp = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "vrp_mode": "above"})
    assert vrp.warmup_requirements().bars["*"] >= 182
    autocorr = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "autocorr_mode": "above"})
    assert autocorr.warmup_requirements().bars["*"] >= 23
    tlt = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "tlt_mode": "all_above"})
    assert tlt.warmup_requirements().bars["*"] == 202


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
        "TLT": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "DVOL": _ending([80.0] * 120, when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["tlt_trend"] == "above"
    assert row["vrp"] is not None and row["vrp"] > 0
    assert row["ttm"] in ("on", "off")
    assert row["chaikin_osc"] is not None
    assert row["dpo"] is not None
    assert row["kst"] is not None
    assert row["kst_signal"] is not None
    assert row["mass_index"] is not None
    assert row["bop"] is not None
    assert row["fisher"] is not None
    assert row["pvt"] is not None
    assert row["realized_skew"] is not None
    assert row["autocorr"] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["tlt_trend"] is None
    assert plain["vrp"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("TTM squeeze off") == "strategy_filter_ttm"
    assert jf.filter_code("TTM squeeze on") == "strategy_filter_ttm"
    assert jf.filter_code("Chaikin oscillator 5.0 below 0 against the long") == "strategy_filter_chaikin_osc"
    assert jf.filter_code("Detrended price oscillator 1.20% below 0 against the long") == "strategy_filter_dpo"
    assert jf.filter_code("Know Sure Thing 10.0 below its signal 12.0 against the long") == "strategy_filter_kst"
    assert jf.filter_code("Mass index 28.0 above 27") == "strategy_filter_mass"
    assert jf.filter_code("Balance of Power 0.100 below 0 against the long") == "strategy_filter_bop"
    assert jf.filter_code("Fisher transform 1.00 below 0 against the long") == "strategy_filter_fisher"
    assert jf.filter_code("Price Volume Trend 2.00% below 0 against the long") == "strategy_filter_pvt"
    assert jf.filter_code("Realized skew -0.50 below 0") == "strategy_filter_skew"
    assert jf.filter_code("Variance risk premium 3.0 below 0") == "strategy_filter_vrp"
    assert jf.filter_code("TLT below its SMA(50)") == "strategy_filter_tlt"
    assert jf.filter_code("Return autocorrelation -0.20 below 0") == "strategy_filter_autocorr"
    assert jf.filter_code("Chaikin Money Flow 0.05 below 0") == "strategy_filter_cmf"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "ttm": "on",
            "chaikin_osc": -2.0,
            "dpo": -1.0,
            "kst": -5.0,
            "mass_index": 20.0,
            "bop": -0.5,
            "fisher": -1.0,
            "pvt": -3.0,
            "realized_skew": -0.5,
            "vrp": -2.0,
            "tlt_trend": "below",
            "autocorr": -0.3,
        },
        2: {
            "side": "short",
            "ttm": "off",
            "chaikin_osc": 2.0,
            "dpo": 1.0,
            "kst": 5.0,
            "mass_index": 35.0,
            "bop": 0.5,
            "fisher": 1.0,
            "pvt": 3.0,
            "realized_skew": 0.5,
            "vrp": 2.0,
            "tlt_trend": "above",
            "autocorr": 0.3,
        },
        3: {
            "side": "long",
            "ttm": "off",
            "chaikin_osc": 0.0,
            "dpo": 0.0,
            "kst": 0.0,
            "mass_index": 27.0,
            "bop": 0.0,
            "fisher": 0.0,
            "pvt": 0.0,
            "realized_skew": 0.0,
            "vrp": 0.0,
            "tlt_trend": "above",
            "autocorr": 0.0,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["ttm_bucket"]["buckets"]} == {"on", "off"}
    assert {bucket["key"] for bucket in groups["chaikin_osc_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["dpo_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["kst_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["mass_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["bop_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["fisher_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["pvt_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["realized_skew_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["vrp_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["tlt_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["autocorr_bucket"]["buckets"]} == {"above", "below", "flat"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "ttm_mode": "off_only"}) == "ttm_squeeze"
    assert agent.family_of({**base, "chaikin_mode": "confirm"}) == "chaikin_oscillator"
    assert agent.family_of({**base, "dpo_mode": "confirm"}) == "dpo"
    assert agent.family_of({**base, "kst_mode": "above"}) == "kst"
    assert agent.family_of({**base, "mass_mode": "below", "mass_max": 27.0}) == "mass_index"
    assert agent.family_of({**base, "bop_mode": "confirm"}) == "bop"
    assert agent.family_of({**base, "fisher_mode": "confirm"}) == "fisher"
    assert agent.family_of({**base, "pvt_mode": "confirm"}) == "pvt"
    assert agent.family_of({**base, "realized_skew_mode": "above"}) == "realized_skew"
    assert agent.family_of({**base, "vrp_mode": "above"}) == "vrp"
    assert agent.family_of({**base, "tlt_mode": "all_above", "tlt_days": 50}) == "tlt"
    assert agent.family_of({**base, "autocorr_mode": "above"}) == "autocorr"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_ttm,
        agent.rule_chaikin_osc,
        agent.rule_dpo,
        agent.rule_kst,
        agent.rule_mass,
        agent.rule_bop,
        agent.rule_fisher,
        agent.rule_pvt,
        agent.rule_realized_skew,
        agent.rule_vrp,
        agent.rule_tlt,
        agent.rule_autocorr,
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
            "ttm_bucket": {"label": "TTM squeeze", "buckets": [_bucket("on")]},
            "chaikin_osc_bucket": {"label": "Chaikin oscillator", "buckets": [_bucket("below")]},
            "dpo_bucket": {"label": "Detrended price oscillator", "buckets": [_bucket("below")]},
            "kst_bucket": {"label": "Know Sure Thing", "buckets": [_bucket("below")]},
            "mass_bucket": {"label": "Mass index", "buckets": [_bucket("high")]},
            "bop_bucket": {"label": "Balance of Power", "buckets": [_bucket("below")]},
            "fisher_bucket": {"label": "Fisher transform", "buckets": [_bucket("below")]},
            "pvt_bucket": {"label": "Price Volume Trend", "buckets": [_bucket("below")]},
            "realized_skew_bucket": {"label": "Realized skew", "buckets": [_bucket("below")]},
            "vrp_bucket": {"label": "Variance risk premium", "buckets": [_bucket("below")]},
            "tlt_bucket": {"label": "TLT vs SMA50", "buckets": [_bucket("below")]},
            "autocorr_bucket": {"label": "Return autocorrelation", "buckets": [_bucket("below")]},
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
        "ttm_squeeze",
        "chaikin_oscillator",
        "dpo",
        "kst",
        "mass_index",
        "bop",
        "fisher",
        "pvt",
        "realized_skew",
        "vrp",
        "tlt",
        "autocorr",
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


def test_prior_trials_counts_the_0_15_0_round() -> None:
    assert gate.PRIOR_TRIALS == 246
    assert agent.MAX_PROPOSALS == 4


def test_round_1600_promotion_is_in_the_live_profile() -> None:
    from server.config import load_settings

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.strategy.params["kst_mode"] == "confirm"
    assert profile.strategy.params["chandelier_mode"] == "confirm"
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert profile.strategy.params["vol_percentile_max"] == pytest.approx(90.0)
    preset = load_settings(ROOT / "config" / "okx-4h-trend.json")
    assert preset.strategy == profile.strategy
    validation = load_settings(ROOT / "config" / "okx-validation.json")
    assert validation.strategy == profile.strategy


def test_round_1600_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.16.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.16.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.16.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"]["cagr7_min"] == pytest.approx(40.75)
    assert report["bars"]["closed_dd_max"] == pytest.approx(15.90)
    assert report["bars"]["marked_dd_max"] == pytest.approx(19.94)
    assert report["bars"]["robust_net_min"] == pytest.approx(191811.24)
    assert report["bars"]["fresh_net_min"] == pytest.approx(75428.63)
    assert report["bars"]["fresh_closed_dd_max"] == pytest.approx(15.90)
    assert report["bars"]["fresh_marked_dd_max"] == pytest.approx(23.08)
    base = report["gate_baseline"]
    assert base["trades"] == 742
    assert base["net"] == pytest.approx(248601.21, abs=0.01)
    assert base["cagr7"] == pytest.approx(40.75, abs=0.01)
    assert base["closed_dd"] == pytest.approx(15.90, abs=0.01)
    assert base["marked_dd"] == pytest.approx(19.94, abs=0.01)
    assert base["daily_sharpe"] == pytest.approx(0.135009)
    assert base["days"] == 472
    assert report["memory"]["seeded"] == 134
    assert report["memory"]["prior_trials"] == 186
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
        "0.14.0",
        "0.15.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/TLT_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) == 12
    families = {item["family"] for item in report["proposals"]}
    assert {
        "ttm_squeeze",
        "chaikin_oscillator",
        "dpo",
        "kst",
        "mass_index",
        "bop",
        "fisher",
        "pvt",
        "realized_skew",
        "vrp",
        "tlt",
        "autocorr",
    } <= families
    sources = {item["source"] for item in report["proposals"]}
    assert sources == {"probe"}
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != report["base_rules"]["params"]
        result = item["result"]
        assert isinstance(result["passes"], bool)
        if result["passes"]:
            assert result["failed"] is None
            assert result["why"] == "passed every bar"
            assert all(check["passes"] for check in result["checks"].values())
        else:
            assert result["failed"]
    passed = [item for item in report["proposals"] if item["result"]["passes"]]
    decision = report["decision"]
    assert decision["ship"] is bool(passed)
    if passed:
        assert decision["name"] == passed[0]["name"]
        assert decision["stage"] == "agent"
        assert decision["engine_match"] is True
        assert decision["promoted_version"] == "agent-round-0.16.0"
        chosen = report["chosen"]
        assert chosen["name"] == passed[0]["name"]
        assert chosen["stage"] == "agent"
        assert chosen["strategy_params"] == passed[0]["full_params"]
    else:
        assert decision["name"] == "baseline"
        assert decision["stage"] == "baseline"
        assert decision["promoted_version"] is None
        chosen = report["chosen"]
        assert chosen["name"] == "baseline"
        assert chosen["stage"] == "baseline"
        assert chosen["strategy_params"] == gate.BASE_PARAMS
    note = (ROOT / "docs" / "research" / "round-0.16.0.md").read_text(encoding="utf-8")
    assert f"Ship: {bool(passed)}" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.16.0-strategy.md").read_text(encoding="utf-8")
    assert f"Ship: {bool(passed)}" in strategy
