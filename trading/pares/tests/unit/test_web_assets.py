"""The dashboard keeps the small promises a refresh must not break.

There is no browser harness in this repository; these checks read the shipped
script and pin the wiring that a refactor could quietly move.
"""

from __future__ import annotations

from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "web" / "app.js"
WALKFORWARD = Path(__file__).resolve().parents[2] / "web" / "walkforward.js"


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


def test_a_walkforward_export_is_attached_before_the_click_and_revoked_later() -> None:
    # A detached link and an immediate revoke can cancel the file in some
    # browsers; the export worked only by accident.
    source = WALKFORWARD.read_text(encoding="utf-8")
    link = source.index('const link = document.createElement("a");')
    append = source.index("(document.body || document.documentElement).append(link);")
    click = source.index("link.click();")
    remove = source.index("link.remove();")
    revoke = source.index("setTimeout(() => URL.revokeObjectURL(url), 1000);")
    assert link < append < click < remove < revoke


def test_a_walkforward_text_cell_cannot_start_a_spreadsheet_formula() -> None:
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert r"/^[=+\-@\t\r]/" in source
    assert "`'${raw}`" in source
    # A negative money cell must stay a number, not become text.
    assert r"/^-?\d+(\.\d+)?$/" in source


def test_the_walkforward_export_name_says_how_many_windows_it_holds() -> None:
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert "-${count}w.csv" in source
    assert "Download the ${data.rows.length} shown window" in source


def test_a_late_symbol_reply_cannot_repaint_the_newer_chart() -> None:
    # A quick BTC -> ETH switch fired two reads. The slower BTC reply used to
    # land last and draw BTC data under the ETH title.
    source = APP.read_text(encoding="utf-8")
    request = source.index("const request = ++symbolRequest;")
    fetch_at = source.index("[series, funding, basis] = await Promise.all([", request)
    guard = source.index("if (request !== symbolRequest) return;", fetch_at)
    paint = source.index("const hasPrice = series.t.length > 0;", guard)
    assert request < fetch_at < guard < paint


def test_the_coverage_table_names_a_symbol_days_behind() -> None:
    source = APP.read_text(encoding="utf-8")
    assert "const newest = ov.series.reduce(" in source
    assert "d behind" in source
    assert 'class="tag late"' in source


def test_the_walkforward_chart_does_not_draw_a_missing_net_as_zero() -> None:
    # Number(null) is 0: a half-written window used to paint a $0 bar that the
    # report never measured. The table already said "—" for the same cell.
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert "const nets = rows.map((row) => {" in source
    assert "const value = toNumber(row.net_usd);" in source
    assert "Number.isFinite(value) ? value : null" in source
    assert "nets: rows.map((row) => Number(row.net_usd) || 0)" not in source


def test_the_walkforward_panel_names_a_window_without_a_net() -> None:
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert "nets.filter((value) => value === null).length" in source
    assert "without net" in source


def test_a_missing_walkforward_net_stops_the_running_total() -> None:
    # Number(null) is 0: the line continued through a hole and the total was
    # short by the unmeasured window. It now breaks at the first gap.
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert "if (!Number.isFinite(value)) broken = true;" in source
    assert "if (broken) return null;" in source
    assert "running += Number(row.net_usd) || 0" not in source


def test_a_missing_walkforward_net_is_not_colored_positive() -> None:
    source = WALKFORWARD.read_text(encoding="utf-8")
    assert (
        'const netClass = Number.isFinite(net) ? (net < 0 ? "num neg" : "num pos") : "num";'
        in source
    )
    assert 'const net5Class = net5 === null ? "num" : net5 < 0 ? "num neg" : "num pos";' in source


def test_the_coverage_table_can_be_filtered_and_exported() -> None:
    html = (APP.parent / "index.html").read_text(encoding="utf-8")
    assert 'id="coverage-filter"' in html
    assert 'aria-controls="coverage"' in html
    assert 'id="coverage-export"' in html
    assert 'id="coverage-count"' in html
    source = APP.read_text(encoding="utf-8")
    for name in ("filteredCoverageRows", "renderCoverageRows", "coverageCsv", "downloadCoverageCsv"):
        assert f"function {name}(" in source
    assert 'link.download = "pares-lake-coverage.csv";' in source
    assert 'setTimeout(() => URL.revokeObjectURL(url), 0);' in source
    assert "row.coverage * 100" in source


def test_the_coverage_table_keeps_its_scroll_across_a_refresh() -> None:
    # The page has several .table-scroll panels now. Saving the first one
    # reset the coverage table to the top every minute.
    source = APP.read_text(encoding="utf-8")
    assert 'const scroll = scroller.scrollTop;' in source
    assert 'scroller.scrollTop = scroll;' in source
    assert 'const scroller = $("#coverage-table-scroll");' in source
    assert 'const scroll = $(".table-scroll").scrollTop;' not in source
