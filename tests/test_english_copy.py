"""The server speaks English.

The rules say English only. This gate reads every string literal in
``server/*.py`` and fails when one looks Spanish.

Two detectors run together, because a word list alone missed strings:
an accent test, and a function-word test. A literal with two or more different
Spanish function words is Spanish, even without an accent. That catches
"la orden no cabe", which the old marker list passed.

A marker list stays for Spanish words that are not English words and carry no
accent: "velas", "parada", "orden". Keep it short. Add a word only when the
other two detectors miss it, and add a test next to it.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "server"

ACCENTS = re.compile(r"[áéíóúñÁÉÍÓÚÑ¿¡]")

FUNCTION_WORDS = frozenset(
    """
    el la los las un una de del al que para con sin por es son esta estan
    su sus mas pero cuando desde hasta durante hay muy se le les lo no
    """.split()
)

MARKERS = re.compile(
    r"\b("
    r"orden|cabe|parada|emergencia|activada|desactivada|velas|racha|permiso|motor|iniciado|detenido|pausado|"
    r"ciclo|estudio|observaciones|iteraciones|corrida|tramo|sello|etiqueta|"
    r"lote|redondeo|saldo|precio|pérdida|ganancia|posición|cartera|"
    r"desviación|entregada|intentos|vencimiento|cuenta|veredicto|riesgo|"
    r"retorno|falta|porque|mientras|donde|después|también|nunca|expirado|"
    r"fallido|seguidos|medido|medidos|midieron|dataset real"
    r")\b",
    re.IGNORECASE,
)


# A file name is not copy: the research document keeps its Spanish name.
ALLOW = ("ESTUDIO-2026-11-24.md",)


def looks_spanish(text: str) -> bool:
    for token in ALLOW:
        text = text.replace(token, "")
    if ACCENTS.search(text):
        return True
    if MARKERS.search(text):
        return True
    words = re.findall(r"[a-záéíóúñ]+", text.lower())
    hits = {word for word in words if word in FUNCTION_WORDS}
    return len(hits) >= 2


def _docstrings(tree: ast.AST) -> set[int]:
    """Ids of the docstring nodes: developer notes, not copy the panel shows."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr):
                value = body[0].value
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    found.add(id(value))
    return found


def _strings(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = _docstrings(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) in docs:
                continue
            yield node.lineno, node.value


def _offenders() -> list[str]:
    found: list[str] = []
    for path in sorted(SERVER.glob("*.py")):
        for line, text in _strings(path):
            if looks_spanish(text):
                first = text.strip().splitlines()[0] if text.strip() else ""
                found.append(f"{path.name}:{line}: {first[:100]}")
    return found


def test_no_spanish_copy_in_the_server() -> None:
    found = _offenders()
    assert not found, "Spanish copy came back:\n" + "\n".join(found)


def test_the_gate_flags_plain_spanish_without_accents() -> None:
    assert looks_spanish("la orden no cabe")


def test_the_gate_flags_a_spanish_refusal() -> None:
    assert looks_spanish("parada de emergencia activada")


def test_the_gate_keeps_english_clean() -> None:
    for text in (
        "the size is below one lot",
        "no fees, no funding",
        "risk 2.0 of the budget",
        "the holdout permit expired",
    ):
        assert not looks_spanish(text), text


def test_a_docstring_is_not_copy() -> None:
    tree = ast.parse('"""Un reloj adelantado no debe inventar rechazos."""\nX = "the order is refused"')
    docs = _docstrings(tree)
    kept = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs
    ]
    assert kept == ["the order is refused"]


def test_installer_ships_english_only() -> None:
    script = (Path(__file__).resolve().parents[1] / "installer" / "ezur.iss").read_text(encoding="utf-8")
    section = script.split("[Languages]", 1)[1].split("\n[", 1)[0]
    assert 'Name: "english"' in section and "Default.isl" in section
    assert "Spanish" not in section and "spanish" not in section
    assert "Desinstalar" not in script
    assert "<html lang=\"en\"" in (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")
