"""Gate coverage counts saved runs, not passes that were never measured."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "coverage.js"

RUNS = [
    {"id": "a", "gates": {"pf_net": {"pass": True}, "pbo": {"pass": None}}},
    {"id": "b", "gates": {"pf_net": {"pass": False}, "pbo": {"pass": None}}},
    {"id": "c", "gates": {"pf_net": {"pass": True}}},
]

KEYS = ["pf_net", "pbo"]


def run_js(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(RUNS), json.dumps(KEYS)],
        text=True,
        capture_output=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class CoverageMapTest(unittest.TestCase):
    def test_a_missing_gate_is_not_a_pass(self) -> None:
        script = """
          const cov = require(process.argv[1]);
          const rows = cov.points(JSON.parse(process.argv[2]), JSON.parse(process.argv[3]));
          const net = rows.find((row) => row.key === 'pf_net');
          const pbo = rows.find((row) => row.key === 'pbo');
          if (net.pass !== 2 || net.fail !== 1 || net.missing !== 0) throw new Error('net counts');
          if (pbo.pass !== 0 || pbo.fail !== 0 || pbo.missing !== 3) throw new Error('missing became a pass');
          if (!pbo.blind) throw new Error('blind gate');
          const s = cov.summary(rows);
          if (s.withData !== 1 || s.blind !== 1 || s.noData !== 1 || s.runs !== 3) throw new Error('summary');
          process.stdout.write(JSON.stringify(s));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_the_chart_sorts_blind_gates_first_and_names_every_bar(self) -> None:
        script = """
          const cov = require(process.argv[1]);
          const rows = cov.points(JSON.parse(process.argv[2]), JSON.parse(process.argv[3]));
          const html = cov.chart(rows, {pf_net: 'Net PF', pbo: 'PBO'});
          if (!html.includes('role="img"')) throw new Error('no image role');
          if (!html.includes('PBO: 0 pass, 0 fail, 3 no data')) throw new Error('no bar name');
          if (html.indexOf('data-gate="pbo"') > html.indexOf('data-gate="pf_net"')) throw new Error('blind gate not first');
          if (!html.includes('Gates with a blind spot')) throw new Error('no blind summary');
          if (!html.includes('All gate coverage, in text')) throw new Error('no text table');
          if (!html.includes('<caption>Gate coverage across 3 saved runs</caption>')) throw new Error('no caption');
          if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
          process.stdout.write(html);
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("PBO", run.stdout)
        self.assertIn("Net PF", run.stdout)

    def test_a_partial_blind_spot_is_not_called_no_data(self) -> None:
        script = """
          const cov = require(process.argv[1]);
          const runs = [
            {gates: {pf_net: {pass: true}}},
            {gates: {}},
          ];
          const row = cov.points(runs, ['pf_net'])[0];
          if (row.missing !== 1 || row.blind) throw new Error('partial blind');
          const s = cov.summary([row]);
          if (s.blind !== 1 || s.noData !== 0) throw new Error('summary partial');
          process.stdout.write(JSON.stringify(row));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_empty_registry_has_an_honest_state(self) -> None:
        script = "const cov=require(process.argv[1]); process.stdout.write(cov.chart([], {}));"
        run = subprocess.run(
            ["node", "-e", script, str(JS)], text=True, capture_output=True, check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("No saved runs yet", run.stdout)
        self.assertNotIn("cov-row", run.stdout)

    def test_card_is_wired_into_the_dashboard_and_server(self) -> None:
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "app" / "ui" / "overview.js").read_text(encoding="utf-8")
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        verify = (ROOT / "runner" / "verify_all.py").read_text(encoding="utf-8")
        self.assertIn('src="/coverage.js"', html)
        self.assertIn("Coverage.chart(Coverage.points(d.runs", app)
        self.assertIn("data-gate-coverage-card", app)
        self.assertIn("UI_ASSETS.get(path)", server)
        self.assertIn('APP / "ui" / "coverage.js"', verify)


if __name__ == "__main__":
    unittest.main()
