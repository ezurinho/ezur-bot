"""Tests for the result digest and the two-run reproduction command.

No pytest, no network: `python runner/test_reproduce.py`.
"""
from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RUNNER = Path(__file__).resolve().parent
ROOT = RUNNER.parent
if str(RUNNER) not in sys.path:
    sys.path.insert(0, str(RUNNER))

import reproduce  # noqa: E402
import run_strategy as rs  # noqa: E402


def base_result() -> dict:
    return {
        "spec_id": "BTC-MOM-5M", "engine": "4.0.0",
        "generated_at": "2026-01-01T00:00:00Z",
        "synthetic": True,
        "artifacts": {
            "spec_hash": "sha256:" + "1" * 64,
            "data_hash": "sha256:" + "2" * 64,
            "code_sha": "sha256:" + "3" * 64,
            "env": "python 3.14 / pandas 3.1 / numpy 2.5",
            "spec_path": "runner/specs/btc-mom-5m-ema-12-48.json",
            "seed": 7,
        },
        "metrics": {"all": {"n": 12, "pf_net": 1.25}, "oos": {"n": 4}},
        "stress": {"cost_2x": {"pf": 1.05}, "breakeven_rt_bps": 11.5},
        "gates": {"trades": {"pass": True}},
        "verdict": "REJECTED",
        "equity": [1.0, 1.02, 0.99],
    }


