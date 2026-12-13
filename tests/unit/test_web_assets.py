"""The dashboard keeps the small promises a refresh must not break.

There is no browser harness in this repository; these checks read the shipped
script and pin the wiring that a refactor could quietly move.
"""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "web" / "app.js"


def test_the_reports_table_keeps_its_scroll_across_a_refresh() -> None:
    source = APP.read_text(encoding="utf-8")
    start = source.index("const scroll = reportsView.scroll.scrollTop;")
    rebuild = source.index("reportsView.rows.replaceChildren();")
    restore = source.index("reportsView.scroll.scrollTop = scroll;")
    assert start < rebuild < restore


def test_the_reports_panel_names_when_the_manifest_check_ran() -> None:
    source = APP.read_text(encoding="utf-8")
    assert "function checkedLabel(iso)" in source
    assert 'const checked = payload.generated_at ? checkedLabel(payload.generated_at) : "";' in source
    assert 'checked ? ` · ${checked}` : ""' in source


def test_the_coverage_table_keeps_its_scroll_across_a_refresh() -> None:
    # The page has several .table-scroll panels now. Saving the first one
    # reset the coverage table to the top every minute.
    source = APP.read_text(encoding="utf-8")
    assert 'const scroll = scroller.scrollTop;' in source
    assert 'scroller.scrollTop = scroll;' in source
    assert 'const scroller = $("#coverage-table-scroll");' in source
    assert 'const scroll = $(".table-scroll").scrollTop;' not in source
