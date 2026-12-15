"""The dashboard scripts keep one responsibility each.

The page loads a fixed order. Every module owns its functions, the router stays
thin, and a function declared twice fails here before it fails in a browser.
"""

from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent.parent
UI = ROOT / "app" / "ui"

# One module, one job. The router keeps the page map, the route and the boot.
OWNERS = {
    "state.js": [
        "visibleWfFolds", "strategyOf", "cycleOf", "runsOf", "bestRun",
        "counts", "verdictOfStrategy", "verdictSummary",
    ],
    "labels.js": [
        "vtag", "fileTag", "pill", "gateFormat", "gateRow", "gatesBlock",
        "failPhrase",
    ],
    "views-registry.js": [
        "viewEstrategias", "viewEstrategia", "viewCorridas", "viewCorrida",
    ],
    "views-compare.js": ["viewComparar"],
    "views-audit.js": ["viewLog", "viewProyecto"],
    "views-runner.js": ["universeCard", "viewRunner"],
    "runner-card.js": [
        "runGateValue", "runGateLimit", "runGateChip", "splitRows",
        "runnerCard", "regimeBlock",
    ],
    "runner-cycle.js": ["crossCheck", "cycleCard"],
    "runner-verify.js": ["verifyCard", "sensCard"],
    "modal.js": [
        "modal", "escClose", "closeModal", "newRunModal", "noteModal",
        "shortcutsModal",
    ],
    "setup-panel.js": [
        "updateHidden", "renderUpdate", "loadUpdate", "copyText",
        "copyUpdateCommand", "doctorModal", "runSummaryText", "copyRunSummary",
    ],
    "theme.js": ["applyTheme", "toggleTheme", "initTheme"],
    "wiring.js": ["refresh", "downloadWalkforwardCsv"],
    "app.js": ["banner", "renderFoot", "renderContext", "route", "errorState"],
}

# Scripts that predate the split. They keep their own job and their own tests.
LEGACY = (
    "format", "charts", "nextstep", "overview", "picks", "risk", "underwater",
    "months", "sparkline", "doctor", "update", "coverage", "paper",
    "walkforward",
)

MAX_LINES = 220


def declared_in(page: str) -> list[str]:
    return re.findall(r'<script src="/([^"]+\.js)"></script>', page)


class UIModulesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.page = (UI / "index.html").read_text(encoding="utf-8")
        self.scripts = declared_in(self.page)
        self.sources = {
            name: (UI / name).read_text(encoding="utf-8") for name in self.scripts
        }

    def test_every_script_is_listed_once_and_exists(self) -> None:
        self.assertEqual(len(self.scripts), len(set(self.scripts)))
        for name in self.scripts:
            self.assertTrue((UI / name).is_file(), name)

    def test_the_page_loads_the_split_map_in_order(self) -> None:
        self.assertEqual(self.scripts[-1], "app.js")
        expected = set(OWNERS) | {f"{name}.js" for name in LEGACY}
        self.assertEqual(set(self.scripts), expected)
        self.assertEqual(len(self.scripts), len(OWNERS) + len(LEGACY))

    def test_a_module_loads_before_the_code_that_calls_it(self) -> None:
        order = {name: index for index, name in enumerate(self.scripts)}
        self.assertLess(order["state.js"], order["overview.js"])
        self.assertLess(order["labels.js"], order["overview.js"])
        self.assertLess(order["modal.js"], order["setup-panel.js"])
        self.assertLess(order["theme.js"], order["app.js"])
        self.assertLess(order["wiring.js"], order["app.js"])

    def test_each_module_owns_its_functions(self) -> None:
        for module, names in OWNERS.items():
            source = self.sources[module]
            for name in names:
                self.assertIn(f"function {name}(", source, f"{module} lost {name}")
                others = [
                    other for other, text in self.sources.items()
                    if other != module and f"function {name}(" in text
                ]
                self.assertEqual(others, [], f"{name} is also declared in {others}")

    def test_the_router_keeps_no_view(self) -> None:
        app = self.sources["app.js"]
        for module, names in OWNERS.items():
            if module == "app.js":
                continue
            for name in names:
                self.assertNotIn(f"function {name}(", app, name)
        self.assertNotIn("function view", app)
        self.assertIn("function route(", app)
        self.assertIn("(async function boot()", app)
        self.assertIn('window.addEventListener("hashchange", route)', app)

    def test_modules_stay_small(self) -> None:
        for module in OWNERS:
            lines = len(self.sources[module].splitlines())
            self.assertLessEqual(lines, MAX_LINES, f"{module} has {lines} lines")

    def test_every_hash_target_has_a_page(self) -> None:
        # A link to a page the map does not know falls back to Summary. The
        # note action did that: it wrote #/log and opened Summary instead of
        # Events, and no test saw it because the view still rendered.
        pages = set(re.findall(r"^  (\w+): \[", self.sources["state.js"], re.M))
        self.assertIn("events", pages)
        for module in ("modal.js", "wiring.js", "app.js"):
            for target in re.findall(r"[\"'`]#/(\w+)", self.sources[module]):
                self.assertIn(target, pages, f"{module} links to #{target}")

    def test_the_language_gate_reads_every_module(self) -> None:
        # app.js no longer holds the dashboard copy, so a gate that reads only
        # app.js checks nothing. It must read every module.
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "check_english", ROOT / "tools" / "check_english.py"
        )
        gate = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        missing = [
            name for name in self.scripts if f"app/ui/{name}" not in gate.FILES
        ]
        self.assertEqual(missing, [])
        self.assertEqual(
            gate.findings('var PAGE = "https://github.com/ezurinho/motor-ia-estrategias-btc";'),
            [],
            "a repository URL is not Spanish copy",
        )

    def test_the_setup_check_reports_the_split(self) -> None:
        self.assertIn('"UI split"', (UI / "doctor.js").read_text(encoding="utf-8"))
        self.assertIn(
            "script[src$='.js']",
            self.sources["setup-panel.js"],
        )


if __name__ == "__main__":
    unittest.main()
