from __future__ import annotations

from datetime import datetime, timedelta, timezone

from server.models import RiskDecision
from server.rejections import (
    REJECTION_RECENT_LIMIT,
    execution_rejection_message,
    explain_rejection,
    prune_rejections,
    rejection_window_count,
)
from tests.conftest import NOW


def test_explain_names_the_gate_limit_and_current_value():
    line = explain_rejection(
        "max_trades_reached", {"gate": "daily trades", "limit": 10, "current": 10}
    )
    assert line == "daily trades: limit 10, current 10"


def test_explain_falls_back_to_the_code_without_facts():
    assert explain_rejection("no_price") == "no_price"


def test_explain_uses_the_risk_message_when_there_are_no_figures():
    line = explain_rejection(
        "position_open", None, fallback="there is already an open position"
    )
    assert line == "there is already an open position"


def test_an_order_rejection_names_the_rule_and_its_figures():
    assert execution_rejection_message(
        "below_min_notional", {"notional": 496.25, "min_notional": 500.0}
    ) == "order rejected: notional 496.25 is below the minimum 500.00"
    assert execution_rejection_message(
        "gap_through_stop", {"candidate_fill": 90.0, "stop_price": 95.5}
    ) == "order rejected: the opening price 90.00 is already through the stop 95.50"
    assert execution_rejection_message("risk_budget_exceeded", {"risk_budget": 10.0}) == (
        "order rejected: the fill leaves no units inside the 10.00 risk budget"
    )
    assert execution_rejection_message("below_min_notional") == (
        "order rejected: the notional is below the minimum"
    )


def test_explain_stays_ascii():
    line = explain_rejection(
        "stop_too_wide",
        {"gate": "limit", "limit": "20 ticks", "current": "40 ticks"},
    )
    assert line.isascii()


def test_engine_persists_and_exposes_the_rejection(engine, store):
    decision = RiskDecision(
        approved=False,
        code="max_trades_reached",
        message="daily trading limit",
        gate="daily trades",
        limit="10",
        current="10",
    )
    engine._note_rejection(decision.code, decision.message, NOW, decision)
    recent = engine.refusal_recent()
    assert recent[0]["explain"] == "daily trades: limit 10, current 10"
    assert recent[0]["code"] == "max_trades_reached"
    rows = [
        row
        for row in store.list_events(limit=20)
        if row["category"] == "risk" and "explain" in str(row["meta"])
    ]
    assert rows and "daily trades: limit 10, current 10" in str(rows[0]["meta"])


def test_engine_keeps_only_the_recent_cap(engine):
    decision = RiskDecision(
        approved=False,
        code="cooldown_active",
        message="en espera",
        gate="cooldown",
        limit="15 min",
        current="2 min",
    )
    for _ in range(REJECTION_RECENT_LIMIT + 3):
        engine._note_rejection(decision.code, decision.message, NOW, decision)
    assert len(engine.refusal_recent()) == REJECTION_RECENT_LIMIT


def test_one_refusal_is_one_recent_entry_and_one_ledger_row(engine, store):
    decision = RiskDecision(approved=False, code="cooldown_active", message="en espera")
    engine._note_rejection(decision.code, decision.message, NOW, decision)
    recent = engine.refusal_recent()
    ledger = store.kv_get("rejection_ledger")
    assert len(recent) == 1
    assert len(ledger) == 1
    assert recent[0]["ts"] == ledger[0]["ts"]
    assert recent[0]["code"] == ledger[0]["code"] == "cooldown_active"


def test_prune_keeps_only_the_last_24_hours():
    entries = [
        {"ts": (NOW - timedelta(hours=25)).isoformat(), "code": "old"},
        {"ts": (NOW - timedelta(hours=2)).isoformat(), "code": "recent"},
        {"ts": "not-a-date", "code": "broken"},
        "not-an-entry",
    ]
    kept = prune_rejections(entries, NOW)
    assert [entry["code"] for entry in kept] == ["recent"]
    assert rejection_window_count(entries, NOW) == 1


def test_prune_drops_a_future_timestamp():
    entries = [
        {"ts": (NOW + timedelta(hours=2)).isoformat(), "code": "future"},
        {"ts": (NOW - timedelta(hours=2)).isoformat(), "code": "recent"},
    ]
    kept = prune_rejections(entries, NOW)
    assert [entry["code"] for entry in kept] == ["recent"]
    assert rejection_window_count(entries, NOW) == 1


def test_prune_tolerates_a_small_clock_skew():
    entries = [{"ts": (NOW + timedelta(seconds=30)).isoformat(), "code": "skew"}]
    kept = prune_rejections(entries, NOW)
    assert [entry["code"] for entry in kept] == ["skew"]
    assert rejection_window_count(entries, NOW) == 1


def test_engine_counts_the_rejections_of_the_window(engine, store):
    decision = RiskDecision(approved=False, code="cooldown_active", message="en espera")
    engine._note_rejection(decision.code, decision.message, NOW, decision)
    engine._note_rejection(decision.code, decision.message, NOW - timedelta(hours=1), decision)
    engine._note_rejection(decision.code, decision.message, NOW - timedelta(hours=25), decision)
    assert engine.rejection_window(NOW) == 2
    ledger = store.kv_get("rejection_ledger")
    # The book can save the previous border; the bill looks at the window.
    assert len(ledger) == 3
    assert rejection_window_count(ledger, NOW) == 2


def test_engine_does_not_save_a_future_rejection(engine, store):
    decision = RiskDecision(approved=False, code="cooldown_active", message="en espera")
    later = datetime.now(timezone.utc)
    engine._note_rejection(decision.code, decision.message, later + timedelta(hours=2), decision)
    assert engine.rejection_window(later) == 0
    assert store.kv_get("rejection_ledger") == []
    assert engine.refusal_recent() == []


def test_a_dropped_mark_does_not_silence_the_next_real_one(engine, store):
    decision = RiskDecision(approved=False, code="cooldown_active", message="en espera")
    later = datetime.now(timezone.utc)
    engine._note_rejection(
        decision.code, decision.message, later + timedelta(hours=2), decision
    )
    engine._note_rejection(decision.code, decision.message, later, decision)
    events = [
        row
        for row in store.list_events(limit=50)
        if row["category"] == "risk" and "explain" in str(row["meta"])
    ]
    assert len(events) == 1
    assert [entry["code"] for entry in engine.refusal_recent()] == [
        "cooldown_active"
    ]
