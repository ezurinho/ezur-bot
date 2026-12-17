"""The /api/brain, /api/panic endpoints answer real data."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_brain_endpoint_returns_decision_panic_today_and_preset(client: TestClient) -> None:
    response = client.get("/api/brain")
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) >= {"decision", "panic", "today", "preset", "risk_now", "stats"}
    assert "sentence" in body["decision"] and body["decision"]["sentence"]
    assert body["panic"]["on"] in (True, False)
    assert body["today"]["trades"] >= 0 and body["today"]["sentence"]
    assert "risk_per_trade_pct" in body["preset"]


def test_panic_on_and_off(client: TestClient) -> None:
    on = client.post("/api/panic")
    assert on.status_code == 200 and on.json()["panic"] is True
    brain = client.get("/api/brain").json()
    assert brain["manual_panic"] is True
    assert brain["decision"]["panic"] is True
    off = client.delete("/api/panic")
    assert off.status_code == 200 and off.json()["panic"] is False
    assert client.get("/api/brain").json()["decision"]["panic"] is False
