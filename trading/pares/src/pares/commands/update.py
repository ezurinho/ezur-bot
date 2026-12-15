"""CLI commands: update check."""

from __future__ import annotations

import json

import typer

from pares import __version__
from pares.cli_helpers import console
from pares.update_check import check_for_update


def update_check(
    force: bool = typer.Option(
        False,
        "--force",
        help="Ignore the six-hour cache and ask the release feed again.",
    ),
    as_json: bool = typer.Option(
        False,
        "--json",
        help="Print the status as one JSON object for scripts.",
    ),
) -> None:
    """Show the installed version and the latest public release."""
    status = check_for_update(__version__, force=force)
    if as_json:
        # One JSON object on stdout, the same fields as /api/update: current,
        # latest, update_available, release_url, error, checked_at and cached.
        print(json.dumps(status, sort_keys=True, ensure_ascii=False))
        return
    latest = status["latest"] or "not checked"
    console.print(f"[bold]Pares[/bold] {status['current']} · latest {latest}")
    if status.get("error"):
        console.print(f"[yellow]{status['error']}[/yellow]")
    if status["update_available"]:
        console.print(f"Update available: {status['release_url']}")
        console.print("From a source checkout: git pull")
    elif status["latest"]:
        console.print("This version is current.")
    if status.get("checked_at"):
        cached = " (cached)" if status.get("cached") else ""
        console.print(f"checked {status['checked_at']}{cached}")


def register(app: typer.Typer) -> None:
    """Attach the command to the root app."""
    app.command(name="update-check")(update_check)
