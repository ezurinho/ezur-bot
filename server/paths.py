"""Where the app keeps its runtime files, frozen or from source."""

from __future__ import annotations

import sys
from pathlib import Path


def app_dir() -> Path:
    """The folder the executable owns: beside the exe, or the repo root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]
