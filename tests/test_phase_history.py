from __future__ import annotations

from datetime import timedelta

from server.phase_history import PhaseTracker
from server.strategy.base import Phase, PhaseStatus
from tests.conftest import NOW


def _phase(status: PhaseStatus = "pending", key: str = "trigger") -> Phase:
    return Phase(key=key, label="Disparo", status=status)


def test_age_counts_signal_bars_in_the_current_status() -> None:
    tracker = PhaseTracker()
    tracker.observe([_phase()], bar_ts=NOW, bar_minutes=15)

    first = tracker.view("trigger")
    assert first is not None
    assert first.age_bars == 0
    assert first.changes == 0
    assert first.since == NOW
    assert [event.status for event in first.history] == ["pending"]

    tracker.observe([_phase()], bar_ts=NOW + timedelta(minutes=45), bar_minutes=15)

    aged = tracker.view("trigger")
    assert aged is not None
    assert aged.age_bars == 3
    assert aged.changes == 0
    assert [event.status for event in aged.history] == ["pending"]


def test_a_status_change_resets_age_and_keeps_the_history() -> None:
    tracker = PhaseTracker()
    tracker.observe([_phase()], bar_ts=NOW, bar_minutes=15)
    tracker.observe([_phase("active")], bar_ts=NOW + timedelta(minutes=15), bar_minutes=15)

    changed = tracker.view("trigger")
    assert changed is not None
    assert changed.age_bars == 0
    assert changed.changes == 1
    assert [event.status for event in changed.history] == ["pending", "active"]

    tracker.observe([_phase("active")], bar_ts=NOW + timedelta(minutes=45), bar_minutes=15)
    aged = tracker.view("trigger")
    assert aged is not None
    assert aged.age_bars == 2
    assert aged.changes == 1

    tracker.observe([_phase()], bar_ts=NOW + timedelta(minutes=60), bar_minutes=15)
    back = tracker.view("trigger")
    assert back is not None
    assert back.age_bars == 0
    assert back.changes == 2
    assert [event.status for event in back.history] == ["pending", "active", "pending"]


def test_history_is_capped_but_the_change_count_is_total() -> None:
    tracker = PhaseTracker(max_history=3)
    for index, status in enumerate(["pending", "active", "pending", "failed", "active", "pending"]):
        tracker.observe(
            [_phase(status)],
            bar_ts=NOW + timedelta(minutes=15 * index),
            bar_minutes=15,
        )

    view = tracker.view("trigger")
    assert view is not None
    assert view.changes == 5
    assert [event.status for event in view.history] == ["failed", "active", "pending"]


def test_a_phase_that_disappears_starts_clean_when_it_returns() -> None:
    tracker = PhaseTracker()
    tracker.observe([_phase()], bar_ts=NOW, bar_minutes=15)
    tracker.observe([_phase(key="other")], bar_ts=NOW + timedelta(minutes=15), bar_minutes=15)

    assert tracker.view("trigger") is None

    tracker.observe([_phase()], bar_ts=NOW + timedelta(minutes=30), bar_minutes=15)
    restarted = tracker.view("trigger")
    assert restarted is not None
    assert restarted.age_bars == 0
    assert restarted.changes == 0
    assert [event.status for event in restarted.history] == ["pending"]


def test_without_a_bar_the_age_is_unknown_not_zero() -> None:
    tracker = PhaseTracker()
    tracker.observe([_phase()], bar_ts=None, bar_minutes=15)

    view = tracker.view("trigger")
    assert view is not None
    assert view.age_bars is None
    assert view.since is None
    assert view.changes == 0
