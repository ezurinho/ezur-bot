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


SIZED = [
    {"id": 1, "pnl_net": 10.0, "units": 13, "closed_ts": "2026-12-10T10:00:00Z"},
    {"id": 2, "pnl_net": 4.0, "units": 3, "closed_ts": "2026-12-11T10:00:00Z"},
    {"id": 3, "pnl_net": 20.0, "units": 10, "closed_ts": "2026-12-12T10:00:00Z"},
]


def test_lot_size_one_keeps_the_rounded_path_equal_to_the_unrounded():
    payload = build_monte_carlo(SIZED, initial_capital=1000.0, runs=100, horizon=6, seed=2)
    lot = payload["lot_rounding"]
    assert lot["lot_size"] == 1
    assert lot["active"] is False
    assert lot["rounded_trades"] == 0
    assert lot["skipped_trades"] == 0
    assert lot["unscalable_trades"] == 0
    assert lot["mean_final_rounded"] == lot["mean_final_unrounded"]
    assert lot["mean_final_delta"] == 0.0
    assert lot["final_net_rounded"] == payload["final_net"]
    assert lot["drawdown_pct_rounded"] == payload["drawdown_pct"]
    assert lot["loss_probability_rounded"] == payload["loss_probability"]
    assert lot["ruin_probability_rounded"] == payload["ruin_probability"]
    assert payload["block"] == 1
    assert payload["method"] == "bootstrap"


def test_a_coarser_lot_floors_the_size_and_skips_what_does_not_fit():
    payload = build_monte_carlo(
        SIZED, initial_capital=1000.0, runs=60, horizon=6, seed=2, lot_size=5
    )
    lot = payload["lot_rounding"]
    assert lot["lot_size"] == 5
    assert lot["active"] is True
    # units 13 -> 10 (floored), units 3 -> 0 (skipped), units 10 already whole.
    assert lot["rounded_trades"] == 1
    assert lot["skipped_trades"] == 1
    assert lot["unscalable_trades"] == 0
    # one of the three closes is skipped: about a third of the draws pay nothing.
    assert 20.0 < lot["skipped_draw_pct"] < 45.0
    assert lot["mean_final_rounded"] < lot["mean_final_unrounded"]
    assert lot["mean_final_delta"] < 0
    assert lot["final_net_rounded"]["p50"] < payload["final_net"]["p50"]
    # The rounded report is a matched rehearsal: same seed, same draws.
    assert build_monte_carlo(
        SIZED, initial_capital=1000.0, runs=60, horizon=6, seed=2, lot_size=5
    ) == payload


def test_a_lot_that_skips_every_trade_leaves_a_flat_rounded_path():
    rows = [
        {"id": index, "pnl_net": 5.0, "units": 1, "closed_ts": f"2026-12-1{index}T10:00:00Z"}
        for index in range(1, 5)
    ]
    payload = build_monte_carlo(
        rows, initial_capital=1000.0, runs=40, horizon=5, seed=3, lot_size=10
    )
    lot = payload["lot_rounding"]
    assert lot["skipped_trades"] == 4
    assert lot["rounded_trades"] == 0
    assert lot["skipped_draw_pct"] == 100.0
    assert lot["mean_final_rounded"] == 0.0
    assert lot["final_net_rounded"] == {"p05": 0.0, "p25": 0.0, "p50": 0.0, "p75": 0.0, "p95": 0.0}
    assert lot["drawdown_pct_rounded"] == {"p50": 0.0, "p95": 0.0, "worst": 0.0}
    assert lot["loss_probability_rounded"] == 0.0
    assert lot["ruin_probability_rounded"] == 0.0
    # The unrounded path still pays the recorded results.
    assert payload["final_net"]["p50"] == 25.0


def test_rows_without_a_usable_size_keep_the_recorded_result():
    rows = [
        {"id": 1, "pnl_net": 5.0, "closed_ts": "2026-12-10T10:00:00Z"},
        {"id": 2, "pnl_net": 7.0, "units": 0, "closed_ts": "2026-12-11T10:00:00Z"},
        {"id": 3, "pnl_net": -2.0, "units": 13, "closed_ts": "2026-12-12T10:00:00Z"},
        {"id": 4, "pnl_net": 1.0, "units": True, "closed_ts": "2026-12-13T10:00:00Z"},
    ]
    payload = build_monte_carlo(rows, runs=20, horizon=3, seed=1, lot_size=5)
    lot = payload["lot_rounding"]
    assert lot["unscalable_trades"] == 3
    assert lot["rounded_trades"] == 1
    assert lot["skipped_trades"] == 0


