#!/usr/bin/env python3
"""H12 pre-flight: paridad de venue, 25 M ajustado y simulación de gates.

Solo usa el CSV de 30 días que ya existe. No compra datos, no usa L2, no
calcula P&L y no toca el holdout.

Qué hace:
  1. Cuenta el trigger del charter por venue (Binance, Bybit, OKX), BTC/ETH:
     1m >= 5 M, 5m >= 10 M, >=5 prints, separación de 30 min.
  2. Separa clusters brutos y efectivos (misma semana ISO y misma dirección).
  3. Recalcula el único evento de 25 M con los ratios de sesgo del cross-check
     de Tardis (0,807 ETH; 0,815 BTC; 0,855 total; 0,949 ventana del evento).
  4. Simula la probabilidad de pasar los gates de 10 eventos y 20 fills con la
     tasa observada y con sensibilidades de 0,5/1/2 eventos por 30 días.

Uso:
    python scripts/h12_free_checks.py \
        --liquidations data/h12/audit/liquidations_full_20260807.csv \
        --outdir data/h12/free_checks
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

VENUES = ("binance", "bybit", "okx")
SYMBOLS = ("BTCUSDT", "ETHUSDT")
SEPARATION_MIN = 30
MIN_1M = 5e6
MIN_5M = 10e6
MIN_PRINTS = 5
EVENT_THRESHOLD = 10
FILL_THRESHOLD = 20
ORDERS_PER_EVENT = 4

# Ratios Tardis/colector del cross-check del 2026-08-01.
# Para Binance: 0,807 ETH, 0,815 BTC, 0,855 total del día.
# La ventana del evento del 18:30 fue 10,983/10,420 = 1,054 -> 0,949.
BIAS_FACTORS = {
    "binance_eth_daily": 0.807,
    "binance_btc_daily": 0.815,
    "binance_all_daily": 0.855,
    "binance_event_window": 1 / 1.054,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc(minute: int) -> str:
    return datetime.fromtimestamp(minute * 60, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M"
    )


def load_liquidations(path: Path) -> dict:
    """venue -> symbol -> minute -> agregados."""
    data = {
        venue: {
            symbol: defaultdict(lambda: {"usd": 0.0, "n": 0, "long": 0.0, "short": 0.0})
            for symbol in SYMBOLS
        }
        for venue in VENUES
    }
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            venue = row["exchange"]
            symbol = row["symbol"]
            if venue not in data or symbol not in data[venue]:
                continue
            minute = int(row["ts_ms"]) // 60_000
            usd = float(row["usd"])
            agg = data[venue][symbol][minute]
            agg["usd"] += usd
            agg["n"] += 1
            if row["event"] == "long_liquidated":
                agg["long"] += usd
            elif row["event"] == "short_liquidated":
                agg["short"] += usd
    return data


def build_catalog(
    venue_data: dict,
    min_1m: float = MIN_1M,
    min_5m: float = MIN_5M,
    min_prints: int = MIN_PRINTS,
    separation: int = SEPARATION_MIN,
) -> list[dict]:
    """Trigger del charter, un evento por minuto-disparo y clustering posterior."""
    candidates: dict[int, list[dict]] = defaultdict(list)
    for symbol, minutes in venue_data.items():
        for minute, agg in minutes.items():
            if agg["usd"] < min_1m:
                continue
            window = [minutes.get(minute - k) for k in range(5)]
            usd_5m = sum(w["usd"] for w in window if w)
            prints_5m = sum(int(w["n"]) for w in window if w)
            if usd_5m < min_5m or prints_5m < min_prints:
                continue
            candidates[minute].append(
                {
                    "minute": minute,
                    "symbol": symbol,
                    "usd_1m": agg["usd"],
                    "usd_5m": usd_5m,
                    "prints_5m": prints_5m,
                    "long_usd_5m": sum(w["long"] for w in window if w),
                    "short_usd_5m": sum(w["short"] for w in window if w),
                }
            )

    events: list[dict] = []
    for minute in sorted(candidates):
        group = sorted(candidates[minute], key=lambda e: e["usd_5m"], reverse=True)
        chosen = dict(group[0])
        chosen["merged_symbols"] = sorted({e["symbol"] for e in group})
        chosen["long_usd_5m"] = sum(e["long_usd_5m"] for e in group)
        chosen["short_usd_5m"] = sum(e["short_usd_5m"] for e in group)
        forced = (
            "long"
            if chosen["long_usd_5m"] >= chosen["short_usd_5m"]
            else "short"
        )
        chosen["forced_side"] = forced
        chosen["passive_side"] = "buy" if forced == "long" else "sell"
        chosen["utc"] = utc(minute)
        events.append(chosen)

    # Misma lógica que el estudio: el reloj se actualiza con cada disparo,
    # no solo con el primario. Un segundo disparo reinicia la separación.
    cluster_id = None
    cluster_last = None
    for event in events:
        if (
            cluster_last is None
            or event["minute"] - cluster_last >= separation
        ):
            cluster_id = event["utc"]
            event["primary"] = True
        else:
            event["primary"] = False
        event["cluster_id"] = cluster_id
        cluster_last = event["minute"]
    return events


def effective_clusters(primary: list[dict]) -> int:
    """Colapsa clusters brutos de la misma semana ISO y misma dirección."""
    keys = set()
    for event in primary:
        dt = datetime.fromtimestamp(event["minute"] * 60, tz=timezone.utc)
        iso = dt.isocalendar()
        keys.add((iso.year, iso.week, event["forced_side"]))
    return len(keys)


def max_rolling_5m(venue_data: dict, symbol: str) -> dict:
    minutes = venue_data[symbol]
    if not minutes:
        return {"usd": 0.0, "utc": None}
    best = (0.0, 0)
    for minute in minutes:
        total = sum(minutes.get(minute - k, {}).get("usd", 0.0) for k in range(5))
        if total > best[0]:
            best = (total, minute)
    return {"usd": round(best[0], 2), "utc": utc(best[1])}


def adjusted_notionals(event: dict) -> dict:
    raw = event["usd_5m"]
    if event["symbol"] == "ETHUSDT":
        factors = {
            "eth_daily": BIAS_FACTORS["binance_eth_daily"],
            "all_daily": BIAS_FACTORS["binance_all_daily"],
            "event_window": BIAS_FACTORS["binance_event_window"],
        }
    else:
        factors = {
            "btc_daily": BIAS_FACTORS["binance_btc_daily"],
            "all_daily": BIAS_FACTORS["binance_all_daily"],
            "event_window": BIAS_FACTORS["binance_event_window"],
        }
    values = {name: round(raw * factor, 2) for name, factor in factors.items()}
    return {
        "raw_usd": round(raw, 2),
        "adjusted_usd": values,
        "min_usd": min(values.values()),
        "max_usd": max(values.values()),
        "crosses_25m": min(values.values()) < 25e6 <= max(values.values()),
        "below_25m_at_min": min(values.values()) < 25e6,
    }


def poisson_pmf(k: int, lam: float) -> float:
    return math.exp(-lam) * lam**k / math.factorial(k)


def poisson_sf(k: int, lam: float) -> float:
    """P(X >= k)."""
    return max(0.0, 1.0 - sum(poisson_pmf(i, lam) for i in range(k)))


def binomial_sf(k: int, n: int, p: float) -> float:
    """P(X >= k)."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    return sum(
        math.comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k, n + 1)
    )


