#!/usr/bin/env python3
"""Fetch the round 0.6.0 public data: the Fear & Greed Index and BTC active addresses.

Both sources are public and free, no key:
- https://api.alternative.me/fng/ (Crypto Fear & Greed Index, daily)
- https://community-api.coinmetrics.io/v4/timeseries/asset-metrics (CoinMetrics
  Community API, BTC AdrActCnt, daily)

The files are research data only. The engine never reads them.
"""
from __future__ import annotations

import csv
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FNG_CSV = ROOT / "data" / "sentiment" / "fng_daily.csv"
FNG_MANIFEST = ROOT / "data" / "sentiment" / "fng_daily.csv.manifest.json"
ONCHAIN_CSV = ROOT / "data" / "onchain" / "btc_adr_act_cnt.csv"
ONCHAIN_MANIFEST = ROOT / "data" / "onchain" / "btc_adr_act_cnt.csv.manifest.json"
FNG_URL = "https://api.alternative.me/fng/?limit=0&format=json"
ONCHAIN_URL = (
    "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
    "?assets=btc&metrics=AdrActCnt&frequency=1d&page_size=10000&start_time=2020-01-01"
)


def _get(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "ezur-bot-research/0.6.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch_fng() -> int:
    payload = _get(FNG_URL)
    rows = []
    for item in payload.get("data") or []:
        stamp = int(item["timestamp"])
        day = datetime.fromtimestamp(stamp, tz=timezone.utc).date().isoformat()
        rows.append((day, int(item["value"]), str(item.get("value_classification") or "")))
    rows = sorted({row[0]: row for row in rows}.values())
    FNG_CSV.parent.mkdir(parents=True, exist_ok=True)
    with FNG_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "value", "classification"])
        writer.writerows(rows)
    manifest = {
        "schema": "ezur-bot.sentiment-fng.v1",
        "source": "https://api.alternative.me/fng/",
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": len(rows),
        "first_date": rows[0][0] if rows else None,
        "last_date": rows[-1][0] if rows else None,
        "bytes": FNG_CSV.stat().st_size,
        "sha256": _sha256(FNG_CSV),
    }
    FNG_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"fng: {len(rows)} rows {manifest['first_date']}..{manifest['last_date']}")
    return len(rows)


def fetch_onchain() -> int:
    rows: dict[str, float] = {}
    url = ONCHAIN_URL
    pages = 0
    while url and pages < 20:
        payload = _get(url)
        for item in payload.get("data") or []:
            day = str(item.get("time") or "")[:10]
            value = item.get("AdrActCnt")
            if not day or value in (None, ""):
                continue
            try:
                rows[day] = float(value)
            except (TypeError, ValueError):
                continue
        token = payload.get("next_page_token")
        url = payload.get("next_page_url") if token else None
        pages += 1
    ordered = sorted(rows.items())
    ONCHAIN_CSV.parent.mkdir(parents=True, exist_ok=True)
    with ONCHAIN_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "adr_act_cnt"])
        for day, value in ordered:
            writer.writerow([day, f"{value:.0f}"])
    manifest = {
        "schema": "ezur-bot.onchain-adr-act.v1",
        "source": "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",
        "metric": "AdrActCnt",
        "asset": "btc",
        "fetched_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": len(ordered),
        "first_date": ordered[0][0] if ordered else None,
        "last_date": ordered[-1][0] if ordered else None,
        "bytes": ONCHAIN_CSV.stat().st_size,
        "sha256": _sha256(ONCHAIN_CSV),
    }
    ONCHAIN_MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"onchain: {len(ordered)} rows {manifest['first_date']}..{manifest['last_date']} pages {pages}")
    return len(ordered)


def main() -> int:
    fetch_fng()
    fetch_onchain()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
