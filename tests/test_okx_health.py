"""Feed resilience: capped backoff that resets, and the health record."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from server.health import HealthLog, read_health
from server.market.okx import (
    FeedError,
    OKXFeed,
    VenueBusy,
    parse_candles,
    retry_after_seconds,
)

START_MS = 1795404000000


def _bar(offset_min: int, close: float) -> list[str]:
    return [str(START_MS + offset_min * 60_000), "100", "101", "99", str(close), "1", "1", "1", "1"]


def _payload(*rows):
    return {"code": "0", "msg": "", "data": list(rows)}


def test_the_wait_doubles_to_the_cap_and_does_not_depend_on_the_total(monkeypatch):
    monkeypatch.setattr("server.market.okx.random.uniform", lambda low, high: 1.0)
    feed = OKXFeed({"BTC": "BTC-USDT"}, poll_interval_s=5.0)

    # Consecutive failures, not the cumulative counter the panel shows.
    assert [feed._backoff_delay(n) for n in (1, 2, 3, 4)] == [5.0, 10.0, 20.0, 40.0]
    assert feed._backoff_delay(10) == 60.0
    assert feed._backoff_delay(100) == 60.0


def test_the_jitter_cannot_pass_the_retry_ceiling(monkeypatch):
    monkeypatch.setattr("server.market.okx.random.uniform", lambda low, high: 1.2)
    feed = OKXFeed({"BTC": "BTC-USDT"}, poll_interval_s=5.0, retry_max_s=60.0)

    assert feed._backoff_delay(10) == 60.0


def test_retry_after_reads_seconds_and_http_dates():
    assert retry_after_seconds("120") == 120.0
    assert retry_after_seconds("1.5") is None
    assert retry_after_seconds("soon") is None
    later = datetime.now(timezone.utc) + timedelta(seconds=40)
    hint = retry_after_seconds(later.strftime("%a, %d %b %Y %H:%M:%S GMT"))
    assert hint is not None and 35 <= hint <= 45


def test_a_retry_after_hint_is_honoured_within_the_ceiling(monkeypatch):
    monkeypatch.setattr("server.market.okx.random.uniform", lambda low, high: 1.0)
    feed = OKXFeed({"BTC": "BTC-USDT"}, poll_interval_s=1.0, retry_max_s=30.0)

    # The server hint wins when it is longer than the exponential wait, but the
    # local ceiling still bounds it; without a hint the wait is the old curve.
    assert feed._retry_wait(VenueBusy("busy", 12.0), 1) == 12.0
    assert feed._retry_wait(VenueBusy("busy", 600.0), 1) == 30.0
    assert feed._retry_wait(VenueBusy("busy"), 3) == 4.0


def test_sustained_429s_keep_the_feed_alive_and_reset_after_recovery(monkeypatch):
    waits: list[int] = []
    calls = {"n": 0}
    rows = [_bar(0, 100), _bar(1, 101)]

    def fake_fetch(self, limit, after=None):
        calls["n"] += 1
        if calls["n"] <= 3:
            raise VenueBusy("busy", retry_after_s=2.0)
        return {"BTC": parse_candles(_payload(rows[0]))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    monkeypatch.setattr(OKXFeed, "fetch_deep", lambda self, limit: {"BTC": []})
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=1)
    monkeypatch.setattr(
        feed, "_retry_wait", lambda error, failures: waits.append(failures) or 0.0
    )

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())

    assert len(ticks) == 1
    assert waits == [1, 2, 3]
    assert feed.failures == 3
    assert feed.consecutive_failures == 0
    assert feed.last_error is None


def test_bars_with_no_shared_minute_are_unaligned_not_empty(tmp_path, monkeypatch):
    health = HealthLog(tmp_path / "health.json")
    feed = OKXFeed({"BTC": "BTC-USDT", "ETH": "ETH-USDT"}, bars=2,
                   poll_interval_s=0, health=health)

    def deep(self, limit):
        return {
            "BTC": parse_candles(_payload(_bar(0, 100), _bar(1, 101))),
            "ETH": parse_candles(_payload(_bar(5, 100.5), _bar(6, 100.4))),
        }

    def stop(self, limit, after=None):
        raise asyncio.CancelledError()

    monkeypatch.setattr(OKXFeed, "fetch_deep", deep)
    monkeypatch.setattr(OKXFeed, "fetch", stop)
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})

    async def collect():
        with pytest.raises(asyncio.CancelledError):
            async for _tick in feed.iter_ticks_async():
                pass

    asyncio.run(collect())
    payload = read_health(tmp_path / "health.json")
    assert payload["unaligned_polls"] == 1
    assert payload["empty_polls"] == 0


def test_a_good_poll_resets_the_consecutive_run_and_the_health(tmp_path, monkeypatch):
    rows = [_bar(0, 100), _bar(1, 101)]
    calls = {"n": 0}

    def fake_fetch(self, limit, after=None):
        calls["n"] += 1
        # One bar in the backfill, so the stream still has to poll.
        if calls["n"] == 1:
            return {"BTC": parse_candles(_payload(rows[0]))}
        if calls["n"] == 2:
            raise OSError("venue fall")
        return {"BTC": parse_candles(_payload(*rows))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})
    health = HealthLog(tmp_path / "health.json")
    feed = OKXFeed(
        {"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=2, health=health
    )
    monkeypatch.setattr(feed, "_backoff_delay", lambda failures: 0.0)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())

    assert len(ticks) == 2
    assert feed.failures == 1  # the panel keeps the total
    assert feed.consecutive_failures == 0  # the wait is back at its base
    payload = read_health(tmp_path / "health.json")
    assert payload["consecutive_errors"] == 0
    assert payload["total_errors"] == 1
    assert payload["last_bar"] is not None


def test_a_quote_failure_is_visible_and_the_feed_still_runs(tmp_path, monkeypatch):
    health = HealthLog(tmp_path / "health.json")
    feed = OKXFeed({"BTC": "BTC-USDT"}, health=health)

    def boom(self, inst_id):
        raise OSError("ticker down")

    monkeypatch.setattr(OKXFeed, "_ticker_request", boom)
    assert feed._safe_quotes() == {}
    payload = read_health(tmp_path / "health.json")
    assert payload["quote_failures"] == 1
    assert "ticker down" in payload["last_quote_error"]
    # The candle side did not fail: a missing ticker only drops to the fixed spread.
    assert payload["status"] == "starting"

    monkeypatch.setattr(
        OKXFeed,
        "_ticker_request",
        lambda self, inst_id: _payload(
            {"last": "100.5", "bidPx": "100.4", "askPx": "100.6", "ts": str(START_MS)}
        ),
    )
    assert set(feed._safe_quotes()) == {"BTC"}
    payload = read_health(tmp_path / "health.json")
    assert payload["quote_polls"] == 1
    assert payload["last_quote_error"] is None


def test_one_bad_ticker_keeps_the_healthy_quote(tmp_path, monkeypatch):
    health = HealthLog(tmp_path / "health.json")
    feed = OKXFeed({"BTC": "BTC-USDT", "ETH": "ETH-USDT"}, health=health)

    def ticker(self, inst_id):
        if inst_id == "ETH-USDT":
            raise OSError("ticker down")
        return _payload(
            {"last": "100.5", "bidPx": "100.4", "askPx": "100.6", "ts": str(START_MS)}
        )

    monkeypatch.setattr(OKXFeed, "_ticker_request", ticker)

    quotes = feed._safe_quotes()

    assert set(quotes) == {"BTC"}
    assert quotes["BTC"].ask == 100.6
    payload = read_health(tmp_path / "health.json")
    assert payload["quote_failures"] == 1
    assert payload["quote_polls"] == 0
    assert "ETH" in payload["last_quote_error"]


def test_a_failed_backfill_is_counted_before_it_raises(tmp_path, monkeypatch):
    def boom(self, limit, after=None):
        raise OSError("no network")

    monkeypatch.setattr(OKXFeed, "fetch", boom)
    health = HealthLog(tmp_path / "health.json")
    feed = OKXFeed({"BTC": "BTC-USDT"}, health=health)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    with pytest.raises(FeedError):
        asyncio.run(collect())

    payload = read_health(tmp_path / "health.json")
    assert payload["consecutive_errors"] == 1
    assert payload["total_errors"] == 1
    assert "no network" in payload["last_error"]
