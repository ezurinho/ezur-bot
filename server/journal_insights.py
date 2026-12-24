"""Journal analytics: per-tag insights, tag rename rules, markdown export and
monthly calendar.

Pure functions over the rows the store already returns, so every number can be
tested without HTTP and the API stays a thin layer.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

# Same limits the journal editor enforces; the rename endpoint shares them so a
# merged tag cannot smuggle in a name the editor would have rejected.
JOURNAL_TAGS_MAX = 5
JOURNAL_TAG_MAX = 24


def normalize_tag(raw: Any) -> str:
    """A tag as stored: trimmed, lowercase, non-empty and within the length cap."""
    tag = str(raw).strip().lower()
    if not tag:
        raise ValueError("a tag cannot be empty")
    if len(tag) > JOURNAL_TAG_MAX:
        raise ValueError(f"tags are at most {JOURNAL_TAG_MAX} characters")
    return tag


def rename_tag_in_tags(tags: list[str], old: str, new: str) -> list[str]:
    """Replace `old` with `new` in one tag list, keeping order and dropping repeats.

    Renaming into a tag the entry already carries merges the two: the list only
    stays the same length or shrinks, so the five-tag cap still holds and no
    entry loses a different tag to make room.
    """
    renamed: list[str] = []
    for tag in tags:
        value = new if tag == old else tag
        if value and value not in renamed:
            renamed.append(value)
    return renamed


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


def _group(tag: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    measured: list[float] = []
    rs: list[float] = []
    for row in rows:
        pnl = _finite(row.get("pnl_net"))
        if pnl is not None:
            measured.append(pnl)
        r_multiple = _finite(row.get("r_multiple"))
        if r_multiple is not None:
            rs.append(r_multiple)
    wins = sum(1 for value in measured if value > 0)
    losses = sum(1 for value in measured if value < 0)
    net = sum(measured) if measured else None
    return {
        "tag": tag,
        "trades": len(rows),
        "measured": len(measured),
        "wins": wins,
        "losses": losses,
        "flats": sum(1 for value in measured if value == 0),
        "win_rate": _round(wins / len(measured)) if measured else None,
        "net_pnl": _round(net, 2),
        "avg_r": _round(sum(rs) / len(rs)) if rs else None,
        # Expectancy per measured trade in money: what one average close adds.
        "expectancy": _round(net / len(measured)) if measured and net is not None else None,
    }


def _journaled_rows(
    trades: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Trades that carry a saved journal entry (a note, tags, or both)."""
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for row in trades:
        entry = journal.get(str(row.get("id")))
        if not entry:
            continue
        note = str(entry.get("note") or "").strip()
        tags = [str(tag) for tag in (entry.get("tags") or []) if str(tag).strip()]
        if not note and not tags:
            continue
        pairs.append((row, {"note": note, "tags": tags}))
    return pairs


