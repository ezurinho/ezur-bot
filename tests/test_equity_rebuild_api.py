"""Rebuild account from the dashboard: the API recovers without a terminal."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app


def _config(tmp_path: Path) -> Path:
    settings = Settings()
    settings.feed.replay_speed = 1000.0
    payload = settings.model_dump(mode="json")
    payload["auto_start"] = False
    payload["promotion"]["required"] = False
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _app(tmp_path: Path):
    return create_app(
        config_path=_config(tmp_path),
        db_path=tmp_path / "terminal.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )


def _break_account(app) -> None:
    app.state.store.kv_set("equity", 9_999.0)


def test_bot_start_rebuilds_the_account_when_it_does_not_match(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        _break_account(app)
        response = client.post("/api/bot/start")
        assert response.status_code == 200
        assert response.json()["status"] == "running"
        engine = app.state.engine
        assert engine.state.block_reason is None
        assert engine.equity_audit["ok"] is True
        assert engine.state.equity == pytest.approx(25_000.0)
        assert list((tmp_path / "backups").glob("terminal-*.db"))
        events = app.state.store.list_events()
    assert any("account rebuilt from the trade book" in event["message"] for event in events)


def test_rebuild_endpoint_fixes_the_account_and_starts_the_bot(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        _break_account(app)
        with pytest.raises(RuntimeError):
            app.state.engine.start()
        assert app.state.engine.state.block_reason == "equity_mismatch"
        response = client.post("/api/equity/rebuild")
        assert response.status_code == 200
        data = response.json()
        assert data["rebuilt"] is True
        assert data["ok"] is True
        assert data["started"] is True
        assert data["issues"] == []
        assert data["equity"] == pytest.approx(25_000.0)
        assert data["backup"]
        assert Path(data["backup"]).exists()
        assert app.state.engine.state.status == "running"


def test_rebuild_endpoint_leaves_a_clean_running_account_alone(tmp_path):
    app = _app(tmp_path)
    with TestClient(app) as client:
        assert client.post("/api/bot/start").json()["status"] == "running"
        data = client.post("/api/equity/rebuild").json()
        assert data["rebuilt"] is False
        assert data["ok"] is True
        assert data["started"] is False
        assert data["backup"] is None
        assert app.state.engine.state.status == "running"
