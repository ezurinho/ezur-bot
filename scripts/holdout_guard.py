"""Holdout padlock 2026-12-01/2027-05-31.

The plan says the holdout remains sealed, and until now that was a promise
in a document. This module makes it a check: any script
that reads dates from the panel must go through `guard`, which aborts if a row appears
within the section or if it has been expressly requested to open it without pre-registration
signed.

It does not delete data or encrypt files: the panel lives on disk and deleting rows would be
irreversible. What prevents accidental use is the lock on the reader, not the
absence of data.

Use as a module:
    from holdout_guard import guard
    frame = guard(frame) # abort if holdout is touched

Use as CLI (checks a CSV):
    python scripts/holdout_guard.py data/h10ext/funding_daily.csv"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

import pandas as pd

HOLDOUT_START = pd.Timestamp("2026-12-01", tz="UTC")
HOLDOUT_END = pd.Timestamp("2027-05-31 23:59:59", tz="UTC")
SEAL_ENV = "EZUR_HOLDOUT_UNSEAL"
SEAL_FILE = Path(__file__).resolve().parents[1] / "data" / "holdout" / "PREREGISTRO.sha256"


class HoldoutSealed(RuntimeError):
    """An attempt was made to read the holdout without registered authorization."""


def _unsealed() -> bool:
    """It only opens with the environment variable and a hashed pre-registration."""
    if os.environ.get(SEAL_ENV) != "1":
        return False
    if not SEAL_FILE.is_file():
        raise HoldoutSealed(
            f"{SEAL_ENV}=1 but {SEAL_FILE} is missing: without signed pre-registration it does not open")
    return True


def guard(frame: pd.DataFrame, column: str = "dt") -> pd.DataFrame:
    """Returns the frame if it does not touch the holdout; aborts if touched."""
    if column not in frame.columns:
        raise KeyError(f"missing column {column!r}")
    dates = pd.to_datetime(frame[column], utc=True)
    inside = (dates >= HOLDOUT_START) & (dates <= HOLDOUT_END)
    count = int(inside.sum())
    if count == 0:
        return frame
    if _unsealed():
        print(f"NOTICE: open holdout with pre-registration {SEAL_FILE.name}; {count} rows",
              file=sys.stderr)
        return frame
    raise HoldoutSealed(
        f"{count} rows inside the holdout {HOLDOUT_START.date()}/{HOLDOUT_END.date()}. "
        f"The section is sealed: a pre-registration hashed in {SEAL_FILE} "
        f"and {SEAL_ENV}=1. It does not open to look.")


def seal_digest(path: Path) -> str:
    """SHA-256 of a pre-registration, to write it in PREREGISTRO.sha256."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _self_test() -> int:
    outside = pd.DataFrame({"dt": pd.to_datetime(["2026-11-30", "2026-12-01"],
                                                utc=True)})
    try:
        guard(outside)
    except HoldoutSealed as error:
        print(f"OK: holdout detected → {error}".split(".")[0])
    else:
        print("FAILURE: holdout not detected")
        return 1
    clean = pd.DataFrame({"dt": pd.to_datetime(["2020-01-01", "2026-11-30"], utc=True)})
    guard(clean)
    print("OK: let the dates pass outside the holdout")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = (argv if argv is not None else sys.argv[1:])
    if not args or args[0] in {"--test", "-t"}:
        return _self_test()
    path = Path(args[0])
    frame = pd.read_csv(path, parse_dates=["dt"])
    guard(frame)
    print(f"OK: {path} does not touch the holdout ({len(frame)} rows)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
