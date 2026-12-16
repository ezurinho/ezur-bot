"""Analytics summary CSV: the pure rules and the API route."""

from __future__ import annotations

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.stats_export import SUMMARY_COLUMNS, summary_csv, summary_rows


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "summary.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, pnl: float, closed_ts: str, side: str = "long") -> int:
    opened = closed_ts[:10] + "T00:00:00Z"
    return store.insert_trade(
        TradeRecord(
            symbol="BTC",
            side=side,
            units=1,
            entry_price=100.0,
            exit_price=100.0 + pnl,
            opened_ts=opened,
            closed_ts=closed_ts,
            pnl_gross=pnl,
            pnl_net=pnl,
            fees=0.0,
            exit_reason="target" if pnl > 0 else "stop",
            mode="paper",
            r_multiple=1.0 if pnl > 0 else -1.0,
        )
    )


def _row(pnl, closed_ts, trade_id=1, side="long", opened_ts=None):
    return {
        "id": trade_id,
        "pnl_net": pnl,
        "r_multiple": 1.0 if pnl and pnl > 0 else -1.0,
        "closed_ts": closed_ts,
        "opened_ts": opened_ts if opened_ts is not None else closed_ts[:10] + "T00:00:00Z",
        "side": side,
    }


def _parse(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def test_empty_history_is_one_overall_row_with_empty_ratios():
    rows = _parse(summary_csv([], {}))
    assert list(rows[0].keys()) == list(SUMMARY_COLUMNS)
    assert len(rows) == 1
    assert rows[0]["section"] == "overall"
    assert rows[0]["key"] == "all"
    assert rows[0]["trades"] == "0"
    assert rows[0]["win_rate"] == ""
    assert rows[0]["profit_factor"] == ""
    assert rows[0]["net_pnl"] == ""


def test_sections_cut_by_side_weekday_hour_month_and_hold():
    rows = [
        # The upper bound belongs to the band: 30m is 15m_1h, 4h is 1h_4h.
        _row(3.0, "2026-12-15T10:00:00Z", 1, "long", "2026-12-15T09:30:00Z"),  # 30m
        _row(-1.0, "2026-12-15T11:00:00Z", 2, "short", "2026-12-15T07:00:00Z"),  # 4h
        _row(2.0, "2026-12-16T10:00:00Z", 3, "long", "2026-12-16T06:00:00Z"),  # 4h
    ]
    lines = summary_rows(rows, {})
    sections = [(line["section"], line["key"]) for line in lines]
    assert sections[0] == ("overall", "all")
    assert ("side", "long") in sections and ("side", "short") in sections
    # 15 Dec 2026 is a Tuesday, 16 Dec a Wednesday.
    assert ("weekday", "Tue") in sections and ("weekday", "Wed") in sections
    assert ("hour", "10:00") in sections and ("hour", "11:00") in sections
    assert ("month", "2026-12") in sections
    assert ("hold", "15m_1h") in sections and ("hold", "1h_4h") in sections
    by_key = {(line["section"], line["key"]): line for line in lines}
    overall = by_key[("overall", "all")]
    assert overall["trades"] == 3
    assert overall["wins"] == 2
    assert overall["losses"] == 1
    assert overall["net_pnl"] == 4.0
    assert overall["profit_factor"] == 5.0
    assert overall["win_rate"] == 0.6667
    assert by_key[("side", "long")]["trades"] == 2
    assert by_key[("side", "short")]["profit_factor"] == 0.0
    # A group with wins and no losses has no finite ratio: an empty cell.
    assert by_key[("weekday", "Wed")]["profit_factor"] == ""
    assert by_key[("weekday", "Tue")]["trades"] == 2
    assert by_key[("hour", "10:00")]["wins"] == 2
    assert by_key[("hold", "1h_4h")]["trades"] == 2
    # A weekday with no close is not printed.
    assert ("weekday", "Mon") not in by_key


def test_tag_rows_come_from_the_journal_and_count_each_tag():
    rows = [_row(2.0, "2026-12-15T10:00:00Z", 1), _row(-1.0, "2026-12-16T10:00:00Z", 2)]
    journal = {
        "1": {"note": "", "tags": ["breakout", "fomo"]},
        "2": {"note": "", "tags": ["fomo"]},
    }
    lines = [line for line in summary_rows(rows, journal) if line["section"] == "tag"]
    assert [line["key"] for line in lines] == ["breakout", "fomo"]
    fomo = lines[1]
    assert fomo["trades"] == 2
    assert fomo["wins"] == 1
    assert fomo["net_pnl"] == 1.0


def test_a_negative_duration_is_left_out_of_the_hold_bands():
    rows = [
        _row(1.0, "2026-12-15T10:00:00Z", 1, opened_ts="2026-12-15T11:00:00Z"),
        _row(1.0, "2026-12-15T10:00:00Z", 2, opened_ts="not-a-timestamp"),
    ]
    lines = [line for line in summary_rows(rows, {}) if line["section"] == "hold"]
    assert lines == []
    overall = summary_rows(rows, {})[0]
    assert overall["trades"] == 2


def test_missing_prices_do_not_invent_a_ratio():
    rows = [_row(None, "2026-12-15T10:00:00Z", 1)]
    overall = summary_rows(rows, {})[0]
    assert overall["trades"] == 1
    assert overall["measured"] == 0
    assert overall["win_rate"] == ""
    assert overall["net_pnl"] == ""


def test_the_csv_is_byte_identical_between_calls():
    rows = [
        _row(3.0, "2026-12-15T10:00:00Z", 1, "long"),
        _row(-1.0, "2026-12-16T10:00:00Z", 2, "short"),
    ]
    journal = {"1": {"note": "", "tags": ["breakout"]}}
    first = summary_csv(rows, journal)
    second = summary_csv(list(reversed(rows)), journal)
    assert first == second
    assert "\r" not in first
    assert first.endswith("\n")


def test_summary_endpoint_serves_csv_and_respects_the_range(pair):
    client, engine = pair
    store = engine.store
    first = _trade(store, 2.0, "2026-12-15T10:00:00Z", "long")
    _trade(store, -1.0, "2026-12-16T10:00:00Z", "short")
    store.save_journal_entry(first, "", ["breakout"])
    response = client.get("/api/stats/summary.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = _parse(response.text)
    assert lines[0]["section"] == "overall"
    assert lines[0]["trades"] == "2"
    assert any(line["section"] == "tag" and line["key"] == "breakout" for line in lines)
    ranged = _parse(client.get(
        "/api/stats/summary.csv?start=2026-12-16T00:00:00Z&end=2026-12-17T00:00:00Z"
    ).text)
    assert ranged[0]["trades"] == "1"
    assert ranged[0]["net_pnl"] == "-1.0"
    assert client.get(
        "/api/stats/summary.csv?start=2026-12-17T00:00:00Z&end=2026-12-16T00:00:00Z"
    ).status_code == 422
