"""Every process launch in the repo must stay hidden: no console window pops up.

On Windows 11 a console child started without ``CREATE_NO_WINDOW`` opens a
visible Windows Terminal window when the parent has no console. The tests,
tools and scripts here run on the operator's PC, so every ``subprocess`` call
passes ``creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`` and every
Node ``spawn`` passes ``windowsHide: true``.
"""
from __future__ import annotations

import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_PARTS = {"node_modules", "dist", "__pycache__", ".git", ".build", "data", "frontend"}
FUNCS = {"run", "Popen", "call", "check_output", "check_call"}


def _python_files() -> list[Path]:
    files = []
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if any(part in SKIP_PARTS for part in rel.parts):
            continue
        files.append(path)
    return files


def _calls(text: str):
    tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    for i, tok in enumerate(tokens):
        if tok.type != tokenize.NAME or tok.string != "subprocess":
            continue
        if i + 3 >= len(tokens):
            continue
        dot, name, paren = tokens[i + 1], tokens[i + 2], tokens[i + 3]
        if dot.string != "." or name.type != tokenize.NAME or name.string not in FUNCS:
            continue
        if paren.string != "(":
            continue
        depth = 0
        close = None
        for j in range(i + 3, len(tokens)):
            t = tokens[j]
            if t.string == "(":
                depth += 1
            elif t.string == ")":
                depth -= 1
                if depth == 0:
                    close = t
                    break
        if close is None:
            continue
        start = tokens[i].start
        end = close.end
        lines = text.splitlines()
        snippet = "\n".join(lines[start[0] - 1 : end[0]])
        yield start[0], snippet


def test_every_subprocess_call_hides_its_window() -> None:
    problems = []
    for path in _python_files():
        text = path.read_text(encoding="utf-8")
        for line, snippet in _calls(text):
            if "creationflags" in snippet or "CREATE_NO_WINDOW" in snippet:
                continue
            problems.append(f"{path.relative_to(ROOT)}:{line}")
    assert not problems, "subprocess calls without CREATE_NO_WINDOW: " + ", ".join(problems)


def test_no_visible_console_flags_are_used() -> None:
    problems = []
    for path in _python_files():
        if path == Path(__file__).resolve():
            continue
        text = path.read_text(encoding="utf-8")
        for flag in ("CREATE_NEW_CONSOLE", "DETACHED_PROCESS"):
            if flag in text:
                problems.append(f"{path.relative_to(ROOT)}: {flag}")
    assert not problems, "visible or detached console flags: " + ", ".join(problems)


def test_the_node_render_script_hides_its_window() -> None:
    script = (ROOT / "tools" / "render_dashboard.mjs").read_text(encoding="utf-8")
    assert re.search(r"spawn\([^;]*windowsHide:\s*true", script, re.DOTALL)
