"""A live venue that drops is restarted, instead of ending the night."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from server import engine as engine_module
from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.health import HealthLog, read_health
from server.models import Bar, Tick
from server.strategy.null_strategy import NullStrategy

START = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)


def test_the_wait_cap_holds_after_jitter():
    capped = engine_module.retry_wait(50, lambda low, high: 1.2)
    assert capped <= engine_module.LIVE_RETRY_MAX_S
    assert engine_module.retry_wait(1, lambda low, high: 0.8) == (
        engine_module.LIVE_RETRY_BASE_S * 0.8
    )


class DeadFeed:
    async def iter_ticks_async(self):
        raise OSError("venue down")
        yield  # pragma: no cover - it is what makes this an async generator


class OneBarFeed:
    async def iter_ticks_async(self):
        yield Tick(
            ts=START,
            bars={"PRIMARY": Bar(t=START, o=100, h=101, l=99, c=100, v=1)},
        )


def test_a_stable_stream_resets_the_retry_step():
    assert engine_module.next_live_attempt(5, 3, 60.0) == 1
    assert engine_module.next_live_attempt(5, 2, 600.0) == 6
    assert engine_module.next_live_attempt(5, 3, 59.9) == 6


def test_a_dropped_feed_is_rebuilt_and_the_engine_keeps_running(settings, store, monkeypatch):
    monkeypatch.setattr("server.engine.LIVE_RETRY_BASE_S", 0.001)
    monkeypatch.setattr("server.engine.LIVE_RETRY_MAX_S", 0.002)
    rebuilt: list[object] = []

    def factory(_settings):
        rebuilt.append(True)
        return OneBarFeed()

    engine = TradingEngine(
        settings, store, feed=DeadFeed(), feed_factory=factory, strategy=NullStrategy()
    )
    engine.start()

    asyncio.run(engine.run())

    assert rebuilt
    assert engine.state.status == "stopped"
    assert engine.state.bars_available == 1
    events = store.list_events(limit=20)
    messages = [event["message"] for event in events]
    assert any("retrying" in message for message in messages)
    assert "feed restarted" in messages


class WatchedDeadFeed:
    def __init__(self, health):
        self.health = health

    async def iter_ticks_async(self):
        raise OSError("venue down")
        yield  # pragma: no cover - it is what makes this an async generator


def test_a_rebuild_is_written_to_the_health_file(tmp_path, monkeypatch):
    monkeypatch.setattr("server.engine.LIVE_RETRY_BASE_S", 0.001)
    monkeypatch.setattr("server.engine.LIVE_RETRY_MAX_S", 0.002)
    store = Store(tmp_path / "health.db")
    log = HealthLog(tmp_path / "health.json")
    engine = TradingEngine(
        Settings(),
        store,
        feed=WatchedDeadFeed(log),
        feed_factory=lambda _settings: OneBarFeed(),
        strategy=NullStrategy(),
    )
    try:
        engine.start()
        asyncio.run(engine.run())
    finally:
        store.close()

    payload = read_health(tmp_path / "health.json")
    assert payload["feed_restarts"] == 1
    assert 0 < payload["last_retry_s"] <= 1


def test_without_a_factory_the_old_error_path_stays(tmp_path):
    store = Store(tmp_path / "no-factory.db")
    engine = TradingEngine(Settings(), store, feed=DeadFeed(), strategy=NullStrategy())
    engine.start()
    try:
        asyncio.run(engine.run())
        assert engine.state.status == "error"
    finally:
        store.close()
