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
