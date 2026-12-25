"""Registry age is one integer from the latest saved run."""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "ui" / "overview.js"


def test_registry_age_days() -> None:
    source = APP.read_text(encoding="utf-8")
    start = source.index("function registryAgeDays(")
    brace = source.index("{", start)
    depth = 0
    end = brace
    while end < len(source):
        if source[end] == "{":
            depth += 1
        elif source[end] == "}":
            depth -= 1
            if depth == 0:
                break
        end += 1
    body = source[start:end + 1]
    script = body + """
      const now = Date.parse('2026-12-13T12:00:00Z');
      if (registryAgeDays('2026-12-13T12:00:00Z', now) !== 0) throw new Error('same day');
      if (registryAgeDays('2026-12-12T12:00:00Z', now) !== 1) throw new Error('one day');
      if (registryAgeDays('2026-12-03T12:00:00Z', now) !== 10) throw new Error('ten days');
      if (registryAgeDays('', now) !== null) throw new Error('empty');
      if (registryAgeDays('2026-12-20T12:00:00Z', now) !== 0) throw new Error('future');
    """
    run = subprocess.run(["node", "-e", script], text=True, capture_output=True, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert run.returncode == 0, run.stderr


def test_registry_age_is_visible() -> None:
    source = APP.read_text(encoding="utf-8")
    assert "Registry age" in source
    assert "registryAgeDays(d.runs[0]?.created_at)" in source
