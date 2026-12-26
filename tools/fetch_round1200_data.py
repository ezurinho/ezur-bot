#!/usr/bin/env python3
"""Fetch the round 0.12.0 public data: taker flow, top trader ratio, BTC implied vol, yield curve, credit and copper/gold.

All sources are public and free, no key:
- Binance Vision: USD-M futures daily metrics (BTCUSDT), the 00:00 UTC row of each day:
  ``sum_taker_long_short_vol_ratio`` (taker buy/sell volume ratio) and
  ``sum_toptrader_long_short_ratio`` (top trader long/short ratio)
- Deribit: BTC volatility index (DVOL), daily close
- Yahoo Finance chart API: ^IRX (13-week T-bill yield), HYG and LQD (credit ETFs), HG=F (copper),
  daily; the yield curve is the 10-year yield (TNX) minus the 13-week yield, the credit ratio is
  HYG over LQD and the copper/gold ratio is HG=F over GOLD

The files are research data only. The engine reads them only when a strategy
filter asks for them.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import shutil
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "data" / "macro"
CACHE = ROOT / ".build" / "round1200" / "metrics_cache"
FALLBACK = ROOT / ".build" / "round900" / "oi_cache"
UA = {"User-Agent": "Mozilla/5.0 ezur-bot-research/0.12.0"}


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


def _read_csv(name: str) -> dict[str, float]:
    path = MACRO / name
    out: dict[str, float] = {}
    if not path.is_file():
        return out
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            try:
                out[row["date"]] = float(row["close"])
            except (KeyError, ValueError):
                continue
    return out


def _metrics_day(day: str) -> tuple[str, float | None, float | None] | None:
    cache = CACHE / f"{day}.zip"
    if not cache.is_file():
        fallback = FALLBACK / f"{day}.zip"
        if fallback.is_file():
            cache.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fallback, cache)
        else:
            url = f"https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-{day}.zip"
            try:
                data = _get(url, timeout=30)
            except Exception:  # noqa: BLE001 - a missing day is skipped
                return None
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(data)
    try:
        with zipfile.ZipFile(io.BytesIO(cache.read_bytes())) as archive:
            name = archive.namelist()[0]
            lines = archive.read(name).decode("utf-8", errors="ignore").strip().splitlines()
    except Exception:  # noqa: BLE001 - a bad file is skipped
        return None
    if len(lines) < 2:
        return None
    header = lines[0].split(",")
    last = lines[-1].split(",")
    try:
        taker = float(last[header.index("sum_taker_long_short_vol_ratio")])
    except (ValueError, IndexError):
        taker = None
    try:
        top = float(last[header.index("sum_toptrader_long_short_ratio")])
    except (ValueError, IndexError):
        top = None
    return day, taker, top


def fetch_metrics() -> tuple[int, int]:
    start = date(2020, 9, 1)
    end = datetime.now(timezone.utc).date()
    days: list[str] = []
    cursor = start
    while cursor <= end:
        days.append(cursor.isoformat())
        cursor += timedelta(days=1)
    taker_rows: list[tuple[str, float]] = []
    top_rows: list[tuple[str, float]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item in pool.map(_metrics_day, days):
            if item is None:
                continue
            day, taker, top = item
            if taker is not None:
                taker_rows.append((day, taker))
            if top is not None:
                top_rows.append((day, top))
    taker_rows.sort()
    top_rows.sort()
    source = "https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/"
    path = MACRO / "TAKER_RATIO_1d.csv"
    _write_csv(path, ["date", "ratio"], [[day, f"{value:.4f}"] for day, value in taker_rows])
    _manifest(path, "ezur-bot.macro-taker-ratio.v1", source, len(taker_rows), taker_rows[0][0] if taker_rows else None, taker_rows[-1][0] if taker_rows else None)
    print(f"TAKER_RATIO: {len(taker_rows)} rows {taker_rows[0][0] if taker_rows else '-'}..{taker_rows[-1][0] if taker_rows else '-'}")
    path = MACRO / "TOP_TRADER_1d.csv"
    _write_csv(path, ["date", "ratio"], [[day, f"{value:.4f}"] for day, value in top_rows])
    _manifest(path, "ezur-bot.macro-top-trader.v1", source, len(top_rows), top_rows[0][0] if top_rows else None, top_rows[-1][0] if top_rows else None)
    print(f"TOP_TRADER: {len(top_rows)} rows {top_rows[0][0] if top_rows else '-'}..{top_rows[-1][0] if top_rows else '-'}")
    return len(taker_rows), len(top_rows)


def fetch_dvol() -> int:
    rows: dict[str, float] = {}
    end = int(time.time() * 1000)
    for _ in range(8):
        start = end - 999 * 86400 * 1000
        url = (
            "https://www.deribit.com/api/v2/public/get_volatility_index_data"
            f"?currency=BTC&start_timestamp={start}&end_timestamp={end}&resolution=1D"
        )
        payload = json.loads(_get(url).decode("utf-8"))
        data = payload.get("result", {}).get("data") or []
        if not data:
            break
        for row in data:
            day = datetime.fromtimestamp(row[0] / 1000.0, tz=timezone.utc).date().isoformat()
            rows[day] = float(row[4])
        first = datetime.fromtimestamp(data[0][0] / 1000.0, tz=timezone.utc).date().isoformat()
        if first <= "2021-03-24":
            break
        end = data[0][0] - 86400 * 1000
    ordered = sorted(rows.items())
    path = MACRO / "DVOL_1d.csv"
    _write_csv(path, ["date", "close"], [[day, f"{value:.2f}"] for day, value in ordered])
    _manifest(
        path,
        "ezur-bot.macro-dvol.v1",
        "https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&resolution=1D",
        len(ordered),
        ordered[0][0] if ordered else None,
        ordered[-1][0] if ordered else None,
    )
    print(f"DVOL: {len(ordered)} rows {ordered[0][0] if ordered else '-'}..{ordered[-1][0] if ordered else '-'}")
    return len(ordered)


def fetch_yield_curve() -> int:
    irx = _yahoo("%5EIRX")
    tnx = _read_csv("TNX_1d.csv")
    rows = [(day, tnx[day] - irx[day]) for day in sorted(set(tnx) & set(irx))]
    path = MACRO / "YIELD_CURVE_1d.csv"
    _write_csv(path, ["date", "spread"], [[day, f"{value:.3f}"] for day, value in rows])
    _manifest(
        path,
        "ezur-bot.macro-yield-curve.v1",
        "https://query1.finance.yahoo.com/v8/finance/chart/%5EIRX (13-week) and TNX_1d.csv (10-year)",
        len(rows),
        rows[0][0] if rows else None,
        rows[-1][0] if rows else None,
    )
    print(f"YIELD_CURVE: {len(rows)} rows {rows[0][0] if rows else '-'}..{rows[-1][0] if rows else '-'}")
    return len(rows)


def fetch_credit() -> int:
    hyg = _yahoo("HYG")
    lqd = _yahoo("LQD")
    rows = [(day, hyg[day] / lqd[day]) for day in sorted(set(hyg) & set(lqd)) if lqd[day] > 0]
    path = MACRO / "CREDIT_1d.csv"
    _write_csv(path, ["date", "ratio"], [[day, f"{value:.5f}"] for day, value in rows])
    _manifest(
        path,
        "ezur-bot.macro-credit.v1",
        "https://query1.finance.yahoo.com/v8/finance/chart/HYG and LQD",
        len(rows),
        rows[0][0] if rows else None,
        rows[-1][0] if rows else None,
    )
    print(f"CREDIT: {len(rows)} rows {rows[0][0] if rows else '-'}..{rows[-1][0] if rows else '-'}")
    return len(rows)


def fetch_copper_gold() -> int:
    copper = _yahoo("HG%3DF")
    gold = _read_csv("GOLD_1d.csv")
    rows = [(day, copper[day] / gold[day]) for day in sorted(set(copper) & set(gold)) if gold[day] > 0]
    path = MACRO / "COPPER_GOLD_1d.csv"
    _write_csv(path, ["date", "ratio"], [[day, f"{value:.6f}"] for day, value in rows])
    _manifest(
        path,
        "ezur-bot.macro-copper-gold.v1",
        "https://query1.finance.yahoo.com/v8/finance/chart/HG%3DF (copper) and GOLD_1d.csv (gold)",
        len(rows),
        rows[0][0] if rows else None,
        rows[-1][0] if rows else None,
    )
    print(f"COPPER_GOLD: {len(rows)} rows {rows[0][0] if rows else '-'}..{rows[-1][0] if rows else '-'}")
    return len(rows)


def main() -> int:
    fetch_metrics()
    fetch_dvol()
    fetch_yield_curve()
    fetch_credit()
    fetch_copper_gold()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
