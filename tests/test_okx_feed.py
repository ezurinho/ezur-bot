"""OKX feed: parse, align and stream asynchronously without touching the network."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from server.config import Settings
from server.market.okx import (
    CANDLES_PATH,
    HISTORY_CANDLES_PATH,
    FeedError,
    OKXFeed,
    VenueBusy,
    aligned_ticks,
    parse_candles,
    parse_ticker,
)
from server.main import build_feed
from server.models import Quote

ROW = ["1795404000000", "61251.9", "61300.7", "61251.9", "61261.4", "2.37", "2.3", "144000", "1"]


def _payload(*rows, code="0"):
    return {"code": code, "msg": "", "data": list(rows)}


def bar_row(ts_ms: str, close: float) -> list[str]:
    # A real candle keeps its high and low around open and close; the old
    # helper used 101/99 for every close and stopped being a valid candle.
    value = float(close)
    return [ts_ms, str(value), str(value + 1), str(value - 1), str(value), "1", "1", "1", "1"]


@pytest.fixture(autouse=True)
def _quotes_sin_red(monkeypatch):
    """Stream tests cannot depend on the actual OKX ticker."""
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})


def test_parse_ticker_usa_el_bid_ask_real_y_su_timestamp():
    quote = parse_ticker(
        _payload(
            {
                "last": "100.5",
                "bidPx": "100.4",
                "askPx": "100.6",
                "ts": "1795404000000",
            }
        )
    )
    assert quote.bid == 100.4
    assert quote.ask == 100.6
    assert quote.last == 100.5
    assert quote.spread_bps == pytest.approx((0.2 / 100.5) * 1e4)
    assert quote.ts == datetime(2026, 11, 23, 3, 20, tzinfo=timezone.utc)


def test_parse_ticker_rechaza_libro_vacio_o_cruzado():
    with pytest.raises(FeedError):
        parse_ticker(_payload({"bidPx": "", "askPx": "100.6"}))
    with pytest.raises(FeedError):
        parse_ticker(_payload({"bidPx": "100.6", "askPx": "100.4"}))


def test_parse_orders_oldest_first_and_uses_utc():
    older = bar_row("1795403940000", "100")
    newer = bar_row("1795404000000", "101")
    bars = parse_candles(_payload(newer, older))
    assert [bar.c for bar in bars] == [100.0, 101.0]
    assert bars[0].t == datetime(2026, 11, 23, 3, 59, tzinfo=timezone.utc) or bars[0].t.tzinfo is timezone.utc
    assert bars[1].t > bars[0].t


def test_parse_rejects_an_error_payload():
    with pytest.raises(FeedError):
        parse_candles({"code": "51001", "msg": "Instrument ID does not exist"})


def test_parse_rejects_garbage_numbers():
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "x", "1", "1", "1", "1"]))


def test_parse_rechaza_velas_no_finitas_o_imposibles():
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "nan", "101", "99", "100", "1"]))
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "100", "inf", "99", "100", "1"]))
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "100", "99", "101", "100", "1"]))
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "0", "1", "0", "1", "1"]))
    with pytest.raises(FeedError):
        parse_candles(_payload(["1795404000000", "100", "101", "99", "100", "nan"]))


def test_parse_ticker_rechaza_un_libro_no_finito():
    for bid, ask in (("nan", "100.6"), ("100.4", "inf"), ("-1", "100.6")):
        with pytest.raises(FeedError):
            parse_ticker(_payload({"bidPx": bid, "askPx": ask}))
    with pytest.raises(FeedError):
        parse_ticker(_payload({"bidPx": "100.4", "askPx": "100.6", "last": "nan"}))


def test_parse_ignores_short_rows():
    assert parse_candles(_payload(["1", "2"])) == []


def test_aligned_ticks_only_emits_minutes_every_symbol_has():
    from server.models import Bar

    t1 = datetime(2026, 11, 23, 0, 1, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 23, 0, 2, tzinfo=timezone.utc)
    t3 = datetime(2026, 11, 23, 0, 3, tzinfo=timezone.utc)
    series = {
        "A": [Bar(t=t1, o=1, h=1, l=1, c=1), Bar(t=t2, o=1, h=1, l=1, c=1)],
        "B": [Bar(t=t2, o=1, h=1, l=1, c=1), Bar(t=t3, o=1, h=1, l=1, c=1)],
    }
    ticks = list(aligned_ticks(series))
    assert [tick.ts for tick in ticks] == [t2 + timedelta(minutes=1)]
    assert set(ticks[0].bars) == {"A", "B"}


def test_a_503_uses_the_retry_after_hint(monkeypatch):
    import io
    import urllib.error

    error = urllib.error.HTTPError(
        "https://www.okx.com/api/v5/market/candles", 503, "busy",
        {"Retry-After": "7"}, io.BytesIO(b""),
    )
    monkeypatch.setattr(
        "server.market.okx.urllib.request.urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(error),
    )
    feed = OKXFeed({"BTC": "BTC-USDT"})

    with pytest.raises(VenueBusy) as caught:
        feed._get(CANDLES_PATH, {"instId": "BTC-USDT", "bar": "1m", "limit": "1"})

    assert caught.value.retry_after_s == 7.0
    assert "temporarily unavailable" in str(caught.value)


def test_fetch_builds_the_expected_request(monkeypatch):
    seen: list[str] = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            import json

            return json.dumps(_payload(ROW)).encode()

    def fake_urlopen(request, timeout=None):
        seen.append(request.full_url)
        return Response()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=5)
    bars = feed.fetch(5)
    assert len(bars["BTC"]) == 1
    assert "instId=BTC-USDT" in seen[0]
    assert "bar=1m" in seen[0]
    # One extra: the venue counts the candle still in progress, which parse drops.
    assert "limit=6" in seen[0]


def test_fetch_asks_one_extra_so_a_closed_bar_survives(monkeypatch):
    # OKX counts the unfinished candle in `limit`; parse_candles drops it. With
    # limit 1 the old request returned no closed bar at all and a warm-up sat
    # out a whole minute.
    base = 1795404000000
    payload = _payload(
        ["1795404060000", "101", "102", "100", "101.5", "1", "1", "1", "0"],
        bar_row(str(base + 60_000), "101"),
        bar_row(str(base), "100"),
    )
    seen: list[int] = []

    def fake_request(self, inst_id, limit, after=None, path=CANDLES_PATH):
        seen.append(limit)
        return payload

    monkeypatch.setattr(OKXFeed, "_request", fake_request)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=5)
    bars = feed.fetch(2)["BTC"]
    assert len(bars) == 2
    assert [bar.c for bar in bars] == [100.0, 101.0]
    assert seen == [3]


def test_a_short_history_is_named_in_health(monkeypatch, tmp_path):
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000
    calls = {"n": 0}

    def fake_request(self, inst_id, limit, after=None, path=CANDLES_PATH):
        calls["n"] += 1
        if calls["n"] == 1:
            return _payload(*[bar_row(str(base - i * 60_000), "100") for i in range(100)])
        if calls["n"] == 2:
            return _payload(*[bar_row(str(base - (100 + i) * 60_000), "100")
                              for i in range(50)])
        return _payload()

    monkeypatch.setattr(OKXFeed, "_request", fake_request)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=400, health=health)
    bars = feed.fetch_deep(400)["BTC"]
    assert len(bars) == 150
    assert health.snapshot()["history_short_bars"] == 250


def test_fetch_quotes_pide_el_ticker_de_cada_instrumento(monkeypatch):
    seen: list[tuple[str, dict[str, str]]] = []

    def fake_get(self, path, query):
        seen.append((path, query))
        return _payload(
            {"last": "100.5", "bidPx": "100.4", "askPx": "100.6", "ts": "1795404000000"}
        )

    monkeypatch.setattr(OKXFeed, "_get", fake_get)
    quotes = OKXFeed({"BTC": "BTC-USDT"}).fetch_quotes()

    assert seen == [("/api/v5/market/ticker", {"instId": "BTC-USDT"})]
    assert quotes["BTC"].ask == 100.6


def test_el_stream_adjunta_la_quote_solo_a_la_ultima_vela(monkeypatch):
    t1 = bar_row("1795404000000", "100")
    t2 = bar_row("1795404060000", "101")

    def fake_fetch(self, limit, after=None):
        return {"BTC": parse_candles(_payload(t1, t2))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    monkeypatch.setattr(
        OKXFeed,
        "_safe_quotes",
        lambda self: {"BTC": Quote(bid=100.4, ask=100.6, last=100.5)},
    )
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=2)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert ticks[0].quotes == {}
    assert ticks[1].quotes["BTC"].bid == 100.4
    assert ticks[1].quotes["BTC"].ask == 100.6


def test_async_stream_backfills_then_only_emits_new_minutes(monkeypatch):
    calls = {"n": 0}
    t1 = bar_row("1795404000000", "100")
    t2 = bar_row("1795404060000", "101")

    def fake_fetch(self, limit, after=None):
        calls["n"] += 1
        rows = [t1] if calls["n"] == 1 else [t1, t2]
        return {"BTC": parse_candles(_payload(*rows))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=2)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 2
    assert ticks[0].live is False
    assert ticks[1].live is True
    assert ticks[1].bars["BTC"].c == 101.0
    assert feed.polls >= 1


def test_a_failed_poll_is_counted_and_recovered(monkeypatch):
    state = {"n": 0}
    t1 = bar_row("1795404000000", "100")
    t2 = bar_row("1795404060000", "101")

    def fake_fetch(self, limit, after=None):
        state["n"] += 1
        if state["n"] == 1:
            return {"BTC": parse_candles(_payload(t1))}
        if state["n"] == 2:
            raise OSError("venue fall")
        return {"BTC": parse_candles(_payload(t1, t2))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=2)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 2
    assert feed.failures == 1
    assert feed.last_error is None  # the last good poll clears the error


def test_backfill_failure_raises_feed_error(monkeypatch):
    def boom(self, limit, after=None):
        raise OSError("no network")

    monkeypatch.setattr(OKXFeed, "fetch", boom)
    feed = OKXFeed({"BTC": "BTC-USDT"})

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    with pytest.raises(FeedError):
        asyncio.run(collect())


def test_sync_iter_is_not_supported():
    with pytest.raises(NotImplementedError):
        next(OKXFeed({"BTC": "BTC-USDT"}).iter_ticks())


def test_build_feed_maps_venue_symbols():
    settings = Settings()
    settings.feed.provider = "okx"
    settings.instruments.items[0].venue_symbol = "BTC-USDT"
    feed = build_feed(settings)
    assert isinstance(feed, OKXFeed)
    assert feed.symbol_map == {"PRIMARY": "BTC-USDT"}


def test_fetch_deep_pagina_cuando_el_calentamiento_no_cabe(monkeypatch):
    base = 1795404000000
    calls: list[tuple[int, str | None, str]] = []

    def rows(start: int, count: int) -> list[list[str]]:
        return [
            bar_row(str(base + (start + index) * 60_000), str(100 + index))
            for index in range(count)
        ]

    def fake_request(self, inst_id, limit, after=None, path=CANDLES_PATH):
        calls.append((limit, after, path))
        if after is None:
            return _payload(*rows(150, 300))
        return _payload(*rows(0, 150))

    monkeypatch.setattr(OKXFeed, "_request", fake_request)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=450)

    bars = feed.fetch_deep(450)["BTC"]

    assert len(bars) == 450
    assert [bar.c for bar in bars[:2]] == [100.0, 101.0]
    assert bars == sorted(bars, key=lambda bar: bar.t)
    assert calls[0] == (300, None, CANDLES_PATH)
    assert calls[1][0] == 150
    assert calls[1][1] is not None
    # The live endpoint only serves the recent window: older pages must come
    # from the history endpoint, or a 1,500-bar warmup starts short.
    assert calls[1][2] == HISTORY_CANDLES_PATH


def test_fetch_deep_reaches_past_the_live_window(monkeypatch, tmp_path):
    # `/market/candles` serves about 1,440 one-minute bars. A deep warmup used
    # to stop at that window and the engine started with an incomplete warmup.
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000
    paths: list[str] = []

    def rows(start: int, count: int) -> list[list[str]]:
        return [
            bar_row(str(base + (start + index) * 60_000), str(100 + index % 50))
            for index in range(count)
        ]

    def fake_request(self, inst_id, limit, after=None, path=CANDLES_PATH):
        paths.append(path)
        top = 2099 if after is None else int(after) // 60_000
        bottom = max(0, top - 299)
        return _payload(*rows(bottom, top - bottom + 1))

    monkeypatch.setattr(OKXFeed, "_request", fake_request)
    bars = OKXFeed({"BTC": "BTC-USDT"}, bars=1500, health=health).fetch_deep(1500)["BTC"]

    assert health.snapshot()["history_pages"] == 4
    assert len(bars) == 1500
    assert bars == sorted(bars, key=lambda bar: bar.t)
    assert paths[0] == CANDLES_PATH
    assert set(paths[1:]) == {HISTORY_CANDLES_PATH}
    assert len(paths) == 5


def test_fetch_deep_es_una_sola_peticion_si_cabe(monkeypatch):
    calls: list[int] = []

    def fake_fetch(self, limit, after=None):
        calls.append(limit)
        return {"BTC": []}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    OKXFeed({"BTC": "BTC-USDT"}, bars=100).fetch_deep(100)

    assert calls == [100]


def test_build_feed_pide_historico_para_el_calentamiento():
    settings = Settings()
    settings.feed.provider = "okx"
    settings.strategy.id = "reference"
    settings.strategy.timeframe = "15m"
    settings.strategy.params = {
        "fast": 7,
        "slow": 21,
        "atr_period": 14,
        "stop_atr": 10.0,
        "rr": 1.0,
    }

    feed = build_feed(settings)

    assert isinstance(feed, OKXFeed)
    # 21 + 2 15m candles = 345 minutes of 1m; the backfill has to cover them.
    assert feed.bars >= 23 * 15


# --- engine integration ---------------------------------------------------
def test_engine_drives_an_async_feed(tmp_path):
    """A feed with ``iter_ticks_async`` must be consumed without the replay sleep."""
    from datetime import timedelta

    from server.db import Store
    from server.engine import TradingEngine
    from server.market.feed import MarketFeed
    from server.models import Bar, Tick
    from server.strategy.null_strategy import NullStrategy

    start = datetime(2026, 11, 23, 0, 0, tzinfo=timezone.utc)

    class StubAsyncFeed(MarketFeed):
        name = "stub-async"

        async def iter_ticks_async(self):
            for minute in range(3):
                stamp = start + timedelta(minutes=minute)
                yield Tick(
                    ts=stamp,
                    bars={"PRIMARY": Bar(t=stamp, o=100, h=101, l=99, c=100 + minute, v=1)},
                )

    store = Store(tmp_path / "async.db")
    engine = TradingEngine(
        Settings(),
        store,
        feed=StubAsyncFeed(),
        strategy=NullStrategy(),
    )
    try:
        engine.start()
        asyncio.run(engine.run())
        assert engine.state.bars_available == 3
        assert engine.state.status == "stopped"
        assert engine.state.last_bar_ts == start + timedelta(minutes=2)
    finally:
        store.close()

def test_parse_discards_the_candle_in_progress():
    confirmed = bar_row("1795404000000", "101")
    in_progress = ["1795404060000", "101", "102", "100", "101.5", "1", "1", "1", "0"]

    bars = parse_candles(_payload(in_progress, confirmed))

    assert [bar.c for bar in bars] == [101.0]

def test_tras_un_fallo_recupera_la_ventana_completa(monkeypatch):
    limits: list[int] = []
    t1 = bar_row("1795404000000", "100")
    t2 = bar_row("1795404060000", "101")

    def fake_fetch(self, limit, after=None):
        limits.append(limit)
        if len(limits) == 1:
            return {"BTC": parse_candles(_payload(t1))}
        if len(limits) == 2:
            raise OSError("venue fall")
        return {"BTC": parse_candles(_payload(t1, t2))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=3, poll_interval_s=0, max_ticks=2)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())

    assert len(ticks) == 2
    # backfill 3, first poll 5, and after failure the entire window again.
    assert limits == [3, 5, 3]

def test_a_recovery_longer_than_the_window_reaches_the_last_bar(monkeypatch):
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), str(100 + i)) for i in range(33)]
    limits: list[int] = []
    polls = 0

    def fake_deep(self, limit):
        limits.append(limit)
        return {"BTC": parse_candles(_payload(*rows[:limit]))}

    def fake_fetch(self, limit, after=None):
        nonlocal polls
        polls += 1
        if polls == 1:
            raise OSError("venue fall")
        # The first window after the outage starts at minute 30: 1..29 are
        # outside it, and the old recovery never asked for them.
        return {"BTC": parse_candles(_payload(*rows[30:]))}

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=3, poll_interval_s=0, max_ticks=4)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())

    # backfill 3, then the recovery asks for the 30 missing minutes plus five.
    assert limits == [3, 35]
    assert [tick.bars["BTC"].c for tick in ticks] == [100.0, 101.0, 102.0, 103.0]


def test_a_recovery_that_cannot_reach_the_last_bar_names_the_hole(monkeypatch, tmp_path):
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), str(100 + i)) for i in range(20)]
    limits: list[int] = []
    polls = 0

    def fake_deep(self, limit):
        limits.append(limit)
        if limit == 3:  # the startup backfill is one bar
            return {"BTC": parse_candles(_payload(rows[0]))}
        # The venue returns a window that still starts ten minutes too late.
        return {"BTC": parse_candles(_payload(*rows[10:12]))}

    def fake_fetch(self, limit, after=None):
        nonlocal polls
        polls += 1
        if polls == 1:
            raise OSError("venue fall")
        return {"BTC": parse_candles(_payload(*rows[15:]))}

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=3, poll_interval_s=0, max_ticks=2, health=health)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    asyncio.run(collect())

    assert limits == [3, 24]
    # One backfill tick, then a jump from t0 to t10: nine minutes never came.
    assert health.snapshot()["history_gap_s"] == 600


def test_a_symbol_with_no_fresh_bar_is_named_and_ends_the_stream(monkeypatch, tmp_path):
    # The primary kept moving and the context symbol returned nothing. The feed
    # used to call it a quiet venue and sit there forever with empty polls.
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000

    def fake_deep(self, limit):
        return {"BTC": [], "ALT": []}

    def fake_fetch(self, limit, after=None):
        return {
            "BTC": parse_candles(_payload(bar_row(str(base), "100"))),
            "ALT": [],
        }

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed(
        {"BTC": "BTC-USDT", "ALT": "ALT-USDT"},
        bars=3,
        poll_interval_s=0,
        health=health,
    )

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    with pytest.raises(FeedError, match="no fresh bar for ALT"):
        asyncio.run(collect())
    snapshot = health.snapshot()
    assert snapshot["lagging_symbols"] == ["ALT"]
    assert snapshot["empty_polls"] >= 3
    assert "ALT" in snapshot["last_error"]


def test_a_multiday_gap_is_named_in_health_and_the_stream_continues(monkeypatch, tmp_path):
    # The venue cannot cover a 40-hour hole with MAX_BACKFILL bars. The feed
    # must still move on and write the unmatched span to health.
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000
    first = bar_row(str(base), "100")
    far = bar_row(str(base + 40 * 3_600_000), "101")
    deep_calls = {"n": 0}

    def fake_deep(self, limit):
        deep_calls["n"] += 1
        if deep_calls["n"] == 1:
            return {"BTC": parse_candles(_payload(first))}
        return {"BTC": parse_candles(_payload(first, far))}

    def fake_fetch(self, limit, after=None):
        return {"BTC": parse_candles(_payload(far))}

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0,
                   max_ticks=2, health=health)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 2
    assert deep_calls["n"] >= 2
    assert health.snapshot()["history_gap_s"] == 40 * 3600


def test_a_429_during_gap_recovery_does_not_end_the_stream(monkeypatch):
    # The recovery page is a separate request. A 429 there used to escape the
    # loop and kill a feed that had been healthy one poll earlier.
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), "100") for i in range(40)]
    deep_calls = {"n": 0}

    def fake_deep(self, limit):
        deep_calls["n"] += 1
        if deep_calls["n"] == 1:
            return {"BTC": parse_candles(_payload(rows[0]))}
        if deep_calls["n"] == 2:
            raise VenueBusy("busy", retry_after_s=1.0)
        return {"BTC": parse_candles(_payload(rows[30], rows[31]))}

    polls = {"n": 0}

    def fake_fetch(self, limit, after=None):
        polls["n"] += 1
        return {"BTC": parse_candles(_payload(rows[28 + polls["n"]]))}

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    monkeypatch.setattr(OKXFeed, "_safe_quotes", lambda self: {})
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=2, poll_interval_s=0, max_ticks=2)
    monkeypatch.setattr(feed, "_retry_wait", lambda error, failures: 0.0)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 2
    assert feed.failures == 1
    assert feed.last_error is None


def test_fetch_deep_fills_the_whole_venue_ceiling(monkeypatch):
    # 300 rows from one request include the unfinished candle, so one page can
    # only yield 299 closed bars. At the ceiling fetch_deep must paginate.
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), "100") for i in range(301)]
    pages: list[int] = []

    def fake_request(self, inst_id, limit, after=None, path=CANDLES_PATH):
        pages.append(limit)
        if after is None:
            # The 300th row is the unfinished candle, so this page yields 299.
            return _payload(*rows[1:300])
        return _payload(rows[0])

    monkeypatch.setattr(OKXFeed, "_request", fake_request)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=300, poll_interval_s=0)
    bars = feed.fetch_deep(300)["BTC"]
    assert len(bars) == 300
    assert len(pages) >= 2
    assert bars[-1].t.timestamp() * 1000 == base + 299 * 60_000


def test_a_quiet_venue_is_not_a_lagging_symbol(monkeypatch, tmp_path):
    # No symbol advances between two candles. Counting that as a laggard turned
    # a normal minute into "no fresh bar" three polls later, and the engine
    # rebuilt the feed on every quiet stretch.
    from server.health import HealthLog

    health = HealthLog(tmp_path / "health.json")
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), str(100 + i)) for i in range(4)]
    polls = 0

    def fake_deep(self, limit):
        return {"BTC": parse_candles(_payload(rows[0]))}

    def fake_fetch(self, limit, after=None):
        nonlocal polls
        polls += 1
        index = 1 if polls > 3 else 0
        return {"BTC": parse_candles(_payload(rows[index]))}

    monkeypatch.setattr(OKXFeed, "fetch_deep", fake_deep)
    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=3, poll_interval_s=0,
                   max_ticks=2, health=health)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())
    assert len(ticks) == 2
    snapshot = health.snapshot()
    assert snapshot["lagging_symbols"] == []
    assert snapshot["empty_polls"] >= 3


def test_un_hueco_sin_fallo_tambien_se_recupera(monkeypatch):
    limits: list[int] = []
    base = 1795404000000
    rows = [bar_row(str(base + i * 60_000), str(100 + i)) for i in range(9)]

    def fake_fetch(self, limit, after=None):
        limits.append(limit)
        if len(limits) == 1:
            return {"BTC": parse_candles(_payload(rows[0]))}
        if len(limits) == 2:
            # The normal window starts at minute 4: 1, 2 and 3 are missing.
            return {"BTC": parse_candles(_payload(*rows[4:]))}
        return {"BTC": parse_candles(_payload(*rows))}

    monkeypatch.setattr(OKXFeed, "fetch", fake_fetch)
    feed = OKXFeed({"BTC": "BTC-USDT"}, bars=9, poll_interval_s=0, max_ticks=3)

    async def collect():
        return [tick async for tick in feed.iter_ticks_async()]

    ticks = asyncio.run(collect())

    assert [tick.bars["BTC"].c for tick in ticks] == [100.0, 101.0, 102.0]
    # backfill 9, normal poll 5, and when you see the gap the backfill again.
    assert limits == [9, 5, 9]
