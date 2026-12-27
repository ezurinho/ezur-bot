"""Round 0.3.2: the journal digest — notes and results by day and by week."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.journal_insights import build_journal_digest
from server.main import create_app
from server.models import TradeRecord

ROOT = Path(__file__).resolve().parents[1]
NOTE = ROOT / "docs" / "research" / "round-0.3.2.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
API_DOCS = ROOT / "docs" / "API.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CHANGELOG_ARCHIVE = ROOT / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md"


def _row(
    trade_id: int,
    closed_ts: str | None,
    pnl: float | None,
    r_multiple: float | None = None,
    exit_reason: str = "target",
    symbol: str = "BTC",
    side: str = "long",
) -> dict:
    return {
        "id": trade_id,
        "symbol": symbol,
        "side": side,
        "opened_ts": (closed_ts or "")[:10] + "T00:00:00Z",
        "closed_ts": closed_ts,
        "pnl_net": pnl,
        "r_multiple": r_multiple,
        "exit_reason": exit_reason,
    }


def _journal(note: str = "", tags: list[str] | None = None) -> dict:
    return {"note": note, "tags": tags or [], "updated_ts": "2026-12-24T11:00:00Z"}


def test_digest_groups_notes_and_results_by_day_and_week() -> None:
    rows = [
        _row(1, "2026-12-24T10:00:00Z", 100.0, 2.0, "target"),
        _row(2, "2026-12-24T08:00:00Z", -50.0, -1.0, "stop", symbol="ETH", side="short"),
        _row(3, "2026-12-22T12:00:00Z", 25.0, 0.5, "target", symbol="SOL"),
        _row(4, "2026-12-20T12:00:00Z", 0.0, 0.0, "manual"),
        _row(5, "2026-12-21T00:00:00Z", 10.0, 1.0, "target"),
        _row(6, None, 999.0, 5.0),
    ]
    journal = {
        "1": _journal("clean breakout", ["breakout"]),
        "2": _journal("", ["early"]),
        "3": _journal("small win", ["breakout"]),
        "5": _journal("monday entry", []),
        "6": _journal("no close time", ["breakout"]),
    }
    body = build_journal_digest(rows, journal)

    assert [day["date"] for day in body["days"]] == [
        "2026-12-24",
        "2026-12-22",
        "2026-12-21",
        "2026-12-20",
    ]
    first = body["days"][0]
    assert first["trades"] == 2
    assert first["measured"] == 2
    assert first["wins"] == 1 and first["losses"] == 1 and first["flats"] == 0
    assert first["win_rate"] == pytest.approx(0.5)
    assert first["net_pnl"] == pytest.approx(50.0)
    assert first["avg_r"] == pytest.approx(0.5)
    assert first["notes"] == 1
    assert [entry["trade_id"] for entry in first["entries"]] == [1, 2]
    entry = first["entries"][0]
    assert entry["symbol"] == "BTC"
    assert entry["side"] == "long"
    assert entry["note"] == "clean breakout"
    assert entry["tags"] == ["breakout"]
    assert entry["r_multiple"] == pytest.approx(2.0)
    assert entry["pnl_net"] == pytest.approx(100.0)
    assert entry["exit_reason"] == "target"
    assert first["entries"][1]["note"] == ""
    assert first["entries"][1]["tags"] == ["early"]

    flat = body["days"][3]
    assert flat["trades"] == 1 and flat["flats"] == 1
    assert flat["win_rate"] == pytest.approx(0.0)
    assert flat["net_pnl"] == pytest.approx(0.0)
    assert flat["notes"] == 0 and flat["entries"] == []

    assert [(week["week_start"], week["week_end"]) for week in body["weeks"]] == [
        ("2026-12-21", "2026-12-27"),
        ("2026-12-14", "2026-12-20"),
    ]
    week = body["weeks"][0]
    assert week["trades"] == 4
    assert week["measured"] == 4
    assert week["wins"] == 3 and week["losses"] == 1
    assert week["win_rate"] == pytest.approx(0.75)
    assert week["net_pnl"] == pytest.approx(85.0)
    assert week["avg_r"] == pytest.approx(0.625)
    assert week["notes"] == 3
    assert body["weeks"][1]["trades"] == 1 and body["weeks"][1]["notes"] == 0

    totals = body["totals"]
    assert totals["trades"] == 5
    assert totals["measured"] == 5
    assert totals["wins"] == 3 and totals["losses"] == 1 and totals["flats"] == 1
    assert totals["win_rate"] == pytest.approx(0.6)
    assert totals["net_pnl"] == pytest.approx(85.0)
    assert totals["avg_r"] == pytest.approx(0.5)
    assert totals["journaled"] == 4
    assert totals["notes"] == 3

    assert [item["trade_id"] for item in body["entries"]] == [1, 2, 3, 5]
    groups = {group["tag"]: group for group in body["tags"]}
    assert set(groups) == {"breakout", "early"}
    assert groups["breakout"]["trades"] == 2
    assert groups["breakout"]["net_pnl"] == pytest.approx(125.0)
    assert groups["early"]["net_pnl"] == pytest.approx(-50.0)


def test_digest_weeks_run_monday_to_sunday() -> None:
    rows = [
        _row(1, "2026-12-20T23:59:59Z", 1.0, 0.1),  # Sunday
        _row(2, "2026-12-21T00:00:00Z", 2.0, 0.2),  # Monday
        _row(3, "2026-12-27T23:59:59Z", 3.0, 0.3),  # Sunday
        _row(4, "2026-12-28T00:00:00Z", 4.0, 0.4),  # Monday
        _row(5, "2027-01-03T12:00:00Z", 5.0, 0.5),  # Sunday, next year
    ]
    body = build_journal_digest(rows, {})
    weeks = {week["week_start"]: week for week in body["weeks"]}
    assert set(weeks) == {"2026-12-14", "2026-12-21", "2026-12-28"}
    assert weeks["2026-12-14"]["week_end"] == "2026-12-20"
    assert weeks["2026-12-14"]["trades"] == 1
    assert weeks["2026-12-21"]["week_end"] == "2026-12-27"
    assert weeks["2026-12-21"]["trades"] == 2
    assert weeks["2026-12-28"]["week_end"] == "2027-01-03"
    assert weeks["2026-12-28"]["trades"] == 2
    assert [week["week_start"] for week in body["weeks"]] == [
        "2026-12-28",
        "2026-12-21",
        "2026-12-14",
    ]


def test_digest_starts_empty() -> None:
    body = build_journal_digest([], {})
    assert body["entries"] == []
    assert body["days"] == []
    assert body["weeks"] == []
    assert body["tags"] == []
    totals = body["totals"]
    assert totals["trades"] == 0
    assert totals["measured"] == 0
    assert totals["journaled"] == 0
    assert totals["notes"] == 0
    assert totals["win_rate"] is None
    assert totals["net_pnl"] is None
    assert totals["avg_r"] is None


def test_digest_does_not_invent_a_win_rate_without_money() -> None:
    rows = [_row(1, "2026-12-24T10:00:00Z", None, None, "manual")]
    journal = {"1": _journal("watching", ["watch"])}
    body = build_journal_digest(rows, journal)
    day = body["days"][0]
    assert day["trades"] == 1
    assert day["measured"] == 0
    assert day["win_rate"] is None
    assert day["net_pnl"] is None
    assert day["avg_r"] is None
    assert day["notes"] == 1
    assert body["totals"]["measured"] == 0
    assert body["totals"]["win_rate"] is None
    assert body["totals"]["journaled"] == 1
    assert body["entries"][0]["pnl_net"] is None
    assert body["entries"][0]["r_multiple"] is None


def test_digest_ignores_a_cleared_or_empty_entry() -> None:
    rows = [_row(1, "2026-12-24T10:00:00Z", 10.0, 1.0)]
    body = build_journal_digest(rows, {"1": _journal("", [])})
    assert body["totals"]["journaled"] == 0
    assert body["totals"]["notes"] == 0
    assert body["entries"] == []
    assert body["days"][0]["notes"] == 0
    assert body["weeks"][0]["notes"] == 0


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "digest.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, pnl: float, closed_ts: str, r_multiple: float = 1.0, symbol: str = "BTC") -> int:
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side="long",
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


def test_digest_endpoint_returns_days_weeks_and_entries(pair) -> None:
    client, engine = pair
    first = _trade(engine.store, 10.0, "2026-12-24T10:00:00Z", 2.0)
    second = _trade(engine.store, -4.0, "2026-12-24T08:00:00Z", -1.0, symbol="ETH")
    third = _trade(engine.store, 6.0, "2026-12-22T10:00:00Z", 1.0, symbol="SOL")
    client.put(f"/api/journal/{first}", json={"note": "breakout", "tags": ["fomo", "breakout"]})
    client.put(f"/api/journal/{second}", json={"note": "late entry", "tags": ["fomo"]})
    client.put(f"/api/journal/{third}", json={"note": "clean plan", "tags": []})

    body = client.get("/api/journal/digest").json()
    assert body["start"] is None and body["end"] is None
    assert body["totals"]["trades"] == 3
    assert body["totals"]["journaled"] == 3
    assert body["totals"]["notes"] == 3
    assert body["totals"]["net_pnl"] == pytest.approx(12.0)
    assert body["totals"]["win_rate"] == pytest.approx(0.6667, abs=1e-4)
    assert [day["date"] for day in body["days"]] == ["2026-12-24", "2026-12-22"]
    assert body["days"][0]["trades"] == 2
    assert body["days"][0]["notes"] == 2
    assert body["days"][0]["net_pnl"] == pytest.approx(6.0)
    assert [entry["trade_id"] for entry in body["days"][0]["entries"]] == [first, second]
    assert body["days"][0]["entries"][0]["note"] == "breakout"
    assert body["days"][0]["entries"][0]["tags"] == ["fomo", "breakout"]
    assert body["days"][1]["entries"][0]["note"] == "clean plan"
    assert body["days"][1]["entries"][0]["tags"] == []
    assert len(body["weeks"]) == 1
    assert body["weeks"][0]["week_start"] == "2026-12-21"
    assert body["weeks"][0]["week_end"] == "2026-12-27"
    assert body["weeks"][0]["trades"] == 3
    assert body["weeks"][0]["notes"] == 3
    groups = {group["tag"]: group for group in body["tags"]}
    assert set(groups) == {"fomo", "breakout"}
    assert groups["fomo"]["trades"] == 2

    ranged = client.get("/api/journal/digest?start=2026-12-23&end=2026-12-31").json()
    assert ranged["start"].startswith("2026-12-23")
    assert ranged["end"].startswith("2026-12-31")
    assert ranged["totals"]["trades"] == 2
    assert [day["date"] for day in ranged["days"]] == ["2026-12-24"]
    assert len(ranged["weeks"]) == 1

    assert client.get("/api/journal/digest?start=2026-12-10&end=2026-12-01").status_code == 422
    assert client.get("/api/journal/digest?start=nope").status_code == 422


def test_digest_endpoint_starts_empty(pair) -> None:
    client, _ = pair
    body = client.get("/api/journal/digest").json()
    assert body["entries"] == []
    assert body["days"] == []
    assert body["weeks"] == []
    assert body["tags"] == []
    assert body["totals"]["trades"] == 0
    assert body["totals"]["journaled"] == 0


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    assert NOTE.is_file()
    note = NOTE.read_text(encoding="utf-8")
    assert "Round 0.3.2" in note
    assert "journal digest" in note.lower()
    index = DOCS_INDEX.read_text(encoding="utf-8")
    assert "round-0.3.2.md" in index
    api_docs = API_DOCS.read_text(encoding="utf-8")
    assert "`/journal/digest`" in api_docs
    changelog = CHANGELOG.read_text(encoding="utf-8") + CHANGELOG_ARCHIVE.read_text(encoding="utf-8")
    assert "## 0.3.2 - " in changelog
    assert "round-0.3.2" in changelog
