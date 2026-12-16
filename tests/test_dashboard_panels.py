"""Dashboard panels: strategy comparison and simple system alerts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from server.config import load_settings
from server.dashboard_panels import (
    build_system_alerts,
    feed_health_payload,
    strategy_comparison,
)
from server.db import Store
from server.main import create_app

ROOT = Path(__file__).resolve().parent.parent


def _okx_client(tmp_path: Path) -> TestClient:
    config = tmp_path / "config.json"
    payload = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    payload["auto_start"] = False
    config.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    return TestClient(app)


def test_comparison_endpoint_compares_installed_strategies_with_finite_metrics(tmp_path):
    with _okx_client(tmp_path) as client:
        response = client.get("/api/strategies/comparison")
        assert response.status_code == 200
        body = response.json()
    assert body["active"] == "reference"
    assert body["dataset"]["name"] == "BTC_1m.csv"
    assert body["dataset"]["label"].endswith("data/BTC_1m.csv")
    assert "not a live result" in body["dataset"]["note"]
    assert body["rows"], "at least one strategy must be compared"
    ids = {row["strategy_id"] for row in body["rows"]}
    assert {"reference", "donchian", "fade"}.issubset(ids)
    for row in body["rows"]:
        assert not row.get("error"), row
        assert isinstance(row["trades"], int)
        assert isinstance(row["gates"]["verdict"], str)
        assert isinstance(row["gates"]["failed"], list)
        assert isinstance(row["equity"], list)
        for value in row["metrics"].values():
            assert value is None or isinstance(value, (int, float))
    # Rows with trades come before rows without trades.
    traded = [row["trades"] > 0 for row in body["rows"]]
    assert traded == sorted(traded, reverse=True)


def test_comparison_marks_the_active_strategy_and_orders_by_expectancy(tmp_path):
    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    body = strategy_comparison(settings, root=ROOT, use_cache=False)
    active = [row for row in body["rows"] if row["active"]]
    assert len(active) == 1 and active[0]["strategy_id"] == "reference"
    traded = [row for row in body["rows"] if row["trades"] > 0]
    expectations = [
        (row["metrics"].get("expectancy_r") if row["metrics"] else None) or 0.0
        for row in traded
    ]
    assert expectations == sorted(expectations, reverse=True)
    assert [row["trades"] > 0 for row in body["rows"]] == sorted(
        [row["trades"] > 0 for row in body["rows"]], reverse=True
    )


def test_comparison_rejects_unknown_strategy(tmp_path):
    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    try:
        strategy_comparison(settings, root=ROOT, strategies=["nope"], use_cache=False)
    except ValueError as error:
        assert "unknown strategies" in str(error)
    else:  # pragma: no cover
        raise AssertionError("unknown strategy must raise")


def test_alerts_endpoint_is_quiet_when_engine_is_stopped(tmp_path):
    with _okx_client(tmp_path) as client:
        response = client.get("/api/dashboard/alerts")
        assert response.status_code == 200
        body = response.json()
    assert body["status"] == "ok"
    assert body["summary"] == "all systems normal"
    assert body["alerts"] == []
    assert body["checks"]["engine_status"] == "stopped"


def test_old_feed_record_becomes_a_stale_alert(tmp_path):
    health = tmp_path / "health.json"
    old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    health.write_text(
        json.dumps(
            {
                "mode": "paper",
                "status": "ok",
                "polls": 5,
                "updated_at": old,
                "last_bar": old,
                "consecutive_errors": 0,
            }
        ),
        encoding="utf-8",
    )
    payload = feed_health_payload(health)
    assert payload is not None and payload["status"] == "stale"
    store = Store(tmp_path / "terminal.db")
    try:
        body = build_system_alerts(
            SimpleNamespace(state=SimpleNamespace(status="paused"), mode="paper"),
            store,
            health_path=health,
        )
    finally:
        store.close()
    ids = [alert["id"] for alert in body["alerts"]]
    assert "feed_record_stale" in ids
    assert body["status"] == "attention"
    assert body["alerts"][0]["severity"] == "warning"


def test_drawdown_and_recent_errors_are_reported(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        now = datetime.now(timezone.utc)
        store.append_equity(100000.0, now - timedelta(hours=2))
        store.append_equity(90000.0, now - timedelta(hours=1))
        store.insert_event("error", "execution", "broker rejected order", ts=now)
        body = build_system_alerts(
            SimpleNamespace(state=SimpleNamespace(status="paused"), mode="paper"),
            store,
        )
    finally:
        store.close()
    by_id = {alert["id"]: alert for alert in body["alerts"]}
    assert by_id["drawdown"]["severity"] == "critical"
    assert "10.00%" in by_id["drawdown"]["detail"]
    assert by_id["recent_errors"]["value"] == 1
    assert "broker rejected order" in by_id["recent_errors"]["detail"]
    assert body["status"] == "critical"


def test_old_errors_do_not_raise_an_alert(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        old = datetime.now(timezone.utc) - timedelta(hours=3)
        store.insert_event("error", "execution", "old failure", ts=old)
        body = build_system_alerts(
            SimpleNamespace(state=SimpleNamespace(status="paused"), mode="paper"),
            store,
        )
    finally:
        store.close()
    assert body["alerts"] == []
    assert body["checks"]["recent_errors"] == 0


def test_running_engine_with_stale_feed_and_heartbeat_is_critical(tmp_path):
    now = datetime.now(timezone.utc)
    old = now - timedelta(hours=2)
    store = Store(tmp_path / "terminal.db")
    try:
        store.kv_set("heartbeat", old.isoformat())
        engine = SimpleNamespace(
            state=SimpleNamespace(status="running", last_bar_ts=old),
            mode="paper",
            _first_live_bar_ts=old,
            _run_started_at=old,
            startup_block=None,
        )
        body = build_system_alerts(engine, store)
    finally:
        store.close()
    ids = {alert["id"] for alert in body["alerts"]}
    assert {"heartbeat_stale", "feed_stale"}.issubset(ids)
    assert body["status"] == "critical"


def test_engine_error_and_notifier_failures_are_reported(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        notifier = SimpleNamespace(snapshot=lambda: {"failed": 2, "dropped": 1})
        engine = SimpleNamespace(
            state=SimpleNamespace(status="error", last_error="feed crashed"),
            mode="paper",
        )
        body = build_system_alerts(engine, store, notifier=notifier)
    finally:
        store.close()
    by_id = {alert["id"]: alert for alert in body["alerts"]}
    assert by_id["engine_error"]["severity"] == "critical"
    assert "feed crashed" in by_id["engine_error"]["detail"]
    assert by_id["alert_delivery"]["value"] == 3


def test_alerts_endpoint_keeps_the_origin_guard(tmp_path):
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    with TestClient(app) as client:
        response = client.get("/api/dashboard/alerts", headers={"Host": "evil.example"})
    assert response.status_code == 403
