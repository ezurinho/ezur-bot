from __future__ import annotations

from datetime import datetime, timedelta, timezone

from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendParams, ChannelTrendStrategy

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


def test_channel_trend_needs_warmup_before_anything_else():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    out = strategy.evaluate(_md(_bars([100.0] * 5)))
    assert out.state == "warmup"


def test_channel_trend_long_breakout_with_tide_up():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "stop_atr": 3.0, "rr": 2.0})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "long"
    assert out.signal.stop_price < 112.0 < out.signal.target_price


def test_channel_trend_short_breakout_with_tide_down():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    closes = [100 - i * 0.5 for i in range(15)] + [88.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "short"
    assert out.signal.target_price < 88.0 < out.signal.stop_price


def test_channel_trend_filter_blocks_a_breakout_against_the_tide():
    # Price falls for a long stretch (tide down), then ticks up through the
    # last 5 bars' high but stays under the 100-bar mean: no long signal.
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 20})
    closes = [200.0 - i for i in range(19)] + [175.0, 176.5, 178.0, 179.0, 180.0, 181.0, 184.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"


def test_channel_trend_filter_off_takes_the_raw_breakout():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 0})
    closes = [200.0 - i for i in range(19)] + [175.0, 176.5, 178.0, 179.0, 180.0, 181.0, 184.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "long"


def test_channel_trend_rejects_unknown_params():
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        ChannelTrendParams.model_validate({"channel": 5, "bogus": 1})


def test_channel_trend_channel_excludes_the_bar_under_test():
    # A flat channel then a close right at the top of it: with the bar excluded
    # the close is above the channel, so the breakout fires.
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 0})
    closes = [100.0] * 12 + [102.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "long"


def test_channel_trend_long_only_skips_the_short_breakout():
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "long_only": True}
    )
    closes = [100 - i * 0.5 for i in range(15)] + [88.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"
    long_only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "long_only": True}
    )
    up = [100 + i * 0.5 for i in range(15)] + [112.0]
    out_up = long_only.evaluate(_md(_bars(up)))
    assert out_up.signal is not None
    assert out_up.signal.side == "long"


def test_channel_trend_rsi_filter_blocks_an_overbought_breakout():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rsi_period": 5, "rsi_max": 70})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.phases[-1].key == "confirm"
    assert "RSI" in out.phases[-1].detail


def test_channel_trend_rsi_filter_passes_a_calm_breakout():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rsi_period": 5, "rsi_min": 50, "rsi_max": 100})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.phases[-1].detail == "passed"


def test_channel_trend_adx_filter_blocks_a_flat_market():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 3, "adx_min": 60})
    closes = [100, 100.4, 99.8, 100.3, 99.9, 100.2, 99.7, 100.1, 99.8, 100.3, 99.9, 100.2, 99.8, 100.1, 99.9, 103.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "ADX" in out.phases[-1].detail


def test_channel_trend_volume_filter_blocks_thin_breakout():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "vol_period": 5, "vol_mult": 2.0})
    bars = _bars([100 + i * 0.5 for i in range(15)] + [112.0])
    out = strategy.evaluate(_md(bars))
    assert out.signal is None
    assert "volume" in out.phases[-1].detail
    bars[-1].v = 5.0
    out = strategy.evaluate(_md(bars))
    assert out.signal is not None
    assert out.signal.reason.endswith("volume>=2x SMA(5)")


def test_channel_trend_without_secondary_filter_has_no_confirm_phase():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert all(phase.key != "confirm" for phase in out.phases)
