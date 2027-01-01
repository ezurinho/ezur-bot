"""ezur desktop launcher: local server + native window.

It doesn't reimplement anything. Boots exactly the same `server.main:app` as `run.py`
on `127.0.0.1` with a free port, waits for it to respond and displays it in a
window (WebView2 on Windows). The driver, risk, strategies and basis of
Data is still the same objects: this is just another wrapper.

Two details that do matter for an executable:

* The server resolves `frontend/dist`, `data/` and `profiles/` **relative to
the working directory**, so the launcher unpacks and enters the per-user
folder before importing `server.main`.
* In windowed mode there is no console: if something fails, the reason will be
  `%LOCALAPPDATA%\\ezur\\logs\\desktop.log`. A silent closure without a trace is
  the worst possible failure in a desktop app.

Usage:

    python desktop.py #window
    python desktop.py --self-test # bootstrap, checks the API, and exits
    python desktop.py --no-window # windowless server (for debugging)
    python desktop.py --port 8790 # fixed port
    python desktop.py --check-update # is there a new version published?"""

from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from server.env import ensure_console_streams
from server.instance_lock import InstanceAlreadyRunning, InstanceLock
from server.paths import adopt_shared_profile, prepare_frozen_home, user_data_dir
from server.runtime import find_running

APP_NAME = "ezur"
WINDOW_TITLE = "ezur bot · trading terminal"
LOGGER = logging.getLogger("ezur.desktop")


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def state_dir() -> Path:
    path = user_data_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path


def setup_logging(debug: bool) -> Path:
    log_file = state_dir() / "logs" / "desktop.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    if is_frozen():
        # Without console, `sys.stdout`/`sys.stderr` are None: they are redirected to the log
        # so a traceback from uvicorn or webview is not lost.
        stream = open(log_file, "a", buffering=1, encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream
    logging.basicConfig(
        level=logging.DEBUG if debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(log_file, encoding="utf-8", errors="replace")],
    )
    return log_file


def emit(line: str) -> None:
    """Write one line of machine-readable output when a stdout exists.

    A windowed exe has ``sys.stdout = None`` and a PowerShell pipe can hand
    out an invalid handle (OSError 22). A handoff must never crash or block
    on a message box because nobody can read its stdout, so the line goes to
    the log when the stream is missing or broken.
    """
    stream = sys.stdout
    if stream is None:
        LOGGER.info("stdout: %s", line)
        return
    try:
        print(line, flush=True)
    except OSError:
        LOGGER.info("stdout: %s", line)


def notify_error(message: str) -> None:
    """Show a clear failure when the window has no console.

    A windowed PyInstaller build writes stderr to the log file. A user who
    never opens the log would see the window fail to appear and nothing else,
    so Windows also gets a native message box with a next step.
    """
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, WINDOW_TITLE, 0x10)
            return
        except (AttributeError, OSError):
            pass
    print(message, file=sys.stderr)


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def port_number(value: str) -> int:
    """A fixed port or zero for a free one, with no silent wrap at 65536."""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: '{value}'") from None
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 0 and 65535")
    return port


def runtime_lock_path(smoke: bool = False) -> Path:
    """The account lock the server takes for the active profile (same rule as server.main).

    `smoke` is the `--self-test` probe: it uses its own `terminal-smoke.lock`
    so a probe never collides with the account engine and never leaves the
    account lock taken. `--no-window` is a real engine run and keeps the
    account lock so a second launcher hands over to it.
    """
    from server.env import env

    profile = env("PROFILE_DIR")
    if profile:
        db = Path(profile) / "terminal.db"
    else:
        database = env("DB_PATH")
        db = Path(database) if database else Path("data") / "terminal.db"
    stem = db.stem + "-smoke" if smoke else db.stem
    return db.with_name(stem + ".lock")


def account_lock_path() -> Path:
    """The lock a live account engine holds, whatever mode this launcher runs in."""
    return runtime_lock_path(smoke=False)


