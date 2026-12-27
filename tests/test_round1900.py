"""Round 0.19.0 tests: Twiggs Money Flow, Bollinger BandWidth, Donchian width, Chaikin volatility, Market Facilitation Index and the Vertical Horizontal Filter."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from server.models import Bar
from server.strategy.indicators import (
    bollinger_bandwidth,
    chaikin_volatility,
    donchian_width,
    market_facilitation_index,
    twiggs_money_flow,
    vertical_horizontal_filter,
)

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(
    closes: list[float],
    widths: list[float] | None = None,
    volumes: list[float] | None = None,
) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        width = widths[index] if widths is not None else 0.1
        volume = volumes[index] if volumes is not None else 1.0
        out.append(
            Bar(
                t=T0 + timedelta(hours=4 * index),
                o=close,
                h=close + width,
                l=close - width,
                c=close,
                v=volume,
            )
        )
    return out


def test_twiggs_money_flow_reads_the_flow() -> None:
    up = twiggs_money_flow(_bars([100 + index for index in range(50)]), 21)
    down = twiggs_money_flow(_bars([200 - index for index in range(50)]), 21)
    assert up is not None and up > 50
    assert down is not None and down < 50
    assert twiggs_money_flow(_bars([100 + index for index in range(5)]), 21) is None


def test_bollinger_bandwidth_reads_the_squeeze() -> None:
    steady = bollinger_bandwidth([100 + 0.5 * index for index in range(60)], 20, 2.0)
    wide = bollinger_bandwidth([100 + (index % 2) * 10 for index in range(60)], 20, 2.0)
    assert steady is not None and wide is not None
    assert wide > steady
    assert bollinger_bandwidth([100.0] * 60, 20, 2.0) == pytest.approx(0.0)
    assert bollinger_bandwidth([100 + index for index in range(5)], 20, 2.0) is None


def test_donchian_width_reads_the_range() -> None:
    steady = donchian_width(_bars([100 + 0.5 * index for index in range(60)]), 20)
    wide = donchian_width(_bars([100 + (index % 2) * 10 for index in range(60)]), 20)
    assert steady is not None and wide is not None
    assert wide > steady
    assert donchian_width(_bars([100 + index for index in range(5)]), 20) is None


def test_chaikin_volatility_reads_the_expansion() -> None:
    closes = [100 + 0.5 * index for index in range(60)]
    expanding = [1.0 + 0.05 * index for index in range(60)]
    contracting = [4.0 - 0.05 * index for index in range(60)]
    up = chaikin_volatility(_bars(closes, widths=expanding), 10, 10)
    down = chaikin_volatility(_bars(closes, widths=contracting), 10, 10)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert chaikin_volatility(_bars(closes[:12]), 10, 10) is None


def test_market_facilitation_index_reads_the_volume() -> None:
    closes = [100 + 0.5 * index for index in range(30)]
    calm = market_facilitation_index(_bars(closes, widths=[0.5] * 30, volumes=[2.0] * 30), 20)
    assert calm == pytest.approx(0.5)
    assert market_facilitation_index(_bars(closes, volumes=[0.0] * 30), 20) is None
    assert market_facilitation_index(_bars(closes[:5]), 20) is None


def test_vertical_horizontal_filter_reads_the_trend() -> None:
    trend = vertical_horizontal_filter([100 + index for index in range(40)], 28)
    chop = vertical_horizontal_filter([100 + (0.5 if index % 2 else -0.5) for index in range(40)], 28)
    assert trend is not None and trend == pytest.approx(1.0)
    assert chop is not None and chop < 0.1
    assert vertical_horizontal_filter([100 + index for index in range(10)], 28) is None


def test_the_new_helpers_share_the_none_on_empty_bars() -> None:
    assert twiggs_money_flow([]) is None
    assert bollinger_bandwidth([]) is None
    assert donchian_width([]) is None
    assert chaikin_volatility([]) is None
    assert market_facilitation_index([]) is None
    assert vertical_horizontal_filter([]) is None
