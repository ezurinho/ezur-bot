"""Power door: can the market provide the sign that the door demands?

Before freezing a family, it is calculated how many episodes are needed to
detect the minimum edge with sufficient power. If the market cannot give them in
the available window, the pre-registration is rejected **before** measuring: it is not a
As a result, it is an unviable design.

The formula is that of the one-sided t test with correction for non-normality
(Bailey & Lopez de Prado, *The Sharpe Ratio Efficient Frontier*, 2012, §3):

    n ≈ (z_{1-α} + z_{1-β})² · (1 − γ3·SR + (γ4−1)/4·SR²) / (SR − SR*)²

with SR at the native frequency of the episode. With SR* = 0 and normal returns
reduces to `(z_α + z_β)² / SR²`; the fat tail term only raises `n`.

In laboratory units: `SR = expectation / deviation` of the P&L per episode.
The minimum expectation is 40 bp of the notional (plan convention) and the deviation
comes out of the family's own P&L or, as an upper bound for a carry
market-neutral, of the weekly dispersion of the opportunity.

Usage:
    python scripts/power_gate.py --sigma-bp 400 --edge-bp 40 --available 187
    python scripts/power_gate.py --table
    python scripts/power_gate.py --sigma-bp 120 --edge-bp 40 --skew -1.5 --kurt 9"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCREEN_JSON = ROOT / "data" / "h10ext" / "screen_2020_2026.json"


def _z(p: float) -> float:
    """Inverse of the standard normal by bisection (without scipy)."""
    lo, hi = -10.0, 10.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def required_episodes(edge: float, sigma: float, alpha: float = 0.05,
                      power: float = 0.80, skew: float = 0.0,
                      kurt: float = 3.0) -> float:
    """Episodes needed to detect `edge` with `power` and `alpha` significance."""
    if edge <= 0 or sigma <= 0:
        raise ValueError("edge and sigma must be positive")
    sr = edge / sigma
    tail = 1.0 - skew * sr + (kurt - 1.0) / 4.0 * sr * sr
    return (tail) * ((_z(1 - alpha) + _z(power)) ** 2) / (sr * sr)


def empirical_sigma_bp() -> tuple[float, int]:
    """Deviation of the captured weekly dispersion, as an upper bound."""
    if not SCREEN_JSON.is_file():
        raise SystemExit(f"missing {SCREEN_JSON}")
    payload = json.loads(SCREEN_JSON.read_text(encoding="utf-8"))
    # The JSON only saves a sample of 8 rows; The deviation is estimated from
    # interquartile range, which is robust to carry tails.
    iqr = float(payload["p75_bp"]) - float(payload["p25_bp"])
    if iqr <= 0:
        raise SystemExit("the screening JSON does not bring useful quartiles")
    return iqr / 1.349, int(payload["windows"])


def report(edge_bp: float, sigma_bp: float, available: int | None,
           alpha: float, power: float, skew: float, kurt: float) -> dict:
    n = required_episodes(edge_bp, sigma_bp, alpha, power, skew, kurt)
    years = n / 52.0
    verdict = None
    if available is not None:
        verdict = "PASS" if available >= n else "FAIL"
    return {
        "edge_bp": edge_bp,
        "sigma_bp": sigma_bp,
        "alpha": alpha,
        "power": power,
        "skew": skew,
        "kurt": kurt,
        "episodes_needed": round(n, 1),
        "years_needed_weekly": round(years, 1),
        "available": available,
        "verdict": verdict,
    }


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Stat Power Gate")
    parser.add_argument("--edge-bp", type=float, default=40.0,
                        help="minimum expectancy per episode in bp (convention: 40)")
    parser.add_argument("--sigma-bp", type=float, default=None,
                        help="P&L deviation per episode; if missing, it is estimated")
    parser.add_argument("--available", type=int, default=None,
                        help="episodes that the market can give in the window")
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--power", type=float, default=0.80)
    parser.add_argument("--skew", type=float, default=0.0)
    parser.add_argument("--kurt", type=float, default=3.0)
    parser.add_argument("--table", action="store_true", help="sensitivity table")
    parser.add_argument("--json", default=None)
    args = parser.parse_args()

    sigma = args.sigma_bp
    if sigma is None:
        sigma, n_obs = empirical_sigma_bp()
        print(f"sigma estimated from the opportunity: {sigma:.1f} bps "
              f"({n_obs} screening windows 2020-2026)")
        print("This is an upper bound for a market-neutral carry: the P&L of a "
              "hedged position has less variance than the opportunity\n")

    if args.table:
        edges = (20.0, 40.0, 80.0, 120.0)
        sigmas = (50.0, 100.0, 200.0, 400.0)
        header = "sigma/edge"
        print(f"{header:>12}" + "".join(f"{e:>14.0f} pb" for e in edges))
        for s in sigmas:
            row = [f"{required_episodes(e, s):>16.0f}" for e in edges]
            print(f"{s:>10.0f} pb" + "".join(row))
        print("\nepisodes needed (α = 5 %, power = 80 %, normal returns)")
        print("one year of weekly data gives 52 episodes; five years, 260")
        return 0

    result = report(args.edge_bp, sigma, args.available, args.alpha,
                    args.power, args.skew, args.kurt)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.available is not None and result["verdict"] == "FAIL":
        print(f"\nDOES NOT PASS: {result['episodes_needed']:.0f} episodes are needed and "
              f"there are {args.available}. Pre-registration is rejected before measuring.")
        return 2
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