CLUSTERED = [
    {"id": index, "pnl_net": pnl, "units": 1, "closed_ts": f"2026-12-{index:02d}T10:00:00Z"}
    for index, pnl in enumerate([-3.0] * 10 + [3.0] * 10, start=1)
]


def test_block_one_is_the_plain_bootstrap_and_above_one_keeps_runs():
    shuffle = build_monte_carlo(CLUSTERED, initial_capital=100.0, runs=300, horizon=20, seed=4)
    blocked = build_monte_carlo(
        CLUSTERED, initial_capital=100.0, runs=300, horizon=20, seed=4, block=10
    )
    assert shuffle["method"] == "bootstrap"
    assert shuffle["block"] == 1
    assert blocked["method"] == "stationary-block-bootstrap"
    assert blocked["block"] == 10
    assert blocked["final_net"] != shuffle["final_net"]
    # Replayed in runs, the ten losses arrive together: the tail drawdown is deeper.
    assert blocked["drawdown_pct"]["p95"] > shuffle["drawdown_pct"]["p95"]
    # Same seed, same answer.
    again = build_monte_carlo(
        CLUSTERED, initial_capital=100.0, runs=300, horizon=20, seed=4, block=10
    )
    assert again == blocked


def test_the_block_draw_ignores_the_order_the_store_returned():
    oldest_first = [
        {"id": index, "pnl_net": pnl, "units": 4, "closed_ts": ts}
        for index, (pnl, ts) in enumerate(
            [
                (2.0, "2026-12-10T10:00:00Z"),
                (-1.0, "2026-12-11T10:00:00Z"),
                (3.0, "2026-12-12T10:00:00Z"),
                (-2.0, "2026-12-13T10:00:00Z"),
                (1.5, "2026-12-14T10:00:00Z"),
                (0.5, "2026-12-15T10:00:00Z"),
            ],
            start=1,
        )
    ]
    newest_first = list(reversed(oldest_first))
    first = build_monte_carlo(
        oldest_first, initial_capital=1000.0, runs=80, horizon=8, seed=6, block=3, lot_size=2
    )
    second = build_monte_carlo(
        newest_first, initial_capital=1000.0, runs=80, horizon=8, seed=6, block=3, lot_size=2
    )
    assert first == second


def test_block_length_is_bounded():
    payload = build_monte_carlo(CLUSTERED, initial_capital=100.0, runs=5, horizon=4, seed=1, block=999)
    assert payload["block"] == 100
    assert build_monte_carlo(
        CLUSTERED, initial_capital=100.0, runs=5, horizon=4, seed=1, lot_size=999_999_999
    )["lot_rounding"]["lot_size"] == 1_000_000


def test_monte_carlo_endpoint_accepts_the_lot_and_block_options(pair):
    client, engine = pair
    store = engine.store
    for index, pnl in enumerate((1.5, -1.0, 2.0, 0.5, 1.0, -0.5)):
        _trade(store, pnl, f"2026-12-1{index + 1}T10:00:00Z")
    instrument = engine.settings.instruments.by_symbol(engine.settings.instruments.primary)
    default = client.get("/api/stats/monte-carlo?runs=50&horizon=10&seed=2").json()
    assert default["lot_rounding"]["lot_size"] == int(instrument.lot_size)
    assert default["lot_rounding"]["active"] is False
    assert default["block"] == 1
    assert default["method"] == "bootstrap"
    blocked = client.get(
        "/api/stats/monte-carlo?runs=50&horizon=10&seed=2&block=5&lot_size=2"
    ).json()
    assert blocked["block"] == 5
    assert blocked["method"] == "stationary-block-bootstrap"
    lot = blocked["lot_rounding"]
    assert lot["lot_size"] == 2
    assert lot["active"] is True
    # The fixture trades one unit each: a lot of two skips every draw.
    assert lot["skipped_trades"] == 6
    assert lot["skipped_draw_pct"] == 100.0
    assert lot["mean_final_rounded"] == 0.0
    assert blocked["final_net"]["p50"] != 0.0
    assert client.get("/api/stats/monte-carlo?lot_size=0").status_code == 422
    assert client.get("/api/stats/monte-carlo?lot_size=1000001").status_code == 422
    assert client.get("/api/stats/monte-carlo?block=0").status_code == 422
    assert client.get("/api/stats/monte-carlo?block=101").status_code == 422
