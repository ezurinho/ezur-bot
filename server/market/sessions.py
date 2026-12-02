"""Session calendar helpers: trading days, holidays and early closes.

Holidays are data, supplied by configuration. The module never assumes a
particular exchange calendar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from ..config import SessionTemplate, Settings
from ..models import SessionInfo
from ..timeutil import phase_for, session_window, to_zone


@dataclass
class Calendar:
    holidays: set[date] = field(default_factory=set)
    early_closes: dict[date, time] = field(default_factory=dict)

    @classmethod
    def from_settings(cls, settings: Settings) -> "Calendar":
        """El calendario del perfil, construido en un solo sitio."""
        return cls(
            holidays=set(settings.calendar.holidays),
            early_closes=dict(settings.calendar.early_closes),
        )

    def is_trading_day(self, day: date, template: SessionTemplate) -> bool:
        if day.weekday() not in template.weekdays:
            return False
        return day not in self.holidays

    def close_time(self, day: date, template: SessionTemplate) -> time:
        return self.early_closes.get(day, template.close_time)

    def session(self, clock: datetime, template: SessionTemplate) -> SessionInfo:
        """La misma ventana que usa el motor, con festivos y cierres tempranos.

        La ventana (apertura, cierre y anclaje nocturno) y la fase salen de
        ``timeutil``: este calendario solo anade los festivos y el cierre
        temprano, que el motor no conoce. Sin esa unica regla, un cierre a las
        23:xx se quedaba sin fase de cierre en uno de los dos caminos.
        """
        local = to_zone(clock, template.timezone)
        open_ts, close_ts = session_window(local, template.open_time, template.close_time)
        session_day = open_ts.date()

        trading = self.is_trading_day(session_day, template)
        normal_close = close_ts
        if trading:
            close_at = self.close_time(session_day, template)
            candidate = close_ts.replace(
                hour=close_at.hour, minute=close_at.minute, second=0, microsecond=0
            )
            # El cierre temprano pertenece a la ventana, no al día natural:
            # en una sesión nocturna las 23:00 caen antes de la apertura del
            # día de cierre. Si el candidato se sale de la ventana, el dato no
            # es válido para esta plantilla y se usa el cierre normal.
            if candidate >= normal_close:
                candidate -= timedelta(days=1)
            if candidate > open_ts:
                close_ts = candidate
        # La ventana existe también en un festivo o un fin de semana: el motor
        # la usa para resúmenes y para saber si una sesión anterior ya cerró.
        # Lo que cambia es que no abre y su fase es "closed".
        return SessionInfo(
            id=f"{session_day.isoformat()}:{template.name}",
            label=template.name,
            is_open=trading and open_ts <= local < close_ts,
            open_ts=open_ts,
            close_ts=close_ts,
            phase=phase_for(local, open_ts, close_ts) if trading else "closed",  # type: ignore[arg-type]
        )
