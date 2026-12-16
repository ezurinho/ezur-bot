"""Month in review: one UTC month of closes against the previous one.

Pure functions over the rows the store returns and the saved journal, so the
summary and its markdown export are testable without HTTP. Descriptive only:
a positive month is not evidence of an edge, and a day or a tag is only named
when the month has closes to support it.
"""

from __future__ import annotations

from typing import Any

from .journal_insights import month_calendar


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


def previous_month(month: str) -> str:
    """The YYYY-MM key immediately before `month`, wrapping the year."""
    year, mon = int(month[:4]), int(month[5:])
    if mon == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{mon - 1:02d}"


def _month_rows(rows: list[dict[str, Any]], month: str) -> list[dict[str, Any]]:
    """Rows whose UTC close falls in `month`; a malformed timestamp is skipped."""
    picked: list[dict[str, Any]] = []
    for row in rows:
        closed = str(row.get("closed_ts") or "")
        if len(closed) >= 7 and closed[:7] == month:
            picked.append(row)
    return picked


def _summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    pnls: list[float] = []
    rs: list[float] = []
    for row in rows:
        pnl = _finite(row.get("pnl_net"))
        if pnl is not None:
            pnls.append(pnl)
        r_multiple = _finite(row.get("r_multiple"))
        if r_multiple is not None:
            rs.append(r_multiple)
    wins = [value for value in pnls if value > 0]
    losses = [value for value in pnls if value < 0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    net = sum(pnls) if pnls else None
    return {
        "trades": len(rows),
        "measured": len(pnls),
        "wins": len(wins),
        "losses": len(losses),
        "flats": sum(1 for value in pnls if value == 0),
        "win_rate": _round(len(wins) / len(pnls)) if pnls else None,
        # None when there are no measured losses: the markdown prints the
        # infinite ratio only when the month has wins and zero losses.
        "profit_factor": _round(gross_win / gross_loss) if gross_loss else None,
        "net_pnl": _round(net, 2) if net is not None else None,
        "gross_win": _round(gross_win, 2),
        "gross_loss": _round(gross_loss, 2),
        "avg_r": _round(sum(rs) / len(rs)) if rs else None,
        "expectancy": _round(net / len(pnls), 2) if pnls and net is not None else None,
    }


def _best_worst_day(
    rows: list[dict[str, Any]], month: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    days = [
        day
        for day in month_calendar(rows, month)["days"]
        if day["measured"] > 0 and day["net_pnl"] is not None
    ]
    if not days:
        return None, None

    def view(day: dict[str, Any]) -> dict[str, Any]:
        return {"date": day["date"], "net_pnl": day["net_pnl"], "trades": day["trades"]}

    best = sorted(days, key=lambda day: (-day["net_pnl"], day["date"]))[0]
    worst = sorted(days, key=lambda day: (day["net_pnl"], day["date"]))[0]
    return view(best), view(worst)


def _top_exit_reason(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    counts: dict[str, int] = {}
    for row in rows:
        reason = str(row.get("exit_reason") or "").strip()
        if reason:
            counts[reason] = counts.get(reason, 0) + 1
    if not counts:
        return None
    reason, count = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0]
    return {"reason": reason, "trades": count}


def _best_worst_tag(
    rows: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    tag_trades: dict[str, int] = {}
    tag_net: dict[str, float] = {}
    for row in rows:
        entry = journal.get(str(row.get("id")))
        if not entry:
            continue
        tags = [str(tag) for tag in (entry.get("tags") or []) if str(tag).strip()]
        if not tags:
            continue
        pnl = _finite(row.get("pnl_net"))
        for tag in tags:
            tag_trades[tag] = tag_trades.get(tag, 0) + 1
            if pnl is not None:
                tag_net[tag] = tag_net.get(tag, 0.0) + pnl

    def view(tag: str) -> dict[str, Any]:
        return {
            "tag": tag,
            "net_pnl": _round(tag_net[tag], 2),
            "trades": tag_trades[tag],
        }

    positive = [(tag, value) for tag, value in tag_net.items() if value > 0]
    negative = [(tag, value) for tag, value in tag_net.items() if value < 0]
    best_tag = None
    if positive:
        tag, _ = sorted(
            positive,
            key=lambda item: (-item[1], -tag_trades[item[0]], item[0]),
        )[0]
        best_tag = view(tag)
    worst_tag = None
    if negative:
        tag, _ = sorted(
            negative,
            key=lambda item: (item[1], -tag_trades[item[0]], item[0]),
        )[0]
        worst_tag = view(tag)
    return best_tag, worst_tag


def _delta(current: float | None, previous: float | None, places: int = 4) -> float | None:
    """`current - previous`, or None when either side has nothing measured."""
    if current is None or previous is None:
        return None
    return round(current - previous, places)


def _change(current: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    """How this month differs from the previous one.

    Trade counts always compare. Every money or ratio delta is None when either
    month has nothing measured, so the UI never reads a missing month as zero.
    """
    return {
        "trades": current["trades"] - previous["trades"],
        "measured": current["measured"] - previous["measured"],
        "net_pnl": _delta(current["net_pnl"], previous["net_pnl"], 2),
        "win_rate": _delta(current["win_rate"], previous["win_rate"]),
        "avg_r": _delta(current["avg_r"], previous["avg_r"]),
        "expectancy": _delta(current["expectancy"], previous["expectancy"], 2),
    }


def build_month_review(
    rows: list[dict[str, Any]],
    journal: dict[str, dict[str, Any]],
    month: str,
) -> dict[str, Any]:
    """Summary of one UTC month plus the previous month for comparison.

    `rows` may cover both months or more: each close is assigned by the
    YYYY-MM prefix of its `closed_ts`. The previous month carries the same
    summary shape, so a caller never has to guess which keys exist.
    """
    current_rows = _month_rows(rows, month)
    previous_key = previous_month(month)
    previous_rows = _month_rows(rows, previous_key)
    SUMMARY_KEYS = (
        "trades",
        "measured",
        "wins",
        "losses",
        "flats",
        "win_rate",
        "profit_factor",
        "net_pnl",
        "avg_r",
        "expectancy",
    )
    summary = _summary(current_rows)
    previous_summary = _summary(previous_rows)
    best_day, worst_day = _best_worst_day(current_rows, month)
    best_tag, worst_tag = _best_worst_tag(current_rows, journal)
    reviewed: dict[str, Any] = {
        "month": month,
        **summary,
        "best_day": best_day,
        "worst_day": worst_day,
        "top_exit_reason": _top_exit_reason(current_rows),
        "best_tag": best_tag,
        "worst_tag": worst_tag,
        "previous": {
            "month": previous_key,
            **{key: previous_summary[key] for key in SUMMARY_KEYS},
        },
        "change": _change(summary, previous_summary),
    }
    return reviewed


def _signed(value: float | None, places: int = 2) -> str:
    if value is None:
        return "—"
    rounded = round(value, places)
    return f"{'+' if rounded > 0 else ''}{rounded}"


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{round(value * 100, 1)}%"


def _avg_r(value: float | None) -> str:
    return "—" if value is None else str(round(value, 2))


def _signed_int(value: int) -> str:
    return f"{'+' if value > 0 else ''}{value}"


def _points(value: float | None) -> str:
    """A win-rate difference in percentage points, not a percent change."""
    if value is None:
        return "—"
    pts = round(value * 100, 1)
    return f"{'+' if pts > 0 else ''}{pts} pts"


def _change_line(review: dict[str, Any]) -> str:
    change = review["change"]
    avg_r = change["avg_r"]
    avg_r_text = (
        "—"
        if avg_r is None
        else f"{'+' if round(avg_r, 2) > 0 else ''}{round(avg_r, 2)}"
    )
    return (
        f"Change vs previous: trades {_signed_int(change['trades'])} · "
        f"net {_signed(change['net_pnl'])} · "
        f"win rate {_points(change['win_rate'])} · "
        f"avg R {avg_r_text} · "
        f"expectancy {_signed(change['expectancy'])}"
    )


def _ratio(review: dict[str, Any]) -> str:
    if review["profit_factor"] is not None:
        return str(round(review["profit_factor"], 2))
    if review["measured"] > 0 and review["losses"] == 0 and review["wins"] > 0:
        return "∞"
    return "—"


def _day_text(day: dict[str, Any] | None) -> str:
    if day is None:
        return "—"
    return f"{day['date']} ({_signed(day['net_pnl'])} on {day['trades']} trades)"


def _tag_text(tag: dict[str, Any] | None) -> str:
    if tag is None:
        return "—"
    return f"{tag['tag']} ({_signed(tag['net_pnl'])} on {tag['trades']} trades)"


def month_review_markdown(review: dict[str, Any]) -> str:
    """Plain markdown of a month review; the same figures as the JSON payload."""
    start = str(review.get("start") or "")[:10]
    end = str(review.get("end") or "")[:10]
    span = f" ({start} to {end})" if start and end else ""
    previous = review["previous"]
    top_exit = review.get("top_exit_reason")
    exit_text = "—" if top_exit is None else f"{top_exit['reason']} ({top_exit['trades']})"
    lines: list[str] = [
        "# ezur bot month review",
        "",
        f"Month: {review['month']}{span}.",
        (
            f"Trades: {review['trades']} ({review['measured']} measured) · "
            f"net {_signed(review['net_pnl'])} · win rate {_pct(review['win_rate'])} · "
            f"PF {_ratio(review)} · avg R {_avg_r(review['avg_r'])} · "
            f"expectancy {_signed(review['expectancy'])}"
        ),
        (
            f"Best day: {_day_text(review.get('best_day'))} · "
            f"Worst day: {_day_text(review.get('worst_day'))}"
        ),
        f"Top exit reason: {exit_text}",
        (
            f"Best tag: {_tag_text(review.get('best_tag'))} · "
            f"Worst tag: {_tag_text(review.get('worst_tag'))}"
        ),
        _change_line(review),
        "",
        f"## previous month ({previous['month']})",
        (
            f"Trades: {previous['trades']} ({previous['measured']} measured) · "
            f"net {_signed(previous['net_pnl'])} · win rate {_pct(previous['win_rate'])} · "
            f"PF {_ratio(previous)} · avg R {_avg_r(previous['avg_r'])}"
        ),
        "",
        "Paper trading only. made by ezur",
    ]
    return "\n".join(lines).rstrip() + "\n"
