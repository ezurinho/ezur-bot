"""CLI commands: serve."""

from __future__ import annotations

from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit
import typer
from pares.cli_helpers import (
    _load,
)
from pares.cli_helpers import console


def _is_loopback(host: str) -> bool:
    """Return whether a bind address stays on this machine."""
    candidate = host.strip().strip("[]")
    if candidate.lower() == "localhost":
        return True
    try:
        return ip_address(candidate).is_loopback
    except ValueError:
        return False


def _host_only(value: str) -> str:
    """Return the hostname from a Host header value, without a port."""
    raw = value.strip()
    if not raw:
        return ""
    try:
        hostname = urlsplit(f"//{raw}").hostname
    except ValueError:
        hostname = None
    return (hostname or raw).strip("[]").lower()


def _bare_host(host: str) -> str:
    """Drop the brackets a pasted IPv6 literal may carry."""
    value = host.strip()
    if value.startswith("[") and value.endswith("]"):
        return value[1:-1].strip()
    return value


def _authority(host: str, port: int) -> str:
    """Host:port for a banner; an IPv6 address needs brackets."""
    value = _bare_host(host)
    return f"[{value}]:{port}" if ":" in value else f"{value}:{port}"


def _display_url(host: str, port: int) -> str:
    """A dashboard URL: an IPv6 address needs brackets, a name does not."""
    return "http://" + _authority(host, port)


def _display_host(host: str) -> str:
    """A wildcard bind is not a browsable address; point at loopback."""
    value = _bare_host(host)
    if value == "0.0.0.0":
        return "127.0.0.1"
    if value == "::":
        return "::1"
    return value


def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Loopback only by default."),
    port: int | None = typer.Option(None, "--port", help="Defaults to app_port in settings."),
    config_dir: Path = typer.Option(Path("config"), "--config-dir"),
    allow_remote: bool = typer.Option(
        False,
        "--allow-remote",
        help="Allow a non-loopback bind; the dashboard has no authentication and accepts only loopback, the bound host, or IP-literal hosts for a wildcard bind.",
    ),
    public_host: str | None = typer.Option(
        None,
        "--public-host",
        help="Host header a reverse proxy keeps; defaults to the bind address. A port is ignored.",
    ),
) -> None:
    """Serve the read-only dashboard (price, funding, coverage)."""
    import uvicorn

    from pares.api.app import create_app

    # A bind address is a bare host: a pasted URL or a host:port pair is a
    # typo, not a remote bind. Saying "pass --allow-remote" for those exposed
    # the dashboard and then failed with a name-resolution error.
    host = _bare_host(host)
    if host.startswith("[") != host.endswith("]"):
        raise typer.BadParameter("an IPv6 address needs both brackets")
    if not host or "://" in host or "/" in host or host.count(":") == 1:
        raise typer.BadParameter(
            "host must be a bare address such as 127.0.0.1 or localhost; "
            "pass the port with --port, not with --host"
        )

    # A pasted URL became the literal host "https": every request then got a
    # 403 from the Host guard, with no hint about the typo. Reject it here.
    public = (public_host or "").strip()
    if public and ("://" in public or "/" in public):
        raise typer.BadParameter(
            "public host must be a bare host such as pares.example.com; "
            "pass a port as host:port, not a URL"
        )

    loopback = _is_loopback(host)
    if not loopback and not allow_remote:
        typer.echo(
            f"Refusing {host!r}: not a loopback address. "
            "Pass --allow-remote to serve without authentication.",
            err=True,
        )
        raise typer.Exit(2)
    if not loopback:
        console.print(
            f"[yellow]Warning:[/yellow] the dashboard has no authentication; "
            f"binding to {host} exposes it to the network."
        )

    cfg = _load(config_dir)
    chosen = cfg.settings.app_port if port is None else port
    if not 1024 <= chosen <= 65535:
        raise typer.BadParameter("port must be between 1024 and 65535")
    allowed_host = _host_only(public) if public else ("" if loopback else _host_only(host))
    application = create_app(cfg, allowed_host=allowed_host)
    shown = _display_host(host)
    line = f"[bold]Pares[/bold] · paper · {_display_url(shown, chosen)}"
    if shown != _bare_host(host):
        # 0.0.0.0 and :: are listen addresses, not something to paste in a
        # browser. Name the bind so the operator still sees what was opened.
        line += f" · bind {_authority(host, chosen)}"
    if public:
        # The proxy keeps its own name in Host; name it so the operator can
        # check the header without opening the config or the help text.
        line += f" · proxy Host: {_host_only(public)}"
    console.print(line)
    uvicorn.run(application, host=host, port=chosen, log_level="warning")


def register(app: typer.Typer) -> None:
    """Attach the commands to the root app."""
    app.command()(serve)
