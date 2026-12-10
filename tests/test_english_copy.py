"""The server speaks English.

The rules say English only. This gate reads every string literal in
``server/*.py`` and fails when one carries a Spanish word or an accent. The
marker list is short and explicit on purpose: a broad language detector would
trip on English words like "no" or "son" and the gate would stop being useful.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "server"

ACCENTS = re.compile(r"[áéíóúñ¿¡]", re.IGNORECASE)
MARKERS = re.compile(
    r"\b("
    r"racha|permiso|ciclo|señal|estudio|observaciones|iteraciones|corrida|tramo|"
    r"sello|cadena|etiqueta|lote|redondeo|saldo|precio|vela|pérdida|ganancia|"
    r"posición|cartera|cierre|apertura|desviación|entregada|intentos|vencimiento|"
    r"cuenta|veredicto|riesgo|retorno|falta|debe|tiene|hay|está|están|porque|"
    r"cuando|mientras|donde|desde|hasta|antes|después|durante|también|nunca|"
    r"distingue|expirado|fallido|seguidos|medido|medidos|midieron"
    r")\b",
    re.IGNORECASE,
)


# A file name is not copy: this document keeps its Spanish name.
ALLOW = ("ESTUDIO-2026-11-24.md",)


def _strings(path: Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value


def _offenders() -> list[str]:
    found: list[str] = []
    for path in sorted(SERVER.glob("*.py")):
        for line, text in _strings(path):
            for token in ALLOW:
                text = text.replace(token, "")
            if ACCENTS.search(text) or MARKERS.search(text):
                found.append(f"{path.name}:{line}: {text.strip().splitlines()[0][:100]}")
    return found


def test_no_spanish_copy_in_the_server():
    found = _offenders()
    assert not found, "Spanish copy came back:\n" + "\n".join(found)


def test_the_gate_sees_a_known_spanish_string():
    """A gate that cannot fail is not a gate."""
    assert ACCENTS.search("el permiso") or MARKERS.search("el permiso")
