"""Un reinicio con backfill no puede cerrar una posición en el pasado."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from server.db import Store
from server.engine import TradingEngine
from server.models import Bar, Position, Tick
from server.strategy.base import StrategyOutput, Warmup
from server.strategy.null_strategy import NullStrategy
from server.strategy.reference import ReferenceStrategy
from server.strategy.registry import resolve_strategy



def _engine(tmp_path: Path, settings) -> tuple[TradingEngine, Store]:
    store = Store(tmp_path / "barrier.db")
    engine = TradingEngine(settings, store, strategy=resolve_strategy("null", None), mode="paper")
    return engine, store


def test_ticks_before_the_restored_position_are_skipped(tmp_path, settings):
    engine, store = _engine(tmp_path, settings)
    try:
        primary = settings.instruments.primary
        stamp = datetime(2026, 11, 23, 4, 0, tzinfo=timezone.utc)
        engine.execution.restore(
            Position(
                symbol=primary,
                side="long",
                units=1,
                entry_price=100.0,
                stop_price=99.0,
                target_price=102.0,
                opened_ts=stamp,
            )
        )
        engine.state.position = engine.execution.position
        engine._persist()

        reborn, reborn_store = _engine(tmp_path, settings)
        assert reborn._replay_barrier == stamp

        # vela anterior a la entrada: no debe cerrar nada
        older = Tick(
            ts=stamp - timedelta(minutes=5),
            bars={
                primary: Bar(
                    t=stamp - timedelta(minutes=5), o=98.0, h=98.5, l=97.5, c=98.0, v=1.0
                )
            },
        )
        reborn._process(older)
        assert reborn.state.position is not None
        assert reborn._replay_barrier == stamp
        # La vela vieja alimenta los indicadores, pero no la gestión: si se
        # hubiera ejecutado, el precio 98 habría tocado el stop.
        assert len(reborn._bars[primary]) == 1

        # vela posterior: la barrera se levanta
        newer = Tick(
            ts=stamp + timedelta(minutes=1),
            bars={
                primary: Bar(
                    t=stamp + timedelta(minutes=1), o=100.0, h=100.5, l=99.5, c=100.0, v=1.0
                )
            },
        )
        reborn._process(newer)
        assert reborn._replay_barrier is None
        reborn_store.close()
    finally:
        store.close()


def test_restored_position_warmup_uses_history_without_managing_it(tmp_path, settings):
    """El backfill debe sacar a la estrategia de warmup sin tocar la posición."""

    class WarmupStrategy(NullStrategy):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        def warmup_requirements(self) -> Warmup:
            return Warmup(bars={"*": 2})

        def evaluate(self, md) -> StrategyOutput:  # type: ignore[no-untyped-def]
            self.calls += 1
            return StrategyOutput(state="scanning", state_label="Buscando")

    settings = settings.model_copy(deep=True)
    settings.strategy.timeframe = "1m"
    settings.strategy.timeframe_signal = None
    strategy = WarmupStrategy()
    store = Store(tmp_path / "warmup.db")
    try:
        primary = settings.instruments.primary
        stamp = datetime(2026, 11, 23, 15, 30, tzinfo=timezone.utc)
        engine = TradingEngine(settings, store, strategy=strategy, mode="paper")
        engine.execution.restore(
            Position(
                symbol=primary,
                side="long",
                units=1,
                entry_price=100.0,
                stop_price=99.0,
                target_price=102.0,
                opened_ts=stamp,
            )
        )
        engine.state.position = engine.execution.position
        engine._persist()

        reborn = TradingEngine(settings, store, strategy=strategy, mode="paper")
        reborn.start()
        for minutes in (2, 1):
            old = Tick(
                ts=stamp - timedelta(minutes=minutes),
                bars={
                    primary: Bar(
                        t=stamp - timedelta(minutes=minutes),
                        o=98.0,
                        h=98.5,
                        l=97.5,
                        c=98.0,
                        v=1.0,
                    )
                },
            )
            reborn._process(old)

        assert strategy.calls == 0
        assert len(reborn._bars[primary]) == 2
        assert reborn.state.position is not None

        current = Tick(
            ts=stamp,
            bars={
                primary: Bar(t=stamp, o=100.0, h=100.5, l=99.5, c=100.0, v=1.0)
            },
        )
        reborn._process(current)

        assert strategy.calls == 1
        assert reborn.state.position is not None
    finally:
        store.close()


def test_next_cross_after_restored_position_closes_opens_without_rewarming(
    tmp_path, settings
):
    """Cerrar la posición restaurada no borra el histórico que ya calentó."""

    settings = settings.model_copy(deep=True)
    settings.strategy.timeframe = "1m"
    settings.strategy.timeframe_signal = None
    # Periodos cortos para que el cruce sea legible en la prueba; el riesgo
    # sigue siendo el de la configuración, sin tocarlo.
    settings.strategy.params = {
        "fast": 2,
        "slow": 3,
        "atr_period": 2,
        "stop_atr": 1.0,
        "rr": 1.0,
    }
    store = Store(tmp_path / "after-close.db")
    try:
        primary = settings.instruments.primary
        stamp = datetime(2026, 11, 24, 15, 0, tzinfo=timezone.utc)

        def bar(minutes: int, *, o: float = 10.0, h: float = 10.1, low: float = 9.9, c: float = 10.0) -> Bar:
            return Bar(t=stamp + timedelta(minutes=minutes), o=o, h=h, l=low, c=c, v=1.0)

        engine = TradingEngine(
            settings,
            store,
            strategy=ReferenceStrategy(settings.strategy.params),
            mode="paper",
        )
        engine.execution.restore(
            Position(
                symbol=primary,
                side="long",
                units=1,
                entry_price=10.0,
                stop_price=9.5,
                target_price=12.0,
                opened_ts=stamp,
            )
        )
        engine.state.position = engine.execution.position
        engine._persist()

        reborn = TradingEngine(
            settings,
            store,
            strategy=ReferenceStrategy(settings.strategy.params),
            mode="paper",
        )
        reborn.start()
        assert reborn._replay_barrier == stamp

        # Cinco velas de histórico: suficiente para el calentamiento de esta
        # configuración, pero todas anteriores a la entrada restaurada.
        for minutes in range(-5, 0):
            old = bar(minutes)
            reborn._process(Tick(ts=old.t, bars={primary: old}))

        assert len(reborn._bars[primary]) == 5
        assert reborn.state.position is not None

        # La vela de entrada levanta la barrera sin tocar la posición.
        entry = bar(0, h=10.2, low=9.8)
        reborn._process(Tick(ts=entry.t, bars={primary: entry}))
        assert reborn._replay_barrier is None
        assert reborn.state.position is not None

        # La siguiente vela toca el stop: se cierra la posición restaurada.
        stop_bar = bar(1, low=9.0)
        reborn._process(Tick(ts=stop_bar.t, bars={primary: stop_bar}))
        assert reborn.execution.position is None
        assert reborn.state.position is None
        assert reborn.state.day_stats.trades == 1
        assert len(store.list_trades(limit=10)) == 1

        # El histórico sigue ahí: el siguiente cruce arma una orden sin pasar
        # por warmup y sin resetear los agregadores.
        cross_bar = bar(2, o=10.9, h=11.1, low=10.8, c=11.0)
        reborn._process(Tick(ts=cross_bar.t, bars={primary: cross_bar}))
        ready, detail = reborn._warmup_progress(cross_bar.t)
        assert ready, detail
        assert reborn.execution.has_pending()
        assert reborn._output is not None
        assert reborn._output.state != "warmup"

        # La orden se ejecuta en la vela siguiente: la operación nueva existe.
        fill_bar = bar(3, o=11.0, h=11.3, low=10.9, c=11.2)
        reborn._process(Tick(ts=fill_bar.t, bars={primary: fill_bar}))
        assert reborn.execution.position is not None
        assert reborn.execution.position.symbol == primary
        assert reborn.state.position is not None
        assert reborn.state.day_stats.trades == 1
    finally:
        store.close()


def test_a_duplicate_trade_is_not_inserted_twice(tmp_path, settings):
    from server.models import TradeRecord

    store = Store(tmp_path / "dupes.db")
    try:
        stamp = datetime(2026, 11, 23, 4, 0, tzinfo=timezone.utc)
        trade = TradeRecord(
            symbol="PRIMARY",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=99.0,
            stop_price=99.0,
            target_price=None,
            opened_ts=stamp,
            closed_ts=stamp + timedelta(minutes=3),
            pnl_gross=-1.0,
            fees=0.0,
            pnl_net=-1.0,
            r_multiple=-1.0,
            exit_reason="stop",
            mode="paper",
        )
        first = store.insert_trade(trade)
        second = store.insert_trade(trade)
        assert first > 0
        assert second == first
        assert len(store.list_trades(limit=10)) == 1
    finally:
        store.close()


def test_two_distinct_trades_on_the_same_bar_are_both_kept(tmp_path, settings):
    """La deduplicación no puede comerse una operación real: dos fills distintos
    en la misma vela son dos filas."""
    from server.models import TradeRecord

    store = Store(tmp_path / "distinct.db")
    try:
        stamp = datetime(2026, 11, 23, 4, 0, tzinfo=timezone.utc)
        def trade(exit_price: float) -> TradeRecord:
            return TradeRecord(
                symbol="PRIMARY",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=exit_price,
                stop_price=99.0,
                target_price=None,
                opened_ts=stamp,
                closed_ts=stamp + timedelta(minutes=3),
                pnl_gross=exit_price - 100.0,
                fees=0.0,
                pnl_net=exit_price - 100.0,
                r_multiple=exit_price - 100.0,
                exit_reason="stop",
                mode="paper",
            )

        first = store.insert_trade(trade(99.0))
        second = store.insert_trade(trade(98.5))
        assert first > 0 and second > 0
        assert second != first
        assert len(store.list_trades(limit=10)) == 2
    finally:
        store.close()


def test_migration_removes_a_preexisting_duplicate_and_logs_it(tmp_path, settings):
    """La base ya tenía la fila repetida: el índice no puede crearse sobre ella."""
    import sqlite3

    from server.migrations import apply_migrations

    db = tmp_path / "legacy.db"
    conn = sqlite3.connect(db)
    conn.execute(
        """
        CREATE TABLE trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL, side TEXT NOT NULL, units INTEGER NOT NULL,
            entry_price REAL NOT NULL, exit_price REAL NOT NULL,
            stop_price REAL, target_price REAL,
            opened_ts TEXT NOT NULL, closed_ts TEXT NOT NULL,
            pnl_gross REAL NOT NULL DEFAULT 0, fees REAL NOT NULL DEFAULT 0,
            pnl_net REAL NOT NULL DEFAULT 0, r_multiple REAL NOT NULL DEFAULT 0,
            exit_reason TEXT NOT NULL DEFAULT '', mode TEXT NOT NULL DEFAULT 'paper',
            signal_key TEXT NOT NULL DEFAULT '', diagnostics TEXT NOT NULL DEFAULT '{}'
        )
        """
    )
    row = ("PRIMARY", "long", 1, 100.0, 99.0, None, None,
           "2026-11-23T01:30:00+00:00", "2026-11-23T02:27:00+00:00",
           -1.0, 0.0, -1.0, -1.0, "stop", "paper", "", "{}")
    conn.executemany(
        "INSERT INTO trades (symbol, side, units, entry_price, exit_price, stop_price,"
        " target_price, opened_ts, closed_ts, pnl_gross, fees, pnl_net, r_multiple,"
        " exit_reason, mode, signal_key, diagnostics) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [row, row],
    )
    conn.commit()

    apply_migrations(conn)
    assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 1
    event = conn.execute(
        "SELECT message FROM events WHERE category='maintenance'"
    ).fetchone()
    assert event and "duplicada" in event[0]
    conn.close()
