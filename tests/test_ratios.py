"""Risk-adjusted ratios: the pure rules and the API route."""

from __future__ import annotations

import json
import math

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.ratios import MIN_RATIO_SAMPLE, build_ratio_summary


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "ratios.db",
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
        )
    )


def test_empty_history_is_all_null():
    summary = build_ratio_summary([], initial_capital=10000)
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["ready"] is False
    assert summary["sharpe"] is None
    assert summary["sortino"] is None
    assert summary["calmar"] is None
    assert summary["profit_factor"] is None
    assert summary["expectancy"] is None
    assert summary["max_drawdown_pct"] == 0.0


def test_ratios_match_hand_computed_values():
    # +100, -50, +200, -80 on a 1000 capital: returns +0.1, -0.05, +0.2, -0.08.
    rows = [
        {"id": 1, "pnl_net": 100.0, "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": -50.0, "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 3, "pnl_net": 200.0, "closed_ts": "2026-01-03T10:00:00Z"},
        {"id": 4, "pnl_net": -80.0, "closed_ts": "2026-01-04T10:00:00Z"},
    ]
    summary = build_ratio_summary(rows, initial_capital=1000)
    returns = [0.1, -0.05, 0.2, -0.08]
    mean = sum(returns) / 4
    var = sum((r - mean) ** 2 for r in returns) / 3
    std = math.sqrt(var)
    downside = math.sqrt((-0.05 * -0.05 + -0.08 * -0.08) / 2)
    assert summary["measured"] == 4
    assert summary["wins"] == 2 and summary["losses"] == 2
    assert summary["mean_return_pct"] == pytest.approx(mean * 100, abs=1e-4)
    assert summary["std_return_pct"] == pytest.approx(std * 100, abs=1e-4)
    assert summary["downside_pct"] == pytest.approx(downside * 100, abs=1e-4)
    assert summary["sharpe"] == pytest.approx(mean / std, abs=1e-3)
    assert summary["sortino"] == pytest.approx(mean / downside, abs=1e-3)
    assert summary["profit_factor"] == pytest.approx(300 / 130, abs=1e-3)
    assert summary["expectancy"] == pytest.approx(170 / 4, abs=1e-4)
    # Curve: 1000 -> 1100 -> 1050 -> 1250 -> 1170; peak 1250, trough 1170 => 6.4%.
    assert summary["max_drawdown_pct"] == pytest.approx(6.4, abs=1e-3)
    total_return = 170 / 1000
    annualised = (1 + total_return) ** (252 / 4) - 1
    assert summary["calmar"] == pytest.approx(annualised / 0.064, abs=1e-2)
    assert summary["ready"] is False  # only 4 closes, below MIN_RATIO_SAMPLE


def test_ready_flag_and_annualised_calmar_use_trading_days():
    rows = [
        {"id": i, "pnl_net": 10.0 if i % 2 else -5.0, "closed_ts": f"2026-01-{i:02d}T10:00:00Z"}
        for i in range(1, MIN_RATIO_SAMPLE + 1)
    ]
    summary = build_ratio_summary(rows, initial_capital=1000)
    assert summary["ready"] is True
    assert summary["measured"] == MIN_RATIO_SAMPLE
    assert summary["profit_factor"] == pytest.approx(5 * 10 / (5 * 5), abs=1e-3)
    assert summary["calmar"] is not None and summary["calmar"] > 0


def test_unmeasured_and_junk_rows_are_counted_not_invented():
    rows = [
        {"id": 1, "pnl_net": None, "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": "bad", "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 3, "pnl_net": float("nan"), "closed_ts": "2026-01-03T10:00:00Z"},
        {"id": 4, "pnl_net": True, "closed_ts": "2026-01-04T10:00:00Z"},
        {"id": 5, "pnl_net": 25.0, "closed_ts": "2026-01-05T10:00:00Z"},
        "not a row",
    ]
    summary = build_ratio_summary(rows, initial_capital=1000)
    assert summary["trades"] == 6
    assert summary["measured"] == 1
    assert summary["unmeasured"] == 5
    assert summary["expectancy"] == pytest.approx(25.0, abs=1e-4)
    assert summary["sharpe"] is None  # one close has no sample standard deviation
    assert summary["profit_factor"] is None  # no losing close
    assert summary["max_drawdown_pct"] == 0.0


def test_zero_and_negative_capital_fall_back_to_default():
    assert build_ratio_summary([{"id": 1, "pnl_net": 10.0}], initial_capital=0)["initial_capital"] == 10000.0
    assert build_ratio_summary([{"id": 1, "pnl_net": 10.0}], initial_capital=-5)["initial_capital"] == 10000.0
    assert build_ratio_summary([{"id": 1, "pnl_net": 10.0}], initial_capital=None)["initial_capital"] == 10000.0


def test_ratios_endpoint_returns_the_summary(pair):
    client, engine = pair
    empty = client.get("/api/stats/ratios")
    assert empty.status_code == 200
    assert empty.json()["trades"] == 0
    assert empty.json()["ready"] is False
    store = engine.store
    for i, pnl in enumerate([100.0, -50.0, 200.0, -80.0, 60.0], start=1):
        _trade(store, pnl, f"2026-01-0{i}T10:00:00Z")
    payload = client.get("/api/stats/ratios").json()
    capital = float(engine.settings.risk.initial_capital)
    assert payload["trades"] == 5
    assert payload["measured"] == 5
    assert payload["wins"] == 3 and payload["losses"] == 2
    assert payload["initial_capital"] == pytest.approx(capital, abs=0.01)
    # Curve +100, -50, +200, -80, +60: peak 250, trough 170 -> 80 / 1250.
    assert payload["max_drawdown_pct"] == pytest.approx(80 / (capital + 250) * 100, abs=1e-3)
    assert payload["profit_factor"] == pytest.approx(360 / 130, abs=1e-3)
