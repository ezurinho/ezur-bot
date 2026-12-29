from __future__ import annotations

import asyncio
import json
import time
from datetime import date, datetime, timedelta, timezone

import pytest
from pydantic import BaseModel

from server.engine import TradingEngine
from server.models import Bar, Position, RiskDecision, Tick, TradeRecord
from server.strategy.base import MarketData, Phase, StrategyOutput, Warmup
from server.strategy.null_strategy import NullParams, NullStrategy

DAY_ONE = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
DAY_TWO = DAY_ONE + timedelta(days=1)


def _tick(stamp: datetime, price: float = 100.0, symbol: str = "PRIMARY") -> Tick:
    return Tick(
        ts=stamp,
        bars={
            symbol: Bar(t=stamp, o=price, h=price + 1, l=price - 1, c=price + 0.5, v=10)
        },
    )


class _RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def enqueue(self, level, category, message, meta=None, *, force=False):
        self.sent.append(
            {
                "level": level,
                "category": category,
                "message": message,
                "meta": meta or {},
                "force": force,
            }
        )
        return True


@pytest.fixture
def decision() -> RiskDecision:
    return RiskDecision(approved=True, code="approved", units=5, risk_per_unit=1.0)


def test_an_open_loss_is_marked_to_market(engine, decision, signal_long):
    engine.execution.arm(decision, signal_long, "PRIMARY", 100.0, DAY_ONE)
    engine.start()
    engine._process(
        Tick(
            ts=DAY_ONE,
            bars={
                "PRIMARY": Bar(
                    t=DAY_ONE, o=100.0, h=100.6, l=99.9, c=100.2, v=1
                )
            },
        )
    )
    assert engine.execution.position is not None
    assert engine.state.unrealized < 0

    stamp = DAY_ONE + timedelta(minutes=1)
    engine._process(
        Tick(
            ts=stamp,
            bars={"PRIMARY": Bar(t=stamp, o=100.2, h=100.3, l=99.7, c=99.8, v=1)},
        )
    )

    assert engine.execution.position is not None
    assert engine.state.unrealized < 0
    marks = [point["equity"] for point in engine.store.equity_marks()]
    assert marks[-1] == pytest.approx(engine.state.equity + engine.state.unrealized)
    assert marks[-1] < marks[0]
    # The audited curve receives no marks: only one row per closed operation.
    assert engine.store.equity_curve() == []

    position = engine.snapshot()["data"]["position"]
    assert position["unrealized"] == pytest.approx(engine.state.unrealized)
    assert position["r_open"] is not None


def test_engine_starts_stopped(engine):
    assert engine.state.status == "stopped"
    assert engine.snapshot()["data"]["strategy"]["signal"] is None
    assert engine.state.position is None


def test_el_backfill_no_cuenta_como_primera_vela_viva(engine):
    engine.start()
    try:
        engine._process(_tick(DAY_ONE).model_copy(update={"live": False}))
        assert engine._first_live_bar_ts is None

        live = DAY_ONE + timedelta(minutes=1)
        engine._process(_tick(live))
        assert engine._first_live_bar_ts == live
    finally:
        engine.stop()


def test_paper_account_ignores_trades_from_other_modes(settings, store):
    store.insert_trade(
        TradeRecord(
            symbol="PRIMARY",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=101.0,
            stop_price=99.5,
            target_price=102.0,
            opened_ts=DAY_ONE,
            closed_ts=DAY_ONE,
            pnl_gross=1.0,
            fees=0.0,
            pnl_net=100.0,
            r_multiple=2.0,
            exit_reason="target",
            mode="backtest",
            signal_key="foreign-mode",
        )
    )
    paper = TradingEngine(settings, store, feed=None, mode="paper")
    assert paper.state.equity == pytest.approx(settings.risk.initial_capital)
    assert paper.stats()["closed"]["trades"] == 0


def test_engine_does_not_trade_with_null_strategy(engine):
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert engine.execution.pending_orders() == []
    assert engine.state.position is None


def test_session_change_resets_daily_counters(engine):
    engine._process(_tick(DAY_ONE))
    first_session = engine.state.session.id
    engine.state.day_stats.trades = 2
    engine._process(_tick(DAY_TWO))
    assert engine.state.session.id != first_session
    assert engine.state.day_stats.trades == 0
    assert any(event["category"] == "session" for event in engine.store.list_events(20))


class SpyStrategy(NullStrategy):
    id = "spy"
    name = "Spy"
    version = "0.0.1"

    def __init__(self) -> None:
        self.calls = 0
        self.params = NullParams()

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        self.calls += 1
        return StrategyOutput(state="running", state_label="Evaluating")


class EmptyParams(BaseModel):
    pass


SpyStrategy.params_model = EmptyParams  # type: ignore[assignment]


def test_strategy_not_evaluated_when_paused(settings, store):
    spy = SpyStrategy()
    engine = TradingEngine(settings, store, feed=None, strategy=spy)
    engine.start()
    engine.pause()
    engine._process(_tick(DAY_ONE))
    assert spy.calls == 0


def test_strategy_evaluated_when_running(settings, store):
    spy = SpyStrategy()
    engine = TradingEngine(settings, store, feed=None, strategy=spy)
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert spy.calls == 1
    assert engine.snapshot()["data"]["strategy"]["state"] == "running"


class PhaseStrategy(SpyStrategy):
    id = "phase"
    name = "Phase"
    version = "0.0.1"

    def __init__(self) -> None:
        super().__init__()
        self.status = "pending"

    def evaluate(self, md: MarketData) -> StrategyOutput:
        self.calls += 1
        self.status = "active" if self.calls >= 2 else "pending"
        return StrategyOutput(
            state="running",
            state_label="Evaluating",
            phases=[Phase(key="trigger", label="Trigger", status=self.status)],
        )


def test_phase_age_and_history_reach_the_snapshot(settings, store):
    settings.strategy.timeframe = "1m"
    settings.strategy.timeframe_signal = None
    strategy = PhaseStrategy()
    engine = TradingEngine(settings, store, feed=None, strategy=strategy)
    engine.start()

    engine._process(_tick(DAY_ONE))
    first = engine.snapshot()["data"]["strategy"]["phases"][0]
    assert first["age_bars"] == 0
    assert first["changes"] == 0
    assert [event["status"] for event in first["history"]] == ["pending"]

    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))
    changed = engine.snapshot()["data"]["strategy"]["phases"][0]
    assert changed["age_bars"] == 0
    assert changed["changes"] == 1
    assert [event["status"] for event in changed["history"]] == ["pending", "active"]

    engine._process(_tick(DAY_ONE + timedelta(minutes=2)))
    aged = engine.snapshot()["data"]["strategy"]["phases"][0]
    assert aged["age_bars"] == 1
    assert aged["changes"] == 1


