"""Sizing modes of the risk manager: vol target, Kelly, short factor, leverage cap."""

from __future__ import annotations

import pytest

from server.models import PortfolioState
from server.risk import RiskManager, kelly_pct
from server.strategy.base import Signal
from tests.conftest import NOW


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


def _signal(side: str = "long") -> Signal:
    if side == "long":
        return Signal(
            key="k",
            side="long",
            reason="test",
            ts=NOW,
            stop_price=99.5,
            target_price=102.25,
        )
    return Signal(
        key="k",
        side="short",
        reason="test",
        ts=NOW,
        stop_price=100.5,
        target_price=97.75,
    )


def _evaluate(settings, signal, portfolio, **kwargs):
    manager = RiskManager(settings.risk)
    instrument = settings.instruments.by_symbol(settings.instruments.primary)
    return manager.evaluate(
        signal,
        portfolio,
        instrument,
        clock=NOW,
        timezone_name=settings.instruments.template_for(instrument.symbol).timezone,
        **kwargs,
    )


def test_kelly_pct_matches_the_formula() -> None:
    # 60% wins at +2R and 40% losses at -1R: f* = 0.6 - 0.4 / 2 = 0.4 -> 40%.
    assert kelly_pct([2.0] * 6 + [-1.0] * 4) == pytest.approx(40.0)


def test_kelly_pct_without_wins_is_zero_and_without_losses_is_none() -> None:
    assert kelly_pct([-1.0, -0.5]) == 0.0
    assert kelly_pct([1.0, 2.0]) is None
    assert kelly_pct([]) is None


def test_vol_target_scales_the_budget(settings) -> None:
    settings.risk.sizing = "vol_target"
    settings.risk.target_vol_annual = 0.30
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_units_per_trade = 100000
    decision = _evaluate(settings, _signal("long"), _portfolio(), realized_vol_annual=0.60)
    assert decision.approved is True
    assert decision.risk_budget == pytest.approx(125.0)
    assert decision.units == 125
    assert "vol target 0.50x" in decision.message


def test_vol_target_clamps_to_the_bounds(settings) -> None:
    settings.risk.sizing = "vol_target"
    settings.risk.target_vol_annual = 0.30
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_units_per_trade = 100000
    calm = _evaluate(settings, _signal("long"), _portfolio(), realized_vol_annual=0.01)
    loud = _evaluate(settings, _signal("long"), _portfolio(), realized_vol_annual=10.0)
    assert calm.risk_budget == pytest.approx(500.0)
    assert loud.risk_budget == pytest.approx(62.5)
    assert "vol target 2.00x" in calm.message
    assert "vol target 0.25x" in loud.message


def test_vol_target_without_vol_keeps_the_fixed_percent(settings) -> None:
    settings.risk.sizing = "vol_target"
    settings.risk.target_vol_annual = 0.30
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_units_per_trade = 100000
    decision = _evaluate(settings, _signal("long"), _portfolio(), realized_vol_annual=None)
    assert decision.risk_budget == pytest.approx(250.0)
    assert decision.message == ""


def test_kelly_sizes_from_the_closed_book(settings) -> None:
    settings.risk.sizing = "kelly"
    settings.risk.kelly_fraction = 0.5
    settings.risk.kelly_min_trades = 20
    settings.risk.max_units_per_trade = 100000
    closed = [2.0] * 12 + [-1.0] * 8
    decision = _evaluate(settings, _signal("long"), _portfolio(), closed_r=closed)
    # f* = 40%, half Kelly = 20% of 25,000 = 5,000.
    assert decision.approved is True
    assert decision.risk_budget == pytest.approx(5000.0)
    assert "kelly 0.5x 40.0%" in decision.message


def test_kelly_needs_the_minimum_sample(settings) -> None:
    settings.risk.sizing = "kelly"
    settings.risk.kelly_fraction = 0.5
    settings.risk.kelly_min_trades = 20
    settings.risk.max_units_per_trade = 100000
    decision = _evaluate(settings, _signal("long"), _portfolio(), closed_r=[2.0] * 5)
    assert decision.risk_budget == pytest.approx(250.0)


def test_kelly_without_edge_rejects(settings) -> None:
    settings.risk.sizing = "kelly"
    settings.risk.kelly_min_trades = 20
    settings.risk.max_units_per_trade = 100000
    decision = _evaluate(settings, _signal("long"), _portfolio(), closed_r=[-1.0] * 25)
    assert decision.approved is False
    assert decision.code == "kelly_no_edge"


def test_short_risk_factor_scales_only_shorts(settings) -> None:
    settings.risk.short_risk_factor = 0.7
    settings.risk.max_units_per_trade = 100000
    long_decision = _evaluate(settings, _signal("long"), _portfolio())
    short_decision = _evaluate(settings, _signal("short"), _portfolio())
    assert long_decision.risk_budget == pytest.approx(250.0)
    assert short_decision.risk_budget == pytest.approx(175.0)
    assert short_decision.units == 175
    assert "short 0.7x" in short_decision.message


def test_max_gross_leverage_caps_the_units(settings) -> None:
    settings.risk.max_gross_leverage = 1.0
    settings.risk.risk_per_trade_pct = 5.0
    settings.risk.max_units_per_trade = 100000
    settings.instruments.items[0].contract_size = 1.0
    decision = _evaluate(settings, _signal("long"), _portfolio())
    # 5% of 25,000 = 1,250 risk -> 1,250 units; notional 1,250 * 100 = 125,000.
    # The cap is equity * 1.0 / 100 = 250 units.
    assert decision.approved is True
    assert decision.units == 250
    assert "gross leverage 1x" in decision.message
