"""Run the sample fixture twice and prove the numbers did not move.

The runner writes a canonical `result_digest` over everything deterministic
in a result (data hash, metrics, gates, verdict, equity) and leaves out the
clock, the machine paths, the interpreter version and the source hash. This
command executes two `--sample` runs with the same bars, compares both
digests with each other and with a committed pin file, so a change that moves
a number is caught before anyone cites it.

    python runner/reproduce.py                 # two runs, compare against the pin
    python runner/reproduce.py --bars 20000    # faster run for local checks
    python runner/reproduce.py --update        # write a new pin after an intended change
    python runner/reproduce.py --no-pin        # only compare run 1 with run 2

The fixture is synthetic and is never market evidence.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER_DIR = Path(__file__).resolve().parent
RUN_SCRIPT = RUNNER_DIR / "run_strategy.py"
DEFAULT_SPEC = RUNNER_DIR / "specs" / "btc-mom-5m-ema-12-48.json"
DEFAULT_FINGERPRINT = RUNNER_DIR / "sample_fingerprint.json"
MIN_BARS = 1000

sys.path.insert(0, str(RUNNER_DIR))

from run_strategy import SAMPLE_BARS, result_digest  # noqa: E402


def spec_display(path: Path) -> str:
    resolved = path.resolve()
    return (resolved.relative_to(ROOT).as_posix() if resolved.is_relative_to(ROOT)
            else resolved.as_posix())


def run_once(spec: Path, bars: int, out_dir: Path) -> tuple[dict, str]:
    """Execute one quiet `--sample` run and return `(artifact, digest)`."""
    spec = spec.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(RUN_SCRIPT), "--spec", str(spec), "--sample",
           "--sample-bars", str(bars), "--out", str(out_dir), "--quiet"]
    result = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=300, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode != 0:
        tail = (result.stderr or result.stdout).strip().splitlines()
        raise RuntimeError(tail[-1] if tail else f"run_strategy exited {result.returncode}")
    artifacts = sorted(out_dir.glob("*.json"))
    if len(artifacts) != 1:
        raise RuntimeError(f"expected one result artifact in {out_dir}, found {len(artifacts)}")
    payload = json.loads(artifacts[0].read_text(encoding="utf-8"))
    stored = payload.get("result_digest")
    if not stored:
        raise RuntimeError(f"{artifacts[0].name} has no result_digest")
    recomputed = result_digest(payload)
    if stored != recomputed:
        raise RuntimeError(f"{artifacts[0].name}: stored digest does not match the result")
    return payload, stored


def check(spec: Path, bars: int, fingerprint: Path, update: bool = False,
          no_pin: bool = False) -> int:
    label = spec_display(spec)
    with tempfile.TemporaryDirectory(prefix="motor-run1-") as first_dir, \
            tempfile.TemporaryDirectory(prefix="motor-run2-") as second_dir:
        try:
            first, digest_first = run_once(spec, bars, Path(first_dir))
            second, digest_second = run_once(spec, bars, Path(second_dir))
        except (RuntimeError, OSError, json.JSONDecodeError) as exc:
            print(f"reproduce: FAIL {exc}")
            return 1

    print(f"spec    {label}  bars {bars}  synthetic fixture")
    print(f"run 1   {digest_first}")
    print(f"run 2   {digest_second}")
    if digest_first != digest_second:
        print("reproduce: FAIL the two runs produced different digests")
        return 1

    if update:
        pin = {
            "spec": label,
            "bars": bars,
            "engine": first.get("engine"),
            "spec_hash": (first.get("artifacts") or {}).get("spec_hash"),
            "data_hash": (first.get("artifacts") or {}).get("data_hash"),
            "digest": digest_first,
        }
        fingerprint.parent.mkdir(parents=True, exist_ok=True)
        fingerprint.write_text(json.dumps(pin, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
        print(f"reproduce: pin updated {fingerprint} -> {digest_first}")
        return 0

    if no_pin:
        print("reproduce: OK both runs match (pin not checked)")
        return 0

    if not fingerprint.is_file():
        print(f"reproduce: FAIL pin not found: {fingerprint}; run with --update")
        return 1
    try:
        pin = json.loads(fingerprint.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"reproduce: FAIL cannot read pin {fingerprint}: {exc}")
        return 1

    if pin.get("spec") != label:
        print(f"reproduce: FAIL pin belongs to {pin.get('spec')!r}, not {label!r}")
        return 1
    if pin.get("bars") != bars:
        print(f"reproduce: FAIL pin was made with {pin.get('bars')} bars, not {bars}")
        return 1
    expected = pin.get("digest")
    if expected != digest_first:
        print(f"reproduce: FAIL digest mismatch: pin {expected}, runs {digest_first}")
        print("            if the change is intended, run with --update")
        return 1
    print(f"reproduce: OK digest matches pin {fingerprint.name}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run the sample fixture twice and compare the result digests")
    ap.add_argument("--spec", type=Path, default=DEFAULT_SPEC,
                    help=f"5m spec to run (default {spec_display(DEFAULT_SPEC)})")
    ap.add_argument("--bars", type=int, default=SAMPLE_BARS, metavar="N",
                    help=f"synthetic bars per run ({MIN_BARS}..{SAMPLE_BARS}, "
                         f"default {SAMPLE_BARS})")
    ap.add_argument("--fingerprint", type=Path, default=DEFAULT_FINGERPRINT,
                    metavar="PATH", help="pin file with the expected digest "
                                         "(default runner/sample_fingerprint.json)")
    ap.add_argument("--update", action="store_true",
                    help="write the pin from this run instead of checking it")
    ap.add_argument("--no-pin", action="store_true",
                    help="compare the two runs only; do not read or write the pin")
    args = ap.parse_args()

    if args.update and args.no_pin:
        ap.error("--update and --no-pin are mutually exclusive")
    if not MIN_BARS <= args.bars <= SAMPLE_BARS:
        ap.error(f"--bars must be between {MIN_BARS} and {SAMPLE_BARS}: {args.bars}")
    if not args.spec.is_file():
        ap.error(f"--spec is not a file: {args.spec}")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return check(args.spec, args.bars, args.fingerprint,
                 update=args.update, no_pin=args.no_pin)


if __name__ == "__main__":
    raise SystemExit(main())
