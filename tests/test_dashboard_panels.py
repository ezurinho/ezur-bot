"""Dashboard panels: strategy comparison and simple system alerts."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from server.config import load_settings
from server.dashboard_panels import (
    acknowledge_alerts,
    build_system_alerts,
    feed_health_payload,
    load_alert_history,
    record_alert_history,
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
    # Since 0.2.61 the shipped profile runs the 4h channel trend preset.
    assert body["active"] == "channel_trend"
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
    assert len(active) == 1 and active[0]["strategy_id"] == "channel_trend"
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


def _alert_payload(*alerts):
    return {
        "status": "attention" if alerts else "ok",
        "summary": "test",
        "checked_at": "2026-12-16T10:00:00+00:00",
        "alerts": [dict(alert) for alert in alerts],
        "checks": {},
    }


def test_alert_history_keeps_one_entry_while_active_and_preserves_ack(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        first = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        second = first + timedelta(seconds=20)
        third = first + timedelta(seconds=40)
        payload = _alert_payload(
            {"id": "drawdown", "severity": "warning", "title": "drawdown above limit", "detail": "6.2%"}
        )
        record_alert_history(store, payload, now=first)
        record_alert_history(store, payload, now=second)
        history = load_alert_history(store)
        assert len(history) == 1
        entry = history[0]
        assert entry["id"] == "drawdown"
        assert entry["first_seen"] == first.isoformat()
        assert entry["last_seen"] == second.isoformat()
        assert entry["resolved_at"] is None
        assert entry["count"] == 1
        assert payload["alerts"][0]["acked"] is False

        ack = acknowledge_alerts(store, "drawdown", now=second)
        assert ack["acked"] == 1 and ack["id"] == "drawdown"
        payload["alerts"][0]["acked"] = False
        record_alert_history(store, payload, now=third)
        entry = load_alert_history(store)[0]
        assert entry["acked_at"] == second.isoformat()
        assert entry["first_seen"] == first.isoformat()
        assert payload["alerts"][0]["acked"] is True
        # A second ack on an already acknowledged entry changes nothing.
        assert acknowledge_alerts(store, "drawdown", now=third)["acked"] == 0
    finally:
        store.close()


def test_alert_history_closes_resolved_alert_and_opens_new_entry_when_it_returns(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        t0 = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        t1 = t0 + timedelta(minutes=1)
        t2 = t0 + timedelta(minutes=2)
        active = _alert_payload(
            {"id": "feed_stale", "severity": "critical", "title": "market feed stale", "detail": "1900 s"}
        )
        record_alert_history(store, active, now=t0)
        record_alert_history(store, _alert_payload(), now=t1)
        closed = load_alert_history(store)[0]
        assert closed["resolved_at"] == t1.isoformat()
        assert closed["acked_at"] is None

        payload = _alert_payload(
            {"id": "feed_stale", "severity": "critical", "title": "market feed stale", "detail": "2000 s"}
        )
        record_alert_history(store, payload, now=t2)
        history = load_alert_history(store)
        assert len(history) == 2
        assert history[0]["detail"] == "2000 s" and history[0]["resolved_at"] is None
        assert history[1]["resolved_at"] == t1.isoformat()
    finally:
        store.close()


def test_alert_ack_all_acknowledges_every_open_entry_only(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        t0 = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        payload = _alert_payload(
            {"id": "drawdown", "severity": "warning", "title": "drawdown", "detail": "6%"},
            {"id": "recent_errors", "severity": "critical", "title": "errors", "detail": "3 errors"},
        )
        record_alert_history(store, payload, now=t0)
        record_alert_history(store, _alert_payload(payload["alerts"][0]), now=t0 + timedelta(minutes=1))
        assert acknowledge_alerts(store, None, now=t0 + timedelta(minutes=2))["acked"] == 1
        history = load_alert_history(store)
        by_id = {entry["id"]: entry for entry in history}
        assert by_id["drawdown"]["acked_at"] == (t0 + timedelta(minutes=2)).isoformat()
        assert by_id["recent_errors"]["resolved_at"] == (t0 + timedelta(minutes=1)).isoformat()
        assert by_id["recent_errors"]["acked_at"] is None
    finally:
        store.close()


def test_alerts_endpoint_returns_history_and_ack_route_works(tmp_path):
    with _okx_client(tmp_path) as client:
        first = client.get("/api/dashboard/alerts")
        assert first.status_code == 200
        body = first.json()
        assert body["alerts"] == []
        assert body["history"] == []
        ack = client.post("/api/dashboard/alerts/ack", json={"id": "drawdown"})
        assert ack.status_code == 200
        assert ack.json() == {"acked": 0, "id": "drawdown", "acked_at": None}
        too_long = client.post("/api/dashboard/alerts/ack", json={"id": "x" * 81})
        assert too_long.status_code == 422


def test_comparison_export_csv_and_json_are_complete_and_stable(tmp_path):
    with _okx_client(tmp_path) as client:
        csv_response = client.get("/api/strategies/comparison/export?format=csv")
        json_response = client.get("/api/strategies/comparison/export?format=json")
        bad = client.get("/api/strategies/comparison/export?format=xml")
        data = client.get("/api/strategies/comparison").json()
        again = client.get("/api/strategies/comparison/export?format=json").text
    assert csv_response.status_code == 200
    assert json_response.status_code == 200
    assert bad.status_code == 422
    assert "attachment;" in csv_response.headers["content-disposition"]
    lines = csv_response.text.splitlines()
    assert lines[0] == "strategy_id,active,trades,win_rate_pct,expectancy_r,max_drawdown,pnl_net,verdict,failed_gates"
    assert len(lines) == 1 + len(data["rows"])
    assert any(line.startswith("channel_trend,yes,") for line in lines)
    exported = json.loads(json_response.text)
    assert exported["format"] == "ezur-bot.strategy-comparison.v1"
    assert exported["active"] == data["active"]
    assert exported["rows"] == data["rows"]
    assert [row["strategy_id"] for row in exported["rows"]] == [row["strategy_id"] for row in data["rows"]]
    # Canonical JSON: same payload exported twice is byte-identical while cached.
    assert again == json_response.text


def test_risk_drawdown_computes_underwater_curve_and_limits(tmp_path):
    from server.dashboard_panels import DRAWDOWN_ALERT_PCT, risk_drawdown

    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    store = Store(tmp_path / "risk.db")
    try:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        store.append_equity(100000.0, now)
        store.append_equity(91000.0, now + timedelta(minutes=5))
        store.append_equity(95000.0, now + timedelta(minutes=10))
        state = SimpleNamespace(
            equity=95000.0,
            open_risk=250.0,
            status="running",
            emergency=False,
            block_reason=None,
            day_stats=SimpleNamespace(pnl=-100.0, trades=1, consecutive_losses=1),
        )
        engine = SimpleNamespace(
            settings=settings,
            state=state,
            mode="paper",
            stats=lambda: {"trades": 0, "win_rate": 0, "expectancy_r": 0, "max_drawdown": 0},
        )
        body = risk_drawdown(engine, store)
    finally:
        store.close()
    assert body["status"] == "attention"
    assert body["max_drawdown_pct"] == 9.0
    assert body["current_drawdown_pct"] == -5.0
    assert body["max_drawdown_usd"] == 9000.0
    assert body["peak_equity"] == 100000.0
    assert body["equity"] == 95000.0
    assert len(body["curve"]) == 3
    assert body["curve"][1]["drawdown_pct"] == -9.0
    assert body["drawdown_alert_pct"] == DRAWDOWN_ALERT_PCT
    assert body["risk"]["open_risk"] == 250.0
    assert body["risk"]["daily_loss_used"] == 100.0
    assert body["risk"]["daily_loss_pct_used"] is not None
    assert body["risk"]["risk_per_trade_pct"] == settings.risk.risk_per_trade_pct
    assert body["auto_preset"] and body["auto_preset"]["max_trades_per_day"] >= 1
    assert "read-only" in body["note"]


def test_risk_drawdown_reports_recovery_and_worst_periods(tmp_path):
    from server.dashboard_panels import risk_drawdown

    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    store = Store(tmp_path / "risk_periods.db")
    try:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        store.append_equity(100000.0, now)
        store.append_equity(90000.0, now + timedelta(minutes=5))
        store.append_equity(101000.0, now + timedelta(minutes=10))
        store.append_equity(80800.0, now + timedelta(minutes=15))
        state = SimpleNamespace(
            equity=80800.0,
            open_risk=0.0,
            status="running",
            emergency=False,
            block_reason=None,
            day_stats=SimpleNamespace(pnl=0.0, trades=0, consecutive_losses=0),
        )
        engine = SimpleNamespace(
            settings=settings,
            state=state,
            mode="paper",
            stats=lambda: {"trades": 0, "win_rate": 0, "expectancy_r": 0, "max_drawdown": 0},
        )
        body = risk_drawdown(engine, store, window="all", now=now + timedelta(minutes=20))
    finally:
        store.close()
    assert body["max_drawdown_pct"] == 20.0
    assert body["underwater"] is True
    assert body["recovery_pct"] == 25.0
    assert [period["depth_pct"] for period in body["worst_periods"]] == [20.0, 10.0]
    deepest, first = body["worst_periods"]
    assert deepest["recovered"] is False
    assert deepest["recovery_s"] is None
    assert deepest["peak_equity"] == 101000.0 and deepest["trough_equity"] == 80800.0
    assert deepest["duration_s"] == 300.0
    assert first["recovered"] is True
    assert first["recovery_s"] == 300.0
    assert first["duration_s"] == 300.0
    assert len(body["curve"]) == 4


def test_risk_drawdown_has_no_episodes_when_equity_only_rises(tmp_path):
    from server.dashboard_panels import risk_drawdown

    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    store = Store(tmp_path / "risk_rise.db")
    try:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        store.append_equity(100000.0, now)
        store.append_equity(105000.0, now + timedelta(minutes=5))
        state = SimpleNamespace(
            equity=105000.0, open_risk=0.0, status="running",
            emergency=False, block_reason=None,
            day_stats=SimpleNamespace(pnl=0.0, trades=0, consecutive_losses=0),
        )
        engine = SimpleNamespace(
            settings=settings, state=state, mode="paper",
            stats=lambda: {"trades": 0, "win_rate": 0, "expectancy_r": 0, "max_drawdown": 0},
        )
        body = risk_drawdown(engine, store, window="all", now=now + timedelta(minutes=6))
    finally:
        store.close()
    assert body["recovery_pct"] == 0.0
    assert body["underwater"] is False
    assert body["worst_periods"] == []
    assert body["max_drawdown_pct"] == 0.0


def test_risk_drawdown_keeps_initial_capital_as_first_peak(tmp_path):
    from server.dashboard_panels import risk_drawdown

    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    store = Store(tmp_path / "risk_initial.db")
    try:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        initial = float(settings.risk.initial_capital)
        lower = round(initial * 0.975, 2)
        store.append_equity(lower, now)
        state = SimpleNamespace(
            equity=lower, open_risk=0.0, status="running",
            emergency=False, block_reason=None,
            day_stats=SimpleNamespace(pnl=0.0, trades=0, consecutive_losses=0),
        )
        engine = SimpleNamespace(
            settings=settings, state=state, mode="paper",
            stats=lambda: {"trades": 0, "win_rate": 0, "expectancy_r": 0, "max_drawdown": 0},
        )
        body = risk_drawdown(engine, store, window="all", now=now)
    finally:
        store.close()
    assert body["risk"]["initial_capital"] == initial
    assert body["peak_equity"] == initial
    assert body["worst_periods"] and body["worst_periods"][0]["peak_equity"] == initial
    assert body["worst_periods"][0]["recovered"] is False
    assert body["worst_periods"][0]["peak_ts"] is None


def test_risk_drawdown_endpoint_answers_even_with_empty_history(tmp_path):
    with _okx_client(tmp_path) as client:
        response = client.get("/api/dashboard/risk")
        guarded = client.get("/api/dashboard/risk", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
    body = response.json()
    assert body["points"] >= 0
    assert body["risk"]["initial_capital"] > 0
    assert body["status"] in {"ok", "attention", "critical"}
    assert isinstance(body["curve"], list)
    assert guarded.status_code == 403


def test_risk_drawdown_window_filters_curve_and_recomputes_peak(tmp_path):
    from server.dashboard_panels import risk_drawdown

    settings = load_settings(ROOT / "profiles" / "okx" / "config.json")
    store = Store(tmp_path / "risk.db")
    try:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        store.append_equity(100000.0, now - timedelta(days=3))
        store.append_equity(80000.0, now - timedelta(days=2))
        store.append_equity(100000.0, now - timedelta(hours=2))
        store.append_equity(95000.0, now - timedelta(hours=1))
        state = SimpleNamespace(
            equity=95000.0,
            open_risk=0.0,
            status="running",
            emergency=False,
            block_reason=None,
            day_stats=SimpleNamespace(pnl=0.0, trades=0, consecutive_losses=0),
        )
        engine = SimpleNamespace(
            settings=settings,
            state=state,
            mode="paper",
            stats=lambda: {"trades": 0, "win_rate": 0, "expectancy_r": 0, "max_drawdown": 0},
        )
        all_body = risk_drawdown(engine, store, window="all", now=now)
        day_body = risk_drawdown(engine, store, window="24h", now=now)
        week_body = risk_drawdown(engine, store, window="7d", now=now)
        try:
            risk_drawdown(engine, store, window="1h", now=now)
            raise AssertionError("bad window must raise")
        except ValueError as error:
            assert "unknown risk window" in str(error)
    finally:
        store.close()
    assert all_body["window"] == "all"
    assert all_body["max_drawdown_pct"] == 20.0
    assert day_body["window"] == "24h"
    assert day_body["points"] == 2
    assert day_body["max_drawdown_pct"] == 5.0
    assert day_body["peak_equity"] == 100000.0
    assert week_body["max_drawdown_pct"] == 20.0
    assert day_body["range_start"] is not None


def test_alert_thresholds_persist_drive_alerts_and_validate(tmp_path):
    from server.dashboard_panels import (
        build_system_alerts,
        load_alert_thresholds,
        save_alert_thresholds,
    )

    store = Store(tmp_path / "thresholds.db")
    try:
        assert load_alert_thresholds(store) == {"drawdown_alert_pct": 5.0, "drawdown_critical_pct": 10.0}
        saved = save_alert_thresholds(store, 8, 15)
        assert saved == {"drawdown_alert_pct": 8.0, "drawdown_critical_pct": 15.0}
        assert load_alert_thresholds(store) == saved
        for alert, critical in ((0, 10), (5, 5), (60, 70), (5, 120)):
            try:
                save_alert_thresholds(store, alert, critical)
                raise AssertionError("invalid thresholds must raise")
            except ValueError:
                pass
        assert load_alert_thresholds(store) == saved
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        store.append_equity(100000.0, now - timedelta(minutes=10))
        store.append_equity(93000.0, now - timedelta(minutes=5))
        state = SimpleNamespace(status="stopped", last_error=None, equity=93000.0)
        engine = SimpleNamespace(state=state, mode="paper", settings=load_settings(ROOT / "profiles" / "okx" / "config.json"))
        default_body = build_system_alerts(engine, store, thresholds={"drawdown_alert_pct": 5.0, "drawdown_critical_pct": 10.0}, now=now)
        saved_body = build_system_alerts(engine, store, now=now)
    finally:
        store.close()
    assert any(alert["id"] == "drawdown" for alert in default_body["alerts"])
    assert not any(alert["id"] == "drawdown" for alert in saved_body["alerts"])
    assert saved_body["thresholds"] == {"drawdown_alert_pct": 8.0, "drawdown_critical_pct": 15.0}


def test_thresholds_and_risk_export_endpoints(tmp_path):
    with _okx_client(tmp_path) as client:
        posted = client.post("/api/dashboard/alerts/thresholds", json={"drawdown_alert_pct": 6.5, "drawdown_critical_pct": 12})
        bad = client.post("/api/dashboard/alerts/thresholds", json={"drawdown_alert_pct": 20, "drawdown_critical_pct": 10})
        alerts = client.get("/api/dashboard/alerts")
        risk = client.get("/api/dashboard/risk?window=24h")
        risk_bad = client.get("/api/dashboard/risk?window=bogus")
        exported = client.get("/api/dashboard/risk/export?format=csv&window=7d")
        exported_json = client.get("/api/dashboard/risk/export?format=json&window=all")
    assert posted.status_code == 200
    assert posted.json()["thresholds"] == {"drawdown_alert_pct": 6.5, "drawdown_critical_pct": 12.0}
    assert bad.status_code == 400
    assert alerts.status_code == 200
    assert alerts.json()["thresholds"] == posted.json()["thresholds"]
    assert risk.status_code == 200
    assert risk.json()["window"] == "24h"
    assert risk_bad.status_code == 422
    assert exported.status_code == 200
    assert exported.headers["content-type"].startswith("text/csv")
    assert "risk-drawdown-7d-" in exported.headers["content-disposition"]
    assert exported.text.splitlines()[0] == "ts,equity,peak,drawdown_pct"
    assert exported_json.status_code == 200
    assert exported_json.json()["format"] == "ezur-bot.risk-drawdown.v1"
