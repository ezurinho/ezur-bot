"""The walk-forward chart uses the real fold numbers and stays flat."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "app" / "ui" / "walkforward.js"


def test_chart_draws_one_bar_pair_per_fold() -> None:
    folds = [
        {"fold": 1, "is_end": "2022-01-18", "oos": ["2022-01-18", "2023-01-03"], "is_pf": 2.07, "oos_pf": 2.56, "oos_net_r": 3.5, "oos_trades": 6},
        {"fold": 2, "is_end": "2023-01-03", "oos": ["2023-01-03", "2023-12-18"], "is_pf": 2.17, "oos_pf": 0.99, "oos_net_r": -1.25, "oos_trades": 9},
    ]
    script = """
      const chart = require(process.argv[1]);
      const folds = JSON.parse(process.argv[2]);
      const html = chart(folds);
      if (!html.includes('data-fold="1"') || !html.includes('data-fold="2"')) throw new Error('missing folds');
      if ((html.match(/wf-is/g) || []).length < 2) throw new Error('missing in-sample bars');
      if (!html.includes('wf-lose')) throw new Error('below-one fold is not marked');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      const csv = chart.csv(folds);
      if (csv.split('\\n')[0].replace('\\r','') !== 'window,IS,OOS,net,PF,trades') throw new Error('bad header');
      if (!csv.includes('1,end 2022-01-18,2022-01-18 -> 2023-01-03,3.500,2.560,6')) throw new Error('missing fold 1');
      if (!csv.includes('2,end 2023-01-03,2023-01-03 -> 2023-12-18,-1.250,0.990,9')) throw new Error('missing fold 2');
      const quoted = chart.csv([{fold: 1, oos: ['2026-01-01, "x"', '2026-02-01'], oos_pf: 1}]);
      if (!quoted.includes('"2026-01-01, ""x"" -> 2026-02-01"')) throw new Error('not escaped');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, capture_output=True, check=False,
    )
    assert run.returncode == 0, run.stderr
    assert "Fold 2 out of sample PF 0.99" in run.stdout


def test_csv_has_a_header_and_no_rows_without_folds() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c.csv([]));"
    run = subprocess.run(["node", "-e", script, str(JS)], text=True, capture_output=True, check=False)
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == ["window,IS,OOS,net,PF,trades"]


def test_missing_fold_data_has_a_plain_sentence() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c([{fold:1}]));"
    run = subprocess.run(["node", "-e", script, str(JS)], text=True, capture_output=True, check=False)
    assert run.returncode == 0, run.stderr
    assert "No fold has both" in run.stdout
