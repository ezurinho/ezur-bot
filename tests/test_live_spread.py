"""Spread real: quote de OKX en el coste de ejecución y en el snapshot."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from server.config import ExecutionConfig, Settings
from server.engine import TradingEngine
from server.execution import ExecutionEngine
from server.models import Bar, Quote, Tick
from server.strategy.null_strategy import NullStrategy

SETTINGS = Settings()
SYMBOL = SETTINGS.instruments.primary
SPEC = SETTINGS.instruments.by_symbol(SYMBOL)
STAMP = datetime(2026, 11, 23, 4, 0, tzinfo=timezone.utc)


def _execution(**overrides) -> ExecutionEngine:
    values = {
        "commission_per_unit_side": 0.0,
        "commission_pct_side": 0.0,
        "fee_taker_bps": 0.0,
        "half_spread_bps": 0.07,
        "assumed_fill": "taker",
    }
    values.update(overrides)
    return ExecutionEngine(ExecutionConfig(**values), {SYMBOL: SPEC})


def _bar(close: float = 100.0) -> Bar:
    return Bar(t=STAMP, o=close, h=close + 0.5, l=close - 0.5, c=close, v=1.0)


def test_el_spread_medido_reemplaza_al_configurado_en_el_coste():
    engine = _execution()
    quote = Quote(bid=99.9, ask=100.1, last=100.0)
    engine.set_quotes({SYMBOL: quote})

    half = quote.spread_bps / 2
    contract = SPEC.tick_value / SPEC.tick_size
    expected = contract * 100.0 * half * 1e-4

    assert engine._half_spread_bps(SYMBOL) == pytest.approx(half)
    assert half == pytest.approx(10.0)
    assert engine._fees(SYMBOL, 1, 100.0) == pytest.approx(expected)
    assert engine.round_trip_fee_per_unit(SYMBOL, 100.0) == pytest.approx(expected * 2)


def test_sin_quote_cae_al_half_spread_configurado():
    engine = _execution()
    assert engine._half_spread_bps(SYMBOL) == pytest.approx(0.07)

    engine.set_quotes({SYMBOL: Quote(bid=99.9, ask=100.1)})
    assert engine._half_spread_bps(SYMBOL) == pytest.approx(10.0)

    engine.set_quotes({})
    assert engine._half_spread_bps(SYMBOL) == pytest.approx(0.07)


def test_el_cierre_conserva_el_coste_de_entrada_medido():
    engine = _execution()
    engine.set_quotes({SYMBOL: Quote(bid=99.9, ask=100.1)})
    decision = SimpleNamespace(approved=True, units=1, risk_budget=100.0)
    signal = SimpleNamespace(
        key="spread-1",
        side="long",
        stop_price=99.0,
        target_price=102.0,
    )
    engine.arm(decision, signal, SYMBOL, 100.0, STAMP)
    engine.on_bar({SYMBOL: _bar(100.0)})

    position = engine.position
    assert position is not None
    entry_fees = position.entry_fees
    # El spread se ensancha después de entrar: la entrada no se reescribe.
    engine.set_quotes({SYMBOL: Quote(bid=99.0, ask=101.0)})
    trade = engine.close("manual", price=100.0, when=STAMP)

    assert trade is not None
    assert trade.fees > entry_fees
    assert trade.fees == pytest.approx(
        entry_fees + engine._fees(SYMBOL, position.units, 100.0)
    )


def test_el_snapshot_expone_el_bid_ask_y_el_spread_del_feed(settings, store):
    engine = TradingEngine(
        settings, store, feed=None, strategy=NullStrategy()
    )
    engine._process(
        Tick(
            ts=STAMP,
            bars={SYMBOL: _bar(100.0)},
            quotes={SYMBOL: Quote(bid=99.9, ask=100.1, last=100.0, ts=STAMP)},
        )
    )

    quote = engine.quotes()[SYMBOL]
    assert quote["bid"] == 99.9
    assert quote["ask"] == 100.1
    assert quote["last"] == 100.0
    assert quote["spread_bps"] == pytest.approx(20.0)
    assert engine.execution._half_spread_bps(SYMBOL) == pytest.approx(10.0)


def test_una_vela_sin_quote_vuelve_al_ultimo_cierre(settings, store):
    engine = TradingEngine(
        settings, store, feed=None, strategy=NullStrategy()
    )
    engine._process(
        Tick(
            ts=STAMP,
            bars={SYMBOL: _bar(100.0)},
            quotes={SYMBOL: Quote(bid=99.9, ask=100.1, last=100.0, ts=STAMP)},
        )
    )
    later = STAMP + timedelta(minutes=1)
    engine._process(
        Tick(
            ts=later,
            bars={SYMBOL: Bar(t=later, o=100.0, h=101.0, l=99.0, c=100.5, v=1.0)},
        )
    )

    quote = engine.quotes()[SYMBOL]
    assert quote["bid"] == 100.5
    assert quote["ask"] == 100.5
    assert quote["spread_bps"] is None
    assert engine.execution._half_spread_bps(SYMBOL) == pytest.approx(
        settings.execution.half_spread_bps
    )
