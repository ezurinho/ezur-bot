"""Month spread reads saved monthly equity; it does not invent a month."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "months.js"

RUNS = [
    {"id": "a", "label": "alpha", "version": "1.0.0", "equity": [1, 1.1, 0.99, 1.2]},
    {"id": "b", "label": "beta", "version": "1.0.1", "equity": [1, 0.95, 1.05]},
    {"id": "c", "label": "one point", "equity": [1]},
    {"id": "d", "label": "no equity", "equity": []},
]


def run_js(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(RUNS)],
        text=True,
        capture_output=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class MonthSpreadTest(unittest.TestCase):
    def test_returns_come_from_consecutive_equity_points(self) -> None:
        script = """
          const m = require(process.argv[1]);
          const a = m.monthReturns([1, 1.1, 0.99, 1.2]);
          if (a.length !== 3) throw new Error('month count');
          if (Math.abs(a[0] - 10) > 1e-9) throw new Error('gain');
          if (Math.abs(a[1] + 10) > 1e-9) throw new Error('loss');
          if (Math.abs(a[2] - 21.212121) > 0.001) throw new Error('rebound');
          if (m.monthReturns([1]) !== null) throw new Error('one point must not draw');
          process.stdout.write(JSON.stringify(a));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_points_and_summary_pool_every_real_month(self) -> None:
        script = """
          const m = require(process.argv[1]);
          const rows = m.points(JSON.parse(process.argv[2]));
          if (rows.length !== 2) throw new Error('skipped runs');
          const s = m.summary(rows);
          if (s.runs !== 2 || s.months !== 5) throw new Error('pool');
          if (s.positive !== 3) throw new Error('positive months ' + s.positive);
          if (Math.abs(s.median - 10) > 0.001) throw new Error('median ' + s.median);
          process.stdout.write(JSON.stringify(s));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_bins_keep_edges_and_zero_in_the_zero_bin(self) -> None:
        script = """
          const m = require(process.argv[1]);
          const counts = m.bins([-12, -7, -2, 0, 2, 7, 12]).map((b) => b.count);
          const want = [1, 1, 1, 2, 1, 1];
          if (JSON.stringify(counts) !== JSON.stringify(want)) throw new Error(JSON.stringify(counts));
          process.stdout.write(JSON.stringify(counts));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_chart_has_a_name_six_bins_and_a_text_table(self) -> None:
        script = """
          const m = require(process.argv[1]);
          const html = m.chart(m.points(JSON.parse(process.argv[2])));
          if (!html.includes('role="img"')) throw new Error('no image role');
          if (!html.includes('aria-labelledby="month-chart-title"')) throw new Error('no name');
          if (!html.includes('Monthly return spread across 5 months in 2 saved runs')) throw new Error('title');
          if ((html.match(/data-month-bin=/g) || []).length !== 6) throw new Error('bin count');
          if (!html.includes('All runs with monthly returns, in text')) throw new Error('no table');
          if (!html.includes('<caption>')) throw new Error('no caption');
          if (!html.includes('Best 21.21%')) throw new Error('best month hidden');
          if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
          process.stdout.write(html);
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("alpha", run.stdout)
        self.assertIn("beta", run.stdout)

    def test_empty_state_names_the_missing_curve(self) -> None:
        script = "const m=require(process.argv[1]); process.stdout.write(m.chart([]));"
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("at least two points", run.stdout)

    def test_card_is_wired_into_the_dashboard_and_server(self) -> None:
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "app" / "ui" / "overview.js").read_text(encoding="utf-8")
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        verify = (ROOT / "runner" / "verify_all.py").read_text(encoding="utf-8")
        self.assertIn('src="/months.js"', html)
        self.assertIn("Months.chart(Months.points(d.runs))", app)
        self.assertIn("data-month-spread-card", app)
        self.assertIn("UI_ASSETS.get(path)", server)
        self.assertIn('APP / "ui" / "months.js"', verify)


if __name__ == "__main__":
    unittest.main()
