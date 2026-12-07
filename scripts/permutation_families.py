"""Nullity due to permutation for H6, H7 and H9.

Each family has its motor and its signal data, so the permutation applies
about what acts as a signal, never about the strategy's P&L series (the
Sharpe and hope are invariant to the order of returns: that null would be
degenerate).

- **H6 (TSMOM)**: the signal comes from the price itself. **returns are shuffled
  daily** of each symbol and the price is reconstructed: the
  trend persistence and the marginal distribution is preserved.
- **H7 (taker flow)**: the **flow ratio** of each symbol in the
  time; prices, volume and funding remain real.
- **H8 (spread between venues)**: the **funding** of each (active, venue) is shuffled;
  prices and execution remain real, so the signal stops knowing what is
  expensive.
- **H9 (basis)**: the **funding** of each symbol is shuffled. Notice: H9 signal
  adds basis and funding, and the basis remains intact, so this nullity only measures
  the funding part. For the basic part, the engine is also run with
  `perp = spot` (exactly zero basis), which isolates the carry.

The question is not “is the benefit significant?” —all three lose—but
"Is the verdict distinguishable from noise?": if the observed falls within the
nullity, the file is held in the door, not in evidence of damage.

p-values ​​use +1 correction, `(1 + #{nulo ≥ observado}) / (N + 1)`;
`proporcion_peores` is something else—the fraction of permutations below the
observed—and should not be read as p.

In H6 the permutation preserves the drift per symbol, so the valid contrast
is the observed difference − null, not the level. `--diagnostico-demean N`
repeats the nullity with incorrect returns just to document why that way
not valid (leaves variance carryover).

Usage:
    python scripts/permutation_families.py --permutations 50
    python scripts/permutation_families.py --family H7 --permutations 20"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.basis_carry import load_panels as load_basis, run_basis_carry  # noqa: E402
from server.funding_spread import load_panels as load_spread, run_spread  # noqa: E402
from server.taker_flow import load_data as load_flow, run_flow  # noqa: E402
from server.tsmom import load_prices, run_tsmom  # noqa: E402

START = pd.Timestamp("2025-01-01", tz="UTC")
END = pd.Timestamp("2026-11-01", tz="UTC")
YEARS = (END - START).days / 365.25


def shuffle_columns(frame: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    values = frame.to_numpy(dtype=float, copy=True)
    for column in range(values.shape[1]):
        series = values[:, column]
        mask = np.isfinite(series)
        block = series[mask]
        rng.shuffle(block)
        series[mask] = block
        values[:, column] = series
    return pd.DataFrame(values, index=frame.index, columns=frame.columns)


def shuffle_returns(
    prices: pd.DataFrame, rng: np.random.Generator, demean: bool = False
) -> pd.DataFrame:
    """Shuffle returns and rebuild the price, preserving the gaps.

    `demean=True` exists only as a diagnostic: subtracts the average arithmetic return
    of each symbol. It is not a valid null (see the script docstring), and its
    result is cited in `docs/ARCHIVO-H6.md`."""
    returns = prices.pct_change(fill_method=None)
    values = returns.to_numpy(dtype=float, copy=True)
    for column in range(values.shape[1]):
        series = values[:, column]
        mask = np.isfinite(series)
        if demean and mask.any():
            series[mask] = series[mask] - series[mask].mean()
        block = series[mask]
        rng.shuffle(block)
        series[mask] = block
        values[:, column] = series
    growth = np.where(np.isfinite(values), 1.0 + values, 1.0)
    base = prices.apply(lambda column: column.dropna().iloc[0] if column.notna().any() else np.nan)
    rebuilt = pd.DataFrame(growth, index=prices.index, columns=prices.columns).cumprod() * base
    return rebuilt.where(prices.notna())


def metrics(summary: dict) -> dict:
    return {
        "episodios": summary.get("episodes", 0),
        "operaciones": summary.get("operations", 0),
        "esperanza_R": round(float(summary.get("expectancy_r", 0.0)), 4),
        "pf": summary.get("profit_factor"),
        "neto_pct": summary.get("net_pct"),
    }


def run_h6(prices: pd.DataFrame) -> dict:
    return metrics(run_tsmom(prices, 28, False, 7).summary(years=YEARS))


def run_h7(ratio, close, notional, funding) -> dict:
    return metrics(run_flow(ratio, close, notional, funding, lookback=20,
                            signal_days=3, hold=3, quantile=0.2).summary(years=YEARS))


def run_h8(funding, prices) -> dict:
    return metrics(run_spread(funding, prices, start=START.strftime("%Y-%m-%d"),
                              end=END.strftime("%Y-%m-%d"), lookback=7,
                              rebalance="W", entry=0.12, exit=0.03).summary(years=YEARS))


def run_h9(spot, perp, funding, basis_override=None) -> dict:
    return metrics(run_basis_carry(spot, perp, funding,
                                   start=START.strftime("%Y-%m-%d"),
                                   end=END.strftime("%Y-%m-%d"),
                                   lookback=7, rebalance="W", quantile=0.2,
                                   entry=0.00025, exit=0.00010,
                                   basis_override=basis_override).summary(years=YEARS))


def summarise(
    name: str, observed: dict, null: list[float], two_sided: bool = True
) -> dict:
    """Summary of an annulment.

    `two_sided=False` omits `p_valor_dos_colas` and `percentil_abs`: they only have
    meaning if the null is centered on zero. When the drift is preserved (H6)
    The contrast is one of difference and those two numbers are deceiving."""
    values = np.array(null, dtype=float)
    observed_r = observed["esperanza_R"]
    summary = {
        "familia": name,
        "observado": observed,
        "nulidad": {
            "permutaciones": len(values),
            "media_R": round(float(values.mean()), 4),
            "p5_R": round(float(np.percentile(values, 5)), 4),
            "p50_R": round(float(np.median(values)), 4),
            "p95_R": round(float(np.percentile(values, 95)), 4),
        },
    }
    if two_sided:
        p_value = (1 + int((np.abs(values) >= abs(observed_r)).sum())) / (len(values) + 1)
        summary["p_valor_dos_colas"] = round(p_value, 4)
        summary["percentil_abs"] = round(
            float((np.abs(values) < abs(observed_r)).mean() * 100), 1)
    return summary


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Permutaciones de H6, H7 y H9")
    parser.add_argument("--permutations", type=int, default=50)
    parser.add_argument("--seed", type=int, default=20261127)
    parser.add_argument("--family", default="all",
                        choices=("all", "H6", "H7", "H8", "H9"))
    parser.add_argument("--json", default=str(ROOT / "data" / "permutation_families.json"))
    parser.add_argument("--diagnostico-demean", dest="diagnostico_demean", type=int,
                        default=0, help="permutaciones extra con retornos demeaneados (H6)")
    args = parser.parse_args()
    rng = np.random.default_rng(args.seed)
    results: dict[str, dict] = {}

    if args.family in ("all", "H6"):
        prices = load_prices(ROOT / "data" / "funding_xs" / "perp_1d_panel.csv")
        prices = prices[(prices.index >= START) & (prices.index < END)]
        observed = run_h6(prices)
        null = [run_h6(shuffle_returns(prices, rng))["esperanza_R"]
                for _ in range(args.permutations)]
        results["H6"] = summarise("H6", observed, null, two_sided=False)
        values = np.array(null, dtype=float)
        observed_r = observed["esperanza_R"]
        worse = float((values < observed_r).mean())
        results["H6"]["proporcion_peores"] = round(worse, 4)
        results["H6"]["p_unilateral"] = round(
            (1 + int((values >= observed_r).sum())) / (len(values) + 1), 4)
        results["H6"]["diferencia_observado_nulo_R"] = round(
            float(observed_r - values.mean()), 4)
        print(f"H6 observado {observed_r} R · p unilateral "
              f"{results['H6']['p_unilateral']} · mejor que el {worse * 100:.0f} % · "
              f"diferencia vs nulidad {results['H6']['diferencia_observado_nulo_R']} R")
        if args.diagnostico_demean:
            clean = np.array([run_h6(shuffle_returns(prices, rng, demean=True))["esperanza_R"]
                              for _ in range(args.diagnostico_demean)])
            results["H6"]["diagnostico_demean"] = {
                "permutaciones": len(clean),
                "media_R": round(float(clean.mean()), 4),
                "p50_R": round(float(np.median(clean)), 4),
            }
            print(f"H6 arithmetic demean (diagnosis) mean"
                  f"{results['H6']['diagnostico_demean']['media_R']} R · mediana "
                  f"{results['H6']['diagnostico_demean']['p50_R']} R")

    if args.family in ("all", "H7"):
        ratio, close, notional, funding = load_flow(
            ROOT / "data" / "flow" / "taker_flow_1d.csv",
            ROOT / "data" / "funding_xs" / "funding_panel.csv")
        mask = (close.index >= START) & (close.index < END)
        ratio, close, notional = ratio[mask], close[mask], notional[mask]
        funding = funding[(funding.index >= START) & (funding.index < END)]
        observed = run_h7(ratio, close, notional, funding)
        null = [run_h7(shuffle_columns(ratio, rng), close, notional, funding)["esperanza_R"]
                for _ in range(args.permutations)]
        results["H7"] = summarise("H7", observed, null)
        print(f"H7 observado {observed['esperanza_R']} R · "
              f"p = {results['H7']['p_valor_dos_colas']}")

    if args.family in ("all", "H8"):
        funding, prices = load_spread(ROOT / "data" / "funding_spread" / "funding_daily.csv",
                                      ROOT / "data" / "funding_spread" / "prices_daily.csv")
        observed = run_h8(funding, prices)
        null = [run_h8(shuffle_columns(funding, rng), prices)["esperanza_R"]
                for _ in range(args.permutations)]
        results["H8"] = summarise("H8", observed, null)
        print(f"H8 observado {observed['esperanza_R']} R · "
              f"p = {results['H8']['p_valor_dos_colas']}")

    if args.family in ("all", "H9"):
        spot, perp, funding = load_basis(ROOT / "data" / "basis" / "spot_daily.csv",
                                         ROOT / "data" / "basis" / "perp_daily.csv",
                                         ROOT / "data" / "basis" / "funding_daily.csv")
        basis = perp / spot - 1.0
        observed = run_h9(spot, perp, funding)
        isolated = run_h9(spot, spot, funding)
        null_funding = [run_h9(spot, perp, shuffle_columns(funding, rng))["esperanza_R"]
                        for _ in range(args.permutations)]
        full_runs = [run_h9(spot, perp, shuffle_columns(funding, rng),
                            shuffle_columns(basis, rng))
                     for _ in range(args.permutations)]
        null = [run["esperanza_R"] for run in full_runs]
        results["H9"] = summarise("H9", observed, null)
        results["H9"]["nulidad"]["episodios_mediana"] = int(np.median(
            [run["episodios"] for run in full_runs]))
        funding_summary = summarise("H9", observed, null_funding)
        results["H9"]["nulidad_solo_funding"] = funding_summary["nulidad"]
        results["H9"]["p_value_only_funding"] = funding_summary["p_valor_dos_colas"]
        results["H9"]["solo_funding"] = isolated
        print(f"H9 observado {observed['esperanza_R']}R · funding only"
              f"{isolated['esperanza_R']} R · p (basis+funding) = "
              f"{results['H9']['p_valor_dos_colas']}· p (funding only) ="
              f"{results['H9']['p_value_only_funding']}")

    print(json.dumps(results, indent=2, ensure_ascii=False))
    target = Path(args.json)
    payload = json.loads(target.read_text(encoding="utf-8")) if target.is_file() else {}
    payload.update(results)
    target.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"escrito {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
