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

from typing import Any

# One cap for the recent rejections the engine keeps and the snapshot serves.
REJECTION_RECENT_LIMIT = 5


def _ascii(value: Any) -> str:
    """Labels and values stay ASCII, so they read the same anywhere."""
    text = "".join(ch for ch in str(value) if 32 <= ord(ch) < 127)
    return text.strip() or "?"


def explain_rejection(code: str, facts: Any | None = None) -> str:
    """Name the gate and show its limit and the current value.

    ``facts`` is a ``RiskDecision`` or a mapping with ``gate``, ``limit`` and
    ``current``. Without facts the code is the only honest line: the gate is not
    invented from the message.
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
        return label
    return f"{label}: " + ", ".join(parts)
