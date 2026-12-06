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


def in_window(minute_of_day: int, start: str, end: str) -> bool:
    """Whether a minute falls in a half-open window that may wrap midnight.

    ``22:00-06:00`` covers 22:00 through 05:59, not the empty set a plain
    ``start <= m < end`` would see. Equal endpoints mean an empty window, the
    same answer both callers had before; the risk manager and the random-entry
    benchmark must agree on the edge or one path approves what the other drops.
    """
    first_h, first_m = parse_hhmm(start)
    last_h, last_m = parse_hhmm(end)
    first = first_h * 60 + first_m
    last = last_h * 60 + last_m
    if first < last:
        return first <= minute_of_day < last
    if first > last:
        return minute_of_day >= first or minute_of_day < last
    return False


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
    """Return the session window that contains (or precedes) ``clock``.

    La única implementación es ``Calendar.session``: una segunda copia aquí
    divergía en una hora sin zona (esta la leía como UTC y el calendario como
    hora del equipo) y no podía ver festivos ni cierres tempranos.
    """
    from .market.sessions import Calendar

    return Calendar().session(clock, template)


def same_session(a: SessionInfo | None, b: SessionInfo | None) -> bool:
    if a is None or b is None:
        return False
    return a.id == b.id
