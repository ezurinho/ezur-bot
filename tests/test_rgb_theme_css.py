"""The RGB theme contract in the shipped stylesheet.

The browser walk proves the hue moves; this test pins the rules that make it
real: a registered number property, the keyframes, the accent and title reading
that hue, no gradients, and a frozen value under reduce-motion.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")


def _rgb_theme_block() -> str:
    start = CSS.index('@property --ez-hue')
    return CSS[start:]


def test_hue_is_a_registered_number_property() -> None:
    block = _rgb_theme_block()
    match = re.search(r"@property\s+--ez-hue\s*\{(.*?)\}", block, re.DOTALL)
    assert match is not None
    assert re.search(r'syntax:\s*"<number>"', match.group(1))
    assert "inherits: true" in match.group(1)


def test_theme_animates_the_hue_and_uses_it_for_accent_and_title() -> None:
    block = _rgb_theme_block()
    assert re.search(r"@keyframes\s+ez-rgb-hue", block)
    theme = re.search(r':root\[data-theme="rgb"\]\s*\{(.*?)\n\}', block, re.DOTALL)
    assert theme is not None
    assert re.search(r"animation:\s*ez-rgb-hue\b", theme.group(1))
    assert re.search(r"--accent:\s*hsl\(var\(--ez-hue\)", theme.group(1))
    assert re.search(r"--accent-2:\s*hsl\(calc\(var\(--ez-hue\)", theme.group(1))
    title = re.search(r':root\[data-theme="rgb"\]\s+\.brand-name\s*\{(.*?)\}', block, re.DOTALL)
    assert title is not None
    assert "hsl(var(--ez-hue)" in title.group(1)
    assert "--glow-accent: none" in theme.group(1)


def test_no_gradients_in_the_rgb_skin() -> None:
    block = _rgb_theme_block()
    assert "gradient(" not in block.lower()


def test_reduce_motion_freezes_the_hue() -> None:
    block = _rgb_theme_block()
    match = re.search(
        r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{\s*:root\[data-theme=\"rgb\"\]\s*\{(.*?)\}",
        block,
        re.DOTALL,
    )
    assert match is not None
    body = match.group(1)
    assert "animation: none" in body
    assert "--ez-hue: 190" in body


def test_theme_picker_is_not_hidden_on_laptop_widths() -> None:
    narrow = re.search(r"@media\s*\(max-width:\s*1500px\)\s*\{(.*?)\n\}", CSS, re.DOTALL)
    assert narrow is not None
    # The picker stays reachable; the clock, price and session still hide.
    assert ".top-bar .theme-picker" in narrow.group(1)
    hide_block = re.search(r"\.top-bar \.price-flash,\s*\.top-bar \.session-group,\s*\.top-bar \.hud-clock\s*\{(.*?)\}", narrow.group(1), re.DOTALL)
    assert hide_block is not None
    assert "theme-picker" not in hide_block.group(1)
