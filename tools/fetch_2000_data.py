#!/usr/bin/env python3
"""Fetch the round 0.20.0 public data: XLF, XLK, LQD, GVZ, EWJ, XLP.

All sources are public and free, no key:
- Yahoo Finance chart API: XLF (financials ETF), XLK (technology ETF), LQD (investment grade credit ETF), GVZ (Cboe gold volatility index), EWJ (Japan ETF), XLP (staples ETF), daily close

The files are research data only. The engine reads them only when a strategy
filter asks for them.
"""
from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "data" / "macro"
UA = {"User-Agent": "Mozilla/5.0 ezur-bot-research/0.20.0"}


def _get(url: str, timeout: int = 60) -> bytes:
    request = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def _manifest(path: Path, schema: str, source: str, rows: int, first: str | None, last: str | None) -> None:
    payload = {
        "schema": schema,
        "source": source,
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": rows,
        "first_date": first,
        "last_date": last,
        "bytes": path.stat().st_size,
        "sha256": _sha256(path),
    }
    path.with_name(path.name + ".manifest.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
    )


def _yahoo(symbol: str) -> dict[str, float]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=10y&interval=1d"
    payload = json.loads(_get(url).decode("utf-8"))
    result = payload["chart"]["result"][0]
    stamps = result.get("timestamp") or []
    closes = (result.get("indicators", {}).get("quote") or [{}])[0].get("close") or []
    rows: dict[str, float] = {}
    for stamp, close in zip(stamps, closes, strict=False):
        if close is None:
            continue
        day = datetime.fromtimestamp(int(stamp), tz=timezone.utc).date().isoformat()
        rows[day] = float(close)
    return rows


def fetch_series(name: str, symbol: str, schema: str, digits: int) -> int:
    rows = sorted(_yahoo(symbol).items())
    path = MACRO / f"{name}_1d.csv"
    _write_csv(path, ["date", "close"], [[day, f"{value:.{digits}f}"] for day, value in rows])
    _manifest(
        path,
        schema,
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
        len(rows),
        rows[0][0] if rows else None,
        rows[-1][0] if rows else None,
    )
    print(f"{name}: {len(rows)} rows {rows[0][0] if rows else '-'}..{rows[-1][0] if rows else '-'}")
    return len(rows)


def main() -> int:
    fetch_series("XLF", "XLF", "ezur-bot.macro-xlf.v1", 2)
    fetch_series("XLK", "XLK", "ezur-bot.macro-xlk.v1", 2)
    fetch_series("LQD", "LQD", "ezur-bot.macro-lqd.v1", 2)
    fetch_series("GVZ", "%5EGVZ", "ezur-bot.macro-gvz.v1", 2)
    fetch_series("EWJ", "EWJ", "ezur-bot.macro-ewj.v1", 2)
    fetch_series("XLP", "XLP", "ezur-bot.macro-xlp.v1", 2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
