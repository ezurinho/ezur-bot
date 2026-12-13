"""The dashboard keeps the small promises a refresh must not break.

There is no browser harness in this repository; these checks read the shipped
script and pin the wiring that a refactor could quietly move.
"""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "web" / "app.js"


def test_the_coverage_table_keeps_its_scroll_across_a_refresh() -> None:
    # The page has several .table-scroll panels now. Saving the first one
    # reset the coverage table to the top every minute.
    source = APP.read_text(encoding="utf-8")
    assert 'const scroll = scroller.scrollTop;' in source
    assert 'scroller.scrollTop = scroll;' in source
    assert 'const scroller = $("#coverage-table-scroll");' in source
    assert 'const scroll = $(".table-scroll").scrollTop;' not in source
