"""Monte Carlo bootstrap over the closed history.

Pure functions over the rows the store returns. The only input is what already
closed: each run draws `horizon` closes with replacement from the same sample,
in random order, and tracks the final result and the deepest drawdown. With a
fixed seed the same history always gives the same answer, so two people looking
at the same record see the same numbers.

This is a stress map, not a forecast: it says how much the outcome depends on
the order and the luck of this sample, it does not estimate a future return and
it adds no lookahead. A close with no finite `pnl_net` is skipped and counted.
"""

from __future__ import annotations

import random
from typing import Any

DEFAULT_RUNS = 500
MAX_RUNS = 5000
DEFAULT_HORIZON: int | None = None
MAX_HORIZON = 1000
DEFAULT_RUIN_PCT = 20.0
DEFAULT_SEED = 1
MAX_SEED = 2**31 - 1
SMALL_SAMPLE = 5

NOTE = (
    "resamples the closed history with replacement: a stress map, "
    "not a forecast of future results"
)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _round(value: float | None, places: int = 2) -> float | None:
    return None if value is None else round(value, places)


def _percentile(ordered: list[float], q: float) -> float | None:
    """Linear-interpolated percentile over an already sorted list."""
    if not ordered:
        return None
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def build_monte_carlo(
    rows: list[dict[str, Any]],
    *,
    initial_capital: float | None = None,
    runs: int = DEFAULT_RUNS,
    horizon: int | None = None,
    seed: int = DEFAULT_SEED,
    ruin_pct: float = DEFAULT_RUIN_PCT,
) -> dict[str, Any]:
    """Bootstrap the closed results and return percentiles and ruin odds."""
    results: list[float] = []
    for row in rows:
        pnl = _finite(row.get("pnl_net"))
        if pnl is not None:
            results.append(pnl)

    sample = len(results)
    total_runs = _clamp(int(runs), 1, MAX_RUNS)
    capital = _finite(initial_capital)
    if capital is not None and capital <= 0:
        capital = None
    ruin_cut = _finite(ruin_pct)
    if ruin_cut is None or ruin_cut <= 0:
        ruin_cut = DEFAULT_RUIN_PCT
    ruin_cut = min(ruin_cut, 100.0)
    chosen_seed = _clamp(int(seed), 0, MAX_SEED)

    payload: dict[str, Any] = {
        "rows": len(rows),
        "trades": sample,
        "measured": sample,
        "unmeasured": len(rows) - sample,
        "runs": total_runs if sample else 0,
        "horizon": 0,
        "seed": chosen_seed,
        "initial_capital": _round(capital, 2),
        "ruin_pct": ruin_cut,
        "small_sample": sample < SMALL_SAMPLE,
        "final_net": {"p05": None, "p25": None, "p50": None, "p75": None, "p95": None},
        "drawdown_pct": {"p50": None, "p95": None, "worst": None},
        "loss_probability": None,
        "ruin_probability": None,
        "note": NOTE,
        "method": "bootstrap",
    }
    if sample == 0:
        return payload

    length = sample if horizon is None else int(horizon)
    length = _clamp(length, 1, MAX_HORIZON)
    payload["horizon"] = length

    rng = random.Random(chosen_seed)
    finals: list[float] = []
    drawdowns: list[float] = []
    losses = 0
    ruined = 0
    ruin_level = capital * (1.0 - ruin_cut / 100.0) if capital is not None else None

    for _ in range(total_runs):
        equity = capital if capital is not None else 0.0
        peak = equity
        worst_dd = 0.0
        hit_ruin = False
        for _ in range(length):
            equity += rng.choice(results)
            if equity > peak:
                peak = equity
            # Drawdown percent needs a positive peak; without capital the peak
            # is the running sum and only measured once it is above zero.
            if peak > 0:
                dd = (peak - equity) / peak
                if dd > worst_dd:
                    worst_dd = dd
            if ruin_level is not None and equity <= ruin_level:
                hit_ruin = True
        final = equity - (capital if capital is not None else 0.0)
        finals.append(final)
        drawdowns.append(worst_dd * 100.0)
        if final < 0:
            losses += 1
        if hit_ruin:
            ruined += 1

    finals_sorted = sorted(finals)
    drawdowns_sorted = sorted(drawdowns)
    payload["final_net"] = {
        "p05": _round(_percentile(finals_sorted, 0.05)),
        "p25": _round(_percentile(finals_sorted, 0.25)),
        "p50": _round(_percentile(finals_sorted, 0.50)),
        "p75": _round(_percentile(finals_sorted, 0.75)),
        "p95": _round(_percentile(finals_sorted, 0.95)),
    }
    payload["drawdown_pct"] = {
        "p50": _round(_percentile(drawdowns_sorted, 0.50)),
        "p95": _round(_percentile(drawdowns_sorted, 0.95)),
        "worst": _round(drawdowns_sorted[-1] if drawdowns_sorted else None),
    }
    payload["loss_probability"] = _round(losses / total_runs, 4)
    payload["ruin_probability"] = _round(ruined / total_runs, 4) if ruin_level is not None else None
    return payload
