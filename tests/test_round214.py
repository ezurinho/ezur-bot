"""0.2.14: one engine only - the CLI attaches to the running engine instead of starting a second one."""

from __future__ import annotations

import run as entry


def test_second_start_attaches_to_running_engine(monkeypatch, capsys):
    opened = []
    monkeypatch.setattr("server.runtime.find_running", lambda lock, timeout=2.0: {"url": "http://127.0.0.1:8790", "pid": 4321, "port": 8790})
    monkeypatch.setattr(entry.webbrowser, "open", lambda url: opened.append(url))
    monkeypatch.setattr("server.main.serve", lambda **kw: (_ for _ in ()).throw(AssertionError("a second engine was started")))

    entry.main(["--open"])

    out = capsys.readouterr().out
    assert "engine already running at http://127.0.0.1:8790 (pid 4321)" in out
    assert "attaching, not starting a second one" in out
    assert opened == ["http://127.0.0.1:8790"]


def test_no_running_engine_starts_normally(monkeypatch):
    started = []
    monkeypatch.setattr("server.runtime.find_running", lambda lock, timeout=2.0: None)
    monkeypatch.setattr("server.main.serve", lambda **kw: started.append(kw))

    entry.main(["--port", "8799"])

    assert started == [{"host": "127.0.0.1", "port": 8799}]


def test_attached_without_open_does_not_open_a_browser(monkeypatch, capsys):
    opened = []
    monkeypatch.setattr("server.runtime.find_running", lambda lock, timeout=2.0: {"url": "http://127.0.0.1:8765", "pid": 99, "port": 8765})
    monkeypatch.setattr(entry.webbrowser, "open", lambda url: opened.append(url))
    monkeypatch.setattr("server.main.serve", lambda **kw: (_ for _ in ()).throw(AssertionError("started")))

    entry.main([])

    assert opened == []
    assert "engine already running at http://127.0.0.1:8765" in capsys.readouterr().out


def test_lock_path_follows_profile(monkeypatch, tmp_path):
    monkeypatch.setenv("EZUR_PROFILE_DIR", str(tmp_path / "p1"))
    assert entry.engine_lock_path().name == "terminal.lock"
    assert entry.engine_lock_path().parent.name == "p1"
    monkeypatch.delenv("EZUR_PROFILE_DIR")
    monkeypatch.setenv("EZUR_DB_PATH", str(tmp_path / "x.db"))
    assert entry.engine_lock_path().name == "x.lock"