class DigestTest(unittest.TestCase):
    def test_the_same_result_gives_the_same_digest(self) -> None:
        first = rs.result_digest(base_result())
        second = rs.result_digest(base_result())
        self.assertEqual(first, second)
        self.assertRegex(first, r"^sha256:[0-9a-f]{64}$")

    def test_clock_environment_code_and_path_do_not_change_the_digest(self) -> None:
        first = rs.result_digest(base_result())
        moved = base_result()
        moved["generated_at"] = "2030-12-31T23:59:59Z"
        moved["artifacts"]["code_sha"] = "sha256:" + "f" * 64
        moved["artifacts"]["env"] = "python 3.11 / pandas 2.0 / numpy 1.26"
        moved["artifacts"]["spec_path"] = "C:/other/folder/spec.json"
        self.assertEqual(rs.result_digest(moved), first)

    def test_key_order_and_the_digest_field_do_not_change_the_digest(self) -> None:
        first = rs.result_digest(base_result())
        reordered = dict(reversed(list(base_result().items())))
        reordered["result_digest"] = "sha256:" + "a" * 64
        self.assertEqual(rs.result_digest(reordered), first)

    def test_a_changed_number_changes_the_digest(self) -> None:
        first = rs.result_digest(base_result())
        moved = base_result()
        moved["metrics"]["all"]["pf_net"] = 1.26
        self.assertNotEqual(rs.result_digest(moved), first)
        verdict = base_result()
        verdict["verdict"] = "APPROVED"
        self.assertNotEqual(rs.result_digest(verdict), first)

    def test_the_runner_writes_the_digest_it_computed(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run(
                [sys.executable, str(RUNNER / "run_strategy.py"),
                 "--spec", str(reproduce.DEFAULT_SPEC), "--sample",
                 "--sample-bars", "1000", "--out", folder, "--quiet"],
                cwd=str(ROOT), capture_output=True, text=True, timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.assertEqual(result.returncode, 0, result.stderr)
            artifact = json.loads(next(Path(folder).glob("*.json")).read_text("utf-8"))
        self.assertEqual(artifact["result_digest"], rs.result_digest(artifact))


class PinLogicTest(unittest.TestCase):
    ok = ({"engine": "4.0.0", "artifacts": {"spec_hash": "sha256:aa",
                                              "data_hash": "sha256:bb"}},
          "sha256:" + "a" * 64)

    def quiet_check(self, pin: Path, update: bool = False, no_pin: bool = False,
                    runs: list | None = None, bars: int = 20_000) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(reproduce, "run_once",
                               side_effect=runs or [self.ok, self.ok]), \
                contextlib.redirect_stdout(out):
            code = reproduce.check(reproduce.DEFAULT_SPEC, bars, pin,
                                   update=update, no_pin=no_pin)
        return code, out.getvalue()

    def test_update_writes_a_pin_then_a_check_passes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "pin.json"
            code, text = self.quiet_check(pin, update=True)
            self.assertEqual(code, 0, text)
            payload = json.loads(pin.read_text("utf-8"))
            self.assertEqual(payload["digest"], self.ok[1])
            self.assertEqual(payload["bars"], 20_000)
            self.assertEqual(payload["spec"],
                             "runner/specs/btc-mom-5m-ema-12-48.json")
            code, text = self.quiet_check(pin)
            self.assertEqual(code, 0, text)
            self.assertIn("matches pin", text)

    def test_a_different_digest_from_the_pin_fails(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "pin.json"
            self.quiet_check(pin, update=True)
            other = (self.ok[0], "sha256:" + "b" * 64)
            code, text = self.quiet_check(pin, runs=[other, other])
            self.assertEqual(code, 1)
            self.assertIn("digest mismatch", text)
            self.assertIn("--update", text)

    def test_two_runs_that_differ_fail_before_the_pin(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "pin.json"
            other = (self.ok[0], "sha256:" + "b" * 64)
            code, text = self.quiet_check(pin, no_pin=True, runs=[self.ok, other])
            self.assertEqual(code, 1)
            self.assertIn("different digests", text)
            self.assertFalse(pin.exists(), "a failed pair must not write a pin")

    def test_a_missing_pin_fails_without_running_blind(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            code, text = self.quiet_check(Path(folder) / "missing.json")
            self.assertEqual(code, 1)
            self.assertIn("pin not found", text)

    def test_a_pin_for_other_bar_count_is_not_reused(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "pin.json"
            self.quiet_check(pin, update=True, bars=20_000)
            code, text = self.quiet_check(pin, bars=20_001)
            self.assertEqual(code, 1)
            self.assertIn("20000 bars", text)

    def test_no_pin_mode_does_not_need_a_pin_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "absent.json"
            code, text = self.quiet_check(pin, no_pin=True)
            self.assertEqual(code, 0, text)
            self.assertIn("pin not checked", text)
            self.assertFalse(pin.exists())

    def test_a_run_failure_is_reported_not_raised(self) -> None:
        out = io.StringIO()
        with mock.patch.object(reproduce, "run_once",
                               side_effect=RuntimeError("boom")), \
                contextlib.redirect_stdout(out):
            code = reproduce.check(reproduce.DEFAULT_SPEC, 20_000,
                                   Path("unused.json"), no_pin=True)
        self.assertEqual(code, 1)
        self.assertIn("FAIL boom", out.getvalue())


class CommandTest(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(RUNNER / "reproduce.py"), *args],
                              cwd=str(ROOT), capture_output=True, text=True,
                              timeout=240, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def test_the_committed_pin_is_well_formed(self) -> None:
        pin = json.loads(reproduce.DEFAULT_FINGERPRINT.read_text("utf-8"))
        self.assertEqual(pin["spec"], "runner/specs/btc-mom-5m-ema-12-48.json")
        self.assertEqual(pin["bars"], 120_000)
        self.assertEqual(pin["engine"], "4.0.0")
        self.assertRegex(pin["digest"], r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(pin["data_hash"], r"^sha256:[0-9a-f]{64}$")

    def test_two_runs_match_then_pin_update_and_check(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            pin = Path(folder) / "pin.json"
            first = self.run_cli("--bars", "20000", "--no-pin")
            self.assertEqual(first.returncode, 0, first.stderr)
            digests = re.findall(r"run [12]\s+(sha256:[0-9a-f]{64})", first.stdout)
            self.assertEqual(len(digests), 2)
            self.assertEqual(digests[0], digests[1])

            updated = self.run_cli("--bars", "20000", "--update",
                                   "--fingerprint", str(pin))
            self.assertEqual(updated.returncode, 0, updated.stderr)
            written = json.loads(pin.read_text("utf-8"))
            self.assertEqual(written["digest"], digests[0])
            self.assertEqual(written["bars"], 20_000)

            checked = self.run_cli("--bars", "20000", "--fingerprint", str(pin))
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertIn("matches pin", checked.stdout)

            tampered = dict(written, digest="sha256:" + "0" * 64)
            pin.write_text(json.dumps(tampered), encoding="utf-8")
            failed = self.run_cli("--bars", "20000", "--fingerprint", str(pin))
            self.assertEqual(failed.returncode, 1)
            self.assertIn("digest mismatch", failed.stdout)

    def test_bad_arguments_exit_two_before_any_run(self) -> None:
        both = self.run_cli("--update", "--no-pin")
        self.assertEqual(both.returncode, 2)
        self.assertIn("mutually exclusive", both.stderr)
        low = self.run_cli("--bars", "999", "--no-pin")
        self.assertEqual(low.returncode, 2)
        self.assertIn("--bars must be between", low.stderr)
        high = self.run_cli("--bars", "120001", "--no-pin")
        self.assertEqual(high.returncode, 2)
        missing = self.run_cli("--spec", "runner/specs/does-not-exist.json", "--no-pin")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("--spec is not a file", missing.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
