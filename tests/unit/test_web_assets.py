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
