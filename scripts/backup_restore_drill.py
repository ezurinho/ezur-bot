#!/usr/bin/env python3
"""Test backup and restore of SQLite in WAL.

`Store.backup` produces a consistent copy and the unit test checks
that opens On the day it needs to be restored, the copy is opened as a terminal and
the rows and the last operation are compared. This essay walks that path
full in CI: write data, backup, close live base, open copy,
Compare and delete the two. A backup that was never restored is not a backup.

    python -m scripts.backup_restore_drill [--root DIR]"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# `python scripts/backup_restore_drill.py` puts scripts/ on sys.path, not the
# repository root; the documented `python -m scripts...` form already works.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.db import Store  # noqa: E402  (the path is fixed above)
from server.models import TradeRecord

_STAMP = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)


def _trade(index: int, closed_ts: datetime) -> TradeRecord:
    return TradeRecord(
        symbol="PRIMARY",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=101.0,
        stop_price=99.5,
        target_price=101.5,
        opened_ts=closed_ts - timedelta(minutes=5),
        closed_ts=closed_ts,
        pnl_gross=1.0,
        fees=0.1,
        pnl_net=0.9,
        r_multiple=0.4,
        exit_reason="target",
        mode="paper",
        signal_key=f"drill-{index}",
        diagnostics={"ambiguous_bar": False},
    )


def _remove_database(path: Path) -> None:
    """Delete the database and its WAL files; `Path.unlink` only sees the main one."""
    for suffix in ("", "-wal", "-shm"):
        Path(f"{path}{suffix}").unlink(missing_ok=True)


def _latest(trades: list[dict[str, Any]]) -> dict[str, Any]:
    if not trades:
        return {}
    return {
        "signal_key": trades[0].get("signal_key"),
        "pnl_net": trades[0].get("pnl_net"),
        "closed_ts": trades[0].get("closed_ts"),
    }


def run_drill(root: str | Path) -> dict[str, Any]:
    """Write, backup, restore and compare; returns the essay summary."""
    root = Path(root)
    live_path = root / "live.db"
    backup_dir = root / "backup"
    backup_path = backup_dir / "terminal.db"

    live = Store(live_path)
    try:
        for index in range(3):
            live.insert_trade(_trade(index, _STAMP + timedelta(minutes=index)))
        live.insert_event("info", "drill", "before backup")
        live.append_equity(25_000.0, _STAMP)
        live.append_equity_mark(25_010.0, _STAMP)
        live.kv_set("drill", {"ok": True})
        expected = {
            "trades": live.count_trades(),
            "events": live.count_events(),
            "equity": len(live.equity_curve()),
            "marks": len(live.equity_marks()),
            "latest": _latest(live.list_trades(limit=1)),
            "kv": live.kv_get("drill"),
        }
        backup_path = live.backup(backup_path)
    finally:
        live.close()

    restored = Store(backup_path)
    try:
        journal = str(restored.conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()
        observed = {
            "trades": restored.count_trades(),
            "events": restored.count_events(),
            "equity": len(restored.equity_curve()),
            "marks": len(restored.equity_marks()),
            "latest": _latest(restored.list_trades(limit=1)),
            "kv": restored.kv_get("drill"),
        }
    finally:
        restored.close()

    check = sqlite3.connect(str(backup_path))
    try:
        integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        check.close()

    _remove_database(live_path)
    _remove_database(backup_path)
    try:
        backup_dir.rmdir()
    except OSError:
        # The directory may have other copies from a previous run.
        pass

    mismatches = [
        f"{field}: vivo={expected[field]!r} restaurado={observed[field]!r}"
        for field in ("trades", "events", "equity", "marks", "latest", "kv")
        if expected[field] != observed[field]
    ]
    if integrity != "ok":
        mismatches.append(f"integrity_check: {integrity}")
    if journal != "wal":
        mismatches.append(f"journal_mode: {journal}")

    return {
        "ok": not mismatches,
        "trades": observed["trades"],
        "events": observed["events"],
        "equity": observed["equity"],
        "marks": observed["marks"],
        "latest_signal_key": observed["latest"].get("signal_key"),
        "integrity": integrity,
        "journal_mode": journal,
        "backup_removed": not backup_path.exists() and not Path(f"{backup_path}-wal").exists(),
        "mismatches": mismatches,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="essay directory; by default a temporary one that is deleted at the end",
    )
    args = parser.parse_args(argv)

    if args.root is not None:
        summary = run_drill(args.root)
    else:
        with tempfile.TemporaryDirectory(prefix="ezur-backup-drill-") as temp:
            summary = run_drill(temp)

    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    if not summary["ok"]:
        print("The backrest was not restored the same as the live base.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
