"""Round 0.2.87: the shape of the paper test in R and the daily summary paper goal line."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.alerts import WebhookNotifier
from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.models import SessionInfo, TradeRecord
from server.paper_goal import paper_goal
from server.strategy.null_strategy import NullStrategy

START = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


class Capture:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def __call__(self, payload: dict) -> None:
        self.sent.append(payload)


def _notifier(transport) -> WebhookNotifier:
    return WebhookNotifier(
        "http://example.test/hook",
        min_level="warn",
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
        max_retries=1,
        transport=transport,
    )


def _drain(notifier: WebhookNotifier, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while notifier.stats["queued"] > notifier.stats["sent"] + notifier.stats["failed"]:
        if time.monotonic() > deadline:
            break
        time.sleep(0.01)


def _row(pnl: float, *, closed: datetime, r: float | None = 0.0, mode: str = "paper") -> dict:
    return {
        "closed_ts": closed.isoformat(),
        "pnl_net": pnl,
        "r_multiple": r,
        "mode": mode,
    }


def _trade(pnl: float, *, closed: datetime, key: str) -> TradeRecord:
    return TradeRecord(
        symbol="BTC",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=100.0 + pnl,
        opened_ts=closed - timedelta(hours=4),
        closed_ts=closed,
        pnl_gross=pnl,
        pnl_net=pnl,
        r_multiple=pnl / 10.0,
        exit_reason="target" if pnl > 0 else "stop",
        mode="paper",
        signal_key=key,
    )


def test_paper_goal_r_histogram_counts_the_buckets() -> None:
    values = [-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 2.5, None]
    rows = [
        _row(10.0 if (r or 0) >= 0 else -10.0, closed=START + timedelta(hours=index + 1), r=r)
        for index, r in enumerate(values)
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert [(b["key"], b["label"], b["count"]) for b in goal["r_histogram"]] == [
        ("under_-1", "under -1R", 1),
        ("m1_to_0", "-1R to 0", 2),
        ("0_to_1", "0 to 1R", 2),
        ("1_to_2", "1R to 2R", 2),
        ("over_2", "over 2R", 1),
    ]


def test_paper_goal_r_histogram_is_empty_without_trades() -> None:
    goal = paper_goal([], now=START + timedelta(days=1))
    assert [b["key"] for b in goal["r_histogram"]] == [
        "under_-1",
        "m1_to_0",
        "0_to_1",
        "1_to_2",
        "over_2",
    ]
    assert all(b["count"] == 0 for b in goal["r_histogram"])


def test_paper_goal_api_and_snapshot_carry_the_r_histogram(client: TestClient) -> None:
    body = client.get("/api/paper-goal").json()
    assert "r_histogram" in body
    assert len(body["r_histogram"]) == 5
    assert body["r_histogram"][0]["key"] == "under_-1"
    brain = client.get("/api/brain").json()
    assert "r_histogram" in brain["paper_goal"]


def test_daily_summary_names_the_paper_goal(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "daily-goal.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    session = SessionInfo(
        id="2026-12-23:CRYPTO24",
        open_ts=START,
        close_ts=START + timedelta(hours=23, minutes=59),
        phase="closed",
    )
    store.insert_trade(_trade(10.0, closed=START + timedelta(hours=1), key="daily-a"))
    store.insert_trade(_trade(-4.0, closed=START + timedelta(hours=2), key="daily-b"))
    try:
        assert engine._send_daily_summary(session) is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily"]
        payload = capture.sent[0]
        assert "paper goal 2/40 trades, PF 2.50" in payload["message"]
        assert payload["meta"]["paper_goal"]["trades"] == 2
        assert payload["meta"]["paper_goal"]["profit_factor"] == pytest.approx(2.5)
    finally:
        notifier.close()
        store.close()


def test_daily_summary_says_no_trades_yet_for_the_paper_goal(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "daily-empty.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    session = SessionInfo(
        id="2026-12-23:CRYPTO24",
        open_ts=START,
        close_ts=START + timedelta(hours=23, minutes=59),
        phase="closed",
    )
    try:
        assert engine._send_daily_summary(session) is True
        _drain(notifier)
        payload = capture.sent[0]
        assert "paper goal 0/40 trades, PF no trades yet" in payload["message"]
        assert payload["meta"]["paper_goal"]["status"] == "empty"
    finally:
        notifier.close()
        store.close()
