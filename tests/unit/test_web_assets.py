from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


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
