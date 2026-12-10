"""Is there a newer version than the one running?

Check yes, install no. This module does not download or execute anything: it reads a
JSON manifest (or the GitHub releases endpoint) and tells what version there is
published, where it would be downloaded and with what notes. Replace an executable in
hot without signature is exactly the convenience that an antivirus rightly marks,
so the installation step remains up to the user.

The channel is chosen with `EZUR_UPDATE_URL` (https or file). Without channel configured no
goes out to the network: the app only shows its version. Minimum manifest format:

    {"version": "0.2.0", "url": "https://example.com/ezur-setup-0.2.0.exe", "notes": "..."}

Failure is never an exception: if there is no network, the manifest is broken or the URL
does not exist, `error` is returned and the app continues working."""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable

# No channel by default: the repository is private and a URL that always gives 404
# solo genera ruido. Quien quiera avisos apunta EZUR_UPDATE_URL a su manifiesto.
DEFAULT_URL = ""
USER_AGENT = "ezur-update-check"

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")

UNCONFIGURED = "no update channel configured (EZUR_UPDATE_URL)"

_CACHE: dict[str, Any] = {"key": None, "at": 0.0, "payload": None}
_LOCK = threading.Lock()


def empty_status(current: str, error: str | None = None) -> dict[str, Any]:
    """Answer without checking: the same way as `check`, without network."""
    return {
        "current": current,
        "latest": None,
        "available": False,
        "url": None,
        "notes": None,
        "checked_at": None,
        "error": error,
    }


def parse_version(text: str) -> tuple[int, int, int]:
    """`v0.2.0` → (0, 2, 0). Accepts a prefix and a suffix; rejects anything that is not semver."""
    match = _VERSION_RE.search(text or "")
    if not match:
        raise ValueError(f"unrecognized version:{text!r}")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def is_newer(latest: str, current: str) -> bool:
    """Compare numerically: 0.10.0 is newer than 0.9.0, which the text doesn't see."""
    try:
        return parse_version(latest) > parse_version(current)
    except ValueError:
        return False


def _manifest(payload: dict[str, Any] | list[Any]) -> dict[str, str]:
    """Accept your own manifest, a GitHub release, or a list of them."""
    if isinstance(payload, list):
        payload = payload[0] if payload and isinstance(payload[0], dict) else {}
    if not isinstance(payload, dict):
        return {"version": "", "url": "", "notes": ""}
    version = str(payload.get("version") or payload.get("tag_name") or "")
    url = str(payload.get("url") or payload.get("html_url") or "")
    notes = str(payload.get("notes") or payload.get("body") or "")
    return {"version": version.lstrip("vV").strip(), "url": url, "notes": notes}


def _fetch(url: str, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def check(
    url: str,
    current: str,
    timeout: float = 3.0,
    fetch: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """One check, no cache and no exceptions."""
    result: dict[str, Any] = {
        "current": current,
        "latest": None,
        "available": False,
        "url": None,
        "notes": None,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "error": None,
    }
    try:
        manifest = _manifest((fetch or _fetch)(url, timeout))
        if not manifest["version"]:
            raise ValueError("the manifest does not include a version")
    except Exception as error:  # red, 404, JSON roto: la app no se entera
        result["error"] = f"{type(error).__name__}: {error}"[:200]
        return result

    result["latest"] = manifest["version"]
    result["url"] = manifest["url"] or None
    result["notes"] = manifest["notes"] or None
    result["available"] = is_newer(manifest["version"], current)
    return result


def check_cached(
    url: str,
    current: str,
    ttl: float = 6 * 3600,
    error_ttl: float = 120,
    timeout: float = 3.0,
    clock: Callable[[], float] | None = None,
    fetch: Callable[[str, float], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Same as `check`, but without hitting the network on every UI load.

    Failures are cached for a short time (two minutes): a network error should not leave the
    app saying “no updates” for six hours."""
    now = (clock or time.time)()
    key = f"{url}|{current}"
    with _LOCK:
        cached = _CACHE["payload"]
        if cached and _CACHE["key"] == key:
            window = error_ttl if cached["error"] else ttl
            if now - _CACHE["at"] < window:
                return cached

    payload = check(url, current, timeout=timeout, fetch=fetch)
    with _LOCK:
        _CACHE.update(key=key, at=now, payload=payload)
    return payload


def current_status(url: str, current: str, **kwargs: Any) -> dict[str, Any]:
    """The only entry point: without a channel you cannot access the network."""
    if not url:
        return empty_status(current, UNCONFIGURED)
    return check_cached(url, current, **kwargs)


def reset_cache() -> None:
    """For the tests: each case starts from zero."""
    with _LOCK:
        _CACHE.update(key=None, at=0.0, payload=None)
