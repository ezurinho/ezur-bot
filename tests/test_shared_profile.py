"""One book for the exe and the browser: the shared account folder.

Before 0.2.02 the packaged exe kept ``%LOCALAPPDATA%/ezur/data/terminal.db``
and ``start_paper.vbs`` kept ``<repo>/profiles/okx/terminal.db``. Ezur saw
different equity, day P&L and trades in each. These tests pin the shared path,
the one-time adoption of old books and the handoff over the shared lock.
"""

from __future__ import annotations

import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from server.paths import adopt_shared_profile, shared_profile_dir, shared_root

ROOT = Path(__file__).resolve().parents[1]


def _make_book(path: Path, equity: float, trades: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
        conn.execute("CREATE TABLE trades (id INTEGER PRIMARY KEY, pnl REAL)")
        conn.execute("INSERT INTO kv VALUES ('equity', ?)", (str(equity),))
        for _ in range(trades):
            conn.execute("INSERT INTO trades (pnl) VALUES (?)", (-1.0,))
        conn.commit()
    finally:
        conn.close()


def _read_book(path: Path) -> tuple[str | None, int]:
    conn = sqlite3.connect(str(path))
    try:
        equity = conn.execute("SELECT v FROM kv WHERE k='equity'").fetchone()
        count = conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
    finally:
        conn.close()
    return (equity[0] if equity else None), int(count)


def test_shared_root_prefers_ezur_home(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("EZUR_HOME", str(tmp_path / "home"))
    assert shared_root() == tmp_path / "home"
    assert shared_profile_dir("okx") == tmp_path / "home" / "profiles" / "okx"


def test_shared_root_defaults_to_localappdata_ezur(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("EZUR_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert shared_profile_dir("okx") == tmp_path / "ezur" / "profiles" / "okx"


def test_adopt_copies_a_live_wal_book_once_and_keeps_the_newest(
    monkeypatch, tmp_path: Path
):
    """A book with rows still in its WAL (a live engine) is copied complete."""
    monkeypatch.setenv("EZUR_HOME", str(tmp_path / "home"))
    source = tmp_path / "repo-okx"
    _make_book(source / "terminal.db", 24860.0, 6)
    (source / "config.json").write_text('{"auto_start": false}', encoding="utf-8")
    # The writer holds the WAL open while the copy runs, like the live engine.
    writer = sqlite3.connect(str(source / "terminal.db"))
    try:
        writer.execute("INSERT INTO trades (pnl) VALUES (-70.0)")
        writer.commit()

        target = adopt_shared_profile([source])

        assert target == tmp_path / "home" / "profiles" / "okx"
        assert _read_book(target / "terminal.db") == ("24860.0", 7)
        assert (target / "config.json").read_text(
            encoding="utf-8"
        ) == '{"auto_start": false}'
    finally:
        writer.close()

    # The shared book is never overwritten by an older source afterwards.
    other = tmp_path / "legacy-exe-data"
    _make_book(other / "terminal.db", 1.0, 0)
    (other / "config.json").write_text('{"auto_start": true}', encoding="utf-8")
    adopt_shared_profile([other])
    assert _read_book(target / "terminal.db") == ("24860.0", 7)
    assert (target / "config.json").read_text(
        encoding="utf-8"
    ) == '{"auto_start": false}'


def test_adopt_falls_back_to_the_old_exe_folder(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("EZUR_HOME", str(tmp_path / "home"))
    legacy = tmp_path / "ezur-data"
    _make_book(legacy / "terminal.db", 1000.0, 2)
    (legacy / "config.json").write_text("{}", encoding="utf-8")
    target = adopt_shared_profile([tmp_path / "missing", legacy])
    assert _read_book(target / "terminal.db") == ("1000.0", 2)
    assert (target / "config.json").is_file()


def test_start_paper_points_at_the_shared_profile(monkeypatch, tmp_path: Path):
    import start_paper

    monkeypatch.setenv("EZUR_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(start_paper, "ROOT", tmp_path / "repo")
    _make_book(tmp_path / "repo" / "profiles" / "okx" / "terminal.db", 55.0, 1)
    (tmp_path / "repo" / "profiles" / "okx" / "config.json").write_text(
        "{}", encoding="utf-8"
    )

    profile = start_paper.profile_dir()

    assert profile == tmp_path / "home" / "profiles" / "okx"
    assert _read_book(profile / "terminal.db") == ("55.0", 1)
    # The repo copy is only a source: the running engine now uses the shared one.
    assert _read_book(tmp_path / "repo" / "profiles" / "okx" / "terminal.db") == (
        "55.0",
        1,
    )


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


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


def test_the_exe_hands_over_to_a_browser_engine_on_the_same_shared_book(tmp_path: Path):
    """Real two-process proof: engine on the shared profile, desktop finds it.

    No ``EZUR_PROFILE_DIR`` is passed to the desktop launcher: it must resolve
    the same shared folder by itself and read the same book.
    """
    home = tmp_path / "home"
    profile = home / "profiles" / "okx"
    profile.mkdir(parents=True)
    (profile / "config.json").write_text('{"auto_start": false}', encoding="utf-8")
    port = _free_port()
    env = {
        **os.environ,
        "EZUR_HOME": str(home),
        "LOCALAPPDATA": str(tmp_path / "local"),
        "EZUR_PROFILE_DIR": str(profile),
        "EZUR_AUTOSTART": "0",
        "EZUR_RESTART_APP": "0",
        "EZUR_RUNTIME_PORT": str(port),
    }
    engine = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "server.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        url = f"http://127.0.0.1:{port}"
        assert _wait_health(url), "the engine did not come up"
        # The exe starts with only the shared home: no profile env at all.
        exe_env = {
            key: value for key, value in env.items() if key != "EZUR_PROFILE_DIR"
        }
        second = subprocess.run(
            [sys.executable, "desktop.py", "--no-window"],
            cwd=str(ROOT),
            env=exe_env,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        assert second.returncode == 0, second.stderr
        payload = json.loads(second.stdout.strip().splitlines()[-1])
        assert payload["already_running"] is True
        assert payload["url"] == url
        # The dashboard the exe opens reads the shared book, not another one.
        with urllib.request.urlopen(f"{url}/api/health", timeout=5) as response:
            health = json.loads(response.read().decode("utf-8"))
        assert Path(health["storage"]["db"]) == profile / "terminal.db"
        # And the shared instance record sits beside the shared lock.
        record = json.loads(
            (profile / "terminal.lock.instance.json").read_text(encoding="utf-8")
        )
        assert record["port"] == port
    finally:
        engine.terminate()
        try:
            engine.wait(timeout=15)
        except subprocess.TimeoutExpired:
            engine.kill()
