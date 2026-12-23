"""Round 0.2.84: the paper test alert also fires when the test ends below target."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.alerts import WebhookNotifier
from server.config import Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord
from server.strategy.null_strategy import NullStrategy

ROOT = Path(__file__).resolve().parents[1]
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


def _trade(pnl: float, *, closed: datetime, r: float = 0.0, key: str = "") -> TradeRecord:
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
        r_multiple=r,
        exit_reason="target" if pnl > 0 else "stop",
        signal_key=key or f"end-{closed.isoformat()}",
    )


def _seed(store: Store, count: int, *, wins: int, loss: float = -10.0) -> None:
    for index in range(count):
        pnl = 10.0 if index < wins else loss
        store.insert_trade(_trade(pnl, closed=START + timedelta(hours=index + 1), key=f"end-{index}"))


def test_paper_test_below_target_alert_is_sent_once(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "failed.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed(store, 40, wins=10)
    try:
        engine.invalidate_stats()
        assert engine.paper_goal()["reached"] is False
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["goal"]
        payload = capture.sent[0]
        assert payload["level"] == "warn"
        assert payload["message"] == (
            "Paper test finished below target: 40 trades closed, "
            "profit factor 0.33 (target above 1.335)."
        )
        assert payload["meta"]["trades"] == 40
        assert payload["meta"]["target_trades"] == 40
        assert payload["meta"]["profit_factor"] == pytest.approx(0.3333, abs=0.001)
        assert payload["meta"]["reached"] is False
        assert store.kv_get("paper_goal_failed") is True
        assert store.kv_get("paper_goal_reached") is None

        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


def test_paper_test_below_target_without_wins_says_no_winning_trade(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "no-wins.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed(store, 40, wins=0, loss=0.0)
    try:
        engine.invalidate_stats()
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        payload = capture.sent[0]
        assert payload["message"] == (
            "Paper test finished below target: 40 trades closed, "
            "profit factor no winning trade yet (target above 1.335)."
        )
        assert payload["meta"]["profit_factor"] is None
        assert payload["meta"]["reached"] is False
    finally:
        notifier.close()
        store.close()


def test_paper_test_below_target_alert_waits_for_40_trades(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "not-yet.db")
    settings = Settings()
    settings.alerts.position_events = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed(store, 39, wins=5)
    try:
        engine.invalidate_stats()
        assert engine.paper_goal()["reached"] is False
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert capture.sent == []
        assert store.kv_get("paper_goal_failed") is None

        engine._on_trade_closed(_trade(-10.0, closed=START + timedelta(hours=50), key="end-40"))
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["goal"]
        assert capture.sent[0]["message"].startswith("Paper test finished below target: 40 trades")
        assert store.kv_get("paper_goal_failed") is True
    finally:
        notifier.close()
        store.close()


def test_paper_test_below_target_alert_can_be_turned_off(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "turned-off.db")
    settings = Settings()
    settings.alerts.paper_goal = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed(store, 40, wins=10)
    try:
        engine.invalidate_stats()
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert capture.sent == []
        assert store.kv_get("paper_goal_failed") is None
    finally:
        notifier.close()
        store.close()


def test_paper_test_below_target_alert_in_the_portfolio_parent_only(tmp_path: Path) -> None:
    from server.portfolio_engine import PortfolioEngine

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    profile.auto_start = False
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "portfolio-failed.db")
    engine = PortfolioEngine(
        profile, store, feed=None, strategy=NullStrategy(), mode="paper", notifier=notifier
    )
    _seed(store, 40, wins=10)
    try:
        engine.invalidate_stats()
        assert engine.paper_goal()["reached"] is False
        for symbol, member in engine.members.items():
            if member is engine:
                continue
            assert member.settings.alerts.paper_goal is False, symbol
            assert member._check_paper_goal_alert() is False, symbol
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["goal"]
        assert capture.sent[0]["message"].startswith("Paper test finished below target: 40 trades")
        assert store.kv_get("paper_goal_failed") is True
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


def test_a_later_pass_still_sends_the_reached_alert(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "later-pass.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed(store, 40, wins=10)
    try:
        engine.invalidate_stats()
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        assert capture.sent[0]["message"].startswith("Paper test finished below target")
        assert store.kv_get("paper_goal_failed") is True

        store.insert_trade(_trade(1000.0, closed=START + timedelta(hours=60), key="end-41"))
        engine.invalidate_stats()
        assert engine.paper_goal()["reached"] is True
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        reached = [item for item in capture.sent if item["message"].startswith("Paper goal reached")]
        assert len(reached) == 1
        assert reached[0]["level"] == "info"
        assert reached[0]["message"].startswith("Paper goal reached: 41 trades closed")
        assert reached[0]["meta"]["reached"] is True
        assert store.kv_get("paper_goal_reached") is True
        assert engine._check_paper_goal_alert() is False
    finally:
        notifier.close()
        store.close()
