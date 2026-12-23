#!/usr/bin/env python3
"""Download the public Binance Vision monthly funding-rate files for one symbol.

The OKX public funding-rate history only serves the last three months, so the
multi-year funding series comes from the Binance Vision monthly fundingRate
archives (USDT-M perpetuals, 8h cadence). Each month is one small ZIP; the
rows are merged into one CSV (``ts,instrument,funding_rate,interval_hours``,
oldest first) plus a manifest with the SHA-256, row count and range. Public
market data only: no API key, no account and no order.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = "https://data.binance.vision/data/futures/um/monthly/fundingRate"
HEADER = ["ts", "instrument", "funding_rate", "interval_hours"]
MANIFEST_SUFFIX = ".manifest.json"


def month_list(start: str, end: str) -> list[str]:
    first = datetime.strptime(start, "%Y-%m").date().replace(day=1)
    last = datetime.strptime(end, "%Y-%m").date().replace(day=1)
    months: list[str] = []
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        months.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return months


def _download(url: str, timeout: float = 25.0, retries: int = 4) -> bytes | None:
    request = urllib.request.Request(url, headers={"User-Agent": "ezur-bot-research/1.0"})
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            last = error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = error
        time.sleep(min(6.0, 0.5 * (2**attempt)))
    raise RuntimeError(f"download failed after {retries} tries: {last}")


def rows_from_zip(data: bytes) -> list[tuple[int, float, float]]:
    rows: list[tuple[int, float, float]] = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if not name.endswith(".csv"):
                continue
            text = archive.read(name).decode("utf-8")
            reader = csv.DictReader(io.StringIO(text))
            for item in reader:
                try:
                    ts = int(item["calc_time"])
                    rate = float(item["last_funding_rate"])
                    hours = float(item.get("funding_interval_hours") or 8)
                except (KeyError, TypeError, ValueError):
                    continue
                if ts <= 0 or rate != rate:
                    continue
                rows.append((ts, rate, hours))
    return rows


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(rows: dict[int, tuple[int, float, float]], out_csv: Path, symbol: str) -> int:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_csv.with_suffix(out_csv.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for ts in sorted(rows):
            _, rate, hours = rows[ts]
            stamp = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat()
            writer.writerow([stamp, symbol, f"{rate:.10g}", f"{hours:g}"])
    os.replace(tmp, out_csv)
    return len(rows)


def write_manifest(out_csv: Path, manifest_path: Path, *, symbol: str, start: str, end: str) -> dict[str, Any]:
    with out_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    manifest = {
        "schema": "ezur-bot.binance-funding.v1",
        "source": BASE + f"/{symbol}",
        "instrument": symbol,
        "rows": len(rows),
        "first_ts": rows[0]["ts"] if rows else None,
        "last_ts": rows[-1]["ts"] if rows else None,
        "start_month": start,
        "end_month": end,
        "sha256": sha256_file(out_csv),
        "bytes": out_csv.stat().st_size,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_dataset(out_csv: Path, manifest_path: Path | None = None) -> list[str]:
    manifest_path = manifest_path or out_csv.with_suffix(out_csv.suffix + MANIFEST_SUFFIX)
    problems: list[str] = []
    if not out_csv.is_file():
        return [f"missing dataset {out_csv}"]
    if not manifest_path.is_file():
        return [f"missing manifest {manifest_path}"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        return [f"unreadable manifest {manifest_path}: {error}"]
    if manifest.get("sha256") != sha256_file(out_csv):
        problems.append("sha256 mismatch")
    if manifest.get("bytes") != out_csv.stat().st_size:
        problems.append("bytes mismatch")
    with out_csv.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header != HEADER:
            problems.append(f"header mismatch: {header!r} != {HEADER!r}")
            return problems
        rows = list(reader)
    if manifest.get("rows") != len(rows):
        problems.append(f"rows mismatch: manifest {manifest.get('rows')} != file {len(rows)}")
    if rows:
        if manifest.get("first_ts") != rows[0][0]:
            problems.append("first_ts mismatch")
        if manifest.get("last_ts") != rows[-1][0]:
            problems.append("last_ts mismatch")
        stamps = [row[0] for row in rows]
        if stamps != sorted(stamps) or len(set(stamps)) != len(stamps):
            problems.append("timestamps are not strictly increasing")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download Binance Vision monthly funding rates (paper research only)")
    parser.add_argument("--symbol", help="Binance USDT-M symbol, for example BTCUSDT")
    parser.add_argument("--start", help="first month, YYYY-MM")
    parser.add_argument("--end", help="last month, YYYY-MM")
    parser.add_argument("--out", help="CSV path")
    parser.add_argument("--pause", type=float, default=0.15, help="seconds between months")
    parser.add_argument("--verify", metavar="CSV", help="check a CSV against its .manifest.json and exit")
    args = parser.parse_args(argv)

    if args.verify:
        problems = verify_dataset(Path(args.verify))
        if problems:
            for problem in problems:
                print(f"FAIL {args.verify}: {problem}", flush=True)
            return 1
        print(f"OK {args.verify}: sha256, bytes, rows and range match its manifest", flush=True)
        return 0
    missing = [name for name in ("symbol", "start", "end", "out") if not getattr(args, name)]
    if missing:
        parser.error("--symbol, --start, --end and --out are required (or use --verify CSV)")
    rows: dict[int, tuple[int, float, float]] = {}
    months = month_list(args.start, args.end)
    for index, month in enumerate(months, start=1):
        name = f"{args.symbol}-fundingRate-{month}.zip"
        data = _download(f"{BASE}/{args.symbol}/{name}")
        if data is None:
            print(f"{month}: missing", flush=True)
            continue
        fresh = 0
        for ts, rate, hours in rows_from_zip(data):
            if ts not in rows:
                rows[ts] = (ts, rate, hours)
                fresh += 1
        print(f"{month}: {fresh} rows, kept {len(rows)}", flush=True)
        if args.pause > 0 and index < len(months):
            time.sleep(args.pause)
    out_csv = Path(args.out)
    count = write_csv(rows, out_csv, args.symbol)
    manifest = write_manifest(out_csv, out_csv.with_suffix(out_csv.suffix + MANIFEST_SUFFIX), symbol=args.symbol, start=args.start, end=args.end)
    print(f"wrote {count} rows to {out_csv} sha256 {manifest['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
