#!/usr/bin/env python3
"""One command that checks everything before any number is quoted.

Runs, in order:
  1. syntax of every Python and JS file that matters
  2. the deterministic test suites: the runner's, and the registry's own
     server and CSV tests (the registry gate used to run only the runner)
  3. lint with the minimal gate in `ruff.toml`; skipped when ruff is absent
  4. the registry reproduction check (19 runs re-executed)
  5. every runner artifact has all 12 gates evaluated (no unknown)
  6. the canonical selection cycle exists, matches the artifacts, and the
     data hash it was measured on is the same one the runner uses

Exit code 0 only if everything passes. Intended as a CI gate and as the
"is this still true?" button before citing the report.

    python runner/verify_all.py            # full check
    python runner/verify_all.py --quick    # skip the 19 re-runs (~1 min saved)

`--quick` still checks syntax, tests, gates and cycle consistency; it only
skips re-executing the registered backtests. The registry check resumes after
a stop, so a second full run continues from the last finished case.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import subprocess
import sys
import time
from pathlib import Path

from jsonio import write_json

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "runner"
APP = ROOT / "app"

PY_FILES = [
    APP / "server.py",
    RUNNER / "run_strategy.py",
    RUNNER / "reproduce.py",
    RUNNER / "jsonio.py",
    RUNNER / "sample_data.py",
    RUNNER / "selection_cycle.py",
    RUNNER / "verify_registry.py",
    RUNNER / "test_runner.py",
    RUNNER / "test_reproduce.py",
    RUNNER / "test_verify_registry.py",
    RUNNER / "test_engine_fingerprint.py",
    RUNNER / "test_ui_picks.py",
    RUNNER / "test_ui_family_picks.py",
    RUNNER / "test_jsonio.py",
    RUNNER / "test_universe_resume.py",
    APP / "test_server.py",
    APP / "test_export_csv.py",
    RUNNER / "test_ui_gate_failures.py",
    RUNNER / "test_ui_sparkline.py",
    RUNNER / "test_ui_theme.py",
    RUNNER / "test_ui_shortcuts.py",
    ROOT / "research" / "load_data.py",
    ROOT / "research" / "study_costs.py",
    ROOT / "research" / "funding_study.py",
    ROOT / "research" / "build_registry_seed.py",
    ROOT / "research" / "load_multi.py",
    ROOT / "research" / "spread_study.py",
    RUNNER / "run_universe.py",
]
JS_FILES = [
    APP / "ui" / "app.js",
    APP / "ui" / "picks.js",
    APP / "ui" / "risk.js",
    APP / "ui" / "underwater.js",
    APP / "ui" / "months.js",
    APP / "ui" / "sparkline.js",
    APP / "ui" / "doctor.js",
    APP / "ui" / "coverage.js",
    APP / "ui" / "paper.js",
    ROOT / "tests" / "ui" / "family-picks.test.js",
    ROOT / "tests" / "ui" / "paper.test.js",
    ROOT / "tests" / "ui" / "gate-failures.test.js",
    ROOT / "tests" / "ui" / "theme.test.js",
    ROOT / "tests" / "ui" / "shortcuts.test.js",
]

CANONICAL_CYCLE = RUNNER / "validation" / "CYCLE-2026-11-selection.json"
VERIFICATION = RUNNER / "verification.json"
OUT_DIR = RUNNER / "out"
# An artifact that omits a gate used to pass: the check only looked for
# `pass: null`, so a missing key counted as zero gates and raised nothing.
GATE_NAMES = {
    "benchmark_alpha", "cost_stress_2x", "data_integrity", "dsr",
    "funding_included", "mdd_budget", "oos_pf_ci_low", "oos_t_stat",
    "pbo", "plateau", "trades", "wfa_min_trades",
}
RUNNER_TESTS = (
    "test_runner.py",
    "test_reproduce.py",
    "test_verify_registry.py",
    "test_engine_fingerprint.py",
    "test_ui_picks.py",
    "test_ui_family_picks.py",
    "test_english_copy.py",
    "test_verify_all.py",
    "test_jsonio.py",
    "test_universe_resume.py",
    "test_ui_gate_failures.py",
    "test_ui_sparkline.py",
    "test_ui_theme.py",
    "test_ui_shortcuts.py",
    "test_ui_run_sort.py",
)


class Check:
    def __init__(self, name: str) -> None:
        self.name = name
        self.ok = True
        self.skipped = False
        self.detail = ""
        self.seconds: float | None = None

    def skip(self, detail: str) -> "Check":
        self.skipped = True
        self.detail = detail
        return self

    def fail(self, detail: str) -> "Check":
        self.ok = False
        self.detail = detail
        return self


def report_payload(checks: list[Check], moment: float | None = None,
                   quick: bool = False) -> dict:
    """The check table as JSON, the shape a CI job can keep.

    pytest writes JUnit XML for the same reason: a green terminal scrolls away,
    and the next reader needs the result without re-running the work.
    """
    stamp = time.time() if moment is None else float(moment)
    return {
        "ok": all(check.ok for check in checks),
        "quick": bool(quick),
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(stamp)),
        "checks": [
            {"name": check.name, "ok": check.ok, "skipped": check.skipped,
             "detail": check.detail,
             "seconds": round(check.seconds, 3) if check.seconds is not None else None}
            for check in checks
        ],
    }


def write_report(path: Path, checks: list[Check], quick: bool = False) -> Path:
    # A CI job may read this file while a second run rewrites it; the swap keeps
    # the old report complete until the new one is ready.
    return write_json(path, report_payload(checks, quick=quick))


def check_syntax(check: Check) -> Check:
    bad = []
    for path in PY_FILES:
        if not path.exists():
            bad.append(f"{path.name}: missing")
            continue
        try:
            ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError as exc:
            bad.append(f"{path.name}:{exc.lineno} {exc.msg}")
    if bad:
        return check.fail(" · ".join(bad))
    for path in JS_FILES:
        node = _run(["node", "--check", str(path)])
        if node.returncode != 0:
            return check.fail(f"{path.name}: " + ("stderr: " + node.stderr.strip())[:300])
    check.detail = f"{len(PY_FILES)} py · {len(JS_FILES)} js"
    return check


def check_tests(check: Check) -> Check:
    # Both files guard numbers the project publishes: the engine tests, and the
    # registry comparison that must fail when a metric is missing on one side.
    parts: list[str] = []
    for name in RUNNER_TESTS:
        r = _run([sys.executable, str(RUNNER / name)], cwd=RUNNER)
        tail = [ln for ln in r.stderr.splitlines() if ln.startswith("Ran ") or ln == "OK"]
        if r.returncode != 0:
            return check.fail(f"{name}: " + (" | ".join(tail) or r.stderr[-300:]))
        parts.append(" ".join(tail).replace("Ran ", "").replace(" tests in", " tests,"))
    # The registry is half the product and had no test in this gate: a broken
    # POST guard or CSV export still printed "everything passes". Discover
    # the app suite instead of naming two modules: a new test file used to sit
    # outside the gate until someone remembered to add it here.
    r = _run(
        [sys.executable, "-m", "unittest", "discover", "-s", "app", "-t", ".", "-p", "test_*.py"],
        cwd=ROOT,
    )
    tail = [ln for ln in r.stderr.splitlines() if ln.startswith("Ran ") or ln == "OK"]
    if r.returncode != 0:
        return check.fail("app tests: " + (" | ".join(tail) or r.stderr[-300:]))
    parts.append(" ".join(tail).replace("Ran ", "").replace(" tests in", " tests,"))
    check.detail = " · ".join(parts)
    return check


def check_lint(check: Check) -> Check:
    """The minimal ruff gate; a machine without ruff skips it, never passes it."""
    version = _run([sys.executable, "-m", "ruff", "--version"])
    if version.returncode != 0:
        return check.skip("ruff is not installed")
    result = _run([sys.executable, "-m", "ruff", "check", "."])
    if result.returncode != 0:
        lines = [ln for ln in (result.stdout or result.stderr).splitlines() if ln.strip()]
        return check.fail(lines[-1].strip() if lines else "ruff failed")
    check.detail = "ruff clean"
    return check


def check_registry(check: Check) -> Check:
    r = _run([sys.executable, str(RUNNER / "verify_registry.py")], cwd=ROOT)
    if r.returncode != 0:
        # verify_registry writes the actionable cache error on stderr; the
        # progress line on stdout is not the failure reason.
        line = next((ln for ln in reversed(r.stderr.splitlines()) if ("missing" in ln or "does not exist" in ln)), "")
        if not line:
            line = next((ln for ln in r.stdout.splitlines() if "reproduce" in ln), r.stdout[-300:])
        if not line.strip():
            # verify_registry reports a missing cache or a malformed spec on
            # stderr; keep the actionable last line instead of an empty failure.
            line = next((ln for ln in reversed(r.stderr.splitlines()) if ln.strip()), "")
        return check.fail(line.strip())
    line = next((ln for ln in r.stdout.splitlines() if "reproduce" in ln), "")
    check.detail = line.strip()
    return check


def _gate_problem(gate) -> str | None:
    """Why a gate row is not a usable verdict, or None when it is."""
    if not isinstance(gate, dict):
        return "is not an object"
    verdict = gate.get("pass")
    if verdict is None:
        return "has no pass verdict"
    if not isinstance(verdict, bool):
        return f"pass is {type(verdict).__name__}, not a boolean"
    value = gate.get("value")
    if isinstance(value, float) and not math.isfinite(value):
        return "value is not finite"
    return None


def check_gates(check: Check) -> Check:
    if not OUT_DIR.is_dir():
        return check.fail("no runner artifacts")
    files = sorted(OUT_DIR.glob("*.json"))
    if not files:
        return check.fail("no runner artifacts")
    missing, total, passed = [], 0, 0
    for path in files:
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            missing.append(f"{path.name}: {exc}")
            continue
        if not isinstance(art, dict):
            missing.append(f"{path.name}: not an object")
            continue
        gates = art.get("gates")
        if not isinstance(gates, dict):
            missing.append(f"{path.name}: no gate table")
            continue
        total += len(gates)
        absent = sorted(GATE_NAMES - set(gates))
        extra = sorted(set(gates) - GATE_NAMES)
        # A bare `true` or a `pass: "yes"` used to count as an evaluated gate:
        # only the dict/None shape was checked, so a rewritten artifact passed.
        problems = [f"{key} {why}" for key, gate in gates.items()
                    if (why := _gate_problem(gate))]
        passed += sum(1 for gate in gates.values()
                      if isinstance(gate, dict) and gate.get("pass") is True)
        if absent:
            missing.append(f"{path.name}: missing {', '.join(absent)}")
        if extra:
            missing.append(f"{path.name}: unknown {', '.join(extra)}")
        if problems:
            missing.append(f"{path.name}: " + ", ".join(problems[:4]))
    if missing:
        return check.fail(" · ".join(missing))
    check.detail = f"{len(files)} artifacts · {total} gates evaluated · {passed} pass"
    return check


def check_cycle(check: Check) -> Check:
    if not CANONICAL_CYCLE.exists():
        return check.fail(f"missing {CANONICAL_CYCLE.name}")
    try:
        cycle = json.loads(CANONICAL_CYCLE.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return check.fail(f"cannot read {CANONICAL_CYCLE.name}: {exc}")
    if not isinstance(cycle, dict):
        return check.fail("the cycle is not an object")
    data_hash = (cycle.get("inputs") or {}).get("data_hash")
    if not data_hash:
        return check.fail("the cycle does not declare data_hash")
    if not isinstance((cycle.get("pbo") or {}).get("pbo"), (int, float)) \
            or isinstance((cycle.get("pbo") or {}).get("pbo"), bool):
        return check.fail("the cycle does not declare a numeric pbo")
    if not isinstance((cycle.get("dsr") or {}).get("dsr"), (int, float)) \
            or isinstance((cycle.get("dsr") or {}).get("dsr"), bool):
        return check.fail("the cycle does not declare a numeric dsr")

    # The artifacts and the cycle must describe the same dataset.
    mismatched, broken = [], []
    for path in sorted(OUT_DIR.glob("*.json")):
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            broken.append(f"{path.name}: {exc}")
            continue
        art_hash = (art.get("data") or {}).get("sha256", "")[:16]
        if art_hash and art_hash != data_hash:
            mismatched.append(f"{path.name} usa {art_hash}")
    if broken:
        return check.fail("cannot read " + " · ".join(broken))
    if mismatched:
        return check.fail(f"cycle data_hash {data_hash} ≠ " + " · ".join(mismatched))

    # Every artifact that reads the cycle must agree with it.
    pbo = (cycle.get("pbo") or {}).get("pbo")
    dsr = (cycle.get("dsr") or {}).get("dsr")
    for path in sorted(OUT_DIR.glob("*.json")):
        art = json.loads(path.read_text(encoding="utf-8"))
        val = art.get("validation") or {}
        art_pbo, art_dsr = val.get("pbo"), val.get("dsr")
        if isinstance(art_pbo, (int, float)) and abs(art_pbo - pbo) > 1e-9:
            return check.fail(f"{path.name}: PBO {art_pbo} ≠ cycle {pbo}")
        if isinstance(art_dsr, (int, float)) and abs(art_dsr - dsr) > 1e-9:
            return check.fail(f"{path.name}: DSR {art_dsr} ≠ cycle {dsr}")
        if val.get("cycle_id") not in (None, cycle.get("cycle_id")):
            return check.fail(f"{path.name}: cites {val['cycle_id']}")

    if not VERIFICATION.exists():
        return check.fail("missing runner/verification.json")
    ver = json.loads(VERIFICATION.read_text(encoding="utf-8"))
    if (ver.get("data_hash") or "") != data_hash:
        return check.fail(f"verification used {ver.get('data_hash')}")

    # CPCV and PSR are reported next to the gate metrics. A missing CPCV block on
    # an artifact that predates it is tolerable; an inconsistent one is not.
    cpcv = cycle.get("cpcv") or {}
    psr = cycle.get("psr") or {}
    for path in sorted(OUT_DIR.glob("*.json")):
        art = json.loads(path.read_text(encoding="utf-8"))
        val = art.get("validation") or {}
        if cpcv.get("paths") and val.get("cpcv") is not None:
            if abs(float(val["cpcv"]) - float(cpcv["share_below_median"])) > 1e-9:
                return check.fail(f"{path.name}: CPCV {val['cpcv']} ≠ cycle {cpcv['share_below_median']}")

    detail = (f"{cycle.get('cycle_id')} · data {data_hash} · "
              f"PBO {pbo} · DSR {dsr}")
    if cpcv.get("share_below_median") is not None:
        detail += f" · CPCV {cpcv['share_below_median']}"
    if psr.get("psr") is not None:
        detail += f" · PSR {psr['psr']}"
    check.detail = detail
    return check


def _run(cmd: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd or ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify the whole project")
    ap.add_argument("--quick", action="store_true", help="skip re-running the 19 backtests")
    ap.add_argument("--report", type=Path, metavar="PATH",
                    help="write the check table as JSON to this path")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    checks = []

    def timed(fn, check: Check) -> Check:
        started = time.perf_counter()
        try:
            return fn(check)
        finally:
            check.seconds = time.perf_counter() - started

    checks.append(timed(check_syntax, Check("syntax")))
    checks.append(timed(check_tests, Check("tests")))
    checks.append(timed(check_lint, Check("lint")))
    if args.quick:
        checks.append(Check("registry").skip("skipped with --quick"))
    else:
        checks.append(timed(check_registry, Check("registry")))
    checks.append(timed(check_gates, Check("gates")))
    checks.append(timed(check_cycle, Check("cycle")))

    width = max(len(c.name) for c in checks)
    for c in checks:
        mark = "skip" if c.skipped else ("ok  " if c.ok else "FAIL")
        print(f"  {mark} {c.name:<{width}}  {c.detail}")
    if args.report:
        print(f"report: {write_report(args.report, checks, quick=args.quick)}")
    failed = [c for c in checks if not c.ok]
    skipped = [c for c in checks if c.skipped]
    print()
    if failed:
        print(f"{len(failed)} of {len(checks)} checks fail"
              + (f" ({len(skipped)} skipped)" if skipped else ""))
        return 1
    run = len(checks) - len(skipped)
    if skipped:
        print(f"{run} of {len(checks)} checks pass · {len(skipped)} skipped with --quick")
        print("warning: --quick did not re-run the registered backtests")
    else:
        print(f"{run} of {len(checks)} checks pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
