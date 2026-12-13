"""A flat close is flat live, not only when the day is rebuilt.

`1.1 - 1.0 - 0.1` leaves 9.7e-18 in binary floating point. The rebuilt day
already ignored that residue; the live count did not, so a neutral close
looked like a win or a loss and could reset or extend the losing streak.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord


def _trade(stamp: datetime, pnl_net: float, key: str) -> TradeRecord:
    return TradeRecord(
        symbol="PRIMARY",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=101.0,
        stop_price=99.0,
        opened_ts=stamp,
        closed_ts=stamp + timedelta(minutes=1),
        pnl_gross=1.1,
        fees=1.0,
        funding=-0.1,
        pnl_net=pnl_net,
        r_multiple=0.0,
        exit_reason="target",
        mode="paper",
        signal_key=key,
    )


def test_a_flat_win_residue_does_not_count_as_a_win(tmp_path):
    store = Store(tmp_path / "flat-win.db")
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        engine.state.day_stats.consecutive_losses = 2
        stamp = datetime.now(timezone.utc) - timedelta(minutes=5)

        engine._on_trade_closed(_trade(stamp, 9.7e-18, "flat-win"))

        stats = engine.state.day_stats
        assert stats.trades == 1
        assert stats.wins == 0
        assert stats.losses == 0
        assert stats.consecutive_losses == 2
    finally:
        store.close()


def test_a_flat_loss_residue_does_not_break_the_streak(tmp_path):
    store = Store(tmp_path / "flat-loss.db")
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        stamp = datetime.now(timezone.utc) - timedelta(minutes=5)

        engine._on_trade_closed(_trade(stamp, -9.7e-18, "flat-loss"))

        stats = engine.state.day_stats
        assert stats.trades == 1
        assert stats.wins == 0
        assert stats.losses == 0
        assert stats.consecutive_losses == 0
    finally:
        store.close()

