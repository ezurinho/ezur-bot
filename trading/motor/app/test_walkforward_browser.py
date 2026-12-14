"""The walk-forward controls in a real browser.

The CSV helper can be correct while the button is not wired. This test serves
the shipped dashboard, gives it a small cycle, clicks Export and reads the
download the browser receives.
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

FOLDS = [
    {
        "fold": index,
        "is_end": f"202{index}-01-01",
        "oos": [f"202{index}-01-01", f"202{index}-12-31"],
        "is_pf": 1.2 + index / 10,
        "oos_pf": 0.8 + index / 10,
        "oos_net_r": index - 2,
        "oos_trades": index + 3,
        "by_symbol": {
            "BTCUSDT": {"net_r": index - 2, "trades": index + 1},
            "ETHUSDT": {"net_r": 2 - index, "trades": index},
        },
    }
    for index in range(1, 9)
]
RESULTS = {
    "results": [{"spec_id": "demo", "version": "1", "status": "ok"}],
    "specs": [{"id": "demo", "version": "1"}],
    "validation": {
        "cycle_id": "test",
        "pbo": {"pbo": 0.1, "n_splits": 8, "blocks": 4},
        "dsr": {"dsr": 0.97, "trials": 20, "sharpe_annual": 1.4, "sr0_annual": 0.4},
        "wfa": {
            "folds": FOLDS,
            "min_trades_per_fold": 30,
            "evaluated_folds": len(FOLDS),
            "folds_requested": len(FOLDS),
            "total_oos_trades": 100,
            "oos_pf_aggregate": 1.2,
        },
    },
    "verification": {},
    "sensitivity": {},
    "universe": [],
}
STATE = {
    "runs": [],
    "strategies": [],
    "events": [],
    "cycles": [],
    "files": [],
    "generated_at": "2026-12-11T20:00:00Z",
    "project": {
        "engine_version": "4.0.0",
        "dataset": {"instrument": "BTC", "rows": 1, "gaps": 0, "duplicates": 0},
    },
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI), **kwargs)

    def do_GET(self):  # noqa: N802
        if self.path.split("?")[0] == "/api/results":
            self._json(RESULTS)
            return
        if self.path.split("?")[0] == "/api/state":
            self._json(STATE)
            return
        if self.path.split("?")[0] == "/api/health":
            self._json({"ok": True})
            return
        super().do_GET()

    def _json(self, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


class WalkforwardBrowserTest(unittest.TestCase):
    def test_the_export_button_downloads_the_visible_folds(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        origin = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                page = browser.new_page(accept_downloads=True)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(origin + "/#/runner")
                button = page.locator("[data-wf-export]")
                button.wait_for(timeout=15000)
                self.assertTrue(button.is_enabled(), errors)
                self.assertEqual(page.locator('svg[aria-label="Walk-forward out-of-sample equity by fold"]').count(), 1)
                self.assertEqual(page.locator("svg [data-equity-fold]").count(), len(FOLDS))
                self.assertEqual(page.locator("[data-rank-fold]").count(), len(FOLDS))
                self.assertEqual(page.locator("[data-rank-fold]").first.get_attribute("data-rank-fold"), "8")
                self.assertEqual(page.locator("[data-heat-symbol]").count(), 16)
                self.assertEqual(page.locator('[data-heat-symbol="BTCUSDT"]').first.get_attribute("data-heat-fold"), "1")
                self.assertEqual(page.locator('[data-heat-symbol="BTCUSDT"]').first.inner_text().split("\n")[0], "-1.00")
                summary = page.locator(".wf-sum").inner_text()
                self.assertIn("7/8", summary)
                self.assertIn("F1 · 0.90", summary)
                self.assertIn("F8 · 1.60", summary)
                verdict = page.locator("[data-wf-verdict]").inner_text()
                self.assertIn("1 of 8 folds fell below 1.00", verdict)
                self.assertIn("F1 · 0.90", verdict)
                self.assertIn("2021-01-01", verdict)
                totals = page.locator(".wf-total-table tbody tr")
                self.assertEqual(totals.count(), 2)
                self.assertIn("BTCUSDT", totals.nth(0).inner_text())
                self.assertIn("+20.00", totals.nth(0).inner_text())
                self.assertIn("44", totals.nth(0).inner_text())
                self.assertIn("+0.45", totals.nth(0).inner_text())
                self.assertIn("F1 · -1.00", totals.nth(0).inner_text())
                self.assertIn("ETHUSDT", totals.nth(1).inner_text())
                self.assertIn("-20.00", totals.nth(1).inner_text())
                self.assertIn("-0.56", totals.nth(1).inner_text())
                self.assertIn("R/trade", page.locator(".wf-total-table thead").inner_text())
                page.locator("[data-wf-limit]").select_option("5")
                page.wait_for_timeout(150)
                self.assertEqual(page.locator("svg [data-fold]").count(), 10)
                self.assertEqual(page.locator("[data-rank-fold]").count(), 5)

                with page.expect_download() as caught:
                    button.click()
                download = caught.value
                self.assertTrue(download.suggested_filename.startswith("motor-walkforward-"))
                text = Path(download.path()).read_text(encoding="utf-8")
                self.assertEqual(text.splitlines()[0], "window,IS,OOS,net,PF,trades")
                self.assertEqual(len(text.splitlines()), 6, text)
                self.assertIn("5,end 2025-01-01", text)
                self.assertNotIn("1,end 2021-01-01", text)
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
