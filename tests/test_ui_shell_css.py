"""The shell contract: skip link, session ring, focus rings and contrast.

The dashboard is a keyboard-first local app. These rules are easy to lose in a
later stylesheet edit, so they are pinned here next to the other CSS contracts.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")
APP = (ROOT / "frontend" / "src" / "App.tsx").read_text(encoding="utf-8")
TOPBAR = (ROOT / "frontend" / "src" / "components" / "TopBar.tsx").read_text(encoding="utf-8")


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


def _wraith_tokens() -> dict[str, str]:
    match = re.search(
        r':root:is\(\[data-theme="wraith"\],\s*:not\(\[data-theme\]\)\)\s*\{(.*?)\n\}',
        CSS,
        re.DOTALL,
    )
    assert match is not None, "the wraith token block is missing"
    return dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", match.group(1)))


def test_the_shell_has_a_skip_link_and_a_main_target() -> None:
    assert 'className="skip-link" href="#main"' in APP
    assert 'className="app-main" id="main"' in APP
    assert ".skip-link" in CSS
    assert "transform: translateY(-160%)" in CSS
    assert ".skip-link:focus-visible" in CSS


def test_the_top_bar_has_one_page_heading() -> None:
    assert '<h1 className="sr-only">' in TOPBAR
    assert ".sr-only" in CSS


def test_the_session_ring_animates_only_when_motion_is_allowed() -> None:
    assert ".home-ring-arc" in CSS
    assert "stroke-dashoffset" in CSS
    assert "@keyframes home-ring-pulse" in CSS
    reduce_block = CSS[CSS.index("@media (prefers-reduced-motion: reduce)", CSS.index("Round 0.2.65")) :]
    assert ".home-ring-arc" in reduce_block
    assert "transition: none" in reduce_block


def test_fields_keep_a_visible_focus_ring() -> None:
    block = CSS[CSS.index("/* ---- focus rings for fields that hid the outline") :]
    for selector in (
        ".journal-field textarea:focus-visible",
        ".history-search-field input:focus-visible",
        ".sizer-field input:focus-visible",
        ".alerts-thresholds input:focus-visible",
    ):
        assert selector in block
    assert "box-shadow: 0 0 0 2px" in block


def test_touch_targets_do_not_wait_for_double_tap_zoom() -> None:
    assert "touch-action: manipulation" in CSS


def test_the_default_theme_text_is_readable_on_every_surface() -> None:
    tokens = _wraith_tokens()
    for surface in ("--bg", "--panel", "--panel-2", "--panel-3"):
        for ink in ("--text", "--text-dim", "--muted"):
            ratio = _contrast(tokens[ink], tokens[surface])
            assert ratio >= 4.5, f"{ink} on {surface} is {ratio:.2f}:1"
