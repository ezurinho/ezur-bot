"""Tests for the registry comparison and its checkpoint.

`runner/verify_registry.py` rebuilds every registered run and compares its
numbers with the re-run. The comparison must fail when a metric exists on one
side only: a lost metric is a check that did not run, not a pass.

A full check takes longer than ten minutes on a small laptop, so a stopped run
must continue from the next case. The resume test stops a fake run after two
cases, runs it again, and compares the report with a one-shot run.

Python only, no pytest: `python runner/test_verify_registry.py`.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

import verify_registry  # noqa: E402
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

    def test_a_nan_metric_fails_instead_of_passing(self) -> None:
        # NaN compares false with every number, so the old rule certified it.
        diffs = compare({"n": 5, "pf_net": float("nan")}, {"n": 5, "pf_net": 1.2})
        self.assertEqual(len(diffs), 1)
        self.assertIn("not a finite number", diffs[0])

    def test_a_text_metric_fails_instead_of_raising(self) -> None:
        diffs = compare({"n": 5, "mdd": "high"}, {"n": 5, "mdd": 0.3})
        self.assertEqual(len(diffs), 1)
        self.assertIn("not a finite number", diffs[0])

    def test_a_boolean_metric_fails_instead_of_reading_as_one(self) -> None:
        # float(True) is 1.0, so a yes/no cell could pretend to be a metric.
        diffs = compare({"n": 5, "pf_net": True}, {"n": 5, "pf_net": 1.0})
        self.assertEqual(len(diffs), 1)
        self.assertIn("not a finite number", diffs[0])

    def test_an_infinite_engine_metric_fails(self) -> None:
        diffs = compare({"n": 5, "t_stat": 1.2}, {"n": 5, "t_stat": float("inf")})
        self.assertEqual(len(diffs), 1)
        self.assertIn("not a finite number", diffs[0])

    def test_a_metric_outside_the_tolerance_fails(self) -> None:
        diffs = compare({"n": 5, "pf_net": 1.2}, {"n": 5, "pf_net": 1.9})
        self.assertEqual(len(diffs), 1)
        self.assertIn("pf_net 1.2", diffs[0])

    def test_a_different_trade_count_stops_the_comparison(self) -> None:
        diffs = compare({"n": 5, "pf_net": 1.2}, {"n": 4, "pf_net": 1.2})
        self.assertEqual(diffs, ["n 5 → 4"])


class ResumeTest(unittest.TestCase):
    """A stopped run continues; it does not check the same case twice."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "registry.db"
        self.ids = [f"BTC-TREND-5M-{n}" for n in range(5)]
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

    def args(self, *, checkpoint: Path, json_path: Path | None = None,
             fresh: bool = False) -> argparse.Namespace:
        return argparse.Namespace(db=self.db, id=None, json=json_path, record=None,
                                  fresh=fresh, checkpoint=checkpoint)

    @contextlib.contextmanager
    def patched(self, calls: list[str], stop_after: int | None = None):
        """Fake the engine, stop like a timeout, and record which run ids ran."""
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

    def test_a_stopped_run_resumes_and_matches_a_one_shot_run(self) -> None:
        one_shot_json = self.dir / "one-shot.json"
        calls: list[str] = []
        with self.patched(calls), contextlib.redirect_stdout(io.StringIO()):
            code = verify_registry.run(self.args(
                checkpoint=self.dir / "once.json", json_path=one_shot_json, fresh=True))
        self.assertEqual(code, 0)
        self.assertEqual(calls, self.ids)

        checkpoint = self.dir / "checkpoint.json"
        calls = []
        out = io.StringIO()
        with self.patched(calls, stop_after=3), contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(checkpoint=checkpoint))
        self.assertEqual(code, 130)
        self.assertIn("registry: fresh run", out.getvalue())
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
        self.assertEqual([row["id"] for row in state["rows"]], self.ids[:2])

        resumed_json = self.dir / "resumed.json"
        calls = []
        out = io.StringIO()
        with self.patched(calls), contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(checkpoint=checkpoint,
                                                 json_path=resumed_json))
        self.assertEqual(code, 0)
        self.assertEqual(calls, self.ids[2:])  # the two finished cases did not run again
        self.assertIn("registry: resumed at case 3 of 5", out.getvalue())
        self.assertFalse(checkpoint.exists())  # a completed run starts clean
        self.assertEqual(json.loads(resumed_json.read_text(encoding="utf-8")),
                         json.loads(one_shot_json.read_text(encoding="utf-8")))

    def test_a_corrupt_metric_cell_fails_the_run_without_a_traceback(self) -> None:
        con = sqlite3.connect(self.db)
        con.execute("UPDATE runs SET metrics = ? WHERE id = ?", ("{oops", self.ids[2]))
        con.commit()
        con.close()
        calls: list[str] = []
        out = io.StringIO()
        path = self.dir / "corrupt.json"
        with self.patched(calls), contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(
                checkpoint=self.dir / "corrupt-ck.json", json_path=path, fresh=True))

        self.assertEqual(code, 1)
        self.assertNotIn(self.ids[2], calls)
        self.assertIn("not JSON", out.getvalue())
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["failures"], 1)
        self.assertIn(self.ids[2], payload["defective"])
        self.assertIsNone(payload["filter"])

    def test_the_checkpoint_key_does_not_depend_on_case_order(self) -> None:
        left = verify_registry.checkpoint_key(
            db_sha="db", data_sha="data", filt=None, ids=["BTC-B", "BTC-A"])
        right = verify_registry.checkpoint_key(
            db_sha="db", data_sha="data", filt=None, ids=["BTC-A", "BTC-B"])
        self.assertEqual(left, right)
        self.assertEqual(left["ids"], ["BTC-A", "BTC-B"])

    def test_two_fresh_runs_write_the_same_report_bytes(self) -> None:
        first = self.dir / "first.json"
        second = self.dir / "second.json"
        for path, name in ((first, "ck-a.json"), (second, "ck-b.json")):
            calls: list[str] = []
            with self.patched(calls), contextlib.redirect_stdout(io.StringIO()):
                code = verify_registry.run(self.args(
                    checkpoint=self.dir / name, json_path=path, fresh=True))
            self.assertEqual(code, 0)
        self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_the_report_names_the_engine_and_tolerances(self) -> None:
        out = self.dir / "meta.json"
        calls: list[str] = []
        with self.patched(calls), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify_registry.run(self.args(
                checkpoint=self.dir / "meta-ck.json", json_path=out, fresh=True)), 0)
        payload = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(payload["engine_sha256"], verify_registry.engine_fingerprint())
        self.assertEqual(set(payload["tolerances"]), set(verify_registry.TOL))

    def test_a_reordered_case_list_resumes_and_matches_one_shot(self) -> None:
        one_shot_json = self.dir / "ordered.json"
        calls: list[str] = []
        with self.patched(calls), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify_registry.run(self.args(
                checkpoint=self.dir / "ordered-ck.json", json_path=one_shot_json,
                fresh=True)), 0)

        checkpoint = self.dir / "reordered-ck.json"
        # The first two cases finish in the registry order.
        calls = []
        with self.patched(calls, stop_after=3), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify_registry.run(self.args(checkpoint=checkpoint)), 130)
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
        self.assertEqual([row["id"] for row in state["rows"]], self.ids[:2])

        # The same five cases arrive in reverse order. The checkpoint still
        # covers them, so only the three unfinished cases run.
        real_load = verify_registry.load_rows

        def reversed_rows(db: Path, filt: str | None) -> list[dict]:
            return list(reversed(real_load(db, filt)))

        calls = []
        out = io.StringIO()
        resumed_json = self.dir / "reordered.json"
        with self.patched(calls), \
                mock.patch.object(verify_registry, "load_rows", side_effect=reversed_rows), \
                contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(checkpoint=checkpoint,
                                                 json_path=resumed_json))
        self.assertEqual(code, 0)
        self.assertEqual(calls, list(reversed(self.ids))[:3])
        self.assertIn("2 already done", out.getvalue())
        self.assertEqual(resumed_json.read_bytes(), one_shot_json.read_bytes())

    def test_an_old_checkpoint_is_ignored_when_the_registry_changes(self) -> None:
        checkpoint = self.dir / "checkpoint.json"
        calls: list[str] = []
        with self.patched(calls, stop_after=2), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify_registry.run(self.args(checkpoint=checkpoint)), 130)

        con = sqlite3.connect(self.db)
        con.execute("UPDATE runs SET verdict = 'review' WHERE id = ?", (self.ids[4],))
        con.commit()
        con.close()

        calls = []
        out = io.StringIO()
        with self.patched(calls), contextlib.redirect_stdout(out):
            code = verify_registry.run(self.args(checkpoint=checkpoint))
        self.assertEqual(code, 0)
        self.assertEqual(calls, self.ids)  # changed input: every case runs again
        self.assertIn("registry: fresh run", out.getvalue())


