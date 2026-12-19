from __future__ import annotations

import pytest

from desktop import build_parser


@pytest.mark.parametrize("value", ["65536", "70000", "-1"])
def test_a_desktop_port_outside_the_tcp_range_is_a_usage_error(value, capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["--port", value])

    assert stopped.value.code == 2
    assert "port must be between 0 and 65535" in capsys.readouterr().err


def test_zero_still_asks_for_a_free_port():
    assert build_parser().parse_args(["--port", "0"]).port == 0


def test_notify_error_writes_to_the_log_stream_without_a_window(capsys, monkeypatch):
    import desktop

    monkeypatch.setattr(desktop.sys, "platform", "linux")
    desktop.notify_error("ezur could not find its dashboard")

    assert "ezur could not find its dashboard" in capsys.readouterr().err


def test_a_missing_dashboard_exits_with_a_clear_message(tmp_path, monkeypatch, capsys):
    import desktop

    monkeypatch.setattr(desktop, "prepare_frozen_home", lambda: tmp_path)
    monkeypatch.setattr(
        desktop, "setup_logging", lambda debug: tmp_path / "desktop.log"
    )
    monkeypatch.setattr(desktop.sys, "platform", "linux")
    # Isolated shared account: never hand over to the real engine on this PC.
    monkeypatch.setenv("EZUR_HOME", str(tmp_path / "home"))
    for name in ("EZUR_PROFILE_DIR", "EZUR_DB_PATH", "EZUR_CONFIG_PATH"):
        monkeypatch.delenv(name, raising=False)

    assert desktop.main([]) == 3
    assert "could not find its dashboard" in capsys.readouterr().err


def test_self_test_and_nowindow_use_their_own_smoke_lock(tmp_path, monkeypatch):
    import desktop

    monkeypatch.setenv("TERMINAL_DB_PATH", str(tmp_path / "terminal.db"))
    monkeypatch.delenv("EZUR_DB_PATH", raising=False)
    monkeypatch.delenv("PROFILE_DIR", raising=False)
    monkeypatch.delenv("EZUR_PROFILE_DIR", raising=False)
    assert desktop.runtime_lock_path() == tmp_path / "terminal.lock"
    assert desktop.runtime_lock_path(smoke=True) == tmp_path / "terminal-smoke.lock"
    assert desktop.account_lock_path() == tmp_path / "terminal.lock"


def test_wait_for_instance_to_exit_returns_promptly_without_a_holder(tmp_path):
    import desktop

    lock = tmp_path / "terminal.lock"
    assert desktop.wait_for_instance_to_exit(lock, timeout=2.0) is True


def test_wait_for_instance_to_exit_waits_while_a_holder_is_alive(tmp_path, monkeypatch):
    import desktop

    lock = tmp_path / "terminal.lock"
    lock.write_text("x", encoding="utf-8")
    calls = {"n": 0}

    def held(path, timeout=0.0):
        calls["n"] += 1
        return calls["n"] < 3

    monkeypatch.setattr(desktop, "lock_held", held)
    monkeypatch.setattr(desktop, "lock_owner_pid", lambda path: None)
    monkeypatch.setattr(desktop.time, "sleep", lambda seconds: None)
    assert desktop.wait_for_instance_to_exit(lock, timeout=5.0) is True
    assert calls["n"] == 3
