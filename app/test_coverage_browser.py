"""The gate coverage card in a real browser."""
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

GATES = [
    "pf_net", "pf_ci_low", "t_stat", "trades", "cost_stress_2x", "mdd_budget",
    "funding", "pbo", "dsr", "minbtl", "wfa", "benchmark_alpha",
]
RUNS = [
    {
        "id": "a", "strategy_id": "trend", "label": "alpha", "version": "1.0.0",
        "verdict": "REJECTED", "created_at": "2026-12-01T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 120, "pf_net": 1.1, "pf_ci95": [0.9, 1.2], "t_stat": 1.0, "mdd": -0.2, "sharpe": 0.5},
        "gates": {"pf_net": {"pass": True}, "trades": {"pass": True}},
        "equity": [1, 1.1, 1.05],
    },
    {
        "id": "b", "strategy_id": "trend", "label": "beta", "version": "1.0.1",
        "verdict": "REJECTED", "created_at": "2026-12-02T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 90, "pf_net": 0.9, "pf_ci95": [0.7, 1.1], "t_stat": -0.2, "mdd": -0.3, "sharpe": -0.1},
        "gates": {"pf_net": {"pass": False}, "trades": {"pass": False}},
        "equity": [1, 0.9, 0.95],
    },
    {
        "id": "c", "strategy_id": "trend", "label": "gamma", "version": "1.0.2",
        "verdict": "INCONCLUSIVE", "created_at": "2026-12-03T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 60, "pf_net": 1.01, "pf_ci95": [0.8, 1.2], "t_stat": 0.1, "mdd": -0.1, "sharpe": 0.2},
        "gates": {},
        "equity": [1, 1.02],
    },
    {
        "id": "d", "strategy_id": "trend", "label": "delta", "version": "1.0.3",
        "verdict": "INCONCLUSIVE", "created_at": "2026-12-04T00:00:00Z",
        "params": {"bar": "1d"},
        "metrics": {"n": 80, "pf_net": 1.02, "pf_ci95": [0.8, 1.2], "t_stat": 0.2, "mdd": -0.1, "sharpe": 0.3},
        "gates": {gate: {"pass": True} for gate in GATES if gate != "wfa"},
        "equity": [1, 1.01],
    },
]
STATE = {
    "runs": RUNS,
    "strategies": [{"id": "trend", "name": "Trend", "family": "trend", "timeframe": "1d"}],
    "cycles": [{"id": "CYCLE-2026-11", "verdict": "REJECTED", "gates": {}}],
    "events": [],
    "files": [],
    "generated_at": "2026-12-14T10:00:00Z",
    "project": {
        "engine_version": "4.0.0",
        "app_version": "1.0.51",
        "dataset": {
            "instrument": "BTCUSDT_PERP", "rows": 100, "gaps": 0, "duplicates": 0,
            "start": "2026-01-01", "end": "2026-01-02",
        },
    },
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(UI), **kwargs)

    def do_GET(self):  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/api/state", "/api/results", "/api/health"):
            payload = {
                "/api/state": STATE,
                "/api/results": {"results": [], "specs": []},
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


class CoverageBrowserTest(unittest.TestCase):
    def test_card_counts_missing_gates_and_stays_clean_at_360(self) -> None:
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
                page.goto(origin + "/#/summary")
                card = page.locator("[data-gate-coverage-card]")
                card.wait_for(timeout=15000)

                self.assertEqual(card.locator(".cov-row").count(), len(GATES))
                self.assertIn("SAVED RUNS", card.inner_text())
                self.assertIn("4", card.inner_text())
                blind = card.locator('[data-gate="wfa"]')
                self.assertEqual(blind.locator(".cov-badge").inner_text(), "NO DATA")
                label = blind.locator(".cov-track").get_attribute("aria-label")
                self.assertEqual(label, "Trades per fold: 0 pass, 0 fail, 4 no data")
                self.assertIn("ALL GATE COVERAGE, IN TEXT", card.inner_text())
                page.locator("[data-gate-coverage-card] details.cov-data").click()
                self.assertEqual(card.locator("details.cov-data tbody tr").count(), len(GATES))

                paper = page.locator("[data-paper-card]")
                paper.wait_for(timeout=15000)
                self.assertIn("paper only", paper.inner_text().lower())
                self.assertEqual(paper.locator(".paper-count b").inner_text(), "0")
                self.assertIn("No saved run clears every gate", paper.inner_text())
                self.assertEqual(paper.locator(".paper-runs li").count(), len(RUNS))
                paper.locator("details.paper-data summary").click()
                self.assertEqual(paper.locator("details.paper-data tbody tr").count(), len(RUNS))
                paper.locator(".paper-run").first.focus()
                page.wait_for_timeout(100)
                run_box = paper.locator(".paper-run").first.bounding_box()
                context_box = page.locator(".context").bounding_box()
                self.assertIsNotNone(run_box)
                if context_box:
                    self.assertGreaterEqual(run_box["y"], context_box["y"] + context_box["height"] - 2)
                strategy = page.locator("[data-paper-strategy-card]")
                strategy.wait_for(timeout=15000)
                self.assertEqual(strategy.locator(".paper-strategies li").count(), 1)
                self.assertIn("of 1 strategies have a clear run", strategy.inner_text())
                self.assertEqual(strategy.locator(".paper-strategy-lead b").inner_text(), "0")
                self.assertIn("0 of 4 clear", strategy.inner_text())
                self.assertIn("STRATEGIES, IN TEXT", strategy.inner_text())
                nearest = page.locator("[data-nearest-card]")
                nearest.wait_for(timeout=15000)
                self.assertEqual(nearest.locator(".paper-nearest-lead b").inner_text(), "1")
                self.assertIn("delta", nearest.inner_text())
                self.assertIn("wfa no data", nearest.inner_text())
                self.assertEqual(nearest.locator(".paper-nearest-runs li").count(), 3)
                self.assertEqual(errors, [])
                page.screenshot(path=str(ROOT / "docs" / "screenshots" / "registry-1440x900.png"))

                page.set_viewport_size({"width": 360, "height": 800})
                page.wait_for_timeout(150)
                self.assertTrue(page.locator("body").evaluate("el => el.scrollWidth <= el.clientWidth"))
                self.assertTrue(card.is_visible())
                self.assertEqual(card.locator(".cov-row").count(), len(GATES))
                self.assertTrue(paper.is_visible())
                self.assertEqual(paper.locator(".paper-runs li").count(), len(RUNS))
                self.assertTrue(strategy.is_visible())
                self.assertEqual(strategy.locator(".paper-strategies li").count(), 1)
                strategy.screenshot(path=str(ROOT / "docs" / "screenshots" / "strategy-360x800.png"))
                self.assertTrue(nearest.is_visible())
                nearest_box = nearest.bounding_box()
                self.assertIsNotNone(nearest_box)
                self.assertLessEqual(nearest_box["x"] + nearest_box["width"], 361)
                nearest.scroll_into_view_if_needed()
                page.screenshot(path=str(ROOT / "docs" / "screenshots" / "one-gate-away-360x800.png"))
                page.screenshot(path=str(ROOT / "docs" / "screenshots" / "registry-360x800.png"))

                skip = page.locator(".skip")
                skip.focus()
                self.assertTrue(skip.is_visible())
                self.assertEqual(skip.get_attribute("href"), "#view")
                self.assertEqual(page.locator('#nav a[href="#/summary"]').get_attribute("aria-current"), "page")
                browser.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
