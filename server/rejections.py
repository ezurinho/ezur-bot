"""Plain description of a rejected signal.

The risk manager already stores why a signal was refused: the gate, its limit
and the value that tripped it. This turns those facts into one readable line,
and it is pure so the engine, the store and the tests share the same wording.

    >>> explain_rejection(
    ...     "max_trades_reached",
    ...     {"gate": "daily trades", "limit": 10, "current": 10},
    ... )
    'daily trades: limit 10, current 10'
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

# One cap for the recent rejections the engine keeps and the snapshot serves.
REJECTION_RECENT_LIMIT = 5

# One window for the rolling count the dashboard shows. The ledger lives in the
# existing kv table: the events table logs one row per interval on purpose, so
# counting events would undercount the signals that were refused.
REJECTION_WINDOW_HOURS = 24
REJECTION_LEDGER_KEY = "rejection_ledger"
REJECTION_LEDGER_MAX = 500

# Un reloj adelantado no debe inventar rechazos: se tolera un desfase pequeno y
# Whatever comes beyond is a broken mark, not a sign that has already occurred.
REJECTION_SKEW_TOLERANCE = timedelta(seconds=60)


def _stamp(value: Any) -> datetime | None:
    try:
        at = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if at.tzinfo is None:
        at = at.replace(tzinfo=timezone.utc)
    return at


def _kept(
    entries: list[dict[str, Any]] | None,
    moment: datetime,
    earliest: datetime | None = None,
) -> list[dict[str, Any]]:
    """Drop unreadable and future timestamps, order by time and cap.

    A timestamp beyond the skew tolerance is a broken mark, not a signal that
    already happened, so it never enters the ledger or the count.
    """
    latest = moment + REJECTION_SKEW_TOLERANCE
    kept: list[dict[str, Any]] = []
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        at = _stamp(entry.get("ts"))
        if at is None or at > latest:
            continue
        if earliest is not None and at < earliest:
            continue
        kept.append({"ts": at.isoformat(), "code": _ascii(entry.get("code"))})
    kept.sort(key=lambda item: item["ts"])
    return kept[-REJECTION_LEDGER_MAX:]


def prune_rejections(
    entries: list[dict[str, Any]] | None, now: datetime | None = None
) -> list[dict[str, Any]]:
    """Keep the ledger inside the window and under the cap."""
    moment = now or datetime.now(timezone.utc)
    cutoff = moment - timedelta(hours=REJECTION_WINDOW_HOURS)
    return _kept(entries, moment, cutoff)


def cap_rejections(
    entries: list[dict[str, Any]] | None, now: datetime | None = None
) -> list[dict[str, Any]]:
    """Cap the saved ledger without hiding the window boundary from the read."""
    return _kept(entries, now or datetime.now(timezone.utc))


def record_rejection(
    entries: list[dict[str, Any]] | None,
    code: str,
    when: datetime,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Adds a reject to the book and returns the book and its entry.

    A single call writes the rejection: the input it returns is the same
    that remains in the book, so the panel and the 24-hour count derive from the same
    rejection instead of saving it twice. ``None`` means that the mark is
    discard (future or broken), not a signal that has already occurred."""
    moment = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
    entry = {"ts": moment.isoformat(), "code": _ascii(code)}
    base = entries if isinstance(entries, list) else []
    # The clock at the top is now, not the mark of rejection: a sign
    # old backfill should not erase what came after.
    saved = cap_rejections([*base, entry], now or datetime.now(timezone.utc))
    kept = any(
        item["ts"] == entry["ts"] and item["code"] == entry["code"]
        for item in saved
    )
    return saved, (entry if kept else None)


def rejection_window_count(
    entries: list[dict[str, Any]] | None, now: datetime | None = None
) -> int:
    """Count the rejections still inside the rolling window."""
    return len(prune_rejections(entries, now))


def _ascii(value: Any) -> str:
    """Labels and values stay ASCII, so they read the same anywhere."""
    text = "".join(ch for ch in str(value) if 32 <= ord(ch) < 127)
    return text.strip() or "?"


def execution_rejection_message(reason: str, diagnostics: Any | None = None) -> str:
    """One sentence for an order the execution engine refused.

    The cancel event already carries the figures that tripped the rule. Without
    them the panel showed only the code or a generic "order not executed".
    """
    facts = diagnostics if isinstance(diagnostics, dict) else {}

    def number(name: str) -> float | None:
        try:
            value = float(facts.get(name))
        except (TypeError, ValueError):
            return None
        return value if value == value else None

    code = _ascii(reason or "unknown")
    if code == "below_min_notional":
        notional = number("notional")
        minimum = number("min_notional")
        if notional is not None and minimum is not None:
            return (
                f"order rejected: notional {notional:.2f} is below the minimum "
                f"{minimum:.2f}"
            )
        return "order rejected: the notional is below the minimum"
    if code in {"gap_through_stop", "gap_through_target"}:
        price = number("candidate_fill" if code == "gap_through_stop" else "bar_open")
        level = number("stop_price" if code == "gap_through_stop" else "target_price")
        side = "stop" if code == "gap_through_stop" else "target"
        if price is not None and level is not None:
            return (
                f"order rejected: the opening price {price:.2f} is already "
                f"through the {side} {level:.2f}"
            )
        return f"order rejected: the opening price is already through the {side}"
    if code == "risk_budget_exceeded":
        budget = number("risk_budget")
        if budget is not None:
            return (
                "order rejected: the fill leaves no units inside the "
                f"{budget:.2f} risk budget"
            )
        return "order rejected: the fill leaves no units inside the risk budget"
    if code == "cooldown_active":
        return "order rejected: the entry cooldown is still active"
    return f"order rejected: {code.replace('_', ' ')}"


def explain_rejection(
    code: str, facts: Any | None = None, *, fallback: str | None = None
) -> str:
    """Name the gate and show its limit and the current value.

    ``facts`` is a ``RiskDecision`` or a mapping with ``gate``, ``limit`` and
    ``current``. Without figures the code is not a sentence a reader can use:
    the caller may pass the message the risk manager wrote, and that message is
    the line. Without a fallback the code stays.
    """
    gate = ""
    limit: Any | None = None
    current: Any | None = None
    if isinstance(facts, dict):
        gate = str(facts.get("gate") or "")
        limit = facts.get("limit")
        current = facts.get("current")
    elif facts is not None:
        gate = str(getattr(facts, "gate", "") or "")
        limit = getattr(facts, "limit", None)
        current = getattr(facts, "current", None)
    label = _ascii(gate or code or "risk gate")
    parts: list[str] = []
    if limit not in (None, ""):
        parts.append(f"limit {_ascii(limit)}")
    if current not in (None, ""):
        parts.append(f"current {_ascii(current)}")
    if not parts:
        return _ascii(fallback) if fallback else label
    return f"{label}: " + ", ".join(parts)
