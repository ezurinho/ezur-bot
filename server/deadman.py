"""Dead-man switch heartbeat.

A dead-man endpoint is the opposite of a webhook: it expects a ping every
``interval_s`` and raises the alarm when the pings stop. That silence is the
only signal that survives a powered-off machine or a dead network, so this
sender is deliberately independent from the engine and from the alert queue.

The watchdog owns it. If the watchdog process, the machine or the network dies,
the pings stop and the external service alerts. A server-only failure is still
the watchdog's job, not the heartbeat's.

Design rules:

* One daemon thread. The watchdog never waits for the network.
* No tight retries: the next scheduled beat is the retry. A dead network must
  not turn into a busy loop.
* Failures are counted and logged only on the state transition, not once per
  minute. The URL is a credential and is never written to a log or snapshot.
"""

from __future__ import annotations

import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

LOGGER = logging.getLogger(__name__)
USER_AGENT = "ezur-deadman/1"
MIN_INTERVAL_S = 5.0


def validate_deadman_url(url: str) -> str:
    """Return a usable URL or raise without echoing the secret."""
    value = (url or "").strip()
    parsed = urlsplit(value)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("deadman_url debe ser una URL http(s) con host")
    return value


def _error_label(error: BaseException) -> str:
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code}"
    if isinstance(error, urllib.error.URLError):
        return "sin conexión"
    if isinstance(error, TimeoutError):
        return "timeout"
    text = str(error)
    if text.startswith("HTTP ") and text[5:].isdigit():
        return text
    return type(error).__name__


class DeadmanHeartbeat:
    """Send periodic GETs to a dead-man ping URL.

    ``transport`` exists so tests can count pings without opening a socket. It
    receives the URL and returns an HTTP status code. The default transport uses
    ``urllib`` and accepts any 2xx response, which is what Healthchecks.io,
    Cronitor and UptimeRobot heartbeat URLs return.
    """

    def __init__(
        self,
        url: str,
        *,
        interval_s: float = 60.0,
        timeout_s: float = 5.0,
        transport: Callable[[str], int] | None = None,
        logger: logging.Logger | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.url = validate_deadman_url(url)
        interval = float(interval_s)
        if interval < MIN_INTERVAL_S:
            raise ValueError(f"deadman_interval_s debe ser al menos {MIN_INTERVAL_S:g} s")
        timeout = float(timeout_s)
        if timeout <= 0:
            raise ValueError("deadman timeout debe ser positivo")
        self.interval_s = interval
        self.timeout_s = timeout
        self._transport = transport or self._get
        self._logger = logger or LOGGER
        self._clock = clock
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._attempts = 0
        self._sent = 0
        self._failed = 0
        self._last_status: int | None = None
        self._last_error: str | None = None
        self._last_ok_ts: float | None = None
        self._failing = False

    # --- public API -------------------------------------------------------
    def start(self) -> bool:
        """Start the sender, pinging immediately. Idempotent."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return False
            self._stop.clear()
            self._thread = threading.Thread(
                target=self._run, name="deadman", daemon=True
            )
            self._thread.start()
            return True

    def stop(self, timeout_s: float | None = None) -> None:
        """Stop the sender and wait briefly for the in-flight request."""
        self._stop.set()
        with self._lock:
            thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(
                timeout=self.timeout_s + 1.0 if timeout_s is None else timeout_s
            )
        with self._lock:
            self._thread = None

    def send_once(self) -> bool:
        """Send one ping on the calling thread and return whether it arrived."""
        with self._lock:
            self._attempts += 1
        try:
            status = int(self._transport(self.url))
            if not 200 <= status < 300:
                raise RuntimeError(f"HTTP {status}")
        except Exception as error:  # noqa: BLE001 - a ping must never kill the watchdog
            with self._lock:
                self._failed += 1
                self._last_error = _error_label(error)
                transition = not self._failing
                self._failing = True
            if transition:
                self._logger.warning(
                    "dead-man: ping falló (%s)", self._last_error
                )
            return False
        with self._lock:
            self._sent += 1
            self._last_status = status
            self._last_ok_ts = self._clock()
            self._last_error = None
            recovered = self._failing
            self._failing = False
        if recovered:
            self._logger.info("dead-man: ping recuperado")
        return True

    def snapshot(self) -> dict[str, Any]:
        """Counters without the URL: the ping URL carries the access token."""
        with self._lock:
            return {
                "enabled": True,
                "interval_s": self.interval_s,
                "attempts": self._attempts,
                "sent": self._sent,
                "failed": self._failed,
                "last_status": self._last_status,
                "last_error": self._last_error,
                "last_ok_ts": self._last_ok_ts,
            }

    @property
    def running(self) -> bool:
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    # --- internals --------------------------------------------------------
    def _get(self, url: str) -> int:
        request = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT}, method="GET"
        )
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            return int(getattr(response, "status", 200))

    def _run(self) -> None:
        while not self._stop.is_set():
            self.send_once()
            if self._stop.wait(self.interval_s):
                return
