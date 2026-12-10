"""A saved checkpoint belongs to the code that produced it, not only to the data.

The checkpoint exists so a long registry check can continue after a stop. It
must not continue after the engine changes: the finished cases would describe
old code and the report would certify a run that the current engine never
reproduced. This test stops a run, changes the engine fingerprint, and checks
that every case runs again.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys

RUNNER = Path(__file__).resolve().parent
sys.path.insert(0, str(RUNNER))

import verify_registry  # noqa: E402


class EngineFingerprintTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "registry.db"
        self.ids = [f"BTC-TREND-5M-{n}" for n in range(4)]
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE runs (id TEXT, strategy_id TEXT, params TEXT, "
                    "costs TEXT, metrics TEXT, verdict TEXT)")
        con.execute("CREATE TABLE events (run_id TEXT, type TEXT, message TEXT)")
        for run_id in self.ids:
            con.execute("INSERT INTO runs VALUES (?,?,?,?,?,?)", (
                run_id, "BTC-TREND-5M",
                json.dumps({"bar": "5m", "atr_k": 1.5, "tp_r": 2.0, "max_hold": 288}),
                json.dumps({}), json.dumps({"n": 3, "pf_net": 1.0}), "ok"))
        con.commit()
        con.close()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def args(self, checkpoint: Path) -> argparse.Namespace:
        return argparse.Namespace(db=self.db, id=None, json=None, record=None,
                                  fresh=False, checkpoint=checkpoint)

    @contextlib.contextmanager
    def patched(self, calls: list[str], stop_after: int | None = None):
        real_spec = verify_registry.spec_from_run

        def spec(row: dict) -> dict:
            calls.append(row["id"])
            return real_spec(row)

        def measure(spec: dict, df5, fund) -> dict:
            if stop_after is not None and len(calls) >= stop_after:
                raise KeyboardInterrupt
            return {"n": 3, "pf_net": 1.0,
                    "benchmark": {"alpha_annual": None, "ci95": [None, None],
                                  "verdict": "sin_oos"}}

        with mock.patch.object(verify_registry, "spec_from_run", side_effect=spec), \
                mock.patch.object(verify_registry, "measure", side_effect=measure), \
                mock.patch.object(verify_registry.rn, "load_data",
                                  return_value=(None, {"bars": 12, "sha256": "ab" * 32})), \
                mock.patch.object(verify_registry.fs, "load_funding", return_value=[]):
            yield

    def test_a_changed_engine_invalidates_the_checkpoint(self) -> None:
        checkpoint = self.dir / "checkpoint.json"
        calls: list[str] = []
        with mock.patch.object(verify_registry, "engine_fingerprint",
                               return_value="a" * 64), \
                self.patched(calls, stop_after=2), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify_registry.run(self.args(checkpoint)), 130)
        self.assertEqual([row["id"] for row in
                          json.loads(checkpoint.read_text())["rows"]], self.ids[:1])

        calls = []
        out = io.StringIO()
        with mock.patch.object(verify_registry, "engine_fingerprint",
                               return_value="b" * 64), \
                self.patched(calls), contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(checkpoint))
        self.assertEqual(code, 0)
        self.assertEqual(calls, self.ids)  # the engine changed: no case is reused
        self.assertIn("registry: fresh run", out.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
