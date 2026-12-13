"""The setup check reads saved state and paints flat rows."""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCTOR = ROOT / "app" / "ui" / "doctor.js"


def _run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", "-e", script, str(DOCTOR)], text=True, capture_output=True, check=False)


def test_doctor_rows_show_the_missing_data_and_last_error() -> None:
    info = {
        "version": "1.0.39",
        "latest": "1.0.40",
        "browser": True,
        "registry": 12,
        "missing": "runner artifacts are missing",
        "lastError": "HTTP 404",
    }
    script = """
      const check = require(process.argv[1]);
      const info = JSON.parse(process.argv[2]);
      const rows = check.rows(info);
      const html = check.html(rows);
      if (!html.includes('Check my setup')) throw new Error('missing title');
      if (!html.includes('1.0.39') || !html.includes('1.0.40')) throw new Error('missing version');
      if (!html.includes('12 runs')) throw new Error('missing registry');
      if (!html.includes('runner artifacts are missing')) throw new Error('missing data is hidden');
      if (!html.includes('HTTP 404')) throw new Error('last error is hidden');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      process.stdout.write(html);
    """
    run = _run(script.replace("JSON.parse(process.argv[2])", json.dumps(info)))
    assert run.returncode == 0, run.stderr
    assert "Check my setup" in run.stdout


def test_doctor_button_and_script_are_wired() -> None:
    html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "app" / "ui" / "app.js").read_text(encoding="utf-8")
    assert 'id="btn-doctor"' in html
    assert 'src="/doctor.js"' in html
    server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
    assert 'path == "/doctor.js"' in server
    assert 'window.SetupCheck' in app
    source = (ROOT / "app" / "ui" / "doctor.js").read_text(encoding="utf-8")
    assert "root.SetupCheck = factory()" in source
    assert 'doctorModal' in app
    assert '$("#btn-doctor").onclick' in app


def test_doctor_html_escapes_saved_text() -> None:
    script = """
      const check = require(process.argv[1]);
      const html = check.html(check.rows({version: '<b>x</b>', lastError: '<script>'}));
      if (html.includes('<b>x</b>') || html.includes('<script>')) throw new Error('not escaped');
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr


def test_doctor_reports_a_failed_release_check_without_inventing_a_version() -> None:
    info = {"version": "1.0.42", "latest": None, "releaseError": "release feed offline"}
    script = """
      const check = require(process.argv[1]);
      const html = check.html(check.rows(JSON.parse(process.argv[2])));
      if (!html.includes('not checked · release feed offline')) throw new Error('offline state hidden');
      if (html.includes('yes ·')) throw new Error('invented a newer release');
      process.stdout.write(html);
    """
    run = _run(script.replace("JSON.parse(process.argv[2])", json.dumps(info)))
    assert run.returncode == 0, run.stderr


def test_doctor_does_not_call_the_installed_release_newer() -> None:
    info = {"version": "1.0.42", "latest": "1.0.42"}
    script = """
      const check = require(process.argv[1]);
      const rows = check.rows(JSON.parse(process.argv[2]));
      const row = rows.find((item) => item[0] === 'Newer release');
      if (row[1] !== 'no · latest 1.0.42') throw new Error(row[1]);
    """
    run = _run(script.replace("JSON.parse(process.argv[2])", json.dumps(info)))
    assert run.returncode == 0, run.stderr


class DoctorTest(unittest.TestCase):
    """Make the saved-data doctor checks visible to unittest discovery."""

    def test_rows_show_missing_data_and_last_error(self) -> None:
        test_doctor_rows_show_the_missing_data_and_last_error()

    def test_button_and_script_are_wired(self) -> None:
        test_doctor_button_and_script_are_wired()

    def test_html_escapes_saved_text(self) -> None:
        test_doctor_html_escapes_saved_text()

    def test_failed_release_check_is_honest(self) -> None:
        test_doctor_reports_a_failed_release_check_without_inventing_a_version()

    def test_installed_release_is_not_called_newer(self) -> None:
        test_doctor_does_not_call_the_installed_release_newer()
