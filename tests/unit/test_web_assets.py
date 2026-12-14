from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "web" / "app.js"
WALKFORWARD = ROOT / "web" / "walkforward.js"


def test_dashboard_does_not_repaint_canvases_on_a_permanent_frame_loop():
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    graph = (ROOT / "web" / "graph.js").read_text(encoding="utf-8")

    assert "requestAnimationFrame(frame)" not in app
    assert "requestAnimationFrame(loop)" not in graph


def test_doctor_has_a_next_step_and_a_keyboard_close():
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

    assert 'aria-controls="doctor-panel"' in page
    assert 'aria-expanded="false"' in page
    assert "Next step" in app
    assert "closeDoctor" in app
    assert 'event.key === "Escape"' in app
    assert report_paper_row(app)


def report_paper_row(app: str) -> bool:
    return '"Paper mode"' in app and "live_enabled" in app


def test_the_calendar_panel_loads_before_the_dashboard_app():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

    assert 'id="calendar-body"' in page
    assert 'id="calendar-summary"' not in page
    assert page.index("/static/coverage.js") < page.index("/static/app.js")
    assert (ROOT / "web" / "coverage.js").is_file()


def test_the_focus_panel_has_a_place_and_loads_before_the_app():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

    assert 'id="focus-panel"' in page
    assert 'id="focus-body"' in page
    assert 'id="focus-heading"' in page
    assert 'aria-labelledby="focus-heading"' in page
    assert page.index("/static/focus.js") < page.index("/static/app.js")
    assert (ROOT / "web" / "focus.js").is_file()


def test_the_paper_stamp_says_no_orders_without_colour():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

    assert 'class="mode-stamp"' in page
    assert 'aria-label="Paper mode. No orders."' in page
    assert 'class="mode-sub">no orders</span>' in page


def test_the_flat_paper_theme_has_no_gradient_or_card_shadow():
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    assert "gradient" not in css
    assert "box-shadow" not in css


def test_the_health_band_loads_before_the_app_and_names_the_four_cells():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")

    assert 'id="health-band"' in page
    assert 'id="health-heading"' in page
    assert 'id="health-grid"' in page
    assert 'aria-describedby="health-note"' in page
    assert "Saved data only. A missing value stays missing." in page
    assert page.index("/static/health.js") < page.index("/static/app.js")
    assert (ROOT / "web" / "health.js").is_file()


def test_the_setup_score_names_the_first_gap_without_a_new_request():
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    health = (ROOT / "web" / "health.js").read_text(encoding="utf-8")
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")

    assert 'id="health-score"' in page
    assert 'aria-label="Saved setup score"' in page
    assert "paintScore" in health
    assert "first gap: " in health
    assert 'score: $("#health-score")' in app
    assert '"Setup score"' in app


def test_the_health_band_reads_existing_payloads_and_adds_no_request():
    health = (ROOT / "web" / "health.js").read_text(encoding="utf-8")
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")

    assert "fetch(" not in health
    assert "/api/" not in health
    assert "ParesHealth.create" in app
    assert "health.screen" in app
    assert "health.walkforward" in app


def test_the_health_band_wraps_to_two_columns_at_360():
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    assert "grid-template-columns: repeat(2, minmax(0, 1fr))" in css
    assert ".health-cell[data-tone=\"warn\"]" in css
    assert ".health-open" in css


def test_the_doctor_has_a_loading_row_and_names_the_saved_screen():
    app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")

    assert "Reading saved data..." in app
    assert '"Saved screen"' in app
    assert "screen_reports" in app


def test_the_narrow_layout_keeps_the_topbar_and_charts_usable():
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    assert "@media (max-width: 640px)" in css
    assert "grid-template-rows: auto minmax(0, 1fr) 34px" in css
    assert ".chart { height: 240px; }" in css
    assert ".focus-open { width: 100%; }" in css


# -- small promises carried from the round one branch ---------------------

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


def test_the_dashboard_starts_dark_and_keeps_one_theme_toggle() -> None:
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    source = APP.read_text(encoding="utf-8")
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    # Dark is applied before the stylesheet paints, so there is no light flash.
    assert 'id="theme-toggle"' in page
    assert page.index("pares:theme") < page.index("/static/styles.css")
    assert 'var theme = "dark"' in page
    assert 'dataset.theme = theme' in page

    # One control, stored, with the label and state kept in sync.
    assert "THEME_KEY = \"pares:theme\"" in source
    assert 'saved === "light" || saved === "dark"' in source
    assert 'button.setAttribute("aria-pressed", String(theme === "dark"))' in source
    assert "localStorage.setItem(THEME_KEY, theme)" in source
    assert source.count('id="theme-toggle"') == 0  # only the page owns the node

    # The base palette is dark and the paper one is opt-in.
    base = css[: css.index(':root[data-theme="light"]')]
    assert "--bg: #0e1011;" in base
    assert "color-scheme: dark;" in base
    assert 'color-scheme: light;' in css
    assert "prefers-reduced-motion: reduce" in css
    assert "text-transform: uppercase" not in css
