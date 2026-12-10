"""Every rejection the panel shows is English and reads as a sentence."""

from __future__ import annotations

from pathlib import Path

from server.models import PortfolioState
from server.risk import RiskManager
from tests.conftest import NOW

ROOT = Path(__file__).resolve().parents[1]
SPANISH = ("racha", "por debajo", "por encima", "menos de un lote", "redondeo")


def _portfolio(**overrides) -> PortfolioState:
    payload = dict(
        equity=25000.0,
        last_price=100.0,
        daily_pnl=0.0,
        daily_trades=0,
        consecutive_losses=0,
        emergency=False,
        has_open_position=False,
        has_pending_order=False,
    )
    payload.update(overrides)
    return PortfolioState(**payload)


def _decide(settings, signal, portfolio, fee_per_unit=0.0):
    return RiskManager(settings.risk).evaluate(
        signal,
        portfolio,
        settings.instruments.by_symbol(settings.instruments.primary),
        clock=NOW,
        timezone_name="UTC",
        fee_per_unit=fee_per_unit,
    )


def _assert_english(text: str) -> None:
    for word in SPANISH:
        assert word not in text.lower(), text


def test_a_size_under_one_lot_says_so_in_english(settings, signal_long):
    decision = _decide(settings, signal_long, _portfolio(equity=50.0))
    assert decision.code == "size_below_minimum"
    assert "below one lot" in decision.message
    _assert_english(decision.message)


def test_the_size_message_keeps_a_space_before_the_brake(settings, signal_long):
    settings.risk.soft_brakes = True
    settings.risk.no_trade_after_consecutive_losses = 3
    settings.risk.max_units_per_trade = 3
    settings.instruments.by_symbol(settings.instruments.primary).lot_size = 5
    decision = _decide(settings, signal_long, _portfolio(consecutive_losses=3))
    assert decision.code == "size_below_minimum"
    assert " with the brake at " in decision.message
    _assert_english(decision.message)


def test_the_min_notional_message_has_spaces_around_the_numbers(settings, signal_long):
    instrument = settings.instruments.by_symbol(settings.instruments.primary)
    instrument.lot_size = 2
    instrument.contract_size = 2
    instrument.min_notional = 900
    decision = _decide(settings, signal_long, _portfolio())
    assert decision.code == "below_min_notional"
    assert " is below the minimum " in decision.message
    _assert_english(decision.message)


def test_a_stop_on_the_wrong_side_names_the_side_in_english(settings, signal_long):
    # A long stop above the entry is on the winning side: the ledger would read
    # the first candle as a loss it never took.
    signal = signal_long.model_copy(update={"stop_price": 100.5})
    decision = _decide(settings, signal, _portfolio())
    assert decision.code == "invalid_stop_side"
    assert "below the entry" in decision.message
    _assert_english(decision.message)


def test_a_soft_brake_names_the_streak_in_english(settings, signal_long):
    settings.risk.soft_brakes = True
    settings.risk.no_trade_after_consecutive_losses = 3
    decision = _decide(settings, signal_long, _portfolio(consecutive_losses=3))
    assert decision.approved is True
    assert "loss streak 3" in decision.message
    _assert_english(decision.message)


def test_the_risk_module_carries_no_spanish_copy():
    source = (ROOT / "server" / "risk.py").read_text()
    for word in SPANISH:
        assert word not in source.lower(), word
