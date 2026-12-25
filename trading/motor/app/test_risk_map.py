"""The risk map reads saved run metrics and draws a flat SVG."""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "risk.js"

RUNS = [
    {
        "id": "a",
        "label": "alpha",
        "verdict": "APPROVED",
        "metrics": {"pf_net": 1.25, "mdd": -0.12, "n": 400},
    },
    {
        "id": "b",
        "label": "beta",
        "verdict": "REJECTED",
        "metrics": {"pf_net": 0.82, "mdd": -0.31, "n": 900},
    },
    {
        "id": "c",
        "label": "gamma",
        "verdict": "INCONCLUSIVE",
        "metrics": {"pf_net": 1.01, "mdd": -0.08, "n": 120},
    },
    {
        "id": "d",
        "label": "missing drawdown",
        "verdict": "REJECTED",
        "metrics": {"pf_net": 0.95, "n": 10},
    },
    {
        "id": "e",
        "label": "bad pf",
        "verdict": "REJECTED",
        "metrics": {"pf_net": "n/a", "mdd": -0.2},
    },
]


def run_js(script: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(RUNS)],
        text=True,
        capture_output=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class RiskMapTest(unittest.TestCase):
    def test_points_use_real_numbers_only_and_sort_by_drawdown(self) -> None:
        script = """
          const risk = require(process.argv[1]);
          const rows = risk.points(JSON.parse(process.argv[2]));
          if (rows.length !== 3) throw new Error('drew a missing number');
          if (rows[0].pf !== 1.01 || rows[0].mdd !== 8) throw new Error('first point');
          if (rows[0].verdict !== 'INCONCLUSIVE') throw new Error('verdict');
          if (rows[0].id !== 'c' || rows[0].trades !== 120) throw new Error('id/trades');
          process.stdout.write(JSON.stringify(rows));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = json.loads(run.stdout)
        self.assertEqual([row["id"] for row in rows], ["c", "a", "b"])

    def test_summary_counts_break_even_and_handles_an_empty_list(self) -> None:
        script = """
          const risk = require(process.argv[1]);
          const rows = risk.points(JSON.parse(process.argv[2]));
          const s = risk.summary(rows);
          if (s.count !== 3 || s.above !== 2) throw new Error('count');
          if (s.worst !== 31) throw new Error('worst');
          if (s.median !== 1.01) throw new Error('median');
          const empty = risk.summary([]);
          if (empty.count !== 0 || empty.worst !== null) throw new Error('empty');
          process.stdout.write(JSON.stringify(s));
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_chart_is_flat_accessible_and_has_a_real_dot_per_run(self) -> None:
        script = """
          const risk = require(process.argv[1]);
          const html = risk.chart(risk.points(JSON.parse(process.argv[2])));
          if (!html.includes('role="img"')) throw new Error('no image role');
          if (!html.includes('aria-label="Net profit factor against max drawdown for 3 saved runs"')) throw new Error('no label');
          if (!html.includes('data-risk-run="a"')) throw new Error('missing dot');
          if ((html.match(/data-risk-run=/g) || []).length !== 3) throw new Error('wrong dot count');
          if (!html.includes('PF 1.00')) throw new Error('missing break-even line');
          if (!html.includes('Worst drawdown')) throw new Error('missing summary');
          if (!html.includes('tabindex="0"')) throw new Error('dots are not in the tab order');
          if (!html.includes('All risk points, in text')) throw new Error('missing text table');
          if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
          process.stdout.write(html);
        """
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn("Risk map", run.stdout)
        self.assertIn("alpha", run.stdout)

    def test_chart_explains_the_empty_state(self) -> None:
        script = (
            "const risk=require(process.argv[1]); process.stdout.write(risk.chart([]));"
        )
        run = run_js(script)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("No saved run has both a net PF and a max drawdown.", run.stdout)

    def test_risk_map_is_wired_into_the_dashboard(self) -> None:
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "app" / "ui" / "overview.js").read_text(encoding="utf-8")
        server = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
        self.assertIn('src="/risk.js"', html)
        self.assertIn("Risk.chart(Risk.points(d.runs))", app)
        self.assertIn("data-risk-map", app)
        self.assertIn("UI_ASSETS.get(path)", server)


if __name__ == "__main__":
    unittest.main()
