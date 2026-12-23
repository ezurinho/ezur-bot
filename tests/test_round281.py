"""Round 0.2.81: the paper forward test (40 closed trades, profit factor above 1.335)."""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.alerts import WebhookNotifier
from server.config import Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord
from server.paper_goal import (
    PAPER_GOAL_START,
    TARGET_PF,
    TARGET_TRADES,
    paper_goal,
)
from server.snapshot import SnapshotBuilder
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


def _row(pnl: float, *, closed: datetime, r: float = 0.0, mode: str = "paper") -> dict:
    return {
        "closed_ts": closed.isoformat(),
        "pnl_net": pnl,
        "r_multiple": r,
        "mode": mode,
    }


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
        signal_key=key or f"goal-{closed.isoformat()}",
    )


# --- paper goal math ------------------------------------------------------


def test_paper_goal_starts_empty() -> None:
    goal = paper_goal([], now=START + timedelta(days=2))
    assert goal["start"] == PAPER_GOAL_START
    assert goal["target_trades"] == TARGET_TRADES == 40
    assert goal["target_pf"] == TARGET_PF == 1.335
    assert goal["trades"] == 0
    assert goal["wins"] == 0 and goal["losses"] == 0 and goal["flat"] == 0
    assert goal["profit_factor"] is None
    assert goal["has_losses"] is False and goal["has_wins"] is False
    assert goal["on_track"] is False and goal["reached"] is False
    assert goal["status"] == "empty"
    assert goal["trades_to_go"] == 40
    assert goal["progress_pct"] == 0.0
    assert goal["days"] == 2


def test_paper_goal_counts_wins_losses_flat_and_drawdown() -> None:
    rows = [
        _row(100.0, closed=START + timedelta(hours=1), r=2.0),
        _row(-50.0, closed=START + timedelta(hours=2), r=-1.0),
        _row(25.0, closed=START + timedelta(hours=3), r=1.0),
        _row(0.0, closed=START + timedelta(hours=4), r=0.0),
    ]
    goal = paper_goal(rows, now=START + timedelta(days=1))
    assert goal["trades"] == 4
    assert goal["wins"] == 2
    assert goal["losses"] == 1
    assert goal["flat"] == 1
    assert goal["gross_profit"] == pytest.approx(125.0)
    assert goal["gross_loss"] == pytest.approx(50.0)
    assert goal["profit_factor"] == pytest.approx(2.5)
    assert goal["win_rate"] == pytest.approx(0.5)
    assert goal["avg_r"] == pytest.approx(0.5)
    assert goal["net"] == pytest.approx(75.0)
    # +100, then -50 (50 below the peak), then +25, then flat.
    assert goal["max_drawdown"] == pytest.approx(50.0)
    assert goal["trades_to_go"] == 36
    assert goal["progress_pct"] == pytest.approx(10.0)
    assert goal["on_track"] is True
    assert goal["reached"] is False
    assert goal["status"] == "on_track"


def test_paper_goal_below_target_when_profit_factor_is_low() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(-20.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows)
    assert goal["profit_factor"] == pytest.approx(0.5)
    assert goal["on_track"] is False
    assert goal["reached"] is False
    assert goal["status"] == "below"
    assert goal["trades_to_go"] == 38


def test_paper_goal_without_losses_is_on_track_but_not_reached() -> None:
    rows = [
        _row(10.0, closed=START + timedelta(hours=1)),
        _row(20.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows)
    assert goal["profit_factor"] is None
    assert goal["has_losses"] is False
    assert goal["has_wins"] is True
    assert goal["on_track"] is True
    assert goal["reached"] is False
    assert goal["status"] == "on_track"


def test_paper_goal_ignores_trades_before_start_and_non_paper() -> None:
    rows = [
        _row(500.0, closed=START - timedelta(minutes=1)),
        _row(500.0, closed=START + timedelta(hours=1), mode="live"),
        _row(30.0, closed=START + timedelta(hours=2)),
    ]
    goal = paper_goal(rows)
    assert goal["trades"] == 1
    assert goal["net"] == pytest.approx(30.0)
    assert goal["profit_factor"] is None


def test_paper_goal_passes_only_with_40_trades_and_profit_factor_above_target() -> None:
    good = [
        _row(10.0 if index % 2 == 0 else -5.0, closed=START + timedelta(hours=index + 1))
        for index in range(40)
    ]
    passed = paper_goal(good)
    assert passed["trades"] == 40
    assert passed["profit_factor"] == pytest.approx(2.0)
    assert passed["reached"] is True
    assert passed["status"] == "passed"
    assert passed["trades_to_go"] == 0
    assert passed["progress_pct"] == 100.0

    short = paper_goal(good[:39])
    assert short["trades"] == 39
    assert short["reached"] is False
    assert short["status"] == "on_track"
    assert short["trades_to_go"] == 1

    weak = [
        _row(10.0 if index % 2 == 0 else -8.0, closed=START + timedelta(hours=index + 1))
        for index in range(40)
    ]
    below = paper_goal(weak)
    assert below["trades"] == 40
    assert below["profit_factor"] == pytest.approx(1.25)
    assert below["on_track"] is False
    assert below["reached"] is False
    assert below["status"] == "below"


def test_paper_goal_skips_broken_rows() -> None:
    rows = [
        {"closed_ts": None, "pnl_net": 10.0},
        {"closed_ts": "not a date", "pnl_net": 10.0},
        {"closed_ts": (START + timedelta(hours=1)).isoformat(), "pnl_net": "nan"},
        {"closed_ts": (START + timedelta(hours=2)).isoformat(), "pnl_net": 15.0},
    ]
    goal = paper_goal(rows)
    assert goal["trades"] == 1
    assert goal["net"] == pytest.approx(15.0)


# --- snapshot, API and profile --------------------------------------------


def test_snapshot_carries_the_paper_goal() -> None:
    store = Store(":memory:")
    try:
        engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy())
        built = SnapshotBuilder(engine.settings).build(engine.state, None)["data"]
        assert built["paper_goal"] is None

        store.insert_trade(_trade(25.0, closed=START + timedelta(hours=1), r=1.0))
        engine.invalidate_stats()
        snapshot = engine.snapshot()["data"]
        assert snapshot["paper_goal"]["trades"] == 1
        assert snapshot["paper_goal"]["status"] == "on_track"
        assert snapshot["paper_goal"]["profit_factor"] is None
        assert snapshot["paper_goal"]["net"] == pytest.approx(25.0)
    finally:
        store.close()


