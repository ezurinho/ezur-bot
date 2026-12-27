"""Round 0.15.0 tests: Vortex, TRIX, Klinger, Elder Force Index, Ease of Movement, Chandelier exit, efficiency ratio, Ulcer index, EEM, WGMI, VIX9D and VVIX."""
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
    chandelier_direction,
    ease_of_movement,
    efficiency_ratio,
    elder_force_index,
    klinger_volume_oscillator,
    trix,
    ulcer_index,
    vortex,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(
    closes: list[float],
    width: float = 0.1,
    start: datetime = T0,
    volume: float = 1.0,
    volumes: list[float] | None = None,
) -> list[Bar]:
    vols = volumes if volumes is not None else [volume] * len(closes)
    return [
        Bar(t=start + timedelta(hours=4 * index), o=c, h=c + width, l=c - width, c=c, v=vols[index])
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


def _breakout(n: int = 260, width: float = 0.1, volumes: list[float] | None = None) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    return _bars(closes, width=width, volumes=volumes)


def _spike_breakout() -> list[Bar]:
    n = 260
    return _breakout(volumes=[1.0] * (n - 1) + [50.0])


def _chop(n: int = 40) -> list[Bar]:
    closes = [100.0 + (1.0 if index % 2 else 0.0) for index in range(n - 1)] + [105.0]
    return _bars(closes)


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


def test_vortex_reads_the_range() -> None:
    high = vortex(_breakout(), 14)
    assert high is not None and high > 0.2
    low = vortex(_mirror(_breakout()), 14)
    assert low is not None and low < -0.2
    assert vortex(_breakout()[:14], 14) is None
    flat = _bars([100.0] * 30, width=0.0)
    assert vortex(flat, 14) is None


def test_trix_reads_the_trend() -> None:
    up = trix(_breakout(), 15)
    assert up is not None and up > 0
    down = trix(_mirror(_breakout()), 15)
    assert down is not None and down < 0
    assert trix(_breakout()[:40], 15) is None


def test_klinger_volume_oscillator_reads_volume() -> None:
    spiked = klinger_volume_oscillator(_spike_breakout(), 34, 55, 13)
    assert spiked is not None
    assert spiked[0] > spiked[1]
    flat = klinger_volume_oscillator(_breakout(), 34, 55, 13)
    assert flat is not None
    assert flat[0] < flat[1]
    mirrored = klinger_volume_oscillator(_mirror(_spike_breakout()), 34, 55, 13)
    assert mirrored is not None
    assert mirrored[0] < mirrored[1]
    assert klinger_volume_oscillator(_breakout()[:60], 34, 55, 13) is None
    assert klinger_volume_oscillator(_breakout(), 55, 34, 13) is None


def test_elder_force_index_reads_the_force() -> None:
    up = elder_force_index(_breakout(), 13)
    assert up is not None and up > 0
    down = elder_force_index(_mirror(_breakout()), 13)
    assert down is not None and down < 0
    assert elder_force_index(_breakout()[:10], 13) is None


def test_ease_of_movement_reads_the_move() -> None:
    up = ease_of_movement(_breakout(), 14)
    assert up is not None and up > 0
    down = ease_of_movement(_mirror(_breakout()), 14)
    assert down is not None and down < 0
    assert ease_of_movement(_bars([100.0] * 30, volume=0.0), 14) is None
    assert ease_of_movement(_breakout()[:10], 14) is None


def test_chandelier_direction_reads_the_trend() -> None:
    assert chandelier_direction(_breakout(), 22, 3.0) == "up"
    assert chandelier_direction(_mirror(_breakout()), 22, 3.0) == "down"
    assert chandelier_direction(_breakout()[:10], 22, 3.0) is None
    assert chandelier_direction(_breakout(), 22, 0.0) is None


def test_efficiency_ratio_reads_the_path() -> None:
    assert efficiency_ratio(_breakout(), 20) == pytest.approx(1.0, abs=0.01)
    chop = efficiency_ratio(_chop(), 20)
    assert chop is not None and chop < 0.3
    assert efficiency_ratio(_breakout()[:20], 20) is None


def test_ulcer_index_reads_the_drawdown() -> None:
    assert ulcer_index(_breakout(), 14) == pytest.approx(0.0, abs=0.01)
    crash = ulcer_index(_crash_recover(), 14)
    assert crash is not None and crash > 5.0
    assert ulcer_index(_breakout()[:10], 14) is None


# --- strategy filters -------------------------------------------------------


def test_vortex_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vortex_mode": "above", "vortex_min": -0.2}
    )
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Vortex oscillator" in _blocked(out)
    assert "below -0.2" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vortex_mode": "below", "vortex_min": 0.2}
    )
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0.2" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "vortex_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_trix_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "trix_mode": "above"})
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "TRIX" in _blocked(out)
    assert "below 0%" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "trix_mode": "below"})
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0%" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "trix_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_klinger_filter_blocks_the_wrong_side() -> None:
    spiked = _spike_breakout()
    flat = _breakout()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "klinger_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": spiked})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": flat}))
    assert out.signal is None
    assert "Klinger oscillator" in _blocked(out)
    assert "below its signal" in _blocked(out)
    out = confirm.evaluate(_md({"PRIMARY": _mirror(flat)}))
    assert out.signal is None
    assert "above its signal" in _blocked(out)
    assert confirm.evaluate(_md({"PRIMARY": _mirror(spiked)})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "klinger_mode": "above", "klinger_min": 0.0}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(flat)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "klinger_mode": "below", "klinger_min": 0.0}
    )
    out = below.evaluate(_md({"PRIMARY": spiked}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_force_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "force_mode": "above"})
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Elder Force Index" in _blocked(out)
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "force_mode": "below"})
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "force_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_eom_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "eom_mode": "above"})
    assert above.evaluate(_md(market)).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Ease of Movement" in _blocked(out)
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "eom_mode": "below"})
    out = below.evaluate(_md(market))
    assert out.signal is None
    assert "above 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "eom_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "above 0 against the short" in _blocked(out)


