"""The walk-forward report name and the Markdown switch keep their promises."""

from __future__ import annotations

from pathlib import Path

from pares.cli_helpers import _markdown_path, _window_shape_tag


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


def test_no_save_and_no_report_writes_no_markdown() -> None:
    assert _markdown_path(False, None, "walkforward_okx_perp_2023-01-01_41w") is None


def test_the_default_run_keeps_its_markdown_name() -> None:
    stem = "walkforward_okx_perp_2023-01-01_41w"
    assert _markdown_path(True, None, stem) == Path("docs/studies") / f"{stem}.md"
