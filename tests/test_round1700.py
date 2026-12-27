"""Round 0.17.0 tests: Hurst exponent, return entropy, Garman-Klass volatility, Relative Vigor Index, Center of Gravity, Stochastic RSI, z-score, HYG, SLV, SMH, USDJPY and VXN/VIX."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    center_of_gravity,
    garman_klass_volatility,
    hurst_exponent,
    relative_vigor_index,
    shannon_entropy,
    stochastic_rsi,
    zscore,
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


def _mirror(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=bar.t, o=500.0 - bar.o, h=500.0 - bar.l, l=500.0 - bar.h, c=500.0 - bar.c, v=bar.v)
        for bar in bars
    ]


def _drop() -> list[Bar]:
    closes = [100.0 * (1.01**index) for index in range(100)]
    closes.append(closes[-1] * 0.95)
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _mix_closes(n: int = 300) -> list[float]:
    closes = [100.0]
    for index in range(n - 1):
        step = 0.01 * math.sin(index * 1.7) + 0.004 * math.cos(index * 0.31)
        closes.append(closes[-1] * (1 + step))
    return closes


def _alt_closes(n: int = 300) -> list[float]:
    closes = [100.0]
    for index in range(n - 1):
        step = 0.01 if index % 2 == 0 else -0.0099
        closes.append(closes[-1] * (1 + step))
    return closes


def _spread_closes(n: int = 300, values: list[float] | None = None) -> list[float]:
    values = values or [-0.04, -0.03, -0.02, -0.01, 0.01, 0.02, 0.03, 0.04]
    closes = [100.0]
    for index in range(n - 1):
        closes.append(closes[-1] * (1 + values[index % len(values)]))
    return closes


def _breakout_of(closes: list[float]) -> list[Bar]:
    out = list(closes)
    out.append(max(out[-5:]) + 5.0)
    return _bars(out)


def _rvi_long_blocked() -> list[Bar]:
    closes = [100 + index * 0.5 for index in range(100)]
    open_ = closes[-1] + 5.0
    closes.append(open_ + 0.1)
    opens = [closes[0] - 0.2] + [closes[index - 1] for index in range(1, len(closes) - 1)] + [open_]
    widths = [0.1] * (len(closes) - 1) + [2.0]
    return _bars(closes, opens=opens, widths=widths)


def _bounce() -> list[Bar]:
    closes = [100 - index * 0.5 for index in range(60)]
    closes.append(closes[-1] + 6.0)
    return _bars(closes)


# --- indicator helpers ------------------------------------------------------


def test_hurst_exponent_reads_persistence() -> None:
    persistent = hurst_exponent(_mix_closes(), 100)
    anti = hurst_exponent(_alt_closes(), 100)
    assert persistent is not None and persistent > 0.5
    assert anti is not None and anti < 0.2
    assert hurst_exponent(_mix_closes()[:50], 100) is None
    assert hurst_exponent([100.0] * 200, 100) is None


def test_shannon_entropy_reads_the_spread() -> None:
    spread = shannon_entropy(_spread_closes(300, [-0.05, -0.04, -0.03, -0.02, -0.01, 0.01, 0.02, 0.03, 0.04, 0.05]), 50, 8)
    two = shannon_entropy(_alt_closes(), 50, 8)
    assert spread is not None and spread > 0.9
    assert two is not None and two == pytest.approx(math.log(2) / math.log(8), abs=0.02)
    assert shannon_entropy(_alt_closes()[:20], 50, 8) is None
    assert shannon_entropy([100.0] * 100, 50, 8) is None


def test_garman_klass_volatility_reads_the_range() -> None:
    flat = [Bar(t=T0 + timedelta(hours=4 * index), o=100.0, h=100.5, l=99.5, c=100.0, v=1.0) for index in range(25)]
    value = garman_klass_volatility(flat, 20)
    assert value == pytest.approx(math.log(100.5 / 99.5) / math.sqrt(2) * 100, rel=1e-6)
    wide = [Bar(t=T0 + timedelta(hours=4 * index), o=100.0, h=105.0, l=95.0, c=100.0, v=1.0) for index in range(25)]
    assert garman_klass_volatility(wide, 20) > value
    assert garman_klass_volatility(flat[:5], 20) is None


def test_relative_vigor_index_reads_the_bars() -> None:
    up = relative_vigor_index(_trend(), 10)
    down = relative_vigor_index(_mirror(_trend()), 10)
    assert up is not None and up[0] > up[1] > 0
    assert down is not None and down[0] < down[1] < 0
    assert relative_vigor_index(_trend()[:5], 10) is None


def test_center_of_gravity_reads_the_turn() -> None:
    up = center_of_gravity([bar.c for bar in _trend()], 10)
    down = center_of_gravity([bar.c for bar in _mirror(_trend())], 10)
    assert up is not None and up[0] > up[1]
    assert down is not None and down[0] < down[1]
    assert center_of_gravity([bar.c for bar in _trend()][:5], 10) is None


def test_stochastic_rsi_reads_the_bounce() -> None:
    bounce = stochastic_rsi([bar.c for bar in _bounce()], 14, 3)
    trend = stochastic_rsi([bar.c for bar in _trend()], 14, 3)
    assert bounce is not None and bounce[0] > bounce[1]
    assert trend is not None and trend[0] == pytest.approx(50.0)
    assert stochastic_rsi([bar.c for bar in _bounce()][:20], 14, 3) is None


def test_zscore_reads_the_distance() -> None:
    up = zscore([bar.c for bar in _trend()], 50)
    down = zscore([bar.c for bar in _mirror(_trend())], 50)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert zscore([100.0] * 100, 50) is None
    assert zscore([bar.c for bar in _trend()][:10], 50) is None


# --- strategy filters -------------------------------------------------------


def test_hurst_filter_blocks_the_anti_persistent_tape() -> None:
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "hurst_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": _breakout_of(_mix_closes())})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _breakout_of(_spread_closes())}))
    assert out.signal is None
    assert "Hurst exponent" in _blocked(out)
    assert "not persistent" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "hurst_mode": "above", "hurst_min": 0.5}
    )
    out = above.evaluate(_md({"PRIMARY": _breakout_of(_spread_closes())}))
    assert out.signal is None
    assert "below 0.5" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "hurst_mode": "below", "hurst_max": 0.5}
    )
    out = below.evaluate(_md({"PRIMARY": _breakout_of(_mix_closes())}))
    assert out.signal is None
    assert "above 0.5" in _blocked(out)


def test_entropy_filter_blocks_the_noisy_tape() -> None:
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "entropy_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": _breakout_of(_alt_closes())})).signal is not None
    noisy = _breakout_of(_spread_closes(300, [-0.05, -0.04, -0.03, -0.02, -0.01, 0.01, 0.02, 0.03, 0.04, 0.05]))
    out = confirm.evaluate(_md({"PRIMARY": noisy}))
    assert out.signal is None
    assert "Return entropy" in _blocked(out)
    assert "noisy tape" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "entropy_mode": "above", "entropy_min": 0.5}
    )
    out = above.evaluate(_md({"PRIMARY": _breakout_of(_alt_closes())}))
    assert out.signal is None
    assert "below 0.5" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "entropy_mode": "below", "entropy_max": 0.5}
    )
    out = below.evaluate(_md({"PRIMARY": noisy}))
    assert out.signal is None
    assert "above 0.5" in _blocked(out)


def test_gk_filter_blocks_extremes() -> None:
    trend = _trend()
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "gk_mode": "below", "gk_max": 0.1}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Garman-Klass volatility" in _blocked(out)
    assert "above 0.1%" in _blocked(out)
    loose = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "gk_mode": "below", "gk_max": 1.0}
    )
    assert loose.evaluate(_md({"PRIMARY": trend})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "gk_mode": "above", "gk_min": 1.0}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "below 1%" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "gk_mode": "above", "gk_min": 0.1}
    )
    assert floor.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_rvi_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rvi_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _rvi_long_blocked()}))
    assert out.signal is None
    assert "Relative Vigor Index" in _blocked(out)
    assert "below its signal" in _blocked(out)
    assert "against the long" in _blocked(out)
    above = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rvi_mode": "above"})
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 0" in _blocked(out)
    below = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rvi_mode": "below"})
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_cog_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "cog_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cog_mode": "above", "cog_min": -5.4}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "Center of Gravity" in _blocked(out)
    assert "below -5.4" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cog_mode": "below", "cog_max": -5.5}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above -5.5" in _blocked(out)


def test_stochrsi_filter_blocks_the_wrong_side() -> None:
    bounce = _bounce()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "stochrsi_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": bounce})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(bounce)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _trend()}))
    assert out.signal is None
    assert "Stochastic RSI" in _blocked(out)
    assert "below its signal" in _blocked(out)
    assert "against the long" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stochrsi_mode": "above", "stochrsi_min": 60.0}
    )
    out = above.evaluate(_md({"PRIMARY": _trend()}))
    assert out.signal is None
    assert "below 60" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stochrsi_mode": "below", "stochrsi_max": 40.0}
    )
    out = below.evaluate(_md({"PRIMARY": bounce}))
    assert out.signal is None
    assert "above 40" in _blocked(out)


def test_zscore_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "zscore_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = confirm.evaluate(_md({"PRIMARY": _drop()}))
    assert out.signal is None
    assert "Z-score" in _blocked(out)
    assert "above 0 against the short" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "zscore_mode": "above", "zscore_min": 2.5}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "below 2.5" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "zscore_mode": "below", "zscore_max": 0.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    for name, key in (("HYG", "hyg"), ("SLV", "slv"), ("SMH", "smh"), ("USDJPY", "usdjpy")):
        above = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = above.evaluate(_md(market, macro={name: falling}))
        assert out.signal is None
        assert f"{name} below its SMA(50)" in _blocked(out)
        assert above.evaluate(_md(market, macro={name: rising})).signal is not None
        assert above.evaluate(_md(market)).signal is not None
        below = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_below", f"{key}_days": 50}
        )
        out = below.evaluate(_md(market, macro={name: rising}))
        assert out.signal is None
        assert f"{name} above its SMA(50)" in _blocked(out)


def test_vxn_filter_blocks_the_ratio() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    when = bars[-1].t
    vix = _ending([20.0] * 120, when)
    high = _ending([30.0] * 120, when)
    low = _ending([15.0] * 120, when)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vxn_mode": "below", "vxn_min": 1.0}
    )
    assert below.evaluate(_md(market, macro={"VIX": vix, "VXN": low})).signal is not None
    out = below.evaluate(_md(market, macro={"VIX": vix, "VXN": high}))
    assert out.signal is None
    assert "VXN/VIX ratio" in _blocked(out)
    assert "above 1" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vxn_mode": "above", "vxn_min": 1.0}
    )
    assert above.evaluate(_md(market, macro={"VIX": vix, "VXN": high})).signal is not None
    out = above.evaluate(_md(market, macro={"VIX": vix, "VXN": low}))
    assert out.signal is None
    assert "below 1" in _blocked(out)
    assert below.evaluate(_md(market)).signal is not None


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    hurst = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "hurst_mode": "confirm"})
    assert hurst.warmup_requirements().bars["*"] >= 102
    entropy = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "entropy_mode": "confirm"})
    assert entropy.warmup_requirements().bars["*"] >= 52
    gk = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "gk_mode": "below"})
    assert gk.warmup_requirements().bars["*"] >= 21
    rvi = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "rvi_mode": "confirm"})
    assert rvi.warmup_requirements().bars["*"] >= 14
    cog = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "cog_mode": "confirm"})
    assert cog.warmup_requirements().bars["*"] >= 14
    stochrsi = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "stochrsi_mode": "confirm"}
    )
    assert stochrsi.warmup_requirements().bars["*"] >= 48
    zscore = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "zscore_mode": "confirm"})
    assert zscore.warmup_requirements().bars["*"] >= 51
    hyg = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "hyg_mode": "all_above"})
    assert hyg.warmup_requirements().bars["*"] == 202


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
        "HYG": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "SLV": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "SMH": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "USDJPY": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "VIX": _ending([20.0] * 120, when),
        "VXN": _ending([25.0] * 120, when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["hyg_trend"] == "above"
    assert row["slv_trend"] == "above"
    assert row["smh_trend"] == "above"
    assert row["usdjpy_trend"] == "above"
    assert row["vxn_ratio"] == pytest.approx(1.25)
    assert row["hurst"] is not None
    assert row["entropy"] is not None
    assert row["gk_vol"] is not None
    assert row["rvi"] is not None
    assert row["rvi_signal"] is not None
    assert row["cog"] is not None
    assert row["cog_signal"] is not None
    assert row["stochrsi_k"] is not None
    assert row["stochrsi_d"] is not None
    assert row["zscore"] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["hyg_trend"] is None
    assert plain["vxn_ratio"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("Hurst exponent 0.40 below 0.5") == "strategy_filter_hurst"
    assert jf.filter_code("Return entropy 0.95 above 0.9 (noisy tape)") == "strategy_filter_entropy"
    assert jf.filter_code("Garman-Klass volatility 2.50% above 2%") == "strategy_filter_gk"
    assert jf.filter_code("Relative Vigor Index 0.100 below its signal 0.200") == "strategy_filter_rvi"
    assert jf.filter_code("Center of Gravity -5.60 below -5.4") == "strategy_filter_cog"
    assert jf.filter_code("Stochastic RSI 80.0 above 80") == "strategy_filter_stochrsi"
    assert jf.filter_code("Z-score 1.20 above 1") == "strategy_filter_zscore"
    assert jf.filter_code("HYG below its SMA(50)") == "strategy_filter_hyg"
    assert jf.filter_code("SLV below its SMA(50)") == "strategy_filter_slv"
    assert jf.filter_code("SMH below its SMA(50)") == "strategy_filter_smh"
    assert jf.filter_code("USDJPY below its SMA(50)") == "strategy_filter_usdjpy"
    assert jf.filter_code("VXN/VIX ratio 1.10 above 1") == "strategy_filter_vxn"
    assert jf.filter_code("Stochastic RSI 80.0 above 80") != "strategy_filter_rsi"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "hurst": 0.40,
            "entropy": 0.70,
            "gk_vol": 0.8,
            "rvi": -0.2,
            "cog": -5.7,
            "stochrsi_k": 10.0,
            "zscore": -1.5,
            "hyg_trend": "below",
            "slv_trend": "below",
            "smh_trend": "below",
            "usdjpy_trend": "below",
            "vxn_ratio": 0.8,
        },
        2: {
            "side": "short",
            "hurst": 0.60,
            "entropy": 0.98,
            "gk_vol": 3.0,
            "rvi": 0.2,
            "cog": -5.3,
            "stochrsi_k": 90.0,
            "zscore": 1.5,
            "hyg_trend": "above",
            "slv_trend": "above",
            "smh_trend": "above",
            "usdjpy_trend": "above",
            "vxn_ratio": 1.2,
        },
        3: {
            "side": "long",
            "hurst": 0.50,
            "entropy": 0.90,
            "gk_vol": 1.5,
            "rvi": 0.0,
            "cog": -5.5,
            "stochrsi_k": 50.0,
            "zscore": 0.0,
            "hyg_trend": "above",
            "slv_trend": "above",
            "smh_trend": "above",
            "usdjpy_trend": "above",
            "vxn_ratio": 0.95,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["hurst_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["entropy_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["gk_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["rvi_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {bucket["key"] for bucket in groups["cog_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["stochrsi_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["zscore_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["hyg_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["slv_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["smh_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["usdjpy_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["vxn_bucket"]["buckets"]} == {"low", "mid", "high"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "hurst_mode": "confirm"}) == "hurst"
    assert agent.family_of({**base, "entropy_mode": "confirm"}) == "entropy"
    assert agent.family_of({**base, "gk_mode": "below", "gk_max": 2.0}) == "gk"
    assert agent.family_of({**base, "rvi_mode": "confirm"}) == "rvi"
    assert agent.family_of({**base, "cog_mode": "confirm"}) == "cog"
    assert agent.family_of({**base, "stochrsi_mode": "confirm"}) == "stochrsi"
    assert agent.family_of({**base, "zscore_mode": "confirm"}) == "zscore"
    assert agent.family_of({**base, "hyg_mode": "all_above", "hyg_days": 50}) == "hyg"
    assert agent.family_of({**base, "slv_mode": "all_above", "slv_days": 50}) == "slv"
    assert agent.family_of({**base, "smh_mode": "all_above", "smh_days": 50}) == "smh"
    assert agent.family_of({**base, "usdjpy_mode": "all_above", "usdjpy_days": 50}) == "usdjpy"
    assert agent.family_of({**base, "vxn_mode": "below", "vxn_min": 1.0}) == "vxn"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_hurst,
        agent.rule_entropy,
        agent.rule_gk,
        agent.rule_rvi,
        agent.rule_cog,
        agent.rule_stochrsi,
        agent.rule_zscore,
        agent.rule_hyg,
        agent.rule_slv,
        agent.rule_smh,
        agent.rule_usdjpy,
        agent.rule_vxn,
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
            "hurst_bucket": {"label": "Hurst exponent", "buckets": [_bucket("low")]},
            "entropy_bucket": {"label": "Return entropy", "buckets": [_bucket("high")]},
            "gk_bucket": {"label": "Garman-Klass volatility", "buckets": [_bucket("high")]},
            "rvi_bucket": {"label": "Relative Vigor Index", "buckets": [_bucket("below")]},
            "cog_bucket": {"label": "Center of Gravity", "buckets": [_bucket("low")]},
            "stochrsi_bucket": {"label": "Stochastic RSI", "buckets": [_bucket("high")]},
            "zscore_bucket": {"label": "Z-score", "buckets": [_bucket("low")]},
            "hyg_bucket": {"label": "HYG vs SMA50", "buckets": [_bucket("below")]},
            "slv_bucket": {"label": "SLV vs SMA50", "buckets": [_bucket("below")]},
            "smh_bucket": {"label": "SMH vs SMA50", "buckets": [_bucket("below")]},
            "usdjpy_bucket": {"label": "USDJPY vs SMA50", "buckets": [_bucket("below")]},
            "vxn_bucket": {"label": "VXN/VIX", "buckets": [_bucket("high")]},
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
        "hurst",
        "entropy",
        "gk",
        "rvi",
        "cog",
        "stochrsi",
        "zscore",
        "hyg",
        "slv",
        "smh",
        "usdjpy",
        "vxn",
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


def test_prior_trials_counts_the_0_16_0_round() -> None:
    assert gate.PRIOR_TRIALS == 210
    assert agent.MAX_PROPOSALS == 4


def test_round_1700_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.17.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.17.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.17.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["prior_trials"] == 198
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
        "0.16.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    for name in ("HYG_1d.csv", "SLV_1d.csv", "SMH_1d.csv", "USDJPY_1d.csv", "VXN_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 13
    sources = {item["source"] for item in report["proposals"]}
    assert sources == {"agent", "probe"}
    families = {item["family"] for item in report["proposals"]}
    assert {
        "hurst",
        "entropy",
        "gk",
        "rvi",
        "cog",
        "stochrsi",
        "zscore",
        "hyg",
        "slv",
        "smh",
        "usdjpy",
        "vxn",
    } <= families
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != gate.BASE_PARAMS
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
        assert decision["promoted_version"] == "agent-round-0.17.0"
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
    note = (ROOT / "docs" / "research" / "round-0.17.0.md").read_text(encoding="utf-8")
    assert f"Ship: {bool(passed)}" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.17.0-strategy.md").read_text(encoding="utf-8")
    assert f"Ship: {bool(passed)}" in strategy
