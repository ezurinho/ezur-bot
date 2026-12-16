"""Journal insights, markdown export and the monthly P&L calendar."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.journal_insights import (
    build_journal_insights,
    journal_markdown,
    month_bounds,
    month_calendar,
    normalize_tag,
    parse_month,
    rename_tag_in_tags,
)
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
        db_path=tmp_path / "insights.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(
    store,
    pnl: float,
    exit_reason: str = "target",
    closed_ts: str = "2026-12-15T10:01:00Z",
    r_multiple: float | None = 1.0,
) -> int:
    opened = closed_ts[:10] + "T09:50:00Z"
    return store.insert_trade(
        TradeRecord(
            symbol="BTC",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=100.0 + pnl,
            opened_ts=opened,
            closed_ts=closed_ts,
            pnl_gross=pnl,
            pnl_net=pnl,
            fees=0.0,
            exit_reason=exit_reason,
            mode="paper",
            r_multiple=r_multiple,
        )
    )


def test_insights_starts_empty(pair):
    client, _ = pair
    body = client.get("/api/journal/insights").json()
    assert body["journaled"] == 0
    assert body["groups"] == []
    assert body["untagged"]["trades"] == 0
    assert body["untagged"]["tag"] == "untagged"


def test_insights_group_by_tag_and_untagged(pair):
    client, engine = pair
    first = _trade(engine.store, 10.0, "target", r_multiple=2.0)
    second = _trade(engine.store, -4.0, "stop", r_multiple=-1.0)
    third = _trade(engine.store, 6.0, "manual", r_multiple=1.0)
    fourth = _trade(engine.store, 100.0, "target")  # never journaled
    client.put(f"/api/journal/{first}", json={"note": "breakout", "tags": ["fomo", "breakout"]})
    client.put(f"/api/journal/{second}", json={"note": "late entry", "tags": ["fomo"]})
    client.put(f"/api/journal/{third}", json={"note": "clean plan", "tags": []})
    assert client.get("/api/journal/insights").json()["journaled"] == 3

    body = client.get("/api/journal/insights").json()
    assert body["journaled"] == 3
    groups = {item["tag"]: item for item in body["groups"]}
    assert set(groups) == {"fomo", "breakout"}
    fomo = groups["fomo"]
    assert fomo["trades"] == 2
    assert fomo["wins"] == 1 and fomo["losses"] == 1
    assert fomo["win_rate"] == pytest.approx(0.5)
    assert fomo["net_pnl"] == pytest.approx(6.0)
    assert fomo["expectancy"] == pytest.approx(3.0)
    assert fomo["avg_r"] == pytest.approx(0.5)
    assert groups["breakout"]["trades"] == 1
    assert groups["breakout"]["net_pnl"] == pytest.approx(10.0)
    untagged = body["untagged"]
    assert untagged["trades"] == 1
    assert untagged["net_pnl"] == pytest.approx(6.0)
    assert untagged["win_rate"] == pytest.approx(1.0)
    assert body["groups"][0]["tag"] == "breakout"
    assert fourth not in {first, second, third}


def test_insights_respect_the_date_range(pair):
    client, engine = pair
    inside = _trade(engine.store, 5.0, closed_ts="2026-12-15T10:00:00Z")
    outside = _trade(engine.store, 50.0, closed_ts="2026-11-30T10:00:00Z")
    client.put(f"/api/journal/{inside}", json={"note": "a", "tags": ["fomo"]})
    client.put(f"/api/journal/{outside}", json={"note": "b", "tags": ["fomo"]})
    body = client.get("/api/journal/insights?start=2026-12-01&end=2026-12-31").json()
    assert body["journaled"] == 1
    assert body["groups"][0]["net_pnl"] == pytest.approx(5.0)
    bad = client.get("/api/journal/insights?start=2026-12-10&end=2026-12-01")
    assert bad.status_code == 422
    assert client.get("/api/journal/insights?start=nope").status_code == 422


def test_insights_do_not_invent_a_win_rate_without_money():
    rows = [{"id": 1, "pnl_net": None, "r_multiple": None}]
    journal = {"1": {"note": "watching", "tags": ["watch"]}}
    body = build_journal_insights(rows, journal)
    group = body["groups"][0]
    assert group["trades"] == 1
    assert group["measured"] == 0
    assert group["win_rate"] is None
    assert group["net_pnl"] is None
    assert group["avg_r"] is None


def test_markdown_export_carries_summary_and_entries(pair):
    client, engine = pair
    first = _trade(engine.store, 10.0, "target", closed_ts="2026-12-15T10:00:00Z")
    second = _trade(engine.store, -4.0, "stop", closed_ts="2026-12-14T10:00:00Z")
    _trade(engine.store, 22.0, "target", closed_ts="2026-12-13T10:00:00Z")  # no journal
    client.put(f"/api/journal/{first}", json={"note": "clean breakout", "tags": ["fomo"]})
    client.put(f"/api/journal/{second}", json={"note": "sold early", "tags": ["early"]})

    response = client.get("/api/journal/export.md")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/markdown")
    body = response.text
    assert body.startswith("# ezur bot journal\n")
    assert "Journaled trades: 2." in body
    assert "| fomo | 1 | 100.0% | +10.0 | 1.0 |" in body
    assert "### 2026-12-15 10:00 · long BTC · +10.0" in body
    assert "note: clean breakout" in body
    assert "tags: fomo" in body
    assert "note: sold early" in body
    assert "22.0" not in body
    assert body.rstrip().endswith("made by ezur")


def test_markdown_export_empty_is_honest(pair):
    client, _ = pair
    body = client.get("/api/journal/export.md").text
    assert "Journaled trades: 0." in body
    assert "No tagged trades yet." in body
    assert "No journal entries yet." in body


def test_markdown_export_range_validation(pair):
    client, _ = pair
    assert client.get("/api/journal/export.md?start=bad").status_code == 422
    assert client.get("/api/journal/export.md?start=2026-12-10&end=2026-12-01").status_code == 422
    markdown = journal_markdown([], {}, "2026-12-01", "2026-12-31")
    assert "Range: from 2026-12-01 to 2026-12-31." in markdown


def test_parse_month_and_bounds():
    assert parse_month(None) == parse_month("")
    assert parse_month("2026-02") == "2026-02"
    assert month_bounds("2026-12") == (
        "2026-12-01T00:00:00+00:00",
        "2027-01-01T00:00:00+00:00",
    )
    assert month_bounds("2026-02")[1] == "2026-03-01T00:00:00+00:00"
    for bad in ("2026-13", "2026-00", "2026-1", "26-12", "abcd-ef", "2026/12"):
        with pytest.raises(ValueError):
            parse_month(bad)


def test_calendar_groups_by_day_and_counts_measured():
    rows = [
        {"closed_ts": "2026-12-15T10:00:00Z", "pnl_net": 5.0},
        {"closed_ts": "2026-12-15T11:00:00Z", "pnl_net": -2.0},
        {"closed_ts": "2026-12-15T12:00:00Z", "pnl_net": None},
        {"closed_ts": "2026-12-01T00:00:00Z", "pnl_net": 0.0},
        {"closed_ts": "2026-11-30T23:59:59Z", "pnl_net": 99.0},
    ]
    body = month_calendar(rows, "2026-12")
    assert body["month"] == "2026-12"
    assert [day["date"] for day in body["days"]] == ["2026-12-01", "2026-12-15"]
    first, last = body["days"]
    assert first["trades"] == 1 and first["net_pnl"] == 0.0
    assert last["trades"] == 3
    assert last["measured"] == 2
    assert last["wins"] == 1 and last["losses"] == 1
    assert last["net_pnl"] == pytest.approx(3.0)


def test_calendar_endpoint(pair):
    client, engine = pair
    _trade(engine.store, 5.0, closed_ts="2026-12-15T10:00:00Z")
    _trade(engine.store, -2.0, "stop", closed_ts="2026-12-16T10:00:00Z")
    _trade(engine.store, 30.0, closed_ts="2026-11-30T10:00:00Z")
    body = client.get("/api/stats/calendar?month=2026-12").json()
    assert body["month"] == "2026-12"
    assert body["days"] == [
        {"date": "2026-12-15", "trades": 1, "measured": 1, "wins": 1, "losses": 0, "net_pnl": 5.0},
        {"date": "2026-12-16", "trades": 1, "measured": 1, "wins": 0, "losses": 1, "net_pnl": -2.0},
    ]
    default = client.get("/api/stats/calendar").json()
    assert len(default["month"]) == 7
    assert client.get("/api/stats/calendar?month=2026-13").status_code == 422
    assert client.get("/api/stats/calendar?month=bad").status_code == 422


def test_normalize_tag_trims_lowers_and_refuses_bad_names():
    assert normalize_tag("  FOMO ") == "fomo"
    assert normalize_tag("break out") == "break out"
    assert normalize_tag("x" * 24) == "x" * 24
    with pytest.raises(ValueError, match="empty"):
        normalize_tag("   ")
    with pytest.raises(ValueError, match="at most 24"):
        normalize_tag("x" * 25)


def test_rename_tag_in_tags_merges_and_keeps_order():
    # A plain rename keeps position and the other tags.
    assert rename_tag_in_tags(["fomo", "late"], "fomo", "fear") == ["fear", "late"]
    # Renaming into a tag already present merges the two, leaving one entry.
    assert rename_tag_in_tags(["fomo", "late"], "fomo", "late") == ["late"]
    assert rename_tag_in_tags(["late", "fomo"], "fomo", "late") == ["late"]
    # A tag that is not there leaves the list untouched.
    assert rename_tag_in_tags(["fomo", "late"], "other", "fear") == ["fomo", "late"]
    assert rename_tag_in_tags([], "fomo", "fear") == []


def test_tag_rename_endpoint_rewrites_every_entry(pair):
    client, engine = pair
    first = _trade(engine.store, 10.0, closed_ts="2026-12-15T10:00:00Z")
    second = _trade(engine.store, -4.0, "stop", closed_ts="2026-12-14T10:00:00Z")
    third = _trade(engine.store, 6.0, "manual", closed_ts="2026-12-13T10:00:00Z")
    client.put(f"/api/journal/{first}", json={"note": "a", "tags": ["fomo", "late"]})
    client.put(f"/api/journal/{second}", json={"note": "b", "tags": ["fomo"]})
    client.put(f"/api/journal/{third}", json={"note": "c", "tags": ["plan"]})
    before = client.get("/api/journal").json()["entries"]

    body = client.post("/api/journal/tags/rename", json={"from": "FOMO", "to": " Fear "}).json()
    assert body == {"from": "fomo", "to": "fear", "updated": 2}
    entries = client.get("/api/journal").json()["entries"]
    assert entries[str(first)]["tags"] == ["fear", "late"]
    assert entries[str(second)]["tags"] == ["fear"]
    # The note survives and the untagged-by-rename entry keeps its tag and timestamp.
    assert entries[str(first)]["note"] == "a"
    assert entries[str(third)]["tags"] == ["plan"]
    assert entries[str(third)]["updated_ts"] == before[str(third)]["updated_ts"]

    # Insights and the markdown export read the new name, and the old one is gone.
    tags = {group["tag"] for group in client.get("/api/journal/insights").json()["groups"]}
    assert tags == {"fear", "late", "plan"}
    markdown = client.get("/api/journal/export.md").text
    assert "| fear | 2 |" in markdown
    assert "| fomo |" not in markdown


def test_tag_rename_merges_into_an_existing_tag(pair):
    client, engine = pair
    trade = _trade(engine.store, 5.0)
    client.put(f"/api/journal/{trade}", json={"note": "x", "tags": ["fomo", "late", "plan"]})

    body = client.post("/api/journal/tags/rename", json={"from": "fomo", "to": "late"}).json()
    assert body["updated"] == 1
    entry = client.get("/api/journal").json()["entries"][str(trade)]
    assert entry["tags"] == ["late", "plan"]
    groups = client.get("/api/journal/insights").json()["groups"]
    assert {group["tag"] for group in groups} == {"late", "plan"}


def test_tag_rename_of_an_absent_tag_changes_nothing(pair):
    client, engine = pair
    trade = _trade(engine.store, 5.0)
    client.put(f"/api/journal/{trade}", json={"note": "x", "tags": ["fomo"]})
    before = client.get("/api/journal").json()["entries"]

    body = client.post("/api/journal/tags/rename", json={"from": "ghost", "to": "fear"}).json()
    assert body == {"from": "ghost", "to": "fear", "updated": 0}
    assert client.get("/api/journal").json()["entries"] == before


def test_tag_rename_validates_both_names(pair):
    client, _ = pair
    assert client.post("/api/journal/tags/rename", json={"from": "fomo", "to": "fomo"}).status_code == 422
    assert client.post("/api/journal/tags/rename", json={"from": "fomo", "to": "  "}).status_code == 422
    assert client.post("/api/journal/tags/rename", json={"from": "", "to": "fear"}).status_code == 422
    assert (
        client.post("/api/journal/tags/rename", json={"from": "fomo", "to": "x" * 25}).status_code
        == 422
    )
    assert client.post("/api/journal/tags/rename", json={"from": "fomo"}).status_code == 422
