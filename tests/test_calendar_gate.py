from __future__ import annotations

from datetime import datetime, timezone

from server.config import Settings
from server.db import Store
from server.engine import TradingEngine


def _engine(tmp_path, calendar: dict | None = None):
    settings = Settings.model_validate({"calendar": calendar or {}})
    store = Store(tmp_path / "terminal.db")
    return TradingEngine(settings, store, feed=None), store


def _clock(day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(2026, 11, day, hour, minute, tzinfo=timezone.utc)


def test_un_festivo_cierra_la_sesion_del_motor(tmp_path):
    engine, store = _engine(tmp_path, {"holidays": ["2026-11-27"]})
    try:
        session = engine._session_at(_clock(27, 15))
        assert session.is_open is False
        assert session.phase == "closed"
        assert session.open_ts is not None and session.close_ts is not None
    finally:
        store.close()


def test_sin_festivos_el_motor_abre_como_antes(tmp_path):
    engine, store = _engine(tmp_path)
    try:
        assert engine._session_at(_clock(27, 15)).is_open is True
    finally:
        store.close()


def test_un_cierre_temprano_mueve_el_cierre_del_motor(tmp_path):
    engine, store = _engine(tmp_path, {"early_closes": {"2026-11-27": "13:00"}})
    try:
        before = engine._session_at(_clock(27, 17))
        after = engine._session_at(_clock(27, 18, 30))
        assert before.is_open is True
        assert after.is_open is False
        assert after.close_ts is not None
        assert after.close_ts.astimezone(timezone.utc).hour == 18
    finally:
        store.close()


def test_el_calendario_y_el_motor_ven_igual_un_domingo():
    from server.market.sessions import Calendar
    from server.timeutil import session_for

    template = Settings().instruments.template_for("PRIMARY")
    clock = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
    assert Calendar().session(clock, template) == session_for(clock, template)


def test_update_settings_rebuilds_the_calendar(tmp_path):
    engine, store = _engine(tmp_path)
    try:
        engine.update_settings(
            Settings.model_validate({"calendar": {"holidays": ["2026-11-27"]}})
        )
        assert engine._session_at(_clock(27, 15)).is_open is False
    finally:
        store.close()


def _flatten_engine(tmp_path, *, calendar=None, risk=None, instruments=None):
    from server.strategy.null_strategy import NullStrategy

    payload: dict = {"calendar": calendar or {}, "risk": risk or {}}
    if instruments is not None:
        payload["instruments"] = instruments
    settings = Settings.model_validate(payload)
    store = Store(tmp_path / "terminal.db")
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    return engine, store


def _tick(stamp, price: float = 100.0):
    from server.models import Bar, Tick

    return Tick(
        ts=stamp,
        bars={
            "PRIMARY": Bar(
                t=stamp, o=price, h=price + 1, l=price - 1, c=price, v=10
            )
        },
    )


def _open_position(engine, stamp):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    signal = Signal(
        key="k-flatten",
        side="long",
        reason="test",
        ts=stamp,
        stop_price=50.0,
        target_price=200.0,
    )
    engine.execution.arm(
        RiskDecision(approved=True, units=1, risk_per_unit=1.0),
        signal,
        "PRIMARY",
        100.0,
        stamp,
    )
    engine._process(_tick(stamp))


def test_un_cierre_temprano_plana_la_posicion_antes_del_cierre_normal(tmp_path):
    engine, store = _flatten_engine(
        tmp_path,
        calendar={"early_closes": {"2026-11-27": "13:00"}},
        risk={"session_close_time": "15:55"},
    )
    try:
        engine.start()
        _open_position(engine, _clock(27, 15))  # 10:00 en Nueva York
        assert engine.execution.position is not None
        engine._process(_tick(_clock(27, 17, 54)))  # 12:54 local: aún abierta
        assert engine.execution.position is not None
        engine._process(_tick(_clock(27, 17, 56)))  # 12:56 local: margen vencido
        assert engine.execution.position is None
        assert engine.store.list_trades()[0]["exit_reason"] == "session_close"
    finally:
        store.close()


def test_una_sesion_nocturna_no_cierra_la_posicion_al_empezar(tmp_path):
    engine, store = _flatten_engine(
        tmp_path,
        risk={"session_close_time": "05:55"},
        instruments={
            "primary": "PRIMARY",
            "items": [
                {"symbol": "PRIMARY", "role": "primary", "session_template": "NIGHT"}
            ],
            "templates": [
                {
                    "name": "NIGHT",
                    "timezone": "America/New_York",
                    "open": "22:00",
                    "close": "06:00",
                    "weekdays": [0, 1, 2, 3, 4],
                }
            ],
        },
    )
    try:
        engine.start()
        _open_position(engine, _clock(28, 3, 30))  # 22:30 local del 27
        assert engine.execution.position is not None
        engine._process(_tick(_clock(28, 4, 1)))  # 23:01 local: la sesión sigue
        assert engine.execution.position is not None
        engine._process(_tick(_clock(28, 10, 56)))  # 05:56 local: cierre pedido
        assert engine.execution.position is None
        assert engine.store.list_trades()[0]["exit_reason"] == "session_close"
    finally:
        store.close()


def test_el_margen_se_mide_desde_el_cierre_temprano(tmp_path):
    engine, store = _flatten_engine(
        tmp_path,
        calendar={"early_closes": {"2026-11-27": "13:00"}},
        risk={"session_close_time": "15:00"},  # una hora de margen
    )
    try:
        engine.start()
        _open_position(engine, _clock(27, 15))  # 10:00 local
        assert engine.execution.position is not None
        engine._process(_tick(_clock(27, 16, 59)))  # 11:59 local: aún abierta
        assert engine.execution.position is not None
        engine._process(_tick(_clock(27, 17, 1)))  # 12:01 local: margen vencido
        assert engine.execution.position is None
    finally:
        store.close()


def test_una_sesion_que_termina_sin_tick_plana_en_la_siguiente(tmp_path):
    engine, store = _flatten_engine(tmp_path, risk={"session_close_time": "15:55"})
    try:
        engine.start()
        _open_position(engine, _clock(27, 15))  # viernes 10:00 local
        assert engine.execution.position is not None
        # El fin de semana no trae ticks: el primero del lunes plana la
        # posición en el borde del viernes, no al cierre del lunes.
        friday = engine._session_at(_clock(27, 15))
        engine._process(_tick(_clock(30, 14, 30)))  # lunes 09:30 local
        assert engine.execution.position is None
        trade = engine.store.list_trades()[0]
        assert trade["exit_reason"] == "session_close"
        closed = datetime.fromisoformat(trade["closed_ts"])
        assert closed.astimezone(timezone.utc).hour == 21  # 16:00 EST
        # El resumen de la sesión cuenta la operación cerrada en su borde.
        trades, wins, losses, pnl = engine._session_closed_stats(friday)
        assert (trades, wins, losses) == (1, 0, 1)
        assert pnl < 0
    finally:
        store.close()


def test_una_orden_pendiente_no_cruza_una_sesion_sin_ticks(tmp_path):
    from server.models import RiskDecision
    from server.strategy.base import Signal

    engine, store = _flatten_engine(tmp_path)
    try:
        engine.start()
        engine._process(_tick(_clock(27, 15)))  # fija la sesión del viernes
        signal = Signal(
            key="k-gap",
            side="long",
            reason="test",
            ts=_clock(27, 15),
            stop_price=90.0,
        )
        order = engine.execution.arm(
            RiskDecision(approved=True, units=1, risk_per_unit=1.0),
            signal,
            "PRIMARY",
            100.0,
            _clock(27, 15),
        )
        assert order is not None
        assert engine.execution.pending_orders()
        engine._process(_tick(_clock(30, 14, 30)))  # lunes 09:30 local
        assert engine.execution.pending_orders() == []
    finally:
        store.close()
