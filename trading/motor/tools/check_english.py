#!/usr/bin/env python3
"""Fail when primary user-facing copy contains Spanish words.

The gate reads the files listed below: the README, the dashboard and the
selection cycle, whose notes and reasons are written into the registry.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The dashboard split moved the copy out of app.js. Read every module so new
# copy in a module is checked by the same gate.
UI_SCRIPTS = sorted(
    # POSIX form: the gate and its test compare these against `app/ui/x.js`
    # on every platform, and Windows would otherwise list backslashes.
    path.relative_to(ROOT).as_posix()
    for path in (ROOT / 'app' / 'ui').glob('*.js')
)
FILES = ['README.md', *UI_SCRIPTS, 'runner/selection_cycle.py',
         'runner/test_runner.py']
STRONG = {'números', 'objetivos', 'senales', 'usuarios', 'ajuste', 'página', 'estrategia', 'configuración', 'mientras', 'gráficos', 'ordenes', 'veces', 'grafico', 'pagina', 'objetivo', 'teclado', 'usuario', 'versión', 'resultados', 'aunque', 'porque', 'guardar', 'archivos', 'configuracion', 'desde', 'numeros', 'señal', 'compra', 'gráfico', 'función', 'precios', 'carreras', 'senal', 'señales', 'ejecución', 'velocidad', 'análisis', 'funcion', 'histórico', 'segun', 'ajustes', 'estrategias', 'número', 'despues', 'páginas', 'carrera', 'resultado', 'seguridad', 'siempre', 'puede', 'también', 'ejecucion', 'cuentas', 'hasta', 'instalación', 'tambien', 'proyecto', 'según', 'numero', 'cuenta', 'después', 'venta', 'paginas', 'órdenes', 'graficos', 'archivo', 'instalacion', 'ventana', 'precio', 'aplicación', 'universo', 'grupo', 'sobre', 'demasiado', 'cortos', 'valida', 'contra', 'primeros'}
WORDS = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")


def findings(text: str) -> list[str]:
    """Return one line per Spanish hit, with its line number and words."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        # Route keys are identifiers, not copy: ignore the key before the colon.
        line = re.sub(r"^\s*[A-Za-z_][A-Za-z0-9_]*:\s*", "", line)
        # A URL is an identifier too: the repository name contains a Spanish
        # word and it is not user copy.
        line = re.sub(r"https?://\S+", " ", line)
        hits = sorted({word.lower() for word in WORDS.findall(line)} & STRONG)
        if hits:
            found.append(f"line {number}: Spanish {', '.join(hits)}: {line.strip()[:100]}")
    return found


def main() -> int:
    failures = []
    for relative in FILES:
        path = ROOT / relative
        if not path.exists():
            continue
        for finding in findings(path.read_text(encoding="utf-8")):
            failures.append(f"{relative}:{finding}")
    if failures:
        print(f"English copy check failed: {len(failures)} finding(s)")
        for finding in failures[:40]:
            print(f"  {finding}")
        return 1
    print(f"English copy check: {len(FILES)} file(s) clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
