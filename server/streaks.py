"""Streak and behaviour analytics over closed trades.

Pure functions over the rows the store returns. The sequence is read in close
order (`closed_ts`, then `id`), so the same history always gives the same
answer whatever order the rows arrive in. No lookahead: every trade is judged
by its own closed result, never by a later one, and nothing here estimates a
future return.

Definitions, fixed before the data:

- A close with a finite `pnl_net` above zero is a win, below zero a loss, and
  exactly zero a flat. A flat close is neither a win nor a loss: it breaks a
  running streak and is left out of the win-rate-after sample.
- A close with no finite `pnl_net` is unmeasured: it neither extends nor breaks
  a streak, and it is counted so the dashboard can say it was skipped.
- `after_loss` is the win rate of the decisive close that follows a loss;
  `after_win` the same after a win; `after_two_losses` after two losses in a
  row. Each rate is `null` when the sample is empty.
"""

from __future__ import annotations

from typing import Any


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _round(value: float | None, places: int = 4) -> float | None:
    return None if value is None else round(value, places)


def _id_key(row: dict[str, Any]) -> int:
    try:
        return int(row.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def _ordered(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda row: (str(row.get("closed_ts") or ""), _id_key(row)))


def _kind(pnl: float) -> str:
    if pnl > 0:
        return "win"
    if pnl < 0:
        return "loss"
    return "flat"


def _span() -> dict[str, Any]:
    return {"count": 0, "started_ts": None, "ended_ts": None}


def _following(
    outcomes: list[tuple[str, str | None]], previous_losses: int
) -> dict[str, Any]:
    """Win rate of the decisive close after `previous_losses` losses in a row."""
    trades = 0
    wins = 0
    for index in range(previous_losses, len(outcomes)):
        window = outcomes[index - previous_losses : index]
        if not all(kind == "loss" for kind, _ in window):
            continue
        trades += 1
        if outcomes[index][0] == "win":
            wins += 1
    return {
        "trades": trades,
        "wins": wins,
        "win_rate": _round(wins / trades) if trades else None,
    }


def _after_win(outcomes: list[tuple[str, str | None]]) -> dict[str, Any]:
    trades = 0
    wins = 0
    for index in range(1, len(outcomes)):
        if outcomes[index - 1][0] != "win":
            continue
        trades += 1
        if outcomes[index][0] == "win":
            wins += 1
    return {
        "trades": trades,
        "wins": wins,
        "win_rate": _round(wins / trades) if trades else None,
    }


def build_streak_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Streaks, the current run and the win rate after a loss or a win."""
    sequence: list[tuple[str, str | None]] = []
    for row in _ordered(rows):
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            continue
        stamp = str(row.get("closed_ts") or "").strip() or None
        sequence.append((_kind(pnl), stamp))

    unmeasured = len(rows) - len(sequence)
    flats = sum(1 for kind, _ in sequence if kind == "flat")
    outcomes = [(kind, stamp) for kind, stamp in sequence if kind in ("win", "loss")]

    longest_win = _span()
    longest_loss = _span()
    current_kind = "none"
    current_count = 0
    current_start: str | None = None
    for kind, stamp in sequence:
        if kind == "flat":
            current_kind, current_count, current_start = "none", 0, None
            continue
        if kind == current_kind:
            current_count += 1
        else:
            current_kind, current_count, current_start = kind, 1, stamp
        target = longest_win if kind == "win" else longest_loss
        if current_count > target["count"]:
            target["count"] = current_count
            target["started_ts"] = current_start
            target["ended_ts"] = stamp

    stamps = [stamp for _, stamp in sequence if stamp]
    return {
        "trades": len(rows),
        "measured": len(outcomes),
        "flats": flats,
        "unmeasured": unmeasured,
        "current": {
            "kind": current_kind,
            "count": current_count,
            "started_ts": current_start if current_count else None,
        },
        "longest_win": longest_win,
        "longest_loss": longest_loss,
        "after_loss": _following(outcomes, 1),
        "after_win": _after_win(outcomes),
        "after_two_losses": _following(outcomes, 2),
        "first_ts": stamps[0] if stamps else None,
        "last_ts": stamps[-1] if stamps else None,
    }
