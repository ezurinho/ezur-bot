"""The family picks test runs under the one-command gate.

`tests/ui/family-picks.test.js` holds the behaviour: the family chart must pick
a run with a real net PF, and a run without one must rank last. This wrapper
only runs it, so `verify_all.py` sees a missing node or a failed check.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests" / "ui" / "family-picks.test.js"


class FamilyPicks(unittest.TestCase):
    def test_the_node_test_passes(self):
        self.assertTrue(TEST.is_file(), f"missing {TEST}")
        done = subprocess.run(
            ["node", str(TEST)],
            capture_output=True,
            text=True,
            check=False,
            cwd=ROOT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("pass", done.stdout)


if __name__ == "__main__":
    unittest.main()
