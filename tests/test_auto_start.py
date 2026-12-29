"""Automatic start: the engine does not wait for someone to press "start"."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from server import main as server_main
from server.config import Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord


def _config(tmp_path: Path, auto_start: bool) -> Path:
    """Own minimal profile, not a copy of `profiles/` (which mutates with the operation)."""
    payload = Settings(auto_start=auto_start).model_dump(mode="json")
    payload["promotion"]["required"] = False
    path = tmp_path / "config.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_auto_start_defaults_to_on():
    assert Settings().auto_start is True


def test_auto_start_is_read_from_the_profile(tmp_path):
    assert load_settings(_config(tmp_path, True)).auto_start is True
    assert load_settings(_config(tmp_path, False)).auto_start is False


def test_boot_starts_the_engine_without_a_human(tmp_path, monkeypatch):
    """The lifespan starts the engine; the call is eavesdropped instead of waiting for ticks."""
    started: list[bool] = []
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0, result=started.append(True)))

    app = server_main.create_app(
        config_path=_config(tmp_path, True),
        db_path=tmp_path / "auto.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as client:
        assert client.get("/api/status").json()["data"]["status"] == "running"
    assert started == [True]


def test_auto_start_off_leaves_it_waiting_for_orders(tmp_path, monkeypatch):
    started: list[bool] = []
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0, result=started.append(True)))

    app = server_main.create_app(
        config_path=_config(tmp_path, False),
        db_path=tmp_path / "idle.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as client:
        assert client.get("/api/status").json()["data"]["status"] in {"idle", "stopped"}
    assert started == []

def test_auto_start_rebuilds_the_account_when_equity_does_not_match(tmp_path, monkeypatch):
    started: list[bool] = []
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0, result=started.append(True)))
    db = tmp_path / "descuadrada.db"
    stamp = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    store = Store(db)
    try:
        store.insert_trade(
            TradeRecord(
                symbol="PRIMARY",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=99.0,
                opened_ts=stamp,
                closed_ts=stamp,
                pnl_gross=-100.0,
                pnl_net=-100.0,
                signal_key="equity-guard",
            )
        )
        store.kv_set("equity", 9_999.0)
    finally:
        store.close()

    app = server_main.create_app(
        config_path=_config(tmp_path, True),
        db_path=db,
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as client:
        status = client.get("/api/status").json()["data"]["status"]
        assert status == "running"
        assert app.state.engine.startup_block is None
        assert app.state.engine.state.block_reason != "equity_mismatch"
        assert app.state.engine.equity_audit["ok"] is True
        assert abs(app.state.engine.equity_audit["expected_equity"] - 24_900.0) < 0.01
        events = app.state.store.list_events()
    assert started == [True]
    assert any("account rebuilt from the trade book" in event["message"] for event in events)
    assert list((tmp_path / "backups").glob("terminal-*.db"))


def test_la_promocion_bloqueada_queda_visible_sin_arrancar(tmp_path, monkeypatch):
    config = _config(tmp_path, True)
    payload = json.loads(config.read_text(encoding="utf-8"))
    payload["promotion"]["required"] = True
    payload["promotion"]["mode"] = "block"
    config.write_text(json.dumps(payload), encoding="utf-8")

    from server import promotion

    def fake_effective(settings, config_hash=None):
        return settings, {"passed": False, "reason": "PF out of sample 0.4 ≤ 1"}

    monkeypatch.setattr(promotion, "effective_settings_and_verdict", fake_effective)
    app = server_main.create_app(
        config_path=config,
        db_path=tmp_path / "promotion.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )

    with TestClient(app) as client:
        engine = app.state.engine
        assert engine.state.status == "stopped"
        assert engine.startup_block["code"] == "promotion_blocked"
        body = client.get("/api/ready").json()
        assert body["startup_block"]["code"] == "promotion_blocked"
        assert "promotion blocked" in body["message"]


def test_el_fallo_de_autoarranque_queda_visible(tmp_path, monkeypatch):
    def boom(_engine):
        raise RuntimeError("broken startup")

    monkeypatch.setattr(TradingEngine, "start", boom)
    app = server_main.create_app(
        config_path=_config(tmp_path, True),
        db_path=tmp_path / "auto-failure.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )

    with TestClient(app) as client:
        engine = app.state.engine
        assert engine.state.status == "stopped"
        assert engine.startup_block["code"] == "auto_start_failed"
        assert "broken startup" in engine.startup_block["message"]
        body = client.get("/api/ready").json()
        assert body["startup_block"]["code"] == "auto_start_failed"


def test_un_perfil_ilegible_no_arranca_solo(tmp_path, monkeypatch):
    started: list[bool] = []
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0, result=started.append(True)))
    bad = tmp_path / "config.json"
    bad.write_text("{this is not json", encoding="utf-8")
    db = tmp_path / "roto.db"

    app = server_main.create_app(
        config_path=bad,
        db_path=db,
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as client:
        status = client.get("/api/status").json()["data"]["status"]
        assert app.state.engine.startup_block["code"] == "config_invalid"

    assert status in {"idle", "stopped"}
    assert started == []
    assert (tmp_path / "config.json.broken").exists()

    from server.db import Store

    store = Store(db)
    try:
        events = store.list_events()
    finally:
        store.close()
    assert any("invalid config" in event["message"] for event in events)
