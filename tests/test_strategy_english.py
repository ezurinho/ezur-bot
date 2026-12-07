from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from server.models import Bar, SessionInfo
from server.strategy.base import MarketData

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
    "Disparo",
    "Marea",
    "Verificado",
    "Falta",
    "Pasa",
    "Rechazado",
    "Universo",
    "configuraciones",
    "sin objetivo",
    "desde",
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


def test_reference_payload_has_no_spanish_labels():
    now = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    bars = [
        Bar(
            t=now + timedelta(minutes=index),
            o=100.0 + index,
            h=100.5 + index,
            l=99.5 + index,
            c=100.0 + index,
            v=100,
        )
        for index in range(20)
    ]
    market = MarketData(
        session=SessionInfo(id="2026-01-15:RTH", label="RTH", is_open=True, phase="open"),
        clock=now,
        primary="PRIMARY",
        bars={"PRIMARY": bars},
    )
    payload = ReferenceStrategy({"fast": 3, "slow": 5, "atr_period": 2}).evaluate(market).model_dump_json()
    for word in SPANISH_UI_WORDS:
        assert word not in payload, f"strategy payload contains {word!r}"


def test_strategy_sources_do_not_reintroduce_spanish_ui_text():
    for path in sorted(STRATEGY_DIR.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        for word in SPANISH_UI_WORDS:
            assert word not in source, f"{path.name} contains {word!r}"
