"""Cost stress: the pure rules and the API route."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.cost_stress import MIN_COST_SAMPLE, build_cost_stress
from server.main import create_app
from server.models import TradeRecord

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def _row(**overrides):
    payload = {
        "id": 1,
        "symbol": "BTC",
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 110.0,
        "opened_ts": T0.isoformat(),
        "closed_ts": (T0 + timedelta(hours=1)).isoformat(),
        "pnl_net": 30.0,
        "fees": 10.0,
    }
    payload.update(overrides)
    return payload


def test_empty_history_has_no_numbers_and_is_not_ready():
    summary = build_cost_stress([])
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["net_total"] == 0.0
    assert summary["fees_total"] == 0.0
    assert summary["break_even_fee_multiple"] is None
    assert summary["profitable_before_fees"] is False
    assert summary["ready"] is False
    assert all(row["net"] == 0.0 and row["profit_factor"] is None for row in summary["scenarios"])
    assert summary["slippage_scenarios"][0]["extra_cost"] == 0.0


def test_fee_scenarios_and_break_even_are_hand_computed():
    rows = [
        _row(id=1, pnl_net=30.0, fees=10.0, entry_price=100.0, exit_price=110.0),
        _row(id=2, pnl_net=-10.0, fees=5.0, entry_price=100.0, exit_price=95.0),
        _row(id=3, pnl_net=20.0, fees=0.0, entry_price=100.0, exit_price=105.0),
    ]
    summary = build_cost_stress(rows, initial_capital=1000.0, multipliers={"BTC": 1.0})
    assert summary["measured"] == 3
    assert summary["net_total"] == pytest.approx(40.0)
    assert summary["fees_total"] == pytest.approx(15.0)
    assert summary["net_before_fees"] == pytest.approx(55.0)
    assert summary["fees_per_trade"] == pytest.approx(5.0)
    assert summary["fees_share_of_gross_pct"] == pytest.approx(27.3)
    assert summary["break_even_fee_multiple"] == pytest.approx(3.67)
    assert summary["profitable_before_fees"] is True
    assert summary["net_total_pct"] == pytest.approx(4.0)

    by_multiple = {row["multiple"]: row for row in summary["scenarios"]}
    assert set(by_multiple) == {1.0, 1.5, 2.0, 3.0}
    assert by_multiple[1.0]["net"] == pytest.approx(40.0)
    assert by_multiple[1.0]["delta"] == pytest.approx(0.0)
    assert by_multiple[1.0]["profit_factor"] == pytest.approx(5.0)
    assert by_multiple[1.5]["net"] == pytest.approx(32.5)
    assert by_multiple[1.5]["delta"] == pytest.approx(-7.5)
    assert by_multiple[1.5]["profit_factor"] == pytest.approx(3.6)
    assert by_multiple[2.0]["net"] == pytest.approx(25.0)
    assert by_multiple[2.0]["delta"] == pytest.approx(-15.0)
    assert by_multiple[2.0]["profit_factor"] == pytest.approx(2.67)
    assert by_multiple[2.0]["net_pct"] == pytest.approx(2.5)
    assert by_multiple[3.0]["net"] == pytest.approx(10.0)
    assert by_multiple[3.0]["profit_factor"] == pytest.approx(1.5)
    for row in summary["scenarios"]:
        assert row["wins"] == 2 and row["losses"] == 1


def test_slippage_scenarios_charge_entry_and_exit_notional():
    rows = [
        _row(id=1, pnl_net=30.0, fees=10.0, entry_price=100.0, exit_price=110.0),
        _row(id=2, pnl_net=-10.0, fees=5.0, entry_price=100.0, exit_price=95.0),
        _row(id=3, pnl_net=20.0, fees=0.0, entry_price=100.0, exit_price=105.0),
    ]
    summary = build_cost_stress(rows, initial_capital=1000.0, multipliers={"BTC": 1.0})
    by_bps = {row["bps_per_side"]: row for row in summary["slippage_scenarios"]}
    assert set(by_bps) == {1.0, 5.0, 10.0}
    assert by_bps[1.0]["extra_cost"] == pytest.approx(0.61)
    assert by_bps[1.0]["net"] == pytest.approx(39.39)
    assert by_bps[1.0]["delta"] == pytest.approx(-0.61)
    assert by_bps[1.0]["profit_factor"] == pytest.approx(4.86)
    assert by_bps[5.0]["extra_cost"] == pytest.approx(3.05)
    assert by_bps[5.0]["net"] == pytest.approx(36.95)
    assert by_bps[10.0]["extra_cost"] == pytest.approx(6.10)
    assert by_bps[10.0]["net"] == pytest.approx(33.90)
    assert by_bps[10.0]["profit_factor"] == pytest.approx(3.84)
    assert summary["slippage_skipped"] == 0


def test_zero_fees_leave_scenarios_flat_and_break_even_empty():
    rows = [_row(id=1, pnl_net=25.0, fees=0.0), _row(id=2, pnl_net=-5.0, fees=0.0)]
    summary = build_cost_stress(rows)
    assert summary["fees_total"] == 0.0
    assert summary["break_even_fee_multiple"] is None
    assert summary["fees_share_of_gross_pct"] is None
    assert summary["profitable_before_fees"] is True
    for row in summary["scenarios"]:
        assert row["net"] == pytest.approx(20.0)
        assert row["delta"] == pytest.approx(0.0)


def test_losing_before_fees_has_no_break_even_multiple():
    rows = [_row(id=1, pnl_net=-20.0, fees=5.0), _row(id=2, pnl_net=-10.0, fees=5.0)]
    summary = build_cost_stress(rows)
    assert summary["net_before_fees"] == pytest.approx(-20.0)
    assert summary["profitable_before_fees"] is False
    assert summary["break_even_fee_multiple"] is None
    assert summary["fees_share_of_gross_pct"] is None
    assert summary["scenarios"][0]["profit_factor"] == 0.0


def test_no_losses_has_no_profit_factor_and_counts_wins():
    rows = [_row(id=1, pnl_net=30.0, fees=10.0), _row(id=2, pnl_net=20.0, fees=5.0)]
    summary = build_cost_stress(rows)
    for row in summary["scenarios"]:
        assert row["profit_factor"] is None
        assert row["wins"] == 2 and row["losses"] == 0


def test_unmeasured_rows_are_counted_and_skipped():
    rows = [
        _row(id=1, pnl_net=30.0, fees=10.0),
        _row(id=2, pnl_net=None, fees=5.0),
        _row(id=3, pnl_net=10.0, fees=None),
        _row(id=4, pnl_net=10.0, fees=-1.0),
        "not a trade",
    ]
    summary = build_cost_stress(rows)
    assert summary["trades"] == 5
    assert summary["measured"] == 1
    assert summary["unmeasured"] == 4
    assert summary["net_total"] == pytest.approx(30.0)
    assert summary["fees_total"] == pytest.approx(10.0)


def test_slippage_skips_closes_without_valid_prices():
    rows = [
        _row(id=1, pnl_net=30.0, fees=10.0, units=10, entry_price=100.0, exit_price=110.0),
        _row(id=2, pnl_net=-10.0, fees=5.0, units=0, entry_price=100.0, exit_price=95.0),
    ]
    summary = build_cost_stress(rows, multipliers={"BTC": 1.0})
    assert summary["slippage_skipped"] == 1
    row = summary["slippage_scenarios"][0]
    assert row["skipped"] == 1
    assert row["extra_cost"] == pytest.approx(2100 * 1 / 10_000)
    assert row["net"] == pytest.approx(20.0 - 0.21)
    assert row["measured"] == 2


def test_slippage_derives_the_contract_value_from_gross_pnl():
    rows = [
        _row(
            id=1,
            units=300,
            entry_price=45000.0,
            exit_price=45300.0,
            pnl_gross=90.0,
            pnl_net=85.0,
            fees=5.0,
        )
    ]
    summary = build_cost_stress(rows)
    assert summary["slippage_skipped"] == 0
    row = summary["slippage_scenarios"][0]
    notional = 0.3 * (45000.0 + 45300.0)
    assert row["extra_cost"] == pytest.approx(round(notional * 1 / 10_000, 2))
    assert row["net"] == pytest.approx(85.0 - notional * 1 / 10_000, abs=0.01)


def test_slippage_skips_when_the_contract_value_is_unknown():
    rows = [_row(id=1, pnl_net=30.0, fees=10.0)]
    summary = build_cost_stress(rows)
    assert summary["slippage_skipped"] == 1
    row = summary["slippage_scenarios"][0]
    assert row["skipped"] == 1
    assert row["extra_cost"] == 0.0
    assert row["net"] == pytest.approx(30.0)


def test_sample_floor_marks_the_card_not_ready():
    rows = [_row(id=index, pnl_net=1.0, fees=0.5) for index in range(MIN_COST_SAMPLE - 1)]
    assert build_cost_stress(rows)["ready"] is False
    rows.append(_row(id=99, pnl_net=1.0, fees=0.5))
    assert build_cost_stress(rows)["ready"] is True


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "costs.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _insert(store, symbol: str, pnl: float, fees: float) -> int:
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side="long",
            units=10,
            entry_price=100.0,
            exit_price=100.0 + pnl / 10.0,
            opened_ts=T0,
            closed_ts=T0 + timedelta(hours=1),
            pnl_gross=pnl + fees,
            fees=fees,
            pnl_net=pnl,
            r_multiple=0.5,
            exit_reason="target" if pnl > 0 else "stop",
        )
    )


def test_api_route_returns_the_cost_stress_payload(pair):
    client, engine = pair
    symbol = engine.settings.instruments.primary
    store = client.app.state.store
    _insert(store, symbol, 30.0, 10.0)
    _insert(store, symbol, -10.0, 5.0)

    response = client.get("/api/stats/cost-stress")

    assert response.status_code == 200
    body = response.json()
    assert body["measured"] == 2
    assert body["net_total"] == pytest.approx(20.0)
    assert body["fees_total"] == pytest.approx(15.0)
    assert body["initial_capital"] == pytest.approx(25000.0)
    assert body["scenarios"][0]["multiple"] == 1.0
    assert body["scenarios"][0]["net"] == pytest.approx(20.0)
    assert body["slippage_scenarios"][0]["bps_per_side"] == 1.0
    assert body["slippage_skipped"] == 0
    assert body["ready"] is False