def binomial_percentile(n: int, p: float, q: float) -> int:
    """Menor k con P(X <= k) >= q."""
    acc = 0.0
    for k in range(n + 1):
        acc += math.comb(n, k) * p**k * (1 - p) ** (n - k)
        if acc >= q:
            return k
    return n


def gate_probabilities(rate_per_30d: float, fill_rate: float) -> dict:
    """P(E>=10 y F>=20) para una tasa de eventos y una tasa de fill."""
    lam = rate_per_30d * 365.0 / 30.0
    p_event = poisson_sf(EVENT_THRESHOLD, lam)
    p_fill_given_10 = binomial_sf(
        FILL_THRESHOLD, ORDERS_PER_EVENT * EVENT_THRESHOLD, fill_rate
    )
    max_events = 80
    joint = 0.0
    for events in range(EVENT_THRESHOLD, max_events + 1):
        weight = poisson_pmf(events, lam)
        if weight < 1e-12:
            continue
        joint += weight * binomial_sf(
            FILL_THRESHOLD, ORDERS_PER_EVENT * events, fill_rate
        )
    return {
        "rate_per_30d": rate_per_30d,
        "lambda_12m": round(lam, 3),
        "p_events_ge_10": round(p_event, 4),
        "p_fills_ge_20_given_10": round(p_fill_given_10, 4),
        "p_joint": round(joint, 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--liquidations", type=Path, required=True)
    parser.add_argument("--outdir", type=Path, required=True)
    args = parser.parse_args()

    args.outdir.mkdir(parents=True, exist_ok=True)
    data = load_liquidations(args.liquidations)

    venues = []
    all_events = []
    for venue in VENUES:
        events = build_catalog(data[venue])
        primary = [e for e in events if e["primary"]]
        events_25 = [e for e in primary if e["usd_5m"] >= 25e6]
        for event in events_25:
            event["venue"] = venue
            event["adjusted"] = adjusted_notionals(event)
        all_events.extend(events_25)

        sensitivity = []
        for floor in (20e6, 25e6, 30e6, 40e6):
            cat = build_catalog(data[venue], min_5m=floor)
            prim = [e for e in cat if e["primary"]]
            sensitivity.append(
                {
                    "floor_usd": floor,
                    "trigger_minutes": len(cat),
                    "raw_clusters": len(prim),
                    "effective_clusters": effective_clusters(prim),
                    "events_at_floor": len(prim),
                }
            )

        single_print = build_catalog(data[venue], min_prints=1)
        single_primary = [e for e in single_print if e["primary"]]
        single_25 = [e for e in single_primary if e["usd_5m"] >= 25e6]

        venues.append(
            {
                "venue": venue,
                "trigger_minutes": len(events),
                "raw_clusters": len(primary),
                "effective_clusters": effective_clusters(primary),
                "events_25m": len(events_25),
                "effective_25m": effective_clusters(events_25),
                "max_5m": {
                    symbol: max_rolling_5m(data[venue], symbol)
                    for symbol in SYMBOLS
                },
                "floor_sensitivity": sensitivity,
                "single_print_sensitivity": {
                    "trigger_minutes": len(single_print),
                    "raw_clusters": len(single_primary),
                    "events_25m": len(single_25),
                    "max_5m_usd": round(
                        max((e["usd_5m"] for e in single_primary), default=0.0),
                        2,
                    ),
                },
                "events_25m_detail": [
                    {
                        "utc": e["utc"],
                        "symbol": e["symbol"],
                        "usd_5m": round(e["usd_5m"], 2),
                        "usd_1m": round(e["usd_1m"], 2),
                        "prints_5m": e["prints_5m"],
                        "forced_side": e["forced_side"],
                        "passive_side": e["passive_side"],
                        "adjusted": e["adjusted"],
                    }
                    for e in events_25
                ],
            }
        )

    # Simulación exacta de los gates.
    simulation = []
    for rate in (0.0, 0.5, 1.0, 2.0):
        row = {"rate_per_30d": rate, "by_fill_rate": {}}
        for fill_rate in (0.3, 0.4, 0.5):
            row["by_fill_rate"][str(fill_rate)] = gate_probabilities(rate, fill_rate)
        simulation.append(row)

    p5_fills = binomial_percentile(ORDERS_PER_EVENT * EVENT_THRESHOLD, 0.5, 0.05)
    p50_fills = binomial_percentile(ORDERS_PER_EVENT * EVENT_THRESHOLD, 0.5, 0.50)

    result = {
        "method": {
            "source_liquidations": str(args.liquidations),
            "source_sha256": sha256(args.liquidations),
            "trigger": (
                "1m >= 5M, 5m >= 10M, >=5 prints, 30m separation, "
                "BTC/ETH merged per minute"
            ),
            "effective_cluster": "same ISO week and same forced side",
            "bias_factors": BIAS_FACTORS,
            "gate": {"events": EVENT_THRESHOLD, "fills": FILL_THRESHOLD},
            "orders_per_event": ORDERS_PER_EVENT,
            "no_purchase": True,
            "no_l2": True,
            "no_pnl": True,
            "holdout_untouched": True,
        },
        "venues": venues,
        "events_25m_all": all_events,
        "gate_simulation": simulation,
        "fill_distribution": {
            "expected_fills_10_events": ORDERS_PER_EVENT * EVENT_THRESHOLD * 0.5,
            "p_fills_ge_20": round(
                binomial_sf(FILL_THRESHOLD, ORDERS_PER_EVENT * EVENT_THRESHOLD, 0.5),
                4,
            ),
            "p5_fills": p5_fills,
            "median_fills": p50_fills,
            "p_fills_ge_20_at_40pct": round(
                binomial_sf(
                    FILL_THRESHOLD, ORDERS_PER_EVENT * EVENT_THRESHOLD, 0.4
                ),
                4,
            ),
            "p_fills_ge_20_at_30pct": round(
                binomial_sf(
                    FILL_THRESHOLD, ORDERS_PER_EVENT * EVENT_THRESHOLD, 0.3
                ),
                4,
            ),
        },
    }

    out = args.outdir / "free_checks.json"
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"{'venue':8s} {'trig':>5s} {'raw':>5s} {'eff':>5s} {'25M':>4s} {'max5m':>10s}")
    for venue in venues:
        max5 = max(
            (venue["max_5m"][symbol]["usd"] for symbol in SYMBOLS), default=0.0
        )
        print(
            f"{venue['venue']:8s} {venue['trigger_minutes']:5d} "
            f"{venue['raw_clusters']:5d} {venue['effective_clusters']:5d} "
            f"{venue['events_25m']:4d} {max5/1e6:9.2f}M"
        )
    print("\n25M:")
    for event in all_events:
        print(
            f"  {event['venue']} {event['utc']} {event['symbol']} "
            f"raw={event['usd_5m']/1e6:.2f}M "
            f"adj={event['adjusted']['min_usd']/1e6:.2f}-"
            f"{event['adjusted']['max_usd']/1e6:.2f}M "
            f"crosses={event['adjusted']['crosses_25m']}"
        )
    print("\ngates (rate/30d -> P(E>=10), P(F>=20|10), P(joint) at 50% fill):")
    for row in simulation:
        g = row["by_fill_rate"]["0.5"]
        print(
            f"  {row['rate_per_30d']:.1f} -> {g['p_events_ge_10']:.3f} "
            f"{g['p_fills_ge_20_given_10']:.3f} {g['p_joint']:.3f}"
        )
    print(f"\np5 fills (10 events, 50%): {p5_fills}; median: {p50_fills}")
    print(f"escrito {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
