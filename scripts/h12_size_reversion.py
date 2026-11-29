#!/usr/bin/env python3
"""H12 paso 1: estudio tamaño-vs-reversión con datos gratuitos.

Entrada: CSV de liquidaciones (Binance BTC/ETH) y klines 1m de Binance
USDⓈ-M descargados de data.binance.vision.

No es un backtest: no modela fills, no calcula P&L, no usa L2.
Mide, para cada cascada, la excursión adversa y la reversión posterior
desde el extremo. La reversión desde el extremo es una **cota superior**
del edge pasivo: asume fill perfecto en el peor precio de la cascada.

Uso:
    python scripts/h12_size_reversion.py \
        --liquidations data/h12/audit/liquidations_full_20260807.csv \
        --outdir data/h12/size_reversion
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import statistics
import sys
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

BINANCE_URL = (
    "https://data.binance.vision/data/futures/um/daily/klines/"
    "{symbol}/1m/{symbol}-1m-{date}.zip"
)
SYMBOLS = ("BTCUSDT", "ETHUSDT")
HORIZONS_MIN = (1, 5, 30, 60)
HURDLE_BPS = 100.0


def utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )


def load_liquidations(path: Path) -> dict[str, dict[int, dict[str, float]]]:
    """Minuto UTC -> agregados por símbolo (solo Binance BTC/ETH)."""
    per_symbol: dict[str, dict[int, dict[str, float]]] = {
        s: defaultdict(lambda: {"usd": 0.0, "n": 0, "long": 0.0, "short": 0.0})
        for s in SYMBOLS
    }
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            if row["exchange"] != "binance" or row["symbol"] not in per_symbol:
                continue
            minute = int(row["ts_ms"]) // 60_000
            usd = float(row["usd"])
            agg = per_symbol[row["symbol"]][minute]
            agg["usd"] += usd
            agg["n"] += 1
            if row["event"] == "long_liquidated":
                agg["long"] += usd
            elif row["event"] == "short_liquidated":
                agg["short"] += usd
    return per_symbol


def build_catalog(
    per_symbol: dict[str, dict[int, dict[str, float]]],
    min_1m: float = 5e6,
    min_5m: float = 10e6,
    min_prints: int = 5,
    separation_min: int = 30,
) -> list[dict]:
    """Trigger del charter: 1 min >= 5 M, 5 min >= 10 M, >=5 prints, 30 min."""
    candidates: dict[int, list[dict]] = defaultdict(list)
    for symbol, minutes in per_symbol.items():
        for minute, agg in minutes.items():
            if agg["usd"] < min_1m:
                continue
            window = [minutes.get(minute - k) for k in range(5)]
            usd_5m = sum(w["usd"] for w in window if w)
            n_5m = sum(int(w["n"]) for w in window if w)
            if usd_5m < min_5m or n_5m < min_prints:
                continue
            long_usd = sum(w["long"] for w in window if w)
            short_usd = sum(w["short"] for w in window if w)
            candidates[minute].append(
                {
                    "t0_ms": minute * 60_000,
                    "symbol": symbol,
                    "usd_1m": agg["usd"],
                    "usd_5m": usd_5m,
                    "prints_5m": n_5m,
                    "long_usd_5m": long_usd,
                    "short_usd_5m": short_usd,
                }
            )

    # Se conservan todos los minutos-disparo. El checkpoint provisional contaba
    # 8; la separación de 30 min del charter los reduce a 5 clusters. Ocultar
    # los anidados haría irreconciliable el conteo con el checkpoint.
    events: list[dict] = []
    for minute in sorted(candidates):
        t0_ms = minute * 60_000
        group = sorted(candidates[minute], key=lambda e: e["usd_5m"], reverse=True)
        for candidate in group:
            chosen = dict(candidate)
            chosen["merged_symbols"] = [e["symbol"] for e in group]
            forced = "long" if chosen["long_usd_5m"] >= chosen["short_usd_5m"] else "short"
            chosen["forced_side"] = forced
            chosen["passive_side"] = "buy" if forced == "long" else "sell"
            total = chosen["long_usd_5m"] + chosen["short_usd_5m"]
            chosen["dominance"] = (
                chosen["long_usd_5m"] / total
                if forced == "long"
                else chosen["short_usd_5m"] / total
            ) if total else 0.0
            chosen["utc"] = utc(t0_ms)
            events.append(chosen)

    # Cluster temporal: eventos de cualquier símbolo a <=30 min. El primero
    # del cluster es el primario; los siguientes son segundas oleadas.
    events.sort(key=lambda e: (e["t0_ms"], -e["usd_5m"]))
    cluster_id = None
    cluster_last = None
    for event in events:
        if cluster_last is None or event["t0_ms"] - cluster_last >= separation_min * 60_000:
            cluster_id = event["utc"]
            event["primary"] = True
        else:
            event["primary"] = False
        event["cluster_id"] = cluster_id
        cluster_last = event["t0_ms"]
    return events


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_klines(symbol: str, day: str, cache: Path) -> dict[int, dict[str, float]]:
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / f"{symbol}-1m-{day}.zip"
    if not target.exists() or target.stat().st_size == 0:
        url = BINANCE_URL.format(symbol=symbol, date=day)
        print(f"  descargando {url}", file=sys.stderr)
        with urllib.request.urlopen(url, timeout=60) as response:
            blob = response.read()
        target.write_bytes(blob)

    bars: dict[int, dict[str, float]] = {}
    with zipfile.ZipFile(target) as zf:
        names = [n for n in zf.namelist() if n.endswith(".csv")]
        if len(names) != 1:
            raise RuntimeError(f"{target}: {len(names)} CSV dentro del zip")
        with zf.open(names[0]) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8")
            for line in text:
                parts = line.strip().split(",")
                if not parts or not parts[0].isdigit():
                    continue
                minute = int(parts[0]) // 60_000
                bars[minute] = {
                    "open": float(parts[1]),
                    "high": float(parts[2]),
                    "low": float(parts[3]),
                    "close": float(parts[4]),
                    "volume": float(parts[5]),
                    "trades": int(parts[8]),
                }
    return bars


def measure(
    event: dict,
    bars: dict[int, dict[str, float]],
    minutes: dict[int, dict[str, float]],
) -> dict:
    minute = event["t0_ms"] // 60_000
    needed = [minute + k for k in range(0, max(HORIZONS_MIN) + 1)]
    missing = [m for m in needed if m not in bars]
    if missing:
        raise RuntimeError(
            f"{event['symbol']} {event['utc']}: faltan {len(missing)} minutos "
            f"(p.ej. {utc(missing[0] * 60_000)})"
        )

    entry = bars[minute]
    ref_open = entry["open"]
    ref_close = entry["close"]
    is_buy = event["passive_side"] == "buy"
    metrics: dict[str, float] = {}
    extremes: dict[int, float] = {}

    # Cota superior autoconsistente: peor precio de las barras [t0, t0+h) y
    # salida al cierre de t0+h. Asume fill perfecto en el extremo; no hay
    # look-ahead más allá del propio horizonte.
    for h in HORIZONS_MIN:
        window = [bars[minute + k] for k in range(h)]
        extreme_h = (
            min(bar["low"] for bar in window)
            if is_buy
            else max(bar["high"] for bar in window)
        )
        extremes[h] = extreme_h
        close_h = bars[minute + h]["close"]
        if is_buy:
            metrics[f"reversion_{h}m_bps"] = (close_h - extreme_h) / extreme_h * 10_000
            metrics[f"drift_{h}m_bps"] = (close_h - ref_open) / ref_open * 10_000
            metrics[f"fill_t0close_{h}m_bps"] = (
                close_h - ref_close
            ) / ref_close * 10_000
        else:
            metrics[f"reversion_{h}m_bps"] = (extreme_h - close_h) / extreme_h * 10_000
            metrics[f"drift_{h}m_bps"] = (ref_open - close_h) / ref_open * 10_000
            metrics[f"fill_t0close_{h}m_bps"] = (
                ref_close - close_h
            ) / ref_close * 10_000

    extreme = extremes[max(HORIZONS_MIN)]
    extreme_offset = 0
    best = extreme
    for k in range(max(HORIZONS_MIN)):
        bar = bars[minute + k]
        candidate = bar["low"] if is_buy else bar["high"]
        if (is_buy and candidate < best) or (not is_buy and candidate > best):
            best = candidate
            extreme_offset = k
    adverse_bps = (
        (ref_open - extreme) / ref_open * 10_000
        if is_buy
        else (extreme - ref_open) / ref_open * 10_000
    )
    # Diagnóstico: última impresión >= 1 M dentro de los 60 min posteriores.
    last_ge_1m = 0
    for k in range(0, 61):
        agg = minutes.get(minute + k)
        if agg and max(agg["long"], agg["short"]) >= 1e6:
            last_ge_1m = k

    out = dict(event)
    out.update(metrics)
    out.update(
        {
            "ref_open": ref_open,
            "ref_close": ref_close,
            "extreme": extreme,
            "extreme_offset_min": extreme_offset,
            "adverse_bps": adverse_bps,
            "last_ge_1m_min": last_ge_1m,
        }
    )
    return out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None

    def ranks(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=lambda i: values[i])
        out = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            average = (i + j) / 2 + 1
            for k in range(i, j + 1):
                out[order[k]] = average
            i = j + 1
        return out

    rx, ry = ranks(xs), ranks(ys)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    numerator = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    denominator = (
        sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)
    ) ** 0.5
    return round(numerator / denominator, 3) if denominator else None


def summarize(rows: list[dict], label: str) -> dict:
    def stats(values: list[float]) -> dict:
        return {
            "n": len(values),
            "median": round(statistics.median(values), 1) if values else None,
            "mean": round(statistics.mean(values), 1) if values else None,
            "min": round(min(values), 1) if values else None,
            "max": round(max(values), 1) if values else None,
        }

    summary = {"label": label, "n": len(rows), "adverse_bps": stats([r["adverse_bps"] for r in rows])}
    for h in HORIZONS_MIN:
        key = f"reversion_{h}m_bps"
        values = [r[key] for r in rows]
        summary[key] = stats(values)
        summary[key]["count_ge_hurdle"] = sum(1 for v in values if v >= HURDLE_BPS)
        summary[key]["share_ge_hurdle"] = (
            round(sum(1 for v in values if v >= HURDLE_BPS) / len(values), 3) if values else None
        )
        baseline = [r[f"fill_t0close_{h}m_bps"] for r in rows]
        summary[f"fill_t0close_{h}m_bps"] = stats(baseline)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--liquidations", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--cache", type=Path, default=Path("data/h12/size_reversion/klines"))
    args = parser.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    per_symbol = load_liquidations(args.liquidations)
    events = build_catalog(per_symbol)
    print(
        f"minutos-disparo Binance BTC/ETH >=10 M: {len(events)} "
        f"({sum(1 for e in events if e['primary'])} clusters tras 30 min)"
    )

    days = sorted(
        {
            (datetime.fromtimestamp(e["t0_ms"] / 1000, tz=timezone.utc)
             + timedelta(minutes=max(HORIZONS_MIN)))
            .strftime("%Y-%m-%d")
            for e in events
        }
        | {
            datetime.fromtimestamp(e["t0_ms"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            for e in events
        }
    )
    bars_by_symbol: dict[str, dict[int, dict[str, float]]] = {}
    for symbol in sorted({e["symbol"] for e in events}):
        merged: dict[int, dict[str, float]] = {}
        for day in days:
            merged.update(fetch_klines(symbol, day, args.cache))
        bars_by_symbol[symbol] = merged

    rows = []
    for event in events:
        rows.append(
            measure(event, bars_by_symbol[event["symbol"]], per_symbol[event["symbol"]])
        )
        row = rows[-1]
        print(
            f"{row['utc']} {row['symbol']:8s} {row['passive_side']:4s} "
            f"{'P' if row['primary'] else 'n'} "
            f"1m={row['usd_1m']/1e6:6.1f}M 5m={row['usd_5m']/1e6:6.1f}M "
            f"adv={row['adverse_bps']:7.1f}pb "
            f"rev5={row['reversion_5m_bps']:7.1f} rev30={row['reversion_30m_bps']:7.1f} "
            f"rev60={row['reversion_60m_bps']:7.1f}"
        )

    cluster_rows = [r for r in rows if r["primary"]]

    def count_thresholds(min_1m: float, floor_5m: float) -> dict:
        catalog = build_catalog(per_symbol, min_1m=min_1m, min_5m=floor_5m)
        return {
            "min_1m": min_1m,
            "floor_5m": floor_5m,
            "events": len(catalog),
            "clusters": len({e["cluster_id"] for e in catalog}),
        }

    summary = {
        "method": {
            "source_liquidations": str(args.liquidations),
            "source_sha256": sha256(args.liquidations),
            "price_source": "Binance USD-M daily 1m klines (data.binance.vision)",
            "trigger": "1m >= 5M, 5m >= 10M, >=5 prints, 30m cluster separation",
            "reversion_definition": (
                "worst price in [t0, t0+h) -> close at t0+h; upper bound "
                "assuming a perfect passive fill at the extreme"
            ),
            "hurdle_bps": HURDLE_BPS,
            "no_l2": True,
            "no_pnl": True,
            "note": "descriptive; not a backtest and not a pre-registration",
        },
        "events": rows,
        "summary": [
            summarize(rows, "all_trigger_minutes"),
            summarize(cluster_rows, "primary_clusters"),
            summarize(
                [r for r in cluster_rows if r["usd_5m"] < 25e6], "primary_10-25M"
            ),
            summarize(
                [r for r in cluster_rows if r["usd_5m"] >= 25e6], "primary_>=25M"
            ),
        ],
        "size_vs_reversion": {
            "primary_n": len(cluster_rows),
            "spearman_usd5m_vs_rev60": spearman(
                [r["usd_5m"] for r in cluster_rows],
                [r["reversion_60m_bps"] for r in cluster_rows],
            ),
            "all_n": len(rows),
            "spearman_all": spearman(
                [r["usd_5m"] for r in rows], [r["reversion_60m_bps"] for r in rows]
            ),
            "note": "descriptive only; n=5 clusters cannot support inference",
        },
        "clusters": sorted({r["cluster_id"] for r in rows}),
        "threshold_sensitivity": [
            count_thresholds(5e6, 10e6),
            count_thresholds(5e6, 25e6),
            count_thresholds(5e6, 50e6),
        ],
    }
    out = args.outdir / "size_reversion.json"
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nescrito {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
