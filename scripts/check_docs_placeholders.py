#!/usr/bin/env python3
"""Fail when a documentation placeholder survives into the repository.

The docs were once scrubbed with a placeholder that replaced real URLs and
paths. These tokens are never meaningful: a release note must not point at
`ZPH0Z`, an update example must not point at `mi-servidor`, and a profile path
must use `<profile>`, not a Spanish placeholder.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

TOKENS = ("ZPH0Z", "ZPH5Z", "mi-servidor", "<perfil>")
SELF = Path(__file__).resolve()
SUFFIXES = {
    ".md", ".py", ".ps1", ".iss", ".json", ".ts", ".tsx", ".js", ".jsx", ".mjs",
    ".html", ".css", ".yml", ".yaml", ".txt",
}
SKIP_PREFIXES = (
    "data/",
    "research_engine/runner/out/",
    "research_engine/research/cache/",
)


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        check=True,
        capture_output=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    return [Path(item.decode()) for item in result.stdout.split(b"\0") if item]


def main() -> int:
    found: list[str] = []
    for path in tracked_files():
        if path.suffix.lower() not in SUFFIXES:
            continue
        if path.as_posix().startswith(SKIP_PREFIXES) or path.resolve() == SELF:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        # Split lines only when a token is there: the docs tree is tens of MB
        # and most files carry none of these strings.
        if not any(token in text for token in TOKENS):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for token in TOKENS:
                if token in line:
                    found.append(f"{path}:{number}: {token}: {line.strip()}")
    for item in found:
        print(item)
    if found:
        return 1
    print(f"placeholders: none of {', '.join(TOKENS)} in tracked text files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
