"""User-facing CLI copy is English: help text and the strict diagnostics report."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from server import diagnostics

ROOT = Path(__file__).resolve().parents[1]
MODULES = (
    "backtest",
    "diagnostics",
    "equity",
    "experiments",
    "funnel",
    "paper",
    "promotion",
    "research",
)
SPANISH = (
    "perfil",
    "salida",
    "capital inicial",
    "p. ej",
    "sin base",
    "faltan tablas",
    "revisar",
    "base sqlite",
    "eje que",
    "sin coste",
    "sin evidencia",
    "sin canal",
    "problemas",
    "sin top-5",
    "sin ciclo",
    "experimento",
    "veredicto",
    "cadena",
    "rota",
    "mover",
    "abrir",
    "tope",
    "frenos",
    "rachas",
    "objetivo",
    "salida",
    "neto",
    "cerradas",
    "ganadoras",
    "perdedoras",
    "muestra",
    "cierres",
    "diarios",
    "perfil",
    "soportado",
    "cuadra",
    "operaciones",
    "seleccion",
    "investigacion",
)


@pytest.mark.parametrize("module", MODULES)
def test_help_text_is_english(module: str) -> None:
    done = subprocess.run(
        [sys.executable, "-m", f"server.{module}", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert done.returncode == 0, done.stderr
    text = (done.stdout + done.stderr).lower()
    hits = sorted(word for word in SPANISH if word in text)
    assert not hits, f"server.{module} --help has Spanish: {hits}"


def test_the_empty_ledger_report_is_english(tmp_path, capsys) -> None:
    from server import experiments

    code = experiments.main(["--ledger", str(tmp_path / "none.jsonl")])
    captured = capsys.readouterr()
    assert code == 0
    assert "No experiments recorded." in captured.out
    assert "experimento" not in captured.out.lower()


def test_strict_diagnostics_use_english_labels(tmp_path, capsys) -> None:
    code = diagnostics.main(["--db", str(tmp_path / "missing.db"), "--strict"])
    captured = capsys.readouterr()
    assert code == 1
    assert "review: no database" in captured.err
    assert "sin base" not in captured.err
