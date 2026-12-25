"""The evidence verdict above the walk-forward charts.

The panel must name the saved evidence in one line, use a plain majority, and
never call a thin or missing sample a pass. The checks load the shipped module
in headless Chrome and need no API and no data lake.
"""

from __future__ import annotations

import os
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
    pytest.fail("Chrome is required for the verdict browser test")


def _dom(case: str, width: int | None = None) -> str:
    url = HARNESS.as_uri() + "?case=" + case
    if width:
        url += "&narrow=1"
    command = [
        _chrome(),
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--disable-dev-shm-usage",
        "--allow-file-access-from-files",
        "--virtual-time-budget=1500",
        "--dump-dom",
    ]
    if width:
        command[1:1] = [f"--window-size={width},800"]
    result = subprocess.run(
        command + [url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_a_majority_at_one_and_five_times_cost_says_the_evidence_holds() -> None:
    dom = _dom("verdict-holds")

    assert 'data-verdict="holds"' in dom
    assert ">6/6<" in dom
    assert ">evidence holds<" in dom
    assert "6 of 6 positive" in dom
    assert "6 of 6 clear 5" in dom


def test_a_cost_break_says_cost_fragile_and_names_the_count() -> None:
    dom = _dom("verdict-fragile")

    assert 'data-verdict="fragile"' in dom
    assert ">cost fragile<" in dom
    assert "6 of 6 fail at 5" in dom


def test_a_minority_of_positive_windows_says_no_edge() -> None:
    dom = _dom("verdict-noedge")

    assert 'data-verdict="no-edge"' in dom
    assert ">2/6<" in dom
    assert ">no edge<" in dom
    assert "4 of 6 windows end at or below zero" in dom


def test_a_missing_cost_bill_is_named_not_treated_as_zero() -> None:
    dom = _dom("verdict-unknown")

    assert 'data-verdict="unknown"' in dom
    assert ">cost unknown<" in dom
    assert "No saved window carries a 5" in dom


def test_two_windows_are_a_thin_sample_not_a_pass() -> None:
    dom = _dom("data")

    assert 'data-verdict="thin"' in dom
    assert ">thin sample<" in dom
    assert "Only 2 saved windows" in dom


def test_an_empty_study_keeps_the_verdict_honest() -> None:
    dom = _dom("empty")

    assert 'data-verdict="none"' in dom
    assert ">no study<" in dom
    assert "Run pares walkforward --save" in dom


def test_the_verdict_does_not_scroll_the_page_at_360() -> None:
    dom = _dom("verdict-holds", width=360)

    assert 'data-verdict="holds"' in dom
    page = int(dom.split('data-page-scroll="', 1)[1].split('"', 1)[0])
    assert page <= 360
