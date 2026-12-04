from __future__ import annotations

from server.db import Store
from server.models import RiskDecision
from server.rejections import explain_rejection
from tests.conftest import NOW


def test_explain_names_the_gate_limit_and_current_value():
    line = explain_rejection(
        "max_trades_reached", {"gate": "daily trades", "limit": 10, "current": 10}
    )
    assert line == "daily trades: limit 10, current 10"


def test_explain_falls_back_to_the_code_without_facts():
    assert explain_rejection("no_price") == "no_price"


def test_explain_stays_ascii():
    line = explain_rejection(
        "stop_too_wide",
        {"gate": "límite", "limit": "20 ticks", "current": "40 ticks"},
    )
    assert line.isascii()


def test_store_returns_the_latest_rejections_in_order(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        store.insert_event(
            "warn",
            "risk",
            "señal rechazada: una",
            {
                "code": "max_trades_reached",
                "explain": "daily trades: limit 10, current 10",
            },
        )
        store.insert_event(
            "info",
            "risk",
            "señal rechazada: dos",
            {"code": "cooldown_active", "explain": "cooldown: limit 15 min, current 2 min"},
        )
        store.insert_event("info", "session", "ruido sin rechazo", {"code": "other"})
        rows = store.list_rejections(limit=5)
        assert [row["code"] for row in rows] == ["cooldown_active", "max_trades_reached"]
        assert rows[0]["explain"] == "cooldown: limit 15 min, current 2 min"
        assert len(store.list_rejections(limit=1)) == 1
        assert store.list_rejections(limit=5)[0]["ts"]
    finally:
        store.close()


def test_store_without_rejections_returns_empty(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        assert store.list_rejections(limit=5) == []
    finally:
        store.close()


def test_engine_persists_and_exposes_the_rejection(engine, store):
    decision = RiskDecision(
        approved=False,
        code="max_trades_reached",
        message="límite de operaciones diarias",
        gate="daily trades",
        limit="10",
        current="10",
    )
    engine._note_rejection(decision.code, decision.message, NOW, decision)
    recent = engine.refusal_recent()
    assert recent[0]["explain"] == "daily trades: limit 10, current 10"
    assert recent[0]["code"] == "max_trades_reached"
    rows = store.list_rejections(limit=1)
    assert rows[0]["explain"] == "daily trades: limit 10, current 10"
