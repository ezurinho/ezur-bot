"""Round 0.2.86: the bumpy ride of the paper test (streaks and recovery factor)."""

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


def test_paper_goal_names_the_longest_losing_and_winning_streaks() -> None:
    pnls = [10.0, -5.0, -4.0, -3.0, 8.0, 2.0, 1.0, -6.0, 7.0]
    rows = [_row(pnl, closed=START + timedelta(hours=index + 1)) for index, pnl in enumerate(pnls)]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["longest_loss_streak"] == 3
    assert goal["longest_loss_streak_pnl"] == pytest.approx(-12.0)
    assert goal["longest_win_streak"] == 3
    assert goal["longest_win_streak_pnl"] == pytest.approx(11.0)


def test_paper_goal_streak_ties_keep_the_biggest_run() -> None:
    pnls = [-5.0, 1.0, -3.0, 2.0, 0.0, 10.0, 0.0, 5.0]
    rows = [_row(pnl, closed=START + timedelta(hours=index + 1)) for index, pnl in enumerate(pnls)]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["longest_loss_streak"] == 1
    assert goal["longest_loss_streak_pnl"] == pytest.approx(-5.0)
    assert goal["longest_win_streak"] == 1
    assert goal["longest_win_streak_pnl"] == pytest.approx(10.0)


def test_paper_goal_flat_trade_breaks_a_streak() -> None:
    pnls = [10.0, 0.0, 5.0, -4.0, 0.0, -6.0]
    rows = [_row(pnl, closed=START + timedelta(hours=index + 1)) for index, pnl in enumerate(pnls)]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["longest_win_streak"] == 1
    assert goal["longest_win_streak_pnl"] == pytest.approx(10.0)
    assert goal["longest_loss_streak"] == 1
    assert goal["longest_loss_streak_pnl"] == pytest.approx(-6.0)


def test_paper_goal_recovery_factor_is_net_over_the_deepest_fall() -> None:
    rows = [
        _row(100.0, closed=START + timedelta(hours=1)),
        _row(-40.0, closed=START + timedelta(hours=2)),
        _row(20.0, closed=START + timedelta(hours=3)),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["net"] == pytest.approx(80.0)
    assert goal["max_drawdown"] == pytest.approx(40.0)
    assert goal["recovery_factor"] == pytest.approx(2.0)


def test_paper_goal_recovery_factor_is_null_without_a_fall() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(20.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["max_drawdown"] == 0.0
    assert goal["recovery_factor"] is None
    assert goal["longest_loss_streak"] == 0
    assert goal["longest_loss_streak_pnl"] == 0.0
    assert goal["longest_win_streak"] == 2
    assert goal["longest_win_streak_pnl"] == pytest.approx(30.0)


def test_paper_goal_recovery_factor_can_be_negative() -> None:
    rows = [
        _row(-10.0, closed=START + timedelta(hours=1)),
        _row(-5.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["net"] == pytest.approx(-15.0)
    assert goal["max_drawdown"] == pytest.approx(15.0)
    assert goal["recovery_factor"] == pytest.approx(-1.0)


def test_paper_goal_empty_has_no_streaks_or_recovery_factor() -> None:
    goal = paper_goal([], now=START + timedelta(days=1))
    assert goal["longest_loss_streak"] == 0
    assert goal["longest_loss_streak_pnl"] == 0.0
    assert goal["longest_win_streak"] == 0
    assert goal["longest_win_streak_pnl"] == 0.0
    assert goal["recovery_factor"] is None


def test_paper_goal_api_and_snapshot_carry_the_ride_numbers(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    for key in (
        "longest_loss_streak",
        "longest_loss_streak_pnl",
        "longest_win_streak",
        "longest_win_streak_pnl",
        "recovery_factor",
    ):
        assert key in body, key
    assert body["longest_loss_streak"] == 0
    assert body["recovery_factor"] is None
    brain = client.get("/api/brain").json()
    assert "longest_loss_streak" in brain["paper_goal"]
    assert "recovery_factor" in brain["paper_goal"]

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
                opened_ts=first - timedelta(hours=4),
                closed_ts=first,
                pnl_gross=10.0,
                pnl_net=10.0,
                r_multiple=1.0,
                exit_reason="target",
                mode="paper",
                signal_key="ride-1",
            )
        )
        second = START + timedelta(hours=2)
        store.insert_trade(
            TradeRecord(
                symbol="BTC",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=95.0,
                opened_ts=second - timedelta(hours=4),
                closed_ts=second,
                pnl_gross=-5.0,
                pnl_net=-5.0,
                r_multiple=-0.5,
                exit_reason="stop",
                mode="paper",
                signal_key="ride-2",
            )
        )
        goal = engine.paper_goal()
        assert goal["longest_win_streak"] == 1
        assert goal["longest_loss_streak"] == 1
        assert goal["recovery_factor"] == pytest.approx(1.0)
    finally:
        store.close()
