"""The double-click entry: no window, one process, paper profile."""

from __future__ import annotations

from pathlib import Path

import start_paper

ROOT = Path(__file__).resolve().parent.parent


def test_the_vbs_entry_runs_hidden_and_opens_no_browser():
    text = (ROOT / "start_paper.vbs").read_text(encoding="utf-8")

    assert "WScript.Shell" in text
    assert "pythonw.exe" in text
    assert "start_paper.py" in text
    assert ", 0, False" in text  # hidden window, do not wait
    assert "MsgBox" not in text


def test_the_bat_uses_the_logging_launcher_and_the_paper_profile():
    text = (ROOT / "start_paper.bat").read_text(encoding="utf-8")

    assert "start_paper.py" in text
    assert "pythonw.exe" in text
    assert "EZUR_PROFILE_DIR=profiles\\okx" in text
    assert "pause" not in text.lower()
    assert "--open" not in text


def test_the_log_rotates_once_and_keeps_the_previous_file(tmp_path):
    path = tmp_path / "engine.log"
    path.write_text("x" * 50, encoding="utf-8")

    assert start_paper.rotate_log(path, limit=10) is True
    assert not path.exists()
    assert (tmp_path / "engine.log.1").read_text(encoding="utf-8") == "x" * 50
    path.write_text("y", encoding="utf-8")
    assert start_paper.rotate_log(path, limit=10) is False


def test_already_running_reads_the_liveness_route(monkeypatch):
    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(
        start_paper.urllib.request, "urlopen", lambda *args, **kwargs: Response()
    )
    assert start_paper.already_running() is True

    def refuse(*args, **kwargs):
        raise OSError("down")

    monkeypatch.setattr(start_paper.urllib.request, "urlopen", refuse)
    assert start_paper.already_running() is False
