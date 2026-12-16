from __future__ import annotations

import pytest
from fastapi import WebSocketDisconnect


def test_cross_site_http_is_rejected(client):
    response = client.get("/api/status", headers={"origin": "https://evil.example"})
    assert response.status_code == 403


def test_untrusted_host_is_rejected(client):
    response = client.get("/api/status", headers={"host": "evil.example"})
    assert response.status_code == 403


def test_same_origin_request_still_works(client):
    response = client.get(
        "/api/status",
        headers={"host": "127.0.0.1:8765", "origin": "http://127.0.0.1:8765"},
    )
    assert response.status_code == 200


def test_cross_site_websocket_is_rejected(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws", headers={"origin": "https://evil.example"}):
            pass


def test_snapshot_does_not_leak_the_alert_webhook_or_deadman_url(client):
    engine = client.app.state.engine
    engine.settings.alerts.webhook_url = "https://example.invalid/secret"
    engine.settings.alerts.deadman_url = "https://example.invalid/deadman-secret"
    snapshot = client.get("/api/status").json()["data"]
    assert snapshot["settings"]["alerts"]["webhook_url"] == "••••••"
    assert snapshot["settings"]["alerts"]["deadman_url"] == "••••••"
    config = client.get("/api/config").json()
    assert config["alerts"]["webhook_url"].endswith("/secret")
    assert config["alerts"]["deadman_url"].endswith("/deadman-secret")


def test_localhost_and_loopback_ip_are_the_same_origin(client):
    # A dashboard opened at localhost:8765 that calls 127.0.0.1:8765 (or the
    # other way round) is the same machine and the same port: not cross-origin.
    a = client.get(
        "/api/status",
        headers={"host": "127.0.0.1:8765", "origin": "http://localhost:8765"},
    )
    assert a.status_code == 200
    b = client.get(
        "/api/status",
        headers={"host": "localhost:8765", "origin": "http://127.0.0.1:8765"},
    )
    assert b.status_code == 200


def test_loopback_on_another_port_is_still_rejected(client):
    response = client.get(
        "/api/status",
        headers={"host": "127.0.0.1:8765", "origin": "http://localhost:5173"},
    )
    assert response.status_code == 403


def test_loopback_websocket_with_the_alias_is_accepted(client):
    with client.websocket_connect(
        "/api/ws",
        headers={"host": "127.0.0.1:8765", "origin": "http://localhost:8765"},
    ):
        pass


def test_cross_site_websocket_with_loopback_port_is_rejected(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/api/ws",
            headers={"host": "127.0.0.1:8765", "origin": "https://evil.example:8765"},
        ):
            pass


def test_null_origin_is_rejected(client):
    # A file:// page or a sandboxed iframe sends Origin: null. It is not the
    # dashboard and must not reach the local API.
    response = client.get("/api/status", headers={"origin": "null"})
    assert response.status_code == 403
    assert response.text == "origin not allowed"
