"""Round 0.2.89: profit dependence on the paper test (without the best trades)."""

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


def _rows(values: list[float]) -> list[dict]:
    return [
        _row(pnl, closed=START + timedelta(hours=index + 1))
        for index, pnl in enumerate(values)
    ]


def test_paper_goal_profit_dependence_removes_the_best_trades() -> None:
    goal = paper_goal(_rows([100.0, 50.0, 20.0, -10.0, -20.0, -30.0]), now=START + timedelta(hours=12))
    assert goal["trades"] == 6
    assert goal["net"] == 110.0
    assert goal["profit_factor"] == 2.8333
    assert goal["pf_without_best"] == 1.1667
    assert goal["net_without_best"] == 10.0
    assert goal["pf_without_top3"] == 0.0
    assert goal["net_without_top3"] == -60.0
    curve = goal["cumulative_pf"]
    assert [point["trade"] for point in curve] == [1, 2, 3, 4, 5, 6]
    assert [point["pf"] for point in curve] == [None, None, None, 17.0, 5.6667, 2.8333]


def test_paper_goal_profit_dependence_one_trade_carries_the_test() -> None:
    goal = paper_goal(_rows([100.0, -10.0, -10.0, -10.0, -10.0]), now=START + timedelta(hours=12))
    assert goal["profit_factor"] == 2.5
    assert goal["pf_without_best"] == 0.0
    assert goal["net_without_best"] == -40.0
    assert goal["pf_without_top3"] == 0.0
    assert goal["net_without_top3"] == -20.0
    assert [point["pf"] for point in goal["cumulative_pf"]] == [None, 10.0, 5.0, 3.3333, 2.5]


def test_paper_goal_profit_dependence_is_null_without_losses_or_trades() -> None:
    empty = paper_goal([], now=START + timedelta(hours=12))
    assert empty["pf_without_best"] is None
    assert empty["pf_without_top3"] is None
    assert empty["net_without_best"] == 0.0
    assert empty["net_without_top3"] == 0.0
    assert empty["cumulative_pf"] == []

    one = paper_goal(_rows([10.0]), now=START + timedelta(hours=12))
    assert one["pf_without_best"] is None
    assert one["net_without_best"] == 0.0
    assert one["pf_without_top3"] is None
    assert one["net_without_top3"] == 0.0
    assert one["cumulative_pf"] == [{"trade": 1, "pf": None}]

    wins = paper_goal(_rows([10.0, 20.0]), now=START + timedelta(hours=12))
    assert wins["profit_factor"] is None
    assert wins["pf_without_best"] is None
    assert wins["net_without_best"] == 10.0
    assert wins["pf_without_top3"] is None
    assert wins["net_without_top3"] == 0.0
    assert [point["pf"] for point in wins["cumulative_pf"]] == [None, None]

    two = paper_goal(_rows([10.0, -5.0]), now=START + timedelta(hours=12))
    assert two["profit_factor"] == 2.0
    assert two["pf_without_best"] == 0.0
    assert two["net_without_best"] == -5.0
    assert two["pf_without_top3"] is None
    assert two["net_without_top3"] == 0.0
    assert [point["pf"] for point in two["cumulative_pf"]] == [None, 2.0]


def test_paper_goal_profit_dependence_skips_live_and_old_trades() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(100.0, closed=START + timedelta(hours=2), mode="live"),
        _row(20.0, closed=START - timedelta(hours=1)),
        _row(-5.0, closed=START + timedelta(hours=3)),
    ]
    goal = paper_goal(rows, now=START + timedelta(hours=12))
    assert goal["trades"] == 2
    assert goal["net"] == 5.0
    assert goal["profit_factor"] == 2.0
    assert goal["pf_without_best"] == 0.0
    assert goal["net_without_best"] == -5.0
    assert len(goal["cumulative_pf"]) == 2


def test_paper_goal_api_and_snapshot_carry_profit_dependence(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    for key in (
        "pf_without_best",
        "pf_without_top3",
        "net_without_best",
        "net_without_top3",
        "cumulative_pf",
    ):
        assert key in body
    brain = client.get("/api/brain").json()
    for key in (
        "pf_without_best",
        "pf_without_top3",
        "net_without_best",
        "net_without_top3",
        "cumulative_pf",
    ):
        assert key in brain["paper_goal"]
