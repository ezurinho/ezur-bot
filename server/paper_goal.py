"""The paper forward test: 40 closed paper trades with a profit factor above 1.335.

The 0.2.80 research was picked on 2024-2026 prices. The honest next step is a
forward test on paper money with the same rules: 40 closed trades since the
0.2.80 release, and the test passes when the profit factor is above 1.335.
This module only reads closed paper trades; it never places an order.

The block also carries the journal numbers that say whether the edge is real:
the average win and the average loss, the payoff ratio, the breakeven win rate
(``avg_loss / (avg_win + avg_loss)``, the win rate that makes the test break
even at this payoff), the expectancy per trade in money and in R, and the
average time in a trade for winners and losers. It also says how long the
money stayed under its best day: ``max_drawdown_days`` is the longest wait
from the trade that went under the high until the curve got back to the high
(or until now), and ``drawdown_days`` is the current wait while the money is
still under the high. Both are 0 when the money never went under the high.

The ride numbers say how bumpy the test was: ``longest_loss_streak`` is the
longest run of losing trades in a row and ``longest_loss_streak_pnl`` the
money lost in that run (the most negative one when two runs tie);
``longest_win_streak`` and ``longest_win_streak_pnl`` are the same for wins;
a flat trade breaks both runs. ``recovery_factor`` is the net money divided
by the deepest fall (``None`` while the money never fell).

``r_histogram`` is the shape of the test in R: five buckets from under -1R to
over 2R with the number of trades in each. Rows without a usable
``r_multiple`` are left out.

The pace numbers say how fast the test is filling: ``trades_per_day`` is the
closed trades divided by the days since the start (``None`` without trades or
elapsed time), ``eta_days`` is the days left at that pace (``None`` without a
pace or once the test is full) and ``eta_date`` is the UTC date the test
closes at that pace (``None`` without ``eta_days``). The pace is a projection
from a small sample, not a promise.
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

PAPER_GOAL_START = "2026-12-23T00:00:00+00:00"
TARGET_TRADES = 40
TARGET_PF = 1.335
FLAT_EPSILON = 1e-9
R_BUCKETS = (
    ("under_-1", "under -1R"),
    ("m1_to_0", "-1R to 0"),
    ("0_to_1", "0 to 1R"),
    ("1_to_2", "1R to 2R"),
    ("over_2", "over 2R"),
)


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


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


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

    ``payoff_ratio`` and ``breakeven_win_rate`` are ``None`` while there is no
    winning or no losing trade; ``avg_hold_hours`` is ``None`` when the rows
    carry no usable ``opened_ts``. ``max_drawdown_days`` counts from the trade
    that took the curve under the high until the trade that got it back to the
    high; while the curve is still under, the wait runs until ``now``.

    ``pf_without_best`` and ``pf_without_top3`` are the profit factor after
    removing the best trade and the 3 best trades (``None`` when no losing
    trade is left or no trade is left); ``net_without_best`` and
    ``net_without_top3`` are the net money of the same remaining trades.
    ``cumulative_pf`` is the profit factor after each trade in close order
    (``None`` before the first loss).

    ``r_std`` is the sample standard deviation of the trade R multiples
    (``None`` under two trades with an R); ``t_stat`` is ``avg_r`` divided by
    its standard error (``None`` without a spread); ``t_trades_needed`` is the
    total number of trades needed for ``t_stat`` to reach 2.0 at this average
    and spread (``None`` once the line is reached, without a positive average
    or without a spread).
    """
    start_at = _moment(start) or _moment(PAPER_GOAL_START)
    assert start_at is not None
    current = _moment(now) or datetime.now(timezone.utc)
    target_count = max(1, int(target_trades))
    target_ratio = float(target_pf)

    rows: list[tuple[datetime, int, float, float | None, float | None]] = []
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
        opened = _moment(_field(trade, "opened_ts"))
        hold: float | None = None
        if opened is not None:
            hours = (closed - opened).total_seconds() / 3600.0
            if hours >= 0 and math.isfinite(hours):
                hold = hours
        rows.append((closed, index, pnl, r_value, hold))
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

    avg_win = gross_profit / wins if wins else 0.0
    avg_loss = gross_loss / losses if losses else 0.0
    payoff_ratio = avg_win / avg_loss if (wins and losses and avg_loss > 0) else None
    breakeven_win_rate = (
        avg_loss / (avg_win + avg_loss)
        if (payoff_ratio is not None and (avg_win + avg_loss) > 0)
        else None
    )
    expectancy = net / count if count else 0.0
    beats_breakeven = (
        (wins / count) > breakeven_win_rate
        if (breakeven_win_rate is not None and count)
        else None
    )
    avg_hold = _mean([row[4] for row in rows if row[4] is not None])
    avg_win_hold = _mean(
        [row[4] for row in rows if row[4] is not None and row[2] > FLAT_EPSILON]
    )
    avg_loss_hold = _mean(
        [row[4] for row in rows if row[4] is not None and row[2] < -FLAT_EPSILON]
    )

    running = 0.0
    peak = 0.0
    max_drawdown = 0.0
    under_since: datetime | None = None
    max_drawdown_days = 0.0
    drawdown_days = 0.0
    longest_loss_streak = 0
    longest_loss_streak_pnl = 0.0
    longest_win_streak = 0
    longest_win_streak_pnl = 0.0
    run_kind = 0
    run_len = 0
    run_pnl = 0.0
    for row in rows:
        closed_at = row[0]
        running += row[2]
        if running > peak:
            peak = running
        if running < peak - FLAT_EPSILON:
            if under_since is None:
                under_since = closed_at
        elif under_since is not None:
            span = max(0.0, (closed_at - under_since).total_seconds() / 86400.0)
            if span > max_drawdown_days:
                max_drawdown_days = span
            under_since = None
        drop = peak - running
        if drop > max_drawdown:
            max_drawdown = drop
        pnl = row[2]
        kind = 1 if pnl > FLAT_EPSILON else -1 if pnl < -FLAT_EPSILON else 0
        if kind == 0:
            run_kind = 0
            run_len = 0
            run_pnl = 0.0
            continue
        if kind == run_kind:
            run_len += 1
            run_pnl += pnl
        else:
            run_kind = kind
            run_len = 1
            run_pnl = pnl
        if kind > 0:
            if run_len > longest_win_streak or (
                run_len == longest_win_streak and run_pnl > longest_win_streak_pnl
            ):
                longest_win_streak = run_len
                longest_win_streak_pnl = run_pnl
        elif run_len > longest_loss_streak or (
            run_len == longest_loss_streak and run_pnl < longest_loss_streak_pnl
        ):
            longest_loss_streak = run_len
            longest_loss_streak_pnl = run_pnl
    if under_since is not None:
        drawdown_days = max(0.0, (current - under_since).total_seconds() / 86400.0)
        if drawdown_days > max_drawdown_days:
            max_drawdown_days = drawdown_days
    recovery_factor = net / max_drawdown if max_drawdown > 0 else None
    r_counts = {key: 0 for key, _label in R_BUCKETS}
    for row in rows:
        r_value = row[3]
        if r_value is None:
            continue
        if r_value < -1.0:
            r_counts["under_-1"] += 1
        elif r_value < 0.0:
            r_counts["m1_to_0"] += 1
        elif r_value < 1.0:
            r_counts["0_to_1"] += 1
        elif r_value <= 2.0:
            r_counts["1_to_2"] += 1
        else:
            r_counts["over_2"] += 1
    r_histogram = [
        {"key": key, "label": label, "count": r_counts[key]} for key, label in R_BUCKETS
    ]

    # Profit dependence: remove the best trade, then the 3 best, and see what
    # the profit factor and the net become. A factor under 1 means the best
    # trades carry the test.
    ordered = sorted((row[2] for row in rows), reverse=True)

    def _without(remove: int) -> tuple[float | None, float]:
        kept = ordered[remove:]
        if not kept:
            return None, 0.0
        kept_profit = sum(value for value in kept if value > FLAT_EPSILON)
        kept_loss = sum(-value for value in kept if value < -FLAT_EPSILON)
        return (kept_profit / kept_loss if kept_loss > 0 else None), sum(kept)

    pf_without_best, net_without_best = _without(1)
    pf_without_top3, net_without_top3 = _without(3)

    cumulative_pf: list[dict[str, Any]] = []
    run_profit = 0.0
    run_loss = 0.0
    for index, row in enumerate(rows, start=1):
        pnl = row[2]
        if pnl > FLAT_EPSILON:
            run_profit += pnl
        elif pnl < -FLAT_EPSILON:
            run_loss += -pnl
        cumulative_pf.append(
            {"trade": index, "pf": round(run_profit / run_loss, 4) if run_loss > 0 else None}
        )

    # Is the edge real yet? The t-statistic of the average trade in R: the
    # average divided by its standard error. Around 2.0 or more is the usual
    # line; under it, luck can still explain the result.
    r_count = len(r_values)
    r_std = (
        math.sqrt(sum((value - avg_r) ** 2 for value in r_values) / (r_count - 1))
        if r_count >= 2
        else None
    )
    t_stat = (
        avg_r / (r_std / math.sqrt(r_count))
        if (r_std is not None and r_std > 0)
        else None
    )
    t_trades_needed = (
        math.ceil((2.0 * r_std / avg_r) ** 2)
        if (r_std is not None and r_std > 0 and avg_r > 0 and t_stat is not None and t_stat < 2.0)
        else None
    )

    days = max(0, (current - start_at).days)
    trades_to_go = max(0, target_count - count)
    progress_pct = min(100.0, (count / target_count) * 100.0)
    elapsed_days = (current - start_at).total_seconds() / 86400.0
    trades_per_day = count / elapsed_days if (count > 0 and elapsed_days > 0) else None
    eta_days = (
        trades_to_go / trades_per_day
        if (trades_per_day is not None and trades_per_day > 0 and trades_to_go > 0)
        else None
    )
    eta_date = (
        (current + timedelta(days=eta_days)).date().isoformat()
        if eta_days is not None
        else None
    )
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
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "payoff_ratio": round(payoff_ratio, 4) if payoff_ratio is not None else None,
        "breakeven_win_rate": (
            round(breakeven_win_rate, 4) if breakeven_win_rate is not None else None
        ),
        "beats_breakeven": beats_breakeven,
        "expectancy": round(expectancy, 2),
        "net": round(net, 2),
        "max_drawdown": round(max_drawdown, 2),
        "max_drawdown_days": round(max_drawdown_days, 2),
        "drawdown_days": round(drawdown_days, 2),
        "longest_loss_streak": longest_loss_streak,
        "longest_loss_streak_pnl": round(longest_loss_streak_pnl, 2),
        "longest_win_streak": longest_win_streak,
        "longest_win_streak_pnl": round(longest_win_streak_pnl, 2),
        "recovery_factor": round(recovery_factor, 4) if recovery_factor is not None else None,
        "r_histogram": r_histogram,
        "pf_without_best": round(pf_without_best, 4) if pf_without_best is not None else None,
        "pf_without_top3": round(pf_without_top3, 4) if pf_without_top3 is not None else None,
        "net_without_best": round(net_without_best, 2),
        "net_without_top3": round(net_without_top3, 2),
        "cumulative_pf": cumulative_pf,
        "r_std": round(r_std, 4) if r_std is not None else None,
        "t_stat": round(t_stat, 4) if t_stat is not None else None,
        "t_trades_needed": t_trades_needed,
        "avg_hold_hours": round(avg_hold, 2) if avg_hold is not None else None,
        "avg_win_hold_hours": (
            round(avg_win_hold, 2) if avg_win_hold is not None else None
        ),
        "avg_loss_hold_hours": (
            round(avg_loss_hold, 2) if avg_loss_hold is not None else None
        ),
        "days": days,
        "trades_to_go": trades_to_go,
        "progress_pct": round(progress_pct, 1),
        "trades_per_day": round(trades_per_day, 2) if trades_per_day is not None else None,
        "eta_days": round(eta_days, 2) if eta_days is not None else None,
        "eta_date": eta_date,
        "on_track": on_track,
        "reached": reached,
        "status": status,
    }
