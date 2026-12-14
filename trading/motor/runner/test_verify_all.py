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

    def test_the_report_carries_seconds(self):
        check = verify_all.Check("syntax")
        check.seconds = 1.23456
        payload = verify_all.report_payload([check], moment=0.0)
        self.assertEqual(payload["checks"][0]["seconds"], 1.235)
        self.assertIsNone(verify_all.report_payload([verify_all.Check("lint")])["checks"][0]["seconds"])

    def _gate_check(self, payload, name="gates"):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "x.json").write_text(json.dumps(payload), encoding="utf-8")
            old = verify_all.OUT_DIR
            verify_all.OUT_DIR = out
            try:
                return verify_all.check_gates(verify_all.Check(name))
            finally:
                verify_all.OUT_DIR = old

    def test_a_missing_gate_fails_the_gate_check(self):
        gates = {name: {"pass": True} for name in verify_all.GATE_NAMES}
        gates.pop("dsr")
        check = self._gate_check({"gates": gates})
        self.assertFalse(check.ok)
        self.assertIn("missing dsr", check.detail)

    def test_an_artifact_without_a_gate_table_fails(self):
        check = self._gate_check([])
        self.assertFalse(check.ok)
        self.assertIn("not an object", check.detail)

    def test_an_object_without_gates_fails(self):
        check = self._gate_check({"data": {}})
        self.assertFalse(check.ok)
        self.assertIn("no gate table", check.detail)

    def test_a_gate_that_is_not_an_object_fails_the_gate_check(self):
        gates = {name: {"pass": True} for name in verify_all.GATE_NAMES}
        gates["pbo"] = True
        check = self._gate_check({"gates": gates})
        self.assertFalse(check.ok)
        self.assertIn("pbo is not an object", check.detail)

    def test_a_gate_verdict_must_be_a_boolean(self):
        # `pass: 1` is truthy and used to count as an evaluated gate.
        gates = {name: {"pass": True} for name in verify_all.GATE_NAMES}
        gates["dsr"] = {"pass": 1}
        check = self._gate_check({"gates": gates})
        self.assertFalse(check.ok)
        self.assertIn("dsr pass is int, not a boolean", check.detail)

    def test_a_non_finite_gate_value_fails_the_gate_check(self):
        gates = {name: {"pass": True, "value": 1.0} for name in verify_all.GATE_NAMES}
        gates["mdd_budget"] = {"pass": True, "value": float("nan")}
        check = self._gate_check({"gates": gates})
        self.assertFalse(check.ok)
        self.assertIn("mdd_budget value is not finite", check.detail)

    def test_the_gate_detail_counts_the_passing_verdicts(self):
        gates = {name: {"pass": name == "dsr"} for name in verify_all.GATE_NAMES}
        check = self._gate_check({"gates": gates})
        self.assertTrue(check.ok, check.detail)
        self.assertIn("12 gates evaluated · 1 pass", check.detail)

    def test_a_corrupt_cycle_fails_instead_of_raising(self):
        with tempfile.TemporaryDirectory() as folder:
            cycle = Path(folder) / "cycle.json"
            cycle.write_text("{bad", encoding="utf-8")
            old = verify_all.CANONICAL_CYCLE
            verify_all.CANONICAL_CYCLE = cycle
            try:
                check = verify_all.check_cycle(verify_all.Check("cycle"))
            finally:
                verify_all.CANONICAL_CYCLE = old
        self.assertFalse(check.ok)
        self.assertIn("cannot read", check.detail)

    def test_a_cycle_without_a_numeric_pbo_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as folder:
            cycle = Path(folder) / "cycle.json"
            cycle.write_text(json.dumps({"inputs": {"data_hash": "abc"}}), encoding="utf-8")
            out = Path(folder) / "out"
            out.mkdir()
            old_cycle, old_out = verify_all.CANONICAL_CYCLE, verify_all.OUT_DIR
            verify_all.CANONICAL_CYCLE, verify_all.OUT_DIR = cycle, out
            try:
                check = verify_all.check_cycle(verify_all.Check("cycle"))
            finally:
                verify_all.CANONICAL_CYCLE, verify_all.OUT_DIR = old_cycle, old_out
        self.assertFalse(check.ok)
        self.assertIn("numeric pbo", check.detail)

    def test_the_gate_runs_every_runner_test(self):
        # A test file that is not in the list never runs in the gate.
        found = {path.name for path in (ROOT / "runner").glob("test_*.py")}
        self.assertEqual(found, set(verify_all.RUNNER_TESTS))


if __name__ == "__main__":
    unittest.main()
