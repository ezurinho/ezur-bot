"""Monte Carlo bootstrap: the pure rules and the API route."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.monte_carlo import build_monte_carlo


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "monte_carlo.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, pnl: float, closed_ts: str) -> int:
    opened = closed_ts[:10] + "T00:00:00Z"
    return store.insert_trade(
        TradeRecord(
            symbol="BTC",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=100.0 + pnl,
            opened_ts=opened,
            closed_ts=closed_ts,
            pnl_gross=pnl,
            pnl_net=pnl,
            fees=0.0,
            exit_reason="target" if pnl > 0 else "stop",
            mode="paper",
            r_multiple=1.0 if pnl > 0 else -1.0,
        )
    )


def _row(pnl, trade_id=1):
    return {"id": trade_id, "pnl_net": pnl, "closed_ts": "2026-12-10T10:00:00Z"}


ROWS = [_row(2.0, 1), _row(-1.0, 2), _row(3.0, 3), _row(-1.5, 4), _row(1.0, 5)]


def test_empty_history_invents_nothing():
    payload = build_monte_carlo([])
    assert payload["trades"] == 0
    assert payload["runs"] == 0
    assert payload["horizon"] == 0
    assert payload["final_net"] == {
        "p05": None,
        "p25": None,
        "p50": None,
        "p75": None,
        "p95": None,
    }
    assert payload["drawdown_pct"] == {"p50": None, "p95": None, "worst": None}
    assert payload["loss_probability"] is None
    assert payload["ruin_probability"] is None
    assert "not a forecast" in payload["note"]


def test_the_same_seed_gives_the_same_answer_and_another_seed_moves_it():
    first = build_monte_carlo(ROWS, initial_capital=1000.0, runs=200, horizon=40, seed=7)
    again = build_monte_carlo(ROWS, initial_capital=1000.0, runs=200, horizon=40, seed=7)
    other = build_monte_carlo(ROWS, initial_capital=1000.0, runs=200, horizon=40, seed=8)
    assert first == again
    assert first["final_net"] != other["final_net"] or first["drawdown_pct"] != other["drawdown_pct"]
    assert first["runs"] == 200
    assert first["horizon"] == 40
    assert first["trades"] == len(ROWS)


def test_percentiles_are_ordered_and_drawdown_is_non_negative():
    payload = build_monte_carlo(ROWS, initial_capital=1000.0, runs=300, horizon=60, seed=3)
    net = payload["final_net"]
    assert net["p05"] <= net["p25"] <= net["p50"] <= net["p75"] <= net["p95"]
    dd = payload["drawdown_pct"]
    assert 0.0 <= dd["p50"] <= dd["p95"] <= dd["worst"]
    assert 0.0 <= payload["loss_probability"] <= 1.0
    assert 0.0 <= payload["ruin_probability"] <= 1.0
    assert payload["initial_capital"] == 1000.0


def test_a_history_of_wins_never_loses_and_never_ruins():
    wins = [_row(1.0, index) for index in range(1, 8)]
    payload = build_monte_carlo(wins, initial_capital=1000.0, runs=100, horizon=20, seed=1)
    assert payload["final_net"]["p05"] == 20.0
    assert payload["loss_probability"] == 0.0
    assert payload["ruin_probability"] == 0.0
    assert payload["drawdown_pct"]["worst"] == 0.0


def test_a_history_of_losses_ruins_at_the_threshold():
    losses = [_row(-100.0, index) for index in range(1, 8)]
    payload = build_monte_carlo(losses, initial_capital=500.0, runs=100, horizon=10, seed=1)
    assert payload["final_net"]["p50"] == -1000.0
    assert payload["loss_probability"] == 1.0
    # 500 capital, 20% ruin cut leaves 400: the second loss already hits it.
    assert payload["ruin_probability"] == 1.0


def test_without_capital_the_ruin_probability_is_null_not_zero():
    payload = build_monte_carlo(ROWS, initial_capital=None, runs=50, horizon=10, seed=1)
    assert payload["ruin_probability"] is None
    assert payload["loss_probability"] is not None


def test_unmeasured_closes_are_skipped_and_counted():
    rows = [
        _row(1.0, 1),
        _row(None, 2),
        _row(float("nan"), 3),
        _row(True, 4),
        {**_row(2.0, 5), "closed_ts": "2026-12-11T10:00:00Z"},
    ]
    payload = build_monte_carlo(rows, initial_capital=1000.0, runs=50, horizon=5, seed=1)
    assert payload["rows"] == 5
    assert payload["measured"] == 2
    assert payload["unmeasured"] == 3
    assert payload["trades"] == 2
    assert payload["small_sample"] is True


def test_limits_are_bounded():
    eager = build_monte_carlo(ROWS, initial_capital=1000.0, runs=999_999, horizon=999_999, seed=1)
    assert eager["runs"] <= 5000
    assert eager["horizon"] <= 1000
    tiny = build_monte_carlo(ROWS, initial_capital=1000.0, runs=0, horizon=0, seed=1)
    assert tiny["runs"] == 1
    assert tiny["horizon"] == 1


def test_monte_carlo_endpoint_bootstraps_the_stored_history(pair):
    client, engine = pair
    store = engine.store
    empty = client.get("/api/stats/monte-carlo").json()
    assert empty["trades"] == 0
    assert empty["ruin_probability"] is None
    for index, pnl in enumerate((1.5, -1.0, -1.0, 2.0, 0.5, 1.0, -0.5)):
        _trade(store, pnl, f"2026-12-1{index + 1}T10:00:00Z")
    payload = client.get("/api/stats/monte-carlo?runs=100&horizon=20&seed=5").json()
    assert payload["trades"] == 7
    assert payload["runs"] == 100
    assert payload["horizon"] == 20
    assert payload["seed"] == 5
    assert payload["initial_capital"] == float(engine.settings.risk.initial_capital)
    assert payload["final_net"]["p50"] is not None
    assert 0.0 <= payload["ruin_probability"] <= 1.0
    # The same query answers the same numbers twice.
    again = client.get("/api/stats/monte-carlo?runs=100&horizon=20&seed=5").json()
    assert payload == again


def test_monte_carlo_endpoint_validates_the_query(pair):
    client, _ = pair
    assert client.get("/api/stats/monte-carlo?runs=0").status_code == 422
    assert client.get("/api/stats/monte-carlo?ruin_pct=0").status_code == 422
    assert client.get("/api/stats/monte-carlo?seed=-1").status_code == 422
