"""Timezone and session helpers. No instrument knowledge."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from .config import SessionTemplate
from .models import SessionInfo


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def to_zone(clock: datetime, timezone_name: str) -> datetime:
    if clock.tzinfo is None:
        clock = clock.replace(tzinfo=timezone.utc)
    return clock.astimezone(ZoneInfo(timezone_name))


def parse_hhmm(value: str) -> tuple[int, int]:
    hours, minutes = value.split(":")
    return int(hours), int(minutes)


def session_open_utc(template: SessionTemplate, day: date) -> datetime:
    """UTC instant of the session open for ``day`` in the template timezone."""
    local_open = datetime.combine(
        day, template.open_time, tzinfo=ZoneInfo(template.timezone)
    )
    return local_open.astimezone(timezone.utc)


def session_window(
    local: datetime, open_at: time, close_at: time
) -> tuple[datetime, datetime]:
    """Open and close instants of the session that contains (or precedes) ``local``.

    Las sesiones que cruzan la medianoche se anclan al dia en que abrieron: a
    las 02:00 sigue siendo la sesion de ayer, y solo cambia cuando abre la
    siguiente. Sin esto nunca constaban abiertas y el cambio de dia partia la
    sesion en dos a las 00:00.
    """
    open_ts = local.replace(hour=open_at.hour, minute=open_at.minute, second=0, microsecond=0)
    close_ts = local.replace(hour=close_at.hour, minute=close_at.minute, second=0, microsecond=0)
    if (close_at.hour, close_at.minute) <= (open_at.hour, open_at.minute):
        if local < open_ts:
            open_ts -= timedelta(days=1)
        else:
            close_ts += timedelta(days=1)
    return open_ts, close_ts


def phase_for(local: datetime, open_ts: datetime, close_ts: datetime) -> str:
    """Phase of ``local`` inside one session window.

    La fase de cierre dura una hora tambien cuando el cierre cae a las 23:xx;
    antes el recorte a la 23 dejaba esa sesion sin fase de cierre. Es la unica
    regla que comparten el motor y el calendario.
    """
    if local < open_ts:
        return "pre"
    if local < close_ts:
        return "open"
    if local < close_ts + timedelta(hours=1):
        return "close"
    return "closed"


def session_for(clock: datetime, template: SessionTemplate) -> SessionInfo:
    """Return the session window that contains (or precedes) ``clock``."""
    local = to_zone(clock, template.timezone)
    open_ts, close_ts = session_window(local, template.open_time, template.close_time)
    # El dia de la sesion es el del open anclado: a las 02:00 sigue siendo ayer.
    session_day = open_ts.date()
    trading_day = session_day.weekday() in template.weekdays
    is_open = trading_day and open_ts <= local < close_ts
    phase = phase_for(local, open_ts, close_ts) if trading_day else "closed"

    return SessionInfo(
        id=f"{session_day.isoformat()}:{template.name}",
        label=template.name,
        is_open=is_open,
        open_ts=open_ts,
        close_ts=close_ts,
        phase=phase,  # type: ignore[arg-type]
    )


def same_session(a: SessionInfo | None, b: SessionInfo | None) -> bool:
    if a is None or b is None:
        return False
    return a.id == b.id
