"""The paper forward test: 40 closed paper trades with a profit factor above 1.335.

The 0.2.80 research was picked on 2024-2026 prices. The honest next step is a
forward test on paper money with the same rules: 40 closed trades since the
0.2.80 release, and the test passes when the profit factor is above 1.335.
This module only reads closed paper trades; it never places an order.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Iterable

PAPER_GOAL_START = "2026-12-23T00:00:00+00:00"
TARGET_TRADES = 40
TARGET_PF = 1.335
FLAT_EPSILON = 1e-9


def _field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _moment(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str) and value.strip():
        try:
            moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def paper_goal(
    trades: Iterable[Any] | None,
    *,
    start: str | datetime = PAPER_GOAL_START,
    target_trades: int = TARGET_TRADES,
    target_pf: float = TARGET_PF,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Progress of the paper forward test, safe to send in the snapshot.

    Only closed paper trades at or after ``start`` with a finite ``pnl_net``
    count. A flat trade counts as a trade but is neither a win nor a loss.
    ``profit_factor`` is ``None`` while there is no losing trade (it cannot be
    divided by zero); ``on_track`` is still true when there are wins and no
    losses. ``reached`` needs both: at least ``target_trades`` closed trades
    and a profit factor above ``target_pf``.
    """
    start_at = _moment(start) or _moment(PAPER_GOAL_START)
    assert start_at is not None
    current = _moment(now) or datetime.now(timezone.utc)
    target_count = max(1, int(target_trades))
    target_ratio = float(target_pf)

    rows: list[tuple[datetime, int, float, float | None]] = []
    for index, trade in enumerate(trades or []):
        mode = _field(trade, "mode", "paper")
        if mode not in (None, "paper"):
            continue
        closed = _moment(_field(trade, "closed_ts"))
        if closed is None or closed < start_at:
            continue
        pnl = _number(_field(trade, "pnl_net"))
        if pnl is None:
            continue
        r_value = _number(_field(trade, "r_multiple"))
        rows.append((closed, index, pnl, r_value))
    rows.sort(key=lambda row: (row[0], row[1]))

    count = len(rows)
    wins = sum(1 for row in rows if row[2] > FLAT_EPSILON)
    losses = sum(1 for row in rows if row[2] < -FLAT_EPSILON)
    flat = count - wins - losses
    gross_profit = sum(row[2] for row in rows if row[2] > FLAT_EPSILON)
    gross_loss = sum(-row[2] for row in rows if row[2] < -FLAT_EPSILON)
    net = sum(row[2] for row in rows)
    r_values = [row[3] for row in rows if row[3] is not None]
    avg_r = sum(r_values) / len(r_values) if r_values else 0.0
    has_losses = gross_loss > 0
    has_wins = gross_profit > 0
    profit_factor = gross_profit / gross_loss if has_losses else None
    on_track = (has_wins and not has_losses) or (
        profit_factor is not None and profit_factor > target_ratio
    )
    reached = count >= target_count and on_track
    if reached:
        status = "passed"
    elif on_track:
        status = "on_track"
    elif count > 0:
        status = "below"
    else:
        status = "empty"

    running = 0.0
    peak = 0.0
    max_drawdown = 0.0
    for row in rows:
        running += row[2]
        if running > peak:
            peak = running
        drop = peak - running
        if drop > max_drawdown:
            max_drawdown = drop

    days = max(0, (current - start_at).days)
    trades_to_go = max(0, target_count - count)
    progress_pct = min(100.0, (count / target_count) * 100.0)
    return {
        "start": start_at.isoformat(),
        "target_trades": target_count,
        "target_pf": target_ratio,
        "trades": count,
        "wins": wins,
        "losses": losses,
        "flat": flat,
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": round(profit_factor, 4) if profit_factor is not None else None,
        "has_losses": has_losses,
        "has_wins": has_wins,
        "win_rate": round(wins / count, 4) if count else 0.0,
        "avg_r": round(avg_r, 4),
        "net": round(net, 2),
        "max_drawdown": round(max_drawdown, 2),
        "days": days,
        "trades_to_go": trades_to_go,
        "progress_pct": round(progress_pct, 1),
        "on_track": on_track,
        "reached": reached,
        "status": status,
    }
