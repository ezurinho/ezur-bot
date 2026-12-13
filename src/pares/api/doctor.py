"""Read-only setup check for the dashboard.

The doctor reads saved data and the latest public release. It does not write,
start a backtest, open a position or need an exchange account.
"""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Any

RELEASES = "https://api.github.com/repos/ezurinho/pares/releases/latest"


def _version(value: str | None) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", str(value or ""))[:3])


def latest_release(repo_url: str = RELEASES, timeout: float = 2.0) -> str | None:
    """Return the latest tag without a token. A failure is not an app error."""
    request = urllib.request.Request(
        repo_url,
        headers={"User-Agent": "pares-doctor", "Accept": "application/vnd.github+json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read(200_000))
        tag = str(payload.get("tag_name") or "").strip().lstrip("v")
        return tag or None
    except Exception:
        return None


def build_doctor(
    version: str,
    latest: str | None,
    overview: dict[str, Any] | None,
    walkforward: dict[str, Any] | None,
    error: str | None = None,
) -> dict[str, Any]:
    """Build the screen from saved data. No network and no writes here."""
    overview = overview or {}
    walkforward = walkforward or {}
    symbols = overview.get("symbols")
    if not isinstance(symbols, list):
        symbols = (overview.get("summary") or {}).get("symbols") or []
    reports = overview.get("reports")
    if not isinstance(reports, list):
        reports = []

    missing: list[str] = []
    if not symbols:
        missing.append("No market data. Run the data update first.")
    if not walkforward.get("available"):
        missing.append("No saved walk-forward report. Run `pares walkforward --save`.")
    if not reports:
        missing.append("No saved report manifest.")

    if latest is None:
        update = "unknown"
        update_text = "Could not read the latest release."
    elif _version(version) and _version(latest) > _version(version):
        update = "newer"
        update_text = f"Release {latest} is newer."
    else:
        update = "current"
        update_text = "This version is current."

    return {
        "version": str(version),
        "latest_release": latest,
        "update": update,
        "update_text": update_text,
        "browser": "connected",
        "browser_text": "This page is open in a browser.",
        "data": {
            "symbols": len(symbols),
            "walkforward": bool(walkforward.get("available")),
            "reports": len(reports),
            "source": walkforward.get("source") or "",
        },
        "missing": missing or ["Everything needed for a paper run is present."],
        "last_error": {
            "message": error or "No error recorded.",
            "cause": "Fix the first missing item above." if error else "None.",
        },
    }
