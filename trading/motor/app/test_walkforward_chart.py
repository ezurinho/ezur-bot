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
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "Fold 2 out of sample PF 0.99" in run.stdout


def test_equity_chart_accumulates_the_out_of_sample_r() -> None:
    folds = [
        {"fold": 1, "oos_net_r": 3.5},
        {"fold": 2, "oos_net_r": -1.25},
        {"fold": 3, "oos_net_r": 0.75},
    ]
    script = """
      const chart = require(process.argv[1]);
      const html = chart.equity(JSON.parse(process.argv[2]));
      if (!html.includes('data-equity-fold="1"') || !html.includes('data-equity-fold="3"')) throw new Error('missing equity folds');
      if (!html.includes('3.00 R')) throw new Error('missing final equity');
      if (!html.includes('wf-eq-line')) throw new Error('missing equity line');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "Fold 2 equity 2.25 R" in run.stdout


def test_equity_falls_back_to_the_real_fold_profit_factor() -> None:
    script = """
      const chart = require(process.argv[1]);
      const html = chart.equity([
        {fold: 1, oos_pf: 2.56, oos_trades: 6},
        {fold: 2, oos_pf: 0.99, oos_trades: 9},
      ]);
      if (!html.includes('data-fold-pf="1"') || !html.includes('1/2 above 1.00')) throw new Error('missing fold strip');
      if (html.includes('oos R')) throw new Error('invented R');
      process.stdout.write(chart.equity([]));
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "No fold has an out-of-sample R result or profit factor" in run.stdout


def test_ranking_sorts_folds_by_out_of_sample_r() -> None:
    folds = [
        {"fold": 1, "oos_net_r": 0.5, "oos_pf": 1.2, "oos_trades": 4},
        {"fold": 2, "oos_net_r": -1.25, "oos_pf": 0.8, "oos_trades": 9},
        {"fold": 3, "oos_net_r": 3.5, "oos_pf": 2.6, "oos_trades": 6},
        {"fold": 4, "oos_net_r": 0.5, "oos_pf": 1.1, "oos_trades": 3},
    ]
    script = """
      const chart = require(process.argv[1]);
      const html = chart.ranking(JSON.parse(process.argv[2]));
      if (!html.includes('data-rank-fold=\"3\"')) throw new Error('missing best fold');
      if (!html.includes('+3.50 R')) throw new Error('missing best result');
      if (!html.includes('-1.25 R')) throw new Error('missing losing result');
      if (!html.includes('best 3 · worst 2')) throw new Error('missing summary');
      if (html.indexOf('data-rank-fold=\"3\"') > html.indexOf('data-rank-fold=\"1\"')) throw new Error('not sorted');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr


def test_ranking_without_r_does_not_invent_a_result() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c.ranking([{fold:1,oos_pf:2.5}]));"
    run = subprocess.run(
        ["node", "-e", script, str(JS)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "No fold has an out-of-sample R result to rank" in run.stdout
    assert "data-rank-fold" not in run.stdout


def test_heatmap_shows_each_symbol_and_fold() -> None:
    folds = [
        {"fold": 1, "by_symbol": {"BTCUSDT": {"net_r": 2.5, "trades": 4}, "ETHUSDT": {"net_r": -1.5, "trades": 3}}},
        {"fold": 2, "by_symbol": {"BTCUSDT": {"net_r": -0.5, "trades": 2}, "ETHUSDT": {"net_r": None, "trades": 0}}},
    ]
    script = """
      const chart = require(process.argv[1]);
      const html = chart.symbols(JSON.parse(process.argv[2]));
      if (!html.includes('data-heat-symbol="BTCUSDT"') || !html.includes('data-heat-symbol="ETHUSDT"')) throw new Error('missing symbols');
      if (!html.includes('data-heat-fold="2"')) throw new Error('missing fold');
      if (!html.includes('+2.50') || !html.includes('-1.50')) throw new Error('missing real R');
      if (!html.includes('wf-heat-cell neg') || !html.includes('wf-heat-cell empty')) throw new Error('missing tones');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      if (!chart.symbols([]).includes('No fold has an out-of-sample R')) throw new Error('missing empty state');
      if (chart.symbols([]).includes('data-heat-fold')) throw new Error('invented cells');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "Fold 1 · BTCUSDT · +2.50 R · 4 trades" in run.stdout