def build_journal_insights(
    trades: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Per-tag performance for journaled trades plus the untagged note-only group.

    A trade with two tags counts in both tag rows; totals across tags are not
    additive. `untagged` holds journaled trades with a note but no tag, and
    `journaled` counts every trade with a saved entry.
    """
    pairs = _journaled_rows(trades, journal)
    by_tag: dict[str, list[dict[str, Any]]] = {}
    untagged_rows: list[dict[str, Any]] = []
    for row, entry in pairs:
        tags = entry["tags"]
        if not tags:
            untagged_rows.append(row)
            continue
        for tag in tags:
            by_tag.setdefault(tag, []).append(row)
    groups = [_group(tag, rows) for tag, rows in by_tag.items()]
    # Best net first, then more trades, then name: the useful tags surface.
    groups.sort(
        key=lambda item: (
            -(item["net_pnl"] if item["net_pnl"] is not None else float("-inf")),
            -item["trades"],
            item["tag"],
        )
    )
    return {
        "journaled": len(pairs),
        "groups": groups,
        "untagged": _group("untagged", untagged_rows),
    }


def _signed(value: float | None, places: int = 2) -> str:
    if value is None:
        return "—"
    rounded = round(value, places)
    return f"{'+' if rounded > 0 else ''}{rounded}"


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{round(value * 100, 1)}%"


def journal_markdown(
    trades: list[dict[str, Any]],
    journal: dict[str, dict[str, Any]],
    start: str | None = None,
    end: str | None = None,
) -> str:
    """Plain markdown journal: tag summary first, then one block per entry."""
    pairs = _journaled_rows(trades, journal)
    insights = build_journal_insights(trades, journal)
    if start or end:
        span = f"from {start or 'the start'} to {end or 'now'}"
    else:
        span = "all saved trades"
    lines: list[str] = [
        "# ezur bot journal",
        "",
        f"Range: {span}.",
        f"Journaled trades: {len(pairs)}.",
        "",
        "## tag summary",
        "",
    ]
    summary_rows = list(insights["groups"])
    untagged = insights["untagged"]
    if untagged["trades"] > 0:
        summary_rows.append(untagged)
    if summary_rows:
        lines.append("| tag | trades | win rate | net | avg R |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for item in summary_rows:
            avg_r = "—" if item["avg_r"] is None else f"{round(item['avg_r'], 2)}"
            lines.append(
                f"| {item['tag']} | {item['trades']} | {_pct(item['win_rate'])} | "
                f"{_signed(item['net_pnl'])} | {avg_r} |"
            )
    else:
        lines.append("No tagged trades yet.")
    lines.extend(["", "## entries", ""])
    if not pairs:
        lines.append("No journal entries yet.")
    for row, entry in pairs:
        when = str(row.get("closed_ts") or "—")[:16].replace("T", " ")
        side = str(row.get("side") or "—")
        symbol = str(row.get("symbol") or "—")
        pnl = _signed(_finite(row.get("pnl_net")))
        lines.append(f"### {when} · {side} {symbol} · {pnl}")
        if entry["note"]:
            lines.append(f"note: {entry['note']}")
        if entry["tags"]:
            lines.append(f"tags: {', '.join(entry['tags'])}")
        lines.append("")
    lines.append("Paper trading only. made by ezur")
    return "\n".join(lines).rstrip() + "\n"


def parse_month(value: str | None) -> str:
    """Validate YYYY-MM; default to the current UTC month."""
    if value is None or not value.strip():
        now = datetime.now(timezone.utc)
        return f"{now.year:04d}-{now.month:02d}"
    text = value.strip()
    if len(text) != 7 or text[4] != "-" or not (text[:4].isdigit() and text[5:].isdigit()):
        raise ValueError("month must be YYYY-MM")
    year, month = int(text[:4]), int(text[5:])
    if not 1 <= month <= 12 or not 1970 <= year <= 9999:
        raise ValueError("month must be YYYY-MM")
    return f"{year:04d}-{month:02d}"


def month_bounds(month: str) -> tuple[str, str]:
    """First instant of the month and first instant of the next one, UTC ISO."""
    year, mon = int(month[:4]), int(month[5:])
    start = datetime(year, mon, 1, tzinfo=timezone.utc)
    if mon == 12:
        end = datetime(year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        end = datetime(year, mon + 1, 1, tzinfo=timezone.utc)
    return start.isoformat(), end.isoformat()


def month_calendar(trades: list[dict[str, Any]], month: str) -> dict[str, Any]:
    """Daily net result and trade count for one month, grouped by UTC close day.

    Only days with at least one close are listed; the dashboard draws the full
    grid. A close without P&L still counts as a trade, with no money added.
    """
    days: dict[str, dict[str, Any]] = {}
    for row in trades:
        closed = str(row.get("closed_ts") or "")
        if len(closed) < 10 or closed[:7] != month:
            continue
        key = closed[:10]
        bucket = days.setdefault(
            key,
            {"date": key, "trades": 0, "measured": 0, "wins": 0, "losses": 0, "net_pnl": 0.0},
        )
        bucket["trades"] += 1
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            continue
        bucket["measured"] += 1
        bucket["net_pnl"] += pnl
        if pnl > 0:
            bucket["wins"] += 1
        elif pnl < 0:
            bucket["losses"] += 1
    ordered = []
    for key in sorted(days):
        bucket = days[key]
        bucket["net_pnl"] = round(bucket["net_pnl"], 2) if bucket["measured"] else None
        ordered.append(bucket)
    return {"month": month, "days": ordered}


def _day_of(value: Any) -> str | None:
    text = str(value or "")
    if len(text) < 10 or text[4] != "-" or text[7] != "-":
        return None
    try:
        date.fromisoformat(text[:10])
    except ValueError:
        return None
    return text[:10]


def _week_bounds(day: str) -> tuple[str, str]:
    """Monday and Sunday of the ISO week that holds ``day`` (UTC dates)."""
    monday = date.fromisoformat(day) - timedelta(days=date.fromisoformat(day).weekday())
    return monday.isoformat(), (monday + timedelta(days=6)).isoformat()


def _bucket_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    measured: list[float] = []
    rs: list[float] = []
    for row in rows:
        pnl = _finite(row.get("pnl_net"))
        if pnl is not None:
            measured.append(pnl)
        r_multiple = _finite(row.get("r_multiple"))
        if r_multiple is not None:
            rs.append(r_multiple)
    wins = sum(1 for value in measured if value > 0)
    losses = sum(1 for value in measured if value < 0)
    return {
        "trades": len(rows),
        "measured": len(measured),
        "wins": wins,
        "losses": losses,
        "flats": sum(1 for value in measured if value == 0),
        "win_rate": _round(wins / len(measured)) if measured else None,
        "net_pnl": _round(sum(measured), 2) if measured else None,
        "avg_r": _round(sum(rs) / len(rs)) if rs else None,
    }


def _digest_entry(row: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "trade_id": int(row.get("id") or 0),
        "symbol": str(row.get("symbol") or ""),
        "side": str(row.get("side") or ""),
        "opened_ts": row.get("opened_ts"),
        "closed_ts": row.get("closed_ts"),
        "r_multiple": _round(_finite(row.get("r_multiple"))),
        "pnl_net": _round(_finite(row.get("pnl_net")), 2),
        "exit_reason": row.get("exit_reason"),
        "note": entry["note"],
        "tags": entry["tags"],
    }


def build_journal_digest(
    trades: list[dict[str, Any]], journal: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Notes and results by UTC close day and by week (Monday to Sunday).

    Every closed trade counts in its day and week stats; a journal entry is
    listed under the day its trade closed. Days and weeks are newest first.
    A trade with a note and no tag still counts as journaled. `notes` counts
    the journaled trades that carry a note; `journaled` counts every entry.
    A trade without a close time is left out of the days, weeks, totals and tags.
    """
    pairs = _journaled_rows(trades, journal)
    by_id = {str(row.get("id")): entry for row, entry in pairs}
    days: dict[str, list[dict[str, Any]]] = {}
    weeks: dict[str, list[dict[str, Any]]] = {}
    entries: list[dict[str, Any]] = []
    for row in trades:
        day = _day_of(row.get("closed_ts"))
        if day is None:
            continue
        days.setdefault(day, []).append(row)
        week_start, _ = _week_bounds(day)
        weeks.setdefault(week_start, []).append(row)
        entry = by_id.get(str(row.get("id")))
        if entry is not None:
            entries.append(_digest_entry(row, entry))
    entries.sort(key=lambda item: (str(item.get("closed_ts") or ""), item["trade_id"]), reverse=True)
    entries_by_day: dict[str, list[dict[str, Any]]] = {}
    for item in entries:
        entries_by_day.setdefault(str(item.get("closed_ts") or "")[:10], []).append(item)
    day_rows: list[dict[str, Any]] = []
    for day in sorted(days, reverse=True):
        stats = _bucket_stats(days[day])
        day_entries = entries_by_day.get(day, [])
        notes = sum(1 for item in day_entries if item["note"])
        day_rows.append({"date": day, **stats, "notes": notes, "entries": day_entries})
    week_rows: list[dict[str, Any]] = []
    for week_start in sorted(weeks, reverse=True):
        rows = weeks[week_start]
        stats = _bucket_stats(rows)
        _, week_end = _week_bounds(week_start)
        notes = sum(1 for row in rows if (by_id.get(str(row.get("id"))) or {}).get("note"))
        week_rows.append({"week_start": week_start, "week_end": week_end, **stats, "notes": notes})
    closed_rows = [row for rows in days.values() for row in rows]
    totals = _bucket_stats(closed_rows)
    totals["journaled"] = len(entries)
    totals["notes"] = sum(1 for item in entries if item["note"])
    insights = build_journal_insights(closed_rows, journal)
    return {
        "entries": entries,
        "days": day_rows,
        "weeks": week_rows,
        "totals": totals,
        "tags": insights["groups"],
    }
