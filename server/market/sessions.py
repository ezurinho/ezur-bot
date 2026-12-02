"""Session calendar helpers: trading days, holidays and early closes.

Holidays are data, supplied by configuration. The module never assumes a
particular exchange calendar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from ..config import SessionTemplate
from ..models import SessionInfo
from ..timeutil import phase_for, session_window


@dataclass
class Calendar:
    holidays: set[date] = field(default_factory=set)
    early_closes: dict[date, time] = field(default_factory=dict)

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
        local = clock.astimezone(ZoneInfo(template.timezone))
        open_ts, close_ts = session_window(local, template.open_time, template.close_time)
        session_day = open_ts.date()

        if not self.is_trading_day(session_day, template):
            return SessionInfo(
                id=f"{session_day.isoformat()}:{template.name}",
                label=template.name,
                is_open=False,
                phase="closed",
            )

        close_at = self.close_time(session_day, template)
        close_ts = close_ts.replace(
            hour=close_at.hour, minute=close_at.minute, second=0, microsecond=0
        )
        is_open = open_ts <= local < close_ts
        return SessionInfo(
            id=f"{session_day.isoformat()}:{template.name}",
            label=template.name,
            is_open=is_open,
            open_ts=open_ts,
            close_ts=close_ts,
            phase=phase_for(local, open_ts, close_ts),  # type: ignore[arg-type]
        )