def test_symbol_totals_add_folds_and_name_the_worst() -> None:
    folds = [
        {"fold": 1, "by_symbol": {"BTCUSDT": {"net_r": 2.5, "trades": 4}, "ETHUSDT": {"net_r": -1.5, "trades": 3}}},
        {"fold": 2, "by_symbol": {"BTCUSDT": {"net_r": -0.5, "trades": 2}, "ETHUSDT": {"net_r": None, "trades": 0}}},
    ]
    script = """
      const chart = require(process.argv[1]);
      const html = chart.symbolTotals(JSON.parse(process.argv[2]));
      if (!html.includes('data-symbol-total="BTCUSDT"')) throw new Error('missing BTC total');
      if (!html.includes('+2.00') || !html.includes('>6<')) throw new Error('wrong BTC sum');
      if (!html.includes('+0.33')) throw new Error('wrong BTC R per trade');
      if (!html.includes('F2 · -0.50')) throw new Error('wrong worst fold');
      if (!html.includes('data-symbol-total="ETHUSDT"')) throw new Error('missing ETH total');
      if (!html.includes('-1.50')) throw new Error('wrong ETH sum');
      if (!html.includes('-0.50')) throw new Error('wrong ETH R per trade');
      if (!html.includes('R/trade')) throw new Error('missing R per trade column');
      if (!html.includes('data-symbol-positive="50"')) throw new Error('wrong BTC positive-fold share');
      if (!html.includes('1/2 · 50%')) throw new Error('missing BTC positive count');
      if (!html.includes('0/1 · 0%')) throw new Error('wrong ETH positive count');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      if (!chart.symbolTotals([]).includes('No fold has an out-of-sample R')) throw new Error('missing empty state');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "Out-of-sample result by symbol" in run.stdout


def test_csv_has_a_header_and_no_rows_without_folds() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c.csv([]));"
    run = subprocess.run(
        ["node", "-e", script, str(JS)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == ["window,IS,OOS,net,PF,trades"]


def test_missing_fold_data_has_a_plain_sentence() -> None:
    script = "const c=require(process.argv[1]); process.stdout.write(c([{fold:1}]));"
    run = subprocess.run(
        ["node", "-e", script, str(JS)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "No fold has both" in run.stdout



def test_summary_counts_real_folds_and_names_the_edges() -> None:
    folds = [
        {"fold": 1, "oos_pf": 2.56, "oos_trades": 6},
        {"fold": 2, "oos_pf": 0.99, "oos_trades": 9, "oos": ["2023-01-01", "2023-12-31"]},
        {"fold": 3, "oos_pf": 1.20, "oos_trades": 4},
    ]
    script = """
      const chart = require(process.argv[1]);
      const html = chart.summary(JSON.parse(process.argv[2]));
      if (!html.includes('2/3')) throw new Error('wrong count above one');
      if (!html.includes('>19<')) throw new Error('wrong trade total');
      if (!html.includes('F2 · 0.99')) throw new Error('wrong worst fold');
      if (!html.includes('F1 · 2.56')) throw new Error('wrong best fold');
      if (!html.includes('1 of 3 folds fell below 1.00')) throw new Error('wrong verdict');
      if (!html.includes('2023-01-01')) throw new Error('missing fold window');
      if (/gradient|box-shadow|drop-shadow|text-shadow/.test(html)) throw new Error('not flat');
      if (!chart.summary([]).includes('No fold has an out-of-sample profit factor')) throw new Error('missing empty state');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS), json.dumps(folds)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "Out-of-sample consistency" in run.stdout


def test_summary_does_not_count_a_fold_without_pf() -> None:
    script = """
      const chart = require(process.argv[1]);
      const html = chart.summary([{fold: 1, oos_pf: null, oos_trades: 7}]);
      if (html.includes('Folds above')) throw new Error('counted a missing PF');
      process.stdout.write(html);
    """
    run = subprocess.run(
        ["node", "-e", script, str(JS)],
        text=True, encoding="utf-8", capture_output=True, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert run.returncode == 0, run.stderr
    assert "No fold has an out-of-sample profit factor" in run.stdout
