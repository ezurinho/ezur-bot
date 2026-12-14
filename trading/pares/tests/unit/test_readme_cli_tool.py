"""The README/CLI gate must read the rich help on every platform."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "check_readme_cli", ROOT / "tools" / "check_readme_cli.py"
)
assert SPEC is not None and SPEC.loader is not None
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)


def test_help_text_reads_utf8_box_drawing_from_a_pipe() -> None:
    # A redirected child on Windows used to be decoded with cp1252: the box
    # character raised in the reader thread, stdout became None, and the gate
    # crashed with a TypeError instead of comparing the README.
    text = tool.help_text(sys.executable, "-c", "print('\\u2502 ok')")
    assert "\u2502 ok" in text
