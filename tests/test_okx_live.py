"""Real OKX calls, off by default: OKX_LIVE=1 pytest tests/test_okx_live.py.

The rest of the feed tests fake the transport. These two ask the venue, so they
can catch a path or a field that only the real payload exposes. They need
network access and are skipped otherwise, which keeps the suite offline.
"""

from __future__ import annotations

import os

import pytest

from server.market.okx import MAX_LIMIT, OKXFeed

pytestmark = pytest.mark.skipif(
    os.environ.get("OKX_LIVE") != "1",
    reason="set OKX_LIVE=1 to call the real OKX public endpoints",
)


def test_the_real_venue_returns_closed_bars_and_a_book() -> None:
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=10, timeout_s=20.0)

    bars = feed.fetch(5)["BTC"]
    assert len(bars) == 5
    assert bars == sorted(bars, key=lambda bar: bar.t)
    assert len({bar.t for bar in bars}) == 5
    assert all(bar.t.second == 0 and bar.t.microsecond == 0 for bar in bars)
    assert all(bar.l <= min(bar.o, bar.c) for bar in bars)
    assert all(bar.h >= max(bar.o, bar.c) for bar in bars)

    quote = feed.fetch_quotes()["BTC"]
    assert 0 < quote.bid <= quote.ask
    assert quote.last is None or quote.last > 0


def test_the_real_history_endpoint_reaches_past_one_page() -> None:
    # /market/candles serves a single page here; the second page must come from
    # /market/history-candles. If either path or the `after` cursor were wrong,
    # the count would stop at the first page.
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=MAX_LIMIT + 100, timeout_s=30.0)

    bars = feed.fetch_deep(MAX_LIMIT + 100)["BTC"]
    assert len(bars) >= MAX_LIMIT
    assert len({bar.t for bar in bars}) == len(bars)
    assert bars == sorted(bars, key=lambda bar: bar.t)
    span_minutes = (bars[-1].t - bars[0].t).total_seconds() / 60
    assert span_minutes >= len(bars) - 5
