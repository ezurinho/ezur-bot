"""The README's flags, checked against the CLI this repository ships.

``README.md`` tells the operator to run ``python run.py --profile ...`` and
names ``--allow-remote``. If the entry point renames or drops a flag, the doc
would keep promising a command the binary rejects. This reads every ``--flag``
in the README and requires ``run.build_parser()`` to accept it, without
starting a server or reading a profile.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from run import build_parser  # noqa: E402

FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")


def readme_flags() -> set[str]:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    return set(FLAG.findall(text))


def accepted_flags() -> set[str]:
    parser = build_parser()
    return {option for action in parser._actions for option in action.option_strings}


def test_readme_flags_are_accepted_by_the_entry_point() -> None:
    missing = sorted(readme_flags() - accepted_flags())
    assert not missing, "README names flags run.py rejects: %s" % ", ".join(missing)


def test_the_check_found_the_documented_flags() -> None:
    # A guard against the regex quietly matching nothing after a doc rewrite.
    assert {"--profile", "--allow-remote"} <= readme_flags()
