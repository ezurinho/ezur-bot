#!/usr/bin/env python3
"""Resumable OKX public-candle backfill for the multi-year research datasets.

The public ``/api/v5/market/history-candles`` endpoint returns at most 100
candles per call, newest first, and accepts an ``after`` cursor that walks
backwards in time. This tool pages through that history, checkpoints after
every page and writes the exact CSV the backtester reads
(``ts,symbol,o,h,l,c,v``, oldest first). A run can stop at any page and the
next call continues from the saved cursor: nothing is downloaded twice and no
row is invented. No API key, no account and no order: public market data only.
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
from typing import Any, Callable, Iterable

OKX = "https://www.okx.com/api/v5"
HISTORY_CANDLES = "/market/history-candles"
HEADER = ["ts", "symbol", "o", "h", "l", "c", "v"]
BARS = ("15m", "1H", "4H", "1D")
MAX_LIMIT = 100
MANIFEST_SUFFIX = ".manifest.json"

Row = tuple[int, float, float, float, float, float]


def _request_json(url: str, params: dict[str, str], *, timeout: float = 25.0, retries: int = 5) -> dict[str, Any]:
    """GET a JSON object with bounded retries and backoff on network/5xx errors."""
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


def parse_candles(payload: Any) -> list[Row]:
    """Rows of a history-candles response as ``(ts_ms, o, h, low, c, v)``.

    A non-zero OKX code is an error, not an empty page. Junk rows are dropped
    (bad timestamp, non-positive price, NaN), never turned into zeroes.
    """
    if not isinstance(payload, dict):
        raise ValueError("OKX payload is not an object")
    code = str(payload.get("code", ""))
    if code != "0":
        raise ValueError(f"OKX error {code}: {payload.get('msg')!r}")
    data = payload.get("data")
    if not isinstance(data, list):
        raise ValueError("OKX payload has no data list")
    rows: list[Row] = []
    for item in data:
        if not isinstance(item, list) or len(item) < 6:
            continue
        try:
            ts = int(item[0])
            o, h, low, c, v = (float(item[index]) for index in range(1, 6))
        except (TypeError, ValueError):
            continue
        values = (o, h, low, c, v)
        if ts <= 0 or any(value != value or value < 0 for value in values):
            continue
        if min(o, h, low, c) <= 0:
            continue
        rows.append((ts, o, h, low, c, v))
    return rows


def okx_page(inst_id: str, bar: str, limit: int = MAX_LIMIT) -> Callable[[int], list[Row]]:
    """A page fetcher: given the ``after`` cursor (ms), return older candles."""

    def fetch(cursor: int) -> list[Row]:
        payload = _request_json(
            OKX + HISTORY_CANDLES,
            {"instId": inst_id, "bar": bar, "after": str(cursor), "limit": str(limit)},
        )
        return parse_candles(payload)

    return fetch


def _read_parts(path: Path) -> dict[int, Row]:
    rows: dict[int, Row] = {}
    if not path.is_file():
        return rows
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                ts = int(item[0])
                rows[ts] = (ts, float(item[1]), float(item[2]), float(item[3]), float(item[4]), float(item[5]))
            except (ValueError, IndexError, TypeError, json.JSONDecodeError):
                continue
    return rows


def _read_state(path: Path, end_ms: int) -> dict[str, Any]:
    if path.is_file():
        try:
            state = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(state, dict) and isinstance(state.get("cursor"), int):
                return state
        except (OSError, json.JSONDecodeError):
            pass
    return {"cursor": end_ms, "pages": 0, "done": False}


def _write_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def backfill(
    fetch_page: Callable[[int], list[Row]],
    *,
    start_ms: int,
    end_ms: int,
    state_path: Path,
    parts_path: Path,
    limit: int = MAX_LIMIT,
    pause: float = 0.2,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Walk backwards from ``end_ms`` to ``start_ms``, one checkpoint per page.

    Resumes from ``state_path``: a finished run returns immediately; a stopped
    run continues from the saved cursor. Rows live in an append-only JSONL
    file (deduplicated by timestamp) so a crash loses at most the page in
    flight, never the earlier pages.
    """
    state = _read_state(state_path, end_ms)
    if state.get("done"):
        return state
    rows = _read_parts(parts_path)
    cursor = int(state["cursor"])
    pages = int(state.get("pages", 0))
    # A checkpoint whose parts file was deleted, truncated or edited must not
    # resume mid-history: the CSV written at the end would silently miss the
    # newest candles. Start again from end_ms; rows already in the parts file
    # are kept via the timestamp map, so nothing downloaded is fetched twice.
    if pages > 0 and (
        not rows
        or len(rows) < int(state.get("rows", 0))
        or not start_ms <= cursor <= end_ms
    ):
        if log is not None:
            log("checkpoint does not match the parts file; restarting from the newest candle")
        cursor = end_ms
        pages = 0
        state = {"cursor": cursor, "pages": 0, "rows": len(rows), "done": False}
    parts_path.parent.mkdir(parents=True, exist_ok=True)
    with parts_path.open("a", encoding="utf-8") as handle:
        while True:
            page = fetch_page(cursor)
            if not page:
                break
            fresh = [row for row in page if start_ms <= row[0] < end_ms and row[0] not in rows]
            for row in fresh:
                rows[row[0]] = row
                handle.write(json.dumps(list(row)) + "\n")
            handle.flush()
            oldest = min(row[0] for row in page)
            pages += 1
            stopped = len(page) < limit or oldest <= start_ms or oldest >= cursor
            state = {"cursor": oldest, "pages": pages, "rows": len(rows), "done": stopped}
            _write_state(state_path, state)
            if log is not None:
                stamp = datetime.fromtimestamp(oldest / 1000, tz=timezone.utc).date().isoformat()
                log(f"page {pages}: {len(page)} candles, oldest {stamp}, kept {len(rows)}")
            if stopped:
                return state
            cursor = oldest
            if pause > 0:
                time.sleep(pause)
    state = {**state, "pages": pages, "rows": len(rows), "done": True}
    _write_state(state_path, state)
    return state


