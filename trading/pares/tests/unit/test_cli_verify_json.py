"""`verify-data --json` is the machine-readable form of the quality gate."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
from typer.testing import CliRunner

from pares.cli import app

ROOT = Path(__file__).resolve().parents[2]
HOUR_MS = 3_600_000
START = int(pd.Timestamp("2026-01-01T00:00:00Z").timestamp() * 1000)


def _lake(tmp_path: Path, offsets: list[int]) -> Path:
    shutil.copytree(ROOT / "config", tmp_path / "config")
    folder = tmp_path / "data" / "lake" / "okx" / "spot" / "BTC"
    folder.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "open_ts": [START + offset * HOUR_MS for offset in offsets],
            "open": 100.0,
            "high": 101.0,
            "low": 99.0,
            "close": 100.0,
        }
    )
    frame.to_parquet(folder / "1h.parquet", index=False)
    return tmp_path / "config"


def test_verify_data_json_prints_a_passing_report(tmp_path: Path) -> None:
    config = _lake(tmp_path, [0, 1, 2, 3])

    result = CliRunner().invoke(
        app, ["verify-data", "--json", "--config-dir", str(config)]
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["passed"] is True
    assert payload["checks"][0]["name"] == "okx/spot/BTC/1h"
    # A machine-readable run does not also write the human report file.
    assert not (tmp_path / "data" / "quality").exists()


def test_verify_data_json_keeps_stdout_empty_on_an_empty_lake(tmp_path: Path) -> None:
    config = tmp_path / "config"
    shutil.copytree(ROOT / "config", config)

    result = CliRunner().invoke(
        app, ["verify-data", "--json", "--config-dir", str(config)]
    )

    assert result.exit_code == 1
    # A pipe gets one document or nothing, never a sentence mixed with JSON.
    assert result.stdout == ""
    payload = json.loads(result.stderr)
    assert payload["passed"] is False
    assert "lake is empty" in payload["error"]


def test_verify_data_json_still_reports_a_failing_lake(tmp_path: Path) -> None:
    config = _lake(tmp_path, [0, 3])

    result = CliRunner().invoke(
        app, ["verify-data", "--json", "--config-dir", str(config)]
    )

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    assert payload["passed"] is False
    assert payload["checks"][0]["failures"]
