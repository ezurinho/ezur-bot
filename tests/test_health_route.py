"""`/health/feed` reads one file and calls nothing."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from server.health import HealthLog

NOW = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)


def test_the_route_reports_starting_before_the_first_cycle(client):
    body = client.get("/health/feed").json()

    assert body["status"] == "starting"
    assert body["polls"] == 0
    assert body["last_bar"] is None


def test_the_route_serves_the_last_record(client):
    HealthLog(client.app.state.health_path).poll_ok(last_bar=NOW, latency_s=0.2)

    body = client.get("/health/feed").json()

    assert body["status"] == "ok"
    assert body["last_bar"] == NOW.isoformat()
    assert body["latency_ms"] == 200.0


def test_the_route_marks_a_dead_process_record_stale(client):
    # A killed process leaves its last "ok" file behind. The route must not
    # repeat that verdict for hours: age the record at read time.
    old = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    client.app.state.health_path.write_text(json.dumps({
        "mode": "paper", "status": "ok", "polls": 5,
        "updated_at": old, "last_bar": None,
    }), encoding="utf-8")

    body = client.get("/health/feed").json()

    assert body["status"] == "stale"
    assert body["record_age_s"] >= 7000


def test_the_route_keeps_the_origin_guard(client):
    response = client.get("/health/feed", headers={"Host": "evil.example"})

    assert response.status_code == 403
