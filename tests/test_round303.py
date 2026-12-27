"""Round 0.3.3: engine and trade notices in the UI, and the toast with an action."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "docs" / "research" / "round-0.3.3.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CHANGELOG_ARCHIVE = ROOT / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md"


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "notices.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(
    store,
    pnl: float,
    closed_ts: str,
    r_multiple: float,
    symbol: str = "BTC",
    side: str = "long",
) -> int:
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side=side,
            units=1,
            entry_price=100.0,
            exit_price=100.0 + pnl,
            opened_ts=closed_ts[:10] + "T00:00:00Z",
            closed_ts=closed_ts,
            pnl_gross=pnl,
            pnl_net=pnl,
            fees=0.0,
            exit_reason="target" if pnl >= 0 else "stop",
            mode="paper",
            r_multiple=r_multiple,
        )
    )


def test_latest_trade_endpoint_feeds_the_new_trade_notice(pair) -> None:
    client, engine = pair
    first = _trade(engine.store, 10.0, "2026-12-24T08:00:00Z", 1.0)
    second = _trade(engine.store, 180.0, "2026-12-24T12:00:00Z", 3.0)
    rows = client.get("/api/trades?limit=1").json()
    assert len(rows) == 1
    latest = rows[0]
    assert latest["id"] == second
    assert latest["symbol"] == "BTC"
    assert latest["side"] == "long"
    assert latest["pnl_net"] == pytest.approx(180.0)
    assert latest["r_multiple"] == pytest.approx(3.0)
    assert latest["exit_reason"] == "target"
    assert first != second


def test_latest_trade_endpoint_is_empty_without_trades(pair) -> None:
    client, _ = pair
    assert client.get("/api/trades?limit=1").json() == []


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    assert NOTE.is_file()
    note = NOTE.read_text(encoding="utf-8")
    assert "Round 0.3.3" in note
    assert "engine" in note.lower()
    index = DOCS_INDEX.read_text(encoding="utf-8")
    assert "round-0.3.3.md" in index
    changelog = CHANGELOG.read_text(encoding="utf-8") + CHANGELOG_ARCHIVE.read_text(encoding="utf-8")
    assert "## 0.3.3 - " in changelog
    assert "round-0.3.3" in changelog
