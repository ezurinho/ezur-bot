"""The shipped frontend source is English, including the small footers."""

import re
from pathlib import Path

BANNED = re.compile(
    r"\b(abrir|mover|experimento|experimentos|operativa|bloqueado|"
    r"determinista|ventana|tope|frenos|rachas|cuenta|totales|fallan|puertas|curva|ayes|fiables|"
    r"emergencia|medir|yesmbolo|reheats|parado|vigilando|transaccion|transacción|"
    r"objetivo|salida|neto|cerradas|ganadoras|perdedoras|largo|corto|"
    r"muestra|cierres|diarios|perfil|soportado|cuadra|cuadran|vuelve|"
    r"arrancar|ejecuta|operaciones|precio|inicial)\b",
    re.IGNORECASE,
)


def test_frontend_copy_has_no_spanish_words() -> None:
    root = Path(__file__).resolve().parents[1] / "frontend" / "src"
    hits = []
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".ts", ".tsx"} or "__tests__" in path.parts:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            match = BANNED.search(line)
            if match:
                hits.append(f"{path.relative_to(root)}:{number}: {match.group(0)}")
    assert not hits, "Spanish in shipped frontend copy:\n" + "\n".join(hits)