def test_streak_block_expires_when_the_cooldown_ends(settings, store):
    settings.risk.loss_streak_cooldown_min = 45
    settings.risk.no_trade_after_consecutive_losses = 3
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.block_reason = "consecutive_losses"
    engine.state.block_count = 3
    engine.state.day_stats.consecutive_losses = settings.risk.no_trade_after_consecutive_losses
    engine.last_exit_ts = DAY_ONE - timedelta(minutes=45)
    engine._expire_blocks(DAY_ONE)
    assert engine.state.block_reason is None
    assert engine.state.block_count == 0


def test_streak_block_survives_inside_the_cooldown(settings, store):
    settings.risk.loss_streak_cooldown_min = 45
    settings.risk.no_trade_after_consecutive_losses = 3
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.block_reason = "consecutive_losses"
    engine.state.day_stats.consecutive_losses = settings.risk.no_trade_after_consecutive_losses
    engine.last_exit_ts = DAY_ONE - timedelta(minutes=44)
    engine._expire_blocks(DAY_ONE)
    assert engine.state.block_reason == "consecutive_losses"


def test_emergency_persists_across_restart(settings, store):
    first = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    first.emergency_on()
    second = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    assert second.state.emergency is True
    assert second.snapshot()["data"]["risk"]["blocked"] is True


def test_emergency_blocks_start(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.emergency_on()
    try:
        engine.start()
    except RuntimeError as error:
        assert "emergency" in str(error)
    else:  # pragma: no cover
        raise AssertionError("start should fail while emergency is active")


def test_emergency_can_be_disabled(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.emergency_on()
    engine.emergency_off()
    engine.start()
    assert engine.state.status == "running"


def test_restart_restores_position_and_bracket(settings, store):
    stamp = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    store.kv_set(
        "position",
        Position(
            symbol="PRIMARY",
            side="long",
            units=2,
            entry_price=100.5,
            stop_price=99.75,
            target_price=102.25,
            opened_ts=stamp,
        ).model_dump(mode="json"),
    )
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    assert engine.state.position is not None
    assert engine.state.position.stop_price == 99.75
    assert engine.state.position.target_price == 102.25


def test_restart_restores_pending_orders_and_seen_signals(settings, store):
    from server.strategy.base import Signal

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    signal = Signal(
        key="k-pending",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=99.5,
        target_price=102.25,
    )
    decision = RiskDecision(
        approved=True, code="approved", units=2, risk_per_unit=0.5, risk_budget=1.0
    )
    order = engine.execution.arm(decision, signal, "PRIMARY", 100.0, DAY_ONE)
    assert order is not None

    engine._persist()

    restarted = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    assert [item.id for item in restarted.execution.pending_orders()] == [order.id]
    assert restarted.execution.seen_signal("k-pending") is True
    assert restarted.state.orders
    assert restarted.state.orders[0].id == order.id


def test_live_requires_three_conditions(settings, store):
    try:
        TradingEngine(settings, store, feed=None, strategy=NullStrategy(), mode="live")
    except RuntimeError as error:
        assert "LIVE" in str(error)
    else:  # pragma: no cover
        raise AssertionError("live mode must be refused")


def test_history_resamples(engine):
    for index in range(10):
        engine._process(
            _tick(DAY_ONE + timedelta(minutes=index), price=100.0 + index)
        )
    one_minute = engine.history("1m", 100)
    five_minute = engine.history("5m", 100)
    assert len(one_minute) == 10
    assert len(five_minute) == 2
    assert five_minute[0]["o"] == one_minute[0]["o"]


def test_position_is_flattened_at_session_close(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.session_close_time = "15:00"
    settings.risk.close_at_session_end = True
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))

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
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    assert engine.execution.position is not None

    late = DAY_ONE + timedelta(hours=5, minutes=5)  # 20:05 UTC = 15:05 local
    engine._process(_tick(late, price=101.0))
    assert engine.execution.position is None
    assert engine.store.count_trades() == 1
    assert engine.store.list_trades()[0]["exit_reason"] == "session_close"


def test_position_is_closed_at_the_time_stop(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.max_hold_bars = 2
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))

    signal = Signal(
        key="k-hold",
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
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    assert engine.execution.position is not None
    # The fill lands on the next bar (15:01): one minute held is not two yet.
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=101.0))
    assert engine.execution.position is not None

    engine._process(_tick(DAY_ONE + timedelta(minutes=3), price=101.0))
    assert engine.execution.position is None
    assert engine.store.count_trades() == 1
    assert engine.store.list_trades()[0]["exit_reason"] == "time_stop"


def test_time_stop_off_keeps_the_position_open(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.max_hold_bars = 0
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(
        key="k-hold-off",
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
    engine._process(_tick(DAY_ONE + timedelta(minutes=30), price=100.0))
    assert engine.execution.position is not None
    assert engine.store.count_trades() == 0


def test_freshness_is_measured_between_ticks_not_against_wall_clock(engine):
    engine._process(_tick(DAY_ONE))
    assert engine.state.quality == "ok"
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))
    assert engine.state.quality == "ok"
    assert engine.state.staleness_ms == 60_000
    engine._process(_tick(DAY_ONE + timedelta(minutes=20)))
    assert engine.state.quality == "stale"


