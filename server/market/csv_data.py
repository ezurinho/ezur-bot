"""Dataset validation.

Checks the properties a backtest depends on, and reports them as machine
readable codes. No instrument names: the expected symbols come as a list.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class ValidationIssue:
    code: str
    message: str
    row: int | None = None


@dataclass
class ValidationReport:
    ok: bool
    symbols: list[str] = field(default_factory=list)
    rows: int = 0
    sessions: int = 0
    first_ts: datetime | None = None
    last_ts: datetime | None = None
    # Bars that the dataset's own step says are missing inside a day. A hole
    # that crosses midnight is a session break or a holiday, and this report
    # does not have a calendar to tell them apart.
    gaps: int = 0
    # Rows that repeat an instant, even when the two rows write it with
    # different offsets. They are counted so a reader knows how many to drop.
    duplicates: int = 0
    errors: list[ValidationIssue] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "ok": self.ok,
            "symbols": self.symbols,
            "rows": self.rows,
            "sessions": self.sessions,
            "first_ts": self.first_ts.isoformat() if self.first_ts else None,
            "last_ts": self.last_ts.isoformat() if self.last_ts else None,
            "gaps": self.gaps,
            "duplicates": self.duplicates,
            "errors": [
                {"code": issue.code, "message": issue.message, "row": issue.row}
                for issue in self.errors
            ],
        }


def _parse_ts(value: str) -> datetime:
    text = value.strip().replace("Z", "+00:00")
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    # The same instant spelled with another offset is the same bar. Compare
    # and group in UTC, or a duplicate and a local-midnight day can hide.
    return stamp.astimezone(timezone.utc)


def _gaps(values: list[datetime]) -> tuple[int, datetime | None]:
    """Missing bars inside one day, measured against the day's own step.

    The step is the median distance between bars that share a date, so a
    weekend or an overnight break never becomes the ruler. Only holes inside
    a day are reported: there the neighbours are contiguous bars, and an
    overnight hole needs a session calendar this validator does not have.
    A hole counts when its distance is at least half a step past the step.
    """
    ordered = sorted(set(values))
    steps = [
        (b - a).total_seconds()
        for a, b in zip(ordered, ordered[1:], strict=False)
        if a.date() == b.date()
    ]
    if len(steps) < 3:
        return 0, None
    steps.sort()
    step = steps[len(steps) // 2]
    if step <= 0:
        return 0, None
    missing = 0
    first = None
    for a, b in zip(ordered, ordered[1:], strict=False):
        if a.date() != b.date():
            continue
        delta = (b - a).total_seconds()
        if delta <= step * 1.5:
            continue
        hole = int(round(delta / step)) - 1
        if hole < 1:
            continue
        missing += hole
        if first is None:
            first = a
    return missing, first


def validate_dataset(
    path: str | Path, instruments: list[str]
) -> ValidationReport:
    target = Path(path)
    errors: list[ValidationIssue] = []
    if not target.exists():
        return ValidationReport(ok=False, errors=[ValidationIssue("missing_file", str(target))])

    stamps: dict[str, list[datetime]] = {symbol: [] for symbol in instruments}
    seen_unknown: set[str] = set()
    rows = 0

    with target.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = {"ts", "symbol", "o", "h", "l", "c"} - set(reader.fieldnames or [])
        if missing:
            return ValidationReport(
                ok=False,
                errors=[
                    ValidationIssue("missing_columns", f"missing columns: {sorted(missing)}")
                ],
            )
        for index, row in enumerate(reader, start=2):
            rows += 1
            symbol = row["symbol"]
            if symbol not in instruments:
                if symbol not in seen_unknown:
                    seen_unknown.add(symbol)
                    errors.append(
                        ValidationIssue("unknown_symbol", f"{symbol} is not in the instrument list", index)
                    )
                continue
            try:
                stamp = _parse_ts(row["ts"])
            except ValueError:
                errors.append(ValidationIssue("bad_timestamp", row["ts"], index))
                continue
            try:
                open_ = float(row["o"])
                high = float(row["h"])
                low = float(row["l"])
                close = float(row["c"])
            except (TypeError, ValueError):
                errors.append(ValidationIssue("invalid_bar", "non-numeric values", index))
                continue
            if not all(
                math.isfinite(value) for value in (open_, high, low, close)
            ) or low <= 0:
                # `nan`/`inf` pass any comparison (nan < low is false) and
                # a non-positive price breaks the dividing indicators.
                errors.append(
                    ValidationIssue("invalid_bar", "price is not finite and positive", index)
                )
                continue
            if high < low:
                errors.append(ValidationIssue("invalid_bar", "high < low", index))
            elif not (low <= open_ <= high and low <= close <= high):
                # A bar whose body leaves its own range is corrupt even when
                # high >= low: indicators and stops read it as a real move.
                errors.append(
                    ValidationIssue(
                        "invalid_bar", "open or close outside the high-low range", index
                    )
                )
            stamps[symbol].append(stamp)

    gaps = 0
    duplicates = 0
    for symbol in instruments:
        values = stamps[symbol]
        if not values:
            errors.append(ValidationIssue("empty_symbol", f"no data for {symbol}"))
            continue
        if values != sorted(values):
            errors.append(ValidationIssue("unsorted", f"{symbol} is not ordered"))
        if len(values) != len(set(values)):
            count = len(values) - len(set(values))
            duplicates += count
            first = None
            seen = set()
            for stamp in values:
                if stamp in seen:
                    first = stamp
                    break
                seen.add(stamp)
            errors.append(
                ValidationIssue(
                    "duplicate_ts",
                    f"{symbol} has {count} duplicate timestamp(s)"
                    + (f", first at {first.isoformat()}" if first else ""),
                )
            )
        missing, first = _gaps(values)
        if missing:
            gaps += missing
            errors.append(
                ValidationIssue(
                    "gap",
                    f"{symbol} is missing {missing} bar(s) inside a day"
                    + (f", first after {first.isoformat()}" if first else ""),
                )
            )

    sets = [set(values) for values in stamps.values() if values]
    if len(sets) > 1:
        common = set.intersection(*sets)
        union = set.union(*sets)
        if common != union:
            errors.append(
                ValidationIssue(
                    "misaligned",
                    f"{len(union - common)} timestamps do not line up across series",
                )
            )

    all_stamps = [stamp for values in stamps.values() for stamp in values]
    sessions = len({stamp.date() for stamp in all_stamps})
    return ValidationReport(
        ok=not errors,
        symbols=[symbol for symbol in instruments if stamps[symbol]],
        rows=rows,
        sessions=sessions,
        gaps=gaps,
        duplicates=duplicates,
        # The actual CSV window allows you to check the holdout lock without
        # reread the file: the validator has already gone through all the rows.
        first_ts=min(all_stamps) if all_stamps else None,
        last_ts=max(all_stamps) if all_stamps else None,
        errors=errors,
    )
