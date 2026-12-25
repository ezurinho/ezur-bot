"""The theme test runs under the one-command gate.

`tests/ui/theme.test.js` holds the rule: dark is the base palette, the light
block is the opt-in, one saved toggle decides, and motion is 160 ms on
transform/opacity with a reduced-motion guard. This wrapper makes a missing
Node or a failed check red in `verify_all.py`.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests" / "ui" / "theme.test.js"


class Theme(unittest.TestCase):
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