def test_emergency_allows_closing_the_open_position(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    signal = Signal(key="k1", side="long", reason="t", ts=DAY_ONE, stop_price=90.0)
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(_tick(DAY_ONE, price=100.0))
    assert engine.execution.position is not None

    engine.emergency_on()
    assert engine.state.status == "paused"
    trade = engine.execution.close("manual", price=101.0, when=DAY_ONE)
    assert trade is not None
    assert engine.execution.position is None


def test_emergency_blocks_new_entries(settings, store):
    from server.strategy.base import Signal

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.emergency_on()
    signal = Signal(key="k2", side="long", reason="t", ts=DAY_ONE, stop_price=90.0)
    portfolio = engine_portfolio(engine)
    decision = engine.risk.evaluate(
        signal,
        portfolio,
        settings.instruments.by_symbol("PRIMARY"),
        clock=DAY_ONE,
        timezone_name="America/New_York",
    )
    assert decision.approved is False
    assert decision.code == "emergency_active"


def engine_portfolio(engine):
    from server.models import PortfolioState

    return PortfolioState(
        equity=engine.state.equity,
        emergency=engine.state.emergency,
        last_price=100.0,
    )


class _NoParams(__import__("pydantic").BaseModel):
    pass


class _AlwaysSignalStrategy:
    """Fires on every bar so the rejection throttling can be observed."""

    id = "always"
    version = "0.0.0"
    params = {}
    params_model = _NoParams

    def warmup_requirements(self):
        from server.strategy.base import Warmup

        return Warmup(bars={"*": 1})

    def evaluate(self, md):
        from server.strategy.base import Signal, StrategyOutput

        return StrategyOutput(
            state="active",
            state_label="Asset",
            signal=Signal(
                key="always",
                side="long",
                reason="t",
                ts=md.clock,
                stop_price=md.bars[md.primary][-1].c - 5,
            ),
        )


class _OneSignalStrategy(_AlwaysSignalStrategy):
    def __init__(self) -> None:
        self.calls = 0

    def evaluate(self, md):
        self.calls += 1
        if self.calls > 1:
            return StrategyOutput(state="active", state_label="Asset")
        return super().evaluate(md)


class _SignalExpiryStrategy(_AlwaysSignalStrategy):
    def __init__(self, valid_until: datetime) -> None:
        self.valid_until = valid_until

    def evaluate(self, md):
        output = super().evaluate(md)
        output.signal = output.signal.model_copy(update={"valid_until": self.valid_until})
        return output


def _risk_events(store):
    return [e for e in store.list_events(limit=500) if e["category"] == "risk"]


def _with_edge_evidence(settings, tmp_path, expectancy: float, cost: float = 0.05):
    """Evidence that declares the same model as the profile: the cost is not restated."""
    settings.execution.commission_per_unit_side = 0.049
    item = settings.instruments.items[0]
    document = {
        "execution": {
            "commission_per_unit_side": 0.049,
            "tick_size": item.tick_size,
            "tick_value": item.tick_value,
        },
        "cost_per_trade_r_weighted": cost,
        "cost_per_trade_r": cost,
        "cost_method": "real_risk",
        "cost_scope": "out_of_sample",
        "split": {"out_of_sample": {"expectancy_r": expectancy}},
        "metrics": {"expectancy_r": expectancy, "trades": 105},
    }
    path = tmp_path / "edge-evidence.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    settings.promotion.evidence = str(path)
    return settings


def test_la_guarda_de_ventaja_frena_la_entrada(settings, store, tmp_path):
    _with_edge_evidence(settings, tmp_path, -0.03)
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))

    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "edge_below_cost"
    assert engine.rejection_totals().get("edge_below_cost") == 1
    risk = engine.snapshot()["data"]["risk"]
    assert risk["block_reason"] == "edge_below_cost"
    assert "0.030" in risk["block_detail"]
    assert "0.050" in risk["block_detail"]
    assert risk["edge"]["passes"] is False


def test_la_guarda_de_ventaja_deja_pasar_la_entrada(settings, store, tmp_path):
    _with_edge_evidence(settings, tmp_path, 0.13)
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))

    assert engine.state.block_reason != "edge_below_cost"
    assert engine.execution.pending_orders()


def test_repeated_rejections_are_counted_but_logged_once(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    # A 1 tick stop always rejects: the warning does not depend on the reason.
    settings.risk.max_stop_ticks = 1

    for minute in range(30):
        engine._process(_tick(DAY_ONE + timedelta(minutes=minute)))

    from server.engine import REJECTION_LOG_INTERVAL_S

    expected = 1 + (29 * 60) // REJECTION_LOG_INTERVAL_S
    assert engine.state.block_count == 30
    assert len(_risk_events(store)) == expected
    assert expected < 30


def test_a_closed_session_cannot_arm_an_order(settings, store):
    settings.instruments.templates[0].open = "16:00"
    settings.instruments.templates[0].close = "17:00"
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))  # 15:00, before opening
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "outside_window"


def test_a_signal_specific_veto_does_not_outlive_the_signal(engine):
    engine.start()
    engine.state.block_reason = "stop_too_wide"
    engine.state.block_count = 4
    engine._process(_tick(DAY_ONE))
    assert engine.state.block_reason is None
    assert engine.state.block_count == 0


def test_cooldown_block_expires_with_the_clock(engine):
    engine.settings.risk.cooldown_minutes = 5
    engine.last_exit_ts = DAY_ONE
    engine.state.block_reason = "cooldown_active"
    engine._process(_tick(DAY_ONE + timedelta(minutes=6)))
    assert engine.state.block_reason is None


def test_expired_signal_is_vetoed_before_arming(settings, store):
    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=_SignalExpiryStrategy(DAY_ONE - timedelta(seconds=1)),
    )
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "stale_signal"
    assert engine.rejection_totals().get("stale_signal") == 1


def test_unexpired_signal_can_arm(settings, store):
    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=_SignalExpiryStrategy(DAY_ONE + timedelta(minutes=1)),
    )
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1
    assert engine.state.block_reason is None


def test_signal_is_valid_at_the_exact_expiry_boundary(settings, store):
    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=_SignalExpiryStrategy(DAY_ONE),
    )
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1


def test_expired_signal_does_not_mask_an_active_hard_risk_block(settings, store):
    from server.timeutil import session_for

    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=_SignalExpiryStrategy(DAY_ONE - timedelta(seconds=1)),
    )
    engine.state.session = session_for(DAY_ONE, settings.instruments.template_for(settings.instruments.primary))
    engine.state.day_stats.pnl = -settings.risk.initial_capital * settings.risk.max_daily_loss_pct / 100
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "daily_loss_limit"


def test_live_signal_expiry_uses_wall_clock(settings, store, monkeypatch):
    engine = TradingEngine(
        settings,
        store,
        feed=None,
        strategy=_SignalExpiryStrategy(DAY_ONE + timedelta(seconds=30)),
    )
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(seconds=31))
    engine._process(_tick(DAY_ONE))
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "stale_signal"


