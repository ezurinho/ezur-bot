"""A bind address is an address, not a URL and not a host:port pair."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
import typer

from pares.commands.serve import _display_url, serve


def _config():
    return SimpleNamespace(settings=SimpleNamespace(app_port=8787))


def test_a_url_is_rejected_before_the_remote_advice():
    # A pasted dashboard URL used to be read as a remote bind: the message
    # offered --allow-remote, and that exposed the dashboard and then failed
    # with "Name or service not known".
    with pytest.raises(typer.BadParameter) as error:
        serve(
            host="http://127.0.0.1",
            port=None,
            config_dir=Path("config"),
            allow_remote=False,
            public_host=None,
        )
    message = str(error.value)
    assert "bare address" in message
    assert "--allow-remote" not in message


def test_a_host_with_a_port_points_to_the_port_flag():
    with pytest.raises(typer.BadParameter) as error:
        serve(
            host="127.0.0.1:8787",
            port=None,
            config_dir=Path("config"),
            allow_remote=False,
            public_host=None,
        )
    assert "--port" in str(error.value)


def test_an_ipv6_address_is_shown_with_brackets():
    assert _display_url("::1", 8787) == "http://[::1]:8787"
    assert _display_url("[::1]", 8787) == "http://[::1]:8787"
    assert _display_url("127.0.0.1", 8787) == "http://127.0.0.1:8787"


def test_a_bracketed_ipv6_bind_is_unwrapped_for_uvicorn(capsys):
    with patch("pares.commands.serve._load", return_value=_config()), \
            patch("pares.api.app.create_app"), \
            patch("uvicorn.run") as run:
        serve(
            host="[::1]",
            port=8787,
            config_dir=Path("config"),
            allow_remote=False,
            public_host=None,
        )
    assert run.call_args.kwargs["host"] == "::1"
    assert "http://[::1]:8787" in capsys.readouterr().out


def test_a_wildcard_bind_prints_a_usable_url_and_names_the_bind(capsys):
    # 0.0.0.0 is a listen address. A browser cannot open it, so the banner
    # points at loopback and keeps the real bind beside it.
    with patch("pares.commands.serve._load", return_value=_config()), \
            patch("pares.api.app.create_app"), \
            patch("uvicorn.run") as run:
        serve(
            host="0.0.0.0",
            port=8787,
            config_dir=Path("config"),
            allow_remote=True,
            public_host=None,
        )
    out = capsys.readouterr().out
    assert "http://127.0.0.1:8787" in out
    assert "bind 0.0.0.0:8787" in out
    assert "http://0.0.0.0" not in out
    assert run.call_args.kwargs["host"] == "0.0.0.0"


def test_a_wildcard_ipv6_bind_prints_a_bracketed_loopback_url(capsys):
    with patch("pares.commands.serve._load", return_value=_config()), \
            patch("pares.api.app.create_app"), \
            patch("uvicorn.run"):
        serve(
            host="::",
            port=8787,
            config_dir=Path("config"),
            allow_remote=True,
            public_host=None,
        )
    out = capsys.readouterr().out
    assert "http://[::1]:8787" in out
    assert "bind [::]:8787" in out


def test_the_banner_names_the_proxy_host(capsys):
    with patch("pares.commands.serve._load", return_value=_config()), \
            patch("pares.api.app.create_app"), \
            patch("uvicorn.run"):
        serve(
            host="127.0.0.1",
            port=None,
            config_dir=Path("config"),
            allow_remote=False,
            public_host="pares.example.com",
        )
    out = capsys.readouterr().out
    assert "http://127.0.0.1:8787" in out
    assert "proxy Host: pares.example.com" in out
