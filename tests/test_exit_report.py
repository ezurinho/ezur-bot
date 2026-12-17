"""Exit breakdown: the pure rules and the API route."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.exit_report import MIN_EXIT_SAMPLE, build_exit_summary
from server.config import Settings
from server.main import create_app
from server.models import TradeRecord


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "exits.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, pnl: float, closed_ts: str, reason: str = "", r: float | None = None) -> int:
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
            r_multiple=r if r is not None else 0.0,
            exit_reason=reason or ("target" if pnl > 0 else "stop"),
            mode="paper",
        )
    )


def test_empty_history_is_zero_and_not_ready():
    summary = build_exit_summary([])
    assert summary["trades"] == 0
    assert summary["measured"] == 0 and summary["unmeasured"] == 0
    assert summary["reasons"] == []
    assert summary["best"] is None and summary["worst"] is None
    assert summary["ready"] is False
    assert summary["all"]["trades"] == 0
    assert summary["all"]["net_pnl"] is None
    assert summary["all"]["win_rate"] is None
    assert summary["all"]["profit_factor"] is None


def test_bucket_figures_are_hand_computed():
    rows = [
        {"id": 1, "pnl_net": 30.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 2, "pnl_net": 10.0, "r_multiple": 0.5, "exit_reason": "target"},
        {"id": 3, "pnl_net": -20.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 4, "pnl_net": -10.0, "r_multiple": -0.5, "exit_reason": "stop"},
    ]
    summary = build_exit_summary(rows)
    by = {row["reason"]: row for row in summary["reasons"]}
    assert [row["reason"] for row in summary["reasons"]] == ["stop", "target"]
    target = by["target"]
    assert target["trades"] == 2 and target["wins"] == 2 and target["losses"] == 0
    assert target["win_rate"] == 100.0
    assert target["net_pnl"] == 40.0
    assert target["gross_profit"] == 40.0 and target["gross_loss"] == 0.0
    assert target["profit_factor"] is None
    assert target["avg_pnl"] == 20.0
    assert target["avg_r"] == 0.75
    stop = by["stop"]
    assert stop["trades"] == 2 and stop["wins"] == 0 and stop["losses"] == 2
    assert stop["win_rate"] == 0.0
    assert stop["net_pnl"] == -30.0
    assert stop["profit_factor"] == 0.0
    assert stop["avg_r"] == -0.75
    assert summary["best"] == "target" and summary["worst"] == "stop"
    overall = summary["all"]
    assert overall["trades"] == 4 and overall["wins"] == 2 and overall["losses"] == 2
    assert overall["win_rate"] == 50.0
    assert overall["net_pnl"] == 10.0
    assert overall["profit_factor"] == pytest.approx(40 / 30, abs=0.01)
    assert summary["ready"] is False


def test_empty_reason_is_unlabelled_and_unmeasured_is_counted_not_guessed():
    rows = [
        {"id": 1, "pnl_net": 5.0, "exit_reason": "", "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": None, "exit_reason": "manual", "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 3, "pnl_net": "junk", "exit_reason": "manual", "closed_ts": "2026-01-03T10:00:00Z"},
        {"id": 4, "pnl_net": -1.0, "exit_reason": "  STOP ", "closed_ts": "2026-01-04T10:00:00Z"},
        "not a row",
    ]
    summary = build_exit_summary(rows)
    by = {row["reason"]: row for row in summary["reasons"]}
    assert "unlabelled" in by and by["unlabelled"]["trades"] == 1
    assert by["manual"]["trades"] == 0 and by["manual"]["unmeasured"] == 2
    assert by["manual"]["win_rate"] is None and by["manual"]["net_pnl"] is None
    assert by["stop"]["trades"] == 1 and by["stop"]["net_pnl"] == -1.0
    assert summary["unmeasured"] == 3
    assert summary["measured"] == 2
    assert summary["trades"] == 5
    assert summary["best"] == "unlabelled" and summary["worst"] == "stop"


def test_order_does_not_change_the_answer():
    rows = [
        {"id": 3, "pnl_net": -5.0, "exit_reason": "stop", "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 1, "pnl_net": 30.0, "exit_reason": "target", "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": 10.0, "exit_reason": "target", "closed_ts": "2026-01-01T10:00:00Z"},
    ]
    assert build_exit_summary(rows) == build_exit_summary(list(reversed(rows)))


def test_ready_needs_the_minimum_sample():
    small = [
        {"id": i, "pnl_net": 5.0 if i % 2 else -2.0, "exit_reason": "stop" if i % 2 else "target",
         "closed_ts": f"2026-03-{i:02d}T10:00:00Z"}
        for i in range(1, MIN_EXIT_SAMPLE)
    ]
    assert build_exit_summary(small)["ready"] is False
    ready = small + [
        {"id": MIN_EXIT_SAMPLE, "pnl_net": 3.0, "exit_reason": "manual",
         "closed_ts": f"2026-03-{MIN_EXIT_SAMPLE:02d}T10:00:00Z"}
    ]
    assert build_exit_summary(ready)["ready"] is True


def test_exits_endpoint_returns_the_summary(pair):
    client, engine = pair
    empty = client.get("/api/stats/exits")
    assert empty.status_code == 200
    assert empty.json()["trades"] == 0
    assert empty.json()["ready"] is False
    store = engine.store
    _trade(store, 100.0, "2026-01-01T10:00:00Z", "target")
    _trade(store, -50.0, "2026-01-02T10:00:00Z", "stop")
    _trade(store, -20.0, "2026-01-03T10:00:00Z", "stop")
    _trade(store, 40.0, "2026-01-04T10:00:00Z", "manual")
    payload = client.get("/api/stats/exits").json()
    assert payload["trades"] == 4
    assert payload["measured"] == 4
    by = {row["reason"]: row for row in payload["reasons"]}
    assert by["stop"]["trades"] == 2 and by["stop"]["net_pnl"] == -70.0
    assert by["target"]["net_pnl"] == 100.0
    assert by["manual"]["net_pnl"] == 40.0
    assert payload["best"] == "target" and payload["worst"] == "stop"
    assert payload["all"]["net_pnl"] == 70.0
