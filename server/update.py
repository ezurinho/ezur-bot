"""Find a newer release and replace the running executable.

The app reads the public GitHub release, picks `ezur.exe`, checks its
sha256 against the digest the GitHub API gives, downloads it beside the
running exe and swaps the files. Windows can rename a running exe but cannot
overwrite it, so the old file becomes `ezur.exe.old` and the new process
cleans it after the restart.

`EZUR_UPDATE_URL` can point to a private JSON manifest instead:

    {"version": "0.2.0", "url": "https://example.com/ezur.exe",
     "digest": "sha256:...", "notes": "..."}

A missing network, a broken manifest or a bad digest is an error value, not a
crash: the app keeps working with the version it has."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

DEFAULT_URL = "https://api.github.com/repos/ezurinho/ezur-bot/releases/latest"
USER_AGENT = "ezur-update/1"
ASSET_NAME = "ezur.exe"

_VERSION_RE = re.compile(r"(\d+)\.(\d+)\.(\d+)")

UNCONFIGURED = "no update channel configured (EZUR_UPDATE_URL)"
CHANGELOG_NAME = "CHANGELOG.md"
NOTE_MAX = 160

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
        "local_notes": changelog_note(current),
        "checked_at": None,
        "error": error,
    }


def _changelog_dir() -> Path:
    """The folder that carries CHANGELOG.md, from source and from the exe."""
    try:
        from .paths import bundle_dir

        return Path(bundle_dir())
    except Exception:  # a broken import must not break the update check
        return Path(__file__).resolve().parents[1]


def _clean_note(line: str) -> str:
    """One release bullet as plain text: no bullet, no markdown, no link target."""
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
    text = re.sub(r"^[-*+]\s*", "", text.strip())
    text = re.sub(r"[*_`]", "", text)
    return " ".join(text.split())


def changelog_note(
    version: str,
    directory: Path | None = None,
    max_len: int = NOTE_MAX,
) -> str | None:
    """The first bullet under `## <version>` in CHANGELOG.md.

    The release body is empty on many builds and the check can be offline; the
    shipped changelog still says what is new in the running version. A missing
    file, a missing heading or an empty section is `None`, never an error.
    """
    try:
        path = Path(directory or _changelog_dir()) / CHANGELOG_NAME
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    heading = re.compile(rf"^##\s+\[?v?{re.escape(version)}\]?(?:\s|$)")
    inside = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if not inside:
            if heading.match(line.strip()):
                inside = True
            continue
        if line.startswith("## "):
            break
        if not line.strip():
            continue
        note = _clean_note(line)
        if not note:
            continue
        return note if len(note) <= max_len else f"{note[: max_len - 1].rstrip()}\u2026"
    return None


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


def _asset(payload: Any) -> dict[str, Any]:
    """The `ezur.exe` asset from a GitHub release, if there is one."""
    if not isinstance(payload, dict):
        return {}
    assets = payload.get("assets")
    if not isinstance(assets, list):
        return {}
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name", "")).lower() == ASSET_NAME:
            return asset
    return {}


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


def _auth_headers(url: str, accept: str) -> dict[str, str]:
    headers = {"User-Agent": USER_AGENT, "Accept": accept}
    token = os.environ.get("EZUR_GITHUB_TOKEN", "").strip()
    if token and "github" in url:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _fetch(url: str, timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers=_auth_headers(url, "application/vnd.github+json"),
    )
    last: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = error
            if attempt < 2:
                time.sleep(0.4 * (attempt + 1))
    raise last  # type: ignore[misc]


def _sums_digest(payload: Any) -> str | None:
    """The asset digest from the release's `SHA256SUMS.txt` asset, when GitHub gave none.

    The release workflow always publishes a `SHA256SUMS.txt` next to `ezur.exe`
    with two-space LF lines. Reading it from the raw URL (not api.github.com, so
    the 60-request hour cap does not apply) means the install button works on
    every release, not only on ones whose API payload carries `digest`.
    """
    if not isinstance(payload, dict):
        return None
    assets = payload.get("assets")
    if not isinstance(assets, list):
        return None
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name", "")).lower() == "sha256sums.txt":
            url = str(asset.get("browser_download_url") or "")
            if not url:
                return None
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=8.0) as response:
                    text = response.read().decode("utf-8", "replace")
            except Exception:
                return None
            for line in text.splitlines():
                parts = line.replace("\r", "").split()
                if len(parts) == 2 and parts[1].lstrip("*") == ASSET_NAME:
                    digest = parts[0].lower()
                    if re.fullmatch(r"[0-9a-f]{64}", digest):
                        return "sha256:" + digest
            return None
    return None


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
        "local_notes": changelog_note(current),
        "asset_name": None,
        "asset_url": None,
        "digest": None,
        "size": None,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "error": None,
    }
    try:
        raw = (fetch or _fetch)(url, timeout)
        manifest = _manifest(raw)
        if not manifest["version"]:
            raise ValueError("the manifest does not include a version")
    except Exception as error:  # network, 404, broken JSON: the app keeps running
        result["error"] = f"{type(error).__name__}: {error}"[:200]
        return result

    asset = _asset(raw)
    result["latest"] = manifest["version"]
    result["url"] = manifest["url"] or None
    result["notes"] = manifest["notes"] or None
    result["asset_name"] = str(asset.get("name") or "") or None
    result["asset_url"] = str(asset.get("browser_download_url") or "") or None
    result["digest"] = str(asset.get("digest") or "") or None
    if not result["digest"] and asset:
        result["digest"] = _sums_digest(raw)
    result["size"] = asset.get("size") if isinstance(asset.get("size"), int) else None
    if not result["asset_url"] and manifest["url"]:
        # A private manifest points straight at the exe and carries its digest.
        result["asset_url"] = manifest["url"]
        result["digest"] = str(raw.get("digest") or "") or None if isinstance(raw, dict) else None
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


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class _ShortRead(OSError):
    """The connection closed before the promised number of bytes arrived."""


def download(
    url: str,
    path: Path,
    timeout: float = 60.0,
    attempts: int = 4,
    retry_delay: float = 0.5,
) -> None:
    """Stream one asset to `path` with retries and resume. The caller verifies the digest.

    A ~120 MB exe on a slow or flaky line must not restart from zero because the
    connection dropped. Each attempt asks for the bytes still missing with a
    `Range` header and appends them. When the server ignores the range (200) the
    file is rewritten from the start. A body shorter than the promised length is
    an error, not a silent truncated download.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    last: Exception | None = None
    for attempt in range(max(1, attempts)):
        offset = path.stat().st_size if path.exists() else 0
        headers = _auth_headers(url, "application/octet-stream")
        if offset > 0:
            headers["Range"] = f"bytes={offset}-"
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = getattr(response, "status", 200)
                if offset > 0 and status == 206:
                    length = response.headers.get("Content-Length")
                    expected = offset + int(length) if length and length.isdigit() else None
                    mode = "ab"
                else:
                    length = response.headers.get("Content-Length")
                    expected = int(length) if length and length.isdigit() else None
                    offset = 0
                    mode = "wb"
                with path.open(mode) as out:
                    for block in iter(lambda: response.read(1024 * 1024), b""):
                        out.write(block)
            written = path.stat().st_size
            if expected is not None and written != expected:
                raise _ShortRead(f"short body: got {written} of {expected} bytes")
            return
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException) as error:
            if isinstance(error, urllib.error.HTTPError) and error.code == 416 and offset > 0:
                # Nothing left to send: the file is already complete on the server side.
                return
            last = error
            if attempt + 1 < attempts:
                time.sleep(retry_delay * (attempt + 1))
    if last is not None:
        raise last


