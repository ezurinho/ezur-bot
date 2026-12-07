from __future__ import annotations

from pathlib import Path

from server.strategy.donchian import DonchianStrategy
from server.strategy.fade import FadeStrategy
from server.strategy.orb import ORBStrategy
from server.strategy.reference import ReferenceStrategy
from server.strategy.trend import TrendStrategy
from server.strategy.zscore import ZScoreStrategy

STRATEGY_DIR = Path(__file__).resolve().parent.parent / "server" / "strategy"
SPANISH_UI_WORDS = (
    "sin validar",
    "Calentamiento",
    "Calentando",
    "Velas",
    "barras",
    "Ruptura",
    "Canal",
    "Banda",
    "Bandas",
    "Sesgo",
    "Esperando",
    "dentro de",
    "cruce",
    "marea",
)


def test_shipped_strategy_names_are_english():
    for strategy in (
        ReferenceStrategy,
        DonchianStrategy,
        ORBStrategy,
        FadeStrategy,
        TrendStrategy,
        ZScoreStrategy,
    ):
        assert strategy.name.endswith("(unvalidated)")
        assert "sin validar" not in strategy.name


def test_strategy_sources_do_not_reintroduce_spanish_ui_text():
    for path in sorted(STRATEGY_DIR.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        for word in SPANISH_UI_WORDS:
            assert word not in source, f"{path.name} contains {word!r}"
