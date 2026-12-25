"""One engine per account: the second window finds the first one and opens it."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from server import runtime
from server.instance_lock import InstanceLock

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def test_the_address_file_keeps_port_and_url_and_can_be_cleared(tmp_path: Path) -> None:
    lock = tmp_path / "terminal.lock"
    path = runtime.write_instance(lock, 8765, pid=1234)
    assert path == tmp_path / "terminal.lock.instance.json"
    record = runtime.read_instance(lock)
    assert record is not None
    assert record["port"] == 8765 and record["url"] == "http://127.0.0.1:8765" and record["pid"] == 1234
    # Another process cannot remove it.
    runtime.clear_instance(lock, pid=999)
    assert runtime.read_instance(lock) is not None
    runtime.clear_instance(lock, pid=1234)
    assert runtime.read_instance(lock) is None


def test_a_dead_record_is_not_reported_as_running(tmp_path: Path) -> None:
    lock = tmp_path / "terminal.lock"
    runtime.write_instance(lock, _free_port(), pid=1234)
    assert runtime.find_running(lock, timeout=0.3) is None


def test_a_live_health_answer_makes_the_record_visible(tmp_path: Path) -> None:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            body = json.dumps({"status": "ok", "service": "ezur"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        lock = tmp_path / "terminal.lock"
        runtime.write_instance(lock, httpd.server_address[1])
        record = runtime.find_running(lock, timeout=1.0)
        assert record is not None and record["port"] == httpd.server_address[1]
    finally:
        httpd.shutdown()
        httpd.server_close()


def _wait_health(url: str, seconds: float = 40.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1.0) as response:
                if response.status == 200:
                    return True
        except OSError:
            time.sleep(0.25)
    return False


def test_the_desktop_launcher_hands_over_to_the_engine_already_running(tmp_path: Path) -> None:
    """A real server owns the lock; desktop.py --no-window must not start another engine."""
    local = tmp_path / "local"
    profile = tmp_path / "profile"
    profile.mkdir(parents=True)
    (profile / "config.json").write_text('{"auto_start": false}', encoding="utf-8")
    env = {
        **os.environ,
        "LOCALAPPDATA": str(local),
        "EZUR_PROFILE_DIR": str(profile),
        "EZUR_AUTOSTART": "0",
    }
    port = _free_port()
    env["EZUR_RUNTIME_PORT"] = str(port)
    env["EZUR_RESTART_APP"] = "0"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        url = f"http://127.0.0.1:{port}"
        assert _wait_health(url), "the first server did not come up"
        lock_path = profile / "terminal.lock"
        assert (profile / "terminal.lock.instance.json").is_file()
        assert runtime.find_running(lock_path, timeout=1.5) is not None

        started = time.monotonic()
        second = subprocess.run(
            [sys.executable, "desktop.py", "--no-window"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert second.returncode == 0, second.stderr
        payload = json.loads(second.stdout.strip().splitlines()[-1])
        assert payload["already_running"] is True
        assert payload["url"] == url
        # It did not boot a second engine: it answered at once.
        assert time.monotonic() - started < 30
        # And the engine is still the first process, holding its lock.
        probe = InstanceLock(lock_path)
        try:
            probe.acquire()
            raised = False
        except Exception:  # InstanceAlreadyRunning
            raised = True
        finally:
            if probe.held:
                probe.release()
        assert raised, "the second launcher must not release or steal the lock"
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()


def test_self_test_reports_the_live_account_engine_instead_of_a_second_one(tmp_path: Path) -> None:
    """The smoke probe runs in its own lock but still hands over to the account engine."""
    local = tmp_path / "local"
    profile = tmp_path / "profile"
    profile.mkdir(parents=True)
    (profile / "config.json").write_text('{"auto_start": false}', encoding="utf-8")
    env = {
        **os.environ,
        "LOCALAPPDATA": str(local),
        "EZUR_PROFILE_DIR": str(profile),
        "EZUR_AUTOSTART": "0",
    }
    port = _free_port()
    env["EZUR_RUNTIME_PORT"] = str(port)
    env["EZUR_RESTART_APP"] = "0"
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        url = f"http://127.0.0.1:{port}"
        assert _wait_health(url), "the first server did not come up"
        probe = subprocess.run(
            [sys.executable, "desktop.py", "--self-test"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert probe.returncode == 0, probe.stderr
        payload = json.loads(probe.stdout.strip().splitlines()[-1])
        assert payload["already_running"] is True
        assert payload["url"] == url
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
