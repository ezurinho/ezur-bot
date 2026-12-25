#!/usr/bin/env python3
"""Compare README flags, commands and version with the shipped entry points.

The check runs the real ``--help`` and ``--version`` commands. It does not read
the parser source, so a flag that exists only in code or only in the README is
reported. Both the server entry point and the desktop launcher are covered.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ENTRYPOINTS = ("run.py", "desktop.py")
FLAG = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")
HELP_FLAG = re.compile(r"^\s+(?:-[A-Za-z],\s+)?(--[a-z][a-z0-9-]*)", re.MULTILINE)
VERSION = re.compile(r"(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")
COMMAND = re.compile(r"(?:^|\s)python\s+(run|desktop)\.py(?=\s|$)(.*)")


def run_entry(entry: str, *args: str) -> str:
    result = subprocess.run(
        [sys.executable, entry, *args],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=30,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise RuntimeError(f"{entry} {' '.join(args)} exited {result.returncode}")
    return result.stdout


def accepted_flags(entry: str) -> set[str]:
    text = run_entry(entry, "--help")
    return set(HELP_FLAG.findall(text))


def readme_flags(text: str) -> set[str]:
    return set(FLAG.findall(text))


def readme_version() -> str:
    output = run_entry("run.py", "--version")
    match = VERSION.search(output)
    if match is None:
        raise RuntimeError(f"run.py --version printed no version: {output!r}")
    return match.group(1)


def command_flags(text: str) -> list[tuple[str, set[str]]]:
    found: list[tuple[str, set[str]]] = []
    for line in text.splitlines():
        match = COMMAND.search(line)
        if match is None:
            continue
        entry = f"{match.group(1)}.py"
        try:
            words = shlex.split(match.group(2))
        except ValueError:
            continue
        found.append((entry, {word for word in words if word.startswith("--")}))
    return found


def main() -> int:
    text = README.read_text(encoding="utf-8")
    documented = readme_flags(text)
    accepted = {entry: accepted_flags(entry) for entry in ENTRYPOINTS}
    errors: list[str] = []

    unknown = sorted(documented - set().union(*accepted.values()))
    if unknown:
        errors.append("README names flags no entry point accepts: " + ", ".join(unknown))

    for entry in ENTRYPOINTS:
        missing = sorted(accepted[entry] - documented)
        if missing:
            errors.append(f"README does not name {entry} flags: " + ", ".join(missing))

    for entry, flags in command_flags(text):
        rejected = sorted(flags - accepted[entry])
        if rejected:
            errors.append(f"README command for {entry} uses rejected flags: " + ", ".join(rejected))

    version = readme_version()
    # The Inno Setup output name is an example build path, not a claim about
    # the shipped download; tests/test_release_version.py checks that one.
    text_for_version = re.sub(r"ezur-setup-\d+\.\d+\.\d+\.exe", "ezur-setup.exe", text)
    # Research note file names carry the round version (round-0.2.69.md,
    # round-0.2.69-preregistration.md, round-0.2.69-report.json): they are file
    # names, not version claims.
    text_for_version = re.sub(
        r"round-\d+\.\d+\.\d+(?:-[a-z0-9]+)*\.(?:md|json)", "round.md", text_for_version
    )
    documented_versions = set(VERSION.findall(text_for_version))
    wrong = sorted(documented_versions - {version})
    if not documented_versions:
        errors.append("README names no version")
    if wrong:
        errors.append(f"README versions differ from run.py --version ({version}): " + ", ".join(wrong))

    if errors:
        print("README truth check failed:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print(
        f"README truth check: {len(documented)} flags, "
        f"{len(command_flags(text))} commands, version {version}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
