"""Fresh public crypto candles shared by the web run and the packaged exe.

The OKX one-minute feed needs tens of thousands of one-minute candles to warm a
4h strategy and OKX now refuses part of the history from some regions. This
module asks public candle endpoints for bars at the strategy timeframe, tries
several venues in order (OKX first, then Binance Vision, Kraken, Coinbase), writes the
result to one shared CSV folder and feeds closed bars to the engine. A failed
request falls back to the saved cache; the engine's freshness check then blocks
new entries while that cached data is too old. No API key, no account, no
order.
"""

from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import math
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

from ..models import Bar, Tick
from ..paths import market_data_dir
from ..resample import timeframe_minutes
from .feed import MarketFeed

HEADER = ["ts", "symbol", "o", "h", "l", "c", "v"]
SOURCES = ("okx", "binance", "kraken", "coinbase")
USER_AGENT = "ezur-bot/0.2"
BINANCE_URL = "https://data-api.binance.vision/api/v3/klines"
KRAKEN_URL = "https://api.kraken.com/0/public/OHLC"
COINBASE_URL = "https://api.exchange.coinbase.com/products/{pair}/candles"
OKX_URL = "https://www.okx.com/api/v5/market/candles"
BINANCE_INTERVALS = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1h", "2h": "2h", "4h": "4h", "1d": "1d"}
KRAKEN_INTERVALS = {"1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60, "4h": 240, "1d": 1440}
COINBASE_GRANULARITY = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "6h": 21600, "1d": 86400}
OKX_BARS = {"1m": "1m", "5m": "5m", "15m": "15m", "30m": "30m", "1h": "1H", "2h": "2H", "4h": "4H", "1d": "1D"}
BINANCE_PAIRS = {"BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT", "BNB": "BNBUSDT", "XRP": "XRPUSDT"}
KRAKEN_PAIRS = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD"}
COINBASE_PAIRS = {"BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "XRP": "XRP-USD"}
KEEP_ROWS = 6000


class FreshFeedError(RuntimeError):
    """The public sources refused or returned data we cannot use."""


def _utc(moment: datetime | None = None) -> datetime:
    stamp = moment or datetime.now(timezone.utc)
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


def _iso(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


def _request_json(url: str, params: dict[str, str] | None = None, timeout: float = 15.0) -> Any:
    query = f"?{urllib.parse.urlencode(params)}" if params else ""
    request = urllib.request.Request(url + query, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _bars_from(rows: Iterable[tuple[datetime, float, float, float, float, float]], limit: int) -> list[Bar]:
    unique: dict[datetime, Bar] = {}
    for stamp, o, h, low, c, v in rows:
        try:
            bar = Bar(t=stamp, o=float(o), h=float(h), l=float(low), c=float(c), v=float(v or 0.0))
        except (TypeError, ValueError):
            continue
        if all(math.isfinite(x) for x in (bar.o, bar.h, bar.l, bar.c, bar.v)):
            unique[bar.t] = bar
    return sorted(unique.values(), key=lambda bar: bar.t)[-max(1, int(limit)):]


def _merge_bars(*groups: Iterable[Bar]) -> list[Bar]:
    unique: dict[datetime, Bar] = {}
    for group in groups:
        for bar in group:
            unique[bar.t] = bar
    return sorted(unique.values(), key=lambda bar: bar.t)


def parse_binance(payload: Any, interval: str, now: datetime | None = None, limit: int = 300) -> list[Bar]:
    """Closed klines from the Binance Vision public endpoint."""
    if isinstance(payload, dict):
        raise FreshFeedError(f"Binance error: {payload.get('msg') or payload}")
    if not isinstance(payload, list):
        raise FreshFeedError("Binance payload is not a list")
    moment = _utc(now)
    minutes = timeframe_minutes(interval)
    rows = []
    for item in payload:
        if not isinstance(item, list) or len(item) < 7:
            continue
        try:
            opened = int(item[0])
            close_ms = int(item[6])
            o, h, low, c, v = (float(item[index]) for index in range(1, 6))
        except (TypeError, ValueError):
            continue
        # The candle still in progress has closeTime in the future: never use it.
        if close_ms / 1000 > moment.timestamp() or opened + minutes * 60_000 > int(moment.timestamp() * 1000):
            continue
        rows.append((_iso(opened), o, h, low, c, v))
    return _bars_from(rows, limit)


def parse_kraken(payload: Any, interval: str, now: datetime | None = None, limit: int = 300) -> list[Bar]:
    """Closed OHLC rows from Kraken's public OHLC endpoint."""
    if not isinstance(payload, dict) or payload.get("error"):
        raise FreshFeedError(f"Kraken error: {(payload or {}).get('error')}")
    result = payload.get("result") or {}
    rows_raw = next((value for key, value in result.items() if key != "last" and isinstance(value, list)), None)
    if rows_raw is None:
        raise FreshFeedError("Kraken returned no OHLC rows")
    moment = _utc(now).timestamp()
    step = timeframe_minutes(interval) * 60
    rows = []
    for item in rows_raw:
        if not isinstance(item, list) or len(item) < 7:
            continue
        try:
            opened = int(item[0])
            o, h, low, c, v = (float(item[index]) for index in (1, 2, 3, 4, 6))
        except (TypeError, ValueError):
            continue
        if opened + step > moment:
            continue
        rows.append((_iso(opened * 1000), o, h, low, c, v))
    return _bars_from(rows, limit)


def parse_coinbase(payload: Any, interval: str, now: datetime | None = None, limit: int = 300) -> list[Bar]:
    """Closed candles from Coinbase Exchange (newest first: time, low, high, open, close, volume)."""
    if isinstance(payload, dict):
        raise FreshFeedError(f"Coinbase error: {payload.get('message') or payload}")
    if not isinstance(payload, list):
        raise FreshFeedError("Coinbase payload is not a list")
    moment = _utc(now).timestamp()
    step = COINBASE_GRANULARITY.get(interval)
    if step is None:
        raise FreshFeedError(f"Coinbase does not serve {interval} candles")
    rows = []
    for item in payload:
        if not isinstance(item, list) or len(item) < 6:
            continue
        try:
            opened = int(item[0])
            low, h, o, c, v = (float(item[index]) for index in range(1, 6))
        except (TypeError, ValueError):
            continue
        if opened + step > moment:
            continue
        rows.append((_iso(opened * 1000), o, h, low, c, v))
    return _bars_from(rows, limit)


def parse_okx(payload: Any, interval: str, now: datetime | None = None, limit: int = 300) -> list[Bar]:
    """Closed OKX spot/swap candles (row: ts, o, h, l, c, vol, ..., confirm)."""
    if not isinstance(payload, dict) or payload.get("code") not in (None, "0"):
        raise FreshFeedError(f"OKX error: {(payload or {}).get('code')} {(payload or {}).get('msg')}")
    moment = _utc(now).timestamp()
    step = timeframe_minutes(interval) * 60
    rows = []
    for item in payload.get("data") or []:
        if not isinstance(item, list) or len(item) < 6:
            continue
        try:
            opened = int(item[0]) // 1000
            o, h, low, c, v = (float(item[index]) for index in (1, 2, 3, 4, 5))
        except (TypeError, ValueError):
            continue
        if len(item) > 8 and str(item[8]) != "1":
            continue
        if opened + step > moment:
            continue
        rows.append((_iso(opened * 1000), o, h, low, c, v))
    return _bars_from(rows, limit)


def fetch_from_source(
    source: str,
    symbol: str,
    interval: str,
    limit: int,
    *,
    timeout: float = 15.0,
    now: datetime | None = None,
) -> list[Bar]:
    """One public source, one symbol, closed bars oldest first."""
    need = max(1, int(limit))
    if source == "binance":
        pair = BINANCE_PAIRS.get(symbol.upper(), f"{symbol.upper()}USDT")
        step = BINANCE_INTERVALS.get(interval)
        if step is None:
            raise FreshFeedError(f"Binance does not serve {interval} candles")
        collected: list[Bar] = []
        end_time: int | None = None
        while len(collected) < need:
            want = min(1000, need - len(collected) + 1)
            params = {"symbol": pair, "interval": step, "limit": str(want)}
            if end_time is not None:
                params["endTime"] = str(end_time)
            payload = _request_json(BINANCE_URL, params, timeout)
            chunk = parse_binance(payload, interval, now=now, limit=need)
            if not chunk:
                break
            collected = _merge_bars(chunk, collected)
            # The newest page carries the candle still in progress, which the
            # parser drops: one short of the request is still a full page.
            if len(chunk) < want - 1:
                break
            end_time = int(chunk[0].t.timestamp() * 1000) - 1
        return collected[-need:]
    if source == "kraken":
        pair = KRAKEN_PAIRS.get(symbol.upper())
        step = KRAKEN_INTERVALS.get(interval)
        if pair is None or step is None:
            raise FreshFeedError(f"Kraken does not serve {symbol} {interval}")
        payload = _request_json(KRAKEN_URL, {"pair": pair, "interval": str(step)}, timeout)
        return parse_kraken(payload, interval, now=now, limit=need)
    if source == "coinbase":
        pair = COINBASE_PAIRS.get(symbol.upper())
        gran = COINBASE_GRANULARITY.get(interval)
        if pair is None or gran is None:
            raise FreshFeedError(f"Coinbase does not serve {symbol} {interval}")
        payload = _request_json(COINBASE_URL.format(pair=pair), {"granularity": str(gran)}, timeout)
        return parse_coinbase(payload, interval, now=now, limit=need)
    if source == "okx":
        inst = f"{symbol.upper()}-USDT"
        bar = OKX_BARS.get(interval)
        if bar is None:
            raise FreshFeedError(f"OKX does not serve {interval} candles")
        collected = []
        after: int | None = None
        while len(collected) < need:
            want = min(300, need - len(collected) + 1)
            params = {"instId": inst, "bar": bar, "limit": str(want)}
            if after is not None:
                params["after"] = str(after)
            payload = _request_json(OKX_URL, params, timeout)
            chunk = parse_okx(payload, interval, now=now, limit=need)
            if not chunk:
                break
            collected = _merge_bars(chunk, collected)
            # The newest page carries the candle still in progress, which the
            # parser drops: one short of the request is still a full page.
            if len(chunk) < want - 1:
                break
            after = int(chunk[0].t.timestamp() * 1000)
        return collected[-need:]
    raise FreshFeedError(f"unknown public source: {source}")


def fetch_with_fallback(
    symbol: str,
    interval: str,
    limit: int,
    *,
    sources: Iterable[str] = SOURCES,
    timeout: float = 15.0,
    now: datetime | None = None,
) -> tuple[list[Bar], str]:
    """Try each public source in order and return the first useful answer.

    A long backfill (more than one page of candles) keeps asking the next
    source and returns the longest history any of them gave.
    """
    need = max(1, int(limit))
    errors: list[str] = []
    best: tuple[list[Bar], str] | None = None
    for source in sources:
        try:
            bars = fetch_from_source(source, symbol, interval, need, timeout=timeout, now=now)
        except Exception as error:  # noqa: BLE001 - another public source may answer
            errors.append(f"{source}: {error}")
            continue
        if len(bars) >= need:
            return bars, source
        if bars and (best is None or len(bars) > len(best[0])):
            best = (bars, source)
        if need <= 300 and len(bars) >= min(need, 20):
            return bars, source
    if best is not None:
        return best
    raise FreshFeedError("; ".join(errors) or f"no public candles for {symbol} {interval}")


def _cache_paths(symbol: str, timeframe: str, directory: Path) -> tuple[Path, Path]:
    stem = f"{symbol.upper()}_{timeframe}"
    return directory / f"{stem}.csv", directory / f"{stem}.meta.json"


def _read_cache_file(path: Path, symbol: str) -> dict[datetime, Bar]:
    bars: dict[datetime, Bar] = {}
    if not path.is_file():
        return bars
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if str(row.get("symbol", symbol)).upper() != symbol.upper():
                    continue
                try:
                    stamp = datetime.fromisoformat(str(row["ts"]).replace("Z", "+00:00"))
                    bar = Bar(
                        t=stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc),
                        o=float(row["o"]), h=float(row["h"]), l=float(row["l"]), c=float(row["c"]), v=float(row.get("v") or 0.0),
                    )
                except (KeyError, TypeError, ValueError):
                    continue
                bars[bar.t] = bar
    except (OSError, csv.Error, UnicodeDecodeError):
        return {}
    return bars


def write_market_cache(
    symbol: str,
    timeframe: str,
    bars: Iterable[Bar],
    *,
    source: str,
    directory: Path | str | None = None,
    keep: int = KEEP_ROWS,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Merge fresh bars into the shared CSV and replace it atomically."""
    base = Path(directory) if directory is not None else market_data_dir()
    base.mkdir(parents=True, exist_ok=True)
    path, meta_path = _cache_paths(symbol, timeframe, base)
    merged = _read_cache_file(path, symbol)
    for bar in bars:
        merged[bar.t] = bar
    ordered = sorted(merged.values(), key=lambda bar: bar.t)[-max(1, int(keep)):]
    if not ordered:
        raise FreshFeedError(f"no candles to save for {symbol} {timeframe}")
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for bar in ordered:
            writer.writerow([
                bar.t.astimezone(timezone.utc).isoformat(), symbol.upper(),
                f"{bar.o:.10g}", f"{bar.h:.10g}", f"{bar.l:.10g}", f"{bar.c:.10g}", f"{bar.v:.10g}",
            ])
    os.replace(temporary, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    meta = {
        "schema": "ezur-bot.market-cache.v1",
        "symbol": symbol.upper(),
        "timeframe": timeframe,
        "source": source,
        "fetched_at": _utc(now).isoformat(),
        "first_ts": ordered[0].t.astimezone(timezone.utc).isoformat(),
        "last_ts": ordered[-1].t.astimezone(timezone.utc).isoformat(),
        "rows": len(ordered),
        "bytes": path.stat().st_size,
        "sha256": digest,
    }
    meta_tmp = meta_path.with_name(meta_path.name + ".tmp")
    meta_tmp.write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(meta_tmp, meta_path)
    return {"path": str(path), "meta": meta}


def refresh_market_cache(
    symbols: Iterable[str],
    timeframe: str,
    limit: int,
    *,
    directory: Path | str | None = None,
    fetcher: Callable[[str, str, int], tuple[list[Bar], str]] | None = None,
    sources: Iterable[str] = SOURCES,
    timeout: float = 15.0,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Fetch fresh closed candles from public sources and save them together.

    Every symbol returns the same timestamps (the intersection), oldest first.
    A source that fails on one symbol is replaced by the next source; the
    result names the sources actually used.
    """
    wanted = [str(symbol).upper() for symbol in symbols]
    if not wanted:
        raise FreshFeedError("no symbols configured")
    need = max(1, int(limit))
    base = Path(directory) if directory is not None else market_data_dir()
    lookup: dict[str, dict[datetime, Bar]] = {}
    used: list[str] = []
    for symbol in wanted:
        try:
            if fetcher is not None:
                bars, source = fetcher(symbol, timeframe, need)
            else:
                bars, source = fetch_with_fallback(symbol, timeframe, need, sources=sources, timeout=timeout, now=now)
        except Exception as error:  # noqa: BLE001
            raise FreshFeedError(f"{symbol} {timeframe}: {error}") from error
        if not bars:
            raise FreshFeedError(f"{symbol} {timeframe}: public sources returned no closed candles")
        cached = _read_cache_file(_cache_paths(symbol, timeframe, base)[0], symbol)
        merged = _merge_bars(cached.values(), bars)[-need:]
        lookup[symbol] = {bar.t: bar for bar in merged if now is None or bar.t + timedelta(minutes=timeframe_minutes(timeframe)) <= _utc(now)}
        used.append(source)
    common = sorted(set.intersection(*(set(bars) for bars in lookup.values())))
    common = common[-need:]
    if not common:
        raise FreshFeedError(f"no aligned closed candles for {', '.join(wanted)} {timeframe}")
    aligned = {symbol: [lookup[symbol][stamp] for stamp in common] for symbol in wanted}
    source_label = ",".join(dict.fromkeys(used))
    for symbol in wanted:
        write_market_cache(symbol, timeframe, aligned[symbol], source=source_label, directory=base, now=now)
    return {
        "symbols": wanted,
        "timeframe": timeframe,
        "bars": aligned,
        "sources": used,
        "source": source_label,
        "fetched_at": _utc(now).isoformat(),
        "last_bar": common[-1],
        "directory": str(base),
    }


def read_market_cache(
    symbols: Iterable[str],
    timeframe: str,
    *,
    directory: Path | str | None = None,
) -> dict[str, Any]:
    """Read the last saved candles; raises when the cache is missing or empty."""
    wanted = [str(symbol).upper() for symbol in symbols]
    base = Path(directory) if directory is not None else market_data_dir()
    lookup: dict[str, dict[datetime, Bar]] = {}
    sources: list[str] = []
    for symbol in wanted:
        path, meta_path = _cache_paths(symbol, timeframe, base)
        bars = _read_cache_file(path, symbol)
        if not bars:
            raise FreshFeedError(f"no cached candles for {symbol} {timeframe} in {base}")
        lookup[symbol] = bars
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(meta, dict) and meta.get("source"):
                sources.append(str(meta["source"]))
        except (OSError, ValueError):
            pass
    common = sorted(set.intersection(*(set(bars) for bars in lookup.values())))
    if not common:
        raise FreshFeedError(f"cached candles for {', '.join(wanted)} do not share timestamps")
    return {
        "symbols": wanted,
        "timeframe": timeframe,
        "bars": {symbol: [lookup[symbol][stamp] for stamp in common] for symbol in wanted},
        "source": ",".join(dict.fromkeys(sources)) if sources else "cache",
        "last_bar": common[-1],
        "cached": True,
    }


class PublicCandleFeed(MarketFeed):
    """Closed public candles at the strategy timeframe, polled for new bars.

    Startup asks for ``bars`` closed candles (enough for the strategy warm-up)
    and replays them; the last one is marked live so readiness and freshness
    start from the real last close. Later polls ask for a small window and only
    emit bars newer than the last emitted one. All network work runs in a
    worker thread so the event loop keeps serving the dashboard.
    """

    name = "public"

    def __init__(
        self,
        symbols: Iterable[str],
        timeframe: str = "4h",
        *,
        bars: int = 260,
        poll_interval_s: float = 15.0,
        timeout_s: float = 15.0,
        health: Any | None = None,
        directory: Path | str | None = None,
        fetcher: Callable[[str, str, int], tuple[list[Bar], str]] | None = None,
        sources: Iterable[str] = SOURCES,
        max_ticks: int | None = None,
        retry_max_s: float = 300.0,
    ) -> None:
        self.symbols = [str(symbol).upper() for symbol in symbols]
        if not self.symbols:
            raise ValueError("symbols cannot be empty")
        self.timeframe = timeframe
        self.minutes = timeframe_minutes(timeframe)
        self.bars = max(2, int(bars))
        self.poll_interval_s = max(1.0, float(poll_interval_s))
        self.timeout_s = max(1.0, float(timeout_s))
        self.health = health
        self.directory = Path(directory) if directory is not None else None
        self.fetcher = fetcher
        self.sources = tuple(sources)
        self.max_ticks = max_ticks
        self.retry_max_s = max(1.0, float(retry_max_s))
        self.polls = 0
        self.failures = 0
        self.consecutive_failures = 0
        self.last_error: str | None = None
        self.last_source: str | None = None

    def iter_ticks(self):  # pragma: no cover - async is the real path
        raise NotImplementedError("PublicCandleFeed is async: use iter_ticks_async() from the engine")

    def _fetch(self, limit: int) -> dict[str, Any]:
        if self.fetcher is not None:
            return refresh_market_cache(
                self.symbols, self.timeframe, limit, directory=self.directory, fetcher=self.fetcher
            )
        return refresh_market_cache(
            self.symbols, self.timeframe, limit, directory=self.directory, fetcher=None,
            sources=self.sources, timeout=self.timeout_s,
        )

    def _wait(self, failures: int) -> float:
        return min(self.retry_max_s, self.poll_interval_s * (2 ** min(max(0, failures - 1), 4)))

    async def iter_ticks_async(self):
        emitted = 0
        backfill_done = False
        last_stamp: datetime | None = None
        while True:
            if backfill_done:
                await asyncio.sleep(self.poll_interval_s)
            started = time.monotonic()
            batch: dict[str, Any] | None = None
            try:
                limit = self.bars if not backfill_done else 3
                batch = await asyncio.to_thread(self._fetch, limit)
                self.polls += 1
                self.consecutive_failures = 0
                self.last_error = None
                self.last_source = batch.get("source")
                if self.health is not None:
                    self.health.poll_ok(last_bar=batch.get("last_bar"), latency_s=time.monotonic() - started)
            except Exception as error:  # noqa: BLE001 - a public venue must degrade, not crash
                self.failures += 1
                self.consecutive_failures += 1
                self.last_error = str(error)
                if self.health is not None:
                    self.health.poll_failed(error)
                if not backfill_done:
                    try:
                        cached = await asyncio.to_thread(read_market_cache, self.symbols, self.timeframe, directory=self.directory)
                        batch = cached
                        self.last_source = f"{cached.get('source') or 'cache'} (cache)"
                    except Exception:  # noqa: BLE001 - no cache yet: retry shortly
                        batch = None
                if batch is None:
                    await asyncio.sleep(self._wait(self.consecutive_failures))
                    continue
            bars_by_symbol = batch["bars"]
            first_series = bars_by_symbol[self.symbols[0]]
            backfill = not backfill_done
            stamps = [bar.t for bar in first_series]
            if last_stamp is not None:
                stamps = [stamp for stamp in stamps if stamp > last_stamp]
            lookup = {symbol: {bar.t: bar for bar in bars_by_symbol[symbol]} for symbol in self.symbols}
            for index, stamp in enumerate(stamps):
                tick_ts = stamp + timedelta(minutes=self.minutes)
                last_backfill = backfill and index == len(stamps) - 1
                live = bool(not backfill or last_backfill)
                tick = Tick(
                    ts=tick_ts,
                    bars={symbol: lookup[symbol][stamp] for symbol in self.symbols},
                    live=live,
                )
                last_stamp = stamp
                emitted += 1
                yield tick
                if self.max_ticks is not None and emitted >= self.max_ticks:
                    return
            backfill_done = True