def launch_args(target: Path, port: int | None = None) -> list[str]:
    """The command line that starts the freshly installed build.

    The verified `ezur.exe` is always the one that takes over: it starts with
    `--updated` and, when the old server knows its port, `--port <n>` so the
    window and the browser tab reconnect to the same URL. This is true for a
    packaged exe and for a source engine (the Brave session): in both cases the
    old process leaves, the new exe waits for the account lock and becomes the
    one engine. Before 0.2.06 a source engine only restarted its own Python
    code, so the update never applied (the UI stayed on the old version).
    """
    command = [str(target), "--updated"]
    if port:
        command += ["--port", str(int(port))]
    return command


def installed_exe_path() -> Path | None:
    """Where the Windows Setup installs the app, when that exe exists."""
    base = os.getenv("LOCALAPPDATA") or os.getenv("XDG_DATA_HOME")
    if not base:
        return None
    candidate = Path(base) / "Programs" / "ezur" / "ezur.exe"
    return candidate if candidate.is_file() else None


def _launch(path: Path, port: int | None = None) -> None:
    import subprocess
    import sys

    flags = 0
    kwargs: dict[str, object] = {}
    if sys.platform == "win32":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        # No console flash: the new process is a windowless server or the app window.
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        kwargs["startupinfo"] = info
    subprocess.Popen(launch_args(path, port), close_fds=True, creationflags=flags, **kwargs)