def test_paper_goal_endpoint_and_brain_carry_the_goal(client: TestClient) -> None:
    response = client.get("/api/paper-goal")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["target_trades"] == 40
    assert body["target_pf"] == 1.335
    assert body["trades"] == 0
    assert body["status"] == "empty"
    brain = client.get("/api/brain").json()
    assert brain["paper_goal"]["target_trades"] == 40
    assert brain["paper_goal"]["status"] == "empty"


def test_profile_turns_the_paper_goal_alert_on() -> None:
    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.alerts.paper_goal is True
    assert Settings().alerts.paper_goal is True


def test_portfolio_snapshot_carries_paper_goal_and_alerts_once(tmp_path: Path) -> None:
    from server.portfolio_engine import PortfolioEngine

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    profile.auto_start = False
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "portfolio-goal.db")
    engine = PortfolioEngine(
        profile, store, feed=None, strategy=NullStrategy(), mode="paper", notifier=notifier
    )
    _seed_trades(store, 40)
    try:
        assert engine.paper_goal()["trades"] == 40
        snapshot = engine.snapshot()["data"]
        assert snapshot["paper_goal"]["trades"] == 40
        assert snapshot["paper_goal"]["reached"] is True
        # Only the parent sends the goal alert: a member never duplicates it.
        for symbol, member in engine.members.items():
            if member is engine:
                continue
            assert member.settings.alerts.paper_goal is False, symbol
            assert member._check_paper_goal_alert() is False, symbol
        assert engine._check_paper_goal_alert() is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["goal"]
        assert store.kv_get("paper_goal_reached") is True
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


# --- goal reached alert ----------------------------------------------------


def _seed_trades(store: Store, count: int, *, start: datetime = START) -> None:
    for index in range(count):
        pnl = 10.0 if index % 2 == 0 else -5.0
        store.insert_trade(
            _trade(pnl, closed=start + timedelta(hours=index + 1), key=f"seed-{index}")
        )


def test_goal_reached_alert_is_sent_once(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "goal.db")
    settings = Settings()
    settings.alerts.position_events = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed_trades(store, 39)
    try:
        engine._on_trade_closed(_trade(10.0, closed=START + timedelta(hours=60), key="last"))
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["goal"]
        payload = capture.sent[0]
        assert payload["message"] == (
            "Paper goal reached: 40 trades closed, profit factor 2.21 (target above 1.335)."
        )
        assert payload["meta"]["trades"] == 40
        assert payload["meta"]["target_trades"] == 40
        assert payload["meta"]["profit_factor"] == pytest.approx(2.2105, abs=0.001)
        assert store.kv_get("paper_goal_reached") is True

        # The same goal never repeats the alert.
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


def test_goal_reached_alert_can_be_turned_off(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "goal-off.db")
    settings = Settings()
    settings.alerts.paper_goal = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed_trades(store, 40)
    try:
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert capture.sent == []
        assert store.kv_get("paper_goal_reached") is None
    finally:
        notifier.close()
        store.close()


def test_goal_alert_waits_for_the_last_trade(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "goal-wait.db")
    settings = Settings()
    settings.alerts.position_events = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    _seed_trades(store, 39)
    try:
        assert engine._check_paper_goal_alert() is False
        _drain(notifier)
        assert capture.sent == []
        assert store.kv_get("paper_goal_reached") is None
    finally:
        notifier.close()
        store.close()


# --- weekly summary line ---------------------------------------------------


def test_weekly_summary_names_the_paper_goal(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "weekly-goal.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    store.insert_trade(_trade(10.0, closed=START + timedelta(hours=1), key="week-a"))
    store.insert_trade(_trade(-4.0, closed=START + timedelta(hours=2), key="week-b"))
    try:
        assert engine._send_weekly_summary(
            datetime(2026, 12, 21, tzinfo=timezone.utc),
            datetime(2026, 12, 28, tzinfo=timezone.utc),
        ) is True
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["weekly"]
        payload = capture.sent[0]
        assert "paper goal 2/40 trades, PF 2.50" in payload["message"]
        assert payload["meta"]["paper_goal"]["trades"] == 2
        assert payload["meta"]["paper_goal"]["profit_factor"] == pytest.approx(2.5)
    finally:
        notifier.close()
        store.close()


def test_weekly_summary_says_no_trades_yet_for_the_paper_goal(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "weekly-empty.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    try:
        assert engine._send_weekly_summary(
            datetime(2026, 12, 21, tzinfo=timezone.utc),
            datetime(2026, 12, 28, tzinfo=timezone.utc),
        ) is True
        _drain(notifier)
        payload = capture.sent[0]
        assert "paper goal 0/40 trades, PF no trades yet" in payload["message"]
        assert payload["meta"]["paper_goal"]["status"] == "empty"
    finally:
        notifier.close()
        store.close()
