#!/usr/bin/env python3
"""Rechaza commits que no son del autor del repositorio.

Lo ejecuta el hook `.githooks/commit-msg` sobre el mensaje que se está
escribiendo y el job `attribution` de CI sobre los commits que entran en la
rama. La regla vive en AGENTS.md: el historial se limpió una vez, en
contributors solo aparece ezurinho y ni un autor ajeno ni una atribución de IA
pueden volver por accidente.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from email.utils import parseaddr
from pathlib import Path

# El nombre y los correos que GitHub asocia a la cuenta. El correo viejo queda
# aceptado porque esta en el historial y no se reescribe.
_ALLOWED_AUTHOR = "ezurinho"
_ALLOWED_EMAILS = frozenset(
    {
        "300234059+ezurinho@users.noreply.github.com",
        "ezurinho@users.noreply.github.com",
    }
)

# Los bots que abren un pull request de dependencias. GitHub los firma con la
# cuenta `[bot]` y su correo de noreply.
_AUTOMATION = frozenset(
    {
        "dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>",
        "renovate[bot] <29139614+renovate[bot]@users.noreply.github.com>",
        "github-actions[bot] <41898282+github-actions[bot]@users.noreply.github.com>",
    }
)

# GitHub firma como committer un cambio hecho desde la web y el commit de un
# pull request de dependencias: es la plataforma, nunca un contribuidor.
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
    """Un bot de dependencias, no una persona: GitHub firma sus commits asi."""
    return f"{(name or '').strip()} <{(email or '').strip()}>".lower() in _AUTOMATION


def _is_proposal() -> bool:
    """Un pull request: GitHub le pone `GITHUB_BASE_REF` al evento.

    En una propuesta un bot de dependencias puede autor o committer; una persona
    sigue sin poder. La rama por defecto mantiene la regla estricta.
    """
    return bool(os.environ.get("GITHUB_BASE_REF", "").strip())


def identity_problems(name: str, email: str, proposal: bool = False) -> list[str]:
    """Problemas de una identidad de commit (autor, committer o coautor).

    Vale el nombre y uno de los correos de la cuenta; cualquier otra persona
    en `Contributors` es exactamente lo que AGENTS.md prohíbe. `proposal` dice
    si el commit entra por un pull request: ahí un bot de dependencias vale.
    """
    who = (name or "").strip()
    mail = (email or "").strip().lower()
    if proposal and _is_automation(who, mail):
        return []
    if who != _ALLOWED_AUTHOR:
        return [f"{who or '(sin nombre)'} <{mail or '(sin correo)'}> no es {_ALLOWED_AUTHOR}"]
    if mail not in _ALLOWED_EMAILS:
        return [f"{who} <{mail or '(sin correo)'}> no usa un correo de {_ALLOWED_AUTHOR}"]
    return []


def offending_lines(text: str) -> list[Offence]:
    """Líneas del mensaje que atribuyen el commit a otra persona o a una IA.

    Cubre las dos formas que usa el footer de la herramienta: el coautor y la
    línea «Generated with <herramienta>», y cualquier `Co-authored-by` que no
    sea ezurinho. Un asunto que mencione la herramienta sin ser atribución no
    se rechaza.
    """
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
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout


def check_commits(revision_range: str) -> list[str]:
    """Problemas de autor, committer y de atribución en cada commit del rango."""
    problems: list[str] = []
    proposal = _is_proposal()
    for sha in _git("rev-list", revision_range).split():
        raw = _git("show", "-s", "--format=%an%x00%ae%x00%cn%x00%ce%x00%B", sha)
        name, email, committer_name, committer_email, message = raw.split("\x00", 4)
        subject = message.strip().splitlines()[0] if message.strip() else ""
        for problem in identity_problems(name, email, proposal):
            problems.append(f"{sha[:12]} {subject}\n  autor: {problem}")
        committer = (committer_name.strip().lower(), committer_email.strip().lower())
        if committer != _GITHUB_COMMITTER:
            for problem in identity_problems(committer_name, committer_email, proposal):
                problems.append(f"{sha[:12]} {subject}\n  committer: {problem}")
        for offence in offending_lines(message):
            problems.append(
                f"{sha[:12]} {subject}\n  línea {offence.number}: {offence.line}"
            )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--message-file",
        type=Path,
        help="mensaje de commit sin confirmar (hook commit-msg)",
    )
    source.add_argument(
        "--range",
        dest="revision_range",
        help="rango de git rev-list, por ejemplo origin/master..HEAD",
    )
    source.add_argument(
        "--rev",
        help="revisión cuyos ancestros se revisan, por ejemplo HEAD",
    )
    args = parser.parse_args(argv)

    try:
        if args.message_file is not None:
            text = args.message_file.read_text(encoding="utf-8", errors="replace")
            problems = [
                f"mensaje: línea {offence.number}: {offence.line}"
                for offence in offending_lines(text)
            ]
        else:
            problems = check_commits(args.revision_range or args.rev or "HEAD")
    except (OSError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    if not problems:
        return 0

    print(
        f"ERROR: {len(problems)} problema(s) de autoría o atribución:",
        file=sys.stderr,
    )
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print(
        f"El commit tiene que ser de {_ALLOWED_AUTHOR} y sin atribución de IA "
        "(git commit --amend o git rebase -i) antes de continuar.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
