"""The English gate must catch Spanish in the runner and accept English."""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_gate():
    spec = importlib.util.spec_from_file_location(
        "check_english", ROOT / "tools" / "check_english.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EnglishGate(unittest.TestCase):
    def test_spanish_line_fails(self):
        gate = load_gate()
        problems = gate.findings('"notes": "DSR sobre el universo completo"')
        self.assertTrue(problems, "a Spanish line must fail the gate")
        self.assertIn("sobre", problems[0])

    def test_english_line_passes(self):
        gate = load_gate()
        self.assertEqual(
            gate.findings('"notes": "DSR on the full universe"'), [])

    def test_the_selection_cycle_is_clean(self):
        gate = load_gate()
        text = (ROOT / "runner" / "selection_cycle.py").read_text(encoding="utf-8")
        self.assertEqual(gate.findings(text), [])


if __name__ == "__main__":
    unittest.main()


class EnglishGateReachesTheDashboard(unittest.TestCase):
    """The gate scans app/ui/app.js, but its word list skipped the verbs the
    dashboard actually used, so a Spanish line shipped in the code sample."""

    def test_the_verbs_the_dashboard_used_are_caught(self):
        gate = load_gate()
        problems = gate.findings("# 1. valida la spec contra el schema")
        self.assertTrue(problems, "a Spanish instruction must fail the gate")

    def test_the_first_tranche_label_is_caught(self):
        gate = load_gate()
        self.assertTrue(gate.findings("`primeros 60%`"))

    def test_the_dashboard_is_clean(self):
        gate = load_gate()
        text = (ROOT / "app" / "ui" / "app.js").read_text(encoding="utf-8")
        self.assertEqual(gate.findings(text), [])