def cleanup_stale(target: Path) -> None:
    """Remove the files a previous swap left behind. Failures are harmless."""
    for suffix in (".old", ".new", ".failed"):
        stale = target.with_name(target.name + suffix)
        try:
            if stale.is_file():
                stale.unlink()
        except OSError:
            pass


def _swap_and_start(new: Path, dest: Path, launch: Callable[..., None], port: int | None) -> None:
    """Replace `dest` with the verified `new` exe and start it; undo on failure."""
    old = dest.with_name(dest.name + ".old")
    try:
        old.unlink()
    except FileNotFoundError:
        pass
    if not dest.exists():
        raise OSError(f"the executable was not found at {dest}")
    os.replace(dest, old)
    try:
        os.replace(new, dest)
    except OSError:
        os.replace(old, dest)
        raise
    try:
        launch(dest, port)
    except OSError:
        os.replace(dest, dest.with_name(dest.name + ".failed"))
        os.replace(old, dest)
        raise


def install(
    status: dict[str, Any],
    target: Path,
    download: Callable[[str, Path], None] = download,
    launch: Callable[..., None] = _launch,
    frozen: bool | None = None,
    port: int | None = None,
    installed: Path | None = None,
) -> dict[str, Any]:
    """Download, verify and swap the exe. The verified exe takes over as the engine.

    Frozen: replaces the running exe. Source run (the Brave session): the
    installed exe at `installed` (default `%LOCALAPPDATA%\\Programs\\ezur\\ezur.exe`)
    is replaced, a copy is kept as `ezur.exe.staged` beside the checkout, and the
    new exe is started with `--updated --port <port>`. The caller stops the old
    process; the new one waits for the account lock and becomes the only engine.

    Raises `ValueError` or `OSError`; the API turns that into a 502. A failed
    launch puts the old exe back, so a bad build does not leave the app gone.
    """
    if not status.get("available"):
        raise ValueError(status.get("error") or "no newer release is available")
    asset_url = str(status.get("asset_url") or "")
    expected = str(status.get("digest") or "").lower().removeprefix("sha256:")
    if not asset_url:
        raise ValueError("the release has no ezur.exe asset")
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("the release asset has no sha256 digest")

    target = Path(target)
    if frozen is None:
        frozen = bool(getattr(__import__("sys"), "frozen", False))
    new = target.with_name(target.name + ".new")
    old = target.with_name(target.name + ".old")
    for path in (new, old):
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    staged: Path | None = None
    launch_port = port
    try:
        download(asset_url, new)
        actual = file_digest(new)
        if actual != expected:
            raise ValueError(f"sha256 mismatch: expected {expected}, got {actual}")
        if frozen:
            _swap_and_start(new, target, launch, launch_port)
            dest = target
        else:
            # Source run: keep the verified exe beside the checkout too, then
            # install it where the user starts ezur.exe from and hand the
            # engine over to it on the same port.
            staged = target.with_name(target.name + ".staged")
            os.replace(new, staged)
            dest = installed
            if dest is not None:
                staged_copy = dest.with_name(dest.name + ".new")
                shutil.copyfile(staged, staged_copy)
                try:
                    _swap_and_start(staged_copy, dest, launch, launch_port)
                finally:
                    try:
                        staged_copy.unlink()
                    except OSError:
                        pass
            else:
                dest = staged
                launch(staged, launch_port)
    finally:
        try:
            if new.exists():
                new.unlink()
        except OSError:
            pass

    return {
        "installed": True,
        "version": status.get("latest"),
        "target": str(target),
        "staged": str(staged) if staged else None,
        "launched": str(dest),
        "takeover": True,
    }
