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
