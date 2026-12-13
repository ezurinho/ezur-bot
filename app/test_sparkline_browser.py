"""The Runs table sparkline in a real browser.

The unit test proves the path. This test proves the table draws one line per
saved curve, names it for a screen reader, and opens a row from the keyboard
without breaking the narrow page.
"""
from __future__ import annotations

import json
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "app" / "ui"

RUNS = [
    {
        "id": "trend-v1-alpha",
        "strategy_id": "trend",
        "label": "alpha",
        "version": "1.0.0",
        "verdict": "REJECTED",
        "created_at": "2026-12-01T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 420, "pf_net": 1.12, "pf_ci95": [0.9, 1.3], "t_stat": 1.2, "mdd": -0.21},
        "gates": {},
        "equity": [1, 1.2, 1.05, 1.3],
    },
    {
        "id": "trend-v1-beta",
        "strategy_id": "trend",
        "label": "beta",
        "version": "1.0.1",
        "verdict": "INCONCLUSIVE",
        "created_at": "2026-12-02T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 390, "pf_net": 1.04, "pf_ci95": [0.8, 1.2], "t_stat": 0.8, "mdd": -0.18},
        "gates": {},
        "equity": [1, 0.85, 0.95, 0.9],
    },
    {
        "id": "trend-v1-no-curve",
        "strategy_id": "trend",
        "label": "no curve",
        "version": "1.0.2",
        "verdict": "REJECTED",
        "created_at": "2026-12-03T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 100, "pf_net": 0.9, "pf_ci95": [0.7, 1.1], "t_stat": -0.2, "mdd": -0.3},
        "gates": {},
        "equity": [],
    },
]
STATE = {
    "runs": RUNS,
    "strategies": [
        {"id": "trend", "name": "Trend", "family": "trend", "timeframe": "1d"},
    ],
    "events": [],
    "cycles": [],
    "files": [],
    "generated_at": "2026-12-13T10:00:00Z",
    "project": {
        "engine_version": "4.0.0",
        "app_version": "1.0.46",
        "dataset": {"instrument": "BTC", "rows": 1, "gaps": 0, "duplicates": 0},
    },
}
RESULTS = {"results": [], "specs": []}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI), **kwargs)

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/api/state", "/api/results", "/api/health"):
            payload = {
                "/api/state": STATE,
                "/api/results": RESULTS,
                "/api/health": {"ok": True, "writable": True, "runs": len(RUNS)},
            }[path]
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *_args):
        return


class SparklineBrowserTest(unittest.TestCase):
    def test_runs_table_draws_the_saved_curves_and_opens_a_row_by_keyboard(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/#/runs")
                table = page.locator(".table").first
                table.wait_for(timeout=15000)
                self.assertEqual(page.locator("th.spark-col").inner_text().lower(), "shape")
                self.assertEqual(page.locator("tr[data-run]").count(), 3)
                self.assertEqual(page.locator("[data-spark]").count(), 2)
                self.assertEqual(page.locator('[data-spark="trend-v1-alpha"] svg').count(), 1)
                label = page.locator('[data-spark="trend-v1-alpha"] svg').get_attribute("aria-label")
                self.assertIn("Equity change +30.0%", label)
                self.assertEqual(page.locator('[data-spark="trend-v1-alpha"] title').text_content(),
                                 label)
                self.assertEqual(page.locator(".spark.none").count(), 1)
                self.assertEqual(errors, [])

                row = page.locator('tr[data-run="trend-v1-alpha"]')
                row.focus()
                self.assertEqual(page.evaluate("document.activeElement.dataset.run"), "trend-v1-alpha")
                page.keyboard.press("Enter")
                page.wait_for_timeout(100)
                self.assertTrue(page.url.endswith("#/runs/trend-v1-alpha"), page.url)

                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(origin + "/#/runs")
                table.wait_for(timeout=15000)
                self.assertTrue(page.locator("[data-spark]").first.is_visible())
                self.assertEqual(page.locator("body").evaluate("el => el.scrollWidth <= el.clientWidth"), True)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
