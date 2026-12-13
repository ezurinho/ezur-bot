"""A zero-length window is a usage error, not a request for the default.

`days or cfg...` treated 0 as "unset", so a user who asked for zero days got
a full default run with no warning. None is the only unset value.
"""

from __future__ import annotations

import re

from typer.testing import CliRunner

from pares.cli import app


def _plain(output: str) -> str:
    """The message without colour or the box that wraps it on a narrow host."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", output).replace("\u2502", " ")
    return " ".join(text.split())


def test_screen_rejects_zero_days() -> None:
    result = CliRunner().invoke(app, ["screen", "--days", "0"])

    assert result.exit_code == 2, result.output
    assert "must be at least 30" in _plain(result.output)
    assert "Traceback" not in result.output


def test_stability_rejects_zero_days() -> None:
    result = CliRunner().invoke(app, ["stability", "--days", "0"])

    assert result.exit_code == 2, result.output
    assert "must be at least 30" in _plain(result.output)


def test_walkforward_rejects_a_zero_cost_scale_before_the_study() -> None:
    # The check used to sit after the positive control and the data gate, so a
    # typo paid for minutes of work before the same message.
    result = CliRunner().invoke(app, ["walkforward", "--cost-scale", "0"])

    assert result.exit_code == 2, result.output
    assert "--cost-scale must be positive" in _plain(result.output)
    assert "Synthetic positive control" not in result.output
    assert "Traceback" not in result.output


def test_stability_rejects_a_zero_step() -> None:
    # A zero step made every window the same slice, and a negative one walked
    # backwards; the study then reported a verdict over windows it never ran.
    result = CliRunner().invoke(app, ["stability", "--step", "0"])

    assert result.exit_code == 2, result.output
    assert "--step must be at least 1" in _plain(result.output)
    assert "Traceback" not in result.output


def test_stability_refuses_two_outputs_on_one_file(tmp_path) -> None:
    # The JSON was written first and the Markdown replaced it, so --output
    # disappeared with no warning. An alias spelling is the same file too.
    target = tmp_path / "run.md"
    for pair in ((str(target), str(target)), (str(target), str(tmp_path / "." / "run.md"))):
        result = CliRunner().invoke(
            app, ["stability", "--output", pair[0], "--report", pair[1]]
        )
        assert result.exit_code == 2, result.output
        assert "--output and --report cannot be the same file" in _plain(result.output)
        assert "Traceback" not in result.output
    assert not target.exists()


def test_walkforward_rejects_zero_window() -> None:
    result = CliRunner().invoke(app, ["walkforward", "--is-days", "0"])

    assert result.exit_code == 2, result.output
    assert "must be at least 1" in _plain(result.output)
    assert "Traceback" not in result.output
