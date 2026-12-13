"""One cycle, one commit: a crash cannot mix two states."""

from __future__ import annotations

import sqlite3

import pytest


def test_a_failed_batch_leaves_the_previous_values(store):
    store.kv_set_many({"equity": 1.0, "position": {"symbol": "A"}})
    store.conn.execute(
        "CREATE TRIGGER fail_c BEFORE INSERT ON kv WHEN NEW.key = 'c' "
        "BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )

    with pytest.raises(sqlite3.Error):
        store.kv_set_many({"equity": 99.0, "c": 3})

    assert store.kv_get("equity") == 1.0
    assert store.kv_get("c") is None


def test_the_engine_writes_a_cycle_in_one_call(engine, monkeypatch):
    seen: dict = {}
    monkeypatch.setattr(
        engine.store,
        "kv_set_many",
        lambda values, delete=(): seen.update(values, _delete=delete),
    )
    monkeypatch.setattr(
        engine.store,
        "kv_set",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("a cycle must not commit key by key")
        ),
    )

    engine._persist()

    assert "equity" in seen
    assert "heartbeat" in seen
    assert "orders" in seen
    assert seen["_delete"] == ("position",)