def test_stale_feed_blocks_a_new_entry(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    engine.execution.cancel_all()
    engine.state.orders = list(engine.execution.orders)

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))

    assert engine.state.quality == "stale"
    assert engine.state.block_reason == "stale_data"
    assert engine.execution.pending_orders() == []


def test_el_rechazo_stale_del_backfill_bloquea_pero_no_avisa(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    notifier = _RecordingNotifier()
    engine.notifier = notifier
    engine.state.provider = "okx"
    engine.start()
    notifier.sent.clear()
    engine._run_started_at = DAY_ONE + timedelta(minutes=30)
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))

    engine._process(_tick(DAY_ONE))

    assert engine.state.block_reason == "stale_data"
    assert engine.rejection_totals()["stale_data"] == 1
    assert [item for item in notifier.sent if item["category"] == "risk"] == []
    event = next(
        row
        for row in store.list_events(limit=50)
        if row["category"] == "risk"
        and json.loads(row["meta"]).get("code") == "stale_data"
    )
    assert event["level"] == "info"
    assert json.loads(event["meta"])["startup_backfill"] is True


def test_un_rechazo_stale_vivo_si_avisa(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    notifier = _RecordingNotifier()
    engine.notifier = notifier
    engine.state.provider = "okx"
    engine.start()
    notifier.sent.clear()
    engine._run_started_at = DAY_ONE - timedelta(minutes=1)

    engine._note_rejection("stale_data", "the feed is stale", DAY_ONE)

    assert notifier.sent[0]["level"] == "warn"
    assert notifier.sent[0]["category"] == "risk"
    assert "feed is stale" in notifier.sent[0]["message"]


def test_un_stale_vivo_despues_de_un_backfill_si_avisa(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    notifier = _RecordingNotifier()
    engine.notifier = notifier
    engine.state.provider = "okx"
    engine.start()
    notifier.sent.clear()
    engine._run_started_at = DAY_ONE + timedelta(minutes=10)

    engine._note_rejection("stale_data", "the feed is stale", DAY_ONE)
    assert not any(item["level"] == "warn" for item in notifier.sent)

    engine._run_started_at = DAY_ONE - timedelta(minutes=1)
    engine._note_rejection(
        "stale_data", "the feed is stale", DAY_ONE + timedelta(minutes=1)
    )

    assert any(
        item["level"] == "warn" and item["category"] == "risk"
        for item in notifier.sent
    )


def test_stale_block_clears_when_fresh_data_returns(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    engine.execution.cancel_all()
    engine.state.orders = list(engine.execution.orders)
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))
    assert engine.state.block_reason == "stale_data"

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=18))
    engine._process(_tick(DAY_ONE + timedelta(minutes=18)))

    assert engine.state.quality == "ok"
    assert engine.state.block_reason is None


def test_stale_feed_cancels_a_pending_entry_before_it_can_fill(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))

    assert engine.state.quality == "stale"
    assert engine.execution.position is None
    assert engine.execution.pending_orders() == []
    assert engine.execution.orders[-1].status == "cancelled"
    assert engine.state.block_reason == "stale_data"


def test_live_recovery_backfill_cannot_fill_with_wall_clock_stale_data(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))

    assert engine.state.quality == "stale"
    assert engine.state.staleness_ms >= 19 * 60_000
    assert engine.execution.position is None
    assert engine.execution.pending_orders() == []


def test_live_watchdog_cancels_pending_during_silence(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._check_live_freshness()

    assert engine.state.quality == "stale"
    assert engine.state.staleness_ms >= 19 * 60_000
    assert engine.execution.position is None
    assert engine.execution.pending_orders() == []
    assert engine.execution.orders[-1].status == "cancelled"
    assert engine.state.block_reason == "stale_data"


def test_live_order_expires_even_when_fresh_data_returns(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=3))
    engine._process(_tick(DAY_ONE + timedelta(minutes=3)))

    assert engine.state.quality == "ok"
    assert engine.execution.position is None
    assert engine.execution.pending_orders() == []
    assert engine.execution.orders[-1].status == "cancelled"
    assert any("old sign" in event["message"] for event in store.list_events(limit=20))
    assert engine.state.block_reason == "stale_order"


def test_watchdog_expires_an_old_order_before_data_becomes_stale(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(seconds=121))
    engine._check_live_freshness()

    assert engine.state.quality == "ok"
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "stale_order"


def test_order_ttl_starts_when_armed_not_at_candle_open(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE - timedelta(seconds=60)))
    assert len(engine.execution.pending_orders()) == 1

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(seconds=61))
    engine._check_live_freshness()

    assert len(engine.execution.pending_orders()) == 1
    assert engine.state.block_reason != "stale_order"


def test_fresh_unique_signal_clears_an_expired_order_block(settings, store, monkeypatch):
    class UniqueSignalStrategy(_AlwaysSignalStrategy):
        def evaluate(self, md):
            output = super().evaluate(md)
            output.signal = output.signal.model_copy(update={"key": f"unique-{md.clock.isoformat()}"})
            return output

    engine = TradingEngine(settings, store, feed=None, strategy=UniqueSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))

    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(seconds=121))
    engine._check_live_freshness()
    assert engine.state.block_reason == "stale_order"

    engine._process(_tick(DAY_ONE + timedelta(seconds=121)))

    assert engine.state.block_reason is None
    assert len(engine.execution.pending_orders()) == 1


def test_watchdog_does_not_age_a_historical_replay(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), mode="backtest")
    engine.state.provider = "okx"
    engine.state.last_bar_ts = DAY_ONE
    engine.state.quality = "ok"
    engine.state.staleness_ms = 60_000
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(days=30))

    engine._check_live_freshness()

    assert engine.state.quality == "ok"
    assert engine.state.staleness_ms == 60_000


def test_watchdog_task_runs_without_ticks(settings, store, monkeypatch):
    from server.market.feed import MarketFeed

    class SilentFeed(MarketFeed):
        async def iter_ticks_async(self):
            await asyncio.Event().wait()
            if False:
                yield Tick()

    async def scenario():
        engine = TradingEngine(settings, store, feed=SilentFeed(), strategy=NullStrategy())
        engine.state.provider = "okx"
        engine.state.last_bar_ts = DAY_ONE
        published = []

        async def hook(snapshot):
            published.append(snapshot)

        engine.subscribe(hook)
        monkeypatch.setattr("server.engine.WATCHDOG_INTERVAL_S", 0.001)
        monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
        try:
            engine.start()
            await engine.start_task()
            await asyncio.sleep(0.02)
            assert engine.state.quality == "stale"
            assert engine._watchdog_task is not None
            assert any(item["data"]["data"]["quality"] == "stale" for item in published)
        finally:
            await engine.stop_task()
        assert engine._watchdog_task is None

    asyncio.run(scenario())


