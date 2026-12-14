"""`evidence inventory --json` prints the inventory and writes nothing."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from typer.testing import CliRunner

from pares.cli import app

ROOT = Path(__file__).resolve().parents[2]


def test_evidence_inventory_json_prints_and_writes_nothing(tmp_path: Path) -> None:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    reports = tmp_path / "reports"
    reports.mkdir()
    out = tmp_path / "evidence"

    result = CliRunner().invoke(
        app,
        [
            "evidence",
            "inventory",
            "--json",
            "--reports-dir",
            str(reports),
            "--out-dir",
            str(out),
            "--config-dir",
            str(tmp_path / "config"),
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["summary"]["reports"] == 0
    assert not out.exists()
