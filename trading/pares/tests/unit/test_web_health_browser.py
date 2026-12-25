"""The data health band and the full saved screen at 360 px.

These checks load the shipped modules in headless Chrome. They need no API and
no data lake. A missing value must stay missing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HEALTH = ROOT / "tests" / "browser" / "health.html"
SCREEN = ROOT / "tests" / "browser" / "screen360.html"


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
    pytest.fail("Chrome is required for the health browser test")


def _dom(path: Path, case: str, width: int | None = None) -> str:
    url = path.as_uri() + "?case=" + case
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


def test_health_ready_names_each_value_and_links_to_the_panel() -> None:
    dom = _dom(HEALTH, "ready")

    assert 'data-ready="1"' in dom
    assert 'data-state="ready"' in dom
    assert "73 checks" in dom
    assert ">pass<" in dom
    assert "2026-12-14" in dom
    assert ">fresh<" in dom
    assert ">1h old · fresh under 3h<" in dom
    assert "7 windows" in dom
    assert "latest OOS 2026-12-10" in dom
    assert "12 in shortlist" in dom
    assert "saved 2026-12-13" in dom
    assert 'href="#coverage-panel"' in dom
    assert 'href="#calendar-panel"' in dom
    assert 'href="#walkforward-panel"' in dom
    assert 'href="#screen-panel"' in dom
    assert "Open the quality panel." in dom
    assert ">open<" in dom


def test_health_stale_data_is_named_and_not_only_coloured() -> None:
    dom = _dom(HEALTH, "stale")

    assert 'data-tone="warn"' in dom
    assert ">stale<" in dom
    assert ">fresh<" not in dom
    assert "10h old · stale at 3h" in dom


def test_health_empty_state_keeps_every_cell_missing() -> None:
    dom = _dom(HEALTH, "empty")

    assert 'data-state="ready"' in dom
    assert "no report" in dom
    assert ">none<" in dom
    assert "no saved study" in dom
    assert "no saved screen" in dom
    assert 'data-tone="missing"' in dom


def test_health_loading_is_reading_not_an_empty_band() -> None:
    dom = _dom(HEALTH, "loading")

    assert 'data-state="loading"' in dom
    assert dom.count(">reading<") == 4
    assert "Data quality" in dom
    assert "Saved screen" in dom


def test_health_unavailable_keeps_the_other_cells_alive() -> None:
    dom = _dom(HEALTH, "unavailable")

    assert 'data-tone="bad"' in dom
    assert dom.count(">unavailable<") == 2
    assert "73 checks" in dom
    assert "12 in shortlist" not in dom


def test_setup_score_counts_the_saved_facts_and_names_the_first_gap() -> None:
    dom = _dom(HEALTH, "ready")
    assert "5/5" in dom
    assert "setup ready" in dom
    assert "all saved facts pass" in dom

    stale = _dom(HEALTH, "stale")
    assert "4/5" in stale
    assert "setup issues" in stale
    assert "first gap: fresh candle" in stale

    empty = _dom(HEALTH, "empty")
    assert "1/5" in empty
    assert "first gap: quality report" in empty


def test_health_360_has_two_columns_and_no_page_scroll() -> None:
    dom = _dom(HEALTH, "ready", width=360)

    assert 'data-page-scroll="360"' in dom
    assert 'data-columns="2"' in dom
    assert 'href="#screen-panel"' in dom
    assert 'data-score="ok"' in dom
    assert "5/5" in dom


def test_a_full_saved_screen_scrolls_the_table_not_the_page_at_360() -> None:
    dom = _dom(SCREEN, "full", width=360)

    assert 'data-ready="1"' in dom
    assert "12 in shortlist" in dom
    assert "S39–USDT" in dom
    assert 'data-page-scroll="360"' in dom
    page = int(dom.split('data-page-scroll="', 1)[1].split('"', 1)[0])
    table = int(dom.split('data-table-scroll="', 1)[1].split('"', 1)[0])
    client = int(dom.split('data-table-client="', 1)[1].split('"', 1)[0])
    assert page <= 360
    assert table > client
