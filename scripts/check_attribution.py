#!/usr/bin/env python3
"""Reject commits that are not from the author of the repository.

It is executed by the `.githooks/commit-msg` hook on the message that is being
writing and the CI job `attribution` on the commits that come into the
branch. The rule lives in AGENTS.md: history was cleaned once, in
contributors only appears ezurinho and neither a third-party author nor an AI attribution
They can come back by accident."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from email.utils import parseaddr
from pathlib import Path

# The name and emails that GitHub associates with the account. The old mail remains
# accepted because it is in the history and is not rewritten.
_ALLOWED_AUTHOR = "ezurinho"
_ALLOWED_EMAILS = frozenset(
    {
        "300234059+ezurinho@users.noreply.github.com",
        "ezurinho@users.noreply.github.com",
    }
)

# Bots that open a dependency pull request. GitHub signs them with the
# `[bot]` account and its noreply email.
_AUTOMATION = frozenset(
    {
        "dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>",
        "renovate[bot] <29139614+renovate[bot]@users.noreply.github.com>",
        "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>",
    }
)

# GitHub signs as a committer a change made from the web and the commit of a
# pull request for dependencies: it is the platform, never a contributor.
_GITHUB_COMMITTER = ("github", "noreply@github.com")

_AI_TOOLS = ("codebuff", "cursor", "copilot", "claude", "chatgpt", "openai", "anthropic")
_ATTRIBUTION_PATTERNS = (
    re.compile(
        r"^\s*(?:🤖\s*)?generated\s+with\s+(?:" + "|".join(_AI_TOOLS) + r")\b",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*co-authored-by\s*:.*\bcodebuff\b", re.IGNORECASE),
)
_COAUTHOR_LINE = re.compile(r"^\s*co-authored-by\s*:\s*(?P<who>.+)$", re.IGNORECASE)


@dataclass(frozen=True)
class Offence:
    number: int
    line: str


def _is_automation(name: str, email: str) -> bool:
    """A dependency bot, not a person: GitHub signs its commits like this."""
    return f"{(name or '').strip()} <{(email or '').strip()}>".lower() in _AUTOMATION


def _is_proposal() -> bool:
    """A pull request: GitHub puts `GITHUB_BASE_REF` to the event.

    In a proposal a dependency bot can be author or committer; a person
    still powerless. The default branch maintains the strict rule."""
    return bool(os.environ.get("GITHUB_BASE_REF", "").strip())


def identity_problems(name: str, email: str, proposal: bool = False) -> list[str]:
    """Problems with a commit identity (author, committer or co-author).

    The name and one of the account emails are valid; any other person
    in `Contributors` is exactly what AGENTS.md prohibits. `proposal` says
    If the commit comes through a pull request: then a dependency bot is fine."""
    who = (name or "").strip()
    mail = (email or "").strip().lower()
    if proposal and _is_automation(who, mail):
        return []
    if who != _ALLOWED_AUTHOR:
        return [f"{who or '(no name)'} <{mail or '(no email)'}> it's not {_ALLOWED_AUTHOR}"]
    if mail not in _ALLOWED_EMAILS:
        return [f"{who} <{mail or '(no email)'}> does not use an email for {_ALLOWED_AUTHOR}"]
    return []


def offending_lines(text: str) -> list[Offence]:
    """Lines of the message that attribute the commit to another person or an AI.

    Covers the two forms that the tool's footer uses: co-author and
    “Generated with <herramienta>” line, and any `Co-authored-by` that is not
    be ezurinho. An issue that mentions the tool without attribution is not
    is rejected."""
    offences: list[Offence] = []
    for number, line in enumerate(text.splitlines(), start=1):
        flagged = any(pattern.search(line) for pattern in _ATTRIBUTION_PATTERNS)
        if not flagged:
            coauthor = _COAUTHOR_LINE.match(line)
            if coauthor:
                name, email = parseaddr(coauthor.group("who"))
                flagged = bool(identity_problems(name, email))
        if flagged:
            offences.append(Offence(number, line.strip()))
    return offences


def _git(*args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def check_commits(revision_range: str) -> list[str]:
    """Author, committer and attribution issues on each commit in the range."""
    problems: list[str] = []
    proposal = _is_proposal()
    for sha in _git("rev-list", revision_range).split():
        raw = _git("show", "-s", "--format=%an%x00%ae%x00%cn%x00%ce%x00%B", sha)
        name, email, committer_name, committer_email, message = raw.split("\x00", 4)
        subject = message.strip().splitlines()[0] if message.strip() else ""
        for problem in identity_problems(name, email, proposal):
            problems.append(f"{sha[:12]} {subject}\n  author: {problem}")
        committer = (committer_name.strip().lower(), committer_email.strip().lower())
        if committer != _GITHUB_COMMITTER:
            for problem in identity_problems(committer_name, committer_email, proposal):
                problems.append(f"{sha[:12]} {subject}\n  committer: {problem}")
        for offence in offending_lines(message):
            problems.append(
                f"{sha[:12]} {subject}\n line{offence.number}: {offence.line}"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--message-file",
        type=Path,
        help="uncommitted commit message (hook commit-msg)",
    )
    source.add_argument(
        "--range",
        dest="revision_range",
        help="rango de git rev-list, por ejemplo origin/master..HEAD",
    )
    source.add_argument(
        "--rev",
        help="revision whose ancestors are revised, for example HEAD",
    )
    args = parser.parse_args(argv)

    try:
        if args.message_file is not None:
            text = args.message_file.read_text(encoding="utf-8", errors="replace")
            problems = [
                f"message: line{offence.number}: {offence.line}"
                for offence in offending_lines(text)
            ]
        else:
            problems = check_commits(args.revision_range or args.rev or "HEAD")
    except (OSError, RuntimeError) as error:
        print(f"MISTAKE:{error}", file=sys.stderr)
        return 2

    if not problems:
        return 0

    print(
        f"MISTAKE:{len(problems)}authorship or attribution issue(s):",
        file=sys.stderr,
    )
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print(
        f"The commit has to be{_ALLOWED_AUTHOR}and without AI attribution"
        "(git commit --amend or git rebase -i) before you continue.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
