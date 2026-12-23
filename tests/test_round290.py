"""Round 0.2.90: is the edge real yet? The t-statistic of the average trade."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.paper_goal import paper_goal

START = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


def _row(r_multiple: float | None, *, closed: datetime, mode: str = "paper") -> dict:
    return {
        "closed_ts": closed.isoformat(),
        "pnl_net": (r_multiple if r_multiple is not None else 0.0) * 10.0,
        "r_multiple": r_multiple,
        "mode": mode,
    }


def _rows(values: list[float | None]) -> list[dict]:
    return [
        _row(value, closed=START + timedelta(hours=index + 1))
        for index, value in enumerate(values)
    ]


def test_paper_goal_t_stat_on_a_small_sample() -> None:
    goal = paper_goal(_rows([2.0, -1.0, 2.0, -1.0, 2.0]), now=START + timedelta(hours=12))
    assert goal["trades"] == 5
    assert goal["avg_r"] == 0.8
    assert goal["r_std"] == 1.6432
    assert goal["t_stat"] == 1.0887
    assert goal["t_trades_needed"] == 17


def test_paper_goal_t_stat_above_the_line_needs_no_more_trades() -> None:
    goal = paper_goal(
        _rows([3.0, 3.0, 3.0, -1.0, -1.0, 3.0, 3.0, -1.0]),
        now=START + timedelta(hours=12),
    )
    assert goal["avg_r"] == 1.5
    assert goal["r_std"] == 2.0702
    assert goal["t_stat"] == 2.0494
    assert goal["t_trades_needed"] is None


def test_paper_goal_t_stat_is_null_without_two_trades_or_a_spread() -> None:
    empty = paper_goal([], now=START + timedelta(hours=12))
    assert empty["r_std"] is None
    assert empty["t_stat"] is None
    assert empty["t_trades_needed"] is None

    one = paper_goal(_rows([2.0]), now=START + timedelta(hours=12))
    assert one["r_std"] is None
    assert one["t_stat"] is None
    assert one["t_trades_needed"] is None

    same = paper_goal(_rows([1.0, 1.0]), now=START + timedelta(hours=12))
    assert same["r_std"] == 0.0
    assert same["t_stat"] is None
    assert same["t_trades_needed"] is None

    losing = paper_goal(_rows([-1.0, -2.0]), now=START + timedelta(hours=12))
    assert losing["avg_r"] == -1.5
    assert losing["r_std"] == 0.7071
    assert losing["t_stat"] == -3.0
    assert losing["t_trades_needed"] is None


def test_paper_goal_t_stat_skips_rows_without_an_r() -> None:
    goal = paper_goal(_rows([4.0, None, -1.0]), now=START + timedelta(hours=12))
    assert goal["trades"] == 3
    assert goal["avg_r"] == 1.5
    assert goal["r_std"] == 3.5355
    assert goal["t_stat"] == 0.6
    assert goal["t_trades_needed"] == 23


def test_paper_goal_api_and_snapshot_carry_the_t_stat(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    for key in ("r_std", "t_stat", "t_trades_needed"):
        assert key in body
    brain = client.get("/api/brain").json()
    for key in ("r_std", "t_stat", "t_trades_needed"):
        assert key in brain["paper_goal"]
