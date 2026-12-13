from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server.market.csv_data import validate_dataset

START = datetime(2026, 1, 15, 14, 30, tzinfo=timezone.utc)


def _write(path: Path, rows: list[tuple[str, str, float]]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for stamp, symbol, price in rows:
            writer.writerow([stamp, symbol, price, price + 0.5, price - 0.5, price + 0.25, 10])
    return path


def test_valid_dataset_passes(tmp_path):
    rows = []
    for index in range(5):
        stamp = (START + timedelta(minutes=index)).isoformat()
        for offset, symbol in enumerate(("AAA", "BBB")):
            rows.append((stamp, symbol, 100.0 + index + offset))
    report = validate_dataset(_write(tmp_path / "ok.csv", rows), ["AAA", "BBB"])
    assert report.ok is True
    assert report.errors == []
    assert report.rows == 10
    assert report.sessions == 1


def test_misaligned_timestamps_flagged(tmp_path):
    rows = []
    for index in range(3):
        stamp = (START + timedelta(minutes=index)).isoformat()
        rows.append((stamp, "AAA", 100.0 + index))
        if index < 2:
            rows.append((stamp, "BBB", 200.0 + index))
    report = validate_dataset(_write(tmp_path / "bad.csv", rows), ["AAA", "BBB"])
    assert report.ok is False
    assert "misaligned" in [issue.code for issue in report.errors]


def test_a_body_outside_the_bar_range_is_flagged(tmp_path):
    # close above high: high >= low, so the old check let it through.
    path = tmp_path / "range.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for index in range(4):
            stamp = (START + timedelta(minutes=index)).isoformat()
            close = 102.0 if index == 2 else 100.5
            writer.writerow([stamp, "AAA", 100.0, 101.0, 99.0, close, 10])
    report = validate_dataset(path, ["AAA"])

    assert report.ok is False
    assert "open or close outside the high-low range" in [
        issue.message for issue in report.errors
    ]


def test_unknown_symbol_flagged(tmp_path):
    rows = [(START.isoformat(), "AAA", 100.0), (START.isoformat(), "ZZZ", 100.0)]
    report = validate_dataset(_write(tmp_path / "unknown.csv", rows), ["AAA"])
    assert report.ok is False
    assert "unknown_symbol" in [issue.code for issue in report.errors]


def test_empty_symbol_flagged(tmp_path):
    rows = [(START.isoformat(), "AAA", 100.0)]
    report = validate_dataset(_write(tmp_path / "empty.csv", rows), ["AAA", "BBB"])
    assert report.ok is False
    assert "empty_symbol" in [issue.code for issue in report.errors]


def test_missing_file_flagged(tmp_path):
    report = validate_dataset(tmp_path / "nope.csv", ["AAA"])
    assert report.ok is False
    assert report.errors[0].code == "missing_file"


def test_missing_columns_flagged(tmp_path):
    path = tmp_path / "narrow.csv"
    path.write_text("ts,symbol,o\n2026-01-15T14:30:00Z,AAA,1\n", encoding="utf-8")
    report = validate_dataset(path, ["AAA"])
    assert report.ok is False
    assert report.errors[0].code == "missing_columns"


def test_duplicate_timestamps_flagged(tmp_path):
    stamp = START.isoformat()
    rows = [(stamp, "AAA", 100.0), (stamp, "AAA", 101.0)]
    report = validate_dataset(_write(tmp_path / "dup.csv", rows), ["AAA"])
    assert report.ok is False
    assert "duplicate_ts" in [issue.code for issue in report.errors]


def test_a_hole_inside_a_day_is_flagged(tmp_path):
    # 14:30, 14:31, 14:34: two bars are missing and the step is one minute.
    rows = [
        ((START + timedelta(minutes=minute)).isoformat(), "AAA", 100.0 + minute)
        for minute in (0, 1, 4, 5)
    ]
    report = validate_dataset(_write(tmp_path / "hole.csv", rows), ["AAA"])
    assert report.ok is False
    assert report.gaps == 2
    assert "gap" in [issue.code for issue in report.errors]


def test_an_overnight_break_is_not_a_hole(tmp_path):
    # A session that closes at 23:59 and opens at 09:00 is not a hole: the
    # gap crosses midnight and only a calendar could call it missing.
    rows = []
    for minute in range(4):
        stamp = datetime(2026, 1, 15, 23, 56, tzinfo=timezone.utc) + timedelta(minutes=minute)
        rows.append((stamp.isoformat(), "AAA", 100.0 + minute))
    for minute in range(4):
        stamp = datetime(2026, 1, 16, 9, 0, tzinfo=timezone.utc) + timedelta(minutes=minute)
        rows.append((stamp.isoformat(), "AAA", 200.0 + minute))
    report = validate_dataset(_write(tmp_path / "overnight.csv", rows), ["AAA"])
    assert report.ok is True
    assert report.gaps == 0


def test_a_row_with_a_missing_timestamp_is_reported(tmp_path):
    # A hand-edited or truncated line leaves `ts` empty; DictReader hands back
    # an empty string and `_parse_ts` used to run `.strip()` on None.
    path = tmp_path / "truncated.csv"
    path.write_text(
        "ts,symbol,o,h,l,c,v\n"
        ",AAA,100,101,99,100.5,10\n"
        "2026-01-15T14:31:00Z,AAA,100,101,99,100.5,10\n",
        encoding="utf-8",
    )

    report = validate_dataset(path, ["AAA"])

    assert report.ok is False
    assert "bad_timestamp" in [issue.code for issue in report.errors]


def test_the_same_instant_with_two_offsets_is_a_duplicate(tmp_path):
    # 14:30Z and 15:30+01:00 are one bar spelled two ways. Comparing the
    # parsed values as text or as distinct aware datetimes missed it.
    rows = [
        ("2026-01-15T14:30:00Z", "AAA", 100.0),
        ("2026-01-15T15:30:00+01:00", "AAA", 100.0),
    ]

    report = validate_dataset(_write(tmp_path / "offsets.csv", rows), ["AAA"])

    assert report.ok is False
    assert report.duplicates == 1
    issue = next(issue for issue in report.errors if issue.code == "duplicate_ts")
    assert "first at" in issue.message


def test_misaligned_series_say_it_in_english(tmp_path):
    rows = [
        (START.isoformat(), "AAA", 100.0),
        (START.isoformat(), "BBB", 200.0),
        ((START + timedelta(minutes=1)).isoformat(), "AAA", 101.0),
    ]

    report = validate_dataset(_write(tmp_path / "misaligned.csv", rows), ["AAA", "BBB"])

    issue = next(issue for issue in report.errors if issue.code == "misaligned")
    assert "do not line up" in issue.message


def test_report_is_serialisable(tmp_path):
    rows = [(START.isoformat(), "AAA", 100.0)]
    report = validate_dataset(_write(tmp_path / "small.csv", rows), ["AAA"])
    payload = report.as_dict()
    assert payload["ok"] is True
    assert payload["symbols"] == ["AAA"]

def test_precios_no_finitos_o_no_positivos_son_invalidos(tmp_path):
    path = tmp_path / "rotas.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        writer.writerow([START.isoformat(), "AAA", 100, "nan", 99, 100, 10])
        writer.writerow([(START + timedelta(minutes=1)).isoformat(), "AAA", 0, 0.5, 0, 0.25, 10])

    report = validate_dataset(path, ["AAA"])

    assert report.ok is False
    invalid = [issue for issue in report.errors if issue.code == "invalid_bar"]
    assert len(invalid) == 2
