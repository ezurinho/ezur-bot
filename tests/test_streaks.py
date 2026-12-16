"""Streaks and behaviour: the pure rules and the API route."""

from __future__ import annotations

import json
import random

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.models import TradeRecord
from server.streaks import build_streak_summary


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "streaks.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine
    client.__exit__(None, None, None)


def _trade(store, pnl: float, closed_ts: str) -> int:
    opened = closed_ts[:10] + "T00:00:00Z"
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
            exit_reason="target" if pnl > 0 else "stop",
            mode="paper",
            r_multiple=1.0 if pnl > 0 else -1.0,
        )
    )


def _row(pnl, closed_ts, trade_id=1):
    return {"id": trade_id, "pnl_net": pnl, "closed_ts": closed_ts}


def test_empty_history_invents_nothing():
    summary = build_streak_summary([])
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["current"] == {"kind": "none", "count": 0, "started_ts": None}
    assert summary["longest_win"]["count"] == 0
    assert summary["longest_loss"]["count"] == 0
    for key in ("after_loss", "after_win", "after_two_losses"):
        assert summary[key] == {"trades": 0, "wins": 0, "win_rate": None}
    assert summary["first_ts"] is None
    assert summary["last_ts"] is None


def test_longest_and_current_streaks_keep_their_dates():
    rows = [
        _row(1.0, "2026-12-10T10:00:00Z", 1),
        _row(2.0, "2026-12-11T10:00:00Z", 2),
        _row(3.0, "2026-12-12T10:00:00Z", 3),
        _row(-1.0, "2026-12-13T10:00:00Z", 4),
        _row(-2.0, "2026-12-14T10:00:00Z", 5),
    ]
    summary = build_streak_summary(rows)
    assert summary["longest_win"] == {
        "count": 3,
        "started_ts": "2026-12-10T10:00:00Z",
        "ended_ts": "2026-12-12T10:00:00Z",
    }
    assert summary["longest_loss"] == {
        "count": 2,
        "started_ts": "2026-12-13T10:00:00Z",
        "ended_ts": "2026-12-14T10:00:00Z",
    }
    assert summary["current"] == {
        "kind": "loss",
        "count": 2,
        "started_ts": "2026-12-13T10:00:00Z",
    }
    assert summary["first_ts"] == "2026-12-10T10:00:00Z"
    assert summary["last_ts"] == "2026-12-14T10:00:00Z"


def test_order_of_the_rows_does_not_change_the_answer():
    rows = [
        _row(1.0, "2026-12-10T10:00:00Z", 1),
        _row(-1.0, "2026-12-11T10:00:00Z", 2),
        _row(-1.0, "2026-12-12T10:00:00Z", 3),
        _row(4.0, "2026-12-13T10:00:00Z", 4),
        _row(5.0, "2026-12-14T10:00:00Z", 5),
    ]
    expected = build_streak_summary(rows)
    shuffled = list(rows)
    random.Random(7).shuffle(shuffled)
    assert build_streak_summary(shuffled) == expected
    # The store hands rows newest first; the summary still reads oldest first.
    assert build_streak_summary(list(reversed(rows))) == expected
    assert expected["current"] == {
        "kind": "win",
        "count": 2,
        "started_ts": "2026-12-13T10:00:00Z",
    }
    assert expected["longest_loss"]["count"] == 2


def test_after_loss_win_rate_and_two_losses():
    rows = [
        _row(-1.0, "2026-12-10T10:00:00Z", 1),
        _row(1.0, "2026-12-11T10:00:00Z", 2),
        _row(-1.0, "2026-12-12T10:00:00Z", 3),
        _row(-1.0, "2026-12-13T10:00:00Z", 4),
        _row(2.0, "2026-12-14T10:00:00Z", 5),
        _row(2.0, "2026-12-15T10:00:00Z", 6),
    ]
    summary = build_streak_summary(rows)
    # After a loss: closes 2, 3 and 5 -> two wins (2 and 5) of three.
    assert summary["after_loss"] == {"trades": 3, "wins": 2, "win_rate": 0.6667}
    # After two losses in a row: only close 5 follows 3 and 4.
    assert summary["after_two_losses"] == {"trades": 1, "wins": 1, "win_rate": 1.0}
    # After a win: closes 3, 6 -> close 6 won, close 3 lost.
    assert summary["after_win"] == {"trades": 2, "wins": 1, "win_rate": 0.5}


def test_flat_breaks_the_streak_and_stays_out_of_the_sample():
    rows = [
        _row(1.0, "2026-12-10T10:00:00Z", 1),
        _row(0.0, "2026-12-11T10:00:00Z", 2),
        _row(1.0, "2026-12-12T10:00:00Z", 3),
    ]
    summary = build_streak_summary(rows)
    assert summary["measured"] == 2
    assert summary["flats"] == 1
    assert summary["longest_win"]["count"] == 1
    assert summary["current"] == {
        "kind": "win",
        "count": 1,
        "started_ts": "2026-12-12T10:00:00Z",
    }
    # The flat is dropped from the sample, so the second win follows the first.
    assert summary["after_win"] == {"trades": 1, "wins": 1, "win_rate": 1.0}


def test_a_flat_as_the_last_close_ends_the_current_streak():
    rows = [
        _row(-1.0, "2026-12-10T10:00:00Z", 1),
        _row(0.0, "2026-12-11T10:00:00Z", 2),
    ]
    summary = build_streak_summary(rows)
    assert summary["current"] == {"kind": "none", "count": 0, "started_ts": None}
    assert summary["longest_loss"]["count"] == 1


def test_unmeasured_closes_are_skipped_and_counted():
    rows = [
        _row(1.0, "2026-12-10T10:00:00Z", 1),
        _row(None, "2026-12-11T10:00:00Z", 2),
        _row(float("nan"), "2026-12-12T10:00:00Z", 3),
        _row(True, "2026-12-13T10:00:00Z", 4),
        _row(1.0, "2026-12-14T10:00:00Z", 5),
    ]
    summary = build_streak_summary(rows)
    assert summary["trades"] == 5
    assert summary["unmeasured"] == 3
    assert summary["measured"] == 2
    assert summary["longest_win"]["count"] == 2
    assert summary["after_win"] == {"trades": 1, "wins": 1, "win_rate": 1.0}


def test_streaks_endpoint_returns_the_summary(pair):
    client, engine = pair
    store = engine.store
    assert client.get("/api/stats/streaks").json()["current"]["kind"] == "none"
    for index, pnl in enumerate((1.5, -1.0, -1.0, 2.0)):
        _trade(store, pnl, f"2026-12-1{index + 1}T10:00:00Z")
    payload = client.get("/api/stats/streaks").json()
    assert payload["trades"] == 4
    assert payload["measured"] == 4
    assert payload["current"]["kind"] == "win"
    assert payload["longest_loss"]["count"] == 2
    assert payload["after_loss"]["trades"] == 2
    assert payload["after_two_losses"] == {"trades": 1, "wins": 1, "win_rate": 1.0}
