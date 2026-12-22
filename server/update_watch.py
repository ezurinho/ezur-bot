"""Rollback watchdog for an in-app update.

The old process starts the new exe and leaves. This small helper runs as the
new exe with `--update-watch`: it waits until `/api/health` answers with the
new version. When it does, the update is confirmed and the old exe is removed.
When it does not (crash, missing file, bad build), the old exe goes back in
place, the bad version is remembered and the old build starts again.

It runs before the normal desktop startup, takes no account lock and never
touches the paper database.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

from .update import _launch_command
from .update_state import UpdateState


def probe_health(port: int, timeout: float = 2.0) -> dict[str, Any] | None:
    """Read `/api/health` from the local server. None when it does not answer."""
    url = f"http://127.0.0.1:{int(port)}/api/health"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "ezur-update-watch/1"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _default_log(message: str) -> None:
    import logging

    logging.getLogger("ezur.update_watch").info("%s", message)
    try:
        path = UpdateState().path.parent / "logs" / "update.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {message}\n")
    except OSError:
        pass


def _launch_old(path: Path, port: int | None) -> None:
    command = [str(path)]
    if port:
        command += ["--port", str(int(port))]
    _launch_command(command)


def run_watch(
    dest: Path,
    old: Path | None,
    port: int,
    version: str,
    timeout: float = 90.0,
    *,
    probe: Callable[[int], dict[str, Any] | None] = probe_health,
    launch: Callable[[Path, int | None], None] = _launch_old,
    state: UpdateState | None = None,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    log: Callable[[str], None] = _default_log,
) -> int:
    """Confirm the new build or put the old exe back. 0 = confirmed, 1 = rolled back."""
    dest = Path(dest)
    old = Path(old) if old else None
    state = state or UpdateState()
    deadline = clock() + max(0.0, float(timeout))
    while True:
        info = probe(port)
        if info and info.get("status") == "ok" and str(info.get("version") or "") == version:
            state.mark_installed(version)
            state.clear_pending()
            if old is not None:
                try:
                    if old.is_file():
                        old.unlink()
                except OSError:
                    pass
            log(f"update confirmed: version {version}")
            return 0
        if clock() >= deadline:
            break
        sleep(1.0)

    state.mark_bad(version)
    state.clear_pending()
    if old is not None and old.is_file():
        failed = dest.with_name(dest.name + ".failed")
        try:
            if failed.exists():
                failed.unlink()
        except OSError:
            pass
        try:
            if dest.exists():
                os.replace(dest, failed)
            os.replace(old, dest)
            launch(dest, port)
            log(f"update failed: version {version} did not answer; old exe restored")
        except OSError as error:
            log(f"update failed: could not restore the old exe: {error}")
    else:
        log(f"update failed: version {version} did not answer; no old exe to restore")
    return 1
