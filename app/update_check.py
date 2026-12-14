"""Compare the local release marker with the latest public GitHub release.

The check is honest about what it knows. A failed request, an absent release or
a tag that is not ``MAJOR.MINOR.PATCH`` becomes the ``unknown`` state; the
module never invents a latest version. The answer is cached for six hours in the
user's cache directory so the dashboard can auto-check once per load without
hammering the API.

There is no dependency on ``server.py``: the packaged executable and the tests
import this module without building the HTTP handler.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO = "ezurinho/motor-ia-estrategias-btc"
RELEASES = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASE_PAGE = f"https://github.com/{REPO}/releases/latest"
CACHE_TTL = 6 * 60 * 60
TIMEOUT = 4.0
CACHE_NAME = "update-check.json"
_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_OPENER = Callable[..., Any]


def read_local_version() -> str:
    """The release marker is the only version source; a missing file is unknown."""
    if getattr(sys, "frozen", False):
        root = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    else:
        root = Path(__file__).resolve().parent.parent
    try:
        return (root / ".github" / "version").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def parse_version(value: object) -> tuple[int, int, int] | None:
    """A release tag as three numbers. Prose and prereleases are not versions."""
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
    override = os.environ.get("MOTOR_UPDATE_CACHE")
    if override:
        return Path(override)
    if sys.platform == "darwin":
        root = Path.home() / "Library" / "Caches"
    elif os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
    else:
        base = os.environ.get("XDG_CACHE_HOME")
        root = Path(base) if base else Path.home() / ".cache"
    return root / "motor-ia-registry" / CACHE_NAME


def install_info() -> dict[str, Any]:
    """What the app can honestly do about an update.

    A frozen build can only point at the release page: replacing the running
    executable is the user's action, not something the dashboard performs. A
    source checkout gets the command that updates the checkout.
    """
    if getattr(sys, "frozen", False):
        return {
            "mode": "frozen",
            "command": None,
            "label": "Download the newer Windows build from the release page.",
        }
    return {
        "mode": "source",
        "command": "git pull --ff-only",
        "label": "Source checkout: copy the command, run it in the checkout, then restart the server.",
    }


def _token() -> str:
    return (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()


def _failure(message: str) -> dict[str, Any]:
    return {
        "latest": None,
        "release_url": RELEASE_PAGE,
        "notes_url": RELEASE_PAGE,
        "error": message,
    }


def fetch_latest_release(
    url: str = RELEASES,
    timeout: float = TIMEOUT,
    opener: _OPENER | None = None,
    token: str | None = None,
) -> dict[str, Any]:
    """Read the latest release. No exception escapes; a failure is a state."""
    headers = {
        "User-Agent": "motor-ia-registry-update-check",
        "Accept": "application/vnd.github+json",
    }
    auth = _token() if token is None else token.strip()
    if auth:
        headers["Authorization"] = f"Bearer {auth}"
    request = Request(url, headers=headers)
    open_url = opener or urlopen
    try:
        with open_url(request, timeout=timeout) as response:
            payload = json.loads(response.read(200_000))
    except HTTPError as error:
        if error.code == 404:
            return _failure("no published release")
        if error.code == 401:
            return _failure("release feed rejected the token")
        if error.code == 403:
            return _failure("release feed rate limited or refused")
        return _failure(f"release feed returned {error.code}")
    except (URLError, TimeoutError, OSError):
        return _failure("release feed offline")
    except ValueError:
        return _failure("release feed returned bad data")
    except Exception:  # noqa: BLE001 - a check must never take the server down
        return _failure("release feed failed")

    if not isinstance(payload, dict):
        return _failure("release feed returned bad data")
    tag = str(payload.get("tag_name") or "").strip()
    parsed = parse_version(tag)
    if parsed is None:
        return _failure("release tag is not a version")
    latest = ".".join(str(part) for part in parsed)
    page = str(payload.get("html_url") or "").strip() or RELEASE_PAGE
    return {
        "latest": latest,
        "release_url": page,
        "notes_url": page,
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
    """Keep the answer atomically; a read-only folder never breaks the check."""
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


def _checked_at(value: float | None) -> str | None:
    if value is None:
        return None
    try:
        stamp = datetime.fromtimestamp(float(value), timezone.utc)
    except (TypeError, ValueError, OSError, OverflowError):
        return None
    return stamp.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _status(
    current: object,
    latest: object,
    release_url: object,
    notes_url: object,
    checked_at: float | None,
    error: str | None,
    *,
    cached: bool,
    stale: bool = False,
) -> dict[str, Any]:
    installed_text = str(current or "unknown").strip() or "unknown"
    installed = parse_version(installed_text)
    latest_text = str(latest).strip() if latest is not None else ""
    parsed_latest = parse_version(latest_text)

    if latest is not None and parsed_latest is None:
        latest_text = ""
        error = error or "release tag is not a version"
    elif parsed_latest is not None:
        latest_text = ".".join(str(part) for part in parsed_latest)

    if installed is None:
        state = "unknown"
        error = error or "installed version is not a version"
    elif not latest_text:
        state = "unknown"
    elif parsed_latest > installed:
        state = "newer"
    else:
        state = "current"

    return {
        "current": installed_text,
        "latest": latest_text or None,
        "update": state,
        "update_available": state == "newer",
        "release_url": str(release_url or RELEASE_PAGE),
        "notes_url": str(notes_url or release_url or RELEASE_PAGE),
        "checked_at": _checked_at(checked_at),
        "cached": cached,
        "stale": stale,
        "error": error,
        "install": install_info(),
    }


def unknown_status(error: str = "update check failed") -> dict[str, Any]:
    """A complete status for a caller that could not run the check at all."""
    return _status(
        read_local_version(),
        None,
        RELEASE_PAGE,
        RELEASE_PAGE,
        time.time(),
        error,
        cached=False,
    )


def update_status(
    current: str | None = None,
    *,
    cache_file: Path | None = None,
    ttl: float = CACHE_TTL,
    now: float | None = None,
    force: bool = False,
    fetcher: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return the current version and the latest release, cached for six hours."""
    installed = read_local_version() if current is None else current
    stamp = time.time() if now is None else float(now)
    path = cache_file or cache_path()
    cached = _read_cache(path)

    if not force and cached is not None:
        age = stamp - float(cached["checked_at"])
        if 0 <= age < ttl:
            return _status(
                installed,
                cached.get("latest"),
                cached.get("release_url"),
                cached.get("notes_url"),
                float(cached["checked_at"]),
                cached.get("error"),
                cached=True,
            )

    try:
        release = (fetcher or fetch_latest_release)()
    except Exception:  # noqa: BLE001 - a check must never take the server down
        release = _failure("release feed offline")
    if not isinstance(release, dict):
        release = _failure("release feed returned bad data")

    latest = release.get("latest")
    error = release.get("error")
    if latest is not None and parse_version(latest) is None:
        latest = None
        error = error or "release tag is not a version"

    if latest is None:
        message = str(error or "release feed offline")
        previous = cached.get("latest") if cached is not None else None
        if previous is not None and parse_version(previous) is not None:
            # A stale tag is still a real tag. Say the feed failed rather than
            # turn a known release into "unknown".
            payload = {
                "checked_at": stamp,
                "latest": str(previous),
                "release_url": cached.get("release_url") or RELEASE_PAGE,
                "notes_url": cached.get("notes_url")
                or cached.get("release_url")
                or RELEASE_PAGE,
                "error": message,
            }
            _write_cache(path, payload)
            return _status(
                installed,
                payload["latest"],
                payload["release_url"],
                payload["notes_url"],
                stamp,
                message,
                cached=True,
                stale=True,
            )
        payload = {
            "checked_at": stamp,
            "latest": None,
            "release_url": RELEASE_PAGE,
            "notes_url": RELEASE_PAGE,
            "error": message,
        }
        _write_cache(path, payload)
        return _status(
            installed,
            None,
            RELEASE_PAGE,
            RELEASE_PAGE,
            stamp,
            message,
            cached=False,
        )

    normalized = ".".join(str(part) for part in parse_version(latest) or ())
    payload = {
        "checked_at": stamp,
        "latest": normalized,
        "release_url": release.get("release_url"),
        "notes_url": release.get("notes_url") or release.get("release_url"),
        "error": None,
    }
    _write_cache(path, payload)
    return _status(
        installed,
        normalized,
        payload["release_url"],
        payload["notes_url"],
        stamp,
        None,
        cached=False,
    )
