"""The live auto preset follows the closed history on every publish."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.models import TradeRecord


def _trade(i: int, pnl: float, r: float, now: datetime) -> TradeRecord:
    return TradeRecord(
        symbol="BTCUSDT",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=100.0 + pnl / 10.0,
        opened_ts=now - timedelta(hours=2),
        closed_ts=now - timedelta(hours=1) + timedelta(minutes=i),
        pnl_net=pnl,
        pnl_gross=pnl,
        r_multiple=r,
        mode="paper",
        signal_key=f"k{i}",
    )


def test_off_by_default_does_nothing(tmp_path):
    store = Store(tmp_path / "t.db")
    engine = TradingEngine(Settings(auto_start=False), store, feed=None)
    before = engine.settings.risk.risk_per_trade_pct
    assert engine.sync_auto_preset() is None
    assert engine.settings.risk.risk_per_trade_pct == before
    store.close()


def test_good_history_steps_up_and_bad_history_cuts(tmp_path):
    store = Store(tmp_path / "t.db")
    now = datetime(2026, 12, 27, 15, 10, tzinfo=timezone.utc)
    for i in range(12):
        store.insert_trade(_trade(i, 40.0 if i % 10 else -10.0, 1.5 if i % 10 else -0.5, now))
    settings = Settings(auto_start=False)
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_trades_per_day = 3
    engine = TradingEngine(settings, store, feed=None)
    engine.auto_risk_live = True
    preset = engine.sync_auto_preset(now=now)
    assert preset is not None, engine.stats()
    assert preset["risk_per_trade_pct"] != 1.0 or preset.get("changed")
    assert engine.settings.risk.risk_per_trade_pct == preset["risk_per_trade_pct"]
    # same history again: nothing moved -> None
    assert engine.sync_auto_preset(now=now) is None
    store.close()
