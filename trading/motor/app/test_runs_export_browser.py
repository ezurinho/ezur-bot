"""The runs filter and its CSV export in a real headless browser."""

from __future__ import annotations

import csv
import io
import json
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "app" / "ui"

RUNS = [
    {
        "id": "btc-trend-1d-a", "strategy_id": "btc-trend-1d", "cycle_id": "c1",
        "version": "1.0.0", "created_at": "2026-12-01T00:00:00Z",
        "label": "trend breakout", "verdict": "APPROVED",
        "metrics": {"pf_net": 1.42, "pf_ci95": [1.2, 1.6], "t_stat": 2.3, "mdd": 0.18},
    },
    {
        "id": "btc-reversion-5m-b", "strategy_id": "btc-reversion-5m", "cycle_id": "c1",
        "version": "1.0.0", "created_at": "2026-12-02T00:00:00Z",
        "label": "reversion, fade", "verdict": "REJECTED",
        "metrics": {"pf_net": 0.72, "pf_ci95": [0.6, 0.8], "t_stat": -1.1, "mdd": 0.44},
    },
]
STATE = {
    "runs": RUNS,
    "strategies": [
        {"id": "btc-trend-1d", "name": "trend", "family": "trend", "timeframe": "1d"},
        {"id": "btc-reversion-5m", "name": "reversion", "family": "reversion", "timeframe": "5m"},
    ],
    "events": [], "cycles": [], "files": [],
    "generated_at": "2026-12-14T00:00:00Z",
    "project": {"engine_version": "4.0.0", "dataset": {"instrument": "BTC", "rows": 1}},
}
RESULTS = {"results": [], "specs": [], "validation": {}, "verification": {},
           "sensitivity": {}, "universe": []}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI), **kwargs)

    def do_GET(self):  # noqa: N802
        if self.path.split("?")[0] == "/api/state":
            self._json(STATE)
            return
        if self.path.split("?")[0] == "/api/results":
            self._json(RESULTS)
            return
        if self.path.split("?")[0] == "/api/health":
            self._json({"ok": True})
            return
        super().do_GET()

    def _json(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


class RunsExportBrowserTest(unittest.TestCase):
    def test_the_filter_exports_only_the_visible_runs(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(accept_downloads=True)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/#/runs")
                page.locator("[data-run]").first.wait_for(timeout=15000)
                self.assertEqual(page.locator("[data-run]").count(), 2, errors)
                self.assertEqual(
                    page.locator("#run-summary").inner_text(),
                    "2 runs · 1 approved · best pf 1.42 · median pf 1.07",
                )
                page.locator("#f-strategy").select_option("btc-trend-1d")
                page.wait_for_timeout(100)
                self.assertEqual(page.locator("[data-run]").count(), 1)
                self.assertEqual(
                    page.locator("#run-summary").inner_text(),
                    "1 run · 1 approved · best pf 1.42 · median pf 1.42",
                )
                with page.expect_download() as caught:
                    page.locator("#f-export").click()
                download = caught.value
                self.assertEqual(download.suggested_filename, "motor-runs.csv")
                text = Path(download.path()).read_text(encoding="utf-8")
                rows = list(csv.reader(io.StringIO(text)))
                self.assertEqual(rows[0][:6], ["id", "strategy_id", "label",
                                               "version", "created_at", "verdict"])
                self.assertEqual(len(rows), 2, text)
                self.assertEqual(rows[1][0], "btc-trend-1d-a")
                self.assertEqual(rows[1][2], "trend breakout")
                browser.close()
        finally:
            server.shutdown()
            server.server_close()

    def test_the_shortcut_sheet_and_the_run_summary_copy(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                context = browser.new_context(
                    permissions=["clipboard-read", "clipboard-write"])
                page = context.new_page()
                errors: list[str] = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/#/runs")
                page.locator("[data-run]").first.wait_for(timeout=15000)
                # ? opens the sheet and Escape closes it.
                self.assertEqual(page.evaluate("document.documentElement.dataset.theme"), "dark")
                page.keyboard.press("?")
                page.locator(".shortcut-list").wait_for(timeout=5000)
                sheet = page.locator(".shortcut-list").inner_text()
                for key in ("?", "/", "t", "Enter", "Esc"):
                    self.assertIn(key, sheet)
                self.assertIn("search runs", sheet)
                page.keyboard.press("Escape")
                self.assertEqual(page.locator(".shortcut-list").count(), 0)
                # / focuses the run search.
                page.keyboard.press("/")
                self.assertEqual(page.evaluate("document.activeElement.id"), "f-q")
                # A field keeps its own keys: ? is a character there, not a dialog.
                page.keyboard.type("?")
                self.assertEqual(page.locator(".shortcut-list").count(), 0)
                self.assertEqual(page.locator("#f-q").input_value(), "?")
                page.locator("#f-q").fill("")
                # The visible button opens the same sheet.
                page.locator("#btn-keys").click()
                page.locator(".shortcut-list").wait_for(timeout=5000)
                page.locator("#m-close").click()
                self.assertEqual(page.locator(".shortcut-list").count(), 0)
                # t switches the theme and back; the choice is saved.
                page.keyboard.press("t")
                self.assertEqual(page.evaluate("document.documentElement.dataset.theme"), "light")
                page.keyboard.press("t")
                self.assertEqual(page.evaluate("document.documentElement.dataset.theme"), "dark")
                # The run page copies a plain-text summary.
                page.goto(origin + "/#/runs/btc-trend-1d-a")
                page.locator("#copy-run").wait_for(timeout=10000)
                page.locator("#copy-run").click()
                page.wait_for_function(
                    "document.querySelector('#copy-run').textContent === 'copied'",
                    timeout=5000,
                )
                copied = page.evaluate("navigator.clipboard.readText()")
                self.assertIn("trend breakout · btc-trend-1d-a", copied)
                self.assertIn("verdict: APPROVED", copied)
                self.assertIn("net pf 1.42 (95% 1.2–1.6)", copied)
                self.assertIn("cycle c1", copied)
                self.assertEqual(errors, [])
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
