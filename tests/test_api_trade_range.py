"""The trade history filters use whole UTC days and reject bad dates."""

from __future__ import annotations

from datetime import datetime, timezone

from server.models import TradeRecord


def _trade(closed_at: datetime) -> TradeRecord:
    return TradeRecord(
        symbol="PRIMARY",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=101.0,
        stop_price=99.0,
        target_price=102.0,
        opened_ts=closed_at,
        closed_ts=closed_at,
        pnl_gross=1.0,
        fees=0.1,
        pnl_net=0.9,
        r_multiple=0.9,
        exit_reason="target",
        mode="paper",
        signal_key="range-1",
        diagnostics={},
    )


def test_end_date_includes_a_trade_closed_that_afternoon(client):
    store = client.app.state.store
    store.insert_trade(_trade(datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)))

    rows = client.get("/api/trades?start=2026-01-15&end=2026-01-15").json()

    assert [row["closed_ts"] for row in rows] == ["2026-01-15T12:00:00+00:00"]


def test_bad_trade_date_is_422(client):
    response = client.get("/api/trades?start=not-a-date")

    assert response.status_code == 422
    assert "start" in response.json()["detail"]


def test_inverted_trade_range_is_422(client):
    response = client.get("/api/trades?start=2026-01-16&end=2026-01-15")

    assert response.status_code == 422
    assert response.json()["detail"] == "start must be before end"