class CheckpointShapeTest(unittest.TestCase):
    """A checkpoint is untrusted JSON until its shape is checked."""

    def test_a_checkpoint_that_is_not_an_object_starts_clean(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checkpoint.json"
            path.write_text("[]", encoding="utf-8")
            self.assertIsNone(verify_registry.load_checkpoint(path))
            # The old reader called .get on the list and stopped the whole run.
            self.assertFalse(verify_registry.checkpoint_matches([], {"version": 3}))

    def test_rows_that_are_not_case_entries_start_clean(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "checkpoint.json"
            for body in ('{"rows": ["BTC"]}', '{"rows": [{"no_id": 1}]}'):
                path.write_text(body, encoding="utf-8")
                self.assertIsNone(verify_registry.load_checkpoint(path))

    def test_a_number_written_as_a_string_does_not_stop_the_replay(self) -> None:
        row = {
            "id": "BTC-TREND-5M / test",
            "strategy_id": "BTC-TREND-5M",
            "params": {"bar": "5m", "atr_k": "", "tp_r": "3.0", "max_hold": "144"},
            "costs": {"fee_taker_bps": "5", "half_spread_bps": "0.07", "funding": False},
            "metrics": {},
        }
        spec = verify_registry.spec_from_run(row)
        self.assertEqual(spec["params"]["atr_k"], verify_registry.EXECUTED_ATR_K)
        self.assertEqual(spec["params"]["tp_r"], 3.0)
        self.assertEqual(spec["exit"]["time_stop_bars"], 144)
        self.assertEqual(spec["costs"]["fee_taker_bps"], 5.0)
        self.assertEqual(spec["costs"]["half_spread_bps"], 0.07)


if __name__ == "__main__":
    unittest.main(verbosity=2)
