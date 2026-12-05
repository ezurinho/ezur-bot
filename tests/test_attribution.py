from __future__ import annotations

import os
import subprocess

import pytest

from scripts.check_attribution import check_commits, identity_problems, offending_lines


@pytest.mark.parametrize(
    "line",
    [
        "Co-Authored-By: Codebuff <noreply@codebuff.com>",
        "co-authored-by: CODEBUFF <bot@example.com>",
        "Generated with Codebuff",
        "🤖 Generated with Codebuff",
        "  Generated with Codebuff 🤖",
    ],
)
def test_rechaza_atribucion_de_codebuff(line: str) -> None:
    assert offending_lines(line)


def test_permite_un_asunto_que_menciona_codebuff() -> None:
    assert not offending_lines(
        "Rechaza en local los commits con Co-Authored-By de Codebuff."
    )


def test_permite_un_mensaje_normal() -> None:
    assert not offending_lines(
        "Cierra el hueco que dejaba pasar la línea de generación.\n\n"
        "El hook revisa el mensaje antes de crear el commit."
    )


def test_informa_la_linea_exacta() -> None:
    offences = offending_lines(
        "Asunto del cambio\n\n"
        "Cuerpo.\n"
        "Co-Authored-By: Codebuff <noreply@codebuff.com>\n"
        "Generated with Codebuff\n"
    )

    assert [(offence.number, offence.line) for offence in offences] == [
        (4, "Co-Authored-By: Codebuff <noreply@codebuff.com>"),
        (5, "Generated with Codebuff"),
    ]


@pytest.mark.parametrize(
    "line",
    [
        "Co-authored-by: Someone <someone@example.com>",
        "Co-authored-by: Copilot <copilot@github.com>",
        "Co-authored-by: ezurinho <otra@example.com>",
        "Generated with Cursor",
        "Generated with ChatGPT",
    ],
)
def test_rechaza_otra_persona_o_otra_ia(line: str) -> None:
    assert offending_lines(line)


@pytest.mark.parametrize(
    "line",
    [
        "Co-authored-by: ezurinho <300234059+ezurinho@users.noreply.github.com>",
        "Co-authored-by: ezurinho <ezurinho@users.noreply.github.com>",
    ],
)
def test_permite_el_coautor_de_la_cuenta(line: str) -> None:
    assert not offending_lines(line)


def test_permite_una_linea_que_menciona_la_ia_sin_atribuir() -> None:
    assert not offending_lines(
        "Rechaza en local los commits con Co-Authored-By de Codebuff.\n"
        "El script nombra Cursor y Copilot en su lista de herramientas."
    )


@pytest.mark.parametrize(
    "name,email",
    [
        ("Someone", "300234059+ezurinho@users.noreply.github.com"),
        ("ezurinho", "someone@example.com"),
    ],
)
def test_identidad_ajena(name: str, email: str) -> None:
    assert identity_problems(name, email)


@pytest.mark.parametrize(
    "email",
    [
        "300234059+ezurinho@users.noreply.github.com",
        "ezurinho@users.noreply.github.com",
        "EZURINHO@users.noreply.github.com",
    ],
)
def test_identidad_permitida(email: str) -> None:
    assert not identity_problems("ezurinho", email)


def _repo_commit(tmp_path, name: str, email: str, committer: tuple[str, str] | None = None) -> None:
    env = dict(os.environ)
    if committer:
        env["GIT_COMMITTER_NAME"], env["GIT_COMMITTER_EMAIL"] = committer
    for command in (
        ["git", "init", "-q", "-b", "main"],
        ["git", "config", "user.name", name],
        ["git", "config", "user.email", email],
        ["git", "commit", "-q", "--allow-empty", "-m", "Un cambio\n"],
    ):
        subprocess.run(command, cwd=tmp_path, check=True, capture_output=True, text=True, env=env)


def test_check_commits_rechaza_un_autor_ajeno(tmp_path, monkeypatch) -> None:
    _repo_commit(tmp_path, "Someone", "someone@example.com")
    monkeypatch.chdir(tmp_path)

    problems = check_commits("HEAD")

    assert problems
    assert any("autor:" in problem and "no es ezurinho" in problem for problem in problems)


def test_check_commits_acepta_el_autor_de_la_cuenta(tmp_path, monkeypatch) -> None:
    _repo_commit(tmp_path, "ezurinho", "300234059+ezurinho@users.noreply.github.com")
    monkeypatch.chdir(tmp_path)

    assert check_commits("HEAD") == []


def test_check_commits_rechaza_un_committer_ajeno(tmp_path, monkeypatch) -> None:
    _repo_commit(
        tmp_path,
        "ezurinho",
        "300234059+ezurinho@users.noreply.github.com",
        committer=("Someone", "someone@example.com"),
    )
    monkeypatch.chdir(tmp_path)

    problems = check_commits("HEAD")

    assert problems
    assert any("committer:" in problem and "no es ezurinho" in problem for problem in problems)
    assert not any("autor:" in problem for problem in problems)


def test_check_commits_rechaza_autor_y_committer_ajenos(tmp_path, monkeypatch) -> None:
    _repo_commit(
        tmp_path,
        "Someone",
        "someone@example.com",
        committer=("Someone Else", "else@example.com"),
    )
    monkeypatch.chdir(tmp_path)

    problems = check_commits("HEAD")

    assert any("autor:" in problem for problem in problems)
    assert any("committer:" in problem for problem in problems)


def test_identity_problems_no_lee_el_entorno(monkeypatch) -> None:
    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    # El predicado recibe la propuesta, no la lee: el hook y el job pueden
    # decidirla cada uno con su propio dato.
    assert identity_problems(
        "dependabot[bot]", "49699333+dependabot[bot]@users.noreply.github.com"
    )
    assert not identity_problems(
        "dependabot[bot]",
        "49699333+dependabot[bot]@users.noreply.github.com",
        proposal=True,
    )


def test_check_commits_acepta_un_bot_de_dependencias_en_una_propuesta(
    tmp_path, monkeypatch
) -> None:
    _repo_commit(
        tmp_path,
        "dependabot[bot]",
        "49699333+dependabot[bot]@users.noreply.github.com",
        committer=("GitHub", "noreply@github.com"),
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)

    # La rama por defecto sigue estricta: GitHub como committer vale, el bot no.
    problems = check_commits("HEAD")
    assert any("autor:" in problem for problem in problems)
    assert not any("committer:" in problem for problem in problems)

    monkeypatch.setenv("GITHUB_BASE_REF", "main")
    assert check_commits("HEAD") == []


def test_check_commits_rechaza_a_una_persona_en_una_propuesta(tmp_path, monkeypatch) -> None:
    _repo_commit(
        tmp_path,
        "Someone",
        "someone@example.com",
        committer=("GitHub", "noreply@github.com"),
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_BASE_REF", "main")

    problems = check_commits("HEAD")

    assert any("autor:" in problem for problem in problems)


def test_check_commits_acepta_el_committer_de_la_cuenta(tmp_path, monkeypatch) -> None:
    _repo_commit(
        tmp_path,
        "ezurinho",
        "300234059+ezurinho@users.noreply.github.com",
        committer=("ezurinho", "ezurinho@users.noreply.github.com"),
    )
    monkeypatch.chdir(tmp_path)

    assert check_commits("HEAD") == []
