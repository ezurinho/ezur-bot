"""The shortcut sheet and the run summary copy run under the one-command gate.

`tests/ui/shortcuts.test.js` holds the rules: the sheet lists only keys that
wiring.js handles, a field keeps its own keys, the summary prints the same
numbers as the page and a failed copy says so. This wrapper makes a missing
Node or a failed check red in `verify_all.py`.
"""

from __future__ import annotations

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests" / "ui" / "shortcuts.test.js"


class Shortcuts(unittest.TestCase):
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