def test_historical_gap_does_not_cancel_or_block_entries(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy(), mode="backtest")
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    engine._process(_tick(DAY_ONE + timedelta(minutes=16)))

    assert engine.execution.position is not None
    assert engine.state.block_reason != "stale_data"


def test_queued_refresh_cannot_restart_a_stopped_engine(settings, store):
    from server.market.feed import MarketFeed

    active = 0

    class CountingFeed(MarketFeed):
        async def iter_ticks_async(self):
            nonlocal active
            active += 1
            try:
                await asyncio.Event().wait()
                if False:
                    yield Tick()
            finally:
                active -= 1

    async def scenario():
        engine = TradingEngine(
            settings,
            store,
            feed=CountingFeed(),
            strategy=NullStrategy(),
            feed_factory=lambda cfg: CountingFeed(),
        )
        try:
            engine.start()
            await engine.start_task()
            updated = settings.model_copy(deep=True)
            updated.feed.replay_speed = 1000
            engine.update_settings(updated)
            engine.stop()
            await engine.stop_task()
            await asyncio.sleep(0)
            assert engine.state.status == "stopped"
            assert engine._task is None
            assert active == 0
        finally:
            await engine.stop_task()

    asyncio.run(scenario())


def test_refresh_rechecks_stop_after_teardown(settings, store):
    from server.market.feed import MarketFeed

    starts = 0

    class CountingFeed(MarketFeed):
        async def iter_ticks_async(self):
            nonlocal starts
            starts += 1
            await asyncio.Event().wait()
            if False:
                yield Tick()

    async def scenario():
        engine = TradingEngine(settings, store, feed=CountingFeed(), strategy=NullStrategy())
        original = engine._stop_tasks_unlocked

        async def teardown_then_stop():
            await original()
            engine.stop()

        try:
            engine.start()
            await engine.start_task()
            await asyncio.sleep(0)
            assert starts == 1
            engine._stop_tasks_unlocked = teardown_then_stop
            await engine.refresh_task()
            assert starts == 1
            assert engine._task is None
        finally:
            engine._stop_tasks_unlocked = original
            await engine.stop_task()

    asyncio.run(scenario())


def test_concurrent_refreshes_leave_only_one_feed_consumer(settings, store):
    from server.market.feed import MarketFeed

    starts = 0
    active = 0

    class CountingFeed(MarketFeed):
        async def iter_ticks_async(self):
            nonlocal starts, active
            starts += 1
            active += 1
            try:
                await asyncio.Event().wait()
                if False:
                    yield Tick()
            finally:
                active -= 1

    async def scenario():
        engine = TradingEngine(settings, store, feed=CountingFeed(), strategy=NullStrategy())
        try:
            engine.start()
            await engine.start_task()
            await asyncio.gather(engine.refresh_task(), engine.refresh_task())
            await asyncio.sleep(0)
            assert starts == 3
            assert active == 1
            assert engine._task is not None and not engine._task.done()
        finally:
            await engine.stop_task()
        await asyncio.sleep(0)
        assert active == 0

    asyncio.run(scenario())


def test_gap_rejection_is_accounted_with_fill_diagnostics(settings, store):
    settings.execution.slippage_ticks = 0
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=90.0))

    assert engine.execution.position is None
    assert engine.rejection_totals()["gap_through_stop"] == 1
    assert engine.state.block_reason == "gap_through_stop"
    assert engine.snapshot()["data"]["risk"]["block_reason"] == "gap_through_stop"
    event = next(
        row
        for row in store.list_events(limit=50)
        if row["category"] == "execution"
        and json.loads(row["meta"]).get("reason") == "gap_through_stop"
    )
    diagnostics = json.loads(event["meta"])["diagnostics"]
    assert diagnostics["candidate_fill"] == pytest.approx(90.0)
    assert diagnostics["stop_price"] == pytest.approx(95.5)


def test_notional_block_clears_when_the_signal_disappears(engine):
    from server.timeutil import session_for

    engine.start()
    engine.state.session = session_for(DAY_ONE, engine.settings.instruments.template_for(engine.settings.instruments.primary))
    engine.state.block_reason = "below_min_notional"
    engine.state.block_count = 1
    engine._process(_tick(DAY_ONE))
    assert engine.state.block_reason is None
    assert engine.state.block_count == 0


def test_notional_block_clears_during_warmup(settings, store):
    from server.strategy.base import Warmup

    class WarmingStrategy(NullStrategy):
        def warmup_requirements(self):
            return Warmup(bars={"*": 100})

    engine = TradingEngine(settings, store, feed=None, strategy=WarmingStrategy())
    engine.start()
    engine.state.block_reason = "below_min_notional"
    engine.state.block_count = 1
    engine._process(_tick(DAY_ONE))
    assert engine.state.block_reason is None
    assert engine.state.block_count == 0


def test_fill_notional_rejection_is_persisted_with_its_cause(settings, store):
    instrument = settings.instruments.by_symbol(settings.instruments.primary)
    instrument.contract_size = 1
    instrument.min_notional = 500
    settings.execution.slippage_ticks = 0
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert len(engine.execution.pending_orders()) == 1

    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=99.25))

    assert engine.execution.position is None
    assert engine.execution.orders[-1].status == "rejected"
    event = next(
        row
        for row in store.list_events(limit=50)
        if row["category"] == "execution"
        and json.loads(row["meta"]).get("reason") == "below_min_notional"
    )
    assert json.loads(event["meta"])["diagnostics"]["fill_price"] == pytest.approx(99.25)
    assert engine.rejection_totals()["below_min_notional"] == 1


def test_fill_rejection_survives_a_no_signal_tick_then_clears(settings, store):
    instrument = settings.instruments.by_symbol(settings.instruments.primary)
    instrument.contract_size = 1
    instrument.min_notional = 500
    settings.execution.slippage_ticks = 0
    engine = TradingEngine(settings, store, feed=None, strategy=_OneSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=99.25))
    assert engine.state.block_reason == "below_min_notional"
    assert engine.state.block_count == 1
    assert engine.snapshot()["data"]["risk"]["block_reason"] == "below_min_notional"

    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=100.0))
    assert engine.state.block_reason is None
    assert engine.state.block_count == 0


