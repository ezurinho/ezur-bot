"""Automatic update loop: check, verify, install and restart with no clicks.

The loop runs in a daemon thread inside the server. It checks the release
every few hours (and once after start), and only installs when the release
passed every guard in `server.update.check`: newer version, signed checksum,
matching digest and size, not a bad build and not a rollback. Any error keeps
the running version and is recorded; the next cycle tries again.

`EZUR_AUTO_UPDATE=0` turns the automatic install off (the version chip still
works by hand). `EZUR_UPDATE_CHECK=0` turns every check off.
`EZUR_UPDATE_INTERVAL_S` and `EZUR_UPDATE_FIRST_DELAY_S` tune the timing.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .env import env, env_flag
from .update import DEFAULT_URL, check, install
from .update_state import UpdateState

LOGGER = logging.getLogger("ezur.auto_update")
DEFAULT_INTERVAL_S = 6 * 3600
DEFAULT_FIRST_DELAY_S = 45.0


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _seconds(name: str, default: float) -> float:
    raw = env(name)
    if raw is None:
        return default
    try:
        return max(0.0, float(raw))
    except ValueError:
        return default


def _default_stop() -> None:
    """Leave after the new exe was started, so it can take the account lock."""

    def leave() -> None:
        time.sleep(1.0)
        os._exit(0)

    threading.Thread(target=leave, name="ezur-update-exit", daemon=True).start()


class AutoUpdater:
    """One check-and-install cycle, plus the thread that repeats it."""

    def __init__(
        self,
        *,
        current_version: str | None = None,
        url: str | None = None,
        state: UpdateState | None = None,
        target: Path | str | None = None,
        port: int | None = None,
        installed: Path | str | None = None,
        frozen: bool | None = None,
        check_fn: Callable[..., dict[str, Any]] = check,
        install_fn: Callable[..., dict[str, Any]] = install,
        stop_fn: Callable[[], None] | None = None,
        interval: float = DEFAULT_INTERVAL_S,
        first_delay: float = DEFAULT_FIRST_DELAY_S,
        enabled: bool = True,
        busy_fn: Callable[[], bool] | None = None,
        on_event: Callable[[str, str], None] | None = None,
    ) -> None:
        self.current_version = current_version or __version__
        self.url = url or DEFAULT_URL
        self.state = state or UpdateState()
        self.target = Path(target) if target is not None else None
        self.port = port
        self.installed = Path(installed) if installed is not None else None
        self.frozen = frozen
        self.check_fn = check_fn
        self.install_fn = install_fn
        self.stop_fn = stop_fn or _default_stop
        self.interval = max(0.0, float(interval))
        self.first_delay = max(0.0, float(first_delay))
        self.enabled = bool(enabled)
        self.busy_fn = busy_fn
        self.on_event = on_event
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._done = False
        self._status: dict[str, Any] = {
            "enabled": self.enabled,
            "state": "idle" if self.enabled else "off",
            "last_check": None,
            "last_error": None,
            "version": None,
            "checks": 0,
        }

    def status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._status)

    def _set(self, **changes: Any) -> None:
        with self._lock:
            self._status.update(changes)

    def _event(self, level: str, message: str) -> None:
        LOGGER.info("%s", message)
        if self.on_event is not None:
            try:
                self.on_event(level, message)
            except Exception:  # noqa: BLE001 - a log sink must not stop an update
                LOGGER.exception("update event sink failed")

    def run_once(self) -> dict[str, Any]:
        """Check once and install when the release passed every guard."""
        if not self.enabled:
            self._set(state="off")
            return self.status()
        if self._done:
            return self.status()
        if self.busy_fn is not None and self.busy_fn():
            self._set(state="deferred")
            return self.status()
        self._set(state="checking")
        try:
            status = self.check_fn(self.url, self.current_version, state=self.state)
        except Exception as error:  # noqa: BLE001 - a check must never crash the app
            self._set(
                state="error",
                last_check=_iso_now(),
                last_error=f"{type(error).__name__}: {error}"[:200],
                checks=int(self._status.get("checks", 0)) + 1,
            )
            return self.status()
        self._set(
            last_check=_iso_now(),
            checks=int(self._status.get("checks", 0)) + 1,
        )
        if not isinstance(status, dict):
            self._set(state="error", last_error="the check returned no data")
            return self.status()
        if status.get("error"):
            self._set(state="error", last_error=str(status["error"])[:200])
            return self.status()
        if not status.get("available"):
            self._set(state="idle", last_error=None, version=None)
            return self.status()
        if not status.get("installable"):
            reason = (
                status.get("blocked_reason")
                or status.get("signature_error")
                or "the release is not installable"
            )
            self._set(state="blocked", last_error=str(reason)[:200], version=status.get("latest"))
            self._event("warn", f"update {status.get('latest')} blocked: {reason}")
            return self.status()
        if self.target is None:
            self._set(state="error", last_error="no install target")
            return self.status()
        self._set(state="downloading", version=status.get("latest"), last_error=None)
        try:
            self.install_fn(
                status,
                self.target,
                state=self.state,
                port=self.port,
                installed=self.installed,
                frozen=self.frozen,
            )
        except Exception as error:  # noqa: BLE001 - keep the old version and report
            self._set(
                state="error",
                last_error=f"{type(error).__name__}: {error}"[:200],
            )
            self._event("warn", f"auto update failed: {error}")
            return self.status()
        self._done = True
        self._set(state="done", version=status.get("latest"), last_error=None)
        self._event("info", f"auto update installed {status.get('latest')}; restarting")
        try:
            self.stop_fn()
        except Exception:  # noqa: BLE001 - the new exe is already started
            LOGGER.exception("could not stop the old process after the update")
        return self.status()

    def _loop(self) -> None:
        if self.first_delay and self._stop.wait(self.first_delay):
            return
        while not self._stop.is_set():
            self.run_once()
            if self._done:
                return
            if self._stop.wait(self.interval):
                return

    def start(self) -> None:
        if not self.enabled or self._done:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="ezur-auto-update", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()


def build_auto_updater(
    *,
    current_version: str | None = None,
    target: Path | str | None = None,
    port: int | None = None,
    installed: Path | str | None = None,
    frozen: bool | None = None,
    state: UpdateState | None = None,
    busy_fn: Callable[[], bool] | None = None,
    on_event: Callable[[str, str], None] | None = None,
) -> AutoUpdater:
    """Read the environment and build the updater the server uses."""
    enabled = env_flag("UPDATE_CHECK", True) and env_flag("AUTO_UPDATE", True)
    url = env("UPDATE_URL", DEFAULT_URL) or DEFAULT_URL
    return AutoUpdater(
        current_version=current_version,
        url=url,
        state=state,
        target=target,
        port=port,
        installed=installed,
        frozen=frozen,
        interval=_seconds("UPDATE_INTERVAL_S", DEFAULT_INTERVAL_S),
        first_delay=_seconds("UPDATE_FIRST_DELAY_S", DEFAULT_FIRST_DELAY_S),
        enabled=enabled,
        busy_fn=busy_fn,
        on_event=on_event,
    )
