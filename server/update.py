"""Find a newer release, verify it and replace the running executable.

The app reads the public GitHub release, picks `ezur.exe`, checks the
signature of `SHA256SUMS.txt` with the public key pinned in this file, checks
the sha256 and the size of the exe, downloads it beside the running exe and
swaps the files. Windows can rename a running exe but cannot overwrite it, so
the old file becomes `ezur.exe.old` until the new build answers /api/health.
If the new build does not start, the watchdog puts the old exe back.

`EZUR_UPDATE_URL` can point to a private JSON manifest instead:

    {"version": "0.2.0", "url": "https://example.com/ezur.exe",
     "digest": "sha256:...", "notes": "...",
     "sha256sums": "<hex>  ezur.exe\\n", "signature": "ed25519:<hex>"}

A missing network, a broken manifest, a bad signature or a bad digest is an
error value, not a crash: the app keeps working with the version it has.
Nothing is installed unless the signature and the digest both pass."""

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

from .update_sig import verify as verify_ed25519

DEFAULT_URL = "https://api.github.com/repos/ezurinho/ezur-bot/releases/latest"
USER_AGENT = "ezur-update/2"
ASSET_NAME = "ezur.exe"
SUMS_NAME = "SHA256SUMS.txt"
SIGNATURE_NAME = "SHA256SUMS.txt.sig"
SIGNATURE_PREFIX = "ed25519:"

# The public half of the update signing key. The private half lives only in
# the EZUR_UPDATE_SIGNING_KEY GitHub Actions secret. Rotate both together.
RELEASE_PUBLIC_KEY = "8408a9766a56ade4a333c4de1fb9be41d3c46d149a1e5766d540c8858741f0f2"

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
        "installable": False,
        "url": None,
        "notes": None,
        "local_notes": changelog_note(current),
        "asset_name": None,
        "asset_url": None,
        "digest": None,
        "size": None,
        "signature_ok": False,
        "signature_error": None,
        "blocked_reason": error,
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