def test_chandelier_filter_blocks_the_wrong_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    up_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chandelier_mode": "above"})
    assert up_only.evaluate(_md(market)).signal is not None
    out = up_only.evaluate(_md({"PRIMARY": _mirror(bars)}))
    assert out.signal is None
    assert "Chandelier exit down" in _blocked(out)
    down_only = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chandelier_mode": "below"})
    out = down_only.evaluate(_md(market))
    assert out.signal is None
    assert "Chandelier exit up" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "chandelier_mode": "confirm"})
    assert confirm.evaluate(_md(market)).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _fade()}))
    assert out.signal is None
    assert "Chandelier exit up against the short" in _blocked(out)


def test_efficiency_filter_blocks_extremes() -> None:
    bars = _breakout()
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "er_mode": "above", "er_min": 0.3}
    )
    assert floor.evaluate(_md({"PRIMARY": bars})).signal is not None
    out = floor.evaluate(_md({"PRIMARY": _chop()}))
    assert out.signal is None
    assert "Efficiency ratio" in _blocked(out)
    assert "below 0.3" in _blocked(out)
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "er_mode": "below", "er_max": 0.5}
    )
    assert cap.evaluate(_md({"PRIMARY": _chop()})).signal is not None
    out = cap.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "above 0.5" in _blocked(out)


def test_ulcer_filter_blocks_extremes() -> None:
    bars = _breakout()
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "ulcer_mode": "below", "ulcer_max": 5.0}
    )
    assert cap.evaluate(_md({"PRIMARY": bars})).signal is not None
    out = cap.evaluate(_md({"PRIMARY": _crash_recover()}))
    assert out.signal is None
    assert "Ulcer index" in _blocked(out)
    assert "above 5" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "ulcer_mode": "above", "ulcer_min": 1.0}
    )
    assert floor.evaluate(_md({"PRIMARY": _crash_recover()})).signal is not None
    out = floor.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "below 1" in _blocked(out)


def test_eem_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "eem_mode": "all_above", "eem_days": 50}
    )
    falling = _ending([60.0 - index * 0.1 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"EEM": falling}))
    assert out.signal is None
    assert "EEM below its SMA(50)" in _blocked(out)
    rising = _ending([40.0 + index * 0.1 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"EEM": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "eem_mode": "all_below", "eem_days": 50}
    )
    out = below.evaluate(_md(market, macro={"EEM": rising}))
    assert out.signal is None
    assert "EEM above its SMA(50)" in _blocked(out)


def test_wgmi_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "wgmi_mode": "all_above", "wgmi_days": 50}
    )
    falling = _ending([60.0 - index * 0.1 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"WGMI": falling}))
    assert out.signal is None
    assert "WGMI below its SMA(50)" in _blocked(out)
    rising = _ending([40.0 + index * 0.1 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"WGMI": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "wgmi_mode": "all_below", "wgmi_days": 50}
    )
    out = below.evaluate(_md(market, macro={"WGMI": rising}))
    assert out.signal is None
    assert "WGMI above its SMA(50)" in _blocked(out)


