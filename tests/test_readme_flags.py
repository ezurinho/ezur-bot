"""The README truth gate, checked from the test suite too.

The standalone tool runs the real ``--help`` and ``--version`` commands. This
test keeps the same gate in pytest, so a README drift fails locally and in CI.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_matches_the_shipped_entry_points() -> None:
    result = subprocess.run(
        [sys.executable, "tools/check_readme_truth.py"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    assert result.returncode == 0, result.stdout
    assert "README truth check:" in result.stdout
