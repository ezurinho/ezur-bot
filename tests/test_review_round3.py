"""Round 0.2.74: the review findings, one test each.

Covers:
* the startup backfill (live=False) feeds indicators but never executes;
* a restored pending order does not fill on a candle that closed before it;
* a signal on candle B0 is evaluated on B0 and fills at B1 open;
* the aggregator publishes a bucket on its own close tick;
* the CSV and simulated feeds stamp the tick at the candle close;
* Auto is opt-in: a fresh profile starts in Manual and nothing moves;
* the Brain reads the real snapshot shape (limits, day_stats, closed stats);
* Auto's base preset is the profile's own risk, not a fixed 1% / 3 trades;
* partial exits keep both legs in the book and in the equity curve;
* the public feed asks OKX first;
* a closed trade and its equity point are written in one transaction.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import BaseModel

from server.auto_mode import DEFAULT_MODE, mode_from, normalize_mode
from server.auto_preset import choose_auto_preset, explain_preset
from server.brain import decide, live_preset, panic_state
from server.config import SessionTemplate, Settings
from server.db import Store
from server.engine import TradingEngine
from server.market.feed import CSVFeed, SimulatedFeed
from server.models import Bar, RiskDecision, Tick, TradeRecord
from server.resample import BarAggregator
from server.strategy.base import Signal, StrategyOutput, Warmup
from server.strategy.null_strategy import NullStrategy

DAY_ONE = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)


class _NoParams(BaseModel):
    pass


class _SignalStrategy:
    """Fires one long signal per evaluated candle with a unique key."""

    id = "review-signal"
    version = "0.0.0"
    params = {}
    params_model = _NoParams

    def __init__(self) -> None:
        self.calls = 0

    def warmup_requirements(self):
        return Warmup(bars={"*": 1})

    def evaluate(self, md):
        self.calls += 1
        last = md.bars[md.primary][-1]
        return StrategyOutput(
            state="active",
            state_label="Active",
            signal=Signal(
                key=f"review-{md.clock.isoformat()}",
                side="long",
                reason="test",
                ts=md.clock,
                stop_price=last.c - 5.0,
                target_price=last.c + 50.0,
            ),
        )


def _bar(stamp: datetime, o: float, h: float, low: float, c: float) -> Bar:
    return Bar(t=stamp, o=o, h=h, l=low, c=c, v=10.0)


def _tick(bar: Bar, ts: datetime, *, live: bool = True) -> Tick:
    return Tick(ts=ts, bars={"PRIMARY": bar}, live=live)


def _crypto_settings() -> Settings:
    settings = Settings()
    settings.instruments.templates = [
        SessionTemplate(
            name="CRYPTO24",
            open="00:00",
            close="23:59",
            timezone="UTC",
            weekdays=[0, 1, 2, 3, 4, 5, 6],
        )
    ]
    settings.instruments.items[0].session_template = "CRYPTO24"
    settings.risk.trade_window_start = "00:00"
    settings.risk.trade_window_end = "23:59"
    return settings


def _four_hour_engine(store: Store, strategy=None) -> TradingEngine:
    settings = _crypto_settings()
    settings.strategy.timeframe = "4h"
    settings.risk.close_at_session_end = False
    settings.risk.max_hold_bars = 1000
    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=strategy or _SignalStrategy(),
        mode="paper",
    )
    engine.state.provider = "public"
    engine.start()
    return engine


# --- backfill and timing ----------------------------------------------------


def test_startup_backfill_feeds_indicators_but_never_executes(store, monkeypatch):
    engine = _four_hour_engine(store)
    start = datetime(2026, 1, 10, 0, 0, tzinfo=timezone.utc)
    clock = {"now": start + timedelta(hours=24)}
    monkeypatch.setattr("server.engine.now_utc", lambda: clock["now"])
    for index in range(5):
        opened = start + timedelta(hours=4 * index)
        bar = _bar(opened, 100.0, 101.0, 99.0, 100.5)
        engine._process(_tick(bar, opened + timedelta(hours=4), live=False))

    assert len(engine._bars["PRIMARY"]) == 5
    assert engine._last_signal_ts is None
    assert engine.execution.orders == []
    assert engine.execution.position is None
    assert store.list_trades() == []
    assert engine._previous_tick_ts == start + timedelta(hours=20)

    live_open = start + timedelta(hours=20)
    clock["now"] = live_open + timedelta(hours=4)
    engine._process(
        _tick(_bar(live_open, 100.5, 101.5, 99.5, 101.0), live_open + timedelta(hours=4))
    )
    assert len(engine.execution.pending_orders()) == 1
    assert engine.execution.position is None
    assert store.list_trades() == []


def test_a_signal_on_candle_b0_fills_at_b1_open_not_b2(store, monkeypatch):
    engine = _four_hour_engine(store)
    start = datetime(2026, 1, 10, 0, 0, tzinfo=timezone.utc)
    clock = {"now": start + timedelta(hours=4)}
    monkeypatch.setattr("server.engine.now_utc", lambda: clock["now"])
    b0 = _bar(start, 100.0, 101.0, 99.0, 100.5)
    b1 = _bar(start + timedelta(hours=4), 101.0, 102.0, 100.0, 101.5)
    b2 = _bar(start + timedelta(hours=8), 102.0, 103.0, 101.0, 102.5)

    engine._process(_tick(b0, start + timedelta(hours=4)))
    assert engine._last_signal_ts == start
    assert len(engine.execution.pending_orders()) == 1
    assert engine.execution.position is None

    clock["now"] = start + timedelta(hours=8)
    engine._process(_tick(b1, start + timedelta(hours=8)))
    position = engine.execution.position
    assert position is not None
    assert position.opened_ts == start + timedelta(hours=4)
    assert position.entry_price == pytest.approx(101.25)
    assert engine.execution.pending_orders() == []

    clock["now"] = start + timedelta(hours=12)
    engine._process(_tick(b2, start + timedelta(hours=12)))
    assert engine.execution.position is not None
    assert engine.execution.position.opened_ts == start + timedelta(hours=4)


def test_a_restored_pending_order_does_not_fill_on_an_old_candle(tmp_path, monkeypatch):
    store = Store(tmp_path / "restore.db")
    try:
        settings = _crypto_settings()
        settings.strategy.timeframe = "4h"
        settings.risk.close_at_session_end = False
        engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), mode="paper")
        engine.start()
        start = datetime(2026, 1, 10, 0, 0, tzinfo=timezone.utc)
        clock = {"now": start + timedelta(hours=4)}
        monkeypatch.setattr("server.engine.now_utc", lambda: clock["now"])
        signal = Signal(
            key="restored-key",
            side="long",
            reason="test",
            ts=start + timedelta(hours=4),
            stop_price=95.0,
            target_price=150.0,
        )
        order = engine.execution.arm(
            RiskDecision(approved=True, units=2, risk_per_unit=1.0, risk_budget=100.0),
            signal,
            "PRIMARY",
            100.0,
            start + timedelta(hours=4),
        )
        assert order is not None
        engine._persist()

        restarted = TradingEngine(
            settings, store, feed=None, strategy=NullStrategy(), mode="paper"
        )
        restarted.state.provider = "public"
        restarted.start()
        assert [item.id for item in restarted.execution.pending_orders()] == [order.id]

        old = _bar(start, 100.0, 101.0, 99.0, 100.5)
        restarted._process(_tick(old, start + timedelta(hours=4)))
        assert restarted.execution.position is None
        assert [item.id for item in restarted.execution.pending_orders()] == [order.id]

        clock["now"] = start + timedelta(hours=8)
        fresh = _bar(start + timedelta(hours=4), 101.0, 102.0, 100.0, 101.5)
        restarted._process(_tick(fresh, start + timedelta(hours=8)))
        position = restarted.execution.position
        assert position is not None
        assert position.opened_ts == start + timedelta(hours=4)
        assert position.entry_price == pytest.approx(101.25)
    finally:
        store.close()


def test_close_closed_publishes_the_bucket_at_its_close():
    aggregator = BarAggregator(60)
    aggregator.add(_bar(DAY_ONE, 100.0, 101.0, 99.0, 100.5))
    aggregator.add(_bar(DAY_ONE + timedelta(minutes=59), 100.5, 102.0, 100.0, 101.5))
    assert aggregator.close_closed(DAY_ONE + timedelta(minutes=59)) is False
    assert aggregator.bars == []
    assert aggregator.close_closed(DAY_ONE + timedelta(minutes=60)) is True
    assert len(aggregator.bars) == 1
    assert aggregator.bars[0].t == DAY_ONE
    assert aggregator.current is None
    aggregator.add(_bar(DAY_ONE + timedelta(minutes=60), 101.5, 103.0, 101.0, 102.5))
    assert aggregator.close_closed(DAY_ONE + timedelta(minutes=120)) is True
    assert [bar.t for bar in aggregator.bars] == [DAY_ONE, DAY_ONE + timedelta(minutes=60)]


def test_csv_feed_stamps_the_tick_at_the_candle_close(tmp_path):
    start = datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc)
    path = tmp_path / "close.csv"
    rows = [
        f"{(start + timedelta(hours=4 * index)).isoformat()},AAA,100,101,99,100.5,1"
        for index in range(3)
    ]
    path.write_text("ts,symbol,o,h,l,c,v\n" + "\n".join(rows) + "\n", encoding="utf-8")
    ticks = list(CSVFeed(path, ["AAA"]).iter_ticks())
    assert [tick.ts for tick in ticks] == [
        start + timedelta(hours=4),
        start + timedelta(hours=8),
        start + timedelta(hours=12),
    ]
    assert all(tick.ts == tick.bars["AAA"].t + timedelta(hours=4) for tick in ticks)


def test_simulated_feed_stamps_the_tick_at_the_candle_close():
    tick = next(SimulatedFeed("2026-01-15", ["PRIMARY"]).iter_ticks())
    assert tick.ts == tick.bars["PRIMARY"].t + timedelta(minutes=1)


# --- Auto is opt-in and uses the profile base -------------------------------


def test_auto_is_opt_in_and_a_fresh_profile_starts_manual(tmp_path):
    assert DEFAULT_MODE == "manual"
    assert normalize_mode(None) == "manual"
    assert normalize_mode("weird") == "manual"
    assert normalize_mode("auto") == "auto"
    store = Store(tmp_path / "mode.db")
    try:
        assert mode_from(store) == "manual"
    finally:
        store.close()


def test_manual_mode_never_applies_the_history_memory_or_the_preset(tmp_path):
    store = Store(tmp_path / "manual.db")
    try:
        settings = Settings(auto_start=False)
        settings.strategy.params = {"channel": 30, "stop_atr": 3.0, "rr": 6.0}
        settings.risk.risk_per_trade_pct = 0.5
        settings.risk.max_trades_per_day = 6
        settings.risk.max_daily_loss_pct = 2.0
        engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
        assert engine.auto_risk_live is False
        now = datetime(2026, 12, 27, 15, 10, tzinfo=timezone.utc)
        for index in range(12):
            store.insert_trade(
                TradeRecord(
                    symbol="BTC",
                    side="long",
                    units=1,
                    entry_price=100.0,
                    exit_price=101.0,
                    opened_ts=now - timedelta(hours=2),
                    closed_ts=now - timedelta(hours=1) + timedelta(minutes=index),
                    pnl_net=40.0 if index % 10 else -10.0,
                    pnl_gross=40.0 if index % 10 else -10.0,
                    r_multiple=1.5 if index % 10 else -0.5,
                    mode="paper",
                    signal_key=f"k{index}",
                )
            )
        assert engine.sync_auto_preset(now=now) is None
        assert engine.settings.strategy.params["channel"] == 30
        assert engine.settings.strategy.params["rr"] == 6.0
        assert engine.settings.risk.risk_per_trade_pct == 0.5
        assert engine.settings.risk.max_trades_per_day == 6
    finally:
        store.close()


def test_auto_base_preset_is_the_profile_risk_not_a_fixed_one():
    base = {"base_risk": 0.5, "base_trades": 6, "base_daily_loss": 2.0}
    tiny = choose_auto_preset({"trades": 3, "win_rate": 0.0}, 25_000.0, **base)
    assert tiny["risk_per_trade_pct"] == 0.5
    assert tiny["max_trades_per_day"] == 6
    assert tiny["max_daily_loss_pct"] == 2.0
    assert "sample too small" in tiny["reasons"][0]

    normal = choose_auto_preset(
        {"trades": 25, "win_rate": 0.5, "expectancy_r": 0.1, "max_drawdown": 500.0, "max_loss_streak": 1},
        25_000.0,
        **base,
    )
    assert normal["risk_per_trade_pct"] == 0.5
    assert normal["max_trades_per_day"] == 6
    assert normal["max_daily_loss_pct"] == 2.0

    rows = {row["label"]: row for row in explain_preset({"trades": 3}, 25_000.0, [], base_risk=0.5, base_trades=6)}
    assert "0.5% risk, 6 trades a day" in rows["sample"]["text"]

    preset = live_preset(
        {"trades": 3, "win_rate": 0.0},
        25_000.0,
        [],
        now=datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc),
        timezone_name="UTC",
        current={
            "risk_per_trade_pct": 0.5,
            "max_trades_per_day": 6,
            "max_daily_loss_pct": 2.0,
        },
        **base,
    )
    assert preset["base"] == {
        "risk_per_trade_pct": 0.5,
        "max_trades_per_day": 6,
        "max_daily_loss_pct": 2.0,
    }
    assert preset["risk_per_trade_pct"] == 0.5
    assert preset["max_trades_per_day"] == 6
    assert preset["changed"] == {}


def test_auto_does_not_move_a_profile_that_already_runs_its_base(tmp_path):
    store = Store(tmp_path / "base.db")
    try:
        settings = Settings(auto_start=False)
        settings.risk.risk_per_trade_pct = 0.5
        settings.risk.max_trades_per_day = 6
        settings.risk.max_daily_loss_pct = 2.0
        engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
        engine.auto_risk_live = True
        engine.apply_history_memory = lambda: None  # type: ignore[method-assign]
        now = datetime(2026, 12, 27, 15, 10, tzinfo=timezone.utc)
        for index in range(12):
            store.insert_trade(
                TradeRecord(
                    symbol="BTC",
                    side="long",
                    units=1,
                    entry_price=100.0,
                    exit_price=101.0,
                    opened_ts=now - timedelta(hours=2),
                    closed_ts=now - timedelta(hours=1) + timedelta(minutes=index),
                    pnl_net=40.0 if index % 2 == 0 else -40.0,
                    pnl_gross=40.0 if index % 2 == 0 else -40.0,
                    r_multiple=1.0 if index % 2 == 0 else -1.0,
                    mode="paper",
                    signal_key=f"k{index}",
                )
            )
        assert engine.sync_auto_preset(now=now) is None
        assert engine.settings.risk.risk_per_trade_pct == 0.5
        assert engine.settings.risk.max_trades_per_day == 6
        assert engine.settings.risk.max_daily_loss_pct == 2.0
    finally:
        store.close()


def test_saving_the_config_updates_the_base_the_brain_shows(client):
    response = client.put(
        "/api/config",
        json={
            "patch": {
                "risk": {
                    "risk_per_trade_pct": 0.5,
                    "max_trades_per_day": 6,
                    "max_daily_loss_pct": 2.0,
                }
            }
        },
    )
    assert response.status_code == 200
    engine = client.app.state.engine
    assert engine.base_risk == 0.5
    assert engine.base_trades == 6
    assert engine.base_daily_loss == 2.0
    preset = client.get("/api/brain").json()["preset"]
    assert preset["base"] == {
        "risk_per_trade_pct": 0.5,
        "max_trades_per_day": 6,
        "max_daily_loss_pct": 2.0,
    }


# --- Brain reads the real snapshot ------------------------------------------


def test_decide_reads_the_limits_and_the_closed_stats():
    snapshot = {
        "status": "running",
        "mode": "paper",
        "risk": {
            "equity": 25000.0,
            "daily_trades": 0,
            "daily_pnl": 0.0,
            "open_risk": 0.0,
            "limits": {
                "risk_per_trade_pct": 0.5,
                "max_trades_per_day": 6.0,
                "no_trade_after_consecutive_losses": 0.0,
                "initial_capital": 25000.0,
            },
        },
        "day_stats": {"consecutive_losses": 0},
        "stats": {
            "closed": {"trades": 20, "win_rate": 0.5, "expectancy_r": 0.1, "max_loss_streak": 1},
            "equity": [{"ts": "2026-01-01T00:00:00+00:00", "equity": 25000.0}],
        },
        "data": {"quality": "ok", "staleness_ms": 0},
        "position": None,
    }
    decision = decide(snapshot, snapshot["stats"])
    assert "risk 0.5% per trade" in decision["sentence"]
    assert "win rate 50%" in decision["sentence"]
    assert panic_state(snapshot)["on"] is False


# --- partial exits keep both legs -------------------------------------------


def test_partial_exit_keeps_both_legs_in_the_book_and_the_curve(settings, store):
    settings.risk.partial_exit_at_r = 1.0
    settings.risk.partial_exit_fraction = 0.5
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(_bar(DAY_ONE, 100.0, 101.0, 99.0, 100.0), DAY_ONE))
    signal = Signal(
        key="k-partial",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=200.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=10, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(
        _tick(_bar(DAY_ONE + timedelta(minutes=1), 100.0, 101.0, 99.0, 100.0), DAY_ONE + timedelta(minutes=1))
    )
    assert engine.execution.position is not None
    engine._process(
        _tick(_bar(DAY_ONE + timedelta(minutes=2), 110.0, 112.0, 109.0, 111.0), DAY_ONE + timedelta(minutes=2))
    )
    assert engine.execution.position is not None
    assert engine.execution.position.units == 5
    trades = store.list_trades()
    assert len(trades) == 1
    assert trades[0]["exit_reason"] == "partial"
    assert trades[0]["signal_key"] == "k-partial:partial"

    engine._process(
        _tick(_bar(DAY_ONE + timedelta(minutes=3), 199.0, 201.0, 198.0, 200.5), DAY_ONE + timedelta(minutes=3))
    )
    assert engine.execution.position is None
    trades = store.list_trades()
    assert len(trades) == 2
    final = next(row for row in trades if row["exit_reason"] == "target")
    assert final["signal_key"] == "k-partial"
    expected = settings.risk.initial_capital + sum(row["pnl_net"] for row in trades)
    assert engine.state.equity == pytest.approx(expected)
    curve = store.equity_curve()
    assert curve[-1]["equity"] == pytest.approx(engine.state.equity)


# --- feed source and atomic close -------------------------------------------


def test_the_public_feed_asks_okx_first(monkeypatch):
    from server.market import fresh

    assert fresh.SOURCES[0] == "okx"
    calls: list[str] = []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def fake_fetch(source, symbol, interval, limit, *, timeout=15.0, now=None):
        calls.append(source)
        return [
            Bar(t=start + timedelta(hours=4 * index), o=1.0, h=1.1, l=0.9, c=1.0, v=1.0)
            for index in range(25)
        ]

    monkeypatch.setattr(fresh, "fetch_from_source", fake_fetch)
    bars, source = fresh.fetch_with_fallback("BTC", "4h", 25)
    assert source == "okx"
    assert calls == ["okx"]
    assert len(bars) == 25


def test_a_closed_trade_and_its_equity_point_are_written_together(store):
    trade = TradeRecord(
        symbol="BTC",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=110.0,
        opened_ts=DAY_ONE,
        closed_ts=DAY_ONE + timedelta(hours=1),
        pnl_gross=10.0,
        pnl_net=10.0,
        r_multiple=1.0,
        mode="paper",
        signal_key="atomic",
    )
    trade_id, is_new = store.insert_trade_with_equity(trade, 25_010.0)
    assert is_new is True and trade_id > 0
    assert len(store.list_trades()) == 1
    curve = store.equity_curve()
    assert len(curve) == 1 and curve[0]["equity"] == pytest.approx(25_010.0)

    again_id, again_new = store.insert_trade_with_equity(trade, 25_020.0)
    assert again_new is False and again_id == trade_id
    assert len(store.list_trades()) == 1
    assert len(store.equity_curve()) == 1


def test_engine_close_writes_the_trade_and_the_curve_in_one_step(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(_bar(DAY_ONE, 100.0, 101.0, 99.0, 100.0), DAY_ONE))
    signal = Signal(
        key="k-close",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=200.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(
        _tick(_bar(DAY_ONE + timedelta(minutes=1), 100.0, 101.0, 99.0, 100.0), DAY_ONE + timedelta(minutes=1))
    )
    engine._process(
        _tick(_bar(DAY_ONE + timedelta(minutes=2), 100.0, 101.0, 89.0, 90.0), DAY_ONE + timedelta(minutes=2))
    )
    assert engine.execution.position is None
    trades = store.list_trades()
    assert len(trades) == 1
    curve = store.equity_curve()
    assert len(curve) == 1
    assert curve[-1]["equity"] == pytest.approx(engine.state.equity)
    assert engine.state.equity == pytest.approx(settings.risk.initial_capital + trades[0]["pnl_net"])
