"""Profit capture: the pure rules and the API route."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.capture import MIN_CAPTURE_SAMPLE, build_capture_summary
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
        db_path=tmp_path / "capture.db",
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
        )
    )


def test_empty_history_is_zero_and_not_ready():
    summary = build_capture_summary([])
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["wins"] == 0 and summary["losses"] == 0
    assert summary["gross_profit"] == 0.0
    assert summary["net_pnl"] is None
    assert summary["rows"] == []
    assert summary["rows_total"] == 0
    for key in ("1", "3", "5"):
        assert summary["top"][key] == {
            "sum": 0.0,
            "count": 0,
            "share_pct": None,
            "without_pnl": None,
        }
    assert summary["ready"] is False


def test_capture_matches_hand_computed_values():
    # Winners 200, 100, 60, 40; losers -50, -80. Gross profit 400, net 270.
    rows = [
        {
            "id": 1,
            "pnl_net": 100.0,
            "closed_ts": "2026-01-01T10:00:00Z",
            "exit_reason": "target",
        },
        {
            "id": 2,
            "pnl_net": -50.0,
            "closed_ts": "2026-01-02T10:00:00Z",
            "exit_reason": "stop",
        },
        {
            "id": 3,
            "pnl_net": 200.0,
            "closed_ts": "2026-01-03T10:00:00Z",
            "exit_reason": "target",
        },
        {
            "id": 4,
            "pnl_net": -80.0,
            "closed_ts": "2026-01-04T10:00:00Z",
            "exit_reason": "stop",
        },
        {
            "id": 5,
            "pnl_net": 60.0,
            "closed_ts": "2026-01-05T10:00:00Z",
            "exit_reason": "trail",
        },
        {
            "id": 6,
            "pnl_net": 40.0,
            "closed_ts": "2026-01-06T10:00:00Z",
            "exit_reason": "target",
        },
    ]
    summary = build_capture_summary(rows)
    assert summary["measured"] == 6
    assert summary["wins"] == 4 and summary["losses"] == 2
    assert summary["gross_profit"] == 400.0
    assert summary["gross_loss"] == 130.0
    assert summary["net_pnl"] == 270.0
    assert summary["top"]["1"] == {
        "sum": 200.0,
        "count": 1,
        "share_pct": 50.0,
        "without_pnl": 70.0,
    }
    assert summary["top"]["3"] == {
        "sum": 360.0,
        "count": 3,
        "share_pct": 90.0,
        "without_pnl": -90.0,
    }
    # Only four winners exist: the top five is the sum of those four.
    assert summary["top"]["5"] == {
        "sum": 400.0,
        "count": 4,
        "share_pct": 100.0,
        "without_pnl": -130.0,
    }
    ranked = [row["pnl_net"] for row in summary["rows"]]
    assert ranked == [200.0, 100.0, 60.0, 40.0]
    assert [row["rank"] for row in summary["rows"]] == [1, 2, 3, 4]
    assert summary["rows"][0]["share_pct"] == 50.0
    assert summary["rows"][0]["cumulative_pct"] == 50.0
    assert summary["rows"][1]["cumulative_pct"] == 75.0
    assert summary["rows"][3]["cumulative_pct"] == 100.0
    assert summary["rows"][0]["date"] == "2026-01-03"
    assert summary["rows"][0]["exit_reason"] == "target"
    assert summary["rows_total"] == 4


def test_limit_trims_the_rows_but_not_the_top_figures():
    rows = [
        {"id": i, "pnl_net": float(i), "closed_ts": f"2026-02-{i:02d}T10:00:00Z"}
        for i in range(1, 8)
    ]
    summary = build_capture_summary(rows, limit=2)
    assert [row["pnl_net"] for row in summary["rows"]] == [7.0, 6.0]
    assert summary["rows_total"] == 7
    assert summary["top"]["3"]["sum"] == 18.0
    assert summary["top"]["5"]["sum"] == 25.0


def test_junk_rows_are_counted_never_invented():
    rows = [
        {"id": 1, "pnl_net": None, "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": "bad", "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 3, "pnl_net": float("nan"), "closed_ts": "2026-01-03T10:00:00Z"},
        {"id": 4, "pnl_net": True, "closed_ts": "2026-01-04T10:00:00Z"},
        {"id": 5, "pnl_net": 25.0, "closed_ts": "2026-01-05T10:00:00Z"},
        "not a row",
    ]
    summary = build_capture_summary(rows)
    assert summary["trades"] == 6
    assert summary["measured"] == 1
    assert summary["unmeasured"] == 5
    assert summary["gross_profit"] == 25.0
    assert summary["top"]["1"]["share_pct"] == 100.0
    assert summary["top"]["1"]["without_pnl"] == 0.0
    assert summary["rows_total"] == 1


def test_no_winners_means_no_share():
    rows = [
        {"id": 1, "pnl_net": -10.0, "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 2, "pnl_net": 0.0, "closed_ts": "2026-01-02T10:00:00Z"},
    ]
    summary = build_capture_summary(rows)
    assert summary["wins"] == 0
    assert summary["gross_profit"] == 0.0
    assert summary["top"]["1"]["share_pct"] is None
    assert summary["top"]["1"]["without_pnl"] == -10.0
    assert summary["rows"] == []


def test_order_does_not_change_the_answer():
    rows = [
        {"id": 2, "pnl_net": -5.0, "closed_ts": "2026-01-02T10:00:00Z"},
        {"id": 1, "pnl_net": 30.0, "closed_ts": "2026-01-01T10:00:00Z"},
        {"id": 3, "pnl_net": 10.0, "closed_ts": "2026-01-01T10:00:00Z"},
    ]
    first = build_capture_summary(rows)
    second = build_capture_summary(list(reversed(rows)))
    assert first == second


def test_ready_needs_the_minimum_sample():
    small = [
        {
            "id": i,
            "pnl_net": 5.0 if i % 2 else -2.0,
            "closed_ts": f"2026-03-{i:02d}T10:00:00Z",
        }
        for i in range(1, MIN_CAPTURE_SAMPLE)
    ]
    assert build_capture_summary(small)["ready"] is False
    ready = [
        {
            "id": i,
            "pnl_net": 5.0 if i % 2 else -2.0,
            "closed_ts": f"2026-03-{i:02d}T10:00:00Z",
        }
        for i in range(1, MIN_CAPTURE_SAMPLE + 1)
    ]
    assert build_capture_summary(ready)["ready"] is True


def test_capture_endpoint_returns_the_summary(pair):
    client, engine = pair
    empty = client.get("/api/stats/capture")
    assert empty.status_code == 200
    assert empty.json()["trades"] == 0
    assert empty.json()["ready"] is False
    store = engine.store
    for i, pnl in enumerate([100.0, -50.0, 200.0, -80.0, 60.0], start=1):
        _trade(store, pnl, f"2026-01-0{i}T10:00:00Z")
    payload = client.get("/api/stats/capture").json()
    assert payload["trades"] == 5
    assert payload["wins"] == 3 and payload["losses"] == 2
    assert payload["gross_profit"] == 360.0
    assert payload["net_pnl"] == 230.0
    assert payload["top"]["1"]["sum"] == 200.0
    assert payload["top"]["1"]["share_pct"] == pytest.approx(200 / 360 * 100, abs=0.01)
    trimmed = client.get("/api/stats/capture?limit=1").json()
    assert len(trimmed["rows"]) == 1
    assert trimmed["top"]["3"]["sum"] == 360.0
    assert client.get("/api/stats/capture?limit=0").status_code == 422
