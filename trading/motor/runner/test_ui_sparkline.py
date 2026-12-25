"""The sparkline test runs under the one-command gate.

`tests/ui/sparkline.test.js` holds the behaviour: a shared scale, no line for a
missing curve, an accessible name, and a real-size budget. This wrapper makes a
missing Node or a failed check red in `verify_all.py`.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests" / "ui" / "sparkline.test.js"


class Sparkline(unittest.TestCase):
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
