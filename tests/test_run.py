from __future__ import annotations

import pytest

from run import build_parser


def test_help_describes_the_entry_point(capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["--help"])
    assert stopped.value.code == 0
    output = capsys.readouterr().out
    assert "ezur bot paper terminal" in output
    assert "--profile" in output
    assert "--host" in output
    assert "--port" in output


def test_defaults_stay_local(monkeypatch):
    for name in ("EZUR_HOST", "TERMINAL_HOST", "EZUR_PORT", "TERMINAL_PORT", "EZUR_OPEN", "TERMINAL_OPEN"):
        monkeypatch.delenv(name, raising=False)
    args = build_parser().parse_args([])
    assert args.host == "127.0.0.1"
    assert args.port == 8765
    assert args.open is False
    assert args.profile is None


def test_flags_override_the_defaults():
    args = build_parser().parse_args(
        ["--host", "127.0.0.2", "--port", "9000", "--profile", "profiles/demo", "--open"]
    )
    assert args.host == "127.0.0.2"
    assert args.port == 9000
    assert args.profile == "profiles/demo"
    assert args.open is True


def test_a_host_with_a_port_is_a_usage_error(capsys):
    # `--host 127.0.0.1:8899` used to pass the loopback check, then failed in
    # uvicorn with "Name or service not known" after suggesting --allow-remote.
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["--host", "127.0.0.1:8899"])
    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "bare address" in error
    assert "--port" in error


def test_a_host_with_a_scheme_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["--host", "http://127.0.0.1", "--allow-remote"])
    assert stopped.value.code == 2
    assert "bare address" in capsys.readouterr().err


def test_an_invalid_port_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args(["--port", "not-a-port"])
    assert stopped.value.code == 2
    assert "invalid int value" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["0", "70000", "-1"])
def test_a_port_outside_the_tcp_range_is_a_usage_error(value, capsys):
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args([f"--port={value}"])
    assert stopped.value.code == 2
    assert "port must be between 1 and 65535" in capsys.readouterr().err


def test_an_out_of_range_port_in_the_environment_is_a_usage_error(monkeypatch, capsys):
    monkeypatch.setenv("EZUR_PORT", "70000")
    with pytest.raises(SystemExit) as stopped:
        build_parser().parse_args([])
    assert stopped.value.code == 2
    assert "port must be between 1 and 65535" in capsys.readouterr().err
