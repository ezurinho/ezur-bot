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
