"""One refusal, end to end, on a saved paper feed.

The panel does not read the console line: it reads the status route. This test
runs the real paper loop over a fixed tape. The first bar opens a position and
the next bars carry a new signal, so the risk gate refuses them. Then it asks
/api/status what the panel would show.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from server.config import Settings
from server.engine import TradingEngine
from server.market.feed import CSVFeed
from server.strategy.base import Signal, StrategyOutput, Warmup

FEED = Path(__file__).parent / "fixtures" / "paper-feed-refusal.csv"


class _FreshKeyStrategy:
    """Signals on every bar with a new key, so the engine evaluates each one."""

    id = "fresh"
    version = "0.0.0"
    params = {}

    def warmup_requirements(self):
        return Warmup(bars={"*": 1})

    def evaluate(self, md):
        bar = md.bars[md.primary][-1]
        return StrategyOutput(
            state="active",
            state_label="Asset",
            signal=Signal(
                key=f"fresh-{md.clock.isoformat()}",
                side="long",
                reason="test",
                ts=md.clock,
                stop_price=bar.c - 5,
            ),
        )


def test_a_refusal_on_a_saved_feed_reaches_the_panel_status(client, tmp_path):
    settings = Settings()
    # The loop paces itself with this value. A high value keeps the test short
    # without touching the tick order.
    settings.feed.replay_speed = 10_000
    # The events route reads the app store, so the paper loop writes there too.
    store = client.app.state.store
    engine = TradingEngine(
        settings,
        store,
        feed=CSVFeed(FEED, ["PRIMARY"]),
        strategy=_FreshKeyStrategy(),
        mode="paper",
    )
    engine.start()
    asyncio.run(engine.run())

    # The route reads the engine from the app state. This is the same object
    # the panel talks to over HTTP.
    client.app.state.engine = engine
    data = client.get("/api/status").json()["data"]

    assert data["mode"] == "paper"
    assert data["position"] is not None
    risk = data["risk"]
    assert risk["blocked"] is True
    assert risk["block_reason"] == "position_open"
    assert risk["block_count"] >= 1
    assert data["strategy"]["rejections"]["position_open"] >= 1

    rows = risk["rejection_recent"]
    assert rows, "the panel reads the recent list, not only the log line"
    assert rows[-1]["code"] == "position_open"
    assert rows[-1]["explain"] == "there is already an open position"

    events = client.get("/api/events", params={"limit": 50}).json()
    risk_rows = [row for row in events if row.get("category") == "risk"]
    assert risk_rows
    assert risk_rows[0]["message"] == (
        "rejected signal: there is already an open position"
    )
