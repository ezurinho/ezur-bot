"""H5 re-made on the frozen panel of H10, with its rules intact.

OVERCOMED. This engine closes and reopens the position every week, while H5
Keeps it open as long as it is in the wallet. Validated against
`server/funding_xs.py`, that difference splits hope by two (0.0155 R versus
to 0.0301 R in H5 majors), so **their figures are not used**. The engine
validated and the current numbers are in `scripts/validate_h5_engine.py` and
`docs/MEDICION-H5-PANEL-H10.md`. It is kept for traceability.

H5 pre-registered its rules on 20 liquidity-elected perpetuals from 2026, a
survival bias that your file declares. The H10 panel corrects just that
(887 symbols, listed within, point-in-time liquidity), so this script
applies the H5 rules as written—7-day z90 signal, quintile,
dollar-neutral, $25,000 gross, 6 bps per position per side, rebalancing
weekly—changing only the universe for that of the panel.

Two geometries, because H5 does not separate them and they matter here:

- `quintil`: `k = round(n/5)` per side, the pre-registration formula. With ~180
  Eligible positions are ~36 positions per side of ~347 USD.
- `k4`: 4 per side, which is what the formula gave with the 20 majors of H5 and the
  only geometry comparable to its published result.

H5 gates are in R and dollars, not pb, so they apply without
touch. The window is the validation window for H5 (2025-01-01/2026-10-31, cropped to
panel): it is an already worn window, so a positive result would not confirm
nothing; only the ruling is informative.

Usage:
    python scripts/h5_on_h10_panel.py"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "h10"

GROSS_USD = 25_000.0
PER_SIDE_USD = GROSS_USD / 2.0
R_USD = 250.0
COST_BP_PER_SIDE = 6.0
WINDOW = 7
LOOKBACK = 90
MIN_HISTORY = 90
MIN_ELIGIBLE = 10
START = pd.Timestamp("2025-01-01", tz="UTC")
END = pd.Timestamp("2026-11-01", tz="UTC")


def load_panels():
    funding = pd.read_csv(DATA / "funding_daily.csv", parse_dates=["dt"])
    perp = pd.read_csv(DATA / "perp_daily.csv", parse_dates=["dt"])
    for frame in (funding, perp):
        frame["dt"] = pd.to_datetime(frame["dt"], utc=True).dt.floor("D")
    rate = funding.pivot_table(index="dt", columns="symbol", values="rate", aggfunc="sum").sort_index()
    close = perp.pivot_table(index="dt", columns="symbol", values="close", aggfunc="last").sort_index()
    quote = perp.pivot_table(index="dt", columns="symbol", values="quote_volume", aggfunc="last").sort_index()
    rate = rate.reindex(index=close.index, columns=close.columns)
    quote = quote.reindex(index=close.index, columns=close.columns)
    return rate, close, quote


def run(rate: pd.DataFrame, close: pd.DataFrame, quote: pd.DataFrame,
        per_side: int | None, min_adv: float = 0.0) -> dict:
    history = close.notna().cumsum().shift(1)
    adv = quote.rolling(30, min_periods=20).median().shift(1)
    signal = rate.rolling(WINDOW, min_periods=5).mean().shift(1)
    mean90 = rate.rolling(LOOKBACK, min_periods=60).mean().shift(1)
    std90 = rate.rolling(LOOKBACK, min_periods=60).std().shift(1)
    zscore = (signal - mean90) / std90.where(std90 > 1e-12)

    dates = close.index[(close.index >= START) & (close.index < END)]
    mondays = [d for d in dates if d.weekday() == 0]

    episodes: list[dict] = []
    previous: tuple[list[str], list[str]] | None = None

    for date in mondays:
        tradable = (history.loc[date] >= MIN_HISTORY) & close.loc[date].gt(0) & zscore.loc[date].notna()
        if min_adv > 0:
            tradable &= adv.loc[date] >= min_adv
        members = [s for s in zscore.columns if bool(tradable.get(s, False))]
        if len(members) < MIN_ELIGIBLE:
            continue

        ranked = zscore.loc[date, members].sort_values()
        k = per_side if per_side else max(2, int(round(len(members) * 0.2)))
        k = min(k, len(members) // 2)
        longs = list(ranked.index[:k])
        shorts = list(ranked.index[-k:])
        previous = (longs, shorts)

        exit_date = date + pd.Timedelta(days=WINDOW)
        horizon = dates[(dates > date) & (dates <= exit_date)]
        if len(horizon) == 0:
            continue
        funding_days = rate.loc[horizon]
        notional = PER_SIDE_USD / k

        for side, names, sign in (("long", longs, 1.0), ("short", shorts, -1.0)):
            for symbol in names:
                entry = close.at[date, symbol]
                if not np.isfinite(entry) or entry <= 0:
                    continue
                series = close[symbol].loc[horizon].dropna()
                if series.empty:
                    continue
                exit_price = float(series.iloc[-1])
                price = sign * (exit_price / float(entry) - 1.0) * notional
                funding_rate = funding_days[symbol].dropna().sum()
                funding = -sign * float(funding_rate) * notional
                cost = 2.0 * (COST_BP_PER_SIDE / 1e4) * notional
                episodes.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "symbol": symbol,
                    "side": side,
                    "price": price,
                    "funding": funding,
                    "cost": cost,
                    "net": price + funding - cost,
                })

    frame = pd.DataFrame(episodes)
    if frame.empty:
        raise SystemExit("no episodes: check window and eligibility")

    operations = 2 * len(frame)
    net = float(frame["net"].sum())
    wins = float(frame.loc[frame["net"] > 0, "net"].sum())
    losses = float(-frame.loc[frame["net"] < 0, "net"].sum())
    top5 = float(frame["net"].nlargest(5).sum())

    by_year = {}
    frame["year"] = frame["date"].str[:4]
    for year, group in frame.groupby("year"):
        by_year[year] = {
            "episodios": int(len(group)),
            "neto": round(float(group["net"].sum()), 2),
            "top5_sin": round(float(group["net"].sum() - group["net"].nlargest(5).sum()), 2),
            "precio": round(float(group["price"].sum()), 2),
            "funding": round(float(group["funding"].sum()), 2),
        }

    return {
        "posiciones_por_lado_mediana": int(np.median([len(previous[0])])) if previous else 0,
        "episodios": int(len(frame)),
        "operaciones": int(operations),
        "neto": round(net, 2),
        "pf": round(wins / losses, 4) if losses > 0 else None,
        "esperanza_R_op": round(net / operations / R_USD, 4),
        "coste_R_op": round(float(frame["cost"].sum()) / operations / R_USD, 4),
        "top5_sin": round(net - top5, 2),
        "precio": round(float(frame["price"].sum()), 2),
        "funding": round(float(frame["funding"].sum()), 2),
        "coste": round(float(frame["cost"].sum()), 2),
        "por_anio": by_year,
        "puertas": {
            "ops >= 100": int(operations) >= 100,
            "PF > 1,10": (wins / losses if losses > 0 else 0) > 1.10,
            "expectancy > 0.05 R": (net / operations / R_USD) > 0.05,
            "cost < 0.25 R": (float(frame["cost"].sum()) / operations / R_USD) < 0.25,
            "without top-5 > 0": (net - top5) > 0,
        },
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rate, close, quote = load_panels()
    print(f"panel:{close.shape[1]}symbols,{len(close)}days"
          f"({close.index.min().date()} / {close.index.max().date()})")
    results = {}
    configs = (
        ("unfiltered liquidity quintile", None, 0.0),
        ("quintile with panel filter (5 M USD)", None, 5_000_000.0),
        ("k=4 on the filtered panel", 4, 5_000_000.0),
    )
    for label, per_side, min_adv in configs:
        results[label] = run(rate, close, quote, per_side, min_adv)
        result = results[label]
        print(f"\n== {label} · {result['posiciones_por_lado_mediana']} per side ==")
        print(json.dumps({k: v for k, v in result.items() if k != "por_anio"}, indent=2, ensure_ascii=False))
        print(json.dumps(result["por_anio"], indent=2, ensure_ascii=False))

    target = DATA / "h5_on_h10.json"
    target.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nwrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
