"""Binance Vision Historical Candles: The Long Past Not Delivered by the API.

The OKX API gives 600 candles and that's it. To validate a daily trend do
It's missing years, and that's only in Binance's public monthly files
(`data.binance.vision`), which do not ask for a password nor have a fee.

Origin: one ZIP per month with a CSV without header:

    open_time_ms,open,high,low,close,volume,close_time,quote_volume,trades,...

Destination: The CSV of the bot, ``ts,symbol,o,h,l,c,v``, oldest first.

Download and convert are separated on purpose. The ZIP is saved and
check against Binance's own ``.CHECKSUM``; rebuild the CSV no
requests eighty files from the network again, and a corrupt month is detected at the
lower it, not three steps later."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import urllib.error
import urllib.request
import zipfile
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path

BASE_URL = "https://data.binance.vision/data"
USER_AGENT = "ezur-dataset-loader"
HEADER = ["ts", "symbol", "o", "h", "l", "c", "v"]


def months(start: str, end: str) -> list[str]:
    """``("2020-01", "2020-03")`` → ``["2020-01", "2020-02", "2020-03"]``."""
    first = _parse_month(start)
    last = _parse_month(end)
    if last < first:
        raise ValueError(f"inverted range: {start} > {end}")
    result: list[str] = []
    year, month = first
    while (year, month) <= last:
        result.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            year, month = year + 1, 1
    return result


def _parse_month(value: str) -> tuple[int, int]:
    try:
        year, month = value.split("-")
        parsed = int(year), int(month)
    except (AttributeError, ValueError) as error:
        raise ValueError(f"invalid month: {value!r} (expected YYYY-MM)") from error
    # 2020-13 would become 2021-01 within the loop and double the month.
    if not 1 <= parsed[1] <= 12:
        raise ValueError(f"month out of range: {value!r}")
    return parsed


def url_for(
    month: str,
    *,
    symbol: str = "BTCUSDT",
    interval: str = "1m",
    market: str = "spot",
) -> str:
    return f"{BASE_URL}/{market}/monthly/klines/{symbol}/{interval}/{symbol}-{interval}-{month}.zip"


def _usable_zip(path: Path) -> bool:
    """A cached file the build can actually read: a ZIP with a CSV inside."""
    try:
        with zipfile.ZipFile(path) as archive:
            return any(name.lower().endswith(".csv") for name in archive.namelist())
    except (OSError, zipfile.BadZipFile):
        return False


def download(
    month: str,
    cache: Path | str,
    *,
    symbol: str = "BTCUSDT",
    interval: str = "1m",
    market: str = "spot",
    timeout: float = 60.0,
    verify: bool = True,
) -> tuple[Path, str]:
    """Download (or reuse) the ZIP of the month. Returns (path, state).

    A cached file is trusted only after it opens as a ZIP with a CSV. An
    interrupted download left a non-empty truncated file that every later run
    reused as "cached" and then failed to open, with no way back short of
    deleting it by hand.
    """
    target = Path(cache) / f"{symbol}-{interval}-{month}.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    repaired = False
    if target.is_file() and target.stat().st_size > 0:
        if _usable_zip(target):
            return target, "cached"
        target.unlink(missing_ok=True)
        repaired = True

    request = urllib.request.Request(
        url_for(month, symbol=symbol, interval=interval, market=market),
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read()
    if not payload:
        raise ValueError(f"{month}: Binance returned an empty file")

    # Write beside the target and replace: a crash mid-write must not leave a
    # half file that the next run mistakes for a cache hit.
    temporary = target.with_name(target.name + ".part")
    try:
        temporary.write_bytes(payload)
        if verify and not verify_checksum(
            temporary, month, symbol=symbol, interval=interval, market=market,
            timeout=timeout,
        ):
            raise ValueError(f"{month}: sha256 does not match Binance .CHECKSUM")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target, "repaired" if repaired else "downloaded"


def verify_checksum(
    path: Path,
    month: str,
    *,
    symbol: str = "BTCUSDT",
    interval: str = "1m",
    market: str = "spot",
    timeout: float = 60.0,
) -> bool:
    """Compare with the published ``.CHECKSUM``. Without a control file, it does not verify."""
    url = url_for(month, symbol=symbol, interval=interval, market=market) + ".CHECKSUM"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError):
        return True  # Without a published checksum, the file cannot be accused
    expected = text.split()[0].strip().lower() if text.split() else ""
    if not expected:
        return True
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return digest == expected


def rows(zip_path: Path) -> Iterator[tuple[str, str, str, str, str, str]]:
    """Rows (ts, o, h, l, c, v) of the CSV inside the ZIP, without loading everything in RAM."""
    with zipfile.ZipFile(zip_path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not names:
            raise ValueError(f"{zip_path.name}: the ZIP does not include CSV")
        with archive.open(names[0]) as raw:
            stream = io.TextIOWrapper(raw, encoding="utf-8")
            reader = csv.reader(stream)
            for row in reader:
                if not row:
                    continue
                if row[0].lower() in {"open_time", "open_time_ms", "open_time_us"}:
                    continue  # some months carry a header
                # Until 2024 the open_time comes in milliseconds; from 2025-01,
                # Binance publishes microseconds. Mixing them up gives no error: it gives
                # dates from the year 56000, and Windows refuses to convert them.
                raw = int(row[0])
                micros = raw > 100_000_000_000_000  # 1e14: ms in 1973, µs in 1973
                seconds = raw / 1_000_000 if micros else raw / 1_000
                stamp = datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
                yield stamp, row[1], row[2], row[3], row[4], row[5]


def build(
    out: Path | str,
    cache: Path | str,
    month_list: Iterable[str],
    *,
    bot_symbol: str = "BTC",
    symbol: str = "BTCUSDT",
    interval: str = "1m",
    market: str = "spot",
    report: callable | None = None,
) -> dict[str, object]:
    """Convert monthly ZIPs into a unique CSV of the bot, in streaming."""
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    first: str | None = None
    last: str | None = None
    downloaded = 0
    repaired = 0
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        for month in month_list:
            try:
                path, state = download(month, cache, symbol=symbol, interval=interval, market=market)
            except Exception as error:  # noqa: BLE001 - the failing month must show in the message
                raise ValueError(f"{month}: could not prepare the month:{error}") from error
            downloaded += 1 if state == "downloaded" else 0
            repaired += 1 if state == "repaired" else 0
            count = 0
            for stamp, o, h, low, c, v in rows(path):
                writer.writerow([stamp, bot_symbol, o, h, low, c, v])
                count += 1
                first = first or stamp
                last = stamp
            total += count
            if report is not None:
                report(month, count, total, state)
    return {
        "path": str(target),
        "months": downloaded,
        "repaired": repaired,
        "rows": total,
        "first": first,
        "last": last,
    }