def test_stale_feed_still_manages_an_open_position(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.provider = "okx"
    engine.execution.restore(
        Position(
            symbol="PRIMARY",
            side="long",
            units=5,
            entry_price=100.0,
            stop_price=99.5,
            target_price=102.0,
            opened_ts=DAY_ONE,
        )
    )
    engine.state.position = engine.execution.position
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))

    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=99.0))

    assert engine.state.quality == "stale"
    assert engine.execution.position is None
    trades = store.all_trades(mode="paper")
    assert len(trades) == 1
    assert trades[0].exit_reason == "stop"


def test_watchdog_survives_a_failed_check(settings, store, monkeypatch):
    from server.market.feed import MarketFeed

    class SilentFeed(MarketFeed):
        async def iter_ticks_async(self):
            await asyncio.Event().wait()
            if False:
                yield Tick()

    async def scenario():
        engine = TradingEngine(settings, store, feed=SilentFeed(), strategy=NullStrategy())
        engine.state.provider = "okx"
        engine.state.last_bar_ts = DAY_ONE
        calls = 0

        def flaky():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RuntimeError("one bad check")
            engine.state.quality = "stale"
            return True

        monkeypatch.setattr(engine, "_check_live_freshness", flaky)
        monkeypatch.setattr("server.engine.WATCHDOG_INTERVAL_S", 0.001)
        try:
            engine.start()
            await engine.start_task()
            # Wait for the condition, not a fixed time: a slow cycle of the
            # machine does not turn this test into a flake.
            deadline = asyncio.get_running_loop().time() + 2.0
            while asyncio.get_running_loop().time() < deadline:
                if calls >= 2 and engine.state.quality == "stale":
                    break
                await asyncio.sleep(0.002)
            assert calls >= 2
            assert engine.state.quality == "stale"
            assert engine._watchdog_task is not None and not engine._watchdog_task.done()
        finally:
            await engine.stop_task()

    asyncio.run(scenario())


def test_rejection_is_logged_again_after_the_window(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    settings.risk.max_stop_ticks = 1

    engine._process(_tick(DAY_ONE))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1)))
    engine._process(_tick(DAY_ONE + timedelta(minutes=5)))

    assert len(_risk_events(store)) == 2
    assert engine.state.block_count == 3


def _feed_bars(engine, start: datetime, count: int):
    for index in range(count):
        stamp = start + timedelta(minutes=index)
        bar = Bar(t=stamp, o=100 + index, h=101 + index, l=99 + index, c=100.5 + index, v=10)
        engine._bars.setdefault("PRIMARY", []).append(bar)


def test_history_passthrough_on_one_minute(engine):
    _feed_bars(engine, DAY_ONE, 10)
    assert len(engine.history("1m", 100)) == 10
    assert len(engine.history("1m", 4)) == 4


def test_history_resamples_open_high_low_close_volume(engine):
    _feed_bars(engine, DAY_ONE, 10)
    candles = engine.history("5m", 100)
    assert len(candles) == 2
    first = candles[0]
    assert first["o"] == 100  # first open of the bucket
    assert first["c"] == 104.5  # last close of the bucket
    assert first["h"] == 105  # max high
    assert first["l"] == 99  # min low
    assert first["v"] == 50  # summed volume
    second = candles[1]
    assert second["o"] == 105
    assert second["c"] == 109.5


def test_strategy_bars_resamples_and_drops_the_open_bucket(engine):
    engine.settings.strategy.timeframe = "5m"
    start = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)
    for index in range(10):
        engine._bars["PRIMARY"].append(
            Bar(
                t=start + timedelta(minutes=index),
                o=100 + index,
                h=101 + index,
                l=99 + index,
                c=100.5 + index,
                v=10,
            )
        )
    bars = engine._strategy_bars(start + timedelta(minutes=10))["PRIMARY"]
    assert len(bars) == 2
    first = bars[0]
    assert first.t == start
    assert first.o == 100
    assert first.c == 104.5
    assert first.h == 105
    assert first.l == 99
    assert first.v == 50
    second = bars[1]
    assert second.t == start + timedelta(minutes=5)
    assert second.o == 105
    assert second.c == 109.5


def test_history_rejects_an_unknown_timeframe(engine):
    import pytest

    with pytest.raises(ValueError):
        engine.history("7m", 10)


def test_history_reads_another_symbol(engine):
    _feed_bars(engine, DAY_ONE, 10)
    engine._bars["ETH"] = [
        Bar(t=DAY_ONE, o=2000, h=2010, l=1990, c=2005, v=3),
        Bar(t=DAY_ONE + timedelta(minutes=1), o=2005, h=2020, l=2000, c=2015, v=4),
    ]
    candles = engine.history("1m", 100, symbol="eth")
    assert [row["c"] for row in candles] == [2005, 2015]
    assert engine.history("1m", 100, symbol="PRIMARY")[0]["c"] == 100.5
    resampled = engine.history("5m", 100, symbol="ETH")
    assert len(resampled) == 1
    assert resampled[0]["h"] == 2020
    assert resampled[0]["v"] == 7


def test_history_rejects_an_unknown_symbol(engine):
    import pytest

    with pytest.raises(ValueError):
        engine.history("1m", 10, symbol="NOPE")


def test_snapshot_publishing_is_rate_limited(settings, store):
    import asyncio

    from server.engine import SNAPSHOT_MIN_INTERVAL_S
    from server.market.feed import MarketFeed

    class BurstFeed(MarketFeed):
        name = "burst"

        def iter_ticks(self):
            for minute in range(60):
                stamp = DAY_ONE + timedelta(minutes=minute)
                yield _tick(stamp)

    published: list[dict] = []

    async def hook(snapshot):
        published.append(snapshot)

    async def scenario():
        settings.feed.replay_speed = 1000.0
        engine = TradingEngine(settings, store, feed=BurstFeed(), strategy=NullStrategy())
        engine.subscribe(hook)
        engine.start()
        await engine.start_task()
        while engine._task is not None and not engine._task.done():
            await asyncio.sleep(0.005)
        return engine

    started = time.monotonic()
    engine = asyncio.run(scenario())
    elapsed = time.monotonic() - started
    assert engine.state.bars_available == 60
    # The limiter uses the wall clock, not the replay clock. Count the real
    # run time, or a slow machine makes this assertion fail without a bug.
    assert len(published) <= int(elapsed / SNAPSHOT_MIN_INTERVAL_S) + 2
    assert 1 <= len(published) < 60


