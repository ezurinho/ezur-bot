"""The walk-forward chart uses the real fold numbers and stays flat."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "walkforward.js"


def test_chart_draws_one_bar_pair_per_fold() -> None:
    folds = [
        {"fold": 1, "is_pf": 2.07, "oos_pf": 2.56},
        {"fold": 2, "is_pf": 2.17, "oos_pf": 0.99},
    ]
    script = """
      const chart = require(process.argv[1]);
      const folds = JSON.parse(process.argv[2]);
      const html = chart(folds);
      if (!html.includes('data-fold="1"') || !html.includes('data-fold="2"')) throw new Error('missing folds');
      if ((html.match(/wf-is/g) || []).length < 2) throw new Error('missing in-sample bars');
      if (!html.includes('wf-lose')) throw new Error('below-one fold is not marked');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, capture_output=True, check=False,
    )
    assert run.returncode == 0, run.stderr
    assert "Fold 2 out of sample PF 0.99" in run.stdout


def test_missing_fold_data_has_a_plain_sentence() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c([{fold:1}]));"
    run = subprocess.run(["node", "-e", script, str(JS)], text=True, capture_output=True, check=False)
    assert run.returncode == 0, run.stderr
    assert "No fold has both" in run.stdout
