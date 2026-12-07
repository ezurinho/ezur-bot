from __future__ import annotations

from datetime import date, datetime, time, timezone
import pytest
from zoneinfo import ZoneInfo

from server.config import SessionTemplate, Settings
from server.market.instruments import RollPlan, third_friday
from server.market.sessions import Calendar
from server.timeutil import session_for


def test_third_friday_is_always_a_friday():
    for month in (3, 6, 9, 12):
        day = third_friday(2026, month)
        assert day.weekday() == 4
        assert 15 <= day.day <= 21


def test_roll_plan_returns_a_contract_with_expiry():
    plan = RollPlan(root="ABC")
    contract = plan.active(date(2026, 1, 15))
    assert contract.symbol.startswith("ABC")
    assert contract.expiry == third_friday(2026, 3)


def test_roll_plan_switches_after_expiry():
    plan = RollPlan(root="ABC")
    before = plan.active(date(2026, 3, 18))
    after = plan.active(date(2026, 3, 20))
    assert before.expiry != after.expiry
    assert after.expiry == third_friday(2026, 6)


def test_roll_plan_rolls_ahead_when_configured():
    plan = RollPlan(root="ABC", roll_days_before=5)
    contract = plan.active(date(2026, 3, 16))
    assert contract.expiry == third_friday(2026, 6)


def test_roll_plan_crosses_the_year_boundary():
    plan = RollPlan(root="ABC")
    contract = plan.active(date(2026, 12, 20))
    assert contract.expiry.year == 2027
    assert "27" in contract.symbol


def _template() -> SessionTemplate:
    return SessionTemplate(
        name="RTH", timezone="America/New_York", open="09:30", close="16:00"
    )


def test_weekend_is_not_a_trading_day():
    calendar = Calendar()
    assert calendar.is_trading_day(date(2026, 1, 17), _template()) is False  # Saturday
    assert calendar.is_trading_day(date(2026, 1, 16), _template()) is True


def test_el_calendario_del_perfil_se_construye_en_un_sitio():
    settings = Settings.model_validate(
        {
            "calendar": {
                "holidays": ["2026-11-27"],
                "early_closes": {"2026-11-30": "13:00"},
            }
        }
    )
    calendar = Calendar.from_config(settings.calendar)
    assert calendar.is_trading_day(date(2026, 11, 27), _template()) is False
    assert calendar.close_time(date(2026, 11, 30), _template()) == time(13, 0)


def test_holidays_are_data_not_code():
    calendar = Calendar(holidays={date(2026, 1, 16)})
    assert calendar.is_trading_day(date(2026, 1, 16), _template()) is False


def test_early_close_overrides_template_close():
    calendar = Calendar(early_closes={date(2026, 11, 27): time(13, 0)})
    assert calendar.close_time(date(2026, 11, 27), _template()) == time(13, 0)
    assert calendar.close_time(date(2026, 11, 30), _template()) == time(16, 0)


def test_session_phases_around_open_and_close():
    calendar = Calendar()
    template = _template()
    pre = calendar.session(datetime(2026, 1, 16, 13, 0, tzinfo=timezone.utc), template)
    assert pre.phase == "pre"
    assert pre.is_open is False

    during = calendar.session(datetime(2026, 1, 16, 15, 0, tzinfo=timezone.utc), template)
    assert during.phase == "open"
    assert during.is_open is True

    after = calendar.session(datetime(2026, 1, 16, 22, 0, tzinfo=timezone.utc), template)
    assert after.is_open is False
    assert after.phase == "closed"


def test_session_on_a_holiday_is_closed():
    calendar = Calendar(holidays={date(2026, 1, 16)})
    session = calendar.session(datetime(2026, 1, 16, 15, 0, tzinfo=timezone.utc), _template())
    assert session.is_open is False
    assert session.phase == "closed"


def _overnight() -> SessionTemplate:
    return SessionTemplate(
        name="NIGHT",
        timezone="America/New_York",
        open="22:00",
        close="06:00",
        weekdays=[0, 1, 2, 3, 4, 5],
    )


def test_una_sesion_nocturna_sigue_abierta_de_madrugada():
    calendar = Calendar()
    local = datetime(2026, 1, 16, 2, 0, tzinfo=ZoneInfo("America/New_York"))

    session = calendar.session(local, _overnight())

    assert session.is_open is True
    assert session.id == "2026-01-15:NIGHT"


def test_el_calendario_y_el_motor_ven_la_misma_sesion_nocturna():
    calendar = Calendar()
    template = _overnight()
    for hour in (21, 22, 23, 2, 6, 7):
        clock = datetime(2026, 1, 16, hour, 0, tzinfo=ZoneInfo("America/New_York"))
        assert calendar.session(clock, template) == session_for(clock, template)


def test_el_calendario_y_el_motor_ven_la_misma_sesion_diurna():
    calendar = Calendar()
    template = _template()
    for hour in (9, 10, 16, 17, 22, 23):
        clock = datetime(2026, 1, 16, hour, 0, tzinfo=ZoneInfo("America/New_York"))
        assert calendar.session(clock, template) == session_for(clock, template)


def test_el_calendario_y_el_motor_ven_igual_un_cierre_tardio():
    calendar = Calendar()
    template = SessionTemplate(
        name="LATE", timezone="America/New_York", open="18:00", close="23:30"
    )
    for hour, minute in ((23, 45), (23, 59)):
        clock = datetime(2026, 1, 16, hour, minute, tzinfo=ZoneInfo("America/New_York"))
        assert calendar.session(clock, template) == session_for(clock, template)


def test_un_cierre_temprano_nocturno_se_ancla_a_la_ventana():
    calendar = Calendar(early_closes={date(2026, 1, 16): time(23, 0)})
    local = datetime(2026, 1, 17, 2, 0, tzinfo=ZoneInfo("America/New_York"))
    session = calendar.session(local, _overnight())
    assert session.close_ts == datetime(
        2026, 1, 16, 23, 0, tzinfo=ZoneInfo("America/New_York")
    )
    assert session.is_open is False


def test_un_cierre_temprano_fuera_de_la_ventana_usa_el_cierre_normal():
    calendar = Calendar(early_closes={date(2026, 1, 16): time(13, 0)})
    local = datetime(2026, 1, 17, 2, 0, tzinfo=ZoneInfo("America/New_York"))
    session = calendar.session(local, _overnight())
    assert session.close_ts == datetime(
        2026, 1, 17, 6, 0, tzinfo=ZoneInfo("America/New_York")
    )
    assert session.is_open is True


def test_una_hora_sin_zona_se_lee_como_utc(monkeypatch):
    import time as time_module

    if not hasattr(time_module, "tzset"):
        pytest.skip("tzset does not exist en esta plataforma")
    # On a machine in New York, a time without a zone was read as local time
    # of the team in the calendar and as UTC in `session_for`: the same candle
    # It fell into different sessions depending on which function I asked.
    monkeypatch.setenv("TZ", "America/New_York")
    time_module.tzset()
    try:
        template = _template()
        naive = datetime(2026, 11, 24, 13, 0)  # 13:00 UTC = 08:00 en Nueva York
        aware = naive.replace(tzinfo=timezone.utc)
        calendar = Calendar()
        session = calendar.session(naive, template)
        assert session == calendar.session(aware, template)
        assert session.is_open is False
        assert calendar.session(naive, template) == session_for(naive, template)
    finally:
        monkeypatch.delenv("TZ", raising=False)
        time_module.tzset()
