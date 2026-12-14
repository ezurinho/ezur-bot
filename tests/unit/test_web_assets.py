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


def test_the_narrow_layout_keeps_the_topbar_and_charts_usable():
    css = (ROOT / "web" / "styles.css").read_text(encoding="utf-8")

    assert "@media (max-width: 640px)" in css
    assert "grid-template-rows: auto minmax(0, 1fr) 34px" in css
    assert ".chart { height: 240px; }" in css
    assert ".focus-open { width: 100%; }" in css
