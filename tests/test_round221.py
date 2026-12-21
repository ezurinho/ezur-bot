"""Round 0.2.25: the paper book equity curve on the Auto Trading page.

`forward_equity()` in `server/brain.py` turns the closed paper trades into a
running net pnl series, oldest first, one point per closed trade, and serves
it through `forward_equity` in `GET /api/brain`. The page draws it as a small
SVG line with the net result; nothing is projected and an empty book has no
points.

Paper book only: these tests never touch real money or the network.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.brain import forward_equity
from server.models import TradeRecord

BASE = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _trade(i: int, pnl: float) -> TradeRecord:
    return TradeRecord(
        symbol="BTC-USDT",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=110.0 if pnl >= 0 else 95.0,
        stop_price=97.0,
        target_price=118.0,
        opened_ts=BASE + timedelta(hours=4 * i),
        closed_ts=BASE + timedelta(hours=4 * i + 2),
        pnl_gross=pnl,
        fees=0.0,
        funding=0.0,
        pnl_net=pnl,
        r_multiple=pnl / 20.0,
        exit_reason="target" if pnl >= 0 else "stop",
        mode="paper",
    )


def test_forward_equity_is_a_running_sum_oldest_first():
    trades = [_trade(0, 10.0), _trade(1, -4.5), _trade(2, 7.25)]
    curve = forward_equity(trades)
    assert curve["trades"] == 3
    values = [point["value"] for point in curve["points"]]
    assert values == [10.0, 5.5, 12.75]
    stamps = [point["ts"] for point in curve["points"]]
    assert stamps == sorted(stamps)
    assert curve["change"] == 12.75
    assert curve["best"] == 12.75 and curve["worst"] == 0.0


def test_forward_equity_keeps_only_the_last_points_and_handles_junk():
    trades = [_trade(i, 1.0 if i % 2 == 0 else -2.0) for i in range(25)]
    curve = forward_equity(trades, limit=20)
    assert curve["trades"] == 20
    assert len(curve["points"]) == 20
    # last 20 trades (i=5..24): ten losses (-2) and ten wins (+1) net -10, dipping to -11
    assert curve["change"] == -10.0
    assert curve["worst"] == -11.0

    assert forward_equity(None) == {"points": [], "trades": 0, "change": 0.0, "best": 0.0, "worst": 0.0}
    assert forward_equity([])["points"] == []
    junk = [
        {"closed_ts": "not a date", "pnl_net": 5.0},
        {"closed_ts": BASE, "pnl_net": float("nan")},
        {"closed_ts": BASE, "pnl_net": float("inf")},
        {"closed_ts": BASE, "pnl_net": None},
        {"closed_ts": BASE + timedelta(hours=2), "pnl_net": "3.5"},
        {"opened_ts": BASE + timedelta(hours=3), "pnl_net": -1.5},
    ]
    rows = forward_equity(junk, limit=99)
    assert [point["value"] for point in rows["points"]] == [3.5, 2.0]
    assert rows["trades"] == 2 and rows["change"] == 2.0
    # clamp: tiny limit becomes 2, junk limit becomes 20
    assert forward_equity(trades, limit=0)["trades"] == 2
    assert forward_equity(trades, limit="junk")["trades"] == 20  # type: ignore[arg-type]


def test_brain_endpoint_serves_the_paper_book_equity(client: TestClient):
    store = client.app.state.store
    engine = client.app.state.engine
    for i, pnl in enumerate([10.0, -4.5, 7.25, 2.0, -1.0, 3.0, -0.5]):
        store.insert_trade(_trade(i, pnl))
    engine.invalidate_stats()
    body = client.get("/api/brain").json()
    curve = body["forward_equity"]
    assert set(curve) == {"points", "trades", "change", "best", "worst"}
    assert curve["trades"] == 7 and len(curve["points"]) == 7
    assert curve["points"][-1]["value"] == 16.25
    assert curve["change"] == 16.25
    assert curve["points"][0]["ts"] <= curve["points"][-1]["ts"]


def test_brain_endpoint_has_no_equity_points_on_an_empty_book(client: TestClient):
    body = client.get("/api/brain").json()
    assert body["forward_equity"]["points"] == []
    assert body["forward_equity"]["trades"] == 0
