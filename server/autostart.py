"""Auto-start with Windows, crash-restart and a real in-process restart for updates.

The user asked for an app that "never shuts down": it starts when Windows
starts, comes back if it crashes or is killed, and after an update it restarts
itself and lands on the new version. Three small pieces, all testable without
touching the real registry or spawning processes:

* `startup_command()` / `ensure_autostart()` — the current-user Run entry
  (HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run) that starts the app
  at logon: the packaged `ezur.exe --no-window` when frozen, else
  `pythonw run.py` from the repo. A `ezur-autostart.vbs` shim can be used
  instead when a script must stay hidden; the command is written verbatim.
* `RestartSupervisor` — the server's own watchdog. `note_heartbeat()` is called
  by the status endpoint; `arm_restart()` asks the launcher loop, in the same
  process, to stop the server, swap in the new build and start again. Whatever
  happens to the loop (exception, killed uvicorn thread, updated exe), it backs
  off and comes back instead of leaving the dashboard dead.
* `RestartSupervisor.request_restart()` is the only thing the update endpoint
  calls; `uvicorn` is stopped with `should_exit` and the loop starts a fresh
  one, so the port stays the same and the browser tab reconnects by itself.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "ezur"
REPO_ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Start with Windows
# ---------------------------------------------------------------------------


def startup_command(project_root: Path | None = None) -> str:
    """The command Windows runs at logon. Frozen exe first, source checkout second."""
    root = Path(project_root or REPO_ROOT)
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --no-window'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    runner = pythonw if pythonw.is_file() else Path(sys.executable)
    script = root / "run.py"
    return f'"{runner}" "{script}" --shared --port 8765'


def _winreg() -> Any | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg

        return winreg
    except ImportError:  # pragma: no cover - non-Windows
        return None


def read_autostart(value: str = RUN_VALUE) -> str | None:
    """The current Run entry, or None when the app does not start with Windows."""
    winreg = _winreg()
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            data, _kind = winreg.QueryValueEx(key, value)
            return str(data)
    except OSError:
        return None


def ensure_autostart(
    command: str | None = None,
    *,
    value: str = RUN_VALUE,
    enabled: bool = True,
) -> dict[str, Any]:
    """Register (or remove) the logon entry. Returns what it did, never raises."""
    target = command or startup_command()
    winreg = _winreg()
    if winreg is None:
        return {"supported": False, "enabled": False, "command": None}
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            if enabled:
                winreg.SetValueEx(key, value, 0, winreg.REG_SZ, target)
            else:
                try:
                    winreg.DeleteValue(key, value)
                except FileNotFoundError:
                    pass
    except OSError as error:
        logger.warning("could not update the autostart entry: %s", error)
        return {"supported": True, "enabled": read_autostart(value) is not None, "command": target, "error": str(error)}
    return {"supported": True, "enabled": enabled, "command": target if enabled else None}


def autostart_status() -> dict[str, Any]:
    """Read-only view for the UI: is the app in the logon list, with which command."""
    current = read_autostart()
    return {
        "supported": _winreg() is not None,
        "enabled": current is not None,
        "command": current,
        "expected": startup_command(),
    }


# ---------------------------------------------------------------------------
# In-process restart + crash watchdog
# ---------------------------------------------------------------------------


class RestartSupervisor:
    """Keeps the HTTP server alive and restarts it in place after an update.

    `run_server` is called once per server generation. The supervisor runs it
    on a worker thread; if the thread ends without `should_exit`, it is a
    crash: wait a short backoff and run it again. `request_restart` sets the
    stop flag of the current server; when it exits the loop builds a new one
    (fresh settings, fresh imports of the updated code) on the same port.
    """

    def __init__(
        self,
        run_server: Callable[[], Any],
        *,
        backoff: tuple[float, ...] = (0.5, 2.0, 5.0, 15.0),
        on_restart: Callable[[], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
        should_stop: Callable[[], bool] | None = None,
    ) -> None:
        self._run_server = run_server
        self._backoff = backoff
        self._on_restart = on_restart
        self._clock = clock
        self._should_stop = should_stop
        self._lock = threading.Lock()
        self._server: Any | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._restart = threading.Event()
        self._last_beat = 0.0
        self.restarts = 0
        self.crashes = 0
        self.last_error: str | None = None

    # -- signals ---------------------------------------------------------
    def note_heartbeat(self) -> None:
        self._last_beat = self._clock()

    def request_restart(self) -> bool:
        """Ask for a clean stop + a new server generation. True when armed."""
        with self._lock:
            server = self._server
            if server is None:
                return False
            self._restart.set()
            server.should_exit = True
            return True

    def stop(self) -> None:
        self._stop.set()
        self._restart.clear()
        with self._lock:
            if self._server is not None:
                self._server.should_exit = True

    @property
    def running(self) -> bool:
        thread = self._thread
        return bool(thread and thread.is_alive())

    @property
    def last_heartbeat(self) -> float:
        return self._last_beat

    # -- loop ------------------------------------------------------------
    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="ezur-supervisor", daemon=True)
        self._thread.start()

    def _install(self, server: Any) -> None:
        with self._lock:
            self._server = server

    def _loop(self) -> None:
        failures = 0
        while not self._stop.is_set():
            if self._should_stop is not None and self._should_stop():
                self._stop.set()
                break
            crashed = False
            try:
                server = self._run_server()
                self._install(server)
                if self._restart.is_set():
                    # A restart was requested before the new server was built:
                    # drop straight to a fresh generation.
                    self._restart.clear()
                server.should_exit = False if self._restart.is_set() else getattr(server, "should_exit", False)
                worker = threading.Thread(target=server.run, name="ezur-server", daemon=True)
                worker.start()
                worker.join()
            except Exception as error:  # a crash must be visible and retried
                crashed = True
                self.crashes += 1
                self.last_error = f"{type(error).__name__}: {error}"[:300]
                logger.exception("server generation failed; restarting")
            finally:
                with self._lock:
                    self._server = None
            if self._stop.is_set():
                break
            if self._should_stop is not None and self._should_stop():
                self._stop.set()
                break
            if self._restart.is_set():
                self._restart.clear()
                self.restarts += 1
                failures = 0
                logger.info("restarting the server in place (generation %d)", self.restarts + 1)
                if self._on_restart is not None:
                    try:
                        self._on_restart()
                    except Exception:  # pragma: no cover
                        logger.exception("on_restart hook failed")
                continue
            if crashed:
                wait = self._backoff[min(failures, len(self._backoff) - 1)]
                failures += 1
                logger.warning("server crashed; retrying in %.1fs", wait)
                if self._stop.wait(wait):
                    break
                self.restarts += 1
                continue
            # A clean exit that nobody asked for: treat it as a crash too.
            wait = self._backoff[min(failures, len(self._backoff) - 1)]
            failures += 1
            if self._stop.wait(wait):
                break
            self.restarts += 1
