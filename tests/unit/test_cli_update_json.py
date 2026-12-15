"""`update-check --json` prints one JSON object and nothing else."""

from __future__ import annotations

import json

from typer.testing import CliRunner

from pares.cli import app
from pares.commands import update as update_cmd

STATUS = {
    "current": "0.2.61",
    "latest": "0.2.61",
    "update_available": True,
    "release_url": "https://github.com/ezurinho/pares/releases/tag/v0.2.61",
    "error": None,
    "checked_at": 1_700_000_000.0,
    "cached": False,
    "notes": ["Add the update strip.", "Keep the paper warning first."],
}


def test_update_check_json_prints_one_object(monkeypatch) -> None:
    seen: list[object] = []

    def fake(current: str, force: bool = False) -> dict[str, object]:
        seen.append((current, force))
        return dict(STATUS)

    monkeypatch.setattr(update_cmd, "check_for_update", fake)
    result = CliRunner().invoke(app, ["update-check", "--json", "--force"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload == STATUS
    assert seen == [("0.2.61", True)]


def test_update_check_json_keeps_a_failed_feed_as_unknown(monkeypatch) -> None:
    def fake(current: str, force: bool = False) -> dict[str, object]:
        return {**STATUS, "latest": None, "update_available": False, "error": "feed offline"}

    monkeypatch.setattr(update_cmd, "check_for_update", fake)
    result = CliRunner().invoke(app, ["update-check", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["latest"] is None
    assert payload["error"] == "feed offline"
    assert "Update available" not in result.stdout


def test_update_check_human_output_is_unchanged(monkeypatch) -> None:
    monkeypatch.setattr(update_cmd, "check_for_update", lambda current, force=False: dict(STATUS))
    result = CliRunner().invoke(app, ["update-check"])

    assert result.exit_code == 0, result.output
    assert "Pares 0.2.61" in result.output
    assert "Update available" in result.output
    assert result.stdout.lstrip().startswith("{") is False
