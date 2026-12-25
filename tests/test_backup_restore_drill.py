from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

from scripts.backup_restore_drill import main, run_drill

ROOT = Path(__file__).resolve().parent.parent


def test_drill_restores_the_same_rows_and_the_last_trade(tmp_path):
    summary = run_drill(tmp_path / "drill")

    assert summary["ok"] is True, summary
    assert summary["mismatches"] == []
    assert summary["trades"] == 3
    assert summary["events"] == 1
    assert summary["equity"] == 1
    assert summary["marks"] == 1
    assert summary["latest_signal_key"] == "drill-2"
    assert summary["integrity"] == "ok"
    assert summary["journal_mode"] == "wal"
    assert summary["backup_removed"] is True


def test_drill_deletes_both_databases(tmp_path):
    run_drill(tmp_path / "drill")

    assert not (tmp_path / "drill" / "live.db").exists()
    assert not (tmp_path / "drill" / "backup").exists()


def test_main_runs_a_disposable_drill():
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([])

    summary = json.loads(out.getvalue())
    assert code == 0
    assert summary["ok"] is True, summary


def test_the_drill_also_runs_as_a_script():
    # A direct run starts with scripts/ on sys.path: the server import used to
    # fail before argparse could print the help.
    result = subprocess.run(
        [sys.executable, "scripts/backup_restore_drill.py", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    assert result.returncode == 0, result.stderr
    assert "Test backup and restore" in result.stdout
