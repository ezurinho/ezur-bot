"""Round 0.2.82: the paper forward test edge numbers (breakeven win rate, expectancy, hold time)."""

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


def _row(
    pnl: float,
    *,
    closed: datetime,
    hold_hours: float | None = 4.0,
    opened: datetime | None = None,
    r: float = 0.0,
    mode: str = "paper",
) -> dict:
    row = {
        "closed_ts": closed.isoformat(),
        "pnl_net": pnl,
        "r_multiple": r,
        "mode": mode,
    }
    if opened is not None:
        row["opened_ts"] = opened.isoformat()
    elif hold_hours is not None:
        row["opened_ts"] = (closed - timedelta(hours=hold_hours)).isoformat()
    return row


def test_paper_goal_edge_metrics() -> None:
    rows = [
        _row(100.0, closed=START + timedelta(hours=1), hold_hours=10, r=2.0),
        _row(-50.0, closed=START + timedelta(hours=2), hold_hours=2, r=-1.0),
        _row(120.0, closed=START + timedelta(hours=3), hold_hours=10, r=2.4),
        _row(-30.0, closed=START + timedelta(hours=4), hold_hours=2, r=-0.6),
        _row(0.0, closed=START + timedelta(hours=5), hold_hours=5, r=0.0),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["trades"] == 5
    assert goal["wins"] == 2 and goal["losses"] == 2 and goal["flat"] == 1
    assert goal["avg_win"] == pytest.approx(110.0)
    assert goal["avg_loss"] == pytest.approx(40.0)
    assert goal["payoff_ratio"] == pytest.approx(2.75)
    # Breakeven win rate = 40 / (110 + 40) = 26.67%.
    assert goal["breakeven_win_rate"] == pytest.approx(0.2667, abs=0.0001)
    assert goal["win_rate"] == pytest.approx(0.4)
    assert goal["beats_breakeven"] is True
    assert goal["expectancy"] == pytest.approx(28.0)
    assert goal["net"] == pytest.approx(140.0)
    assert goal["avg_win_hold_hours"] == pytest.approx(10.0)
    assert goal["avg_loss_hold_hours"] == pytest.approx(2.0)
    assert goal["avg_hold_hours"] == pytest.approx(5.8)


def test_paper_goal_edge_without_wins_or_without_losses() -> None:
    wins_only = paper_goal(
        [
            _row(10.0, closed=START + timedelta(hours=1), hold_hours=4),
            _row(20.0, closed=START + timedelta(hours=2), hold_hours=2),
        ]
    )
    assert wins_only["avg_win"] == pytest.approx(15.0)
    assert wins_only["avg_loss"] == 0.0
    assert wins_only["payoff_ratio"] is None
    assert wins_only["breakeven_win_rate"] is None
    assert wins_only["beats_breakeven"] is None
    assert wins_only["expectancy"] == pytest.approx(15.0)
    assert wins_only["avg_win_hold_hours"] == pytest.approx(3.0)
    assert wins_only["avg_loss_hold_hours"] is None
    assert wins_only["avg_hold_hours"] == pytest.approx(3.0)

    losses_only = paper_goal(
        [
            _row(-10.0, closed=START + timedelta(hours=1)),
            _row(-20.0, closed=START + timedelta(hours=2)),
        ]
    )
    assert losses_only["avg_win"] == 0.0
    assert losses_only["avg_loss"] == pytest.approx(15.0)
    assert losses_only["payoff_ratio"] is None
    assert losses_only["breakeven_win_rate"] is None
    assert losses_only["beats_breakeven"] is None
    assert losses_only["expectancy"] == pytest.approx(-15.0)

    flat_only = paper_goal([_row(0.0, closed=START + timedelta(hours=1))])
    assert flat_only["trades"] == 1
    assert flat_only["avg_win"] == 0.0 and flat_only["avg_loss"] == 0.0
    assert flat_only["payoff_ratio"] is None and flat_only["breakeven_win_rate"] is None
    assert flat_only["expectancy"] == 0.0

    empty = paper_goal([], now=START)
    assert empty["avg_win"] == 0.0 and empty["avg_loss"] == 0.0
    assert empty["payoff_ratio"] is None and empty["breakeven_win_rate"] is None
    assert empty["beats_breakeven"] is None
    assert empty["expectancy"] == 0.0
    assert empty["avg_hold_hours"] is None
    assert empty["avg_win_hold_hours"] is None and empty["avg_loss_hold_hours"] is None


def test_paper_goal_is_below_breakeven_when_the_win_rate_is_low() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(-20.0, closed=START + timedelta(hours=2)),
        _row(-20.0, closed=START + timedelta(hours=3)),
    ]
    goal = paper_goal(rows)
    assert goal["avg_win"] == pytest.approx(10.0)
    assert goal["avg_loss"] == pytest.approx(20.0)
    assert goal["payoff_ratio"] == pytest.approx(0.5)
    assert goal["breakeven_win_rate"] == pytest.approx(0.6667, abs=0.0001)
    assert goal["beats_breakeven"] is False
    assert goal["expectancy"] == pytest.approx(-10.0)
    assert goal["status"] == "below"


