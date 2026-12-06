"""Coste de ejecución: slippage por tamaño y funding de perpetuos."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from server.config import ExecutionConfig, Settings
from server.execution import ExecutionEngine
from server.models import Bar, Order

SETTINGS = Settings()
SYMBOL = SETTINGS.instruments.primary
SPEC = SETTINGS.instruments.by_symbol(SYMBOL)


def _engine(**overrides) -> ExecutionEngine:
    return ExecutionEngine(ExecutionConfig(**overrides), {SYMBOL: SPEC})


def test_el_slippage_crece_con_el_tamano_y_respeta_el_tope():
    engine = _engine(
        slippage_ticks=1,
        max_slippage_ticks=5,
        slippage_ticks_per_100_units=1.0,
    )

    assert engine._slippage_ticks(0) == 1.0
    assert engine._slippage_ticks(100) == 2.0
    assert engine._slippage_ticks(10_000) == 5.0


def test_el_rechazo_por_hueco_mide_el_mismo_slippage_que_el_fill():
    """Un pedido grande no puede abrir mas alla de su propio objetivo.

    El rechazo medía el hueco con el slippage base e ignoraba el de tamaño, así
    que el fill real caía por encima del target y la posición nacía con el
    objetivo ya pasado: una pérdida que el modelo apuntaba como acierto.
    """
    engine = _engine(
        slippage_ticks=1,
        max_slippage_ticks=20,
        slippage_ticks_per_100_units=1.0,
        fill_model="next_open",
    )
    tick = SPEC.tick_size
    open_price = 1000.0
    order = Order(
        id="probe",
        symbol=SYMBOL,
        side="long",
        units=1000,
        price=open_price,
        created_ts=datetime.now(timezone.utc),
        stop_price=open_price - 50 * tick,
        target_price=open_price + 2 * tick,
        risk_budget=0.0,
    )
    engine.orders.append(order)

    events = engine.on_bar({
        SYMBOL: Bar(t=datetime.now(timezone.utc), o=open_price, h=open_price + tick,
                    l=open_price - tick, c=open_price, v=1.0)
    })

    reasons = [event.reason for event in events if event.type == "cancel"]
    assert "gap_through_target" in reasons
    assert engine.position is None


def test_el_largo_paga_funding_en_cada_frontera_de_8h():
    engine = _engine(funding="real_timestamps", funding_rate_bps_8h=1.0)
    opened = datetime(2026, 11, 26, 7, 0, tzinfo=timezone.utc)
    position = SimpleNamespace(
        symbol=SYMBOL, side="long", units=1, entry_price=100.0, opened_ts=opened
    )

    funding = engine._funding(position, opened + timedelta(hours=10), 100.0)

    contract = SPEC.tick_value / SPEC.tick_size
    expected = -(1 * contract * 100.0) * 1.0 * 1e-4 * 2  # 08:00 y 16:00
    assert funding == pytest.approx(expected)


def test_el_corto_cobra_el_mismo_funding():
    engine = _engine(funding="real_timestamps", funding_rate_bps_8h=1.0)
    opened = datetime(2026, 11, 26, 7, 0, tzinfo=timezone.utc)
    position = SimpleNamespace(
        symbol=SYMBOL, side="short", units=1, entry_price=100.0, opened_ts=opened
    )

    assert engine._funding(position, opened + timedelta(hours=10), 100.0) > 0


def test_sin_fronteras_cruzadas_o_sin_tasa_no_hay_funding():
    engine = _engine(funding="real_timestamps", funding_rate_bps_8h=1.0)
    opened = datetime(2026, 11, 26, 9, 0, tzinfo=timezone.utc)
    position = SimpleNamespace(
        symbol=SYMBOL, side="long", units=1, entry_price=100.0, opened_ts=opened
    )

    assert engine._funding(position, opened + timedelta(hours=2), 100.0) == 0.0

    zero = _engine(funding="none")
    assert zero._funding(position, opened + timedelta(days=1), 100.0) == 0.0
