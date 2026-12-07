"""Where the app keeps its runtime files, frozen or from source."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

APP_NAME = "ezur"


def user_data_dir() -> Path:
    """The per-user folder that survives an upgrade of the executable."""
    base = (
        os.getenv("LOCALAPPDATA")
        or os.getenv("XDG_DATA_HOME")
        or str(Path.home() / ".local" / "share")
    )
    return Path(base) / APP_NAME


def app_dir() -> Path:
    """The folder the executable owns: per-user data, or the repo root."""
    if getattr(sys, "frozen", False):
        return user_data_dir()
    return Path(__file__).resolve().parents[1]


def bundle_dir() -> Path:
    """The embedded resource root of a one-file executable."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return app_dir()


def _copy_tree(source: Path, target: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, target, dirs_exist_ok=True)


def prepare_frozen_home() -> Path:
    """Unpack embedded UI and defaults into the per-user folder.

    PyInstaller's one-file bootstrap extracts to a temporary directory that is
    deleted on exit. The app cannot keep its settings, database or logs there,
    so the immutable assets are copied to ``%LOCALAPPDATA%\\ezur`` and the
    process works from that folder. Existing active configs are never touched;
    only the bundled defaults and static UI are refreshed.
    """
    target = app_dir()
    if not getattr(sys, "frozen", False):
        return target
    bundle = bundle_dir()
    target.mkdir(parents=True, exist_ok=True)
    (target / "data").mkdir(parents=True, exist_ok=True)
    (target / "logs").mkdir(parents=True, exist_ok=True)
    _copy_tree(bundle / "frontend" / "dist", target / "frontend" / "dist")
    _copy_tree(bundle / "config", target / "config")
    data_file = bundle / "data" / "BTC_1m.csv"
    if data_file.is_file():
        shutil.copy2(data_file, target / "data" / data_file.name)
    seeds = bundle / "seed_profiles"
    for profile in ("demo", "okx"):
        source = seeds / profile / "config.json"
        if not source.is_file():
            continue
        folder = target / "profiles" / profile
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, folder / "config.default.json")
        if profile == "demo":
            shutil.copy2(source, target / "data" / "config.default.json")
    return target
