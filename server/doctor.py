"""Read-only checks for the Check my setup page.

Every line names the file it looked at and what it found. No check writes,
starts the engine or touches an order. A missing or broken file is a failed
line with a clear next step, not a crash.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from .db import Store

MIN_FREE_BYTES = 50 * 1024 * 1024


def _line(label: str, ok: bool, value: str) -> dict[str, Any]:
    return {"label": label, "ok": bool(ok), "value": value}


def check_app_files(root: Path) -> dict[str, Any]:
    """The dashboard and the gate contract must be beside the executable."""
    index = root / "frontend" / "dist" / "index.html"
    gates = root / "config" / "gates.json"
    missing = [
        path.relative_to(root).as_posix()
        for path in (index, gates)
        if not path.is_file() or path.stat().st_size == 0
    ]
    if missing:
        return _line(
            "App files",
            False,
            f"Missing: {', '.join(missing)}. Reinstall ezur.exe.",
        )
    return _line(
        "App files",
        True,
        f"Dashboard and gates are present ({index.stat().st_size} bytes of HTML).",
    )


def check_profile(path: Path) -> dict[str, Any]:
    """The active profile must parse; a broken file would hide its settings."""
    if not path.is_file():
        return _line(
            "Profile file",
            False,
            "The profile file is missing. Restart ezur.exe to seed it.",
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        return _line("Profile file", False, f"Cannot read the profile: {error}")
    if not isinstance(payload, dict):
        return _line("Profile file", False, "The profile is not a JSON object.")
    return _line(
        "Profile file",
        True,
        f"Readable JSON with {len(payload)} top-level keys.",
    )


def check_database(store: Store) -> dict[str, Any]:
    """The paper database must open and pass a quick SQLite check."""
    path = Path(store.path)
    if not path.is_file():
        return _line(
            "Paper database",
            False,
            "terminal.db is missing. Restart ezur.exe so it creates the file.",
        )
    try:
        # quick_check(1) stops at the first error and reads less than a full
        # integrity_check. The doctor page is manual, but it must stay fast.
        row = store.conn.execute("PRAGMA quick_check(1)").fetchone()
        trades = store.count_trades()
    except (sqlite3.Error, OSError) as error:
        return _line("Paper database", False, f"Cannot read terminal.db: {error}")
    result = str(row[0]) if row else "no answer"
    if result != "ok":
        return _line("Paper database", False, f"Integrity check failed: {result}")
    return _line(
        "Paper database",
        True,
        f"Readable and consistent; {trades} closed paper trades saved.",
    )


def check_data_folder(database: Path) -> dict[str, Any]:
    """The app writes the database, logs and backups in this folder."""
    folder = Path(database).parent
    if not folder.is_dir():
        return _line(
            "Data folder",
            False,
            f"The data folder does not exist: {folder}",
        )
    if not os.access(folder, os.W_OK):
        return _line("Data folder", False, f"The data folder is not writable: {folder}")
    try:
        free = shutil.disk_usage(folder).free
    except OSError as error:
        return _line("Data folder", False, f"Cannot read the free space: {error}")
    if free < MIN_FREE_BYTES:
        return _line(
            "Data folder",
            False,
            f"Only {free / 1024 / 1024:.0f} MB free. Free at least 50 MB.",
        )
    return _line(
        "Data folder",
        True,
        f"Writable. {free / 1024 / 1024 / 1024:.1f} GB free.",
    )


def run_checks(root: Path, profile: Path, store: Store) -> list[dict[str, Any]]:
    """Four saved-file checks in a fixed order for the setup page."""
    return [
        check_app_files(Path(root)),
        check_profile(Path(profile)),
        check_database(store),
        check_data_folder(Path(store.path)),
    ]
