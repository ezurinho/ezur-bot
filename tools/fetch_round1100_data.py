#!/usr/bin/env python3
"""Fetch the round 0.11.0 public data: VIX, 10-year Treasury yield, gold and the BTC perp basis.

All sources are public and free, no key:
- Yahoo Finance chart API: ^VIX (CBOE volatility index), ^TNX (10-year Treasury yield) and
  GC=F (gold futures), daily
- Binance Vision: USD-M futures premium index klines (BTCUSDT, 4h), monthly zips plus daily
  zips for the current month; the daily value is the mean of the 4h premium closes in bps

The files are research data only. The engine reads them only when a strategy
filter asks for them.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "data" / "macro"
CACHE = ROOT / ".build" / "round1100" / "basis_cache"
UA = {"User-Agent": "Mozilla/5.0 ezur-bot-research/0.11.0"}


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


def _manifest(path: Path, schema: str, source: str, rows: int, first: str | None, last: str | None, extra: dict | None = None) -> None:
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
    if extra:
        payload.update(extra)
    path.with_name(path.name + ".manifest.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def fetch_yahoo(symbol: str, name: str, schema: str) -> int:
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
    ordered = sorted(rows.items())
    path = MACRO / f"{name}_1d.csv"
    _write_csv(path, ["date", "close"], [[day, f"{value:.4f}"] for day, value in ordered])
    _manifest(path, schema, url, len(ordered), ordered[0][0] if ordered else None, ordered[-1][0] if ordered else None)
    print(f"{name}: {len(ordered)} rows {ordered[0][0] if ordered else '-'}..{ordered[-1][0] if ordered else '-'}")
    return len(ordered)


def _premium_rows(data: bytes) -> list[tuple[int, float]]:
    """(open_time_ms, close premium) of one premium index kline zip."""
    out: list[tuple[int, float]] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            name = archive.namelist()[0]
            lines = archive.read(name).decode("utf-8", errors="ignore").strip().splitlines()
    except Exception:  # noqa: BLE001 - a bad file is skipped
        return out
    for line in lines[1:]:
        parts = line.split(",")
        if len(parts) < 5:
            continue
        try:
            out.append((int(parts[0]), float(parts[4])))
        except ValueError:
            continue
    return out


def _month_zip(month: str) -> bytes | None:
    cache = CACHE / f"monthly-{month}.zip"
    if not cache.is_file():
        url = f"https://data.binance.vision/data/futures/um/monthly/premiumIndexKlines/BTCUSDT/4h/BTCUSDT-4h-{month}.zip"
        try:
            data = _get(url, timeout=30)
        except Exception:  # noqa: BLE001 - a missing month is skipped
            return None
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return cache.read_bytes()


def _day_zip(day: str) -> bytes | None:
    cache = CACHE / f"daily-{day}.zip"
    if not cache.is_file():
        url = f"https://data.binance.vision/data/futures/um/daily/premiumIndexKlines/BTCUSDT/4h/BTCUSDT-4h-{day}.zip"
        try:
            data = _get(url, timeout=30)
        except Exception:  # noqa: BLE001 - a missing day is skipped
            return None
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return cache.read_bytes()


def fetch_btc_basis() -> int:
    months: list[str] = []
    cursor = date(2020, 1, 1)
    today = datetime.now(timezone.utc).date()
    while cursor < date(today.year, today.month, 1):
        months.append(cursor.strftime("%Y-%m"))
        cursor = date(cursor.year + (cursor.month // 12), (cursor.month % 12) + 1, 1)
    rows: list[tuple[int, float]] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for data in pool.map(_month_zip, months):
            if data:
                rows.extend(_premium_rows(data))
    days: list[str] = []
    cursor = date(today.year, today.month, 1)
    while cursor <= today:
        days.append(cursor.isoformat())
        cursor += timedelta(days=1)
    with ThreadPoolExecutor(max_workers=6) as pool:
        for data in pool.map(_day_zip, days):
            if data:
                rows.extend(_premium_rows(data))
    by_day: dict[str, list[float]] = {}
    for stamp_ms, premium in rows:
        day = datetime.fromtimestamp(stamp_ms / 1000.0, tz=timezone.utc).date().isoformat()
        by_day.setdefault(day, []).append(premium * 10000.0)
    ordered = [(day, sum(values) / len(values)) for day, values in sorted(by_day.items()) if values]
    path = MACRO / "BTC_BASIS_1d.csv"
    _write_csv(path, ["date", "basis_bps"], [[day, f"{value:.3f}"] for day, value in ordered])
    _manifest(
        path,
        "ezur-bot.macro-btc-basis.v1",
        "https://data.binance.vision/data/futures/um/monthly/premiumIndexKlines/BTCUSDT/4h/",
        len(ordered),
        ordered[0][0] if ordered else None,
        ordered[-1][0] if ordered else None,
        {"months": len(months), "daily": len(days)},
    )
    print(f"BTC_BASIS: {len(ordered)} rows {ordered[0][0] if ordered else '-'}..{ordered[-1][0] if ordered else '-'}")
    return len(ordered)


def main() -> int:
    fetch_yahoo("%5EVIX", "VIX", "ezur-bot.macro-vix.v1")
    fetch_yahoo("%5ETNX", "TNX", "ezur-bot.macro-tnx.v1")
    fetch_yahoo("GC%3DF", "GOLD", "ezur-bot.macro-gold.v1")
    fetch_btc_basis()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
