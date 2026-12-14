"""A universe run that stopped continues from its checkpoint.

The expensive part is `run_symbol` (metrics plus a 4000-rep bootstrap). A run
across four symbols can take minutes, so a stopped run must not repeat the
symbols it already finished.

Python only, no pytest: `python runner/test_universe_resume.py`.
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "runner"))

import run_universe  # noqa: E402

SYMBOLS = ("AAAUSDT", "BBBUSDT")


def _bars() -> pd.DataFrame:
    stamps = pd.date_range("2026-01-01", periods=40, freq="D", tz="UTC")
    return pd.DataFrame({"ts": stamps, "close": 100.0 + np.arange(40)})


def _trades(symbol: str) -> pd.DataFrame:
    stamps = pd.date_range("2026-01-01", periods=30, freq="D", tz="UTC")
    return pd.DataFrame({
        "symbol": symbol,
        "exit_ts": stamps + pd.Timedelta(hours=1),
        "entry_ts": stamps,
        "r_gross": np.full(30, 0.01),
        "r_net": np.full(30, 0.005),
        "r_stress": np.full(30, 0.004),
        "fee_r": np.full(30, 0.001),
        "fund_r": np.zeros(30),
    })


class UniverseResumeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.spec = self.dir / "spec.json"
        self.spec.write_text(json.dumps(
            {"id": "TEST-U", "version": "0.1", "label": "test"}), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _load(self, symbol: str):
        info = {"symbol": symbol, "sha256": "sha-" + symbol}
        return _bars(), None, info

    @staticmethod
    def _run_symbol(_spec, symbol, _df5, _fund):
        return _trades(symbol), {
            "symbol": symbol, "n": 30, "pf_net": 1.2, "pf_stress": 1.0,
            "sharpe": 0.8, "t_stat": 1.0, "mdd": -0.1, "exp_net_r": 0.005,
            "win": 1.0,
        }

    def _run(self, out: Path, *, failing: str | None = None, fresh: bool = False):
        calls: list[str] = []

        def run_symbol(spec, symbol, df5, fund):
            calls.append(symbol)
            if failing == symbol:
                raise RuntimeError("stopped on purpose")
            return self._run_symbol(spec, symbol, df5, fund)

        argv = ["run_universe.py", "--spec", str(self.spec),
                "--symbols", *SYMBOLS, "--out", str(out), "--quiet"]
        if fresh:
            argv.append("--fresh")
        with mock.patch.object(run_universe, "load_symbol", side_effect=self._load), \
                mock.patch.object(run_universe, "run_symbol", side_effect=run_symbol), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
            code = run_universe.main()
        return code, calls

    def _payload(self, out: Path) -> dict:
        path = out / "TEST-U-v0.1-universe.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("generated_at")
        return data

    def test_a_stopped_run_skips_the_finished_symbol_on_retry(self) -> None:
        one = self.dir / "one"
        self.assertEqual(self._run(one), (0, list(SYMBOLS)))
        self.assertFalse(run_universe.checkpoint_path(one, {"id": "TEST-U"}).exists())

        stopped = self.dir / "stopped"
        with self.assertRaises(RuntimeError):
            self._run(stopped, failing="BBBUSDT")
        checkpoint = run_universe.checkpoint_path(stopped, {"id": "TEST-U"})
        self.assertTrue(checkpoint.exists())

        code, calls = self._run(stopped)
        self.assertEqual(code, 0)
        self.assertEqual(calls, ["BBBUSDT"])
        first = self._payload(one)
        self.assertEqual(first.pop("resumed_from_checkpoint"), [])
        retry = self._payload(stopped)
        self.assertEqual(retry.pop("resumed_from_checkpoint"), ["AAAUSDT"])
        self.assertEqual(retry, first)
        self.assertFalse(checkpoint.exists())

    def test_fresh_ignores_the_checkpoint(self) -> None:
        out = self.dir / "fresh"
        with self.assertRaises(RuntimeError):
            self._run(out, failing="BBBUSDT")
        _code, calls = self._run(out, fresh=True)
        self.assertEqual(calls, list(SYMBOLS))

    def test_one_symbol_does_not_crash_the_summary(self) -> None:
        out = self.dir / "single"
        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", "AAAUSDT",
                "--out", str(out), "--quiet"]
        with mock.patch.object(run_universe, "load_symbol", side_effect=self._load), \
                mock.patch.object(run_universe, "run_symbol", side_effect=self._run_symbol), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(run_universe.main(), 0)
        correlation = self._payload(out)["correlation"]
        self.assertIsNone(correlation["mean_rho"])
        self.assertEqual(correlation["effective_multiplier"], 1.0)
        self.assertEqual(self._payload(out)["resumed_from_checkpoint"], [])

    def test_a_flat_book_writes_valid_json(self) -> None:
        # Constant returns leave every correlation undefined; NaN in the file
        # is not JSON and a strict reader rejects it.
        out = self.dir / "flat"
        self._run(out)
        text = (out / "TEST-U-v0.1-universe.json").read_text(encoding="utf-8")
        self.assertNotIn("NaN", text)
        self.assertNotIn("Infinity", text)
        json.loads(text, parse_constant=lambda value: self.fail(f"invalid JSON: {value}"))

    def test_a_repeated_symbol_is_run_once(self) -> None:
        out = self.dir / "duplicates"
        calls: list[str] = []

        def run_symbol(spec, symbol, df5, fund):
            calls.append(symbol)
            return self._run_symbol(spec, symbol, df5, fund)

        argv = ["run_universe.py", "--spec", str(self.spec),
                "--symbols", "AAAUSDT", "AAAUSDT", "--out", str(out), "--quiet"]
        with mock.patch.object(run_universe, "load_symbol", side_effect=self._load), \
                mock.patch.object(run_universe, "run_symbol", side_effect=run_symbol), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_universe.main(), 0)

        payload = self._payload(out)
        self.assertEqual(calls, ["AAAUSDT"])
        self.assertEqual(payload["aggregate"]["n"], 30)
        self.assertEqual(payload["aggregate"]["assets_traded"], 1)
        self.assertEqual(payload["aggregate"]["symbols"], ["AAAUSDT"])
        self.assertEqual(len(payload["universe"]), 1)

    def test_strict_data_refuses_a_duplicated_cache(self) -> None:
        out = self.dir / "strict"

        def load_with_duplicate(symbol: str):
            info = {"symbol": symbol, "sha256": "sha-" + symbol, "duplicates": 2}
            return _bars(), None, info

        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", "AAAUSDT",
                "--out", str(out), "--quiet", "--strict-data"]
        with mock.patch.object(run_universe, "load_symbol", side_effect=load_with_duplicate), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                run_universe.main()

        self.assertIn("duplicated bars", str(raised.exception))
        self.assertFalse((out / "TEST-U-v0.1-universe.json").exists())

    def test_a_checkpoint_entry_without_a_good_summary_is_rerun(self) -> None:
        out = self.dir / "broken"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec),
            list(SYMBOLS),
            {
                # A matching hash is not enough: the summary is missing.
                "AAAUSDT": {"sha256": "sha-AAAUSDT", "trades": [], "row": None},
                # A trade row without timestamps would crash the frame reader.
                "BBBUSDT": {"sha256": "sha-BBBUSDT", "trades": [{"r_net": 0.1}],
                            "row": {"n": 1}},
            },
        )

        code, calls = self._run(out)
        self.assertEqual(code, 0)
        self.assertEqual(calls, list(SYMBOLS))
        payload = self._payload(out)
        self.assertEqual(payload["resumed_from_checkpoint"], [])
        self.assertTrue(all(isinstance(row, dict) and row["n"] == 30
                            for row in payload["by_symbol"]))

    def test_a_saved_trade_with_text_figures_is_rerun(self) -> None:
        # The timestamps were present, so the old check reused the entry; the
        # merge then multiplied an object array of text by the risk scale and
        # crashed after announcing the resume.
        sha = "sha-AAAUSDT"
        saved = {
            "sha256": sha,
            "trades": [{"symbol": "AAAUSDT", "exit_ts": "2026-01-01T01:00:00",
                        "entry_ts": "2026-01-01T00:00:00",
                        "r_net": "oops", "r_stress": 0.004}],
            "row": {"symbol": "AAAUSDT", "n": 1, "pf_net": 1.2,
                    "pf_stress": 1.0, "sharpe": 0.8, "t_stat": 1.0,
                    "mdd": -0.1, "exp_net_r": 0.005, "win": 1.0},
        }
        self.assertFalse(run_universe.saved_result(saved, sha, "AAAUSDT"))
        problem = run_universe.saved_problem(saved, sha, "AAAUSDT")
        self.assertIsNotNone(problem)
        self.assertIn("r_net", problem)

    def _saved_trade(self, **trade) -> dict:
        item = {"symbol": "AAAUSDT", "exit_ts": "2026-01-01T01:00:00",
                "entry_ts": "2026-01-01T00:00:00", "r_net": 0.005,
                "r_stress": 0.004}
        item.update(trade)
        return {
            "sha256": "sha-AAAUSDT", "trades": [item],
            "row": {"symbol": "AAAUSDT", "n": 1,
                    **{key: 1.0 for key in run_universe.METRICS}},
        }

    def test_a_saved_trade_without_a_symbol_is_rerun(self) -> None:
        # The merge groups by this column: a row without it crashed with
        # KeyError after the resume had already been announced.
        saved = self._saved_trade()
        del saved["trades"][0]["symbol"]
        self.assertFalse(run_universe.saved_result(saved, "sha-AAAUSDT", "AAAUSDT"))
        self.assertIn("symbol", run_universe.saved_problem(saved, "sha-AAAUSDT", "AAAUSDT"))

    def test_a_saved_trade_naming_another_symbol_is_rerun(self) -> None:
        # The summary said AAA and the trade was merged into CCC without a word.
        saved = self._saved_trade(symbol="CCCUSDT")
        self.assertFalse(run_universe.saved_result(saved, "sha-AAAUSDT", "AAAUSDT"))
        self.assertIn("CCCUSDT", run_universe.saved_problem(saved, "sha-AAAUSDT", "AAAUSDT"))

    def test_a_rejected_entry_names_the_reason_on_stderr(self) -> None:
        out = self.dir / "reason"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec),
            list(SYMBOLS),
            {"AAAUSDT": {"sha256": "sha-AAAUSDT", "trades": [],
                         "row": {"symbol": "AAAUSDT", "n": 3}}},
        )
        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", *SYMBOLS,
                "--out", str(out)]
        err = io.StringIO()
        with mock.patch.object(run_universe, "load_symbol", side_effect=self._load), \
                mock.patch.object(run_universe, "run_symbol",
                                  side_effect=self._run_symbol), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(err):
            self.assertEqual(run_universe.main(), 0)
        self.assertIn("saved result ignored", err.getvalue())
        self.assertIn("3 trades", err.getvalue())

    def test_verify_checkpoint_names_a_bad_entry_without_reading_data(self) -> None:
        out = self.dir / "verify"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        row = {"symbol": "BBBUSDT", "n": 1,
               **{key: 1.0 for key in run_universe.METRICS}}
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec), list(SYMBOLS),
            {
                "AAAUSDT": {"sha256": "sha-AAAUSDT", "trades": [],
                            "row": {"symbol": "AAAUSDT", "n": 0}},
                "BBBUSDT": {"sha256": "sha-BBBUSDT", "row": row, "trades": [
                    {"symbol": "CCCUSDT", "exit_ts": "2026-01-01T01:00:00",
                     "entry_ts": "2026-01-01T00:00:00",
                     "r_net": 0.005, "r_stress": 0.004},
                ]},
            },
        )
        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", *SYMBOLS,
                "--out", str(out), "--verify-checkpoint"]
        text = io.StringIO()
        with mock.patch.object(run_universe, "load_symbol",
                               side_effect=AssertionError("must not read the cache")), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(text), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_universe.main(), 2)
        printed = text.getvalue()
        self.assertIn("ok   AAAUSDT", printed)
        self.assertIn("bad  BBBUSDT: trade 1 names CCCUSDT", printed)
        self.assertIn("1/2 entries can resume", printed)

    def test_verify_checkpoint_passes_a_clean_file(self) -> None:
        out = self.dir / "clean"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec), list(SYMBOLS),
            {sym: {"sha256": "sha-" + sym, "trades": [],
                   "row": {"symbol": sym, "n": 0}} for sym in SYMBOLS},
        )
        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", *SYMBOLS,
                "--out", str(out), "--verify-checkpoint"]
        text = io.StringIO()
        with mock.patch.object(run_universe, "load_symbol",
                               side_effect=AssertionError("must not read the cache")), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(text), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_universe.main(), 0)
        self.assertIn("2/2 entries can resume", text.getvalue())

    def test_verify_checkpoint_reports_a_non_object_entry(self) -> None:
        out = self.dir / "text-entry"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec), list(SYMBOLS),
            {"AAAUSDT": "oops",
             "BBBUSDT": {"sha256": "sha-BBBUSDT", "trades": [],
                         "row": {"symbol": "BBBUSDT", "n": 0}}},
        )
        argv = ["run_universe.py", "--spec", str(self.spec), "--symbols", *SYMBOLS,
                "--out", str(out), "--verify-checkpoint"]
        text = io.StringIO()
        with mock.patch.object(run_universe, "load_symbol",
                               side_effect=AssertionError("must not read the cache")), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(text), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(run_universe.main(), 2)
        printed = text.getvalue()
        self.assertIn("bad  AAAUSDT: the entry is not an object", printed)
        self.assertIn("ok   BBBUSDT", printed)
        self.assertIn("1/2 entries can resume", printed)

    def test_a_checkpoint_with_an_infinite_metric_stays_strict_json(self) -> None:
        path = self.dir / "strict.json"
        run_universe.save_checkpoint(
            path, "hash", [], {"A": {"sha256": "sha", "row": {"pf_net": float("inf")}}}
        )

        def reject(value):
            raise AssertionError(f"non-strict JSON constant: {value}")

        payload = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject)
        self.assertIsNone(payload["done"]["A"]["row"]["pf_net"])

    def test_a_checkpoint_summary_with_the_wrong_count_is_rerun(self) -> None:
        out = self.dir / "count"
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        run_universe.save_checkpoint(
            run_universe.checkpoint_path(out, spec),
            run_universe.rs.canonical_hash(spec),
            list(SYMBOLS),
            {
                "AAAUSDT": {
                    "sha256": "sha-AAAUSDT",
                    "trades": [{"exit_ts": "2026-01-01T01:00:00",
                                "entry_ts": "2026-01-01T00:00:00"}],
                    "row": {"n": 999},
                },
            },
        )

        code, calls = self._run(out)
        self.assertEqual(code, 0)
        self.assertEqual(calls, list(SYMBOLS))
        self.assertTrue(all(row["n"] == 30 for row in self._payload(out)["by_symbol"]))

    def test_a_checkpoint_that_is_not_an_object_is_ignored(self) -> None:
        out = self.dir / "corrupt"
        out.mkdir()
        run_universe.checkpoint_path(out, {"id": "TEST-U"}).write_text("[]", encoding="utf-8")
        code, calls = self._run(out)
        self.assertEqual(code, 0)
        self.assertEqual(calls, list(SYMBOLS))
        self.assertEqual(self._payload(out)["aggregate"]["assets_traded"], 2)

    def test_an_out_path_that_is_a_file_is_a_usage_error(self) -> None:
        out = self.dir / "already-a-file"
        out.write_text("x", encoding="utf-8")
        argv = ["run_universe.py", "--spec", str(self.spec), "--out", str(out)]
        with mock.patch.object(run_universe, "load_symbol",
                               side_effect=AssertionError("must not load a cache")), \
                mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as raised:
                run_universe.main()
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--out must be a directory, not a file:", stderr.getvalue())


class UniverseInput(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_a_missing_spec_is_a_sentence_not_a_traceback(self) -> None:
        argv = ["run_universe.py", "--spec", str(self.dir / "missing.json")]
        with mock.patch.object(sys, "argv", argv):
            with self.assertRaises(SystemExit) as raised:
                run_universe.main()
        self.assertIn("cannot read spec: file not found:", str(raised.exception))

    def test_a_spec_whose_root_is_not_an_object_is_refused(self) -> None:
        bad = self.dir / "bad.json"
        bad.write_text("[1, 2]", encoding="utf-8")
        with self.assertRaises(SystemExit) as raised:
            run_universe.read_spec(bad)
        self.assertIn("root is not an object", str(raised.exception))


def _merged(*rows) -> pd.DataFrame:
    frames = []
    for symbol, values in rows:
        frames.append(pd.DataFrame({"symbol": symbol,
                                    "exit_ts": pd.date_range("2026-01-01", periods=len(values),
                                                             freq="D", tz="UTC"),
                                    "r_net": values}))
    return pd.concat(frames, ignore_index=True)


class ProfitFactorTest(unittest.TestCase):
    def test_a_book_with_no_winner_has_a_zero_factor_not_unknown(self) -> None:
        self.assertEqual(run_universe.profit_factor([-0.5, -0.2]), 0.0)

    def test_an_all_win_book_has_no_finite_factor(self) -> None:
        self.assertIsNone(run_universe.profit_factor([0.1, 0.2]))

    def test_the_rest_of_the_book_has_its_own_factor_beside_the_top(self) -> None:
        merged = _merged(("AAAUSDT", [2.0, -1.0]), ("BBBUSDT", [-0.5, 0.25]))
        self.assertEqual(run_universe.ex_top_pf(merged, "AAAUSDT", 0.5), 0.5)
        self.assertEqual(run_universe.ex_top_pf(merged, "BBBUSDT", 0.5), 2.0)
        self.assertIsNone(run_universe.ex_top_pf(_merged(("AAAUSDT", [1.0])),
                                                "AAAUSDT", 0.5))
        self.assertIsNone(run_universe.ex_top_pf(merged, None, 0.5))


class SymbolContribution(unittest.TestCase):
    """A split book must name the asset that carries it."""

    def test_the_top_symbol_is_named_from_the_scaled_net(self) -> None:
        merged = pd.concat([_trades("AAAUSDT").assign(r_net=0.01),
                            _trades("BBBUSDT").assign(r_net=-0.004)],
                           ignore_index=True)
        rows = [{"symbol": "AAAUSDT"}, {"symbol": "BBBUSDT"}, {"symbol": "CCCUSDT"}]
        top = run_universe.symbol_contributions(merged, rows, scale=0.5)
        self.assertEqual(top, {"symbol": "AAAUSDT", "net_r": 0.15})
        self.assertEqual(rows[1]["net_r"], -0.06)
        # CCCUSDT did not trade: no result, not a measured break-even.
        self.assertIsNone(rows[2]["net_r"])

    def test_a_symbol_with_no_trades_has_no_net_r(self) -> None:
        merged = _trades("AAAUSDT").assign(r_net=0.01)
        rows = [{"symbol": "AAAUSDT"}, {"symbol": "CCCUSDT"}]
        top = run_universe.symbol_contributions(merged, rows, scale=1.0)
        self.assertEqual(rows[1]["net_r"], None)
        self.assertEqual(top, {"symbol": "AAAUSDT", "net_r": 0.3})

    def test_the_untraded_symbols_are_named(self) -> None:
        merged = _trades("AAAUSDT").assign(r_net=0.01)
        self.assertEqual(
            run_universe.untraded_symbols(["AAAUSDT", "BBBUSDT", "CCCUSDT"], merged),
            ["BBBUSDT", "CCCUSDT"],
        )
        self.assertEqual(
            run_universe.untraded_symbols(["AAAUSDT"], pd.DataFrame(columns=["symbol"])),
            ["AAAUSDT"],
        )

    def test_a_book_without_trades_has_no_top_symbol(self) -> None:
        empty = pd.DataFrame(columns=["symbol", "r_net"])
        self.assertIsNone(run_universe.symbol_contributions(
            empty, [{"symbol": "AAAUSDT"}]))

    def test_the_worst_symbol_is_named_when_the_split_book_loses(self) -> None:
        merged = pd.concat([_trades("AAAUSDT").assign(r_net=0.01),
                            _trades("BBBUSDT").assign(r_net=-0.004)],
                           ignore_index=True)
        rows = [{"symbol": "AAAUSDT"}, {"symbol": "BBBUSDT"}]
        run_universe.symbol_contributions(merged, rows, scale=0.5)
        worst = run_universe.worst_contributor(rows)
        self.assertEqual(worst, {"symbol": "BBBUSDT", "net_r": -0.06})

    def test_an_all_positive_book_has_no_worst_symbol(self) -> None:
        self.assertIsNone(run_universe.worst_contributor(
            [{"symbol": "AAAUSDT", "net_r": 0.15}, {"symbol": "CCCUSDT", "net_r": 0.0}]))


class CheckpointRow(unittest.TestCase):
    """A summary with a readable count but a text figure is not reusable."""

    def _entry(self, **row) -> dict:
        base = {"symbol": "AAAUSDT", "n": 0}
        base.update(row)
        return {"sha256": "sha", "trades": [], "row": base}

    def test_a_row_with_text_metrics_is_rerun(self) -> None:
        self.assertTrue(run_universe.saved_result(self._entry(), "sha", "AAAUSDT"))
        # A zero-trade row has no metrics; a traded row must carry numbers, and
        # the print uses `:.3f` on pf_net.
        row = {key: 1.0 for key in run_universe.METRICS}
        row.update(symbol="AAAUSDT", n=2)
        saved = {"sha256": "sha", "trades": [
            {"symbol": "AAAUSDT", "exit_ts": "2026-01-01T01:00:00",
             "entry_ts": "2026-01-01T00:00:00", "r_net": 0.005, "r_stress": 0.004},
            {"symbol": "AAAUSDT", "exit_ts": "2026-01-01T02:00:00",
             "entry_ts": "2026-01-01T01:00:00", "r_net": 0.005, "r_stress": 0.004},
        ], "row": row}
        self.assertTrue(run_universe.saved_result(saved, "sha", "AAAUSDT"))
        row["pf_net"] = "oops"
        self.assertFalse(run_universe.saved_result(saved, "sha", "AAAUSDT"))
        row["pf_net"] = 1.0
        self.assertFalse(run_universe.saved_result(saved, "sha", "BBBUSDT"))


if __name__ == "__main__":
    unittest.main()