def write_csv(rows: Iterable[Row], out_csv: Path, symbol: str) -> int:
    """Write the backtest CSV oldest first; returns the row count."""
    ordered = sorted({row[0]: row for row in rows}.values())
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_csv.with_suffix(out_csv.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER)
        for ts, o, h, low, c, v in ordered:
            stamp = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat()
            writer.writerow([stamp, symbol, f"{o:.8g}", f"{h:.8g}", f"{low:.8g}", f"{c:.8g}", f"{v:.8g}"])
    os.replace(tmp, out_csv)
    return len(ordered)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_dataset(out_csv: Path, manifest_path: Path | None = None) -> list[str]:
    """Check a CSV against its manifest: bytes, SHA-256, row count and range.

    Returns a list of human-readable problems; an empty list means the file is
    the exact one the backfill wrote. Nothing here changes the files.
    """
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
    actual_sha = sha256_file(out_csv)
    actual_bytes = out_csv.stat().st_size
    if manifest.get("sha256") != actual_sha:
        problems.append(f"sha256 mismatch: manifest {manifest.get('sha256')} != file {actual_sha}")
    if manifest.get("bytes") != actual_bytes:
        problems.append(f"bytes mismatch: manifest {manifest.get('bytes')} != file {actual_bytes}")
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
            problems.append(f"first_ts mismatch: manifest {manifest.get('first_ts')} != file {rows[0][0]}")
        if manifest.get("last_ts") != rows[-1][0]:
            problems.append(f"last_ts mismatch: manifest {manifest.get('last_ts')} != file {rows[-1][0]}")
        stamps = [row[0] for row in rows]
        if stamps != sorted(stamps) or len(set(stamps)) != len(stamps):
            problems.append("timestamps are not strictly increasing")
    return problems


def write_manifest(out_csv: Path, manifest_path: Path, *, inst_id: str, bar: str, start_ms: int, end_ms: int) -> dict[str, Any]:
    with out_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    manifest = {
        "schema": "ezur-bot.okx-history.v1",
        "source": OKX + HISTORY_CANDLES,
        "instrument": inst_id,
        "bar": bar,
        "symbol": rows[0]["symbol"] if rows else None,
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


def parse_day(value: str) -> int:
    stamp = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(stamp.timestamp() * 1000)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resumable OKX public candles backfill (paper research only)")
    parser.add_argument("--inst", help="OKX instrument, for example BTC-USDT")
    parser.add_argument("--symbol", help="symbol written in the CSV, for example BTC")
    parser.add_argument("--bar", choices=BARS, default="4H")
    parser.add_argument("--start", help="first day kept, YYYY-MM-DD (UTC)")
    parser.add_argument("--end", help="day after the last one kept, YYYY-MM-DD (UTC)")
    parser.add_argument("--out", help="CSV path")
    parser.add_argument("--limit", type=int, default=MAX_LIMIT)
    parser.add_argument("--pause", type=float, default=0.2, help="seconds between pages")
    parser.add_argument("--restart", action="store_true", help="ignore the saved checkpoint (keeps the parts file)")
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
    missing = [name for name in ("inst", "symbol", "start", "end", "out") if not getattr(args, name)]
    if missing:
        parser.error("--inst, --symbol, --start, --end and --out are required (or use --verify CSV)")

    if not 1 <= args.limit <= MAX_LIMIT:
        parser.error("--limit must be between 1 and 100")
    start_ms = parse_day(args.start)
    end_ms = parse_day(args.end)
    if end_ms <= start_ms:
        parser.error("--end must be after --start")
    out_csv = Path(args.out)
    parts_path = out_csv.with_suffix(out_csv.suffix + ".parts.jsonl")
    state_path = out_csv.with_suffix(out_csv.suffix + ".state.json")
    if args.restart:
        state_path.unlink(missing_ok=True)
    state = backfill(
        okx_page(args.inst, args.bar, args.limit),
        start_ms=start_ms,
        end_ms=end_ms,
        state_path=state_path,
        parts_path=parts_path,
        limit=args.limit,
        pause=args.pause,
        log=lambda line: print(line, flush=True),
    )
    count = write_csv(_read_parts(parts_path).values(), out_csv, args.symbol)
    manifest = write_manifest(out_csv, out_csv.with_suffix(out_csv.suffix + ".manifest.json"), inst_id=args.inst, bar=args.bar, start_ms=start_ms, end_ms=end_ms)
    print(f"wrote {count} rows to {out_csv} sha256 {manifest['sha256']} ({state.get('pages')} pages, done={state.get('done')})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