def test_vix9d_filter_blocks_the_ratio() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    when = bars[-1].t
    vix = _ending([20.0] * 120, when)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vix9d_mode": "below", "vix9d_min": 1.0}
    )
    out = below.evaluate(_md(market, macro={"VIX": vix, "VIX9D": _ending([25.0] * 120, when)}))
    assert out.signal is None
    assert "VIX9D/VIX ratio 1.25 above 1" in _blocked(out)
    assert below.evaluate(_md(market, macro={"VIX": vix, "VIX9D": _ending([15.0] * 120, when)})).signal is not None
    assert below.evaluate(_md(market)).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vix9d_mode": "above", "vix9d_min": 1.0}
    )
    out = above.evaluate(_md(market, macro={"VIX": vix, "VIX9D": _ending([15.0] * 120, when)}))
    assert out.signal is None
    assert "VIX9D/VIX ratio 0.75 below 1" in _blocked(out)
    assert above.evaluate(_md(market, macro={"VIX": vix, "VIX9D": _ending([25.0] * 120, when)})).signal is not None


def test_vvix_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vvix_mode": "all_above", "vvix_days": 50}
    )
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"VVIX": falling}))
    assert out.signal is None
    assert "VVIX below its SMA(50)" in _blocked(out)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"VVIX": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vvix_mode": "all_below", "vvix_days": 50}
    )
    out = below.evaluate(_md(market, macro={"VVIX": rising}))
    assert out.signal is None
    assert "VVIX above its SMA(50)" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    vortex_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "vortex_mode": "confirm"})
    assert vortex_strategy.warmup_requirements().bars["*"] >= 16
    trix_strategy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "trix_mode": "confirm"})
    assert trix_strategy.warmup_requirements().bars["*"] >= 47
    klinger = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "klinger_mode": "confirm"})
    assert klinger.warmup_requirements().bars["*"] >= 71
    force = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "force_mode": "confirm"})
    assert force.warmup_requirements().bars["*"] >= 16
    eom = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "eom_mode": "confirm"})
    assert eom.warmup_requirements().bars["*"] >= 30
    chandelier = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "chandelier_mode": "confirm"})
    assert chandelier.warmup_requirements().bars["*"] >= 24
    er = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "er_mode": "above"})
    assert er.warmup_requirements().bars["*"] >= 22
    ulcer = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "ulcer_mode": "below"})
    assert ulcer.warmup_requirements().bars["*"] >= 15
    eem = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "eem_mode": "all_above"})
    assert eem.warmup_requirements().bars["*"] == 202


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
        "EEM": _ending([40.0 + index * 0.1 for index in range(120)], when),
        "WGMI": _ending([60.0 - index * 0.1 for index in range(120)], when),
        "VIX": _ending([20.0] * 120, when),
        "VIX9D": _ending([15.0] * 120, when),
        "VVIX": _ending([80.0 + index * 0.2 for index in range(120)], when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["eem_trend"] == "above"
    assert row["wgmi_trend"] == "below"
    assert row["vix9d_ratio"] == pytest.approx(0.75)
    assert row["vvix_trend"] == "above"
    assert row["vortex"] is not None
    assert row["trix"] is not None
    assert row["klinger"] is not None
    assert row["klinger_signal"] is not None
    assert row["force"] is not None
    assert row["eom"] is not None
    assert row["chandelier"] == "up"
    assert row["efficiency"] is not None
    assert row["ulcer"] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["eem_trend"] is None
    assert plain["wgmi_trend"] is None
    assert plain["vix9d_ratio"] is None
    assert plain["vvix_trend"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("Vortex oscillator 0.42 below -0.2") == "strategy_filter_vortex"
    assert jf.filter_code("TRIX 0.233% below 0%") == "strategy_filter_trix"
    assert jf.filter_code("Klinger oscillator 0.1 below 0") == "strategy_filter_klinger"
    assert jf.filter_code("Elder Force Index -1 below 0") == "strategy_filter_force"
    assert jf.filter_code("Ease of Movement -0.300 below 0") == "strategy_filter_eom"
    assert jf.filter_code("Chandelier exit down") == "strategy_filter_chandelier"
    assert jf.filter_code("Efficiency ratio 0.17 below 0.3") == "strategy_filter_efficiency"
    assert jf.filter_code("Ulcer index 15.77 above 5") == "strategy_filter_ulcer"
    assert jf.filter_code("EEM below its SMA(50)") == "strategy_filter_eem"
    assert jf.filter_code("WGMI below its SMA(50)") == "strategy_filter_wgmi"
    assert jf.filter_code("VIX9D/VIX ratio 1.25 above 1") == "strategy_filter_vix9d"
    assert jf.filter_code("VVIX above its SMA(50)") == "strategy_filter_vvix"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "vortex": -0.5,
            "trix": -1.0,
            "klinger": -2.0,
            "force": -100.0,
            "eom": -0.5,
            "chandelier": "down",
            "efficiency": 0.1,
            "ulcer": 0.5,
            "eem_trend": "below",
            "wgmi_trend": "below",
            "vix9d_ratio": 0.8,
            "vvix_trend": "below",
        },
        2: {
            "side": "short",
            "vortex": 0.5,
            "trix": 1.0,
            "klinger": 2.0,
            "force": 100.0,
            "eom": 0.5,
            "chandelier": "up",
            "efficiency": 0.8,
            "ulcer": 6.0,
            "eem_trend": "above",
            "wgmi_trend": "above",
            "vix9d_ratio": 1.2,
            "vvix_trend": "above",
        },
        3: {
            "side": "long",
            "vortex": 0.0,
            "trix": 0.0,
            "klinger": 0.0,
            "force": 0.0,
            "eom": 0.0,
            "chandelier": "up",
            "efficiency": 0.4,
            "ulcer": 2.0,
            "eem_trend": "above",
            "wgmi_trend": "above",
            "vix9d_ratio": 0.95,
            "vvix_trend": "above",
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["vortex_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["trix_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["klinger_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["force_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["eom_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["chandelier_bucket"]["buckets"]} == {"up", "down"}
    assert {bucket["key"] for bucket in groups["efficiency_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["ulcer_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["eem_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["wgmi_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["vix9d_bucket"]["buckets"]} == {"contango", "flat", "backwardation"}
    assert {bucket["key"] for bucket in groups["vvix_bucket"]["buckets"]} == {"above", "below"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "vortex_mode": "confirm"}) == "vortex"
    assert agent.family_of({**base, "trix_mode": "confirm"}) == "trix"
    assert agent.family_of({**base, "klinger_mode": "confirm"}) == "klinger"
    assert agent.family_of({**base, "force_mode": "confirm"}) == "force_index"
    assert agent.family_of({**base, "eom_mode": "confirm"}) == "eom"
    assert agent.family_of({**base, "chandelier_mode": "above"}) == "chandelier"
    assert agent.family_of({**base, "er_mode": "above", "er_min": 0.3}) == "efficiency_ratio"
    assert agent.family_of({**base, "ulcer_mode": "below", "ulcer_max": 5.0}) == "ulcer"
    assert agent.family_of({**base, "eem_mode": "all_above", "eem_days": 50}) == "eem"
    assert agent.family_of({**base, "wgmi_mode": "all_above", "wgmi_days": 50}) == "wgmi"
    assert agent.family_of({**base, "vix9d_mode": "below", "vix9d_min": 1.0}) == "vix9d"
    assert agent.family_of({**base, "vvix_mode": "all_below", "vvix_days": 50}) == "vvix"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_vortex,
        agent.rule_trix,
        agent.rule_klinger,
        agent.rule_force,
        agent.rule_eom,
        agent.rule_chandelier,
        agent.rule_efficiency,
        agent.rule_ulcer,
        agent.rule_eem,
        agent.rule_wgmi,
        agent.rule_vix9d,
        agent.rule_vvix,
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
            "vortex_bucket": {"label": "Vortex oscillator", "buckets": [_bucket("low")]},
            "trix_bucket": {"label": "TRIX", "buckets": [_bucket("below")]},
            "klinger_bucket": {"label": "Klinger oscillator", "buckets": [_bucket("below")]},
            "force_bucket": {"label": "Elder Force Index", "buckets": [_bucket("below")]},
            "eom_bucket": {"label": "Ease of Movement", "buckets": [_bucket("below")]},
            "chandelier_bucket": {"label": "Chandelier exit", "buckets": [_bucket("down")]},
            "efficiency_bucket": {"label": "Efficiency ratio", "buckets": [_bucket("low")]},
            "ulcer_bucket": {"label": "Ulcer index", "buckets": [_bucket("high")]},
            "eem_bucket": {"label": "EEM vs SMA50", "buckets": [_bucket("below")]},
            "wgmi_bucket": {"label": "WGMI vs SMA50", "buckets": [_bucket("below")]},
            "vix9d_bucket": {"label": "VIX9D/VIX", "buckets": [_bucket("backwardation")]},
            "vvix_bucket": {"label": "VVIX vs SMA50", "buckets": [_bucket("below")]},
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
        "vortex",
        "trix",
        "klinger",
        "force_index",
        "eom",
        "chandelier",
        "efficiency_ratio",
        "ulcer",
        "eem",
        "wgmi",
        "vix9d",
        "vvix",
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


def test_prior_trials_counts_the_0_14_0_round() -> None:
    assert gate.PRIOR_TRIALS == 222
    assert agent.MAX_PROPOSALS == 4


# --- round 0.15.0 report ----------------------------------------------------


def test_round_1500_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.15.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.15.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.15.0-report"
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
    assert report["memory"]["seeded"] == 123
    assert report["memory"]["prior_trials"] == 174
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
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/EEM_1d.csv" in report["data_sha256"]
    assert "macro/WGMI_1d.csv" in report["data_sha256"]
    assert "macro/VIX9D_1d.csv" in report["data_sha256"]
    assert "macro/VVIX_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) == 12
    families = {item["family"] for item in report["proposals"]}
    assert {
        "vortex",
        "trix",
        "klinger",
        "force_index",
        "eom",
        "chandelier",
        "efficiency_ratio",
        "ulcer",
        "eem",
        "wgmi",
        "vix9d",
        "vvix",
    } <= families
    sources = {item["source"] for item in report["proposals"]}
    assert sources == {"probe"}
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    passed = [item for item in report["proposals"] if item["result"]["passes"]]
    failed = [item for item in report["proposals"] if not item["result"]["passes"]]
    assert [item["family"] for item in passed] == ["chandelier"]
    assert len(failed) == 11
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        result = item["result"]
        if item["family"] == "chandelier":
            assert result["passes"] is True
            assert result["failed"] is None
            assert result["why"] == "passed every bar"
            assert all(check["passes"] for check in result["checks"].values())
            assert result["base_28"]["cagr7"] == pytest.approx(40.75, abs=0.01)
            assert result["base_28"]["trades"] == 742
            assert result["base_28"]["net"] == pytest.approx(248601.21, abs=0.01)
            assert result["base_28"]["closed_dd"] == pytest.approx(15.90, abs=0.01)
            assert result["base_28"]["marked_dd"] == pytest.approx(19.94, abs=0.01)
            assert result["base_28"]["losing_years"] == []
            assert result["pool_40"]["cagr7"] == pytest.approx(40.75, abs=0.01)
            assert result["monte_carlo"]["chance_ruin"] == 0.0
            assert result["walk_forward"]["positive_folds"] == 5
            assert result["multiple_testing"]["trials"] == 187
        else:
            assert result["passes"] is False
            assert result["failed"]
    assert any(item["result"]["failed"] == "base_28" for item in failed)
    assert report["decision"]["ship"] is True
    assert report["decision"]["name"] == "Chandelier exit confirms the trade"
    assert report["decision"]["stage"] == "agent"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["promoted_version"] == "agent-round-0.15.0"
    chosen = report["chosen"]
    assert chosen["name"] == "Chandelier exit confirms the trade"
    assert chosen["stage"] == "agent"
    assert chosen["strategy_params"]["chandelier_mode"] == "confirm"
    assert chosen["strategy_params"]["channel"] == 30
    assert chosen["strategy_params"]["vol_percentile_max"] == pytest.approx(90.0)
    assert chosen["cagr7"] == pytest.approx(40.75, abs=0.01)
    assert chosen["summary"]["trades"] == 742
    assert chosen["summary"]["pnl_net"] == pytest.approx(248601.21, abs=0.01)
    assert chosen["summary"]["max_drawdown_peak_pct"] == pytest.approx(15.90, abs=0.01)
    assert chosen["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(19.94, abs=0.01)
    assert chosen["summary"]["losing_years"] == []
    note = (ROOT / "docs" / "research" / "round-0.15.0.md").read_text(encoding="utf-8")
    assert "Ship: True" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.15.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: True" in strategy


def test_round_1500_promotion_is_in_the_live_profile() -> None:
    from server.config import load_settings

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.strategy.params["chandelier_mode"] == "confirm"
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert profile.strategy.params["vol_percentile_max"] == pytest.approx(90.0)
    preset = load_settings(ROOT / "config" / "okx-4h-trend.json")
    assert preset.strategy == profile.strategy
    validation = load_settings(ROOT / "config" / "okx-validation.json")
    assert validation.strategy == profile.strategy
