"""Monte Carlo bootstrap over the closed history.

Pure functions over the rows the store returns. The only input is what already
closed: each run draws `horizon` closes with replacement from the same sample,
in random order, and tracks the final result and the deepest drawdown. With a
fixed seed the same history always gives the same answer, so two people looking
at the same record see the same numbers.

Two options move the replay closer to what a broker would accept:

- `lot_size`: every trade is replayed with its units floored to whole lots
  (`units // lot_size * lot_size`) and its PnL scaled by the same fraction; a
  trade under one lot is skipped and pays nothing. The answer carries the
  unrounded expectation next to the integer-lot one, with the same draws.
- `block`: mean block length in trades. `1` keeps the i.i.d. draw; above one
  the stationary bootstrap (Politis-Romano) replays runs of consecutive closes
  in chronological order, so streaks stay together.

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
DEFAULT_LOT_SIZE = 1
MAX_LOT_SIZE = 1_000_000
DEFAULT_BLOCK = 1
MAX_BLOCK = 100

NOTE = (
    "resamples the closed history with replacement: a stress map, "
    "not a forecast of future results"
)
LOT_NOTE = (
    "integer lots floor each trade size to a multiple of lot_size: a trade "
    "under one lot is skipped and pays nothing; fees are not snapped to the "
    "tick grid"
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


def _empty_distribution() -> dict[str, None]:
    return {"p05": None, "p25": None, "p50": None, "p75": None, "p95": None}


def _empty_drawdown() -> dict[str, None]:
    return {"p50": None, "p95": None, "worst": None}


def _lot_block(lot: int) -> dict[str, Any]:
    """The integer-lot report before any run has been drawn."""
    return {
        "lot_size": lot,
        "active": False,
        "rounded_trades": 0,
        "skipped_trades": 0,
        "unscalable_trades": 0,
        "skipped_draw_pct": None,
        "mean_final_unrounded": None,
        "mean_final_rounded": None,
        "mean_final_delta": None,
        "final_net_rounded": _empty_distribution(),
        "drawdown_pct_rounded": _empty_drawdown(),
        "loss_probability_rounded": None,
        "ruin_probability_rounded": None,
        "note": LOT_NOTE,
    }


def build_monte_carlo(
    rows: list[dict[str, Any]],
    *,
    initial_capital: float | None = None,
    runs: int = DEFAULT_RUNS,
    horizon: int | None = None,
    seed: int = DEFAULT_SEED,
    ruin_pct: float = DEFAULT_RUIN_PCT,
    lot_size: int = DEFAULT_LOT_SIZE,
    block: int = DEFAULT_BLOCK,
) -> dict[str, Any]:
    """Bootstrap the closed results and return percentiles and ruin odds."""
    lot = _clamp(int(lot_size), 1, MAX_LOT_SIZE)
    chosen_block = _clamp(int(block), 1, MAX_BLOCK)
    results: list[float] = []
    rounded: list[float] = []
    skipped: list[bool] = []
    # (closed_ts, id, position in results): the block draw needs the closes in
    # the order they happened, whatever order the store returned them in.
    order: list[tuple[str, float, int]] = []
    rounded_trades = 0
    skipped_trades = 0
    unscalable = 0
    for row in rows:
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            continue
        results.append(pnl)
        stamp = row.get("closed_ts")
        ident = _finite(row.get("id"))
        order.append(
            (
                str(stamp) if stamp is not None else "",
                ident if ident is not None else 0.0,
                len(results) - 1,
            )
        )
        units = _finite(row.get("units"))
        if units is None or units <= 0:
            # No usable size on the row: the replay keeps the recorded result.
            unscalable += 1
            rounded.append(pnl)
            skipped.append(False)
            continue
        whole = int(units) // lot * lot
        if whole == int(units):
            rounded.append(pnl)
            skipped.append(False)
        elif whole == 0:
            skipped_trades += 1
            rounded.append(0.0)
            skipped.append(True)
        else:
            # PnL is linear in units for the same entry and exit: floor the
            # size to whole lots and scale the result by the same fraction.
            rounded_trades += 1
            rounded.append(pnl * (whole / units))
            skipped.append(False)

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
    lot_report = _lot_block(lot)
    lot_report["rounded_trades"] = rounded_trades
    lot_report["skipped_trades"] = skipped_trades
    lot_report["unscalable_trades"] = unscalable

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
        "final_net": _empty_distribution(),
        "drawdown_pct": _empty_drawdown(),
        "loss_probability": None,
        "ruin_probability": None,
        "note": NOTE,
        "method": "bootstrap" if chosen_block <= 1 else "stationary-block-bootstrap",
        "block": chosen_block,
        "lot_rounding": lot_report,
    }
    if sample == 0:
        return payload

    length = sample if horizon is None else int(horizon)
    length = _clamp(length, 1, MAX_HORIZON)
    payload["horizon"] = length

    chronological = [position for _, _, position in sorted(order)]
    rng = random.Random(chosen_seed)
    finals: list[float] = []
    drawdowns: list[float] = []
    finals_lot: list[float] = []
    drawdowns_lot: list[float] = []
    losses = 0
    ruined = 0
    losses_lot = 0
    ruined_lot = 0
    skipped_draws = 0
    ruin_level = capital * (1.0 - ruin_cut / 100.0) if capital is not None else None
    start = capital if capital is not None else 0.0
    restart = 1.0 / chosen_block

    for _ in range(total_runs):
        equity = start
        peak = equity
        worst_dd = 0.0
        hit_ruin = False
        equity_lot = start
        peak_lot = equity_lot
        worst_dd_lot = 0.0
        hit_ruin_lot = False
        cursor = -1
        for _ in range(length):
            if chosen_block <= 1:
                pick = rng.randrange(sample)
            else:
                # Stationary bootstrap: with probability 1/block a new run
                # starts at a random close, otherwise the run advances to the
                # next close in time (cyclic, so the last one wraps to the first).
                if cursor < 0 or rng.random() < restart:
                    cursor = rng.randrange(sample)
                else:
                    cursor = (cursor + 1) % sample
                pick = chronological[cursor]
            if skipped[pick]:
                skipped_draws += 1
            equity += results[pick]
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
            equity_lot += rounded[pick]
            if equity_lot > peak_lot:
                peak_lot = equity_lot
            if peak_lot > 0:
                dd_lot = (peak_lot - equity_lot) / peak_lot
                if dd_lot > worst_dd_lot:
                    worst_dd_lot = dd_lot
            if ruin_level is not None and equity_lot <= ruin_level:
                hit_ruin_lot = True
        final = equity - start
        final_lot = equity_lot - start
        finals.append(final)
        drawdowns.append(worst_dd * 100.0)
        finals_lot.append(final_lot)
        drawdowns_lot.append(worst_dd_lot * 100.0)
        if final < 0:
            losses += 1
        if final_lot < 0:
            losses_lot += 1
        if hit_ruin:
            ruined += 1
        if hit_ruin_lot:
            ruined_lot += 1

    finals_sorted = sorted(finals)
    drawdowns_sorted = sorted(drawdowns)
    finals_lot_sorted = sorted(finals_lot)
    drawdowns_lot_sorted = sorted(drawdowns_lot)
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

    mean_unrounded = sum(finals) / len(finals)
    mean_rounded = sum(finals_lot) / len(finals_lot)
    payload["lot_rounding"] = {
        **lot_report,
        "active": rounded_trades > 0 or skipped_trades > 0,
        "skipped_draw_pct": _round(skipped_draws / (total_runs * length) * 100.0, 2),
        "mean_final_unrounded": _round(mean_unrounded),
        "mean_final_rounded": _round(mean_rounded),
        "mean_final_delta": _round(mean_rounded - mean_unrounded),
        "final_net_rounded": {
            "p05": _round(_percentile(finals_lot_sorted, 0.05)),
            "p25": _round(_percentile(finals_lot_sorted, 0.25)),
            "p50": _round(_percentile(finals_lot_sorted, 0.50)),
            "p75": _round(_percentile(finals_lot_sorted, 0.75)),
            "p95": _round(_percentile(finals_lot_sorted, 0.95)),
        },
        "drawdown_pct_rounded": {
            "p50": _round(_percentile(drawdowns_lot_sorted, 0.50)),
            "p95": _round(_percentile(drawdowns_lot_sorted, 0.95)),
            "worst": _round(drawdowns_lot_sorted[-1] if drawdowns_lot_sorted else None),
        },
        "loss_probability_rounded": _round(losses_lot / total_runs, 4),
        "ruin_probability_rounded": (
            _round(ruined_lot / total_runs, 4) if ruin_level is not None else None
        ),
    }
    return payload
