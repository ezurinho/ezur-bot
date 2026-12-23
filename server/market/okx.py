"""OKX public market data feed (spot, keys never needed).

Why OKX: it is the exchange whose public REST endpoints answered from the
machine this was built on (Binance and Bybit return 451/403 by region), it
serves 1-minute candles with no key and no signing, and its payload is small
enough to parse with the standard library.

Two things this feed does that the replay feeds do not:

* **Backfill first.** The strategy needs warmup bars; without them the first
  signals would be computed on an empty history and the chart would start
  mid-air.
* **Never block the event loop.** Fetching happens in a worker thread through
  ``asyncio.to_thread`` and the loop awaits the poll interval, so the websocket
  keeps publishing snapshots while the HTTP call is in flight.

The engine only sees ``Tick`` objects, exactly like with the synthetic feed: the
adapter is the only place that knows the exchange exists.
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any, AsyncIterator, Iterator

from ..health import HealthLog
from ..models import Bar, Quote, Tick
from .feed import MarketFeed

BASE_URL = "https://www.okx.com"
CANDLES_PATH = "/api/v5/market/candles"
HISTORY_CANDLES_PATH = "/api/v5/market/history-candles"
TICKER_PATH = "/api/v5/market/ticker"
MAX_LIMIT = 300
# Security ceiling: more than this it multiplies requests without any
# strategy needs it (23 15m candles are 345 1m minutes).
MAX_BACKFILL = 1500


class FeedError(RuntimeError):
    """The venue answered something we cannot use."""


class VenueBusy(FeedError):
    """The venue asked us to wait (429 or 503), with its Retry-After hint."""

    def __init__(self, message: str, retry_after_s: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_s = retry_after_s


def retry_after_seconds(value: Any) -> float | None:
    """Seconds from a Retry-After value: delay-seconds or an HTTP-date.

    RFC 9110 allows both forms. A malformed or past date is no hint, and the
    caller falls back to its own capped exponential wait.
    """
    if value is None:
        return None
    text = str(value).strip()
    if text.isdigit():
        return float(text)
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


def parse_candles(payload: dict[str, Any]) -> list[Bar]:
    """Convert an OKX candle payload into bars, oldest first.

    OKX returns newest first as ``[ts, o, h, l, c, vol, volCcy, volCcyQuote,
    confirm]`` with millisecond timestamps as strings.
    """
    if payload.get("code") not in (None, "0"):
        raise FeedError(f"OKX error{payload.get('code')}: {payload.get('msg')}")
    rows = payload.get("data") or []
    bars: list[Bar] = []
    for row in rows:
        if len(row) < 6:
            continue
        # The last candle arrives in progress (`confirm = "0"`): its close still
        # changes. Treating it as closed sets a partial close and, once the feed
        # finally brings the same `t`, the engine no longer processes it.
        if len(row) > 8 and str(row[8]) == "0":
            continue
        try:
            open_, high, low, close = (float(row[index]) for index in (1, 2, 3, 4))
            volume = float(row[5])
            # `float('nan')` and `float('inf')` do not raise: a single bad row
            # used to travel into the indicators and poison every later signal.
            if not all(math.isfinite(value) for value in (open_, high, low, close, volume)):
                raise ValueError("price is not finite")
            if min(open_, high, low, close) <= 0 or volume < 0:
                raise ValueError("price must be positive")
            if high < max(open_, close) or low > min(open_, close) or high < low:
                raise ValueError("high and low do not match open and close")
            stamp = datetime.fromtimestamp(int(row[0]) / 1000, tz=timezone.utc)
            bars.append(
                Bar(t=stamp, o=open_, h=high, l=low, c=close, v=volume)
            )
        except (TypeError, ValueError) as error:
            raise FeedError(f"OKX invalid candle:{row!r}") from error
    bars.sort(key=lambda bar: bar.t)
    return bars


def parse_ticker(payload: dict[str, Any]) -> Quote:
    """OKX ticker real bid/ask, with its timestamp.

    The endpoint returns ``bidPx``/``askPx`` as strings; an instrument without
    book can bring them empty or at zero and it is not useful to measure the cost."""
    if payload.get("code") not in (None, "0"):
        raise FeedError(f"OKX error{payload.get('code')}: {payload.get('msg')}")
    rows = payload.get("data") or []
    if not rows:
        raise FeedError("OKX did not return ticker")
    row = rows[0]
    try:
        stamp_raw = row.get("ts")
        stamp = (
            datetime.fromtimestamp(int(stamp_raw) / 1000, tz=timezone.utc)
            if stamp_raw
            else None
        )
        last = float(row["last"]) if row.get("last") not in (None, "") else None
        bid, ask = float(row["bidPx"]), float(row["askPx"])
        # `Quote` rejects a zero or crossed book, but a NaN compares false with
        # everything and would pass with a NaN mid price.
        if not math.isfinite(bid) or not math.isfinite(ask):
            raise ValueError("bid/ask is not finite")
        if last is not None and (not math.isfinite(last) or last <= 0):
            raise ValueError("last is not finite and positive")
        return Quote(bid=bid, ask=ask, last=last, ts=stamp)
    except (KeyError, TypeError, ValueError) as error:
        raise FeedError(f"invalid OKX ticker:{row!r}") from error


def aligned_ticks(
    series: dict[str, list[Bar]], *, live: bool = True
) -> Iterator[Tick]:
    """Yield ticks only where every instrument has a bar for that minute.

    A context symbol with holes would otherwise produce a tick with a missing
    bar and silently drop the primary's candle. ``live=False`` marks the
    startup history so readiness does not error it for the first live bar.
    The tick is stamped at the candle close, like the public feed, so the
    engine reads the same clock in backtest and live.
    """
    if not series:
        return
    indexed = {symbol: {bar.t: bar for bar in bars} for symbol, bars in series.items()}
    common = set.intersection(*(set(bars) for bars in indexed.values())) if indexed else set()
    stamps = sorted({bar.t for bars in series.values() for bar in bars})
    gaps = [later - earlier for earlier, later in zip(stamps, stamps[1:], strict=False) if later > earlier]
    step = min(gaps) if gaps else timedelta(minutes=1)
    for stamp in sorted(common):
        yield Tick(
            ts=stamp + step,
            bars={symbol: indexed[symbol][stamp] for symbol in indexed},
            live=live,
        )


class OKXFeed(MarketFeed):
    name = "okx"

    def __init__(
        self,
        symbol_map: dict[str, str],
        *,
        bars: int = 240,
        poll_interval_s: float = 5.0,
        timeout_s: float = 10.0,
        max_ticks: int | None = None,
        base_url: str = BASE_URL,
        health: HealthLog | None = None,
        retry_max_s: float = 60.0,
    ) -> None:
        if not symbol_map:
            raise ValueError("symbol_map cannot be empty")
        self.symbol_map = dict(symbol_map)
        self.bars = max(2, min(int(bars), MAX_BACKFILL))
        self.poll_interval_s = max(0.0, poll_interval_s)
        self.timeout_s = timeout_s
        self.max_ticks = max_ticks
        self.base_url = base_url.rstrip("/")
        self.health = health
        self.retry_max_s = max(1.0, float(retry_max_s))
        # Rounds in a row where only part of the instruments had a fresh bar.
        self._lagging_polls = 0
        self.last_error: str | None = None
        self.polls = 0
        # Cumulative since the process started: readiness shows it.
        self.failures = 0
        # Consecutive failures drive the wait: a good poll resets it, a bad
        # hour must not leave the next blip waiting at the cap.
        self.consecutive_failures = 0
        self.quote_polls = 0
        self.quote_failures = 0
        self.last_quote_error: str | None = None
        self._last_ts: datetime | None = None

    # --- HTTP -------------------------------------------------------------
    def _get(self, path: str, query: dict[str, str]) -> dict[str, Any]:
        url = f"{self.base_url}{path}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, headers={"User-Agent": "ezur/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            # RFC 9110 allows Retry-After on both 429 and 503. The venue uses
            # 503 while it restarts, and ignoring the hint retried too early.
            if error.code in (429, 503):
                hint = retry_after_seconds(error.headers.get("Retry-After"))
                reason = ("rate limited" if error.code == 429
                          else "temporarily unavailable")
                raise VenueBusy(
                    f"OKX {reason} the request ({error.code}, "
                    f"retry after {hint:g}s)"
                    if hint is not None else f"OKX {reason} the request ({error.code})",
                    retry_after_s=hint,
                ) from error
            raise

    def _request(self, inst_id: str, limit: int, after: str | None = None,
                 path: str = CANDLES_PATH) -> dict[str, Any]:
        query = {"instId": inst_id, "bar": "1m", "limit": str(min(limit, MAX_LIMIT))}
        if after:
            query["after"] = after
        return self._get(path, query)

    def _ticker_request(self, inst_id: str) -> dict[str, Any]:
        return self._get(TICKER_PATH, {"instId": inst_id})

    def fetch(self, limit: int, after: str | None = None) -> dict[str, list[Bar]]:
        """One HTTP round trip per instrument; returns bars oldest first.

        The venue counts the candle still in progress in `limit` and
        `parse_candles` drops it (confirm 0). Ask for one extra so a caller
        still gets `limit` closed bars: with limit 1 the old request returned
        none, and a warm-up waited a whole minute for the next close. At the
        venue ceiling the extra row does not fit, so `fetch(300)` returns 299;
        `fetch_deep(300)` paginates and returns the full 300.
        """
        want = max(1, int(limit))
        result: dict[str, list[Bar]] = {}
        for internal, inst_id in self.symbol_map.items():
            payload = self._request(inst_id, min(want + 1, MAX_LIMIT), after)
            result[internal] = parse_candles(payload)[-want:]
        return result

    def fetch_deep(self, limit: int) -> dict[str, list[Bar]]:
        """Backfill of multiple pages when the warm-up does not fit on one.

        The endpoint returns at most ``MAX_LIMIT`` candles per request. one
        15m strategy with 23 warm-up candles needs 345 minutes;
        with a single page the engine started in ``warmup`` and did not evaluate
        signals until the clock completed the history. If the limit fits
        On one page the usual path is maintained, a single request."""
        if limit < MAX_LIMIT:
            return self.fetch(limit)
        result: dict[str, list[Bar]] = {}
        for internal, inst_id in self.symbol_map.items():
            collected: list[Bar] = []
            cursor: str | None = None
            path = CANDLES_PATH
            while len(collected) < limit:
                page = parse_candles(
                    self._request(
                        inst_id, min(MAX_LIMIT, limit - len(collected)), cursor,
                        path=path,
                    )
                )
                if not page:
                    break
                if path == HISTORY_CANDLES_PATH and self.health is not None:
                    # Useful for the operator: a warmup that needed exchange
                    # history is not the same as one served by the live window.
                    self.health.history_page()
                collected = page + collected
                # OKX page back: `after` asks for candles before that
                # timestamp. Go back one millisecond to avoid repeating the
                # oldest from the previous page.
                next_cursor = str(int(page[0].t.timestamp() * 1000) - 1)
                if next_cursor == cursor:
                    break
                cursor = next_cursor
                # `/market/candles` only serves the recent window (~1,440
                # one-minute bars). Anything older, and every page after the
                # newest one, comes from `/market/history-candles`; without it
                # a 1,500-bar warmup or a multi-day outage started short.
                path = HISTORY_CANDLES_PATH
            unique = {bar.t: bar for bar in collected}
            result[internal] = sorted(unique.values(), key=lambda bar: bar.t)[-limit:]
            short = int(limit) - len(result[internal])
            if short > 0 and self.health is not None:
                # The venue ran out of history before the warm-up was covered.
                # Without this the engine just sat in warmup with no reason.
                self.health.history_short(short)
        return result

    def fetch_quotes(self) -> dict[str, Quote]:
        """One quote per instrument; It is an extra request for polling."""
        return {
            internal: parse_ticker(self._ticker_request(inst_id))
            for internal, inst_id in self.symbol_map.items()
        }

    def _safe_quotes(self) -> dict[str, Quote]:
        """A fallen ticker cannot knock down the candles or the other quotes.

        One poison ticker used to discard the whole round: the healthy symbol
        lost its measured spread and fell to the fixed value for no reason.
        """
        quotes: dict[str, Quote] = {}
        errors: list[str] = []
        for internal, inst_id in self.symbol_map.items():
            try:
                quotes[internal] = parse_ticker(self._ticker_request(inst_id))
            except Exception as error:  # noqa: BLE001 - degrading is the feed contract
                errors.append(f"{internal}: {error}")
        if not quotes:
            self.quote_failures += 1
            self.last_quote_error = "; ".join(errors) or "no ticker answered"
            if self.health is not None:
                self.health.quote_failed(self.last_quote_error)
            return {}
        if errors:
            # Part of the spread is still measured; say which symbol fell back.
            self.quote_failures += 1
            self.last_quote_error = "; ".join(errors)
            if self.health is not None:
                self.health.quote_failed(self.last_quote_error)
            return quotes
        self.quote_polls += 1
        self.last_quote_error = None
        if self.health is not None:
            self.health.quote_ok()
        return quotes

    def _backoff_delay(self, failures: int) -> float:
        """Capped exponential wait with jitter, from the poll interval.

        The old wait was linear and used the cumulative counter, so after a
        long outage every later blip started at the 30 s ceiling.
        """
        base = max(1.0, self.poll_interval_s)
        capped = min(self.retry_max_s, base * (2 ** min(max(0, failures - 1), 10)))
        # The cap holds after the jitter too: 1.2 * 60 is still a 72 s wait.
        return min(self.retry_max_s, capped * random.uniform(0.8, 1.2))

    def _retry_wait(self, error: Exception, failures: int) -> float:
        """Exponential wait, raised to the server's Retry-After when it gave one.

        The hint is clipped to the local ceiling: a venue asking for an hour is
        retried at the configured cap, not later.
        """
        wait = self._backoff_delay(failures)
        hinted = getattr(error, "retry_after_s", None)
        if hinted is not None:
            wait = max(wait, min(float(hinted), self.retry_max_s))
        return wait

    # --- sync interface (kept for parity with the other feeds) ------------
    def iter_ticks(self) -> Iterator[Tick]:  # pragma: no cover - async is the real path
        raise NotImplementedError("OKXFeed is async: use iter_ticks_async() from the engine")

    async def iter_ticks_async(self) -> AsyncIterator[Tick]:
        emitted = 0
        started = time.monotonic()
        try:
            backfill = await asyncio.to_thread(self.fetch_deep, self.bars)
        except Exception as error:  # noqa: BLE001 - surfacing it as a stale feed is the point
            self.failures += 1
            self.consecutive_failures += 1
            self.last_error = str(error)
            if self.health is not None:
                self.health.poll_failed(f"backfill: {error}")
            raise FeedError(f"OKX backfill failed:{error}") from error
        if self.health is not None:
            self.health.poll_ok(
                last_bar=max(
                    (bar.t for bars in backfill.values() for bar in bars),
                    default=None,
                ),
                latency_s=time.monotonic() - started,
            )

        # The quote is current, not historical: it only accompanies the last candle of the
        # backfill, which is the most recent. The previous ones are reproduced without
        # quote and the engine charges the configured spread.
        backfill_ticks = list(aligned_ticks(backfill, live=False))
        if not backfill_ticks and self.health is not None:
            if any(backfill.values()):
                # Bars arrived; no minute was common to every instrument.
                self.health.poll_unaligned()
            else:
                self.health.poll_empty()
        quotes = await asyncio.to_thread(self._safe_quotes)
        if backfill_ticks and quotes:
            backfill_ticks[-1] = backfill_ticks[-1].model_copy(update={"quotes": quotes})

        for tick in backfill_ticks:
            # The cursor is the bar time, not the tick time (the bar close):
            # the next poll filters bars with ``bar.t > self._last_ts``.
            self._last_ts = next(iter(tick.bars.values())).t
            emitted += 1
            yield tick
            if self.max_ticks is not None and emitted >= self.max_ticks:
                return

        while True:
            await asyncio.sleep(self.poll_interval_s)
            # After a failure there may be a gap larger than the 5-inch window.
            # candles: the entire backfill is requested so as not to waste minutes.
            recovering = self.last_error is not None
            started = time.monotonic()
            try:
                batch = await asyncio.to_thread(
                    self.fetch, self.bars if recovering else 5
                )
                self.polls += 1
                self.last_error = None
                self.consecutive_failures = 0
            except Exception as error:  # noqa: BLE001 - a dead venue must degrade, not crash
                self.failures += 1
                self.consecutive_failures += 1
                self.last_error = str(error)
                if self.health is not None:
                    self.health.poll_failed(error)
                # Double the wait up to the cap, with jitter so a venue that
                # comes back does not get every client at once. Never stops:
                # the engine decides when the data is too stale.
                await asyncio.sleep(self._retry_wait(error, self.consecutive_failures))
                continue
            if self.health is not None:
                self.health.poll_ok(
                    last_bar=max(
                        (bar.t for bars in batch.values() for bar in bars),
                        default=self._last_ts,
                    ),
                    latency_s=time.monotonic() - started,
                )
            fresh = {
                symbol: [bar for bar in bars if self._last_ts is None or bar.t > self._last_ts]
                for symbol, bars in batch.items()
            }
            # A stoppage of the process (not the HTTP) or an outage longer
            # than the window leaves a hole. When the fetched window starts
            # more than two candles after the last bar issued, ask for enough
            # minutes to reach it, up to the venue ceiling: a fixed window
            # lost the first hours of a long outage even though the venue
            # could still return them.
            if self._last_ts is not None and any(batch.values()):
                oldest = min(bars[0].t for bars in batch.values() if bars)
                newest = max(bars[-1].t for bars in batch.values() if bars)
                if (oldest - self._last_ts).total_seconds() > 120:
                    span_minutes = int((newest - self._last_ts).total_seconds() // 60)
                    limit = self.bars if span_minutes <= self.bars else min(
                        MAX_BACKFILL, span_minutes + 5
                    )
                    try:
                        batch = await asyncio.to_thread(self.fetch_deep, limit)
                    except Exception as error:  # noqa: BLE001 - a failed repair must not end the feed
                        # The recovery page is a second request: a 429 here used
                        # to escape the loop and stop the stream even though the
                        # feed had been healthy a minute earlier.
                        self.failures += 1
                        self.consecutive_failures += 1
                        self.last_error = str(error)
                        if self.health is not None:
                            self.health.poll_failed(error)
                        await asyncio.sleep(self._retry_wait(error, self.consecutive_failures))
                        continue
                    fresh = {
                        symbol: [
                            bar for bar in bars if bar.t > self._last_ts
                        ]
                        for symbol, bars in batch.items()
                    }
            if not all(fresh.values()):
                moved = [symbol for symbol, bars in fresh.items() if bars]
                if not moved:
                    # Between candles no instrument advances. That is a quiet
                    # venue, not a stalled symbol: counting it raised "no fresh
                    # bar" every minute at a 5 s poll and rebuilt the feed.
                    self._lagging_polls = 0
                    if self.health is not None:
                        self.health.lagging([])
                        self.health.poll_empty()
                    continue
                # One instrument with no fresh bar while the rest move used to
                # leave the feed silent forever: empty polls and no rebuild.
                # Name the laggard, and after three rounds let the engine
                # rebuild the feed instead of waiting on a dead symbol.
                missing = [symbol for symbol, bars in fresh.items() if not bars]
                self._lagging_polls += 1
                if self.health is not None:
                    self.health.lagging(
                        missing, self._lagging_polls * self.poll_interval_s
                    )
                    self.health.poll_empty()
                if self._lagging_polls >= 3:
                    message = (
                        f"no fresh bar for {', '.join(missing)} in "
                        f"{self._lagging_polls} polls"
                    )
                    self.failures += 1
                    self.consecutive_failures += 1
                    self.last_error = message
                    if self.health is not None:
                        self.health.poll_failed(message)
                    raise FeedError(message)
                continue
            if self.health is not None:
                self.health.lagging([])
            self._lagging_polls = 0
            fresh_ticks = list(aligned_ticks(fresh))
            if fresh_ticks and self.health is not None and self._last_ts is not None:
                first_bar = next(iter(fresh_ticks[0].bars.values()))
                gap_s = (first_bar.t - self._last_ts).total_seconds()
                if gap_s > 120:
                    # The venue could not return enough history to reach the
                    # last bar (or the backfill cap did). Keep the hole
                    # visible in health instead of silently dropping it.
                    self.health.history_gap(gap_s)
            if not fresh_ticks and self.health is not None:
                # Every symbol returned bars above, so this is a clock or a
                # symbol-list mismatch, not a quiet venue.
                self.health.poll_unaligned()
            quotes = await asyncio.to_thread(self._safe_quotes)
            if fresh_ticks and quotes:
                # Only the last candle in the lot is the current one; the previous ones are
                # historical recovery and should not inherit the current spread.
                fresh_ticks[-1] = fresh_ticks[-1].model_copy(update={"quotes": quotes})
            for tick in fresh_ticks:
                self._last_ts = next(iter(tick.bars.values())).t
                emitted += 1
                yield tick
                if self.max_ticks is not None and emitted >= self.max_ticks:
                    return
