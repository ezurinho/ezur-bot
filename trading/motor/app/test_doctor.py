"""The setup check reads saved state and paints flat rows."""
from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCTOR = ROOT / "app" / "ui" / "doctor.js"


def _run(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", "-e", script, str(DOCTOR)], text=True, capture_output=True, check=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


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
      if (!html.includes('Restore the runner artifacts')) throw new Error('next step is hidden');
      if (!html.includes('id="doctor-copy"')) throw new Error('copy button is missing');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      process.stdout.write(html);
    """
    run = _run(script.replace("JSON.parse(process.argv[2])", json.dumps(info)))
    assert run.returncode == 0, run.stderr
    assert "Check my setup" in run.stdout


def test_doctor_button_and_script_are_wired() -> None:
    html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
    panel = (ROOT / "app" / "ui" / "setup-panel.js").read_text(encoding="utf-8")
    wiring = (ROOT / "app" / "ui" / "wiring.js").read_text(encoding="utf-8")
    assert 'id="btn-doctor"' in html
    assert 'src="/doctor.js"' in html
    # The server builds one route per script in the page; doctor.js must be one.
    from app import server
    assert "/doctor.js" in server.UI_ASSETS
    assert 'window.SetupCheck' in panel
    source = (ROOT / "app" / "ui" / "doctor.js").read_text(encoding="utf-8")
    assert "root.SetupCheck = factory()" in source
    assert 'async function doctorModal()' in panel
    assert '$("#btn-doctor").onclick = () => doctorModal()' in wiring


def test_doctor_reports_the_ui_split_row() -> None:
    script = """
      const check = require(process.argv[1]);
      const row = check.rows({registry: 12, uiScripts: 28}).find((item) => item[0] === 'UI split');
      if (row[1] !== '27 modules + app.js') throw new Error(row[1]);
      const empty = check.rows({registry: 12}).find((item) => item[0] === 'UI split');
      if (empty[1] !== 'not checked') throw new Error(empty[1]);
      const text = check.plain(check.rows({registry: 12, uiScripts: 28}));
      if (!text.includes('UI split: 27 modules + app.js')) throw new Error(text);
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr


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


def test_doctor_names_one_action_and_makes_a_plain_report() -> None:
    script = """
      const check = require(process.argv[1]);
      const missing = check.rows({registry: 12, missing: 'runner artifacts are missing'}).find((row) => row[0] === 'Next step');
      if (!missing[1].includes('Restore the runner artifacts')) throw new Error(missing[1]);
      const offline = check.rows({registry: 12, latest: null, releaseError: 'release feed offline'}).find((row) => row[0] === 'Next step');
      if (!offline[1].includes('GH_TOKEN')) throw new Error(offline[1]);
      const empty = check.rows({registry: 0, missing: 'no runs in the registry'});
      if (empty.find((row) => row[0] === 'Registry')[1] !== '0 runs') throw new Error('empty registry hidden');
      if (!empty.find((row) => row[0] === 'Next step')[1].includes('Run a spec')) throw new Error('empty next step');
      const fresh = check.rows({registry: 12, version: '1.0.44', latest: '1.0.44'}).find((row) => row[0] === 'Next step');
      if (fresh[1] !== 'No action needed.') throw new Error(fresh[1]);
      const text = check.plain(check.rows({version: '1.0.44', registry: 12}));
      if (!text.startsWith('Check my setup' + String.fromCharCode(10)) || text.includes('<') || !text.includes('Registry: 12 runs')) throw new Error(text);
      process.stdout.write(text);
    """
    run = _run(script)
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


def test_doctor_reports_storage_from_the_real_write_test() -> None:
    script = """
      const check = require(process.argv[1]);
      const readOnly = check.rows({registry: 12, writable: false});
      const row = readOnly.find((item) => item[0] === 'Storage');
      if (row[1] !== 'read-only') throw new Error(row[1]);
      const next = readOnly.find((item) => item[0] === 'Next step')[1];
      if (!next.includes('writable folder')) throw new Error(next);
      if (readOnly.find((item) => item[0] === 'Newer release')[1] !== 'not checked · no release feed') throw new Error('release row changed');
      const unknown = check.rows({registry: 12});
      if (unknown.find((item) => item[0] === 'Storage')[1] !== 'not checked') throw new Error('unknown storage is hidden');
      const ok = check.rows({registry: 12, writable: true, version: '1.0.46', latest: '1.0.46'});
      if (ok.find((item) => item[0] === 'Storage')[1] !== 'writable') throw new Error('writable storage is hidden');
      if (ok.find((item) => item[0] === 'Next step')[1] !== 'No action needed.') throw new Error('clean next step');
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr


def test_doctor_reports_gate_data_and_names_the_selection_cycle() -> None:
    script = """
      const check = require(process.argv[1]);
      const rows = check.rows({registry: 12, gateData: '7 of 12 gates with data', gateGaps: true});
      const row = rows.find((item) => item[0] === 'Gate data');
      if (row[1] !== '7 of 12 gates with data') throw new Error('gate data hidden');
      const next = rows.find((item) => item[0] === 'Next step')[1];
      if (!next.includes('selection cycle')) throw new Error(next);
      const clean = check.rows({registry: 12, version: '1.0.47', latest: '1.0.47', gateData: '12 of 12 gates with data', gateGaps: false});
      if (clean.find((item) => item[0] === 'Next step')[1] !== 'No action needed.') throw new Error('clean gate data');
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr


def test_doctor_reports_the_paper_lock_and_next_step() -> None:
    script = """
      const check = require(process.argv[1]);
      const on = check.rows({registry: 12, paperOnly: true});
      if (on.find((row) => row[0] === 'Paper only')[1] !== 'on · no live path') throw new Error('paper row');
      const off = check.rows({registry: 12, paperOnly: false, version: '1.0.48', latest: '1.0.48'});
      if (off.find((row) => row[0] === 'Paper only')[1] !== 'off · live path') throw new Error('live row');
      const next = off.find((row) => row[0] === 'Next step')[1];
      if (!next.includes('paper only')) throw new Error(next);
      const text = check.plain(on);
      if (!text.includes('Paper only: on · no live path')) throw new Error(text);
      process.stdout.write(text);
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr
    assert "Paper only" in run.stdout


def test_doctor_reports_strategy_readiness_and_next_step() -> None:
    script = """
      const check = require(process.argv[1]);
      const empty = check.rows({registry: 12, strategyReadiness: '0 of 3 strategies clear'});
      if (empty.find((row) => row[0] === 'Strategy readiness')[1] !== '0 of 3 strategies clear') throw new Error('readiness row');
      const next = empty.find((row) => row[0] === 'Next step')[1];
      if (!next.includes('No strategy has a clear run')) throw new Error(next);
      const ready = check.rows({registry: 12, strategyReadiness: '2 of 3 strategies clear', version: '1.0.49', latest: '1.0.49', gateData: '12 of 12 gates with data', gateGaps: false, writable: true});
      if (ready.find((row) => row[0] === 'Strategy readiness')[1] !== '2 of 3 strategies clear') throw new Error('ready row');
      if (ready.find((row) => row[0] === 'Next step')[1] !== 'No action needed.') throw new Error('ready next');
    """
    run = _run(script)
    assert run.returncode == 0, run.stderr


def test_doctor_without_readiness_says_not_checked() -> None:
    script = """
      const check = require(process.argv[1]);
      const row = check.rows({registry: 12}).find((item) => item[0] === 'Strategy readiness');
      if (row[1] !== 'not checked') throw new Error(row[1]);
    """
    run = _run(script)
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

    def test_next_step_and_plain_report(self) -> None:
        test_doctor_names_one_action_and_makes_a_plain_report()

    def test_storage_row_and_next_step(self) -> None:
        test_doctor_reports_storage_from_the_real_write_test()

    def test_gate_data_and_next_step(self) -> None:
        test_doctor_reports_gate_data_and_names_the_selection_cycle()

    def test_paper_lock_and_next_step(self) -> None:
        test_doctor_reports_the_paper_lock_and_next_step()

    def test_strategy_readiness_and_next_step(self) -> None:
        test_doctor_reports_strategy_readiness_and_next_step()

    def test_strategy_readiness_default(self) -> None:
        test_doctor_without_readiness_says_not_checked()

    def test_ui_split_row(self) -> None:
        test_doctor_reports_the_ui_split_row()


def test_doctor_reports_the_one_gate_away_row_and_next_step() -> None:
    info = {
        "version": "1.0.51",
        "browser": True,
        "registry": 4,
        "missing": "nothing",
        "writable": True,
        "oneAway": 1,
        "closestBlocker": "pbo fail",
    }
    script = """
      const check = require(process.argv[1]);
      const html = check.html(check.rows(JSON.parse(process.argv[2])));
      if (!html.includes('One gate away')) throw new Error('missing row');
      if (!html.includes('1 runs · closest blocker pbo fail')) throw new Error('missing count');
      if (!html.includes('Open the closest run and fill pbo fail')) throw new Error('missing next step');
    """
    run = _run(script.replace("JSON.parse(process.argv[2])", json.dumps(info)))
    assert run.returncode == 0, run.stderr
