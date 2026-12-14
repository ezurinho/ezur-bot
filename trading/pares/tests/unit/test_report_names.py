"""The walk-forward report name and the Markdown switch keep their promises."""

from __future__ import annotations

from pathlib import Path

from pares.cli_helpers import (
    _markdown_path,
    _report_path_problem,
    _skipped_nulls_limit,
    _window_shape_tag,
)


def test_a_diagnostic_window_shape_is_named_in_the_report() -> None:
    # Two runs over the same start and window count but a different IS/OOS
    # shape wrote the same file; the second replaced the first.
    assert _window_shape_tag(30, 7, 7, (30, 7, 7)) == ""
    assert _window_shape_tag(45, 7, 7, (30, 7, 7)) == "_is45_oos7_s7"
    assert _window_shape_tag(30, 10, 10, (30, 7, 7)) == "_is30_oos10_s10"


def test_report_writes_markdown_without_saving_the_json(tmp_path: Path) -> None:
    # --no-save --report X used to write nothing at all.
    target = tmp_path / "study.md"
    assert _markdown_path(False, target, "walkforward_okx_perp_2023-01-01_41w") == target


def test_a_skipped_null_is_named_in_the_limits() -> None:
    # --null-reps 0 leaves the p-values empty; a reader must not take that for
    # a measured zero. A normal run adds no such line.
    assert _skipped_nulls_limit(100) is None
    note = _skipped_nulls_limit(0)
    assert note is not None and "skipped" in note and "not zero" in note


def test_no_save_and_no_report_writes_no_markdown() -> None:
    assert _markdown_path(False, None, "walkforward_okx_perp_2023-01-01_41w") is None


def test_the_default_run_keeps_its_markdown_name() -> None:
    stem = "walkforward_okx_perp_2023-01-01_41w"
    assert _markdown_path(True, None, stem) == Path("docs/studies") / f"{stem}.md"


def test_a_report_target_that_is_a_directory_is_refused(tmp_path: Path) -> None:
    # Path.write_text on a directory raised IsADirectoryError after the long
    # study had already run.
    problem = _report_path_problem(tmp_path)
    assert problem is not None and "not a directory" in problem


def test_a_report_target_inside_a_file_is_refused(tmp_path: Path) -> None:
    blocker = tmp_path / "notes.txt"
    blocker.write_text("x", encoding="utf-8")
    problem = _report_path_problem(blocker / "study.md")
    assert problem is not None and "inside a file" in problem


def test_a_plain_file_target_is_accepted(tmp_path: Path) -> None:
    assert _report_path_problem(tmp_path / "new" / "study.md") is None


def test_walkforward_refuses_a_directory_report_before_the_study(tmp_path: Path) -> None:
    from typer.testing import CliRunner

    from pares.cli import app

    result = CliRunner().invoke(app, ["walkforward", "--report", str(tmp_path)])
    assert result.exit_code == 2
    assert "must be a file path, not a directory" in result.output
