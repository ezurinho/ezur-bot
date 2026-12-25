#!/usr/bin/env python3
"""Fetch the round 0.9.0 public data: SPX, DXY, stablecoin supply, BTC ETF flows and BTC open interest.

All sources are public and free, no key:
- Yahoo Finance chart API: ^GSPC (S&P 500) and DX-Y.NYB (US Dollar Index), daily
- DefiLlama stablecoins: total stablecoin supply, daily
- Farside Investors: US spot Bitcoin ETF daily net flow, daily
- Binance Vision: USD-M futures daily metrics (sum_open_interest), daily

The files are research data only. The engine reads them only when a strategy
filter asks for them.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACRO = ROOT / "data" / "macro"
CACHE = ROOT / ".build" / "round900" / "oi_cache"
UA = {"User-Agent": "Mozilla/5.0 ezur-bot-research/0.9.0"}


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


def fetch_stables() -> int:
    url = "https://stablecoins.llama.fi/stablecoincharts/all"
    payload = json.loads(_get(url).decode("utf-8"))
    rows: dict[str, float] = {}
    for item in payload:
        try:
            stamp = int(item["date"])
            value = float((item.get("totalCirculatingUSD") or {}).get("peggedUSD") or 0.0)
        except (KeyError, TypeError, ValueError):
            continue
        if value <= 0:
            continue
        day = datetime.fromtimestamp(stamp, tz=timezone.utc).date().isoformat()
        rows[day] = value
    ordered = sorted(rows.items())
    path = MACRO / "STABLES_1d.csv"
    _write_csv(path, ["date", "supply_usd"], [[day, f"{value:.0f}"] for day, value in ordered])
    _manifest(path, "ezur-bot.macro-stables.v1", url, len(ordered), ordered[0][0] if ordered else None, ordered[-1][0] if ordered else None)
    print(f"STABLES: {len(ordered)} rows {ordered[0][0] if ordered else '-'}..{ordered[-1][0] if ordered else '-'}")
    return len(ordered)


def _parse_flow(text: str) -> float | None:
    value = text.strip().replace(",", "")
    if not value or value == "-":
        return 0.0
    negative = value.startswith("(") and value.endswith(")")
    if negative:
        value = value[1:-1]
    try:
        number = float(value)
    except ValueError:
        return None
    return -number if negative else number


def fetch_etf() -> int:
    url = "https://farside.co.uk/bitcoin-etf-flow-all-data/"
    html = _get(url).decode("utf-8", errors="ignore")
    start = html.find('<table class="etf">')
    end = html.find("</table>", start)
    table = html[start:end]
    rows: dict[str, float] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", table, flags=re.S):
        cells = [re.sub(r"<[^>]+>", "", cell).strip() for cell in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, flags=re.S)]
        if len(cells) < 14 or cells[0] == "Date" or cells[0] == "Total":
            continue
        try:
            day = datetime.strptime(cells[0], "%d %b %Y").date().isoformat()
        except ValueError:
            continue
        flow = _parse_flow(cells[-1])
        if flow is None:
            continue
        rows[day] = flow
    ordered = sorted(rows.items())
    path = MACRO / "ETF_FLOW_1d.csv"
    _write_csv(path, ["date", "net_flow_musd"], [[day, f"{value:.1f}"] for day, value in ordered])
    _manifest(path, "ezur-bot.macro-etf-flow.v1", url, len(ordered), ordered[0][0] if ordered else None, ordered[-1][0] if ordered else None)
    print(f"ETF_FLOW: {len(ordered)} rows {ordered[0][0] if ordered else '-'}..{ordered[-1][0] if ordered else '-'}")
    return len(ordered)


def _oi_day(day: str) -> tuple[str, float, float] | None:
    cache = CACHE / f"{day}.zip"
    if not cache.is_file():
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
    try:
        oi_index = header.index("sum_open_interest")
        usd_index = header.index("sum_open_interest_value")
    except ValueError:
        return None
    last = lines[-1].split(",")
    try:
        return day, float(last[oi_index]), float(last[usd_index])
    except (IndexError, ValueError):
        return None


def fetch_btc_oi() -> int:
    start = date(2020, 9, 1)
    end = datetime.now(timezone.utc).date()
    days = []
    cursor = start
    while cursor <= end:
        days.append(cursor.isoformat())
        cursor += timedelta(days=1)
    rows: list[tuple[str, float, float]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item in pool.map(_oi_day, days):
            if item is not None:
                rows.append(item)
    rows.sort()
    path = MACRO / "BTC_OI_1d.csv"
    _write_csv(path, ["date", "oi_btc", "oi_usd"], [[day, f"{oi:.4f}", f"{usd:.2f}"] for day, oi, usd in rows])
    _manifest(
        path,
        "ezur-bot.macro-btc-oi.v1",
        "https://data.binance.vision/data/futures/um/daily/metrics/BTCUSDT/",
        len(rows),
        rows[0][0] if rows else None,
        rows[-1][0] if rows else None,
    )
    print(f"BTC_OI: {len(rows)} rows {rows[0][0] if rows else '-'}..{rows[-1][0] if rows else '-'}")
    return len(rows)


def main() -> int:
    fetch_yahoo("%5EGSPC", "SPX", "ezur-bot.macro-spx.v1")
    fetch_yahoo("DX-Y.NYB", "DXY", "ezur-bot.macro-dxy.v1")
    fetch_stables()
    fetch_etf()
    fetch_btc_oi()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
