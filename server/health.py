"""What the feed last saw, written where the operator can read it.

The paper bot runs unattended, so "is it alive?" must be answerable without
the dashboard: one small JSON file, replaced atomically, with the last candle,
the poll latency and the errors in a row. A full disk must never stop the feed,
so a failed write keeps the last good file.

No Tk, no network and no engine state live here.
"""

from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


def _iso(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat()


def read_health(path: str | Path) -> dict[str, Any] | None:
    """The last written record, or None when there is no readable file."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


class HealthLog:
    """Counters of the feed loop plus the file they are written to."""

    def __init__(
        self,
        path: str | Path,
        *,
        mode: str = "paper",
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(path)
        self.mode = mode
        self._clock = clock
        self._lock = threading.Lock()
        self.started_at = float(clock())
        self.updated_at: float | None = None
        self.last_bar: datetime | None = None
        self.last_latency_s: float | None = None
        self.consecutive_errors = 0
        self.total_errors = 0
        self.polls = 0
        self.last_error: str | None = None
        # A quote failure does not stop the candles, but it is the difference
        # between the measured spread and the configured fallback.
        self.quote_polls = 0
        self.quote_failures = 0
        self.last_quote_error: str | None = None
        # Rounds where the venue answered but no new aligned candle existed:
        # "up but not moving" is different from "down".
        self.empty_polls = 0
        # Rounds where bars arrived but the instruments shared no timestamp:
        # a clock or symbol-list mismatch, not an empty venue.
        self.unaligned_polls = 0
        # Stream rebuilds after a drop, and the wait that preceded each one.
        self.feed_restarts = 0
        self.last_retry_s: float | None = None
        # Longest span between the last emitted bar and the first bar the venue
        # could return after it: history that was never recovered.
        self.history_gap_s = 0
        # Pages served by the venue's history endpoint, past the live window:
        # a deep warmup or an outage older than that window needed them.
        self.history_pages = 0
        # Bars the venue could not return for a requested warm-up.
        self.history_short_bars = 0
        # Instruments that returned no fresh bar while the rest did, and for
        # how long: a dead symbol used to look like a quiet venue.
        self.lagging_symbols: list[str] = []
        self.lagging_s = 0
        # A record exists before the first poll: a venue that never answers
        # still leaves "starting" beside the book instead of no file at all.
        self._write(self._payload(self.started_at))

    def poll_ok(
        self,
        *,
        last_bar: datetime | None = None,
        latency_s: float | None = None,
        now: float | None = None,
    ) -> None:
        moment = self._clock() if now is None else float(now)
        with self._lock:
            self.updated_at = moment
            self.polls += 1
            self.consecutive_errors = 0
            self.last_error = None
            if last_bar is not None:
                self.last_bar = last_bar
            if latency_s is not None:
                self.last_latency_s = max(0.0, float(latency_s))
            self._write(self._payload(moment))

    def poll_failed(self, error: object, *, now: float | None = None) -> None:
        moment = self._clock() if now is None else float(now)
        with self._lock:
            self.updated_at = moment
            self.consecutive_errors += 1
            self.total_errors += 1
            self.last_error = str(error)[:300]
            self._write(self._payload(moment))

    def quote_ok(self) -> None:
        """A ticker answered; the candle status does not change."""
        with self._lock:
            self.quote_polls += 1
            self.last_quote_error = None
            self._write(self._payload(self.updated_at or self._clock()))

    def quote_failed(self, error: object) -> None:
        """The spread fell back to the fixed value; keep it visible."""
        with self._lock:
            self.quote_failures += 1
            self.last_quote_error = str(error)[:300]
            self._write(self._payload(self.updated_at or self._clock()))

    def poll_empty(self) -> None:
        """A poll ran but emitted no tick: the feed is up and not moving."""
        with self._lock:
            self.empty_polls += 1
            self._write(self._payload(self.updated_at or self._clock()))

    def poll_unaligned(self) -> None:
        """Bars arrived but no minute was common to every instrument."""
        with self._lock:
            self.unaligned_polls += 1
            self._write(self._payload(self.updated_at or self._clock()))

    def history_gap(self, seconds: float) -> None:
        """Record a recovery that could not reach the last emitted bar."""
        with self._lock:
            self.history_gap_s = max(self.history_gap_s, int(max(0.0, float(seconds))))
            self._write(self._payload(self.updated_at or self._clock()))

    def history_page(self) -> None:
        """One page came from the history endpoint, not the live window."""
        with self._lock:
            self.history_pages += 1
            self._write(self._payload(self.updated_at or self._clock()))

    def history_short(self, bars: int) -> None:
        """The venue could not return the whole warm-up it was asked for."""
        with self._lock:
            self.history_short_bars = max(self.history_short_bars, int(max(0, bars)))
            self._write(self._payload(self.updated_at or self._clock()))

    def lagging(self, symbols: list[str], seconds: float = 0.0) -> None:
        """Name the instruments with no fresh bar; an empty list clears them."""
        with self._lock:
            if not symbols and not self.lagging_symbols:
                return
            self.lagging_symbols = list(symbols)
            self.lagging_s = max(self.lagging_s, int(max(0.0, float(seconds))))
            self._write(self._payload(self.updated_at or self._clock()))

    def feed_restarted(self, wait_s: float, *, error: object | None = None) -> None:
        """The engine rebuilt the stream after this wait."""
        with self._lock:
            self.feed_restarts += 1
            self.last_retry_s = max(0.0, float(wait_s))
            if error is not None:
                self.last_error = str(error)[:300]
            self._write(self._payload(self.updated_at or self._clock()))

    def snapshot(self) -> dict[str, Any]:
        """The same payload that goes to disk, without writing it."""
        with self._lock:
            return self._payload(self.updated_at or self._clock())

    def _payload(self, moment: float) -> dict[str, Any]:
        last_bar = _iso(self.last_bar) if self.last_bar is not None else None
        status = "starting" if self.polls == 0 else (
            "ok" if self.consecutive_errors == 0 else "error"
        )
        return {
            "mode": self.mode,
            "status": status,
            "started_at": _iso(datetime.fromtimestamp(self.started_at, tz=timezone.utc)),
            "updated_at": _iso(datetime.fromtimestamp(moment, tz=timezone.utc)),
            "last_bar": last_bar,
            "last_bar_age_s": (
                max(0, int(moment - self.last_bar.timestamp()))
                if self.last_bar is not None
                else None
            ),
            "latency_ms": (
                round(self.last_latency_s * 1000, 1)
                if self.last_latency_s is not None
                else None
            ),
            "consecutive_errors": self.consecutive_errors,
            # The readiness panel already counts failures; keep both: the
            # consecutive run and the total since this process started.
            "total_errors": self.total_errors,
            "polls": self.polls,
            "last_error": self.last_error,
            "quote_polls": self.quote_polls,
            "quote_failures": self.quote_failures,
            "last_quote_error": self.last_quote_error,
            "empty_polls": self.empty_polls,
            "unaligned_polls": self.unaligned_polls,
            "feed_restarts": self.feed_restarts,
            "history_gap_s": self.history_gap_s,
            "history_pages": self.history_pages,
            "history_short_bars": self.history_short_bars,
            "lagging_symbols": self.lagging_symbols,
            "lagging_s": self.lagging_s,
            "last_retry_s": (
                round(self.last_retry_s, 3)
                if self.last_retry_s is not None
                else None
            ),
        }

    def _write(self, payload: dict[str, Any]) -> None:
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(temporary, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        except OSError:
            # A full disk or a locked file must not stop the feed: the last
            # good record stays where the operator can read it.
            try:
                if temporary.exists():
                    temporary.unlink()
            except OSError:
                pass


__all__ = ["HealthLog", "read_health"]
