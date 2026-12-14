"""The artifact writer: one complete file, or the old one, never half.

Python only, no pytest: `python runner/test_jsonio.py`.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))

from jsonio import write_json  # noqa: E402


class AtomicJsonTest(unittest.TestCase):
    def test_it_writes_the_payload_and_leaves_no_temporary(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nested" / "result.json"
            written = write_json(path, {"pf": 1.5, "n": 3}, indent=1)
            self.assertEqual(written, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             {"pf": 1.5, "n": 3})
            leftovers = [name for name in path.parent.iterdir()
                         if name.name.endswith(".tmp")]
            self.assertEqual(leftovers, [])

    def test_a_payload_that_cannot_serialize_keeps_the_old_file(self):
        # A numpy scalar or a set may reach this by mistake. The old result is
        # the last complete run and must survive the failed attempt.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            path.write_text('{"old": true}', encoding="utf-8")
            with self.assertRaises(TypeError):
                write_json(path, {"bad": {1, 2, 3}})
            self.assertEqual(path.read_text(encoding="utf-8"), '{"old": true}')
            leftovers = [name for name in path.parent.iterdir()
                         if name.name.endswith(".tmp")]
            self.assertEqual(leftovers, [])

    def test_a_default_converts_the_last_numpy_scalar(self):
        class Scalar:
            def item(self):
                return 2.5

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            write_json(path, {"value": Scalar()}, default=lambda value: value.item())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["value"], 2.5)


if __name__ == "__main__":
    unittest.main()
