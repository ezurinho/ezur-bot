"""Analytics summary export: one CSV over every breakdown the dashboard shows.

Pure functions over the closed rows and the saved journal. Every group is cut
by the UTC prefix of `closed_ts`, the same rule `/stats/month-review` and
`/stats/calendar` use, so the file can be checked against the month review
line by line. No lookahead: each row belongs to its own close, and nothing
here estimates a return.

Columns, fixed before the data::

    section,key,trades,measured,wins,losses,flats,win_rate,profit_factor,
    net_pnl,gross_win,gross_loss,avg_r,expectancy

Sections: `overall` (one row, key `all`), `side`, `weekday` (Mon..Sun),
`hour` (UTC `00:00`..`23:00`), `month` (`YYYY-MM`), `hold` (fixed holding-time
band, the same bands as `server.stats.HOLD_BUCKETS`) and `tag` (one row per
journal tag; a trade with two tags counts in both, so tag rows do not add up
to the overall row). A missing ratio is an empty cell, never a zero.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from .stats import HOLD_BUCKETS

SUMMARY_COLUMNS: tuple[str, ...] = (
    "section",
    "key",
    "trades",
    "measured",
    "wins",
    "losses",
    "flats",
    "win_rate",
    "profit_factor",
    "net_pnl",
    "gross_win",
    "gross_loss",
    "avg_r",
    "expectancy",
)

WEEKDAYS: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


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


def _stamp(text: Any) -> datetime | None:
    raw = str(text or "").strip()
    if len(raw) < 10:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _group(rows: list[dict[str, Any]]) -> dict[str, Any]:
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
        # None when there are no measured losses: an empty cell, not a ratio.
        "profit_factor": _round(gross_win / gross_loss) if gross_loss else None,
        "net_pnl": _round(net, 2) if net is not None else None,
        "gross_win": _round(gross_win, 2),
        "gross_loss": _round(gross_loss, 2),
        "avg_r": _round(sum(rs) / len(rs)) if rs else None,
        "expectancy": _round(net / len(pnls), 2) if pnls and net is not None else None,
    }


def _cell(value: Any) -> Any:
    return "" if value is None else value


def _line(section: str, key: str, stats: dict[str, Any]) -> dict[str, Any]:
    row: dict[str, Any] = {"section": section, "key": key}
    for column in SUMMARY_COLUMNS[2:]:
        row[column] = _cell(stats[column])
    return row


def _hold_key(row: dict[str, Any]) -> str | None:
    opened = _stamp(row.get("opened_ts"))
    closed = _stamp(row.get("closed_ts"))
    if opened is None or closed is None:
        return None
    try:
        minutes = (closed - opened).total_seconds() / 60
    except TypeError:
        # One naive and one aware timestamp: the row cannot be placed.
        return None
    if minutes < 0:
        return None
    for key, _, upper in HOLD_BUCKETS:
        if minutes <= upper:
            return key
    return None


def _tag_rows(
    rows: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> list[tuple[str, list[dict[str, Any]]]]:
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        entry = journal.get(str(row.get("id")))
        if not entry:
            continue
        for tag in entry.get("tags") or []:
            name = str(tag).strip()
            if name:
                by_tag.setdefault(name, []).append(row)
    return sorted(by_tag.items(), key=lambda item: item[0])


def summary_rows(
    rows: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Every section in a fixed order; only groups with at least one close."""
    lines: list[dict[str, Any]] = [_line("overall", "all", _group(rows))]

    by_side: dict[str, list[dict[str, Any]]] = {}
    by_weekday: dict[str, list[dict[str, Any]]] = {}
    by_hour: dict[str, list[dict[str, Any]]] = {}
    by_month: dict[str, list[dict[str, Any]]] = {}
    by_hold: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        side = str(row.get("side") or "").strip()
        if side:
            by_side.setdefault(side, []).append(row)
        closed = _stamp(row.get("closed_ts"))
        if closed is not None:
            by_weekday.setdefault(WEEKDAYS[closed.weekday()], []).append(row)
            by_hour.setdefault(f"{closed.hour:02d}:00", []).append(row)
            by_month.setdefault(closed.strftime("%Y-%m"), []).append(row)
        hold = _hold_key(row)
        if hold is not None:
            by_hold.setdefault(hold, []).append(row)

    for key in sorted(by_side):
        lines.append(_line("side", key, _group(by_side[key])))
    for key in WEEKDAYS:
        if key in by_weekday:
            lines.append(_line("weekday", key, _group(by_weekday[key])))
    for key in sorted(by_hour):
        lines.append(_line("hour", key, _group(by_hour[key])))
    for key in sorted(by_month):
        lines.append(_line("month", key, _group(by_month[key])))
    for band, _, _ in HOLD_BUCKETS:
        if band in by_hold:
            lines.append(_line("hold", band, _group(by_hold[band])))
    for tag, tagged in _tag_rows(rows, journal):
        lines.append(_line("tag", tag, _group(tagged)))
    return lines


def summary_csv(rows: list[dict[str, Any]], journal: dict[str, dict[str, Any]]) -> str:
    """The summary as CSV with a fixed column order and `\\n` line ends."""
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer, fieldnames=list(SUMMARY_COLUMNS), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(summary_rows(rows, journal))
    return buffer.getvalue()
