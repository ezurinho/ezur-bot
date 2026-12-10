"""Tests for the registry comparison.

`runner/verify_registry.py` rebuilds every registered run and compares its
numbers with the re-run. The comparison must fail when a metric exists on one
side only: a lost metric is a check that did not run, not a pass.

Python only, no pytest: `python runner/test_verify_registry.py`.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

from verify_registry import compare  # noqa: E402


class CompareTest(unittest.TestCase):
    def test_a_lost_engine_metric_fails(self) -> None:
        # The registry says pf_net is 1.2. The re-run returned None, so the
        # comparison never happened. That used to come back as a clean pass.
        diffs = compare(
            {"n": 5, "pf_net": 1.2, "mdd": 0.3},
            {"n": 5, "pf_net": None, "mdd": 0.3},
        )
        self.assertEqual(len(diffs), 1)
        self.assertIn("pf_net missing on one side", diffs[0])

    def test_a_metric_missing_from_the_registry_fails(self) -> None:
        diffs = compare({"n": 5, "mdd": 0.3}, {"n": 5, "mdd": 0.3, "pf_net": 1.2})
        self.assertEqual(len(diffs), 1)
        self.assertIn("registry None", diffs[0])

    def test_a_metric_absent_from_both_sides_passes(self) -> None:
        # A run may predate a metric. Nothing to compare, nothing to claim.
        self.assertEqual(compare({"n": 5, "pf_net": None}, {"n": 5, "pf_net": None}), [])

    def test_a_metric_inside_the_tolerance_passes(self) -> None:
        self.assertEqual(compare({"n": 5, "pf_net": 1.2}, {"n": 5, "pf_net": 1.2005}), [])

    def test_a_metric_outside_the_tolerance_fails(self) -> None:
        diffs = compare({"n": 5, "pf_net": 1.2}, {"n": 5, "pf_net": 1.9})
        self.assertEqual(len(diffs), 1)
        self.assertIn("pf_net 1.2", diffs[0])

    def test_a_different_trade_count_stops_the_comparison(self) -> None:
        diffs = compare({"n": 5, "pf_net": 1.2}, {"n": 4, "pf_net": 1.2})
        self.assertEqual(diffs, ["n 5 → 4"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
