"""H10 economic screening (plan rule 10), before calculating P&L.

It measures the dispersion of funding that the portfolio would have captured, not what it would have
earned: in non-overlapping 7-day windows, the average funding of the `k` names
with highest signal minus the lowest `k` signal, added over the window and
expressed in bp of the notional per position.

The bar is **not a constant**: it leaves the geometry. Rule 10 requires that each
position covers 0.1 R plus twice its cost, which with R = 250 USD is 37.50 USD per
position. The notional per position is 12,500/k, so the bar in pb is
37.50 / (12,500 / k) × 10,000 = **30 × k**: 120 bp with 4 positions per side, 240
with 8, 1,110 with 37. Comparing a median obtained with k = 37 against 120 bp is not
a screening, it is an error of units; that's why the JSON publishes the bar and the
geometry that produced it.

Rules, copied from pre-registration and not adjusted here:

- eligibility at t: >= 90 days of funding and price before t, average volume
  daily (median of 30 days, with data up to t-1) >= 5 M USD, and price and volume
  not null in t;
- signal: average of daily funding for the 7 days prior to t, standardized
  against its 90-day mean and deviation;
- wallet: `k = max(2, round(n/5))` per side, stopped by `--max-per-side` (8 per
  default), length of the lower end of the signal;
- window: 7 days from t; If a member disappears, they contribute the days they have.

No return, no relative price, no cost is calculated: if the screening fails, the
family is archived without backtest.

Usage:
    python scripts/screen_h10_dispersion.py
    python scripts/screen_h10_dispersion.py --max-per-side 37"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "h10"

# Portfolio geometry, that of pre-registration: 25,000 USD gross.
GROSS_USD = 25_000.0
PER_SIDE_USD = GROSS_USD / 2.0
# 0.1 R (R = 250 USD) + 2 × cost of a reference position, in dollars.
BAR_USD_PER_POSITION = 37.5

LOOKBACK = 90
WINDOW = 7
MIN_HISTORY = 90
MIN_ADV_USD = 5_000_000.0
MIN_ELIGIBLE = 20
DEFAULT_MAX_PER_SIDE = 8


def bar_bp(k: int) -> float:
    """Rule 10 bar in bp of the notional, given the geometry.

    With `k` positions per side the notional is 12,500/k, and the dollar bar is
    maintained at 37.50 per position: 37.50 / (12,500 / k) × 10,000 = 30 × k."""
    return BAR_USD_PER_POSITION / (PER_SIDE_USD / k) * 1e4


def _sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(panel_dir: Path = DATA) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    freeze_path = panel_dir / "freeze.json"
    if not freeze_path.is_file():
        raise SystemExit(f"falta {freeze_path}: panel is not frozen")
    freeze = json.loads(freeze_path.read_text(encoding="utf-8"))

    funding_path = panel_dir / "funding_daily.csv"
    perp_path = panel_dir / "perp_daily.csv"
    for path, key in ((funding_path, "funding_sha256"), (perp_path, "perp_sha256")):
        if _sha(path) != freeze[key]:
            raise SystemExit(f"{path.name}does not match frozen hash")

    funding = pd.read_csv(funding_path, parse_dates=["dt"])
    perp = pd.read_csv(perp_path, parse_dates=["dt"])
    funding["dt"] = pd.to_datetime(funding["dt"], utc=True).dt.floor("D")
    perp["dt"] = pd.to_datetime(perp["dt"], utc=True).dt.floor("D")
    return funding, perp, freeze


def panels(funding: pd.DataFrame, perp: pd.DataFrame):
    rate = funding.pivot_table(index="dt", columns="symbol", values="rate", aggfunc="sum").sort_index()
    close = perp.pivot_table(index="dt", columns="symbol", values="close", aggfunc="last").sort_index()
    quote = perp.pivot_table(index="dt", columns="symbol", values="quote_volume", aggfunc="last").sort_index()
    # Same index and same columns in all three series.
    rate = rate.reindex(index=close.index, columns=close.columns)
    quote = quote.reindex(index=close.index, columns=close.columns)
    return rate, close, quote


def signal_frame(rate: pd.DataFrame) -> pd.DataFrame:
    """Standardized signal with data up to t-1, isolated for auditing.

    The three `shift(1)` are the only defense against look-ahead and are tested
    with `scripts/validation_suite.py`: if the frame changes when poisoning the row
    on day t, the sign is reading the present."""
    signal = rate.rolling(WINDOW, min_periods=5).mean().shift(1)
    mean90 = rate.rolling(LOOKBACK, min_periods=60).mean().shift(1)
    std90 = rate.rolling(LOOKBACK, min_periods=60).std().shift(1)
    return (signal - mean90) / std90.where(std90 > 1e-12)


def screen(rate: pd.DataFrame, close: pd.DataFrame, quote: pd.DataFrame,
           max_per_side: int = DEFAULT_MAX_PER_SIDE,
           start: str | None = None, end: str | None = None,
           payoff: pd.DataFrame | None = None) -> dict:
    # All with data up to t-1: shifted one day before using it as a filter.
    adv = quote.rolling(30, min_periods=20).median().shift(1)
    history = close.notna().cumsum().shift(1)
    funding_days = rate.notna().cumsum().shift(1)

    zscore = signal_frame(rate)
    # `payoff` allows you to break the token-payment pairing without touching the token:
    # is the null baseline of the permutation tests.
    payoff_frame = rate if payoff is None else payoff

    dates = close.index
    monday = [d for d in dates if d.weekday() == 0
              and (start is None or d >= pd.Timestamp(start, tz="UTC"))
              and (end is None or d < pd.Timestamp(end, tz="UTC"))]
    windows: list[dict] = []
    eligible_counts: list[int] = []

    for date in monday:
        tradable = (
            (history.loc[date] >= MIN_HISTORY)
            & (funding_days.loc[date] >= MIN_HISTORY)
            & (adv.loc[date] >= MIN_ADV_USD)
            & (close.loc[date] > 0)
            & (quote.loc[date] > 0)
            & zscore.loc[date].notna()
        )
        members = [s for s in zscore.columns if bool(tradable.get(s, False))]
        eligible_counts.append(len(members))
        if len(members) < MIN_ELIGIBLE:
            continue

        ranked = zscore.loc[date, members].sort_values()
        count = max(2, int(round(len(members) * 0.2)))
        count = min(count, max_per_side)
        longs = list(ranked.index[:count])
        shorts = list(ranked.index[-count:])

        horizon = dates[(dates >= date) & (dates < date + pd.Timedelta(days=WINDOW))]
        if len(horizon) < WINDOW - 1:
            continue
        short_mean = payoff_frame.loc[horizon, shorts].mean(axis=1)
        long_mean = payoff_frame.loc[horizon, longs].mean(axis=1)
        daily = (short_mean - long_mean).dropna()
        if len(daily) < WINDOW - 2:
            continue

        captured_bp = float(daily.sum() * 1e4)
        required_bp = bar_bp(count)
        windows.append({
            "date": date.strftime("%Y-%m-%d"),
            "eligible": len(members),
            "k_per_side": count,
            "notional_usd": round(PER_SIDE_USD / count, 2),
            "bar_bp": round(required_bp, 2),
            "captured_bp": round(captured_bp, 2),
            "margin_bp": round(captured_bp - required_bp, 2),
        })

    if not windows:
        raise SystemExit("no valid windows: check eligibility")

    frame = pd.DataFrame(windows)
    frame["year"] = frame["date"].str[:4]
    values = frame["captured_bp"].to_numpy()
    bars = frame["bar_bp"].to_numpy()
    margins = frame["margin_bp"].to_numpy()

    by_year: dict[str, dict] = {}
    for year, group in frame.groupby("year"):
        by_year[year] = {
            "windows": int(len(group)),
            "median_bp": round(float(group["captured_bp"].median()), 2),
            "median_bar_bp": round(float(group["bar_bp"].median()), 2),
            "share_ge_bar": round(float((group["margin_bp"] >= 0).mean()), 3),
            "median_margin_bp": round(float(group["margin_bp"].median()), 2),
        }

    median_k = int(np.median(frame["k_per_side"]))
    median_eligible = int(np.median(eligible_counts)) if eligible_counts else 0
    return {
        "geometry": {
            "gross_usd": GROSS_USD,
            "per_side_usd": PER_SIDE_USD,
            "bar_usd_per_position": BAR_USD_PER_POSITION,
            "bar_bp_formula": "30 * k  (37,50 USD dividido por 12.500 / k)",
            "max_per_side": max_per_side,
            "k_per_side": {
                "min": int(frame["k_per_side"].min()),
                "median": median_k,
                "max": int(frame["k_per_side"].max()),
            },
            "notional_per_position_usd_median": round(PER_SIDE_USD / median_k, 2),
            "bar_bp": {
                "min": round(float(bars.min()), 2),
                "median": round(float(np.median(bars)), 2),
                "max": round(float(bars.max()), 2),
            },
        },
        "windows": int(len(values)),
        "median_bp": round(float(np.median(values)), 2),
        "mean_bp": round(float(values.mean()), 2),
        "p25_bp": round(float(np.percentile(values, 25)), 2),
        "p75_bp": round(float(np.percentile(values, 75)), 2),
        "bar_bp_applied": round(float(np.median(bars)), 2),
        "margin_bp": {
            "median": round(float(np.median(margins)), 2),
            "share_ge_bar": round(float((margins >= 0).mean()), 3),
        },
        "median_eligible": median_eligible,
        "min_eligible": int(min(eligible_counts)) if eligible_counts else 0,
        "by_year": by_year,
        "series": [{"date": w["date"], "captured_bp": w["captured_bp"],
                    "k_per_side": w["k_per_side"], "bar_bp": w["bar_bp"]}
                   for w in windows],
        "passed": bool(np.median(margins) >= 0 and median_eligible >= MIN_ELIGIBLE),
        "sample": windows[:5] + windows[-3:],
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="H10 dispersion screening")
    parser.add_argument("--max-per-side", type=int, default=DEFAULT_MAX_PER_SIDE,
                        help="position cap per side (0 = no cap, pure quintile)")
    parser.add_argument("--json", default=str(DATA / "screen.json"))
    parser.add_argument("--panel-dir", default=str(DATA),
                        help="alternative frozen panel (default data/h10)")
    parser.add_argument("--start", default=None, help="first evaluation date")
    parser.add_argument("--end", default=None, help="exclusive purpose of evaluation")
    args = parser.parse_args()

    funding, perp, freeze = load(Path(args.panel_dir))
    print(f"frozen panel:{freeze['symbols']}symbols,"
          f"{freeze.get('funding_rows', freeze.get('rows'))} filas de funding, "
          f"{freeze.get('perp_rows')} de velas")
    is_rate_frame, close, quote = panels(funding, perp)
    cap = args.max_per_side if args.max_per_side > 0 else 10_000
    result = screen(is_rate_frame, close, quote, cap, args.start, args.end)

    print(json.dumps({k: v for k, v in result.items() if k != "sample"}, indent=2, ensure_ascii=False))
    target = Path(args.json)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    geometry = result["geometry"]
    print(f"\ngeometry:{geometry['k_per_side']['median']} por lado · "
          f"{geometry['notional_per_position_usd_median']}USD per position ·"
          f"barra {result['bar_bp_applied']} pb (30 × k)")
    print(f"{'PASA' if result['passed'] else 'NO PASA'}: mediana {result['median_bp']} pb "
          f"frente a {result['bar_bp_applied']} pb · margen {result['margin_bp']['median']} pb · "
          f"escrito {target}")
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
