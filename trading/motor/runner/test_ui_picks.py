"""The dashboard picks the best run on a real number.

A run without a PF has no result. The old comparator read it as 0, so such a
run won over every run with a real loss. This test runs the shipped
`app/ui/picks.js` in node, not a copy of its logic.
"""

from __future__ import annotations

import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "app" / "ui" / "picks.js"

SCRIPT = """
const Picks = require(process.argv[1]);
const runs = JSON.parse(process.argv[2]);
const best = Picks.bestRunOf(runs);
process.stdout.write(JSON.stringify({
  best: best ? best.id : null,
  pf: Picks.pfValue(best),
  missing: Picks.pfValue({metrics: {pf_net: null}}),
  empty: Picks.pfValue({metrics: {}}),
}));
"""


def pick(runs):
    done = subprocess.run(
        ["node", "-e", SCRIPT, str(PICKS), json.dumps(runs)],
        capture_output=True, text=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


class BestRun(unittest.TestCase):
    def test_a_run_without_a_pf_ranks_last(self):
        out = pick([
            {"id": "missing", "metrics": {"pf_net": None}},
            {"id": "loss", "metrics": {"pf_net": -1.5}},
            {"id": "win", "metrics": {"pf_net": 1.2}},
        ])
        self.assertEqual(out["best"], "win")
        self.assertEqual(out["missing"], None)

    def test_a_loss_beats_a_missing_value(self):
        out = pick([
            {"id": "missing", "metrics": {}},
            {"id": "loss", "metrics": {"pf_net": -2.0}},
        ])
        self.assertEqual(out["best"], "loss")
        self.assertEqual(out["empty"], None)

    def test_the_empty_list_has_no_best(self):
        out = pick([])
        self.assertIsNone(out["best"])