def wait_for_lock_free(lock_path: Path, timeout: float = 25.0) -> bool:
    """After an update the old exe leaves the lock a moment later: wait for it."""
    deadline = time.monotonic() + timeout
    while True:
        probe = InstanceLock(lock_path)
        try:
            probe.acquire()
            probe.release()
            return True
        except InstanceAlreadyRunning:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.3)


def existing_instance(lock_path: Path) -> dict | None:
    """The live dashboard of this account when another engine already owns the book."""
    probe = InstanceLock(lock_path)
    try:
        probe.acquire()
    except InstanceAlreadyRunning:
        return find_running(lock_path, timeout=2.0)
    probe.release()
    return None


def lock_held(lock_path: Path) -> bool:
    """True when another process currently owns the account lock."""
    probe = InstanceLock(lock_path)
    try:
        probe.acquire()
    except InstanceAlreadyRunning:
        return True
    probe.release()
    return False


def lock_owner_pid(lock_path: Path) -> int | None:
    """The PID written beside the lock, if the owner file is readable."""
    try:
        first = (
            lock_path.with_name(lock_path.name + ".owner")
            .read_text(encoding="utf-8")
            .splitlines()[0]
        )
        return int(first)
    except (OSError, ValueError, IndexError):
        return None


def wait_for_instance_to_exit(lock_path: Path, timeout: float = 10.0) -> bool:
    """Wait until the owner of the lock dies or the lock is released.

    A killed server on Windows can leave the byte-range lock alive for a moment
    while the OS tears the process down. The smoke job starts a real engine
    right after stopping its probe; without this wait the engine reads
    `already_running` and exits before showing a window.
    """
    deadline = time.monotonic() + timeout
    pid = lock_owner_pid(lock_path)
    while time.monotonic() < deadline:
        if not lock_held(lock_path):
            return True
        if pid is not None:
            try:
                os.kill(pid, 0)
            except OSError:
                return True
        time.sleep(0.25)
    return not lock_held(lock_path)


def live_account_instance() -> dict | None:
    """A real account engine that answers `/api/health` for the active profile, if any."""
    account = account_lock_path()
    if account == runtime_lock_path(smoke=True):
        return None
    probe = InstanceLock(account)
    try:
        probe.acquire()
    except InstanceAlreadyRunning:
        return find_running(account, timeout=2.0)
    probe.release()
    return None


def fetch(url: str, timeout: float = 2.0) -> tuple[int, bytes]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.status, response.read()


