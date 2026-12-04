#!/usr/bin/env python3
"""H12: cross-check del colector de 30 días contra el día gratis de Tardis.

Solo usa el día gratuito de Tardis (primer día de cada mes, sin API key).
No compra datos, no usa L2 y no calcula P&L.

Compara, para BTC/ETH en Binance, Bybit y OKX:
  - prints y notional del día 2026-08-01;
  - eventos con el trigger del charter (1m >= 5M, 5m >= 10M, >=5 prints,
    separación de 30 min);
  - en Binance, si el colector contiene todas las filas de Tardis o si
    Tardis contiene filas que el colector perdió.

Uso:
    python scripts/h12_tardis_crosscheck.py \
        --liquidations data/h12/audit/liquidations_full_20260807.csv \
        --outdir data/h12/crosscheck_tardis
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

DATE = "2026-08-01"
START_MS = int(datetime(2026, 8, 1, tzinfo=timezone.utc).timestamp() * 1000)
END_MS = START_MS + 86_400_000
SIDE_TO_EVENT = {"sell": "long_liquidated", "buy": "short_liquidated"}

# (venue del colector, símbolo del colector) -> (exchange Tardis, símbolo Tardis, multiplicador)
SERIES = {
    ("binance", "BTCUSDT"): ("binance-futures", "BTCUSDT", 1.0),
    ("binance", "ETHUSDT"): ("binance-futures", "ETHUSDT", 1.0),
    ("bybit", "BTCUSDT"): ("bybit", "BTCUSDT", 1.0),
    ("bybit", "ETHUSDT"): ("bybit", "ETHUSDT", 1.0),
    ("okx", "BTCUSDT"): ("okex-swap", "BTC-USDT-SWAP", 0.01),
    ("okx", "ETHUSDT"): ("okex-swap", "ETH-USDT-SWAP", 0.1),
}

URL = (
    "https://datasets.tardis.dev/v1/{exchange}/liquidations/"
    "{year}/{month}/{day}/{symbol}.csv.gz"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_tardis(cache: Path, exchange: str, symbol: str) -> tuple[Path, str]:
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / f"{exchange}_{symbol}_{DATE.replace('-', '')}.csv.gz"
    url = URL.format(
        exchange=exchange, year=DATE[:4], month=DATE[5:7], day=DATE[8:], symbol=symbol
    )
    if not path.exists() or path.stat().st_size == 0:
        print(f"descargando {url}")
        with urllib.request.urlopen(url, timeout=90) as response:
            path.write_bytes(response.read())
    return path, url


def load_tardis(path: Path, multiplier: float, symbol: str) -> list[dict]:
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            ts_ms = int(row["timestamp"] or row["local_timestamp"]) // 1000
            rows.append(
                {
                    "symbol": symbol,
                    "ts_ms": ts_ms,
                    "side": row["side"],
                    "price": float(row["price"]),
                    "amount": float(row["amount"]),
                    "usd": float(row["amount"]) * float(row["price"]) * multiplier,
                }
            )
    return rows


def load_collector(path: Path) -> dict[tuple[str, str], list[dict]]:
    out: dict[tuple[str, str], list[dict]] = defaultdict(list)
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            key = (row["exchange"], row["symbol"])
            if key not in SERIES:
                continue
            ts_ms = int(row["ts_ms"])
            if not (START_MS <= ts_ms < END_MS):
                continue
            out[key].append(
                {
                    "symbol": row["symbol"],
                    "ts_ms": ts_ms,
                    "side": row["event"].replace("_liquidated", "").replace(
                        "long", "sell"
                    ).replace("short", "buy"),
                    "price": float(row["price"]),
                    "amount": float(row["size"]),
                    "usd": float(row["usd"]),
                }
            )
    return out


def catalog(rows: list[dict]) -> list[dict]:
    """Trigger del charter, separación de 30 min por serie."""
    per_minute: dict[int, list[float]] = defaultdict(lambda: [0.0, 0])
    for row in rows:
        agg = per_minute[row["ts_ms"] // 60_000]
        agg[0] += row["usd"]
        agg[1] += 1
    events = []
    last = None
    for minute in sorted(per_minute):
        usd_1m, _ = per_minute[minute]
        if usd_1m < 5e6:
            continue
        window = [per_minute.get(minute - k) for k in range(5)]
        usd_5m = sum(w[0] for w in window if w)
        prints = sum(w[1] for w in window if w)
        if usd_5m < 10e6 or prints < 5:
            continue
        if last is not None and minute - last < 30:
            continue
        last = minute
        events.append(
            {
                "utc": datetime.fromtimestamp(minute * 60, tz=timezone.utc).strftime(
                    "%Y-%m-%d %H:%M"
                ),
                "usd_1m": round(usd_1m, 2),
                "usd_5m": round(usd_5m, 2),
                "prints_5m": prints,
            }
        )
    return events


def max_5m(rows: list[dict]) -> dict:
    per_minute: dict[int, float] = defaultdict(float)
    for row in rows:
        per_minute[row["ts_ms"] // 60_000] += row["usd"]
    if not per_minute:
        return {"usd": 0.0, "utc": None}
    best = max(
        (sum(per_minute.get(m - k, 0.0) for k in range(5)), m) for m in per_minute
    )
    return {
        "usd": round(best[0], 2),
        "utc": datetime.fromtimestamp(best[1] * 60, tz=timezone.utc).strftime(
            "%Y-%m-%d %H:%M"
        ),
    }


def match_binance(
    collector: list[dict], tardis: list[dict], tolerance_ms: int = 3000
) -> dict:
    """Todas las filas de Tardis deben aparecer en el colector (importe+hora)."""
    used: set[int] = set()
    matched = 0
    matched_usd_collector = 0.0
    matched_usd_tardis = 0.0
    only_collector = []
    for row in collector:
        hit = None
        for index, other in enumerate(tardis):
            if index in used:
                continue
            if (
                other["symbol"] == row["symbol"]
                and other["side"] == row["side"]
                and abs(other["amount"] - row["amount"]) < 1e-9
                and abs(other["ts_ms"] - row["ts_ms"]) <= tolerance_ms
            ):
                hit = index
                break
        if hit is None:
            only_collector.append(row)
        else:
            used.add(hit)
            matched += 1
            matched_usd_collector += row["usd"]
            matched_usd_tardis += tardis[hit]["usd"]
    only_tardis = [row for index, row in enumerate(tardis) if index not in used]
    keys = Counter(
        (row["ts_ms"], row["side"], round(row["price"], 8), round(row["amount"], 8))
        for row in collector
    )
    return {
        "collector_rows": len(collector),
        "tardis_rows": len(tardis),
        "matched_rows": matched,
        "collector_only_rows": len(only_collector),
        "collector_only_usd": round(sum(row["usd"] for row in only_collector), 2),
        "tardis_only_rows": len(only_tardis),
        "tardis_only_usd": round(sum(row["usd"] for row in only_tardis), 2),
        "matched_usd_collector": round(matched_usd_collector, 2),
        "matched_usd_tardis": round(matched_usd_tardis, 2),
        "collector_duplicate_keys": sum(1 for value in keys.values() if value > 1),
        "tolerance_ms": tolerance_ms,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--liquidations", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()

    collector = load_collector(args.liquidations)
    totals = []
    all_events = {"collector": [], "tardis": []}
    tardis_cache = args.outdir
    manifest = []

    for (venue, symbol), (exchange, tardis_symbol, multiplier) in SERIES.items():
        path, url = fetch_tardis(tardis_cache, exchange, tardis_symbol)
        tardis = load_tardis(path, multiplier, symbol)
        col = collector.get((venue, symbol), [])
        col_usd = sum(row["usd"] for row in col)
        tar_usd = sum(row["usd"] for row in tardis)
        events_col = catalog(col)
        events_tar = catalog(tardis)
        totals.append(
            {
                "venue": venue,
                "symbol": symbol,
                "collector_rows": len(col),
                "collector_usd": round(col_usd, 2),
                "tardis_rows": len(tardis),
                "tardis_usd": round(tar_usd, 2),
                "tardis_over_collector": round(tar_usd / col_usd, 4) if col_usd else None,
                "collector_events": events_col,
                "tardis_events": events_tar,
                "collector_max_5m": max_5m(col),
                "tardis_max_5m": max_5m(tardis),
            }
        )
        all_events["collector"].extend(
            [{**event, "venue": venue, "symbol": symbol} for event in events_col]
        )
        all_events["tardis"].extend(
            [{**event, "venue": venue, "symbol": symbol} for event in events_tar]
        )
        manifest.append(
            {
                "venue": venue,
                "symbol": symbol,
                "url": url,
                "file": str(path),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
                "okx_contract_multiplier": multiplier if venue == "okx" else None,
            }
        )

    binance_match = match_binance(
        collector.get(("binance", "BTCUSDT"), [])
        + collector.get(("binance", "ETHUSDT"), []),
        load_tardis(
            tardis_cache / "binance-futures_BTCUSDT_20260801.csv.gz", 1.0, "BTCUSDT"
        )
        + load_tardis(
            tardis_cache / "binance-futures_ETHUSDT_20260801.csv.gz", 1.0, "ETHUSDT"
        ),
    )

    result = {
        "date": DATE,
        "method": {
            "source_collector": str(args.liquidations),
            "source_tardis": "primer día del mes gratuito, sin API key",
            "trigger": "1m >= 5M, 5m >= 10M, >=5 prints, 30m separation",
            "okx_multipliers": "BTC 0.01, ETH 0.1 (contratos a base)",
            "no_purchase": True,
            "no_l2": True,
            "no_pnl": True,
        },
        "totals": totals,
        "events": all_events,
        "binance_row_match": binance_match,
        "manifest": manifest,
    }
    out = args.outdir / "crosscheck_20260801.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'venue':8s} {'symbol':8s} {'col rows':>8s} {'col USD':>10s} "
          f"{'tar rows':>8s} {'tar USD':>10s} {'ratio':>6s}")
    for row in totals:
        print(
            f"{row['venue']:8s} {row['symbol']:8s} {row['collector_rows']:8d} "
            f"{row['collector_usd']/1e6:9.2f}M {row['tardis_rows']:8d} "
            f"{row['tardis_usd']/1e6:9.2f}M {row['tardis_over_collector']:6.2f}"
        )
    print(f"\neventos collector={len(all_events['collector'])} "
          f"tardis={len(all_events['tardis'])}")
    for event in all_events["collector"]:
        print("  C", event)
    for event in all_events["tardis"]:
        print("  T", event)
    print("\nbinance match:", json.dumps(binance_match, indent=2))
    print(f"\nescrito {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
