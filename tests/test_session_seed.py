"""The demo session seed follows the instrument's own clock."""

from __future__ import annotations

from datetime import date, datetime, timezone

from server import main
from server.config import Settings

FIXED = datetime(2026, 12, 15, 2, 0, tzinfo=timezone.utc)  # Monday 21:00 in New York


def test_the_seed_day_uses_the_session_timezone(monkeypatch):
    settings = Settings()
    assert settings.instruments.template_for(settings.instruments.primary).timezone == "America/New_York"

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return FIXED.astimezone(tz) if tz is not None else FIXED.replace(tzinfo=None)

    class FixedDate(date):
        @classmethod
        def today(cls):
            return date(2026, 12, 15)  # still Tuesday in UTC

    monkeypatch.setattr(main, "datetime", FixedDateTime)
    monkeypatch.setattr(main, "date", FixedDate)

    # Tuesday has not started in New York: the latest session is Monday.
    assert main.default_session_date(settings) == "2026-12-14"


def test_a_template_without_weekdays_still_uses_its_zone(monkeypatch):
    from types import SimpleNamespace

    template = SimpleNamespace(timezone="America/New_York", weekdays=set())
    settings = SimpleNamespace(instruments=SimpleNamespace(
        primary="BTC", template_for=lambda _name: template))

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return FIXED.astimezone(tz) if tz is not None else FIXED.replace(tzinfo=None)

    class FixedDate(date):
        @classmethod
        def today(cls):
            return date(2026, 12, 15)  # still Tuesday in UTC

    monkeypatch.setattr(main, "datetime", FixedDateTime)
    monkeypatch.setattr(main, "date", FixedDate)

    # No weekday matches, so the fallback is today in New York, not in UTC.
    assert main.default_session_date(settings) == "2026-12-14"
