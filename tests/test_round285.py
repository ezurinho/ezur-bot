"""Round 0.2.85: the weekly summary names the fees and funding of the week."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.alerts import WebhookNotifier
from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord
from server.strategy.null_strategy import NullStrategy

WEEK_START = datetime(2026, 12, 21, tzinfo=timezone.utc)
WEEK_END = datetime(2026, 12, 28, tzinfo=timezone.utc)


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


def _trade(
    pnl: float,
    *,
    closed: datetime,
    fees: float = 0.0,
    funding: float = 0.0,
    key: str = "",
) -> TradeRecord:
    return TradeRecord(
        symbol="BTC",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=100.0 + pnl,
        opened_ts=closed - timedelta(hours=4),
        closed_ts=closed,
        pnl_gross=pnl + fees - funding,
        fees=fees,
        funding=funding,
        pnl_net=pnl,
        r_multiple=0.0,
        exit_reason="target" if pnl > 0 else "stop",
        signal_key=key or f"fees-{closed.isoformat()}",
    )


def _send(tmp_path: Path, name: str, trades: list[TradeRecord]):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / name)
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    for trade in trades:
        store.insert_trade(trade)
    try:
        assert engine._send_weekly_summary(WEEK_START, WEEK_END) is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["weekly"]
        return capture.sent[0]
    finally:
        notifier.close()
        store.close()


def test_weekly_summary_names_fees_and_funding(tmp_path: Path) -> None:
    payload = _send(
        tmp_path,
        "weekly-fees.db",
        [
            _trade(10.0, closed=WEEK_START + timedelta(hours=1), fees=1.5, key="a"),
            _trade(-4.0, closed=WEEK_START + timedelta(hours=2), fees=1.0, funding=-0.5, key="b"),
        ],
    )
    message = payload["message"]
    assert "P&L +6.00" in message
    assert "fees 2.50" in message
    assert "funding -0.50" in message
    assert payload["meta"]["fees"] == pytest.approx(2.5)
    assert payload["meta"]["funding"] == pytest.approx(-0.5)


def test_weekly_summary_leaves_out_zero_fees(tmp_path: Path) -> None:
    payload = _send(
        tmp_path,
        "weekly-no-fees.db",
        [_trade(10.0, closed=WEEK_START + timedelta(hours=1), key="a")],
    )
    message = payload["message"]
    assert "fees" not in message
    assert "funding" not in message
    assert payload["meta"]["fees"] == 0.0
    assert payload["meta"]["funding"] == 0.0


def test_weekly_summary_names_funding_only(tmp_path: Path) -> None:
    payload = _send(
        tmp_path,
        "weekly-funding.db",
        [_trade(10.0, closed=WEEK_START + timedelta(hours=1), funding=0.25, key="a")],
    )
    message = payload["message"]
    assert "funding +0.25" in message
    assert "fees" not in message
    assert payload["meta"]["fees"] == 0.0
    assert payload["meta"]["funding"] == pytest.approx(0.25)


def test_weekly_summary_counts_only_this_week(tmp_path: Path) -> None:
    payload = _send(
        tmp_path,
        "weekly-scope.db",
        [
            _trade(10.0, closed=WEEK_START + timedelta(hours=1), fees=1.0, key="in"),
            _trade(5.0, closed=WEEK_START - timedelta(hours=1), fees=5.0, key="before"),
            _trade(5.0, closed=WEEK_END + timedelta(hours=1), fees=7.0, key="after"),
        ],
    )
    assert payload["meta"]["trades"] == 1
    assert payload["meta"]["fees"] == pytest.approx(1.0)
    assert "fees 1.00" in payload["message"]