def _asset_named(payload: Any, name: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        return {}
    assets = payload.get("assets")
    if not isinstance(assets, list):
        return {}
    wanted = name.lower()
    for asset in assets:
        if isinstance(asset, dict) and str(asset.get("name", "")).lower() == wanted:
            return asset
    return {}


def _fetch_bytes(url: str, timeout: float = 8.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def parse_signature(text: str) -> bytes | None:
    """Read `ed25519:<hex>` or a bare 128-hex signature. None when it is not one."""
    value = (text or "").strip()
    if value.lower().startswith(SIGNATURE_PREFIX):
        value = value[len(SIGNATURE_PREFIX):].strip()
    if not re.fullmatch(r"[0-9a-fA-F]{128}", value):
        return None
    return bytes.fromhex(value)


def verify_sums(sums: bytes, signature_text: str, public_key_hex: str) -> bool:
    """True when the signature matches the checksum bytes and the pinned key."""
    signature = parse_signature(signature_text)
    if signature is None:
        return False
    try:
        key = bytes.fromhex(public_key_hex)
    except ValueError:
        return False
    return verify_ed25519(key, sums, signature)


def _digest_from_sums(sums: bytes, name: str = ASSET_NAME) -> str | None:
    for line in sums.decode("utf-8", "replace").splitlines():
        parts = line.replace("\r", "").split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            digest = parts[0].lower()
            if re.fullmatch(r"[0-9a-f]{64}", digest):
                return "sha256:" + digest
    return None


def _signed_sums(
    payload: Any,
    fetch_bytes: Callable[[str], bytes],
    public_key_hex: str,
) -> tuple[str | None, bool, str | None]:
    """Read SHA256SUMS.txt and its signature from the release assets.

    Returns (digest, signature_ok, signature_error). The signature is checked
    with the public key pinned in this file before anything is downloaded.
    A release without both files is not installable (fail closed).
    """
    sums_asset = _asset_named(payload, SUMS_NAME)
    sig_asset = _asset_named(payload, SIGNATURE_NAME)
    sums_url = str(sums_asset.get("browser_download_url") or "")
    sig_url = str(sig_asset.get("browser_download_url") or "")
    if not sums_url or not sig_url:
        return None, False, "release has no signed SHA256SUMS.txt"
    try:
        sums = fetch_bytes(sums_url)
        sig_text = fetch_bytes(sig_url).decode("ascii", "replace")
    except Exception as error:
        return None, False, f"could not read the release checksum: {type(error).__name__}"
    if not verify_sums(sums, sig_text, public_key_hex):
        return None, False, "bad release signature"
    digest = _digest_from_sums(sums)
    if digest is None:
        return None, False, "SHA256SUMS.txt has no ezur.exe line"
    return digest, True, None


def check(
    url: str,
    current: str,
    timeout: float = 3.0,
    fetch: Callable[[str, float], dict[str, Any]] | None = None,
    fetch_bytes: Callable[[str], bytes] | None = None,
    public_key: str = RELEASE_PUBLIC_KEY,
    state: Any = None,
) -> dict[str, Any]:
    """One check, no cache and no exceptions.

    `available` says a newer version is published. `installable` says it also
    passed the signature, the digest, the size and the rollback guards.
    """
    result: dict[str, Any] = {
        "current": current,
        "latest": None,
        "available": False,
        "installable": False,
        "url": None,
        "notes": None,
        "local_notes": changelog_note(current),
        "asset_name": None,
        "asset_url": None,
        "digest": None,
        "size": None,
        "signature_ok": False,
        "signature_error": None,
        "blocked_reason": None,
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

    version = manifest["version"]
    asset = _asset(raw)
    result["latest"] = version
    result["url"] = manifest["url"] or None
    result["notes"] = manifest["notes"] or None
    signature_ok = False
    signature_error: str | None = None
    digest: str | None = None
    if asset:
        result["asset_name"] = str(asset.get("name") or "") or None
        result["asset_url"] = str(asset.get("browser_download_url") or "") or None
        api_digest = str(asset.get("digest") or "") or None
        digest, signature_ok, signature_error = _signed_sums(
            raw, fetch_bytes or _fetch_bytes, public_key
        )
        if signature_ok and api_digest and digest and api_digest.lower() != digest.lower():
            signature_ok = False
            signature_error = "GitHub digest and signed SHA256SUMS.txt differ"
        if not digest:
            digest = api_digest
        result["size"] = asset.get("size") if isinstance(asset.get("size"), int) else None
    elif isinstance(raw, dict) and not raw.get("tag_name"):
        sums_text = raw.get("sha256sums")
        sig_text = raw.get("signature")
        if isinstance(sums_text, str) and isinstance(sig_text, str):
            sums = sums_text.encode("utf-8")
            if verify_sums(sums, sig_text, public_key):
                signature_ok = True
                parsed = _digest_from_sums(sums)
                raw_digest = str(raw.get("digest") or "") or None
                if parsed and raw_digest and parsed.lower() != raw_digest.lower():
                    signature_ok = False
                    signature_error = "manifest digest and signed sums differ"
                digest = parsed or raw_digest
            else:
                signature_error = "bad manifest signature"
        else:
            signature_error = "manifest has no signature"
        if not result["asset_url"] and manifest["url"]:
            # A private manifest points straight at the exe and carries its digest.
            result["asset_url"] = manifest["url"]
            digest = digest or (str(raw.get("digest") or "") or None)
    result["digest"] = digest
    result["signature_ok"] = signature_ok
    result["signature_error"] = signature_error
    result["available"] = is_newer(version, current)

    blocked: str | None = None
    if state is not None:
        highest = state.highest_version()
        if highest and is_newer(highest, version):
            result["available"] = False
            blocked = f"rollback blocked: {version} is older than {highest}"
        elif state.is_bad(version):
            blocked = f"version {version} failed to start before"
    if blocked is None and result["available"]:
        if signature_error:
            blocked = signature_error
        elif not result["asset_url"]:
            blocked = "the release has no ezur.exe asset"
        elif not result["digest"]:
            blocked = "the release has no sha256 digest"
    result["blocked_reason"] = blocked
    result["installable"] = bool(result["available"] and blocked is None)
    return result


def check_cached(
    url: str,
    current: str,
    ttl: float = 6 * 3600,
    error_ttl: float = 120,
    timeout: float = 3.0,
    clock: Callable[[], float] | None = None,
    fetch: Callable[[str, float], dict[str, Any]] | None = None,
    fetch_bytes: Callable[[str], bytes] | None = None,
    public_key: str = RELEASE_PUBLIC_KEY,
    state: Any = None,
) -> dict[str, Any]:
    """Same as `check`, but without hitting the network on every UI load.

    Failures are cached for a short time (two minutes): a network error should not leave the
    app saying “no updates” for six hours."""
    now = (clock or time.time)()
    state_key = state.fingerprint() if state is not None else ""
    key = f"{url}|{current}|{state_key}"
    with _LOCK:
        cached = _CACHE["payload"]
        if cached and _CACHE["key"] == key:
            window = error_ttl if cached["error"] else ttl
            if now - _CACHE["at"] < window:
                return cached

    payload = check(
        url, current, timeout=timeout, fetch=fetch, fetch_bytes=fetch_bytes,
        public_key=public_key, state=state,
    )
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


# PyInstaller onefile sets these in the process environment. A new exe started
# with them reuses the old temporary folder instead of unpacking itself; when
# the old process exits and deletes that folder, the new build dies with
# missing modules (seen in the 0.3.5 update: "No module named '_sqlite3'").
PYI_ENV_VARS = (
    "_PYI_APPLICATION_HOME_DIR",
    "_PYI_ARCHIVE_FILE",
    "_PYI_PARENT_PROCESS_LEVEL",
    "_PYI_SPLASH_IPC",
    "_MEIPASS2",
)


def _child_env() -> dict[str, str]:
    """The environment for a launched exe, without PyInstaller's private keys."""
    env = os.environ.copy()
    for name in PYI_ENV_VARS:
        env.pop(name, None)
    return env


def _launch_command(command: list[str]) -> None:
    import subprocess
    import sys

    flags = 0
    kwargs: dict[str, object] = {}
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        # No console flash: the new process is a windowless server or the app window.
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        kwargs["startupinfo"] = info
    subprocess.Popen(command, close_fds=True, creationflags=flags, env=_child_env(), **kwargs)


def _launch(path: Path, port: int | None = None) -> None:
    _launch_command(launch_args(path, port))


def watchdog_command(
    dest: Path,
    old: Path | None,
    port: int,
    version: str,
    timeout: float = 90.0,
) -> list[str]:
    """The command line of the rollback watchdog: the new exe checks itself."""
    command = [
        str(dest),
        "--update-watch",
        "--watch-dest",
        str(dest),
        "--watch-version",
        str(version),
        "--watch-port",
        str(int(port)),
        "--watch-timeout",
        str(int(timeout)),
    ]
    if old is not None:
        command += ["--watch-old", str(old)]
    return command


def cleanup_stale(
    target: Path,
    state: Any = None,
    current_version: str | None = None,
) -> None:
    """Remove the files a previous swap left behind. Failures are harmless.

    While an update is pending for the running version, `ezur.exe.old` is kept
    so the watchdog can put it back if the new build does not answer health.
    A pending record older than 15 minutes is stale and is cleared.
    """
    target = Path(target)
    keep_old = False
    if state is not None:
        pending = state.pending()
        if pending:
            started = pending.get("started_at")
            fresh = isinstance(started, (int, float)) and time.time() - float(started) < 900
            same_dest = str(pending.get("dest") or "") == str(target)
            same_version = (
                current_version is None
                or str(pending.get("version") or "") == current_version
            )
            if fresh and same_dest and same_version:
                keep_old = True
            else:
                state.clear_pending()
    for suffix in (".old", ".new", ".failed"):
        if suffix == ".old" and keep_old:
            continue
        stale = target.with_name(target.name + suffix)
        try:
            if stale.is_file():
                stale.unlink()
        except OSError:
            pass


def _swap_and_start(
    new: Path,
    dest: Path,
    launch: Callable[..., None],
    port: int | None,
    *,
    state: Any = None,
    version: str | None = None,
    launch_watchdog: Callable[[list[str]], None] | None = None,
    watchdog_timeout: float = 90.0,
) -> bool:
    """Replace `dest` with the verified `new` exe and start it; undo on failure.

    Returns True when the rollback watchdog was started.
    """
    old = dest.with_name(dest.name + ".old")
    try:
        old.unlink()
    except FileNotFoundError:
        pass
    if not dest.exists():
        raise OSError(f"the executable was not found at {dest}")
    if state is not None and version:
        state.set_pending(
            {"version": version, "dest": str(dest), "old": str(old), "started_at": time.time()}
        )
    os.replace(dest, old)
    try:
        os.replace(new, dest)
    except OSError:
        os.replace(old, dest)
        if state is not None:
            state.clear_pending()
        raise
    watched = False
    try:
        if launch_watchdog is not None and version and port:
            try:
                launch_watchdog(watchdog_command(dest, old, port, version, watchdog_timeout))
                watched = True
            except OSError:
                watched = False
        launch(dest, port)
    except OSError:
        try:
            os.replace(dest, dest.with_name(dest.name + ".failed"))
        except OSError:
            pass
        os.replace(old, dest)
        if state is not None:
            state.clear_pending()
        raise
    return watched


def install(
    status: dict[str, Any],
    target: Path,
    download: Callable[[str, Path], None] = download,
    launch: Callable[..., None] = _launch,
    frozen: bool | None = None,
    port: int | None = None,
    installed: Path | None = None,
    state: Any = None,
    launch_watchdog: Callable[[list[str]], None] | None = None,
    watchdog_timeout: float = 90.0,
) -> dict[str, Any]:
    """Download, verify and swap the exe. The verified exe takes over as the engine.

    Frozen: replaces the running exe. Source run (the Brave session): the
    installed exe at `installed` (default `%LOCALAPPDATA%\\Programs\\ezur\\ezur.exe`)
    is replaced, a copy is kept as `ezur.exe.staged` beside the checkout, and the
    new exe is started with `--updated --port <port>`. The caller stops the old
    process; the new one waits for the account lock and becomes the only engine.

    Fail closed: no signature, no digest, a size mismatch, a bad version or a
    rollback attempt raises `ValueError` before any file is touched. A failed
    launch puts the old exe back, so a bad build does not leave the app gone.
    """
    if not status.get("available"):
        raise ValueError(
            status.get("error") or status.get("blocked_reason") or "no newer release is available"
        )
    if not status.get("signature_ok"):
        raise ValueError(status.get("signature_error") or "the release is not signed")
    asset_url = str(status.get("asset_url") or "")
    expected = str(status.get("digest") or "").lower().removeprefix("sha256:")
    latest = str(status.get("latest") or "")
    if not asset_url:
        raise ValueError("the release has no ezur.exe asset")
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("the release asset has no sha256 digest")
    if state is not None and latest:
        if state.is_bad(latest):
            raise ValueError(f"version {latest} failed to start before")
        highest = state.highest_version()
        if highest and is_newer(highest, latest):
            raise ValueError(f"rollback blocked: {latest} is older than {highest}")

    target = Path(target)
    if frozen is None:
        frozen = bool(getattr(__import__("sys"), "frozen", False))
    if launch_watchdog is None and launch is _launch:
        launch_watchdog = _launch_command
    new = target.with_name(target.name + ".new")
    old = target.with_name(target.name + ".old")
    for path in (new, old):
        try:
            path.unlink()
        except FileNotFoundError:
            pass

    staged: Path | None = None
    launch_port = port
    watched = False
    try:
        download(asset_url, new)
        actual = file_digest(new)
        if actual != expected:
            raise ValueError(f"sha256 mismatch: expected {expected}, got {actual}")
        size = status.get("size")
        if isinstance(size, int) and size > 0 and new.stat().st_size != size:
            raise ValueError(f"size mismatch: expected {size}, got {new.stat().st_size}")
        if frozen:
            watched = _swap_and_start(
                new, target, launch, launch_port, state=state, version=latest or None,
                launch_watchdog=launch_watchdog, watchdog_timeout=watchdog_timeout,
            )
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
                    watched = _swap_and_start(
                        staged_copy, dest, launch, launch_port, state=state,
                        version=latest or None, launch_watchdog=launch_watchdog,
                        watchdog_timeout=watchdog_timeout,
                    )
                finally:
                    try:
                        staged_copy.unlink()
                    except OSError:
                        pass
            else:
                dest = staged
                if state is not None and latest:
                    state.set_pending(
                        {"version": latest, "dest": str(staged), "old": None, "started_at": time.time()}
                    )
                if launch_watchdog is not None and latest and launch_port:
                    try:
                        launch_watchdog(
                            watchdog_command(staged, None, launch_port, latest, watchdog_timeout)
                        )
                        watched = True
                    except OSError:
                        watched = False
                try:
                    launch(staged, launch_port)
                except OSError:
                    if state is not None:
                        state.clear_pending()
                    raise
        if state is not None and latest:
            state.mark_installed(latest)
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
        "watchdog": watched,
    }
