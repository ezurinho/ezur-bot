"""The dashboard scripts keep one responsibility each."""

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "app" / "ui"


class UIModulesTest(unittest.TestCase):
    def test_scripts_load_in_order_and_own_one_job(self) -> None:
        page = (UI / "index.html").read_text(encoding="utf-8")
        order = [
            page.index(f'src="/{name}.js"')
            for name in ("format", "charts", "nextstep", "overview", "app")
        ]
        self.assertEqual(order, sorted(order))
        app = (UI / "app.js").read_text(encoding="utf-8")
        for name in (
            "function equityChart",
            "function viewResumen",
            "function registryAgeDays",
        ):
            self.assertNotIn(name, app)
        self.assertIn("function viewResumen", (UI / "overview.js").read_text())
        self.assertIn("function equityChart", (UI / "charts.js").read_text())
        self.assertIn("const esc", (UI / "format.js").read_text())
        self.assertIn("NextStep.forRegistry", (UI / "overview.js").read_text())


if __name__ == "__main__":
    unittest.main()
