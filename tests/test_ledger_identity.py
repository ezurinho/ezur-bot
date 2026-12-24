"""The Ledger identity: ink on paper, a vermilion stamp, a serif hand.

Round 0.3.5 gives ezur bot its own look instead of the shared dark HUD: the
default theme is a warm ink ledger, the day theme is the paper page, and the
"paper only" stamp is part of the shell. These rules are pinned here so a later
stylesheet edit cannot quietly turn the terminal back into a generic dashboard.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")
THEME = (ROOT / "frontend" / "src" / "theme.tsx").read_text(encoding="utf-8")
TOPBAR = (ROOT / "frontend" / "src" / "components" / "TopBar.tsx").read_text(encoding="utf-8")
LOGO = (ROOT / "frontend" / "src" / "components" / "Logo.tsx").read_text(encoding="utf-8")
SIMPLE = (ROOT / "frontend" / "src" / "pages" / "SimpleDashboard.tsx").read_text(encoding="utf-8")


def _luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    channels = [int(value[index : index + 2], 16) / 255 for index in (0, 2, 4)]

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.03928 else ((channel + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(foreground: str, background: str) -> float:
    first, second = _luminance(foreground), _luminance(background)
    high, low = max(first, second), min(first, second)
    return (high + 0.05) / (low + 0.05)


def _tokens(selector: str) -> dict[str, str]:
    pattern = re.escape(selector) + r"\s*\{(.*?)\n\}"
    match = re.search(pattern, CSS, re.DOTALL)
    assert match is not None, f"the {selector} token block is missing"
    return dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", match.group(1)))


def _ledger_tokens() -> dict[str, str]:
    return _tokens(':root:is([data-theme="wraith"], :not([data-theme]))')


def _day_tokens() -> dict[str, str]:
    return _tokens('[data-theme="daylight"]')


def test_the_default_theme_is_the_ink_ledger() -> None:
    tokens = _ledger_tokens()
    assert tokens["--bg"] == "#14110c"
    assert tokens["--panel"] == "#1b1710"
    assert tokens["--text"] == "#f2e9d6"
    assert tokens["--accent"] == "#ec5f33"
    assert tokens["--good"] == "#5cba86"
    assert tokens["--bad"] == "#e86060"


def test_the_day_theme_is_the_paper_page() -> None:
    tokens = _day_tokens()
    assert tokens["--bg"] == "#f3eee1"
    assert tokens["--panel"] == "#fbf8ee"
    assert tokens["--text"] == "#1d1811"
    assert tokens["--accent"] == "#b23a1a"


def test_both_ledger_themes_keep_text_readable_on_every_surface() -> None:
    for name, tokens in (("ink", _ledger_tokens()), ("paper", _day_tokens())):
        for surface in ("--bg", "--panel", "--panel-2", "--panel-3"):
            for ink in ("--text", "--text-dim", "--muted"):
                ratio = _contrast(tokens[ink], tokens[surface])
                assert ratio >= 4.5, f"{name}: {ink} on {surface} is {ratio:.2f}:1"


def test_the_default_theme_writes_titles_in_a_serif_hand() -> None:
    block = CSS[CSS.index(':root:is([data-theme="wraith"], :not([data-theme])) {') :]
    block = block[: block.index("\n}")]
    assert "--font-display:" in block
    assert "serif" in block
    assert ".simple-hero h2" in CSS
    assert "font-family: var(--font-display)" in CSS


def test_the_paper_stamp_is_in_the_shell_and_the_hero() -> None:
    assert ".stamp-badge {" in CSS
    assert "rotate(-1.6deg)" in CSS
    assert 'data-paper-stamp' in TOPBAR
    assert "Paper only" in TOPBAR
    assert 'data-paper-stamp' in SIMPLE
    assert "Paper money only" in SIMPLE


def test_the_logo_is_a_tilted_ledger_seal() -> None:
    assert 'data-logo="ezur"' in LOGO
    assert "rotate(-3 24 24)" in LOGO
    assert "strokeDasharray" in LOGO


def test_the_ledger_motion_respects_reduced_motion() -> None:
    assert "@keyframes ledger-stamp" in CSS
    assert "@keyframes ledger-page-in" in CSS
    assert "@keyframes ledger-card-in" in CSS
    motion = CSS[CSS.index("/* Motion: a short ink settle") :]
    assert "@media (prefers-reduced-motion: no-preference)" in motion
    assert "ledger-stamp" in motion


def test_the_picker_calls_the_default_ledger_and_keeps_the_id() -> None:
    assert 'id: "wraith"' in THEME
    assert 'label: "Ledger"' in THEME
    assert "ink & paper · default" in THEME
    assert 'label: "Day"' in THEME
    assert "paper · office" in THEME


def test_the_paper_test_explains_a_quiet_start() -> None:
    assert "data-paper-goal-wait" in SIMPLE
    assert "waits for a" in SIMPLE
    assert ".home-paper-goal-wait" in CSS
