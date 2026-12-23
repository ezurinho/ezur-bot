"""Round 0.2.83: the paper test against the old test, the drawdown wait, plain words."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord
from server.paper_goal import paper_goal
from server.strategy.null_strategy import NullStrategy

START = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


def _row(pnl: float, *, closed: datetime, mode: str = "paper") -> dict:
    return {
        "closed_ts": closed.isoformat(),
        "pnl_net": pnl,
        "r_multiple": 0.0,
        "mode": mode,
    }


def test_paper_goal_drawdown_wait_stops_at_the_recovery() -> None:
    rows = [
        _row(100.0, closed=START + timedelta(hours=1)),
        _row(-60.0, closed=START + timedelta(hours=25)),
        _row(100.0, closed=START + timedelta(hours=73)),
    ]
    goal = paper_goal(rows, now=START + timedelta(hours=96))
    assert goal["max_drawdown"] == pytest.approx(60.0)
    assert goal["max_drawdown_days"] == pytest.approx(2.0)
    assert goal["drawdown_days"] == pytest.approx(0.0)


def test_paper_goal_drawdown_wait_includes_the_current_one() -> None:
    # First dip: one hour under the high. Then a longer dip still open.
    rows = [
        _row(100.0, closed=START + timedelta(hours=1)),
        _row(-30.0, closed=START + timedelta(hours=2)),
        _row(40.0, closed=START + timedelta(hours=3)),
        _row(-50.0, closed=START + timedelta(hours=4)),
    ]
    goal = paper_goal(rows, now=START + timedelta(hours=28))
    assert goal["max_drawdown"] == pytest.approx(50.0)
    assert goal["drawdown_days"] == pytest.approx(1.0)
    assert goal["max_drawdown_days"] == pytest.approx(1.0)


def test_paper_goal_drawdown_wait_keeps_the_longest_old_one() -> None:
    # A three day dip that recovered, then a short dip still open.
    rows = [
        _row(100.0, closed=START + timedelta(hours=1)),
        _row(-40.0, closed=START + timedelta(hours=2)),
        _row(100.0, closed=START + timedelta(hours=74)),
        _row(-20.0, closed=START + timedelta(hours=75)),
    ]
    goal = paper_goal(rows, now=START + timedelta(hours=81))
    assert goal["max_drawdown_days"] == pytest.approx(3.0)
    assert goal["drawdown_days"] == pytest.approx(0.25)


def test_paper_goal_drawdown_wait_is_zero_without_a_fall() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(0.0, closed=START + timedelta(hours=2)),
        _row(20.0, closed=START + timedelta(hours=3)),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=2))
    assert goal["max_drawdown"] == 0.0
    assert goal["max_drawdown_days"] == 0.0
    assert goal["drawdown_days"] == 0.0
    empty = paper_goal([], now=START + timedelta(days=2))
    assert empty["max_drawdown_days"] == 0.0
    assert empty["drawdown_days"] == 0.0


def test_paper_goal_drawdown_wait_ignores_trades_before_the_start() -> None:
    rows = [
        _row(-500.0, closed=START - timedelta(days=3)),
        _row(100.0, closed=START + timedelta(hours=1)),
        _row(50.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["trades"] == 2
    assert goal["max_drawdown"] == 0.0
    assert goal["max_drawdown_days"] == 0.0


def test_paper_goal_api_and_snapshot_carry_the_drawdown_wait(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    for key in ("max_drawdown_days", "drawdown_days"):
        assert key in body, key
    assert body["max_drawdown_days"] == 0.0
    assert body["drawdown_days"] == 0.0
    brain = client.get("/api/brain").json()
    assert "max_drawdown_days" in brain["paper_goal"]
    assert "drawdown_days" in brain["paper_goal"]

    store = Store(":memory:")
    try:
        engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy())
        first = START + timedelta(hours=1)
        store.insert_trade(
            TradeRecord(
                symbol="BTC",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=110.0,
                opened_ts=first - timedelta(hours=8),
                closed_ts=first,
                pnl_gross=100.0,
                pnl_net=100.0,
                r_multiple=2.0,
                exit_reason="target",
                signal_key="wait-1",
            )
        )
        store.insert_trade(
            TradeRecord(
                symbol="BTC",
                side="short",
                units=1,
                entry_price=100.0,
                exit_price=101.0,
                opened_ts=first - timedelta(hours=1),
                closed_ts=first + timedelta(hours=1),
                pnl_gross=-50.0,
                pnl_net=-50.0,
                r_multiple=-1.0,
                exit_reason="stop",
                signal_key="wait-2",
            )
        )
        engine.invalidate_stats()
        goal = engine.snapshot()["data"]["paper_goal"]
        assert goal["max_drawdown"] == pytest.approx(50.0)
        assert goal["max_drawdown_days"] >= goal["drawdown_days"] >= 0.0
        assert goal["max_drawdown_days"] > 0.0
    finally:
        store.close()
