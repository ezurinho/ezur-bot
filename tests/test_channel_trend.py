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


# ---------------------------------------------------------------------------
# 0.2.18 — optional strategy variants (all off by default: the base stays)
# ---------------------------------------------------------------------------

def _bars_at(start: datetime, closes: list[float], width: float = 0.1) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * i), o=c, h=c + width, l=c - width, c=c, v=1.0)
        for i, c in enumerate(closes)
    ]


def test_channel_trend_defaults_keep_the_base_rule():
    params = ChannelTrendParams()
    assert params.excluded_weekdays == []
    assert params.stop_mode == "atr"
    assert params.atr_pct_min == 0.0
    assert params.min_breakout_atr == 0.0
    assert params.rr == 3.0 and params.stop_atr == 3.0


def test_channel_trend_excluded_weekdays_blocks_monday_only():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    monday = datetime(2026, 1, 5, tzinfo=timezone.utc)
    bars = _bars_at(monday - timedelta(hours=4 * 15), closes)
    assert bars[-1].t.weekday() == 0
    blocked = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_weekdays": [0]})
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.state == "scanning"
    assert out.phases[-1].detail == "Monday excluded"
    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_weekdays": [1]})
    assert other.evaluate(_md(bars)).signal is not None


def test_channel_trend_excluded_weekdays_validates_and_sorts():
    import pytest
    from pydantic import ValidationError

    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_weekdays": [4, 0, 2]})
    assert strategy.params.excluded_weekdays == [0, 2, 4]
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_weekdays": [7]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_weekdays": [1, 1]})


def test_channel_trend_excluded_entry_weekdays_checks_the_fill_bar():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    friday = datetime(2026, 1, 9, 20, tzinfo=timezone.utc)
    bars = _bars_at(friday - timedelta(hours=4 * 15), closes)
    assert bars[-1].t.weekday() == 4 and bars[-1].t.hour == 20
    blocked = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_weekdays": [5]})
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.state == "scanning"
    assert out.phases[-1].detail == "Saturday entry excluded"
    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_weekdays": [4]})
    assert other.evaluate(_md(bars)).signal is not None


def test_channel_trend_excluded_entry_weekdays_validates_and_sorts():
    import pytest
    from pydantic import ValidationError

    strategy = ChannelTrendStrategy({"excluded_entry_weekdays": [6, 5]})
    assert strategy.params.excluded_entry_weekdays == [5, 6]
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_weekdays": [7]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_weekdays": [5, 5]})


def test_channel_trend_structural_stop_uses_the_opposite_channel_edge():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    bars = _bars(closes)
    structural = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stop_atr": 3.0, "rr": 2.0, "stop_mode": "structural"}
    )
    atr_stop = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stop_atr": 3.0, "rr": 2.0}
    )
    out_s = structural.evaluate(_md(bars))
    out_a = atr_stop.evaluate(_md(bars))
    assert out_s.signal is not None and out_a.signal is not None
    # Previous 5 bars are 105..107 (low 104.9, high 107.1): the structural stop sits at 104.9.
    assert out_s.signal.stop_price == 104.9
    assert out_s.signal.target_price == 126.2
    assert out_s.signal.reason.endswith("structural stop")
    assert out_a.signal.stop_price == 105.7
    assert out_a.signal.stop_price > out_s.signal.stop_price


def test_channel_trend_atr_pct_min_skips_quiet_bars():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    quiet = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "atr_pct_min": 10.0})
    out = quiet.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "below 10%" in out.phases[-1].detail
    normal = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "atr_pct_min": 1.0})
    out_ok = normal.evaluate(_md(_bars(closes)))
    assert out_ok.signal is not None
    assert out_ok.signal.reason.endswith("ATR>=1%")


def test_channel_trend_min_breakout_atr_skips_thin_breakouts():
    closes = [100 + i * 0.5 for i in range(15)] + [107.3]
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert base.evaluate(_md(_bars(closes))).signal is not None
    strict = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "min_breakout_atr": 0.5})
    out = strict.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "below 0.5 ATR" in out.phases[-1].detail


# ---------------------------------------------------------------------------
# 0.2.68 - optional SMA slope filter and ATR cap (off by default)
# ---------------------------------------------------------------------------

def test_channel_trend_slope_and_atr_cap_default_to_off():
    params = ChannelTrendParams()
    assert params.filter_slope_bars == 0
    assert params.atr_pct_max == 0.0


def test_channel_trend_slope_filter_blocks_a_breakout_when_the_tide_falls():
    closes = [100] * 5 + [140, 135, 130, 125, 120, 115, 110, 105, 104, 105, 106, 108, 112]
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 5})
    slope = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 5, "filter_slope_bars": 5})
    assert base.evaluate(_md(_bars(closes))).signal is not None
    out = slope.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "slope" in out.phases[-1].detail


