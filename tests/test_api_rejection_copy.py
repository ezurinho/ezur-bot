"""The panel reads the refusal text from the server, so the server must say it.

The risk manager writes the reason, the engine keeps it in the status snapshot
and forwards it to the event feed. This test drives one real refusal through
that path and pins the exact text: a reader of the panel sees an English
sentence that names the rule which blocked the order.
"""

from __future__ import annotations

from datetime import timedelta

from server.strategy.base import Signal, StrategyOutput, Warmup
from tests.conftest import NOW
from tests.test_engine import _tick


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


def test_a_blocked_order_reaches_the_panel_in_english(client):
    engine = client.app.state.engine
    engine.strategy = _FreshKeyStrategy()
    engine.start()

    # The first bar opens a position, the next bar carries a second signal and
    # the risk gate refuses it because a position is already open.
    engine._process(_tick(NOW))
    engine._process(_tick(NOW + timedelta(minutes=16)))
    engine._process(_tick(NOW + timedelta(minutes=32)))

    status = client.get("/api/status").json()
    recent = status["data"]["risk"]["rejection_recent"]
    row = next(item for item in recent if item["code"] == "position_open")
    assert row["code"] == "position_open"

    events = client.get("/api/events", params={"limit": 50}).json()
    risk = [item for item in events if item.get("category") == "risk"]
    assert risk, "the refusal must reach the event feed"
    message = risk[0]["message"]
    assert message == "rejected signal: there is already an open position"
    assert message.isascii()
