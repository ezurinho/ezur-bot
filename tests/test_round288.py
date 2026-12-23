"""Round 0.2.88: the pace of the paper test (trades per day and the close date)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.paper_goal import paper_goal

START = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


def _row(pnl: float, *, closed: datetime, mode: str = "paper") -> dict:
    return {
        "closed_ts": closed.isoformat(),
        "pnl_net": pnl,
        "r_multiple": pnl / 10.0,
        "mode": mode,
    }


def test_paper_goal_pace_counts_trades_per_day_and_close_date() -> None:
    rows = [
        _row(10.0 if index % 3 else -4.0, closed=START + timedelta(hours=index + 1))
        for index in range(12)
    ]
    goal = paper_goal(rows, now=START + timedelta(hours=12))
    assert goal["trades"] == 12
    assert goal["trades_to_go"] == 28
    assert goal["trades_per_day"] == 24.0
    assert goal["eta_days"] == 1.17
    assert goal["eta_date"] == "2026-12-24"


def test_paper_goal_pace_is_null_without_trades_or_elapsed_time() -> None:
    empty = paper_goal([], now=START + timedelta(days=1))
    assert empty["trades_per_day"] is None
    assert empty["eta_days"] is None
    assert empty["eta_date"] is None
    rows = [_row(10.0, closed=START + timedelta(hours=1))]
    same_moment = paper_goal(rows, now=START)
    assert same_moment["trades_per_day"] is None
    assert same_moment["eta_days"] is None
    assert same_moment["eta_date"] is None


def test_paper_goal_pace_is_null_when_the_test_is_full() -> None:
    rows = [
        _row(10.0 if index % 3 else -4.0, closed=START + timedelta(hours=index + 1))
        for index in range(40)
    ]
    goal = paper_goal(rows, now=START + timedelta(days=2))
    assert goal["trades"] == 40
    assert goal["trades_to_go"] == 0
    assert goal["trades_per_day"] == 20.0
    assert goal["eta_days"] is None
    assert goal["eta_date"] is None


def test_paper_goal_pace_handles_a_slow_test() -> None:
    rows = [_row(10.0, closed=START + timedelta(hours=1))]
    goal = paper_goal(rows, now=START + timedelta(days=2))
    assert goal["trades_per_day"] == 0.5
    assert goal["eta_days"] == 78.0
    assert goal["eta_date"] == "2027-03-13"


def test_paper_goal_api_and_snapshot_carry_the_pace(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    assert "trades_per_day" in body
    assert "eta_days" in body
    assert "eta_date" in body
    brain = client.get("/api/brain").json()
    assert "trades_per_day" in brain["paper_goal"]
    assert "eta_days" in brain["paper_goal"]
    assert "eta_date" in brain["paper_goal"]
