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


def shared_root() -> Path:
    """The one folder the packaged exe and a source run (Brave) both use.

    Before 0.2.02 the exe kept its book in ``%LOCALAPPDATA%\\ezur\\data`` and
    ``start_paper.vbs`` kept another in ``<repo>\\profiles\\okx``; the two
    dashboards showed different equity and trades. Both now resolve the same
    account here. ``EZUR_HOME`` overrides it for tests or a portable copy.
    """
    override = os.getenv("EZUR_HOME")
    if override:
        return Path(override)
    return user_data_dir()


def shared_profile_dir(name: str = "okx") -> Path:
    """The shared account folder: config.json, terminal.db, lock and health."""
    return shared_root() / "profiles" / name


def market_data_dir() -> Path:
    """One market data folder for the packaged exe and a source (Brave) run.

    Candle caches written by the public feed live under ``%LOCALAPPDATA%\\ezur\\market``
    so both views read the same last candles. ``EZUR_MARKET_DIR`` overrides it
    for tests or a portable copy.
    """
    override = os.getenv("EZUR_MARKET_DIR")
    if override:
        return Path(override)
    return shared_root() / "market"


def _copy_sqlite(source: Path, target: Path) -> bool:
    """Consistent snapshot of a live database (WAL included) into target."""
    import sqlite3

    tmp = target.with_name(target.name + ".adopt.tmp")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        if tmp.exists():
            tmp.unlink()
        src = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
        try:
            dst = sqlite3.connect(str(tmp))
            try:
                src.backup(dst)
            finally:
                dst.close()
        finally:
            src.close()
        if tmp.stat().st_size <= 0:
            tmp.unlink(missing_ok=True)
            return False
        os.replace(tmp, target)
        return True
    except (OSError, sqlite3.Error):
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def adopt_shared_profile(sources: list[Path], name: str = "okx") -> Path:
    """Create the shared account from the first source that has each file.

    Existing files in the shared folder are never overwritten: once the exe
    and the source run point here, this folder is the only book. The source
    folders stay untouched as a backup. ``sources`` are profile-like folders
    holding ``terminal.db`` and ``config.json`` (the old exe folder
    ``%LOCALAPPDATA%\\ezur\\data`` is one, and ``<repo>\\profiles\\okx`` is
    another).
    """
    target = shared_profile_dir(name)
    target.mkdir(parents=True, exist_ok=True)
    database = target / "terminal.db"
    if not database.is_file() or database.stat().st_size <= 0:
        for source in sources:
            candidate = Path(source) / "terminal.db"
            if candidate.is_file() and candidate.stat().st_size > 0:
                if _copy_sqlite(candidate, database):
                    break
    config = target / "config.json"
    if not config.is_file():
        for source in sources:
            candidate = Path(source) / "config.json"
            if candidate.is_file():
                shutil.copy2(candidate, config)
                break
    return target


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
    okx_data = bundle / "data" / "okx"
    if okx_data.is_dir():
        _copy_tree(okx_data, target / "data" / "okx")
    funding_data = bundle / "data" / "funding"
    if funding_data.is_dir():
        _copy_tree(funding_data, target / "data" / "funding")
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
