"""Trade journal: notes and tags saved per closed trade, plus CSV export."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "journal.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, exit_reason: str = "target", closed_ts: str = "2026-11-20T14:35:00Z") -> int:
    return store.insert_trade(
        TradeRecord(
            symbol="PRIMARY",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=101.0,
            opened_ts="2026-11-20T14:30:00Z",
            closed_ts=closed_ts,
            pnl_gross=1.0,
            pnl_net=0.9,
            fees=0.1,
            exit_reason=exit_reason,
            mode="paper",
            r_multiple=1.0,
        )
    )


def test_journal_starts_empty(pair):
    client, _ = pair
    response = client.get("/api/journal")
    assert response.status_code == 200
    assert response.json() == {"entries": {}}


def test_save_journal_entry_normalizes_and_persists(pair):
    client, engine = pair
    trade_id = _trade(engine.store)
    response = client.put(
        f"/api/journal/{trade_id}",
        json={"note": "  chased the breakout, entry late  ", "tags": [" Entry ", "FOMO", "entry", ""]},
    )
    assert response.status_code == 200
    entry = response.json()
    assert entry["trade_id"] == trade_id
    assert entry["note"] == "chased the breakout, entry late"
    assert entry["tags"] == ["entry", "fomo"]
    assert entry["cleared"] is False
    assert entry["updated_ts"]

    listing = client.get("/api/journal").json()["entries"]
    assert str(trade_id) in listing
    assert listing[str(trade_id)]["note"] == "chased the breakout, entry late"
    assert listing[str(trade_id)]["tags"] == ["entry", "fomo"]


def test_updating_a_note_replaces_old_values(pair):
    client, engine = pair
    trade_id = _trade(engine.store)
    client.put(f"/api/journal/{trade_id}", json={"note": "first", "tags": ["a"]})
    client.put(f"/api/journal/{trade_id}", json={"note": "second", "tags": ["b", "c"]})
    entry = client.get("/api/journal").json()["entries"][str(trade_id)]
    assert entry["note"] == "second"
    assert entry["tags"] == ["b", "c"]


def test_empty_note_and_tags_clear_the_entry(pair):
    client, engine = pair
    trade_id = _trade(engine.store)
    client.put(f"/api/journal/{trade_id}", json={"note": "x", "tags": ["mistake"]})
    response = client.delete(f"/api/journal/{trade_id}")
    assert response.status_code == 200
    assert response.json()["cleared"] is True
    assert client.get("/api/journal").json()["entries"] == {}

    client.put(f"/api/journal/{trade_id}", json={"note": "again", "tags": []})
    cleared = client.put(f"/api/journal/{trade_id}", json={"note": "  ", "tags": []}).json()
    assert cleared["cleared"] is True
    assert client.get("/api/journal").json()["entries"] == {}


def test_journal_rejects_long_note_and_bad_tags(pair):
    client, engine = pair
    trade_id = _trade(engine.store)
    too_long = client.put(f"/api/journal/{trade_id}", json={"note": "x" * 601, "tags": []})
    assert too_long.status_code == 422
    assert "note is too long" in too_long.json()["detail"]

    many = client.put(
        f"/api/journal/{trade_id}", json={"note": "", "tags": ["a", "b", "c", "d", "e", "f"]}
    )
    assert many.status_code == 422
    assert "at most 5 tags" in many.json()["detail"]

    long_tag = client.put(f"/api/journal/{trade_id}", json={"note": "", "tags": ["z" * 25]})
    assert long_tag.status_code == 422
    assert "at most 24 characters" in long_tag.json()["detail"]

    assert client.get("/api/journal").json()["entries"] == {}


def test_journal_unknown_trade_is_404(pair):
    client, _ = pair
    assert client.put("/api/journal/999", json={"note": "x"}).status_code == 404
    assert client.delete("/api/journal/999").status_code == 404
    missing = client.put("/api/journal/999", json={"note": "x"}).json()
    assert missing["detail"] == "trade not found"


def test_csv_export_includes_note_and_tags(pair):
    client, engine = pair
    first = _trade(engine.store)
    _trade(engine.store, exit_reason="stop", closed_ts="2026-11-20T14:50:00Z")
    client.put(f"/api/journal/{first}", json={"note": "late entry", "tags": ["fomo", "late"]})

    body = client.get("/api/trades/export.csv").text
    lines = body.splitlines()
    header = lines[0].split(",")
    assert header[-2:] == ["note", "tags"]
    # Newest first: the untagged trade goes first with empty note and tags.
    assert lines[1].endswith(",,")
    row = lines[2]
    assert "late entry" in row
    assert "fomo late" in row


def test_stats_reset_removes_journal_entries(pair):
    client, engine = pair
    trade_id = _trade(engine.store)
    client.put(f"/api/journal/{trade_id}", json={"note": "kept? no", "tags": ["test"]})
    assert client.get("/api/journal").json()["entries"]

    # Reset through the store directly: the API refuses while the engine runs.
    engine.store.reset_stats()
    assert client.get("/api/journal").json()["entries"] == {}


def test_export_without_trades_is_still_empty(pair):
    client, _ = pair
    assert client.get("/api/trades/export.csv").text == ""
