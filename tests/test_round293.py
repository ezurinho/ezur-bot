"""Round 0.2.93: the risk room on the Is it safe? card and the test-numbers chance."""

from __future__ import annotations

from server.config import RiskConfig, Settings
from server.db import Store
from server.engine import TradingEngine
from server.portfolio_engine import PortfolioEngine
from server.snapshot import SnapshotBuilder
from server.strategy.null_strategy import NullStrategy


def _settings() -> Settings:
    base = Settings()
    base.risk = RiskConfig(
        initial_capital=25_000.0,
        risk_per_trade_pct=1.0,
        max_daily_loss_pct=2.0,
        max_drawdown_pct=20.0,
        max_trades_per_day=6,
        max_concurrent_positions=4,
        soft_brakes=True,
        soft_brake_halt_multiple=1.25,
    )
    return base


def test_snapshot_sends_the_drawdown_stop_and_position_limits() -> None:
    store = Store(":memory:")
    try:
        engine = TradingEngine(_settings(), store, feed=None, strategy=NullStrategy())
        built = SnapshotBuilder(engine.settings).build(
            engine.state, None, peak_equity=30_000.0
        )["data"]
        limits = built["risk"]["limits"]
        assert limits["max_drawdown_pct"] == 20.0
        assert limits["max_concurrent_positions"] == 4.0
        assert limits["soft_brakes"] == 1.0
        assert limits["halt_multiple"] == 1.25
        assert built["risk"]["peak_equity"] == 30_000.0
    finally:
        store.close()


def test_engine_snapshot_passes_the_peak_equity() -> None:
    store = Store(":memory:")
    try:
        engine = TradingEngine(_settings(), store, feed=None, strategy=NullStrategy())
        engine.state.equity = 29_000.0
        engine.peak_equity = 30_000.0
        built = engine.snapshot()["data"]
        assert built["risk"]["peak_equity"] == 30_000.0
        assert built["risk"]["equity"] == 29_000.0
        assert built["risk"]["limits"]["max_drawdown_pct"] == 20.0
    finally:
        store.close()


def test_portfolio_snapshot_passes_the_peak_equity() -> None:
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(_settings(), store, mode="backtest")
        engine.peak_equity = 31_000.0
        engine.state.equity = 30_000.0
        built = engine.snapshot()["data"]
        assert built["risk"]["peak_equity"] == 31_000.0
        assert built["risk"]["limits"]["max_drawdown_pct"] == 20.0
    finally:
        store.close()
