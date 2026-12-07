"""Session calendar helpers: trading days, holidays and early closes.

Holidays are data, supplied by configuration. The module never assumes a
particular exchange calendar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from ..config import CalendarConfig, SessionTemplate
from ..models import SessionInfo
from ..timeutil import phase_for, session_window, to_zone


@dataclass
class Calendar:
    holidays: set[date] = field(default_factory=set)
    early_closes: dict[date, time] = field(default_factory=dict)

    @classmethod
    def from_config(cls, config: CalendarConfig) -> "Calendar":
        """The profile calendar, built in one place."""
        return cls(holidays=set(config.holidays), early_closes=dict(config.early_closes))

    def is_trading_day(self, day: date, template: SessionTemplate) -> bool:
        if day.weekday() not in template.weekdays:
            return False
        return day not in self.holidays

    def close_time(self, day: date, template: SessionTemplate) -> time:
        return self.early_closes.get(day, template.close_time)

    def session(self, clock: datetime, template: SessionTemplate) -> SessionInfo:
        """The same window that the engine uses, with holidays and early closings.

        The window (opening, closing and night anchor) and phase exit from
        ``timeutil``: this calendar only adds holidays and closures
        early, which the engine does not know. Without that one rule, a closure at
        23:xx was left without a closing phase in one of the two paths."""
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
            # Early closing belongs to the window, not the calendar day:
            # in a night session 23:00 falls before the opening of the
            # closing day. If the candidate leaves the window, the data is not
            # is valid for this template and the normal closure is used.
            if candidate >= normal_close:
                candidate -= timedelta(days=1)
            if candidate > open_ts:
                close_ts = candidate
        # The window also exists on a holiday or a weekend: the engine
        # It is used for summaries and to know if a previous session has already closed.
        # What changes is that it does not open and its phase is "closed".
        return SessionInfo(
            id=f"{session_day.isoformat()}:{template.name}",
            label=template.name,
            is_open=trading and open_ts <= local < close_ts,
            open_ts=open_ts,
            close_ts=close_ts,
            phase=phase_for(local, open_ts, close_ts) if trading else "closed",  # type: ignore[arg-type]
        )