def test_channel_trend_slope_filter_passes_a_rising_tide_breakout():
    closes = [100] * 8 + [160, 140, 125, 115, 110, 112, 115, 118, 121, 125, 130]
    slope = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 5, "filter_slope_bars": 5})
    out = slope.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.reason.endswith("SMA(5) slope 5 bars")


def test_channel_trend_ma_sep_defaults_to_off():
    params = ChannelTrendParams()
    assert params.ma_sep_fast == 50
    assert params.ma_sep_min == 0.0


def test_channel_trend_ma_sep_blocks_a_breakout_when_the_mas_are_too_close():
    closes = [100] * 8 + [160, 140, 125, 115, 110, 112, 115, 118, 121, 125, 130]
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 5})
    assert base.evaluate(_md(_bars(closes))).signal is not None
    strict = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 5, "ma_sep_fast": 2, "ma_sep_min": 5.0}
    )
    out = strict.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "separation" in out.phases[-1].detail
    loose = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 5, "ma_sep_fast": 2, "ma_sep_min": 4.0}
    )
    ok = loose.evaluate(_md(_bars(closes)))
    assert ok.signal is not None
    assert "SMA(2) separation>=4% from SMA(5)" in ok.signal.reason


def test_channel_trend_atr_pct_max_skips_extreme_volatility():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "atr_pct_max": 0.01})
    out = cap.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert "above 0.01%" in out.phases[-1].detail
    loose = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "atr_pct_max": 20.0})
    out_ok = loose.evaluate(_md(_bars(closes)))
    assert out_ok.signal is not None
    assert out_ok.signal.reason.endswith("ATR<=20%")


# ---------------------------------------------------------------------------
# 0.3.9 - optional ADX cap, breakout distance cap and excluded entry months
# ---------------------------------------------------------------------------

def test_channel_trend_adx_cap_breakout_cap_and_months_default_to_off():
    params = ChannelTrendParams()
    assert params.adx_max == 0.0
    assert params.max_breakout_atr == 0.0
    assert params.excluded_entry_months == []


def test_channel_trend_adx_max_blocks_a_hot_breakout():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 3})
    assert base.evaluate(_md(_bars(closes))).signal is not None
    capped = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 3, "adx_max": 1.0})
    out = capped.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.phases[-1].detail == "ADX 100 above 1"
    loose = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "adx_period": 3, "adx_max": 100.0})
    assert loose.evaluate(_md(_bars(closes))).signal is not None


def test_channel_trend_max_breakout_atr_skips_an_extended_breakout():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert base.evaluate(_md(_bars(closes))).signal is not None
    capped = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "max_breakout_atr": 1.0})
    out = capped.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.phases[-1].detail == "breakout 2.33 ATR above 1 ATR"
    loose = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "max_breakout_atr": 5.0})
    out_ok = loose.evaluate(_md(_bars(closes)))
    assert out_ok.signal is not None
    assert out_ok.signal.reason.endswith("breakout<=5 ATR")


def test_channel_trend_excluded_entry_months_checks_the_fill_bar():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    start = datetime(2026, 8, 31, 20, tzinfo=timezone.utc) - timedelta(hours=4 * 15)
    bars = _bars_at(start, closes)
    assert bars[-1].t.month == 8 and bars[-1].t.hour == 20
    blocked = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_months": [9]})
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.state == "scanning"
    assert out.phases[-1].detail == "September entry excluded"
    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_months": [8]})
    allowed = other.evaluate(_md(bars))
    assert allowed.signal is not None
    assert "no August entries" in allowed.signal.reason


def test_channel_trend_excluded_entry_months_validates_and_sorts():
    import pytest
    from pydantic import ValidationError

    strategy = ChannelTrendStrategy({"excluded_entry_months": [12, 9]})
    assert strategy.params.excluded_entry_months == [9, 12]
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_months": [13]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_months": [0]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_months": [9, 9]})


def test_channel_trend_excluded_entry_hours_checks_the_fill_bar():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    start = datetime(2026, 1, 9, 12, tzinfo=timezone.utc) - timedelta(hours=4 * 15)
    bars = _bars_at(start, closes)
    assert bars[-1].t.hour == 12
    blocked = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_hours": [16]})
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.state == "scanning"
    assert out.phases[-1].detail == "16:00 UTC entry excluded"
    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_hours": [12]})
    allowed = other.evaluate(_md(bars))
    assert allowed.signal is not None
    assert "no 12:00 UTC entries" in allowed.signal.reason


def test_channel_trend_excluded_entry_hours_validates_and_sorts():
    import pytest
    from pydantic import ValidationError

    strategy = ChannelTrendStrategy({"excluded_entry_hours": [20, 4, 12]})
    assert strategy.params.excluded_entry_hours == [4, 12, 20]
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_hours": [24]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_hours": [-1]})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"excluded_entry_hours": [4, 4]})
