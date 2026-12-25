"""The coverage calendar in a real browser.

The source test proves the panel exists. This test loads the shipped module in
headless Chrome and reads the live table, the labels and the counts.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tests" / "browser" / "coverage.html"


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
    pytest.fail("Chrome is required for the coverage calendar browser test")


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
        encoding="utf-8",
        errors="replace",
        timeout=45,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_one_cell_per_day_and_no_fill_for_a_missing_day() -> None:
    dom = _dom("data")

    assert 'data-ready="1"' in dom
    assert 'data-renders="1"' in dom
    assert 'data-days="10"' in dom
    assert 'data-start="2026-03-02"' in dom
    assert 'data-end="2026-03-11"' in dom
    assert 'data-complete="7"' in dom
    assert 'data-partial="2"' in dom
    assert 'data-missing="1"' in dom
    assert 'data-empty="0"' in dom
    assert 'data-cells="10"' in dom
    assert 'data-out="4"' in dom
    assert 'data-date="2026-03-04" data-bars="0" data-state="missing"' in dom
    assert 'data-date="2026-03-03" data-bars="5" data-state="partial"' in dom
    assert 'data-date="2026-03-02" data-bars="24" data-state="complete"' in dom
    assert "Tuesday 3 March 2026, 5 of 24 hourly bars" in dom
    assert "Wednesday 4 March 2026, 0 of 24 hourly bars" in dom
    assert "2026-03-02 to 2026-03-11: 7 complete, 2 partial, 1 missing." in dom
    assert "A missing day stays missing. No price is filled." in dom
    assert "24 bars" in dom
    assert "1 to 23 bars" in dom
    assert "no bars" in dom
    assert 'class="chip bad"' in dom
    assert ">Mar<" in dom
    assert 'aria-label="Hourly bar coverage for BTC spot' in dom
    assert 'aria-describedby="calendar-summary"' in dom
    assert 'class="cal-cell missing"' in dom
    assert 'class="cal-cell partial"' in dom


def test_empty_series_says_how_to_load_data_and_draws_no_cell() -> None:
    dom = _dom("empty")

    assert 'data-ready="1"' in dom
    assert 'data-empty="1"' in dom
    assert 'data-cells="0"' in dom
    assert "No 1-hour candles for BTC spot in this range. Run pares backfill." in dom
    assert "no bars" in dom
