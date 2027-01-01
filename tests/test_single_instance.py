"""Single-instance guards: run.py, serve() and the keepalive never leave a second engine."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import run as entry
from server import main as main_module
from server import runtime

ROOT = Path(__file__).resolve().parent.parent
KEEPALIVE = ROOT / "scripts" / "keepalive.ps1"
TASK_SCRIPT = ROOT / "scripts" / "tarea_programada.ps1"
FAKE_EXE = r"C:\Fake\ezur.exe"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class _Listener:
    def __enter__(self) -> int:
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.listen(5)
        return int(self._socket.getsockname()[1])

    def __exit__(self, *exc_info: object) -> None:
        self._socket.close()


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        return None


class _HealthServer:
    def __enter__(self) -> int:
        self._server = HTTPServer(("127.0.0.1", 0), _HealthHandler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return int(self._server.server_address[1])

    def __exit__(self, *exc_info: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def _write_instance(profile: Path, pid: int, url: str) -> None:
    port = int(url.rsplit(":", 1)[-1])
    (profile / "terminal.lock.instance.json").write_text(
        json.dumps({"pid": pid, "port": port, "url": url}), encoding="utf-8"
    )


def _write_health(profile: Path, age_s: int) -> None:
    stamp = (datetime.now(timezone.utc) - timedelta(seconds=age_s)).isoformat()
    (profile / "health.json").write_text(
        json.dumps({"updated_at": stamp, "status": "ok"}), encoding="utf-8"
    )


def test_port_in_use_detects_a_listener_and_a_free_port() -> None:
    with _Listener() as port:
        assert runtime.port_in_use("127.0.0.1", port) is True
        assert runtime.port_in_use("localhost", port) is True
    assert runtime.port_in_use("127.0.0.1", _free_port()) is False


def test_run_exits_cleanly_when_the_port_is_already_in_use(monkeypatch, capsys) -> None:
    started: list[dict] = []
    opened: list[str] = []
    monkeypatch.setattr("server.runtime.find_running", lambda lock, timeout=2.0: None)
    monkeypatch.setattr("server.main.serve", lambda **kw: started.append(kw))
    monkeypatch.setattr(entry.webbrowser, "open", lambda url: opened.append(url))
    with _Listener() as port:
        entry.main(["--port", str(port), "--open"])
    out = capsys.readouterr().out
    assert f"port {port} is already in use on 127.0.0.1" in out
    assert "not starting a second one" in out
    assert started == []
    assert opened == [f"http://127.0.0.1:{port}"]


def test_run_starts_normally_when_nothing_is_running(monkeypatch) -> None:
    started: list[dict] = []
    monkeypatch.setattr("server.runtime.find_running", lambda lock, timeout=2.0: None)
    monkeypatch.setattr("server.main.serve", lambda **kw: started.append(kw))
    port = _free_port()
    entry.main(["--port", str(port)])
    assert started == [{"host": "127.0.0.1", "port": port}]


def test_serve_exits_cleanly_when_the_port_is_already_in_use(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "account_lock_busy", lambda: False)
    monkeypatch.setattr(
        main_module,
        "_build_server",
        lambda host, port: (_ for _ in ()).throw(AssertionError("started a server")),
    )
    with _Listener() as port:
        assert main_module.serve(host="127.0.0.1", port=port) is None


def test_serve_exits_cleanly_when_the_account_lock_is_busy(monkeypatch) -> None:
    monkeypatch.setattr(main_module, "account_lock_busy", lambda: True)
    monkeypatch.setattr(
        main_module,
        "_build_server",
        lambda host, port: (_ for _ in ()).throw(AssertionError("started a server")),
    )
    assert main_module.serve(host="127.0.0.1", port=_free_port()) is None


def test_serve_supervisor_stops_when_the_port_is_taken(monkeypatch) -> None:
    from server import autostart

    captured: list[dict] = []

    class FakeSupervisor:
        def __init__(self, run_server, **kwargs):
            captured.append(kwargs)
            self.running = False

        def start(self) -> None:
            return None

        def stop(self) -> None:
            return None

    monkeypatch.delenv("EZUR_RESTART_SUPERVISOR", raising=False)
    monkeypatch.setattr(main_module, "account_lock_busy", lambda: False)
    monkeypatch.setattr(autostart, "RestartSupervisor", FakeSupervisor)
    monkeypatch.setattr(autostart, "ensure_autostart", lambda **kw: None)
    monkeypatch.setattr(main_module, "_build_server", lambda host, port: None)
    port = _free_port()
    main_module.serve(host="127.0.0.1", port=port)
    assert len(captured) == 1
    should_stop = captured[0]["should_stop"]
    assert callable(should_stop)
    assert should_stop() is False
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("127.0.0.1", port))
        probe.listen(5)
        assert should_stop() is True
    finally:
        probe.close()


def test_ensure_console_streams_gives_pythonw_null_streams(monkeypatch) -> None:
    from server.env import ensure_console_streams

    created: list[object] = []
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", None)
        patch.setattr(sys, "stderr", None)
        ensure_console_streams()
        created = [sys.stdout, sys.stderr]
        assert all(stream is not None for stream in created)
        assert [isinstance(stream.isatty(), bool) for stream in created] == [True, True]
        assert all(stream.fileno() >= 0 for stream in created)
        print("null stream ok")
        sys.stderr.write("null stream ok\n")
        sys.stderr.flush()
    for stream in created:
        stream.close()


def test_uvicorn_logging_works_with_the_null_streams(monkeypatch) -> None:
    import uvicorn

    from server.env import ensure_console_streams

    created: list[object] = []
    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", None)
        patch.setattr(sys, "stderr", None)
        ensure_console_streams()
        created = [sys.stdout, sys.stderr]
        config = uvicorn.Config("server.main:app", host="127.0.0.1", port=_free_port(), log_level="info")
        config.configure_logging()
    for stream in created:
        stream.close()


def test_task_script_copies_the_single_instance_keepalive() -> None:
    script = TASK_SCRIPT.read_text(encoding="utf-8")
    template = KEEPALIVE.read_text(encoding="utf-8")
    assert "ezur-paper-keepalive" in script
    assert "$keepalivePlantilla = Join-Path $PSScriptRoot 'keepalive.ps1'" in script
    assert "Copy-Item -Path $keepalivePlantilla -Destination $keepalive -Force" in script
    assert "run-hidden-ps.vbs" in script
    assert "CadaMinutos = 5" in script
    assert "installed ezur.exe --no-window" in script
    assert "__EZUR_REPO__" not in template
    assert "__EZUR_REPO__" not in script
    assert "engine-new.txt" not in template
    assert "terminal.lock.instance.json" in template
    assert "terminal.lock.owner" in template
    assert "health.json" in template
    assert "updated_at" in template
    assert "Programs\\ezur\\ezur.exe" in template
    assert "Start-Process -FilePath $exe -ArgumentList '--no-window' -WindowStyle Hidden" in template
    assert "Start-Process -FilePath $pythonw" not in template
    assert "'run.py'" not in template
    assert "Global\\ezur-paper-keepalive" in template


def _run_keepalive(profile: Path, **env_extra: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "EZUR_KEEPALIVE_PROFILE": str(profile),
        "EZUR_KEEPALIVE_EXE": FAKE_EXE,
        **env_extra,
    }
    return subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(KEEPALIVE),
            "-DryRun",
        ],
        capture_output=True,
        text=True,
        timeout=90,
        env=env,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


windows_only = pytest.mark.skipif(
    sys.platform != "win32" or shutil.which("powershell.exe") is None,
    reason="the keepalive script runs on Windows PowerShell",
)


@windows_only
def test_keepalive_dry_run_starts_the_installed_exe_when_the_engine_is_down(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    down = _run_keepalive(profile)
    assert down.returncode == 0, down.stderr
    assert "engine is down (no instance record" in down.stdout
    assert f"would start {FAKE_EXE} --no-window" in down.stdout
    assert "stop pid" not in down.stdout

    port = _free_port()
    _write_instance(profile, 999999, f"http://127.0.0.1:{port}")
    (profile / "terminal.lock.owner").write_text("999999\n2026-12-31T00:00:00+00:00\n", encoding="utf-8")
    stale = _run_keepalive(profile)
    assert stale.returncode == 0, stale.stderr
    assert "stale lock: pid 999999 is not running" in stale.stdout
    assert f"would start {FAKE_EXE} --no-window" in stale.stdout
    assert "stop pid" not in stale.stdout

    # The pid was reused by a program that is not the engine: stale, never stopped.
    _write_instance(profile, 4, f"http://127.0.0.1:{port}")
    reused = _run_keepalive(profile, EZUR_KEEPALIVE_START_GRACE_S="0")
    assert reused.returncode == 0, reused.stderr
    assert f"would start {FAKE_EXE} --no-window" in reused.stdout
    assert "stop pid" not in reused.stdout


@windows_only
def test_keepalive_dry_run_alive_needs_pid_health_and_fresh_health_json(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    with _HealthServer() as port:
        url = f"http://127.0.0.1:{port}"
        _write_instance(profile, os.getpid(), url)

        _write_health(profile, 900)
        stalled = _run_keepalive(profile, EZUR_KEEPALIVE_START_GRACE_S="0")
        assert stalled.returncode == 0, stalled.stderr
        assert "health.json is 9" in stalled.stdout
        assert f"would stop pid {os.getpid()} and start {FAKE_EXE} --no-window" in stalled.stdout

        # A fresh process still binding and polling is left alone.
        starting = _run_keepalive(profile, EZUR_KEEPALIVE_START_GRACE_S="3600")
        assert starting.returncode == 0, starting.stderr
        assert f"engine is starting (pid {os.getpid()} started" in starting.stdout
        assert "would start" not in starting.stdout

        _write_health(profile, 1)
        alive = _run_keepalive(profile, EZUR_KEEPALIVE_START_GRACE_S="0")
        assert alive.returncode == 0, alive.stderr
        assert f"engine alive (pid {os.getpid()}, health ok, health.json" in alive.stdout

    # The HTTP endpoint is gone even though health.json is fresh: not alive.
    no_http = _run_keepalive(profile, EZUR_KEEPALIVE_START_GRACE_S="0")
    assert no_http.returncode == 0, no_http.stderr
    assert "no health answer at" in no_http.stdout
    assert f"would stop pid {os.getpid()} and start {FAKE_EXE} --no-window" in no_http.stdout


@windows_only
def test_keepalive_real_mode_does_not_start_when_the_exe_is_missing(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    done = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(KEEPALIVE),
        ],
        capture_output=True,
        text=True,
        timeout=90,
        env={
            **os.environ,
            "EZUR_KEEPALIVE_PROFILE": str(profile),
            "EZUR_KEEPALIVE_EXE": str(tmp_path / "missing" / "ezur.exe"),
        },
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert done.returncode == 1, done.stdout + done.stderr
    assert "engine is down (no instance record" in done.stdout
    assert "ezur.exe not found at" in done.stdout
