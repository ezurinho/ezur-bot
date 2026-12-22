"""Small state file for the updater: highest version seen, bad builds, pending swap.

The file lives in the shared account folder (`%LOCALAPPDATA%\\ezur`). It gives
the updater three guards that the release API alone cannot give:

- rollback protection: a release older than the highest version ever installed
  is refused, even if GitHub points at it;
- bad build guard: a version that failed its health check after the swap is
  never installed again (a newer version is still allowed);
- pending swap: tells the new build and the watchdog that an update is in
  flight, so the old exe stays available until the new one answers /api/health.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .paths import shared_root
from .update import is_newer


def default_state_path() -> Path:
    return shared_root() / "update_state.json"


class UpdateState:
    """Read and write the updater state with atomic file replaces."""

    def __init__(self, path: Path | str | None = None) -> None:
        self.path = Path(path) if path is not None else default_state_path()

    def load(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raw = {}
        if not isinstance(raw, dict):
            raw = {}
        highest = raw.get("highest_version")
        bad = raw.get("bad_versions")
        pending = raw.get("pending")
        return {
            "highest_version": highest if isinstance(highest, str) and highest else None,
            "bad_versions": [str(item) for item in bad] if isinstance(bad, list) else [],
            "pending": pending if isinstance(pending, dict) else None,
        }

    def save(self, data: dict[str, Any]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(self.path.name + ".tmp")
            temporary.write_text(
                json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
            os.replace(temporary, self.path)
        except OSError:
            pass

    def highest_version(self) -> str | None:
        return str(self.load()["highest_version"] or "") or None

    def is_bad(self, version: str) -> bool:
        return version in self.load()["bad_versions"]

    def mark_installed(self, version: str) -> None:
        data = self.load()
        highest = data["highest_version"]
        if not highest or is_newer(version, highest):
            data["highest_version"] = version
        self.save(data)

    def mark_bad(self, version: str) -> None:
        data = self.load()
        if version not in data["bad_versions"]:
            data["bad_versions"].append(version)
        self.save(data)

    def pending(self) -> dict[str, Any] | None:
        return self.load()["pending"]

    def set_pending(self, info: dict[str, Any]) -> None:
        data = self.load()
        payload = dict(info)
        payload.setdefault("started_at", time.time())
        data["pending"] = payload
        self.save(data)

    def clear_pending(self) -> None:
        data = self.load()
        if data["pending"] is not None:
            data["pending"] = None
            self.save(data)

    def fingerprint(self) -> str:
        data = self.load()
        return f"{data['highest_version'] or ''}|{','.join(sorted(data['bad_versions']))}"
