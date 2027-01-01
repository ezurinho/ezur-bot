"""One engine per account, and how a second window finds the first one.

The database lock (`InstanceLock`) is the truth: only one process can hold it.
This module only answers the friendly question a desktop launcher asks before
starting a second engine: *is one already running, and at which address?*

The running server writes a small JSON file beside its lock with its port and
URL, and removes it on a clean exit. A reader never trusts the file alone: it
asks `/api/health` before sending a person to that address.
"""

from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def instance_path(lock_path: str | Path) -> Path:
    """The address file that sits next to the account lock."""
    lock = Path(lock_path)
    return lock.with_name(lock.name + ".instance.json")


def write_instance(lock_path: str | Path, port: int, pid: int | None = None) -> Path:
    """Record where this process serves the dashboard. Best effort."""
    path = instance_path(lock_path)
    record = {
        "pid": int(pid if pid is not None else os.getpid()),
        "port": int(port),
        "url": f"http://127.0.0.1:{int(port)}",
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(record), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass
    return path


def read_instance(lock_path: str | Path) -> dict[str, Any] | None:
    """The last recorded address, or None when it is missing or unreadable."""
    try:
        raw = json.loads(instance_path(lock_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    try:
        port = int(raw.get("port"))
    except (TypeError, ValueError):
        return None
    if not 1 <= port <= 65535:
        return None
    url = str(raw.get("url") or f"http://127.0.0.1:{port}")
    return {**raw, "port": port, "url": url}


def clear_instance(lock_path: str | Path, pid: int | None = None) -> None:
    """Remove the address file, but only when it belongs to this process."""
    path = instance_path(lock_path)
    try:
        if pid is not None:
            try:
                current = json.loads(path.read_text(encoding="utf-8"))
                if int(current.get("pid", -1)) != int(pid):
                    return
            except (OSError, ValueError, TypeError):
                pass
        path.unlink()
    except OSError:
        pass


def probe(url: str, timeout: float = 1.5) -> bool:
    """True when a live ezur server answers `/api/health` at `url`."""
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/api/health", timeout=timeout) as response:
            if response.status != 200:
                return False
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return False
    return isinstance(payload, dict) and payload.get("status") == "ok"


def find_running(lock_path: str | Path, timeout: float = 1.5) -> dict[str, Any] | None:
    """The live instance for this account, or None when nothing answers."""
    record = read_instance(lock_path)
    if record is None:
        return None
    if probe(record["url"], timeout=timeout):
        return record
    return None


def port_in_use(host: str, port: int, timeout: float = 0.5) -> bool:
    """True when something already listens on host:port."""
    target = (host or "").strip().lower()
    if target in {"", "0.0.0.0"}:
        target = "127.0.0.1"
    elif target == "::":
        target = "::1"
    try:
        with socket.create_connection((target, int(port)), timeout=timeout):
            return True
    except OSError:
        return False