def wait_ready(base_url: str, timeout: float = 45.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            status, _ = fetch(f"{base_url}/api/status", timeout=1.5)
            if status == 200:
                return True
        except (urllib.error.URLError, OSError, TimeoutError):
            time.sleep(0.25)
    return False


def start_server(port: int) -> tuple[object, threading.Thread]:
    """`uvicorn.Server` in a daemon thread; stops with `should_exit`.

    The server runs under the restart supervisor (`server.autostart`): an
    update asks for a restart and the supervisor builds a new generation on
    the same port in this process; a crash is retried with a short backoff
    instead of leaving the window showing a dead page.
    """
    import uvicorn

    from server.autostart import RestartSupervisor, ensure_autostart
    from server.main import app

    ensure_console_streams()

    def build() -> uvicorn.Server:
        config = uvicorn.Config(
            "server.main:app",
            host="127.0.0.1",
            port=port,
            log_level="info",
            access_log=False,
        )
        return uvicorn.Server(config)

    supervisor = RestartSupervisor(build, backoff=(0.5, 2.0, 5.0, 15.0))
    app.state.supervisor = supervisor
    app.state.port = port
    try:
        ensure_autostart(enabled=True)
    except Exception:  # noqa: BLE001 - a restricted registry must not stop the app
        LOGGER.exception("could not register the logon entry")
    supervisor.start()
    # Keep the old signature (server, thread): the proxy exposes should_exit.
    return supervisor, supervisor._thread  # type: ignore[return-value]


def self_test(base_url: str) -> int:
    """Real start without a window: health, snapshot, and UI assets."""
    health_status, health_body = fetch(f"{base_url}/api/health")
    status, body = fetch(f"{base_url}/api/status")
    payload = json.loads(body.decode("utf-8"))
    data = payload.get("data", payload)
    html_status, html = fetch(f"{base_url}/")
    html_text = html.decode("utf-8", "replace")
    report = {
        "url": base_url,
        "health_status": health_status,
        "health": json.loads(health_body.decode("utf-8")),
        "api_status": status,
        "engine_status": data.get("status"),
        "strategy": (data.get("strategy") or {}).get("id"),
        "feed": (data.get("data") or {}).get("provider"),
        "ui_status": html_status,
        "ui_has_root": 'id="root"' in html_text,
        "ui_bytes": len(html),
    }
    emit(json.dumps(report, ensure_ascii=False, indent=2))
    ok = (
        health_status == 200
        and status == 200
        and html_status == 200
        and report["ui_has_root"]
    )
    return 0 if ok else 3


def build_parser() -> argparse.ArgumentParser:
    """Build the desktop command line without starting a server."""
    parser = argparse.ArgumentParser(prog=APP_NAME, description=__doc__)
    parser.add_argument(
        "--port",
        type=port_number,
        default=0,
        help="fixed port between 1 and 65535 (0 = free port)",
    )
    parser.add_argument(
        "--self-test", action="store_true", help="start, check and exit"
    )
    parser.add_argument("--no-window", action="store_true", help="windowless server")
    parser.add_argument(
        "--check-update",
        action="store_true",
        help="check if there is a new version and exit",
    )
    parser.add_argument(
        "--updated",
        action="store_true",
        help="finish an in-app update and remove the old files",
    )
    parser.add_argument("--auto-close", type=float, default=0.0, help=argparse.SUPPRESS)
    parser.add_argument("--update-watch", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--watch-dest", default="", help=argparse.SUPPRESS)
    parser.add_argument("--watch-old", default="", help=argparse.SUPPRESS)
    parser.add_argument("--watch-port", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--watch-version", default="", help=argparse.SUPPRESS)
    parser.add_argument("--watch-timeout", type=float, default=90.0, help=argparse.SUPPRESS)
    parser.add_argument("--debug", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    ensure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.update_watch:
        # Rollback watchdog: runs before the normal startup and takes no lock.
        from server.update_state import UpdateState
        from server.update_watch import run_watch

        dest = Path(args.watch_dest) if args.watch_dest else Path(sys.executable)
        old = Path(args.watch_old) if args.watch_old else None
        return run_watch(
            dest,
            old,
            args.watch_port,
            args.watch_version,
            args.watch_timeout,
            state=UpdateState(),
        )

    root = prepare_frozen_home()
    # Before importing `server.main`: resolve dist/, data/ and profiles/ here.
    os.chdir(root)
    log_file = setup_logging(args.debug)
    LOGGER.info("startup dir=%s frozen=%s log=%s", root, is_frozen(), log_file)
    if not (
        os.getenv("EZUR_PROFILE_DIR")
        or os.getenv("DB_PATH")
        or os.getenv("CONFIG_PATH")
    ):
        # The same account folder the source run (Brave) uses: one book for the
        # exe and the browser. The old exe book in data/terminal.db is adopted
        # once, only when the shared one is empty.
        sources = [root / "data"]
        if not is_frozen():
            sources.insert(0, root / "profiles" / "okx")
        os.environ["EZUR_PROFILE_DIR"] = str(adopt_shared_profile(sources))
    if is_frozen():
        from server import __version__
        from server.update import cleanup_stale
        from server.update_state import UpdateState

        cleanup_stale(Path(sys.executable), state=UpdateState(), current_version=__version__)
        if args.updated:
            LOGGER.info("updated build started from %s", sys.executable)

    if args.check_update:
        from server import __version__
        from server.update import DEFAULT_URL, current_status

        url = os.getenv("EZUR_UPDATE_URL") or DEFAULT_URL
        status = current_status(url, __version__)
        emit(json.dumps(status, ensure_ascii=False, indent=2))
        return 1 if status.get("error") else 0

    lock_path = runtime_lock_path(smoke=args.self_test)
    if args.updated and not args.self_test:
        # The old process is still exiting and owns the lock for a moment.
        wait_for_lock_free(lock_path, timeout=25.0)
        # The previous process can outlive the lock release by a few seconds.
        # After an in-app update the new build is the engine: give it the lock
        # instead of handing over to the dying one.
        for _ in range(50):
            if not lock_held(lock_path):
                break
            time.sleep(0.2)
    running = None if args.self_test else existing_instance(lock_path)
    if running is None and not args.self_test:
        # The lock can be held by a process that is already dying (a probe the
        # job just stopped, or the previous build after an update). Give it a
        # moment; only a live dashboard is worth handing over to.
        if lock_held(lock_path):
            wait_for_instance_to_exit(lock_path, timeout=10.0)
            running = existing_instance(lock_path)
    if running is None and args.self_test:
        # A diagnostic probe never collides with the real engine on the same
        # account: it only reports that engine and exits.
        running = live_account_instance()
    if running is not None:
        # One engine per account: never a second one on the same book. The
        # window opens the dashboard that is already live, on the same data.
        LOGGER.info("another instance is running at %s; handing over", running["url"])
        emit(json.dumps({"already_running": True, **running}))
        if not args.no_window and not args.self_test:
            try:
                import webview

                webview.create_window(
                    WINDOW_TITLE,
                    running["url"],
                    width=1440,
                    height=900,
                    min_size=(1024, 640),
                    background_color="#070b11",
                )
                webview.start(
                    private_mode=False,
                    storage_path=str(state_dir() / "webview"),
                )
                return 0
            except Exception:  # noqa: BLE001 - no WebView: fall back to the browser
                LOGGER.exception(
                    "could not open the handoff window; opening the browser"
                )
                try:
                    webbrowser.open(running["url"])
                except Exception:  # noqa: BLE001 - a missing browser must not hide the message
                    LOGGER.exception("could not open the browser")
        return 0

    if not (root / "frontend" / "dist" / "index.html").is_file():
        message = (
            "ezur could not find its dashboard in "
            f"{root / 'frontend' / 'dist'}. Reinstall ezur.exe."
        )
        LOGGER.error("%s", message)
        notify_error(message)
        return 3

    port = args.port or free_port()
    base_url = f"http://127.0.0.1:{port}"
    server, thread = start_server(port)

    if not wait_ready(base_url):
        LOGGER.error("the server did not respond on %s", base_url)
        LOGGER.error("the server did not respond %s", base_url)
        return 2

    LOGGER.info("server ready in %s", base_url)

    if args.self_test:
        return self_test(base_url)

    if args.no_window:
        emit(base_url)
        try:
            while getattr(server, "running", True):
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            stop = getattr(server, "stop", None)
            if callable(stop):
                stop()
        return 0

    import webview

    window = webview.create_window(
        WINDOW_TITLE,
        base_url,
        width=1440,
        height=900,
        min_size=(1024, 640),
        background_color="#070b11",
    )

    def closer() -> None:
        time.sleep(args.auto_close)
        LOGGER.info("auto close after %.1fs", args.auto_close)
        window.destroy()

    try:
        webview.start(
            closer if args.auto_close > 0 else None,
            private_mode=False,
            storage_path=str(state_dir() / "webview"),
        )
    finally:
        stop = getattr(server, "stop", None)
        if callable(stop):
            stop()
        else:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=10)
        LOGGER.info("window closed, server stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
