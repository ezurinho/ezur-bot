"""0.2.12: full auto resume, Manual | Auto mode, Auto change log, backtest memory."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from server import main as server_main
from server.auto_mode import (
    append_change,
    change_entry,
    describe_change,
    load_changes,
    mode_from,
    normalize_mode,
    risk_snapshot,
    save_changes,
    save_mode,
    should_auto_start,
)
from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.history_lab import bootstrap_significance
from server.models import TradeRecord


def _trade(i: int, pnl: float, r: float, now: datetime) -> TradeRecord:
    return TradeRecord(
        symbol="BTCUSDT",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=100.0 + pnl / 10.0,
        opened_ts=now - timedelta(hours=2),
        closed_ts=now - timedelta(hours=1) + timedelta(minutes=i),
        pnl_net=pnl,
        pnl_gross=pnl,
        r_multiple=r,
        mode="paper",
        signal_key=f"k{i}",
    )


# --- pure rules -------------------------------------------------------------


def test_mode_defaults_to_manual_and_anything_unknown_falls_back():
    assert normalize_mode(None) == "manual"
    assert normalize_mode("") == "manual"
    assert normalize_mode("MANUAL") == "manual"
    assert normalize_mode("AUTO") == "auto"
    assert normalize_mode("weird") == "manual"


def test_saved_mode_round_trips_through_the_store(tmp_path):
    store = Store(tmp_path / "t.db")
    assert mode_from(store) == "manual"
    assert save_mode(store, "auto") == "auto"
    assert mode_from(store) == "auto"
    assert save_mode(store, "manual") == "manual"
    store.close()


def test_intended_run_state_survives_restart_pause_and_update():
    on = Settings(auto_start=False)
    off = Settings(auto_start=False)
    assert should_auto_start(on, "running", True) is True
    assert should_auto_start(on, "stopped", True) is False
    assert should_auto_start(on, None, True) is False
    assert should_auto_start(Settings(), None, True) is True
    assert should_auto_start(Settings(), "running", False) is False
    _ = off


def test_change_entry_names_before_after_reason_numbers_and_time():
    before = {
        "risk_per_trade_pct": 1.0,
        "max_trades_per_day": 3,
        "max_daily_loss_pct": 3.0,
        "no_trade_after_consecutive_losses": 0,
        "cooldown_minutes": 0,
        "max_daily_loss_r": 0.0,
        "max_concurrent_positions": 1,
    }
    after = {**before, "risk_per_trade_pct": 0.5, "max_trades_per_day": 2, "cooldown_minutes": 60}
    preset = {"reasons": ["low win rate: half size"], "volatility": 1.2, "bucket": "midday"}
    summary = {
        "trades": 30,
        "win_rate": 0.32,
        "expectancy_r": 0.08,
        "profit_factor": 1.05,
        "max_drawdown": 450.0,
        "max_loss_streak": 4,
        "_initial_capital": 10000.0,
    }
    now = datetime(2026, 12, 19, 18, 30, tzinfo=timezone.utc)
    entry = change_entry(before, after, preset, summary, now=now)
    assert entry["ts"] == "2026-12-19T18:30:00+00:00"
    assert entry["changed"]["risk_per_trade_pct"] == [1.0, 0.5]
    assert entry["reasons"] == ["low win rate: half size"]
    assert entry["numbers"]["win_rate"] == 32.0
    assert entry["numbers"]["drawdown_pct"] == 4.5
    assert entry["numbers"]["loss_streak"] == 4
    assert entry["numbers"]["trades"] == 30
    line = describe_change(entry)
    assert "risk 1.0% -> 0.5%" in line
    assert "trades/day 3 -> 2" in line
    assert "cooldown 0 min -> 60 min" in line


def test_change_log_keeps_newest_and_caps_the_size(tmp_path):
    store = Store(tmp_path / "t.db")
    rows: list[dict] = []
    for i in range(45):
        rows = append_change(rows, {"ts": f"t{i}", "changed": {}}, limit=40)
    save_changes(store, rows)
    loaded = load_changes(store)
    assert len(loaded) == 40
    assert loaded[0]["ts"] == "t44"
    assert load_changes(store, limit=3) == loaded[:3]
    store.close()


# --- engine: resume and change log -----------------------------------------


def test_pause_by_hand_keeps_the_intent_and_boot_resumes_alone(tmp_path, monkeypatch):
    started: list[bool] = []
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0, result=started.append(True)))
    config = tmp_path / "config.json"
    payload = Settings(auto_start=True).model_dump(mode="json")
    payload["promotion"]["required"] = False
    config.write_text(__import__("json").dumps(payload), encoding="utf-8")
    db = tmp_path / "auto.db"

    app = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app) as client:
        engine = client.app.state.engine
        assert engine.state.status == "running"
        engine.pause()
        assert engine.state.status == "paused"
        assert engine.intended_status == "running"
        assert client.app.state.store.kv_get("intended_status") == "running"
    assert started == [True]

    # Second boot after a pause by hand: the engine comes back alone.
    app2 = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app2) as client:
        assert client.app.state.engine.state.status == "running"
    assert started == [True, True]


def test_explicit_stop_keeps_the_bot_off_after_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0))
    config = tmp_path / "config.json"
    payload = Settings(auto_start=True).model_dump(mode="json")
    payload["promotion"]["required"] = False
    config.write_text(__import__("json").dumps(payload), encoding="utf-8")
    db = tmp_path / "stop.db"
    app = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app) as client:
        engine = client.app.state.engine
        engine.stop()
        assert engine.intended_status == "stopped"
    app2 = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app2) as client:
        assert client.app.state.engine.state.status in {"idle", "stopped"}
        assert client.app.state.engine.intended_status == "stopped"


def test_auto_change_is_logged_with_numbers_when_the_preset_moves(tmp_path):
    store = Store(tmp_path / "t.db")
    now = datetime(2026, 12, 27, 15, 10, tzinfo=timezone.utc)
    for i in range(12):
        store.insert_trade(_trade(i, 40.0 if i % 10 else -10.0, 1.5 if i % 10 else -0.5, now))
    settings = Settings(auto_start=False)
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_trades_per_day = 3
    engine = TradingEngine(settings, store, feed=None)
    engine.auto_risk_live = True
    # No history memory in the test run: use the live preset only.
    engine.apply_history_memory = lambda: None  # type: ignore[method-assign]
    preset = engine.sync_auto_preset(now=now)
    assert preset is not None
    changes = load_changes(store)
    assert len(changes) == 1
    entry = changes[0]
    assert entry["changed"]
    assert entry["numbers"]["trades"] == 12
    assert entry["reasons"]
    assert "risk 1.0% ->" in entry["line"] or "risk 1% ->" in entry["line"]
    risk = risk_snapshot(engine.settings.risk)
    assert risk["risk_per_trade_pct"] == preset["risk_per_trade_pct"]
    store.close()


# --- API -------------------------------------------------------------------


def test_auto_mode_endpoint_saves_mode_and_brain_shows_it(client: TestClient):
    body = client.get("/api/auto-mode").json()
    assert body["mode"] == "manual" and body["live"] is False
    assert "risk_now" in body and isinstance(body["changes"], list)

    auto = client.post("/api/auto-mode", json={"mode": "auto"})
    assert auto.status_code == 200 and auto.json()["mode"] == "auto"
    assert client.app.state.engine.auto_risk_live is True
    assert client.get("/api/auto-mode").json()["mode"] == "auto"

    brain = client.get("/api/brain").json()
    assert brain["auto_mode"] == "auto" and brain["auto_live"] is True
    assert isinstance(brain["auto_changes"], list)
    assert isinstance(brain["decisions"], list)

    manual = client.post("/api/auto-mode", json={"mode": "manual"})
    assert manual.status_code == 200
    assert manual.json()["mode"] == "manual" and manual.json()["live"] is False
    assert client.app.state.engine.auto_risk_live is False
    assert client.get("/api/auto-mode").json()["mode"] == "manual"
    assert client.get("/api/brain").json()["auto_mode"] == "manual"

    bad = client.post("/api/auto-mode", json={"mode": "turbo"})
    assert bad.status_code == 422


def test_manual_mode_survives_a_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(TradingEngine, "start_task", lambda self: asyncio.sleep(0))
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    db = tmp_path / "mode.db"
    app = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app) as client:
        client.post("/api/auto-mode", json={"mode": "manual"})
    app2 = server_main.create_app(config_path=config, db_path=db, experiment_ledger=tmp_path / "l.jsonl")
    with TestClient(app2) as client:
        assert client.app.state.engine.auto_risk_live is False
        assert client.get("/api/auto-mode").json()["mode"] == "manual"


# --- history lab ------------------------------------------------------------


def test_bootstrap_is_deterministic_and_flags_real_edge_vs_noise():
    edge = [1.2, -0.4, 2.1, -0.5, 1.8, 0.9, -0.3, 1.4, 2.2, -0.6] * 3
    a = bootstrap_significance(edge, draws=400)
    b = bootstrap_significance(edge, draws=400)
    assert a == b
    assert a["significant"] is True and a["p_value"] < 0.05 and a["mean_r"] > 0
    noise = [0.1, -0.1, 0.05, -0.08, 0.02, -0.02, 0.03, -0.03, 0.0, 0.01] * 3
    assert bootstrap_significance(noise, draws=400)["significant"] is False
    assert bootstrap_significance([1.0], draws=10)["p_value"] == 1.0


def test_memory_preset_is_wired_into_the_live_engine(tmp_path):
    store = Store(tmp_path / "t.db")
    settings = Settings(auto_start=False)
    settings.strategy.id = "channel_trend"
    engine = TradingEngine(settings, store, feed=None)
    assert engine.settings.strategy.id == "channel_trend"
    applied = engine.apply_history_memory()
    memory = Path("config/history-memory.json")
    if memory.is_file():
        import json

        saved = json.loads(memory.read_text(encoding="utf-8")).get("memory", {})
        if saved.get("enabled"):
            assert applied is not None
            for key, value in saved["params"].items():
                if key in {"channel", "stop_atr", "rr"}:
                    params = engine.settings.strategy.params
                    current = params.get(key) if isinstance(params, dict) else getattr(params, key)
                    assert current == value
            # second call: already applied, nothing moves
            assert engine.apply_history_memory() is None
    store.close()


def test_history_lab_endpoint_exposes_bootstrap_and_preregistration(client: TestClient):
    body = client.get("/api/history-lab").json()
    if body.get("available"):
        assert "bootstrap" in body["oos"]
        assert body["preregistration_sha256"]
        assert body["curve"]