def test_control_actions_force_a_publish(settings, store):
    import asyncio

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())

    async def scenario():
        published: list[dict] = []

        async def hook(snapshot):
            published.append(snapshot)

        engine.subscribe(hook)
        await engine._publish()
        await engine._publish()  # throttled: same window
        engine.pause()
        await engine._publish()  # forced by the control action
        return published

    published = asyncio.run(scenario())
    assert len(published) == 2


def test_snapshot_carries_stats_and_caches_them(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    first = engine.snapshot()["data"]["stats"]
    second = engine.snapshot()["data"]["stats"]
    assert first == second
    assert first["closed"]["trades"] == 0
    # The cache is invalidated when a trade is booked.
    assert engine.stats() is engine.stats()


def test_stats_cache_is_invalidated_after_a_trade(settings, store):
    from server.models import TradeRecord

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.stats()
    trade = TradeRecord(
        id="t1",
        symbol="PRIMARY",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=101.0,
        opened_ts=DAY_ONE,
        closed_ts=DAY_ONE + timedelta(minutes=5),
        pnl_gross=1.0,
        pnl_net=0.9,
        fees=0.1,
        exit_reason="target",
        mode="paper",
        r_multiple=1.0,
    )
    engine._on_trade_closed(trade)
    assert engine.snapshot()["data"]["stats"]["closed"]["trades"] == 1


def test_stopped_okx_engine_seeds_the_chart_from_recent_csv(settings, store):
    from pathlib import Path

    if not Path("data/recent_1m.csv").is_file():
        pytest.skip("missing data/recent_1m.csv")
    settings.feed.provider = "okx"
    settings.instruments.primary = "BTC"
    settings.instruments.items[0].symbol = "BTC"
    settings.strategy.id = "reference"
    settings.strategy.params = {
        "fast": 7,
        "slow": 21,
        "stop_atr": 10.0,
        "rr": 1.0,
        "atr_period": 14,
    }
    engine = TradingEngine(settings, store)
    # The seed is just chart history: it does not seed the candles that the chart reads.
    # strategy or pretend that the feed delivered a piece of information a month ago.
    assert engine.state.bars_available == 0
    assert engine.state.last_bar_ts is None
    assert engine._bars["BTC"] == []
    for timeframe in ("1m", "5m", "15m", "30m"):
        assert len(engine.history(timeframe, 500)) == 500
    snapshot = engine.snapshot()["data"]
    assert len(snapshot["chart"]["candles"]) == 500
    assert snapshot["strategy"]["state_label"] == "Engine stopped"
    assert snapshot["data"]["quality"] == "unknown"
    assert snapshot["data"]["last_bar_ts"] is None


def test_a_holiday_closes_the_engine_session(settings, store):
    settings.calendar.holidays = [date(2026, 1, 15)]
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE))
    assert engine.execution.pending_orders() == []
    assert engine.state.block_reason == "outside_window"


def test_breakeven_moves_the_stop_to_entry_at_the_trigger(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.breakeven_at_r = 1.0
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(
        key="k-be",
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
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    position = engine.execution.position
    assert position is not None
    assert position.stop_price == 90.0
    # 105 is half an R: the stop stays where it was.
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=105.0))
    assert engine.execution.position is not None
    assert engine.execution.position.stop_price == 90.0
    # 111 clears one R (110): the stop moves to the entry plus one tick.
    engine._process(_tick(DAY_ONE + timedelta(minutes=3), price=111.0))
    position = engine.execution.position
    assert position is not None
    assert position.stop_price >= position.entry_price
    assert position.stop_price < 111.0
    # A pullback to the entry closes at break-even, not at the old loss.
    engine._process(_tick(DAY_ONE + timedelta(minutes=4), price=100.0))
    assert engine.execution.position is None
    trade = store.list_trades()[0]
    assert trade["exit_reason"] == "stop"
    assert trade["pnl_net"] >= -5.0  # only fees: the old stop would have lost 10


def test_breakeven_off_keeps_the_original_stop(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.breakeven_at_r = 0.0
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(
        key="k-be-off",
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
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=150.0))
    assert engine.execution.position is not None
    assert engine.execution.position.stop_price == 90.0


def test_trailing_r_follows_the_peak_after_the_trigger(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.trail_after_r = 2.0
    settings.risk.trail_gap_r = 1.0
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(
        key="k-tr",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=300.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    assert engine.execution.position is not None
    # 115 is 1.5 R: below the 2 R trigger, the stop stays at 90.
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=115.0))
    assert engine.execution.position is not None
    assert engine.execution.position.stop_price == 90.0
    # 130 is about 3 R: the stop trails the peak by 1 R, near entry + 2 R.
    engine._process(_tick(DAY_ONE + timedelta(minutes=3), price=130.0))
    position = engine.execution.position
    assert position is not None
    assert 120.0 <= position.stop_price < 125.0
    # A pullback to 110 hits the trailed stop with the gain locked in.
    engine._process(_tick(DAY_ONE + timedelta(minutes=4), price=110.0))
    assert engine.execution.position is None
    trade = store.list_trades()[0]
    assert trade["exit_reason"] == "stop"
    assert trade["pnl_net"] > 15.0


def test_trailing_r_off_keeps_the_original_stop(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.trail_after_r = 0.0
    settings.risk.trail_gap_r = 0.5
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(
        key="k-tr-off",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=300.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=130.0))
    assert engine.execution.position is not None
    assert engine.execution.position.stop_price == 90.0


class _FlipSignalStrategy(_AlwaysSignalStrategy):
    """No signal on the first bar, a short signal from the second bar on."""

    def __init__(self) -> None:
        self.calls = 0

    def evaluate(self, md):
        from server.strategy.base import StrategyOutput

        self.calls += 1
        if self.calls < 2:
            return StrategyOutput(state="active", state_label="Asset")
        output = super().evaluate(md)
        close = md.bars[md.primary][-1].c
        output.signal = output.signal.model_copy(
            update={
                "key": "flip",
                "side": "short",
                "stop_price": close + 5,
                "target_price": close - 50,
            }
        )
        return output


