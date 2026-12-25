"""The focus pair panel in a real browser.

The panel reads a saved screen payload and must never invent a pair. These
checks load the shipped module in headless Chrome and read the live DOM.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = ROOT / "tests" / "browser" / "focus.html"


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
    pytest.fail("Chrome is required for the focus pair browser test")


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


def test_the_best_passed_pair_for_the_symbol_is_shown() -> None:
    dom = _dom("data")

    assert 'data-ready="1"' in dom
    assert 'data-state="ready"' in dom
    assert 'data-pair="SOL–ADA"' in dom
    assert 'data-symbol="SOL"' in dom
    assert 'data-beta="1.098"' in dom
    assert 'data-half-life="4.06"' in dom
    assert 'data-q="0.0114"' in dom
    assert "Shortlist pair. It passed every saved stage." in dom
    assert "Saved screen only. This is not an order." in dom
    assert "Show SOL–ADA in the pair table" in dom
    assert "data-a=\"SOL\"" in dom
    assert "data-b=\"ADA\"" in dom
    assert ">shortlist<" in dom


def test_a_symbol_without_a_pair_says_so_and_offers_no_button() -> None:
    dom = _dom("no-pair")

    assert 'data-state="ready"' in dom
    assert "No screen pair for XRP in this window." in dom
    assert "The saved screen tested 2 pairs." in dom
    assert "Show in table" not in dom


def test_no_saved_screen_names_the_command_and_hides_the_pair() -> None:
    dom = _dom("empty")

    assert 'data-ready="1"' in dom
    assert 'data-state="ready"' in dom
    assert "No saved screening run." in dom
    assert "pares screen --from 2023-01-01 --save" in dom
    assert "Show in table" not in dom


def test_an_api_error_keeps_the_rest_of_the_dashboard_alive() -> None:
    dom = _dom("error")

    assert 'data-ready="1"' in dom
    assert 'data-state="error"' in dom
    assert "The screening report did not answer." in dom
    assert "The rest of the dashboard still works." in dom


def test_the_button_hands_the_pair_to_the_table() -> None:
    dom = _dom("click")

    assert 'data-shown="SOL-ADA"' in dom


def test_loading_is_a_named_state_not_an_empty_box() -> None:
    dom = _dom("loading")

    assert 'data-ready="1"' in dom
    assert 'data-state="loading"' in dom
    assert "Reading saved pairs for <b>BTC</b>" in dom
