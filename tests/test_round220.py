"""Round 0.2.24: the forward table and the visible not-trading reason.

The Auto Trading page has two new honest blocks, both fed by `/api/brain`:

* `forward_trades`: the last 5 closed forward trades, newest first, with the
  R multiple net of costs the book already stores, the net pnl, the outcome in
  one word and the exit reason. No trade, no row; junk never breaks the panel.
* the page shows `decision.sentence` + reasons only when the bot is not
  trading (action off / wait / brake, panic, or a pending confirmation filter
  such as `confirm: ADX 18 below 25`), and stays silent while it scans a
  normal trade action.

Paper book only: these tests never touch real money or the network.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.brain import recent_forward_trades
from server.models import TradeRecord

BASE = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _trade(i: int, win: bool) -> TradeRecord:
    return TradeRecord(
        symbol="BTC-USDT",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=110.0 if win else 95.0,
        stop_price=97.0,
        target_price=118.0,
        opened_ts=BASE + timedelta(hours=4 * i),
        closed_ts=BASE + timedelta(hours=4 * i + 2),
        pnl_gross=10.0 if win else -5.0,
        fees=0.1,
        funding=0.0,
        pnl_net=9.9 if win else -5.1,
        r_multiple=1.9 if win else -1.0,
        exit_reason="target" if win else "stop",
        mode="paper",
    )


def test_recent_forward_trades_newest_first_with_r_and_outcome():
    trades = [_trade(i, i % 3 != 0) for i in range(8)]
    rows = recent_forward_trades(trades, limit=5)
    assert len(rows) == 5
    stamps = [row["ts"] for row in rows]
    assert stamps == sorted(stamps, reverse=True)
    newest = rows[0]
    assert newest["symbol"] == "BTC-USDT" and newest["side"] == "long"
    assert newest["r"] == 1.9 and newest["pnl"] == 9.9
    assert newest["outcome"] == "win" and newest["exit_reason"] == "target"
    assert any(row["outcome"] == "loss" and row["r"] < 0 for row in rows)


def test_recent_forward_trades_handles_plain_dicts_junk_and_empty():
    assert recent_forward_trades(None) == []
    assert recent_forward_trades([]) == []
    dicts = [
        {"closed_ts": "not a date", "symbol": "X", "r_multiple": 1.0},
        {"closed_ts": BASE, "symbol": "ETH-USDT", "side": "short", "r_multiple": float("nan"), "pnl_net": 0.0, "exit_reason": None},
        {"closed_ts": BASE + timedelta(hours=1), "symbol": "SOL-USDT", "side": "long", "r_multiple": "-0.5", "pnl_net": "-3.25", "exit_reason": "stop"},
    ]
    rows = recent_forward_trades(dicts, limit=99)
    assert len(rows) == 2
    assert rows[0]["symbol"] == "SOL-USDT" and rows[0]["outcome"] == "loss" and rows[0]["r"] == -0.5
    assert rows[1]["symbol"] == "ETH-USDT" and rows[1]["r"] == 0.0 and rows[1]["outcome"] == "flat"
    assert rows[1]["exit_reason"] == ""
    # limit clamps: 0 becomes 1, junk becomes 5
    assert len(recent_forward_trades(dicts, limit=0)) == 1
    assert len(recent_forward_trades(dicts, limit="junk")) == 2  # type: ignore[arg-type]


def test_brain_endpoint_serves_the_last_five_forward_trades(client: TestClient):
    store = client.app.state.store
    engine = client.app.state.engine
    for i in range(7):
        store.insert_trade(_trade(i, i % 3 != 0))
    engine.invalidate_stats()
    body = client.get("/api/brain").json()
    rows = body["forward_trades"]
    assert isinstance(rows, list) and len(rows) == 5
    assert rows[0]["ts"] >= rows[-1]["ts"]
    assert set(rows[0]) >= {"ts", "symbol", "side", "r", "pnl", "outcome", "exit_reason"}
    assert body["preset"]["forward"]["trades"] == 7


def test_brain_endpoint_has_no_forward_rows_on_an_empty_book(client: TestClient):
    body = client.get("/api/brain").json()
    assert body["forward_trades"] == []