def test_exit_on_opposite_closes_the_open_position(settings, store):
    from server.strategy.base import Signal

    settings.risk.exit_on_opposite = True
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=_FlipSignalStrategy())
    engine.start()
    signal = Signal(
        key="k-long",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=300.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(_tick(DAY_ONE, price=100.0))
    assert engine.execution.position is not None
    # The second bar emits a short signal: the long closes at market.
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=110.0))
    trades = store.list_trades()
    assert len(trades) == 1
    assert trades[0]["exit_reason"] == "opposite"
    assert trades[0]["pnl_net"] > 0
    assert engine.snapshot()["data"]["risk"]["limits"]["exit_on_opposite"] == 1.0


def test_exit_on_opposite_off_keeps_the_position_open(settings, store):
    from server.strategy.base import Signal

    settings.risk.exit_on_opposite = False
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=_FlipSignalStrategy())
    engine.start()
    signal = Signal(
        key="k-long-off",
        side="long",
        reason="test",
        ts=DAY_ONE,
        stop_price=90.0,
        target_price=300.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        DAY_ONE,
    )
    engine._process(_tick(DAY_ONE, price=100.0))
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=110.0))
    assert engine.execution.position is not None
    assert store.list_trades() == []
    assert engine.snapshot()["data"]["risk"]["limits"]["exit_on_opposite"] == 0.0


def test_startup_backfill_does_not_mark_the_live_feed_outdated(settings, store, monkeypatch):
    """The OKX backfill replays hours of old candles in milliseconds.

    Measuring those against the wall clock printed "outdated feed: last candle
    375 min ago; entries blocked" on every start (seen in the owner's
    terminal.db). Backfill ticks are history (live=False): freshness waits for
    the first live tick.
    """
    from server.market.okx import aligned_ticks
    from server.models import Bar

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.provider = "okx"
    engine.start()
    old = DAY_ONE - timedelta(minutes=375)
    series = {"BTC": [Bar(t=old, o=1.0, h=1.1, l=0.9, c=1.05, v=10.0)]}
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    for tick in aligned_ticks(series, live=False):
        engine._process(tick)
    assert engine.state.quality != "stale"
    assert engine.state.block_reason != "stale_data"
    assert not any("outdated" in event["message"] for event in store.list_events(limit=20))

    live = next(aligned_ticks({"BTC": [Bar(t=DAY_ONE, o=1.0, h=1.1, l=0.9, c=1.05, v=10.0)]}, live=True))
    engine._process(live)
    assert engine.state.quality == "ok"
    assert engine._live_tick_seen is True


def test_watchdog_still_flags_a_dead_feed_after_the_first_live_tick_fails(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.provider = "okx"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))
    engine._check_live_freshness()
    assert engine.state.quality == "stale"
    assert engine.state.block_reason == "stale_data"


def test_public_freshness_limits_follow_the_strategy_timeframe(settings, store):
    settings.strategy.timeframe = "4h"
    settings.feed.provider = "public"
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "public"
    ok_ms, stale_ms = engine._freshness_limits_ms()
    assert ok_ms == 4 * 3600 * 1000 + 180_000
    assert stale_ms == 4 * 3600 * 1000 + 900_000


def test_old_public_candle_blocks_a_new_entry(settings, store, monkeypatch):
    settings.strategy.timeframe = "4h"
    settings.feed.provider = "public"
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "public"
    engine.start()
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE)
    engine._process(_tick(DAY_ONE))
    engine.execution.cancel_all()
    engine.state.orders = list(engine.execution.orders)

    # A 4h candle that closed 4h19m ago is past the 4h15m stale limit.
    candle = DAY_ONE + timedelta(hours=4, minutes=1)
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(hours=8, minutes=20))
    engine._process(_tick(candle))

    assert engine.state.quality == "stale"
    assert engine.state.block_reason == "stale_data"
    assert engine.execution.pending_orders() == []


def test_partial_exit_takes_fraction_and_keeps_the_rest(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.partial_exit_at_r = 1.0
    settings.risk.partial_exit_fraction = 0.5
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(key="k-partial", side="long", reason="test", ts=DAY_ONE, stop_price=90.0, target_price=200.0)
    engine.execution.arm(
        RiskDecision(approved=True, units=10, risk_per_unit=1.0), signal, "PRIMARY", 100.0, DAY_ONE
    )
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    assert engine.execution.position is not None
    assert engine.execution.position.units == 10
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=111.0))
    position = engine.execution.position
    assert position is not None
    assert position.units == 5
    assert position.partial_taken is True
    trades = store.list_trades()
    assert trades[0]["exit_reason"] == "partial"


def test_pyramid_adds_units_after_the_trigger(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.pyramid_at_r = 1.0
    settings.risk.pyramid_add_fraction = 0.5
    settings.risk.max_pyramid_adds = 1
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(key="k-pyr", side="long", reason="test", ts=DAY_ONE, stop_price=90.0, target_price=200.0)
    engine.execution.arm(
        RiskDecision(approved=True, units=10, risk_per_unit=1.0), signal, "PRIMARY", 100.0, DAY_ONE
    )
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    tick = _tick(DAY_ONE + timedelta(minutes=2), price=111.0)
    add = Signal(key="pyr-add-1", side="long", reason="add", ts=tick.ts, stop_price=90.0, target_price=200.0)
    assert engine._maybe_pyramid(tick, add) is True
    assert engine.execution.has_pending()
    engine._process(_tick(DAY_ONE + timedelta(minutes=3), price=111.0))
    position = engine.execution.position
    assert position is not None
    assert position.units == 15
    assert position.pyramid_adds == 1


def test_reentry_after_stop_arms_once_on_reclaim(settings, store):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    settings.risk.reentry_after_stop = 1
    settings.risk.reentry_window_bars = 3
    settings.risk.close_at_session_end = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.start()
    engine._process(_tick(DAY_ONE, price=100.0))
    signal = Signal(key="k-re", side="long", reason="test", ts=DAY_ONE, stop_price=90.0, target_price=200.0)
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0), signal, "PRIMARY", 100.0, DAY_ONE
    )
    engine._process(_tick(DAY_ONE + timedelta(minutes=1), price=100.0))
    engine._process(_tick(DAY_ONE + timedelta(minutes=2), price=85.0))
    assert engine.execution.position is None
    assert engine._reentry is not None
    engine._process(_tick(DAY_ONE + timedelta(minutes=3), price=101.0))
    orders = [order for order in engine.execution.orders if order.signal_key.startswith("reentry:")]
    assert len(orders) == 1
