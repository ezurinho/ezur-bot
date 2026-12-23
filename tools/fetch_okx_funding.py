#!/usr/bin/env python3
"""Resumable OKX public funding-rate backfill for the research datasets.

The public ``/api/v5/public/funding-rate-history`` endpoint returns at most
100 rows per call, newest first, and accepts an ``after`` cursor that walks
backwards in time. This tool pages through that history and writes a CSV
(``ts,instrument,funding_rate``, oldest first) plus a manifest with the
SHA-256, row count and range. No API key, no account and no order: public
market data only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OKX = "https://www.okx.com/api/v5"
FUNDING_HISTORY = "/public/funding-rate-history"
HEADER = ["ts", "instrument", "funding_rate"]
MAX_LIMIT = 100
MANIFEST_SUFFIX = ".manifest.json"


def _request_json(url: str, params: dict[str, str], *, timeout: float = 25.0, retries: int = 5) -> dict[str, Any]:
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(
        f"{url}?{query}",
        headers={"Accept": "application/json", "User-Agent": "ezur-bot-research/1.0"},
    )
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
            last = error
            time.sleep(min(8.0, 0.5 * (2**attempt)))
    raise RuntimeError(f"OKX request failed after {retries} tries: {last}")


def parse_rows(payload: Any) -> list[tuple[int, float]]:
    if not isinstance(payload, dict):
        raise ValueError("OKX payload is not an object")
    code = str(payload.get("code", ""))
    if code != "0":
        raise ValueError(f"OKX error {code}: {payload.get('msg')!r}")
    data = payload.get("data")
    if not isinstance(data, list):
        raise ValueError("OKX payload has no data list")
    rows: list[tuple[int, float]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            ts = int(item["fundingTime"])
            rate = float(item.get("realizedRate") or item.get("fundingRate"))
        except (KeyError, TypeError, ValueError):
            continue
        if ts <= 0 or rate != rate:
            continue
        rows.append((ts, rate))
    return rows


def parse_day(value: str) -> int:
    stamp = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(stamp.timestamp() * 1000)


def fetch_all(inst_id: str, start_ms: int, end_ms: int, *, limit: int = MAX_LIMIT, pause: float = 0.25, log=None) -> list[tuple[int, float]]:
    rows: dict[int, float] = {}
    cursor: int | None = None
    pages = 0
    while True:
        params = {"instId": inst_id, "limit": str(limit)}
        if cursor is not None:
            params["after"] = str(cursor)
        payload = _request_json(OKX + FUNDING_HISTORY, params)
        page = parse_rows(payload)
        if not page:
            break
        fresh = 0
        for ts, rate in page:
            if start_ms <= ts < end_ms and ts not in rows:
                rows[ts] = rate
                fresh += 1
        oldest = min(ts for ts, _ in page)
        pages += 1
        if log is not None:
            stamp = datetime.fromtimestamp(oldest / 1000, tz=timezone.utc).date().isoformat()
            log(f"page {pages}: {len(page)} rows, oldest {stamp}, kept {len(rows)} (+{fresh})")
        if len(page) < limit or oldest <= start_ms or (cursor is not None and oldest >= cursor):
            break
        cursor = oldest
        if pause > 0:
            time.sleep(pause)
    return sorted(rows.items())


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(rows: list[tuple[int, float]], out_csv: Path, inst_id: str) -> int:
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_csv.with_suffix(out_csv.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for ts, rate in rows:
            stamp = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat()
            writer.writerow([stamp, inst_id, f"{rate:.10g}"])
    os.replace(tmp, out_csv)
    return len(rows)


def write_manifest(out_csv: Path, manifest_path: Path, *, inst_id: str, start_ms: int, end_ms: int) -> dict[str, Any]:
    with out_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    manifest = {
        "schema": "ezur-bot.okx-funding.v1",
        "source": OKX + FUNDING_HISTORY,
        "instrument": inst_id,
        "rows": len(rows),
        "first_ts": rows[0]["ts"] if rows else None,
        "last_ts": rows[-1]["ts"] if rows else None,
        "start_ms": start_ms,
        "end_ms": end_ms,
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
    parser = argparse.ArgumentParser(description="Resumable OKX public funding-rate backfill (paper research only)")
    parser.add_argument("--inst", help="OKX instrument, for example BTC-USDT-SWAP")
    parser.add_argument("--start", help="first day kept, YYYY-MM-DD (UTC)")
    parser.add_argument("--end", help="day after the last one kept, YYYY-MM-DD (UTC)")
    parser.add_argument("--out", help="CSV path")
    parser.add_argument("--limit", type=int, default=MAX_LIMIT)
    parser.add_argument("--pause", type=float, default=0.25, help="seconds between pages")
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
    missing = [name for name in ("inst", "start", "end", "out") if not getattr(args, name)]
    if missing:
        parser.error("--inst, --start, --end and --out are required (or use --verify CSV)")
    if not 1 <= args.limit <= MAX_LIMIT:
        parser.error("--limit must be between 1 and 100")
    start_ms = parse_day(args.start)
    end_ms = parse_day(args.end)
    if end_ms <= start_ms:
        parser.error("--end must be after --start")
    out_csv = Path(args.out)
    rows = fetch_all(args.inst, start_ms, end_ms, limit=args.limit, pause=args.pause, log=lambda line: print(line, flush=True))
    count = write_csv(rows, out_csv, args.inst)
    manifest = write_manifest(out_csv, out_csv.with_suffix(out_csv.suffix + MANIFEST_SUFFIX), inst_id=args.inst, start_ms=start_ms, end_ms=end_ms)
    print(f"wrote {count} rows to {out_csv} sha256 {manifest['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
