#!/usr/bin/env python3
"""Fail when docs/README.md misses a doc, links a deleted one or lists it twice."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
INDEX = DOCS / "README.md"


def first_heading(path: Path) -> str:
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()
    return ""


def expected_lines() -> list[str]:
    lines: list[str] = []
    paths = [p for p in sorted(DOCS.glob("*.md")) if p.name != INDEX.name]
    # Research notes and plans have their own sections; a new one that nobody
    # links is a doc nobody finds.
    paths += sorted(DOCS.glob("research/*.md")) + sorted(DOCS.glob("plans/*.md"))
    for path in paths:
        heading = first_heading(path)
        target = path.relative_to(DOCS).as_posix()
        line = f"- [{path.name}]({target})"
        lines.append(line + (f" - {heading}" if heading else ""))
    return lines


def main() -> int:
    current = INDEX.read_text(encoding="utf-8")
    missing = [line for line in expected_lines() if line not in current]
    links = re.findall(r"^\- \[([^\]]+)\]\(([^)]+)\)", current, re.MULTILINE)
    dead = [name for name, target in links if not (DOCS / target).exists()]
    # One entry per file: a second line for the same target is a copy that
    # drifted (the index once held an English and a Spanish line per round).
    duplicates = sorted(
        target
        for target, count in Counter(target for _, target in links).items()
        if count > 1
    )
    if missing or dead or duplicates:
        for line in missing:
            print(f"docs index is missing: {line}")
        for name in dead:
            print(f"docs index links a deleted file: {name}")
        for target in duplicates:
            print(f"docs index lists the same file twice: {target}")
        return 1
    print(f"docs index: {len(links)} docs linked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
