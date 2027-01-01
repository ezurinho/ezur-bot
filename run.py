"""Local entry point: API + engine + dashboard in one process."""

from __future__ import annotations

import argparse
import os
import webbrowser
from collections.abc import Sequence

import uvicorn

from server import __version__
from server.env import ensure_console_streams, env, env_flag


def port_number(value: str) -> int:
    """A TCP port the server can bind, or a sentence the user can act on."""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: '{value}'") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def host_address(value: str) -> str:
    """A bare bind address, or a sentence the user can act on."""
    text = value.strip()
    # `127.0.0.1:8899` is a host and a port, not a bind address: uvicorn would
    # fail with "Name or service not known" after the loopback check had already
    # sent the user to --allow-remote. A scheme or path is the same mistake.
    if not text or "://" in text or "/" in text or text.count(":") == 1:
        raise argparse.ArgumentTypeError(
            "host must be a bare address like 127.0.0.1; pass the port with --port"
        )
    return text


def dashboard_url(host: str, port: int) -> str:
    """Build a browser URL; IPv6 literals need brackets."""
    shown = f"[{host}]" if ":" in host else host
    return f"http://{shown}:{port}"


def build_parser() -> argparse.ArgumentParser:
    """Build the command line without reading the server or starting a port."""
    parser = argparse.ArgumentParser(
        description="Run the ezur bot paper terminal on one local process.",
        epilog=(
            "The dashboard is paper by default; --live starts the OKX live adapter. "
            "EZUR_HOST, EZUR_PORT, EZUR_PROFILE_DIR and EZUR_OPEN still provide the "
            "same defaults."
        ),
    )
    parser.add_argument(
        "--host",
        type=host_address,
        default=env("HOST") or "127.0.0.1",
        help="Bind address (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--allow-remote",
        action="store_true",
        help="Allow a non-loopback bind. The dashboard has no authentication.",
    )
    parser.add_argument(
        "--port",
        type=port_number,
        default=env("PORT") or "8765",
        help="Dashboard port (default: 8765).",
    )
    parser.add_argument("--profile", help="Profile directory, for example profiles/demo.")
    parser.add_argument(
        "--shared",
        action="store_true",
        help="Use the shared paper profile that the installed exe also uses (same book and market data).",
    )
    parser.add_argument("--open", action="store_true", default=env_flag("OPEN"), help="Open the dashboard in a browser.")
    parser.add_argument(
        "--live",
        action="store_true",
        help=(
            "Start the engine in live OKX mode. Needs live.broker=okx, live_enabled, "
            "live_confirmation, adapter_implemented and the OKX keys in the environment; "
            "dry_run stays on until it is turned off in the profile."
        ),
    )
    parser.add_argument("--version", action="version", version=f"ezur bot {__version__}")
    return parser


def engine_lock_path():
    """The account lock the server takes for the active profile (same rule as desktop.py)."""
    from pathlib import Path

    profile = env("PROFILE_DIR")
    if profile:
        db = Path(profile) / "terminal.db"
    else:
        database = env("DB_PATH")
        db = Path(database) if database else Path("data") / "terminal.db"
    return db.with_name(db.stem + ".lock")


def attach_to_running(args: argparse.Namespace) -> bool:
    """One engine per account: a second start hands over to the live dashboard."""
    from server.runtime import find_running

    record = find_running(engine_lock_path(), timeout=2.0)
    if not record:
        return False
    print(f"engine already running at {record['url']} (pid {record.get('pid', '?')}) - attaching, not starting a second one")
    if args.open:
        webbrowser.open(record["url"])
    return True


def main(argv: Sequence[str] | None = None) -> None:
    ensure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)
    loopback = {"127.0.0.1", "localhost", "::1"}
    if args.host.strip().lower() not in loopback and not args.allow_remote:
        parser.error("--host outside loopback requires --allow-remote; the dashboard has no authentication")
    if args.host.strip().lower() not in loopback:
        # The origin guard still has to accept the host the operator chose;
        # otherwise --allow-remote starts a server that answers 403 to every
        # request from the network.
        os.environ["EZUR_ALLOWED_HOST"] = args.host.strip().lower()
        print("WARNING: the dashboard is exposed without authentication; use only on a trusted network.")
    if args.live:
        os.environ["EZUR_MODE"] = "live"
    if args.profile:
        os.environ["EZUR_PROFILE_DIR"] = args.profile
    elif args.shared and not os.environ.get("EZUR_PROFILE_DIR"):
        from pathlib import Path

        from server.paths import adopt_shared_profile, shared_profile_dir

        target = shared_profile_dir("okx")
        if not (target / "config.json").is_file():
            adopt_shared_profile([Path("profiles") / "okx"])
        os.environ["EZUR_PROFILE_DIR"] = str(target)
    if attach_to_running(args):
        return
    from server.runtime import port_in_use

    host = args.host.strip()
    if port_in_use(host, args.port):
        print(f"port {args.port} is already in use on {host} - attaching, not starting a second one")
        if args.open:
            webbrowser.open(dashboard_url(host, args.port))
        return
    if args.open:
        webbrowser.open(dashboard_url(host, args.port))
    # serve() runs the restart supervisor: an update restarts the server in place
    # on the same port, and a crashed generation comes back with a short backoff.
    # EZUR_RESTART_SUPERVISOR=0 (or --no-supervisor) keeps the old single-shot run.
    from server.env import env_flag

    if env_flag("RESTART_SUPERVISOR", True):
        from server.main import serve

        serve(host=args.host, port=args.port)
    else:
        uvicorn.run("server.main:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
