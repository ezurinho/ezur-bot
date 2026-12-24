"""Round 0.3.6: channel ensemble, ATR compression, body quality and the funding tilt hook."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from server.models import Bar, SessionInfo
from server.portfolio import ReplayTrade, replay
from server.strategy.base import MarketData
from server.strategy.channel_ensemble import ChannelEnsembleParams, ChannelEnsembleStrategy
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.registry import resolve_strategy

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1) -> list[Bar]:
    return [
        Bar(
            t=T0 + timedelta(hours=4 * i),
            o=c,
            h=c + width,
            l=c - width,
            c=c,
            v=1.0,
        )
        for i, c in enumerate(closes)
    ]


def _md(bars: list[Bar]) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    return MarketData(
        session=session,
        clock=bars[-1].t,
        primary="PRIMARY",
        bars={"PRIMARY": bars},
        context={"tick_size": 0.01},
    )


def test_channel_ensemble_needs_warmup_before_anything_else():
    strategy = ChannelEnsembleStrategy({"channels": [5, 10], "atr_period": 3, "filter": 10, "adx_period": 0})
    out = strategy.evaluate(_md(_bars([100.0] * 5)))
    assert out.state == "warmup"


def test_channel_ensemble_long_breakout_when_channels_agree():
    strategy = ChannelEnsembleStrategy(
        {"channels": [5, 10, 20], "min_votes": 2, "atr_period": 3, "filter": 10, "adx_period": 0, "stop_atr": 3.0}
    )
    closes = [100 + i * 0.5 for i in range(30)] + [120.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "long"
    assert out.signal.stop_price < 120.0
    assert out.signal.target_price is None
    assert out.signal.strength == 1.0


def test_channel_ensemble_needs_min_votes():
    closes = [100 - i * 0.5 for i in range(21)] + [92.5]
    two = ChannelEnsembleStrategy(
        {"channels": [5, 20], "min_votes": 2, "atr_period": 3, "filter": 0, "adx_period": 0}
    )
    out = two.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"
    one = ChannelEnsembleStrategy(
        {"channels": [5, 20], "min_votes": 1, "atr_period": 3, "filter": 0, "adx_period": 0}
    )
    out_one = one.evaluate(_md(_bars(closes)))
    assert out_one.signal is not None
    assert out_one.signal.side == "long"


def test_channel_ensemble_short_breakout_with_tide_down():
    strategy = ChannelEnsembleStrategy(
        {"channels": [5, 10, 20], "min_votes": 2, "atr_period": 3, "filter": 10, "adx_period": 0}
    )
    closes = [100 - i * 0.5 for i in range(30)] + [80.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "short"
    assert out.signal.stop_price > 80.0


def test_channel_ensemble_long_only_skips_the_short_breakout():
    strategy = ChannelEnsembleStrategy(
        {"channels": [5, 10, 20], "min_votes": 2, "atr_period": 3, "filter": 10, "adx_period": 0, "long_only": True}
    )
    closes = [100 - i * 0.5 for i in range(30)] + [80.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"


def test_channel_ensemble_filter_blocks_a_breakout_against_the_tide():
    strategy = ChannelEnsembleStrategy(
        {"channels": [5], "min_votes": 1, "atr_period": 3, "filter": 20, "adx_period": 0}
    )
    closes = [200.0 - i for i in range(19)] + [175.0, 176.5, 178.0, 179.0, 180.0, 181.0, 184.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"


def test_channel_ensemble_fixed_target_sits_above_the_entry():
    strategy = ChannelEnsembleStrategy(
        {
            "channels": [5, 10, 20],
            "min_votes": 2,
            "atr_period": 3,
            "filter": 10,
            "adx_period": 0,
            "target_mode": "fixed",
            "rr": 2.0,
        }
    )
    closes = [100 + i * 0.5 for i in range(30)] + [120.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.target_price is not None
    assert out.signal.target_price > 120.0


def test_channel_ensemble_rejects_bad_params():
    with pytest.raises(ValidationError):
        ChannelEnsembleParams.model_validate({"channels": []})
    with pytest.raises(ValidationError):
        ChannelEnsembleParams.model_validate({"channels": [20, 20]})
    with pytest.raises(ValidationError):
        ChannelEnsembleParams.model_validate({"channels": [20], "bogus": 1})


def test_channel_ensemble_is_in_the_registry():
    strategy = resolve_strategy("channel_ensemble", {"channels": [20, 40], "min_votes": 1})
    assert isinstance(strategy, ChannelEnsembleStrategy)
    assert strategy.id == "channel_ensemble"


def test_channel_trend_atr_ratio_blocks_a_volatility_spike():
    closes = [100 + i * 0.5 for i in range(60)]
    bars = _bars(closes)
    last = bars[-1]
    bars[-1] = Bar(t=last.t, o=last.c, h=140.0, l=119.0, c=135.0, v=1.0)
    blocked = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 0, "atr_ratio_max": 0.8}
    )
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.phases[-1].key == "confirm"
    assert "ATR ratio" in out.phases[-1].detail
    open_ = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 0})
    out_open = open_.evaluate(_md(bars))
    assert out_open.signal is not None
    assert out_open.signal.side == "long"


def test_channel_trend_body_min_blocks_a_weak_close():
    closes = [100 + i * 0.5 for i in range(15)]
    bars = _bars(closes)
    last = bars[-1]
    bars.append(Bar(t=last.t + timedelta(hours=4), o=last.c, h=115.0, l=107.4, c=108.0, v=1.0))
    blocked = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 0, "body_min": 0.7}
    )
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.phases[-1].key == "confirm"
    assert "bar range" in out.phases[-1].detail
    open_ = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 0})
    out_open = open_.evaluate(_md(bars))
    assert out_open.signal is not None
    assert out_open.signal.side == "long"


def test_replay_size_at_scales_the_risk_budget():
    trades = [
        ReplayTrade(
            symbol="BTC",
            side="long",
            opened_ts=T0,
            closed_ts=T0 + timedelta(hours=4),
            r=1.0,
            entry=100.0,
            stop=99.0,
            budget=250.0,
        )
    ]
    full = replay(trades, initial_capital=25_000.0, risk_pct=1.0)
    half = replay(
        trades,
        initial_capital=25_000.0,
        risk_pct=1.0,
        size_at=lambda symbol, side, when: 0.5,
    )
    assert full["rows"][0]["pnl"] == pytest.approx(250.0)
    assert half["rows"][0]["pnl"] == pytest.approx(125.0)
