"""The project check writes its table as JSON for a CI job to keep."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import verify_all

ROOT = Path(__file__).resolve().parent.parent


class ReportTest(unittest.TestCase):
    def test_the_report_carries_every_check(self):
        checks = [verify_all.Check("syntax"), verify_all.Check("tests")]
        checks[0].detail = "19 py · 3 js"
        checks[1].fail("test_runner.py: 1 failed")
        payload = verify_all.report_payload(checks, moment=0.0)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["checked_at"], "1970-01-01T00:00:00Z")
        self.assertEqual(payload["checks"][0]["detail"], "19 py · 3 js")
        self.assertFalse(payload["checks"][1]["ok"])

    def test_a_skip_does_not_turn_the_report_red(self):
        check = verify_all.Check("lint").skip("ruff is not installed")
        payload = verify_all.report_payload([check])
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["checks"][0]["skipped"])

    def test_the_report_is_written_as_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "check" / "report.json"
            written = verify_all.write_report(path, [verify_all.Check("syntax")], quick=True)
            data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(written, path)
        self.assertTrue(data["ok"])
        self.assertTrue(data["quick"], "a saved report says it skipped the re-runs")
        self.assertEqual(data["checks"][0]["name"], "syntax")

    def test_a_full_report_is_not_marked_quick(self):
        payload = verify_all.report_payload([verify_all.Check("syntax")])
        self.assertFalse(payload["quick"])

    def test_the_gate_runs_every_runner_test(self):
        # A test file that is not in the list never runs in the gate.
        found = {path.name for path in (ROOT / "runner").glob("test_*.py")}
        self.assertEqual(found, set(verify_all.RUNNER_TESTS))


if __name__ == "__main__":
    unittest.main()
