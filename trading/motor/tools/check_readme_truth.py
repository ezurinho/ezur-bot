"""Compare README flags, commands and version with the shipped CLIs.

The check runs each documented Python entry point with --help, reads the flags
that argparse actually accepts, and fails when the README names an unknown flag
or omits an accepted one. It also checks every fenced python command points at a
real script, and that the release version in the README and the server match
.github/version.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
VERSION_FILE = ROOT / ".github" / "version"
ENTRY_POINTS = (
    "app/server.py",
    "runner/run_strategy.py",
    "runner/reproduce.py",
    "runner/verify_all.py",
)
FLAG = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]*")


def run_help(script: str) -> str:
    result = subprocess.run(
        [sys.executable, script, "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"{script} --help exited {result.returncode}: "
            f"{(result.stderr or result.stdout).strip()}"
        )
    return result.stdout + result.stderr


def accepted_flags(script: str) -> set[str]:
    return set(FLAG.findall(run_help(script)))


def readme_text() -> str:
    return README.read_text(encoding="utf-8")


def readme_flags(text: str) -> set[str]:
    return set(FLAG.findall(text))


def fenced_python_commands(text: str) -> list[str]:
    commands: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence and stripped.startswith("python "):
            commands.append(stripped)
    return commands


def version_checks() -> list[str]:
    version = VERSION_FILE.read_text(encoding="utf-8").strip()
    result = subprocess.run(
        [sys.executable, "app/server.py", "--version"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode != 0:
        return [f"app/server.py --version exited {result.returncode}"]
    printed = (result.stdout + result.stderr).strip()
    errors = []
    if version not in printed:
        errors.append(f"--version prints {printed!r}, not {version!r}")
    text = readme_text()
    for label, pattern in (
        ("release", rf"Release {re.escape(version)}\b"),
        ("registry asset", rf"MotorIA-{re.escape(version)}-windows-x64\.zip"),
    ):
        if not re.search(pattern, text):
            errors.append(f"README does not name version {version} in the {label}")
    return errors


def main() -> int:
    accepted: set[str] = set()
    errors: list[str] = []
    for script in ENTRY_POINTS:
        try:
            accepted |= accepted_flags(script)
        except Exception as error:  # noqa: BLE001 - report the child failure
            errors.append(str(error))

    text = readme_text()
    named = readme_flags(text)
    if not named:
        errors.append("README names no flags; the check would pass vacuously")
    extra = sorted(named - accepted)
    missing = sorted(accepted - named)
    if extra:
        errors.append("README names flags the CLIs reject: " + ", ".join(extra))
    if missing:
        errors.append("README misses flags the CLIs accept: " + ", ".join(missing))

    for command in fenced_python_commands(text):
        tokens = command.split()
        scripts = [t for t in tokens[1:] if t.endswith(".py")]
        if not scripts:
            errors.append(f"README command has no python script: {command}")
            continue
        for script in scripts:
            if not (ROOT / script).is_file():
                errors.append(f"README runs a missing script: {script}")
        for flag in FLAG.findall(command):
            if flag not in accepted:
                errors.append(f"README command uses an unknown flag: {flag}")

    errors.extend(version_checks())

    if errors:
        for error in errors:
            print(f"readme-truth: {error}")
        return 1
    print(
        f"readme-truth: {len(named)} README flags and "
        f"{len(ENTRY_POINTS)} commands match; version is current"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
