"""README/CLI agreement: every --flag the README names must be accepted.

The README documents commands the runner and the registry accept. A flag that
drifts out of the parser, or one typed only in the README, fails here instead
of in the user's hands. The check parses each script's argparse declarations
with `ast`, so it does not need the dependencies or a running server.
"""

from __future__ import annotations

import ast
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = (
    "app/server.py",
    "runner/run_strategy.py",
    "runner/reproduce.py",
    "runner/run_universe.py",
    "runner/verify_all.py",
    "runner/verify_registry.py",
)
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")


def parser_flags(path: Path) -> set[str]:
    """Every option string passed to argparse's add_argument in one script."""
    # argparse adds --help unless add_help=False, and no script disables it.
    found: set[str] = {"--help"}
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if not isinstance(func, ast.Attribute) or func.attr != "add_argument":
            continue
        for arg in node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                for part in arg.value.split("/"):
                    if part.startswith("-"):
                        found.add(part)
    return found


def readme_text() -> str:
    return (ROOT / "README.md").read_text(encoding="utf-8")


class ReadmeFlagTest(unittest.TestCase):
    def test_readme_flags_exist_in_a_parser(self) -> None:
        accepted: set[str] = set()
        for rel in SCRIPTS:
            accepted |= parser_flags(ROOT / rel)
        named = set(FLAG.findall(readme_text()))
        self.assertTrue(named, "README names no flags; the check would pass vacuously")
        missing = sorted(named - accepted)
        self.assertEqual(missing, [], f"README flags no script accepts: {missing}")

    def test_readme_commands_point_at_real_scripts(self) -> None:
        for line in readme_text().splitlines():
            stripped = line.strip()
            if not stripped.startswith("python "):
                continue
            for token in stripped.split()[1:]:
                if token.endswith(".py"):
                    self.assertTrue(
                        (ROOT / token).is_file(),
                        f"README runs a missing script: {token}",
                    )


if __name__ == "__main__":
    unittest.main()