def test_paper_goal_hold_time_skips_broken_timestamps() -> None:
    rows = [
        # Opened after it closed: impossible, the hold time is ignored.
        _row(
            10.0,
            closed=START + timedelta(hours=1),
            opened=START + timedelta(hours=2),
        ),
        # No opened_ts at all.
        _row(10.0, closed=START + timedelta(hours=2), hold_hours=None),
        # One valid trade: 6 hours.
        _row(-5.0, closed=START + timedelta(hours=9), hold_hours=6),
    ]
    goal = paper_goal(rows)
    assert goal["trades"] == 3
    assert goal["avg_hold_hours"] == pytest.approx(6.0)
    assert goal["avg_win_hold_hours"] is None
    assert goal["avg_loss_hold_hours"] == pytest.approx(6.0)


def test_paper_goal_api_and_snapshot_carry_the_edge_numbers(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    for key in (
        "avg_win",
        "avg_loss",
        "payoff_ratio",
        "breakeven_win_rate",
        "beats_breakeven",
        "expectancy",
        "avg_hold_hours",
        "avg_win_hold_hours",
        "avg_loss_hold_hours",
    ):
        assert key in body, key
    assert body["payoff_ratio"] is None
    assert body["beats_breakeven"] is None
    assert body["expectancy"] == 0.0
    brain = client.get("/api/brain").json()
    assert brain["paper_goal"]["breakeven_win_rate"] is None

    store = Store(":memory:")
    try:
        engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy())
        closed = START + timedelta(hours=2)
        store.insert_trade(
            TradeRecord(
                symbol="BTC",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=110.0,
                opened_ts=closed - timedelta(hours=8),
                closed_ts=closed,
                pnl_gross=100.0,
                pnl_net=100.0,
                r_multiple=2.0,
                exit_reason="target",
                signal_key="edge-1",
            )
        )
        store.insert_trade(
            TradeRecord(
                symbol="BTC",
                side="short",
                units=1,
                entry_price=100.0,
                exit_price=101.0,
                opened_ts=closed - timedelta(hours=1),
                closed_ts=closed + timedelta(hours=1),
                pnl_gross=-50.0,
                pnl_net=-50.0,
                r_multiple=-1.0,
                exit_reason="stop",
                signal_key="edge-2",
            )
        )
        engine.invalidate_stats()
        goal = engine.snapshot()["data"]["paper_goal"]
        assert goal["avg_win"] == pytest.approx(100.0)
        assert goal["avg_loss"] == pytest.approx(50.0)
        assert goal["payoff_ratio"] == pytest.approx(2.0)
        assert goal["breakeven_win_rate"] == pytest.approx(0.3333, abs=0.0001)
        assert goal["beats_breakeven"] is True
        assert goal["expectancy"] == pytest.approx(25.0)
        assert goal["avg_win_hold_hours"] == pytest.approx(8.0)
        assert goal["avg_loss_hold_hours"] == pytest.approx(2.0)
    finally:
        store.close()
