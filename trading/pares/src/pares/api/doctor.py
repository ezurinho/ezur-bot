"""Read-only setup check for the dashboard.

The doctor reads saved data and the latest public release. It does not write,
start a backtest, open a position or need an exchange account.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pares.update_check import (
    RELEASE_PAGE,
    fetch_latest_release,
    is_newer,
    parse_version,
)

RELEASES = "https://api.github.com/repos/ezurinho/pares/releases/latest"


def latest_release(repo_url: str = RELEASES, timeout: float = 2.5) -> str | None:
    """Return the latest tag without a token. Kept for callers of the old API."""
    return fetch_latest_release(repo_url, timeout=timeout)["latest"]


def _bar_day(value: object) -> str | None:
    """Milliseconds from the overview as a UTC day. Bad input stays unknown."""
    try:
        number = float(value)
        if not number or number < 0:
            return None
        return datetime.fromtimestamp(number / 1000, timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _bar_age(value: object) -> str | None:
    """Age of the saved candle in words. Bad input stays unknown."""
    try:
        stamp = float(value)
        if not stamp or stamp < 0:
            return None
        age = max(0.0, datetime.now(timezone.utc).timestamp() * 1000 - stamp)
    except (TypeError, ValueError, OSError, OverflowError):
        return None
    minutes = round(age / 60_000)
    if minutes < 60:
        return f"{minutes}m old"
    hours, rest = divmod(minutes, 60)
    return f"{hours}h" + (f" {rest}m" if rest else "") + " old"


def _evidence(walkforward: dict[str, Any]) -> dict[str, Any]:
    """Name the saved evidence in one line. The rule is a plain majority."""
    windows = walkforward.get("windows")
    rows = [w for w in windows if isinstance(w, dict)] if isinstance(windows, list) else []
    nets: list[float] = []
    for row in rows:
        try:
            nets.append(float(row.get("net_usd")))
        except (TypeError, ValueError):
            continue
    total = len(nets)
    positive = sum(1 for net in nets if net > 0)
    survivals: list[float] = []
    for row in rows:
        raw = row.get("net_5x_usd")
        if raw is None or raw == "":
            continue
        try:
            survivals.append(float(raw))
        except (TypeError, ValueError):
            continue
    known = len(survivals)
    survived = sum(1 for net in survivals if net > 0)
    if total == 0:
        return {"state": "none", "label": "no study", "positive": 0, "windows": 0,
                "cost5_pass": 0, "cost5_known": 0,
                "text": "No saved walk-forward windows."}
    facts = f"{positive} of {total} positive"
    facts += (f", {survived} of {known} clear 5x cost" if known
              else ", no 5x cost bill")
    if total < 5:
        state, label = "thin", "thin sample"
        text = f"Only {total} saved window{'s' if total != 1 else ''}. Read the table before you trust the sign."
    elif positive * 2 <= total:
        state, label = "no-edge", "no edge"
        text = f"{total - positive} of {total} windows end at or below zero at 1x cost."
    elif known == 0:
        state, label = "unknown", "cost unknown"
        text = "Most windows win at 1x cost. No saved window carries a 5x cost bill."
    elif survived * 2 <= known:
        state, label = "fragile", "cost fragile"
        text = f"Most windows win at 1x cost, but {known - survived} of {known} fail at 5x cost."
    else:
        state, label = "holds", "evidence holds"
        text = "Most windows stay positive at 1x and 5x cost."
    return {"state": state, "label": label, "positive": positive, "windows": total,
            "cost5_pass": survived, "cost5_known": known, "text": f"{facts}. {text}"}


def build_doctor(
    version: str,
    latest: str | None,
    overview: dict[str, Any] | None,
    walkforward: dict[str, Any] | None,
    error: str | None = None,
    reports_payload: dict[str, Any] | None = None,
    mode: str = "paper",
    live_enabled: bool = False,
    release_url: str | None = None,
    notes_url: str | None = None,
    checked_at: str | None = None,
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
            symbols = sorted(
                {
                    str(row.get("symbol"))
                    for row in series
                    if isinstance(row, dict) and row.get("symbol")
                }
            )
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
        quality_failed = (
            int(failed_value or 0) if isinstance(failed_value, (int, float)) else 0
        )
    quality_state = (
        "missing"
        if quality is None
        else "failed"
        if quality_failed or not quality.get("passed")
        else "empty"
        if quality_checks == 0
        else "passed"
    )
    latest_bar = _bar_day(overview.get("last_bar_ts"))
    latest_bar_age = _bar_age(overview.get("last_bar_ts"))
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
        missing.append(
            "The data quality report has failed checks. Run `pares verify-data`."
        )
    if quality_state == "empty":
        missing.append(
            "The data quality report has no checks. Run `pares verify-data`."
        )
    if not walkforward.get("available"):
        missing.append("No saved walk-forward report. Run `pares walkforward --save`.")
    if not reports:
        missing.append("No saved report manifest.")
    paper_ok = mode == "paper" and not live_enabled
    if not paper_ok:
        # This is the first thing to fix, even when the data is ready.
        missing.insert(0, "Live mode is on. Stop and set live_enabled to false.")

    if latest is None or parse_version(latest) is None:
        update = "unknown"
        update_text = "Could not read the latest release."
    elif is_newer(latest, version):
        update = "newer"
        update_text = f"Release {latest} is newer."
    else:
        update = "current"
        update_text = "This version is current."

    fresh = False
    try:
        stamp = float(overview.get("last_bar_ts") or 0)
        fresh = 0 < stamp <= (datetime.now(timezone.utc).timestamp() + 3600) * 1000 and \
            (datetime.now(timezone.utc).timestamp() * 1000 - stamp) <= 3 * 3600 * 1000
    except (TypeError, ValueError):
        fresh = False
    setup_facts = [
        ("quality report", quality_state == "passed"),
        ("fresh candle", fresh),
        ("walk-forward study", bool(walkforward.get("available"))),
        ("saved screen", bool(screen_reports)),
        ("paper lock", paper_ok),
    ]
    setup_score = sum(1 for _, passed in setup_facts if passed)
    setup_gap = next((name for name, passed in setup_facts if not passed), None)
    setup_text = ("All five saved facts pass." if setup_gap is None
                  else f"First gap: {setup_gap}.")

    return {
        "version": str(version),
        "current_version": str(version),
        "latest_release": latest,
        "latest_version": latest,
        "update": update,
        "update_available": update == "newer",
        "update_text": update_text,
        "release_url": release_url or RELEASE_PAGE,
        "notes_url": notes_url or release_url or RELEASE_PAGE,
        "checked_at": checked_at,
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
            "latest_bar_age": latest_bar_age,
            "quality": quality_state,
            "quality_checks": quality_checks,
            "quality_failed": quality_failed,
        },
        "evidence": _evidence(walkforward),
        "setup": {
            "score": setup_score,
            "total": len(setup_facts),
            "first_gap": setup_gap,
            "text": setup_text,
        },
        "missing": missing or ["Everything needed for a paper run is present."],
        "next_step": (
            "Fix the first missing item above."
            if missing
            else "Open the walk-forward timeline, then check the cost hurdle and drawdown."
        ),
        "last_error": {
            "message": error or "No error recorded.",
            "cause": "None." if not error else "Fix the first missing item above.",
        },
    }
