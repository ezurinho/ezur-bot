"""The narrow-width top bar contract in the shipped stylesheet.

The browser walk measures the bar at 1440 and 1280. The rules that keep the
update chip and the theme picker whole on a phone are pinned here: a later
edit may not hide either of them, and the detail that gives up its room is
named so the order of sacrifice stays deliberate.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")


def _narrow_block() -> str:
    start = CSS.index("/* Narrow widths: the top bar keeps the update chip")
    return CSS[start:]


def test_the_narrow_rules_never_hide_the_update_chip_or_the_theme_picker() -> None:
    block = _narrow_block()
    for selector in (".update-chip", ".theme-picker", ".mode-switch", ".version"):
        assert f"{selector} {{ display: none" not in block
        assert f"{selector}, {{ display: none" not in block
    assert not re.search(r"\.update-chip[^{]*\{[^}]*display:\s*none", block, re.DOTALL)
    assert not re.search(r"\.theme-picker[^{]*\{[^}]*display:\s*none", block, re.DOTALL)


def test_the_sacrifice_order_is_written_down() -> None:
    block = _narrow_block()
    for rule in (
        ".top-bar .status-group",
        ".top-bar .badge[data-provider]",
        ".top-bar .equity-group",
        ".top-bar .pnl-group",
        "badge-quality-",
        ".top-bar .brand-text",
        ".top-bar .badge-connection-open",
    ):
        assert rule in block, f"the narrow rules no longer mention {rule}"


def test_the_quiet_online_badge_only_goes_away_below_400() -> None:
    block = _narrow_block()
    match = re.search(
        r"@media\s*\(max-width:\s*400px\)\s*\{(.*?)\n\}", block, re.DOTALL
    )
    assert match is not None
    assert ".top-bar .badge-connection-open" in match.group(1)
    assert "display: none" in match.group(1)
    # The connecting and offline states stay visible: only the open one hides.
    assert ".badge-connection-closed" not in block
    assert ".badge-connection-connecting" not in block
