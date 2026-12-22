"""Risk sizing lab: the pure rules and the API route."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.risk_sizing import (
    MIN_RISK_SAMPLE,
    RISK_LEVELS,
    build_risk_sizing,
)

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def _row(index: int, r_multiple, pnl_net: float | None = None):
    if pnl_net is None:
        pnl_net = 10.0 * r_multiple if isinstance(r_multiple, (int, float)) else 0.0
    return {
        "id": index,
        "symbol": "BTC",
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 100.0,
        "opened_ts": (T0 + timedelta(hours=index)).isoformat(),
        "closed_ts": (T0 + timedelta(hours=index + 1)).isoformat(),
        "pnl_net": pnl_net,
        "r_multiple": r_multiple,
    }


def test_empty_history_has_no_numbers_and_is_not_ready():
    summary = build_risk_sizing([])
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["unmeasured"] == 0
    assert summary["win_rate"] is None
    assert summary["payoff"] is None
    assert summary["expectancy_r"] is None
    assert summary["kelly_pct"] is None
    assert summary["half_kelly_pct"] is None
    assert summary["levels"] == []
    assert summary["ready"] is False
    assert summary["small_sample"] is True
    assert "not a forecast" in summary["note"]


def test_kelly_and_payoff_are_hand_computed():
    rows = [
        _row(1, 2.0),
        _row(2, 2.0),
        _row(3, -1.0),
        _row(4, -1.0),
    ]
    summary = build_risk_sizing(rows, runs=50, horizon=20, seed=7)
    assert summary["measured"] == 4
    assert summary["wins"] == 2
    assert summary["losses"] == 2
    assert summary["flats"] == 0
    assert summary["win_rate"] == pytest.approx(0.5)
    assert summary["loss_rate"] == pytest.approx(0.5)
    assert summary["avg_win_r"] == pytest.approx(2.0)
    assert summary["avg_loss_r"] == pytest.approx(1.0)
    assert summary["payoff"] == pytest.approx(2.0)
    assert summary["expectancy_r"] == pytest.approx(0.5)
    assert summary["kelly_pct"] == pytest.approx(25.0)
    assert summary["half_kelly_pct"] == pytest.approx(12.5)
    assert summary["quarter_kelly_pct"] == pytest.approx(6.25)
    assert summary["ready"] is False


def test_no_edge_gives_zero_kelly():
    rows = [_row(1, 1.0), _row(2, -2.0), _row(3, 1.0), _row(4, -2.0)]
    summary = build_risk_sizing(rows, runs=20, horizon=10, seed=1)
    assert summary["payoff"] == pytest.approx(0.5)
    assert summary["expectancy_r"] == pytest.approx(-0.5)
    assert summary["kelly_pct"] == 0.0
    assert summary["half_kelly_pct"] == 0.0


def test_all_wins_has_no_finite_kelly_but_still_simulates():
    rows = [_row(1, 1.0), _row(2, 2.0), _row(3, 1.5)]
    summary = build_risk_sizing(rows, runs=30, horizon=10, seed=2)
    assert summary["payoff"] is None
    assert summary["kelly_pct"] is None
    assert summary["half_kelly_pct"] is None
    assert len(summary["levels"]) == len(RISK_LEVELS)
    for level in summary["levels"]:
        assert level["ruin_probability"] == 0.0
        assert level["loss_probability"] == 0.0
        assert level["median_final_multiple"] > 1.0


def test_all_losses_gives_zero_kelly_and_full_ruin():
    rows = [_row(index, -1.0) for index in range(1, 6)]
    summary = build_risk_sizing(rows, runs=30, horizon=100, seed=3)
    assert summary["kelly_pct"] == 0.0
    assert summary["payoff"] is None
    assert summary["expectancy_r"] == pytest.approx(-1.0)
    for level in summary["levels"]:
        assert level["ruin_probability"] == 1.0
        assert level["loss_probability"] == 1.0


def test_unmeasured_rows_are_counted_and_skipped():
    rows = [
        _row(1, 2.0),
        _row(2, None, pnl_net=5.0),
        _row(3, 0.0, pnl_net=5.0),
        _row(4, 0.0, pnl_net=0.0),
        "not a trade",
    ]
    summary = build_risk_sizing(rows, runs=10, horizon=5, seed=1)
    assert summary["trades"] == 5
    assert summary["measured"] == 2
    assert summary["unmeasured"] == 3
    assert summary["wins"] == 1
    assert summary["losses"] == 0
    assert summary["flats"] == 1
    assert summary["expectancy_r"] == pytest.approx(1.0)


def test_same_seed_gives_the_same_answer_and_higher_risk_ruins_more():
    rows = []
    for index in range(1, 21):
        rows.append(_row(index, 2.0 if index % 2 else -1.0))
    first = build_risk_sizing(rows, runs=200, horizon=60, seed=11)
    second = build_risk_sizing(rows, runs=200, horizon=60, seed=11)
    assert first == second
    by_risk = {level["risk_pct"]: level for level in first["levels"]}
    assert list(by_risk) == list(RISK_LEVELS)
    assert by_risk[0.25]["ruin_probability"] <= by_risk[1.0]["ruin_probability"]
    assert by_risk[1.0]["ruin_probability"] <= by_risk[5.0]["ruin_probability"]
    assert by_risk[5.0]["ruin_probability"] > 0.0
    assert by_risk[0.25]["ruin_probability"] == 0.0
    assert by_risk[1.0]["expected_growth_pct"] == pytest.approx(0.5)
    assert by_risk[1.0]["median_final_multiple"] > 1.0


def test_ruin_floor_uses_the_requested_percentage():
    rows = [_row(index, -1.0) for index in range(1, 4)]
    shallow = build_risk_sizing(rows, runs=10, horizon=100, ruin_pct=10.0, seed=1)
    deep = build_risk_sizing(rows, runs=10, horizon=100, ruin_pct=90.0, seed=1)
    assert shallow["levels"][0]["ruin_probability"] == 1.0
    assert deep["levels"][0]["ruin_probability"] == 0.0
    assert shallow["ruin_pct"] == 10.0
    assert deep["ruin_pct"] == 90.0


def test_current_risk_and_capital_travel_in_the_payload():
    rows = [_row(index, 1.0) for index in range(1, 4)]
    summary = build_risk_sizing(
        rows,
        initial_capital=25000.0,
        current_risk_pct=0.5,
        runs=10,
        horizon=5,
        seed=1,
    )
    assert summary["initial_capital"] == pytest.approx(25000.0)
    assert summary["current_risk_pct"] == pytest.approx(0.5)
    invalid = build_risk_sizing(rows, initial_capital=-5.0, current_risk_pct=0.0)
    assert invalid["initial_capital"] is None
    assert invalid["current_risk_pct"] is None


def test_sample_floor_marks_the_card_not_ready():
    rows = [_row(index, 1.0) for index in range(1, MIN_RISK_SAMPLE)]
    assert build_risk_sizing(rows, runs=10, horizon=5)["ready"] is False
    rows.append(_row(MIN_RISK_SAMPLE, 1.0))
    assert build_risk_sizing(rows, runs=10, horizon=5)["ready"] is True


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "sizing.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _insert(store, symbol: str, r_multiple: float, index: int = 0) -> int:
    pnl = 10.0 * r_multiple
    opened = T0 + timedelta(hours=index * 2)
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side="long",
            units=10,
            entry_price=100.0,
            exit_price=100.0 + pnl / 10.0,
            opened_ts=opened,
            closed_ts=opened + timedelta(hours=1),
            pnl_gross=pnl,
            fees=0.0,
            pnl_net=pnl,
            r_multiple=r_multiple,
            exit_reason="target" if pnl > 0 else "stop",
        )
    )


def test_api_route_returns_the_risk_sizing_payload(pair):
    client, engine = pair
    symbol = engine.settings.instruments.primary
    store = client.app.state.store
    _insert(store, symbol, 2.0, 0)
    _insert(store, symbol, 2.0, 1)
    _insert(store, symbol, -1.0, 2)
    _insert(store, symbol, -1.0, 3)

    response = client.get("/api/stats/risk-sizing?runs=40&horizon=20&seed=5")

    assert response.status_code == 200
    body = response.json()
    assert body["measured"] == 4
    assert body["kelly_pct"] == pytest.approx(25.0)
    assert body["expectancy_r"] == pytest.approx(0.5)
    assert body["current_risk_pct"] == pytest.approx(1.0)
    assert body["initial_capital"] == pytest.approx(25000.0)
    assert body["runs"] == 40
    assert body["horizon"] == 20
    assert body["seed"] == 5
    assert [level["risk_pct"] for level in body["levels"]] == list(RISK_LEVELS)
    assert body["ready"] is False


def test_api_route_rejects_out_of_range_parameters(pair):
    client, _ = pair
    assert client.get("/api/stats/risk-sizing?runs=0").status_code == 422
    assert client.get("/api/stats/risk-sizing?horizon=0").status_code == 422
    assert client.get("/api/stats/risk-sizing?ruin_pct=0").status_code == 422
    assert client.get("/api/stats/risk-sizing?ruin_pct=101").status_code == 422
    assert client.get("/api/stats/risk-sizing?seed=-1").status_code == 422
