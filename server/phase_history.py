"""Age and history of phases published by a strategy.

The strategy returns a portrait of its phases on each signal candle. Your
``Phase.ts`` is the time of that candle, not the time the phase changed: subtract
``ts`` would always give the clock zero. That is why age is measured by observing the
state transitions, not the timestamp that the plugin publishes.

The tracker does not decide if a phase is stuck. It only says how long it has been in
current status and what transitions you saw; The judgment is up to whoever reads the card."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Sequence

from .strategy.base import Phase, PhaseStatus

MAX_HISTORY = 5


@dataclass(frozen=True)
class PhaseEvent:
    status: PhaseStatus
    ts: datetime | None


@dataclass(frozen=True)
class PhaseView:
    since: datetime | None
    age_bars: int | None
    changes: int
    history: tuple[PhaseEvent, ...]


@dataclass
class _Track:
    status: PhaseStatus
    since: datetime | None
    changes: int
    history: list[PhaseEvent]


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class PhaseTracker:
    """Follow the phases between evaluations without touching the logic of the strategy."""

    def __init__(self, max_history: int = MAX_HISTORY) -> None:
        self._max_history = max(1, max_history)
        self._tracks: dict[str, _Track] = {}
        self._last_bar_ts: datetime | None = None
        self._bar_minutes = 1

    def reset(self) -> None:
        self._tracks.clear()
        self._last_bar_ts = None
        self._bar_minutes = 1

    def observe(
        self,
        phases: Sequence[Phase],
        *,
        bar_ts: datetime | None,
        bar_minutes: int,
    ) -> None:
        minutes = max(1, int(bar_minutes))
        if minutes != self._bar_minutes:
            # Another frame is another series of candles: the previous age cannot be
            # convert without inventing. The engine also restarts the warmup.
            self._tracks.clear()
            self._bar_minutes = minutes

        stamp = _aware(bar_ts)
        if stamp is not None:
            self._last_bar_ts = stamp

        current = {phase.key: phase for phase in phases}
        for key in list(self._tracks):
            if key not in current:
                del self._tracks[key]

        for key, phase in current.items():
            event_ts = _aware(phase.ts) or self._last_bar_ts
            track = self._tracks.get(key)
            if track is None:
                self._tracks[key] = _Track(
                    status=phase.status,
                    since=event_ts,
                    changes=0,
                    history=[PhaseEvent(phase.status, event_ts)],
                )
                continue

            if phase.status != track.status:
                track.status = phase.status
                track.since = event_ts
                track.changes += 1
                track.history.append(PhaseEvent(phase.status, event_ts))
                if len(track.history) > self._max_history:
                    track.history = track.history[-self._max_history :]
            elif track.since is None and event_ts is not None:
                # The first observation did not have a sail (warmup without bars).
                # From the first known candle the age can be measured.
                track.since = event_ts
                if track.history:
                    track.history[-1] = PhaseEvent(track.status, event_ts)
                else:
                    track.history = [PhaseEvent(track.status, event_ts)]

    def view(self, key: str) -> PhaseView | None:
        track = self._tracks.get(key)
        if track is None:
            return None
        age_bars = None
        if track.since is not None and self._last_bar_ts is not None:
            elapsed = (self._last_bar_ts - track.since).total_seconds()
            age_bars = max(0, int(elapsed // (self._bar_minutes * 60)))
        return PhaseView(
            since=track.since,
            age_bars=age_bars,
            changes=track.changes,
            history=tuple(track.history),
        )
