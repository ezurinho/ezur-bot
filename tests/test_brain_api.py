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


def test_brain_reads_the_snapshot_inside_the_websocket_envelope(client: TestClient) -> None:
    """Regression: `engine.snapshot()` is an envelope with `data`; the brain read
    the envelope itself, so it always said 'The bot is off.' with a running engine
    (Ezur's capture: header running/LIVE, brain off) and never saw stale data."""
    from datetime import datetime, timezone

    from server import api as api_module

    engine = client.app.state.engine
    running = {
        "status": "running",
        "mode": "paper",
        "risk": {"risk_per_trade_pct": 1.0, "daily_trades": 0, "max_trades_per_day": 3, "open_risk": 0.0},
        "data": {"quality": "ok", "freshness_s": 5},
        "position": None,
        "stats": {"trades": 0},
    }
    envelope = {"type": "snapshot", "v": 1, "ts": datetime.now(timezone.utc).isoformat(), "data": running}
    engine.snapshot = lambda stats=None: envelope  # type: ignore[method-assign]
    body = client.get("/api/brain").json()
    assert body["decision"]["action"] != "off"
    assert body["decision"]["sentence"] != "The bot is off."
    assert body["panic"]["status"] == "running"
    assert body["panic"]["on"] is False

    stale = {**running, "data": {"quality": "stale", "freshness_s": 3600}}
    engine.snapshot = lambda stats=None: {**envelope, "data": stale}  # type: ignore[method-assign]
    body = client.get("/api/brain").json()
    assert body["panic"]["on"] is True and "stale data" in body["panic"]["reasons"]
    assert body["decision"]["sentence"].startswith("Panic mode")
    assert api_module._snapshot_payload(engine)["status"] == "running"

    off = {"status": "stopped", "mode": "paper", "risk": {}, "data": {}, "position": None, "stats": {}}
    engine.snapshot = lambda stats=None: {**envelope, "data": off}  # type: ignore[method-assign]
    assert client.get("/api/brain").json()["decision"]["sentence"] == "The bot is off."
