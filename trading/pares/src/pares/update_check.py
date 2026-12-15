"""Read the public release feed without blocking the dashboard.

The check compares a strict ``vX.Y.Z`` tag with the installed version and keeps
the answer in a six-hour cache file. A failed check is a state, not an
exception: the dashboard and the CLI can both say "not checked" without
inventing a version.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

RELEASES = "https://api.github.com/repos/ezurinho/pares/releases/latest"
RELEASE_PAGE = "https://github.com/ezurinho/pares/releases/latest"
CACHE_TTL = 6 * 60 * 60
TIMEOUT = 2.5
NOTES_LIMIT = 2
NOTE_WIDTH = 96
_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.+)$")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_OPENER = Callable[..., Any]


def parse_version(value: object) -> tuple[int, int, int] | None:
    """A release tag as three numbers. Prereleases and prose are not versions."""
    match = _TAG.fullmatch(str(value or "").strip())
    if match is None:
        return None
    major, minor, patch = match.groups()
    return int(major), int(minor), int(patch)


def is_newer(latest: object, current: object) -> bool:
    """Whether ``latest`` is a valid version above ``current``."""
    newer = parse_version(latest)
    installed = parse_version(current)
    if newer is None or installed is None:
        return False
    return newer > installed


def cache_path() -> Path:
    """Where the six-hour answer is kept. Tests and CI can override it."""
    override = os.environ.get("PARES_UPDATE_CACHE")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "pares" / "update-check.json"


def _failure(message: str) -> dict[str, Any]:
    return {
        "latest": None,
        "release_url": RELEASE_PAGE,
        "notes_url": RELEASE_PAGE,
        "notes": [],
        "error": message,
    }


def release_notes(body: object, limit: int = NOTES_LIMIT, width: int = NOTE_WIDTH) -> list[str]:
    """The first short bullets of a release body. Headings and prose are skipped."""
    notes: list[str] = []
    for line in str(body or "").splitlines():
        match = _BULLET.match(line)
        if match is None:
            continue
        text = _LINK.sub(r"\1", match.group(1))
        text = re.sub(r"[*_`]", "", text).strip()
        if not text:
            continue
        if len(text) > width:
            text = text[: width - 1].rstrip() + "\u2026"
        notes.append(text)
        if len(notes) >= limit:
            break
    return notes


def changelog_notes(version: object, path: Path | None = None) -> list[str]:
    """The bullets of the running version in the local CHANGELOG, or an empty list."""
    target = str(version or "").strip()
    if not target:
        return []
    file = path or Path(__file__).resolve().parents[2] / "CHANGELOG.md"
    try:
        lines = file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    inside = False
    notes: list[str] = []
    for line in lines:
        if line.startswith("## "):
            if inside:
                break
            inside = target in line
            continue
        if not inside:
            continue
        match = _BULLET.match(line)
        if match is None:
            continue
        text = _LINK.sub(r"\1", match.group(1))
        text = re.sub(r"[*_`]", "", text).strip()
        if not text:
            continue
        if len(text) > NOTE_WIDTH:
            text = text[: NOTE_WIDTH - 1].rstrip() + "\u2026"
        notes.append(text)
        if len(notes) >= NOTES_LIMIT:
            break
    return notes


def fetch_latest_release(
    url: str = RELEASES,
    timeout: float = TIMEOUT,
    opener: _OPENER | None = None,
) -> dict[str, Any]:
    """Read the latest public release. No token, no exception on failure."""
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "pares-update-check",
            "Accept": "application/vnd.github+json",
        },
    )
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            payload = json.loads(response.read(200_000))
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 404):
            return _failure("release feed is not public")
        return _failure(f"release feed returned {error.code}")
    except (urllib.error.URLError, TimeoutError, OSError):
        return _failure("release feed offline")
    except ValueError:
        return _failure("release feed returned bad data")

    if not isinstance(payload, dict):
        return _failure("release feed returned bad data")
    tag = str(payload.get("tag_name") or "").strip()
    parsed = parse_version(tag)
    if parsed is None:
        return _failure("release tag is not a version")
    page = str(payload.get("html_url") or "").strip() or RELEASE_PAGE
    return {
        "latest": ".".join(str(part) for part in parsed),
        "release_url": page,
        "notes_url": page,
        "notes": release_notes(payload.get("body")),
        "error": None,
    }


def _read_cache(path: Path) -> dict[str, Any] | None:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    try:
        float(payload["checked_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return payload


def _write_cache(path: Path, payload: dict[str, Any]) -> None:
    """Keep the answer atomically; a read-only cache never breaks the check."""
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        temporary.replace(path)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _checked_at(value: float) -> str | None:
    try:
        stamp = datetime.fromtimestamp(float(value), timezone.utc)
    except (TypeError, ValueError, OSError, OverflowError):
        return None
    return stamp.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _status(
    current: str,
    latest: str | None,
    release_url: str | None,
    notes_url: str | None,
    checked_at: float | None,
    error: str | None,
    *,
    cached: bool,
    stale: bool = False,
    notes: list[str] | None = None,
) -> dict[str, Any]:
    if latest is not None and parse_version(latest) is None:
        latest = None
    available = is_newer(latest, current)
    if latest is None:
        state = "unknown"
    elif available:
        state = "newer"
    else:
        state = "current"
    return {
        "current": current,
        "latest": latest,
        "update": state,
        "update_available": available,
        "release_url": release_url or RELEASE_PAGE,
        "notes_url": notes_url or release_url or RELEASE_PAGE,
        "checked_at": _checked_at(checked_at) if checked_at is not None else None,
        "cached": cached,
        "stale": stale,
        "error": error,
        # The release body is often empty on this repo, so the running version's
        # own CHANGELOG entry is the fallback: the strip always says what changed.
        "notes": list(notes or []) or changelog_notes(current),
    }


def check_for_update(
    current: str | None = None,
    *,
    cache_file: Path | None = None,
    ttl: float = CACHE_TTL,
    now: float | None = None,
    force: bool = False,
    fetcher: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return the current version and the latest release, cached for six hours."""
    if current is None:
        from pares import __version__

        current = __version__
    stamp = time.time() if now is None else float(now)
    path = cache_file or cache_path()
    cached = _read_cache(path)

    if not force and cached is not None:
        age = stamp - float(cached["checked_at"])
        if 0 <= age < ttl:
            return _status(
                current,
                cached.get("latest"),
                cached.get("release_url"),
                cached.get("notes_url"),
                float(cached["checked_at"]),
                cached.get("error"),
                cached=True,
                notes=cached.get("notes"),
            )

    release = (fetcher or fetch_latest_release)()
    latest = release.get("latest")
    error = release.get("error")
    if latest is None:
        if cached is not None and cached.get("latest"):
            # A stale tag is still a real tag. Say that the feed failed rather
            # than turn a known release into "unknown".
            return _status(
                current,
                cached.get("latest"),
                cached.get("release_url"),
                cached.get("notes_url"),
                float(cached["checked_at"]),
                error,
                cached=True,
                stale=True,
                notes=cached.get("notes"),
            )
        return _status(current, None, None, None, stamp, error, cached=False)

    payload = {
        "checked_at": stamp,
        "latest": latest,
        "release_url": release.get("release_url"),
        "notes_url": release.get("notes_url") or release.get("release_url"),
        "notes": list(release.get("notes") or []),
        "error": None,
    }
    _write_cache(path, payload)
    return _status(
        current,
        latest,
        payload["release_url"],
        payload["notes_url"],
        stamp,
        None,
        cached=False,
        notes=payload["notes"],
    )
