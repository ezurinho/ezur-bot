"""Read-only setup check for the dashboard.

The doctor reads saved data and the latest public release. It does not write,
start a backtest, open a position or need an exchange account.
"""

from __future__ import annotations

import json
import re
import urllib.request
from datetime import datetime, timezone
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


def _bar_day(value: object) -> str | None:
    """Milliseconds from the overview as a UTC day. Bad input stays unknown."""
    try:
        number = float(value)
        if not number or number < 0:
            return None
        return datetime.fromtimestamp(number / 1000, timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def build_doctor(
    version: str,
    latest: str | None,
    overview: dict[str, Any] | None,
    walkforward: dict[str, Any] | None,
    error: str | None = None,
    reports_payload: dict[str, Any] | None = None,
    mode: str = "paper",
    live_enabled: bool = False,
) -> dict[str, Any]:
    """Build the screen from saved data. No network and no writes here."""
    overview = overview or {}
    walkforward = walkforward or {}
    symbols = overview.get("symbols")
    if not isinstance(symbols, list):
        symbols = (overview.get("summary") or {}).get("symbols") or []
    if not symbols:
        # The live overview uses one row per market for each symbol. Count a
        # symbol once, not once for spot and once for perp.
        series = overview.get("series")
        if isinstance(series, list):
            symbols = sorted({str(row.get("symbol")) for row in series
                              if isinstance(row, dict) and row.get("symbol")})
    reports = overview.get("reports")
    if not isinstance(reports, list):
        reports = (reports_payload or {}).get("reports")
    if not isinstance(reports, list):
        reports = []
    screen_reports = [
        row for row in reports
        if isinstance(row, dict)
        and "screen" in str(row.get("kind") or row.get("report") or "").lower()
    ]
    latest_screen = None
    if screen_reports:
        latest = max(
            screen_reports,
            key=lambda row: str(row.get("modified_at") or row.get("report") or ""),
        )
        latest_screen = str(latest.get("report") or "") or None
    quality = overview.get("quality")
    if not isinstance(quality, dict):
        quality = None
    checks = quality.get("checks") if quality else None
    if isinstance(checks, list):
        quality_checks = len(checks)
        quality_failed = sum(1 for check in checks if not check.get("passed"))
    else:
        quality_checks = int(checks or 0) if isinstance(checks, (int, float)) else 0
        failed_value = quality.get("failed") if quality else 0
        quality_failed = int(failed_value or 0) if isinstance(failed_value, (int, float)) else 0
    quality_state = ("missing" if quality is None
                     else "failed" if quality_failed or not quality.get("passed")
                     else "empty" if quality_checks == 0
                     else "passed")
    latest_bar = _bar_day(overview.get("last_bar_ts"))
    windows = walkforward.get("windows")
    windows = windows if isinstance(windows, list) else []
    latest_oos = None
    for window in reversed(windows):
        if isinstance(window, dict) and window.get("oos_end"):
            latest_oos = str(window["oos_end"])
            break

    missing: list[str] = []
    if not symbols:
        missing.append("No market data. Run the data update first.")
    if not latest_bar:
        missing.append("No recent candle is visible. Run `pares backfill`.")
    if quality_state == "failed":
        missing.append("The data quality report has failed checks. Run `pares verify-data`.")
    if quality_state == "empty":
        missing.append("The data quality report has no checks. Run `pares verify-data`.")
    if not walkforward.get("available"):
        missing.append("No saved walk-forward report. Run `pares walkforward --save`.")
    if not reports:
        missing.append("No saved report manifest.")
    paper_ok = mode == "paper" and not live_enabled
    if not paper_ok:
        # This is the first thing to fix, even when the data is ready.
        missing.insert(0, "Live mode is on. Stop and set live_enabled to false.")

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
        "paper": {"mode": mode, "live_enabled": live_enabled, "ok": paper_ok},
        "data": {
            "symbols": len(symbols),
            "walkforward": bool(walkforward.get("available")),
            "walkforward_windows": len(windows),
            "latest_oos": latest_oos,
            "reports": len(reports),
            "screen_reports": len(screen_reports),
            "latest_screen": latest_screen,
            "source": walkforward.get("source") or "",
            "latest_bar": latest_bar,
            "quality": quality_state,
            "quality_checks": quality_checks,
            "quality_failed": quality_failed,
        },
        "missing": missing or ["Everything needed for a paper run is present."],
        "next_step": ("Fix the first missing item above." if missing
                      else "Open the walk-forward timeline, then check the cost hurdle and drawdown."),
        "last_error": {
            "message": error or "No error recorded.",
            "cause": "None." if not error else "Fix the first missing item above.",
        },
    }
