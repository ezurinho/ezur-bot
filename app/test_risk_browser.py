"""The risk map card in a real browser."""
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
    {"id": "a", "label": "alpha", "verdict": "APPROVED", "status": "ok", "metrics": {"pf_net": 1.25, "mdd": -0.12, "n": 400}, "gates": [], "equity": [1, 1.2, 0.9, 1.0, 1.3]},
    {"id": "b", "label": "beta", "verdict": "REJECTED", "status": "ok", "metrics": {"pf_net": 0.82, "mdd": -0.31, "n": 900}, "gates": [], "equity": [1, 1.1, 0.8, 0.9]},
    {"id": "c", "label": "gamma", "verdict": "INCONCLUSIVE", "status": "ok", "metrics": {"pf_net": 1.01, "mdd": -0.08, "n": 120}, "gates": [], "equity": [1, 1.05, 1.01]},
    {"id": "d", "label": "no drawdown", "verdict": "REJECTED", "status": "ok", "metrics": {"pf_net": 0.95, "n": 10}, "gates": []},
]
STATE = {
    "runs": RUNS,
    "strategies": [],
    "events": [],
    "cycles": [],
    "files": [],
    "generated_at": "2026-12-13T09:00:00Z",
    "project": {
        "engine_version": "4.0.0",
        "dataset": {"instrument": "BTC", "rows": 1, "gaps": 0, "duplicates": 0},
    },
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI), **kwargs)

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/api/state", "/api/results"):
            payload = STATE if path == "/api/state" else {"results": [], "specs": []}
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/health":
            body = b'{"ok":true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, *_args):
        return


class RiskMapBrowserTest(unittest.TestCase):
    def test_card_draws_one_dot_per_saved_run_and_keeps_the_break_even_line(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(viewport={"width": 1280, "height": 900})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/#/summary")
                card = page.locator("[data-risk-map]")
                card.wait_for(timeout=15000)
                svg = card.locator('svg[aria-label="Net profit factor against max drawdown for 3 saved runs"]')
                self.assertEqual(svg.count(), 1)
                self.assertEqual(card.locator("[data-risk-run]").count(), 3)
                self.assertEqual(card.locator('[data-risk-run="a"]').count(), 1)
                self.assertIn("PF 1.00", card.inner_text())
                self.assertIn("WORST DRAWDOWN", card.inner_text())
                self.assertIn("31.0%", card.inner_text())
                self.assertIn("2/3", card.inner_text())
                underwater = page.locator("[data-underwater-card]")
                self.assertEqual(underwater.locator("[data-underwater-run]").count(), 3)
                self.assertIn("UNDERWATER TIME", underwater.inner_text())
                self.assertIn("LONGEST", underwater.inner_text())
                self.assertIn("ALL UNDERWATER RUNS, IN TEXT", underwater.inner_text())
                self.assertEqual(errors, [])
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(150)
                box = card.bounding_box()
                self.assertIsNotNone(box)
                self.assertLessEqual(box["x"] + box["width"], 390)
                self.assertEqual(page.locator("body").evaluate("el => el.scrollWidth <= el.clientWidth"), True)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
