"""Show the raw and handled answer for a registry that is not a database.

The console smoke uses this to keep both sides visible: the sqlite error the
reader raises, and the sentence the public reader returns to a person.
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "runner"))

import selection_cycle  # noqa: E402
import verify_registry  # noqa: E402


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        database = Path(folder) / "registry.db"
        database.write_text("not a database", encoding="utf-8")
        print(f"registry: {database}")
        try:
            verify_registry.load_rows(database, None)
        except sqlite3.Error as error:
            raw = str(error)
            print(f"before fix: sqlite3.{type(error).__name__}: {raw}")
        else:
            print("before fix: no error; the fixture is wrong")
            return 1
        try:
            selection_cycle.registry_universe(database)
        except SystemExit as error:
            handled = str(error)
            print(f"after fix: {handled}")
        else:
            print("after fix: no error; the guard is wrong")
            return 1
    if not handled.startswith("cannot read registry:"):
        print("after fix: the sentence has the wrong shape")
        return 1
    if raw not in handled:
        print("after fix: the reason is missing")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
