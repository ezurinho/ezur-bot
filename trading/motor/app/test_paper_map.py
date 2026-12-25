"""Paper readiness is computed from saved gates and wired into the page."""
from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class PaperReadinessTest(unittest.TestCase):
    def test_shipped_javascript_suite_passes(self) -> None:
        test = ROOT / "tests" / "ui" / "paper.test.js"
        run = subprocess.run(
            ["node", str(test)], cwd=ROOT, text=True, capture_output=True, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(run.returncode, 0, run.stderr + run.stdout)

    def test_the_card_is_wired_into_the_page_and_server(self) -> None:
        index = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        panel = (ROOT / "app" / "ui" / "setup-panel.js").read_text(encoding="utf-8")
        view = (ROOT / "app" / "ui" / "overview.js").read_text(encoding="utf-8")
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        verify = (ROOT / "runner" / "verify_all.py").read_text(encoding="utf-8")
        doctor = (ROOT / "app" / "ui" / "doctor.js").read_text(encoding="utf-8")
        self.assertIn('src="/paper.js"', index)
        self.assertIn("Paper.chart(d.runs", view)
        self.assertIn("data-paper-card", view)
        self.assertIn("Paper.strategyChart(d.runs", view)
        self.assertIn("data-paper-strategy-card", view)
        self.assertIn("Paper.nearestChart(d.runs", view)
        self.assertIn("data-nearest-card", view)
        self.assertIn('"Strategy readiness"', doctor)
        self.assertIn('"One gate away"', doctor)
        self.assertIn('paperOnly: true', panel)
        self.assertIn("UI_ASSETS.get(path)", server)
        self.assertIn('"paper.js"', verify)
        self.assertIn("Paper only", doctor)


if __name__ == "__main__":
    unittest.main()
