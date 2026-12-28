"""Fresh public candles: parsing, source fallback, shared cache and feed ticks."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import pytest

from server.market.fresh import (
    FreshFeedError,
    PublicCandleFeed,
    fetch_with_fallback,
    parse_binance,
    parse_coinbase,
    parse_kraken,
    parse_okx,
    read_market_cache,
    refresh_market_cache,
    write_market_cache,
)
from server.models import Bar
from server.paths import market_data_dir

NOW = datetime(2026, 12, 22, 12, 30, tzinfo=timezone.utc)
STEP = timedelta(hours=4)


def _bar(hours_ago: int, close: float = 100.0) -> Bar:
    opened = datetime(2026, 10, 1, tzinfo=timezone.utc) + timedelta(hours=4 * hours_ago)
    return Bar(t=opened, o=close - 1, h=close + 2, l=close - 2, c=close, v=10.0)


def test_binance_parser_skips_the_candle_still_in_progress():
    now_ms = int(NOW.timestamp() * 1000)
    closed_open = now_ms - 4 * 3600 * 1000 - 3600 * 1000
    payload = [
        [closed_open - 4 * 3600 * 1000, "1", "3", "0.5", "2", "5", closed_open - 1],
        [closed_open, "2", "4", "1", "3", "6", closed_open + 4 * 3600 * 1000 - 1],
        [closed_open + 4 * 3600 * 1000, "3", "5", "2", "4", "7", closed_open + 8 * 3600 * 1000 - 1],
    ]
    bars = parse_binance(payload, "4h", now=NOW, limit=10)
    assert [bar.c for bar in bars] == [2.0, 3.0]
    assert bars[0].t == datetime.fromtimestamp((closed_open - 4 * 3600 * 1000) / 1000, tz=timezone.utc)


def test_kraken_coinbase_and_okx_parsers_use_closed_rows_only():
    opened = int(NOW.timestamp()) - 3600
    kraken = {"error": [], "result": {"XXBTZUSD": [[opened, "10", "12", "9", "11", "x", "5", 3]], "last": 1}}
    assert parse_kraken(kraken, "1h", now=NOW, limit=5)[0].c == 11.0
    assert parse_kraken({"error": [], "result": {"XXBTZUSD": [[int(NOW.timestamp()) - 10, "1", "2", "0", "1", "x", "1", 1]]}}, "1h", now=NOW) == []

    coinbase = [[opened, 9, 12, 10, 11, 5], [int(NOW.timestamp()), 1, 2, 0, 1, 5]]
    bars = parse_coinbase(coinbase, "1h", now=NOW, limit=5)
    assert [(bar.o, bar.c) for bar in bars] == [(10.0, 11.0)]

    okx = {"code": "0", "data": [["{}000".format(opened), "10", "12", "9", "11", "5", "0", "0", "1"],
                                     ["{}000".format(int(NOW.timestamp()) - 10), "1", "2", "0", "1", "5", "0", "0", "0"]]}
    assert parse_okx(okx, "1h", now=NOW, limit=5)[0].c == 11.0


def test_fallback_uses_the_next_source_when_the_first_fails():
    calls: list[str] = []

    def fake(source, symbol, interval, limit, **kwargs):
        calls.append(source)
        if source == "binance":
            raise OSError("blocked")
        return [_bar(index) for index in range(limit)]

    with mock.patch("server.market.fresh.fetch_from_source", side_effect=fake):
        bars, source = fetch_with_fallback("BTC", "4h", 20, sources=("binance", "kraken"))
    assert source == "kraken"
    assert calls == ["binance", "kraken"]
    assert len(bars) == 20


def test_cache_is_shared_and_merges_new_candles(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path / "market"))
    assert market_data_dir() == tmp_path / "market"
    first = [_bar(index) for index in range(4)]
    write_market_cache("BTC", "4h", first, source="binance", now=NOW)
    newer = [_bar(4, close=200.0)]
    write_market_cache("BTC", "4h", newer, source="kraken", now=NOW + timedelta(minutes=1))
    cached = read_market_cache(["BTC"], "4h")
    assert len(cached["bars"]["BTC"]) == 5
    assert cached["bars"]["BTC"][-1].c == 200.0
    meta_files = list((tmp_path / "market").glob("BTC_4h.meta.json"))
    assert len(meta_files) == 1
    assert '"source": "kraken"' in meta_files[0].read_text(encoding="utf-8")
    assert len(list((tmp_path / "market").glob("*.tmp"))) == 0


def test_corrupted_cache_file_is_ignored(tmp_path: Path):
    (tmp_path / "BTC_4h.csv").write_bytes(bytes(200000))
    with pytest.raises(FreshFeedError):
        read_market_cache(["BTC"], "4h", directory=tmp_path)
    result = refresh_market_cache(
        ["BTC"], "4h", 3, directory=tmp_path,
        fetcher=lambda symbol, interval, limit: ([_bar(index) for index in range(3)], "okx"),
        now=NOW,
    )
    assert len(result["bars"]["BTC"]) == 3
    assert result["source"] == "okx"
    cached = read_market_cache(["BTC"], "4h", directory=tmp_path)
    assert len(cached["bars"]["BTC"]) == 3
    assert cached["bars"]["BTC"][-1].c == 100.0


def test_refresh_aligns_symbols_and_names_the_source(tmp_path: Path):
    def fetcher(symbol, interval, limit):
        return [_bar(index, close=100.0 if symbol == "BTC" else 10.0) for index in range(limit)], "binance"

    result = refresh_market_cache(["BTC", "ETH"], "4h", 5, directory=tmp_path, fetcher=fetcher, now=NOW)
    assert result["source"] == "binance"
    assert len(result["bars"]["BTC"]) == len(result["bars"]["ETH"]) == 5
    assert [bar.t for bar in result["bars"]["BTC"]] == [bar.t for bar in result["bars"]["ETH"]]
    assert read_market_cache(["BTC", "ETH"], "4h", directory=tmp_path)["last_bar"] == result["last_bar"]


def test_public_feed_backfills_then_emits_only_new_closed_bars(tmp_path: Path):
    series = [_bar(index) for index in range(3)]

    def fetcher(symbol, interval, limit):
        return list(series), "binance"

    feed = PublicCandleFeed(["BTC"], "4h", bars=3, poll_interval_s=1.0, directory=tmp_path, fetcher=fetcher, max_ticks=4)

    async def fake_sleep(_seconds):
        series.append(_bar(3, close=150.0))

    async def collect():
        ticks = []
        with mock.patch("server.market.fresh.asyncio.sleep", side_effect=fake_sleep):
            async for tick in feed.iter_ticks_async():
                ticks.append(tick)
        return ticks

    ticks = asyncio.run(collect())
    assert len(ticks) == 4
    assert [tick.live for tick in ticks] == [False, False, True, True]
    assert ticks[-1].ts == ticks[-1].bars["BTC"].t + STEP
    assert ticks[-1].bars["BTC"].c == 150.0
    assert feed.polls == 2
    assert feed.last_source == "binance"
    assert (tmp_path / "BTC_4h.csv").is_file()


def test_public_feed_falls_back_to_the_saved_cache_when_sources_are_down(tmp_path: Path):
    saved = [_bar(index) for index in range(3)]
    write_market_cache("BTC", "4h", saved, source="binance", directory=tmp_path, now=NOW)

    def failing(symbol, interval, limit):
        raise OSError("offline")

    feed = PublicCandleFeed(["BTC"], "4h", bars=3, directory=tmp_path, fetcher=failing, max_ticks=3)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 3
    assert feed.failures == 1
    assert feed.last_source == "binance (cache)"
    assert ticks[-1].bars["BTC"].c == saved[-1].c
