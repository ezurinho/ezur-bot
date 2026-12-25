"""The Midnight Atelier identity: ink-blue paper, brass foil, a vermilion stamp, a serif hand.

Round 0.3.5 gave ezur bot its own look instead of the shared dark HUD; round
0.3.9 lifts it into the Midnight Atelier: midnight ink-blue surfaces, parchment
ink, a brass accent, a violet data accent, Sitka and Bahnschrift type, ruled
ledger sheets, brass corner marks and a wax-seal status dot. These rules are
pinned here so a later stylesheet edit cannot quietly turn the terminal back
into a generic dashboard.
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


def test_the_default_theme_is_the_midnight_ledger() -> None:
    tokens = _ledger_tokens()
    assert tokens["--bg"] == "#0b0e17"
    assert tokens["--panel"] == "#111624"
    assert tokens["--text"] == "#f4ecd8"
    assert tokens["--accent"] == "#e8b45a"
    assert tokens["--violet"] == "#9b8cff"
    assert tokens["--good"] == "#5fd0a0"
    assert tokens["--bad"] == "#ff6b57"
    assert tokens["--stamp"] == "#ff6b57"


def test_the_day_theme_is_the_paper_page() -> None:
    tokens = _day_tokens()
    assert tokens["--bg"] == "#f6f1e4"
    assert tokens["--panel"] == "#fffdf6"
    assert tokens["--text"] == "#1a1a24"
    assert tokens["--accent"] == "#8a5a00"


def test_both_ledger_themes_keep_text_readable_on_every_surface() -> None:
    for name, tokens in (("ink", _ledger_tokens()), ("paper", _day_tokens())):
        for surface in ("--bg", "--panel", "--panel-2", "--panel-3"):
            for ink in ("--text", "--text-dim", "--muted"):
                ratio = _contrast(tokens[ink], tokens[surface])
                assert ratio >= 4.5, f"{name}: {ink} on {surface} is {ratio:.2f}:1"


def test_every_theme_has_its_own_palette_and_none_is_basic_green() -> None:
    for theme in ("wraith", "hud", "aurora", "ember", "matrix", "daylight"):
        tokens = _tokens(f'[data-theme="{theme}"]')
        assert tokens["--accent"], theme
        assert tokens["--bg"], theme
        block = re.search(re.escape(f'[data-theme="{theme}"]') + r"\s*\{(.*?)\n\}", CSS, re.DOTALL)
        assert block is not None, theme
        assert "--radius: 12px;" in block.group(1), theme
    assert _tokens('[data-theme="hud"]')["--accent"] == "#ff8a5c"
    assert _tokens('[data-theme="matrix"]')["--accent"] == "#45e0b8"
    assert _tokens('[data-theme="aurora"]')["--accent"] == "#b98cff"
    assert _tokens('[data-theme="ember"]')["--accent"] == "#ffa24d"


def test_the_default_theme_writes_titles_in_a_serif_hand() -> None:
    block = CSS[CSS.index(':root:is([data-theme="wraith"], :not([data-theme])) {') :]
    block = block[: block.index("\n}")]
    assert "--font-display:" in block
    assert "Sitka Display" in block
    assert "serif" in block
    assert '"Bahnschrift"' in block
    assert ".simple-hero h2" in CSS
    assert "font-family: var(--font-display)" in CSS


def test_the_atelier_layer_adds_ruled_sheets_corner_marks_and_a_wax_seal() -> None:
    layer = CSS[CSS.index("Round 0.3.9 — Midnight Atelier Ledger") :]
    assert ".card::after" in layer
    assert ".simple-card::before" in layer
    assert "left top / 12px 1px no-repeat" in layer
    assert ".led-running" in layer
    assert "atelier-seal-pulse" in layer
    assert "atelier-rise" in layer
    assert "atelier-page-in" in layer
    assert "repeating-linear-gradient(to bottom, transparent 0 31px" in layer
    assert ".mode-simple .home-v2 .simple-hero" in layer
    assert "@media (prefers-reduced-motion: reduce)" in layer


def test_the_paper_stamp_is_in_the_shell_and_the_hero() -> None:
    assert ".stamp-badge {" in CSS
    assert "rotate(-2deg)" in CSS
    assert 'data-paper-stamp' in TOPBAR
    assert "Paper only" in TOPBAR
    assert 'data-paper-stamp' in SIMPLE
    assert "Paper money only" in SIMPLE


def test_the_logo_is_a_tilted_ledger_seal() -> None:
    assert 'data-logo="ezur"' in LOGO
    assert "rotate(-3 24 24)" in LOGO
    assert "strokeDasharray" in LOGO
    assert "var(--accent" in LOGO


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
    assert "midnight & brass · default" in THEME
    assert 'label: "Day"' in THEME
    assert "paper · office" in THEME
    assert 'label: "Deep Sea"' in THEME
    assert 'label: "Phosphor"' in THEME


def test_the_paper_test_explains_a_quiet_start() -> None:
    assert "data-paper-goal-wait" in SIMPLE
    assert "waits for a" in SIMPLE
    assert ".home-paper-goal-wait" in CSS
