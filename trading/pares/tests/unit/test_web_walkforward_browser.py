"""The walk-forward panel in a real browser.

The static asset test proves the IDs exist. This test loads the shipped
walk-forward code in headless Chrome, paints the demo study and inspects the
live DOM and the canvas pixels.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tests" / "browser" / "walkforward.html"


def _chrome() -> str:
    configured = os.environ.get("CHROME_PATH", "")
    if configured and Path(configured).exists():
        return configured
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [
        Path(os.environ.get("PROGRAMFILES", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("PROGRAMFILES(X86)", "")) / "Google/Chrome/Application/chrome.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    ]
    candidates.extend(Path.home().glob(".cache/ms-playwright/chromium-*/chrome-linux64/chrome"))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    pytest.fail("Chrome is required for the walk-forward browser test")


def _dom(case: str) -> str:
    url = HARNESS.as_uri() + "?case=" + case
    result = subprocess.run(
        [
            _chrome(),
            "--headless=new",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--allow-file-access-from-files",
            "--virtual-time-budget=2000",
            "--dump-dom",
            url,
        ],
        capture_output=True,
        text=True,
        # Chrome writes UTF-8; the Windows locale decoder turned an em dash
        # into three mojibake characters and hid the cell this test checks.
        encoding="utf-8",
        errors="replace",
        timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_the_chart_draws_one_bar_per_window_and_the_running_total() -> None:
    dom = _dom("data")

    assert 'data-ready="1"' in dom
    assert 'data-painted="1"' in dom
    assert 'data-windows="2"' in dom
    assert 'data-cumulative="100"' in dom
    assert 'data-net5="-20"' in dom
    assert 'data-series="4"' in dom
    assert "Net 5x" in dom
    assert "1/2 pass" in dom
    assert 'id="walkforward-positive" data-positive="1" data-pct="50"' in dom
    assert "1/2 positive windows" in dom
    assert "50%" in dom
    assert 'id="walkforward-streak" data-longest="1" data-worst="-20.5"' in dom
    assert 'data-drawdown="20.5"' in dom
    assert 'id="walkforward-timeline" data-rows="2" data-skipped="0" data-start="2026-01-01" data-end="2026-03-30"' in dom
    assert 'data-window="1" data-is-start="2026-01-01" data-oos-end="2026-02-28" data-net="120.5" data-tone="ok"' in dom
    assert 'data-window="2" data-is-start="2026-01-31" data-oos-end="2026-03-30" data-net="-20.5" data-tone="bad"' in dom
    assert "wf-timeline-oos ok" in dom
    assert "wf-timeline-oos bad" in dom
    assert "2 out-of-sample windows from 2026-01-30 to 2026-03-30." in dom
    assert "1 of 2 windows positive." in dom
    assert "Max OOS drawdown $21 after window 2." in dom
    assert "Chart bars sit at each window's out-of-sample end." in dom
    assert 'aria-describedby="walkforward-summary"' in dom
    assert 'id="walkforward-survival" data-known="2" data-pass="1" data-worst="-62.5"' in dom
    assert "1/2 survive 5" in dom
    assert 'id="walkforward-hurdle" data-known="2" data-rows="2" data-cleared="1" data-hurdle="0" data-no-edge="1"' in dom
    assert "1/1 clear cost" in dom
    assert "Every positive-gross window stays positive after cost." in dom
    assert 'data-window="1" data-gross="140" data-cost="19.5" data-net="120.5" data-cleared="1" data-no-edge="0"' in dom
    assert 'data-window="2" data-gross="-10" data-cost="10.5" data-net="-20.5" data-cleared="0" data-no-edge="1"' in dom
    assert "$140 gross" in dom
    assert ">clears<" in dom
    assert ">no edge<" in dom
    assert "w1</b>" in dom
    assert "w2</b>" in dom
    assert "2 of 2 windows carry a 5" in dom
    assert ">Longest losing run<" in dom
    assert ">1 window<" in dom
    assert ">Worst window<" in dom
    assert "-$21" in dom
    assert "w2</b>" in dom
    assert "OOS net $100" in dom
    assert "5x cost -$20" in dom
    assert "study 2026-03-30" in dom
    assert 'id="walkforward-empty" hidden' in dom
    assert re.search(r'id="walkforward-chart"[^>]*style="width:600px;height:150px"', dom)
    assert 'data-rows="2"' in dom
    assert 'data-bar-width="53568"' in dom
    assert 'data-bars-painted="1"' in dom
    assert "Out-of-sample result for each window" in dom
    assert "2026-01-30 -&gt; 2026-02-28" in dom
    assert "1.800" in dom
    assert "0.600" in dom
    assert ">pass<" in dom
    assert ">fail<" in dom
    assert 'data-rows="3"' in dom
    assert "Cost and drawdown by symbol" in dom
    assert ">BTC<" in dom
    assert "$15" in dom
    assert 'data-net-leg="22.50"' in dom
    assert 'data-net-leg="20.00"' in dom
    assert 'data-net-leg-best="22.50"' in dom
    assert "Best net/leg: BTC" in dom
    assert "$12" in dom
    assert "50.0%" in dom
    assert "width: 50%;" in dom
    assert "dd-share" in dom
    assert 'id="walkforward-edge-rows" data-rows="3"' in dom
    assert "Best and worst symbols by net result" in dom
    assert "Each leg carries half of its pair result" in dom
    assert dom.index(">Best<") < dom.index(">Worst<")
    assert ">100%<" in dom
    assert ">0%<" in dom
    assert "Worst leg" in dom
    assert "-$12" in dom
    assert 'id="walkforward-alert" data-alerts="1"' in dom
    assert "new worst window" in dom
    assert "BTC: -$34 in window 2, worse than -$20." in dom


def test_an_alert_with_no_figure_is_not_a_zero() -> None:
    # Number(null) is 0: an alert whose figures were not measured used to read
    # "$0 ... worse than $0", a result the report never had.
    dom = _dom("alertunknown")

    assert "BTC: net unknown in window 2, worse than unknown." in dom
    assert '$0 in window 2' not in dom
    assert 'data-net=""' in dom
    assert 'data-prior=""' in dom
    # The box counts the alerts it could not measure, so a reader knows the
    # list is shorter on figures than it looks.
    assert "1 symbol · 1 without figures" in dom


def test_a_missing_five_times_net_is_not_a_zero_total() -> None:
    # Number(null) is 0: one window without a 5x figure used to leave a total
    # that the report never measured, and the "no bill" phrase was unreachable.
    dom = _dom("cost5unknown")

    assert 'data-net5=""' in dom
    assert "5x cost: no bill" in dom


def test_a_cost_row_without_a_net_is_not_painted_positive() -> None:
    dom = _dom("costunknown")

    # The net cell is the dash with no tone class; a positive class on a
    # missing figure is the same lie the window table fixed earlier.
    assert '<td class="num">—</td>' in dom
    assert '<td class="num pos">—</td>' not in dom
    assert 'data-net-leg=""' in dom


def test_a_symbol_without_a_net_is_not_ranked_best_or_worst() -> None:
    dom = _dom("edgeunknown")

    edge = dom[dom.index('id="walkforward-edge-rows"'):dom.index('id="walkforward-alert"')]
    assert 'data-rows="2"' in edge
    assert "1 symbol not ranked: no net." in dom
    assert ">BTC<" in edge
    assert ">ETH<" not in edge
    # The cost table still lists the symbol: only the ranking needs a net.
    assert ">ETH<" in dom


def test_a_window_without_a_net_result_is_not_a_pass() -> None:
    dom = _dom("unknown")

    assert ">unknown<" in dom
    assert dom.count(">pass<") == 1


def test_a_study_without_positive_gross_states_it_without_a_fake_bar() -> None:
    dom = _dom("negative")

    assert 'id="walkforward-hurdle" data-known="1" data-rows="1" data-cleared="0" data-hurdle="0" data-no-edge="1"' in dom
    assert "No positive gross window." in dom
    assert "1 window with a cost bill has no positive gross." in dom
    assert 'data-window="2" data-gross="-10" data-cost="10.5" data-net="-20.5" data-cleared="0" data-no-edge="1"' in dom


def test_a_one_window_study_uses_its_own_net_as_the_running_total() -> None:
    dom = _dom("one")

    assert 'data-painted="1"' in dom
    assert 'data-windows="1"' in dom
    assert 'data-cumulative="120.5"' in dom
    assert "1/1 pass" in dom
    assert 'id="walkforward-streak" data-longest="0" data-worst="120.5"' in dom
    assert 'id="walkforward-survival" data-known="1" data-pass="1" data-worst="42.5"' in dom
    assert ">0 windows<" in dom


def test_the_export_button_downloads_a_csv_with_every_column() -> None:
    dom = _dom("click")

    assert 'data-export-disabled="0"' in dom
    assert 'data-filename="pares-walkforward-2026-03-30-2w.csv"' in dom
    assert "window,IS,OOS,net,net_5x,PF,trades" in dom
    assert "1,2026-01-01 -&gt; 2026-01-30,2026-01-30 -&gt; 2026-02-28,120.50,42.50,1.800,4" in dom
    assert "2,2026-01-31 -&gt; 2026-02-28,2026-02-28 -&gt; 2026-03-30,-20.50,-62.50,0.600,2" in dom


def test_csv_quotes_a_field_with_a_comma_and_a_quote() -> None:
    dom = _dom("escape")

    assert '"2026-01-30, ""x""' in dom


def test_a_window_without_a_complete_date_pair_stays_out_of_the_timeline() -> None:
    dom = _dom("nodates")

    assert 'data-timeline-rows="1"' in dom
    assert 'data-timeline-skipped="1"' in dom
    assert 'id="walkforward-timeline" data-rows="1" data-skipped="1" data-start="2026-01-31" data-end="2026-03-30"' in dom
    assert "1 window without a complete date pair stays out of the timeline." in dom
    assert 'data-window="2"' in dom


def test_the_window_filter_paints_only_the_last_five() -> None:
    dom = _dom("filter")

    assert 'data-ready="1"' in dom
    assert 'data-windows="5"' in dom
    assert 'data-rows="5"' in dom
    assert "· 5/14" in dom
    assert 'id="walkforward-limit"' in dom


def test_an_empty_study_says_how_to_create_one_and_draws_nothing() -> None:
    dom = _dom("empty")

    assert 'data-ready="1"' in dom
    assert "no study" in dom
    assert "No saved walk-forward report" in dom
    assert 'id="walkforward-empty" hidden' in dom
    assert re.search(r'id="walkforward-chart"[^>]*style="width:600px;height:150px" hidden', dom)
    assert 'data-painted="0"' in dom
    assert 'data-export-disabled="1"' in dom
    assert 'data-rows="0"' in dom
    assert re.search(r'id="walkforward-table-scroll"[^>]*hidden', dom)
    assert re.search(r'id="walkforward-edge-scroll"[^>]*hidden', dom)
    assert 'id="walkforward-streak" hidden' in dom
    assert 'id="walkforward-survival" hidden' in dom
    assert 'id="walkforward-hurdle" hidden' in dom
    assert 'id="walkforward-timeline" hidden' in dom
    assert "No saved walk-forward study." in dom
