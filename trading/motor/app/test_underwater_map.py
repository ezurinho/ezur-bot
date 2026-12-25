"""Underwater time is computed from saved monthly equity, not from metrics.mdd."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "underwater.js"

RUNS = [
    {
        "id": "a",
        "label": "alpha",
        "version": "1.0.0",
        "verdict": "APPROVED",
        "equity": [1, 1.2, 0.9, 1.0, 1.3],
    },
    {
        "id": "b",
        "label": "beta",
        "version": "1.0.1",
        "verdict": "REJECTED",
        "equity": [1, 1.1, 0.8, 0.9],
    },
    {"id": "c", "label": "one point", "verdict": "INCONCLUSIVE", "equity": [1]},
    {"id": "d", "label": "no equity", "verdict": "INCONCLUSIVE", "equity": []},
]


def run_js(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(RUNS)],
        text=True,
        capture_output=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class UnderwaterMapTest(unittest.TestCase):
    def test_duration_and_depth_come_from_the_equity_path(self) -> None:
        script = """
          const uw = require(process.argv[1]);
          const a = uw.series([1, 1.2, 0.9, 1.0, 1.3]);
          if (a.months !== 2 || Math.abs(a.depth - 25) > 0.001) throw new Error('closed episode');
          if (a.still || a.current !== 0) throw new Error('recovered run is still under');
          const b = uw.series([1, 1.1, 0.8, 0.9]);
          if (b.months !== 2 || Math.abs(b.depth - 27.272727) > 0.01) throw new Error('open episode');
          if (!b.still || b.current !== 2) throw new Error('open duration');
          if (uw.series([1]) !== null) throw new Error('one point must not draw');
          process.stdout.write(JSON.stringify({a, b}));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_points_skip_runs_without_a_curve_and_sort_by_duration(self) -> None:
        script = """
          const uw = require(process.argv[1]);
          const rows = uw.points(JSON.parse(process.argv[2]));
          if (rows.length !== 2) throw new Error('skipped curve count');
          if (rows[0].id !== 'b' || rows[0].months !== 2) throw new Error('sort');
          if (!rows[0].still || rows[0].depth < 27) throw new Error('open stats');
          const s = uw.summary(rows);
          if (s.count !== 2 || s.still !== 1 || s.longest !== 2) throw new Error('summary');
          process.stdout.write(JSON.stringify(s));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_chart_has_a_name_a_real_bar_per_run_and_a_text_table(self) -> None:
        script = """
          const uw = require(process.argv[1]);
          const html = uw.chart(uw.points(JSON.parse(process.argv[2])));
          if (!html.includes('role="img"')) throw new Error('no image role');
          if (!html.includes('aria-labelledby="uw-chart-title"')) throw new Error('no name');
          if (!html.includes('Months below the prior high for 2 saved runs')) throw new Error('title');
          if ((html.match(/data-underwater-run=/g) || []).length !== 2) throw new Error('bar count');
          if (!html.includes('All underwater runs, in text')) throw new Error('no table');
          if (!html.includes('<caption>')) throw new Error('no caption');
          if (!html.includes('27.3%')) throw new Error('depth hidden');
          if (!html.includes('still under')) throw new Error('status hidden');
          if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
          process.stdout.write(html);
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("alpha", run.stdout)
        self.assertIn("beta", run.stdout)

    def test_empty_state_names_the_missing_curve(self) -> None:
        script = (
            "const uw=require(process.argv[1]); process.stdout.write(uw.chart([]));"
        )
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("at least two points", run.stdout)

    def test_card_is_wired_into_the_dashboard_and_server(self) -> None:
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "app" / "ui" / "overview.js").read_text(encoding="utf-8")
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        verify = (ROOT / "runner" / "verify_all.py").read_text(encoding="utf-8")
        self.assertIn('src="/underwater.js"', html)
        self.assertIn("Underwater.chart(Underwater.points(d.runs))", app)
        self.assertIn("data-underwater-card", app)
        self.assertIn("UI_ASSETS.get(path)", server)
        self.assertIn('APP / "ui" / "underwater.js"', verify)


if __name__ == "__main__":
    unittest.main()
