"""Local entry point: API + engine + dashboard in one process."""

from __future__ import annotations

import argparse
import os
import webbrowser
from collections.abc import Sequence

import uvicorn

from server import __version__
from server.env import env, env_flag


def port_number(value: str) -> int:
    """A TCP port the server can bind, or a sentence the user can act on."""
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: '{value}'") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("port must be between 1 and 65535")
    return port


def dashboard_url(host: str, port: int) -> str:
    """Build a browser URL; IPv6 literals need brackets."""
    shown = f"[{host}]" if ":" in host else host
    return f"http://{shown}:{port}"


def build_parser() -> argparse.ArgumentParser:
    """Build the command line without reading the server or starting a port."""
    parser = argparse.ArgumentParser(
        description="Run the ezur bot paper terminal on one local process.",
        epilog=(
            "The dashboard is paper-only. EZUR_HOST, EZUR_PORT, EZUR_PROFILE_DIR "
            "and EZUR_OPEN still provide the same defaults."
        ),
    )
    parser.add_argument("--host", default=env("HOST") or "127.0.0.1", help="Bind address (default: 127.0.0.1).")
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
    parser.add_argument("--open", action="store_true", default=env_flag("OPEN"), help="Open the dashboard in a browser.")
    parser.add_argument("--version", action="version", version=f"ezur bot {__version__}")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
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
    if args.profile:
        os.environ["EZUR_PROFILE_DIR"] = args.profile
    if args.open:
        webbrowser.open(dashboard_url(args.host.strip(), args.port))
    uvicorn.run("server.main:app", host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
