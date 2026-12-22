"""Risk sizing lab: Kelly fraction and risk of ruin over the closed book.

Pure functions over the rows the store returns. Each closed trade is replayed
as its R multiple: a win pays ``r_multiple`` times the money risked and a loss
costs the money risked. With a fixed fraction ``f`` of the capital risked on
every trade, the capital multiplies by ``1 + f * r`` on each close.

Definitions, fixed before the data:

- The sample is the closed trades with a usable ``r_multiple``. A close with
  no finite R, or with R equal to zero while its net PnL is not zero (no risk
  distance was recorded), is skipped and counted as unmeasured.
- ``win_rate`` is the share of measured closes with R above zero and
  ``loss_rate`` the share below zero; flat closes count in neither.
- ``payoff`` is the average winning R divided by the average losing R (both
  positive numbers). ``expectancy_r`` is the plain mean R of the sample.
- The Kelly fraction is ``f* = p - (1 - p) / b`` with ``p`` the win rate and
  ``b`` the payoff, as a percent of the capital risked per trade. With no edge
  the answer is zero. With no losing trade in the sample there is no finite
  answer and it stays null.
- Risk of ruin: for each risk level the R multiples are drawn with replacement
  (same seed, same answer) and compounded trade by trade. Ruin means the
  equity fell to or below ``1 - ruin_pct / 100`` of the starting capital at
  any point in the run; the run stops there.

This is a stress map, not a forecast: it treats the closed sample as if it
were the future and it adds no lookahead.
"""

from __future__ import annotations

import math
import random
from typing import Any

MIN_RISK_SAMPLE = 10
DEFAULT_RUNS = 500
MAX_RUNS = 5000
DEFAULT_HORIZON = 100
MAX_HORIZON = 1000
DEFAULT_RUIN_PCT = 20.0
DEFAULT_SEED = 1
MAX_SEED = 2**31 - 1
RISK_LEVELS = (0.25, 0.5, 1.0, 2.0, 5.0)
MAX_RISK_PCT = 100.0

NOTE = (
    "resamples the closed book as R multiples with a fixed fraction of the "
    "capital risked per trade: a stress map, not a forecast"
)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return number


def _round(value: float | None, places: int = 4) -> float | None:
    if value is None or math.isnan(value) or math.isinf(value):
        return None
    return round(value, places)


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def _id_key(row: dict[str, Any]) -> int:
    try:
        return int(row.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def _ordered(rows: list[Any]) -> list[dict[str, Any]]:
    dict_rows = [row for row in rows if isinstance(row, dict)]
    return sorted(dict_rows, key=lambda row: (str(row.get("closed_ts") or ""), _id_key(row)))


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


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _r_values(rows: list[Any]) -> tuple[list[float], int]:
    """Measured R multiples in close order and the count of skipped rows."""
    measured: list[float] = []
    unmeasured = 0
    source = rows if isinstance(rows, list) else []
    for row in source:
        if not isinstance(row, dict):
            unmeasured += 1
    for row in _ordered(source):
        r_multiple = _finite(row.get("r_multiple"))
        pnl_net = _finite(row.get("pnl_net"))
        if r_multiple is None:
            unmeasured += 1
            continue
        if r_multiple == 0.0 and pnl_net is not None and abs(pnl_net) > 1e-9:
            unmeasured += 1
            continue
        measured.append(r_multiple)
    return measured, unmeasured


def _simulate_level(
    r_values: list[float],
    risk_pct: float,
    *,
    runs: int,
    horizon: int,
    ruin_pct: float,
    expectancy_r: float,
    rng: random.Random,
) -> dict[str, Any]:
    fraction = risk_pct / 100.0
    floor = 1.0 - ruin_pct / 100.0
    size = len(r_values)
    finals: list[float] = []
    drawdowns: list[float] = []
    ruined = 0
    lost = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        max_drawdown = 0.0
        hit = False
        for _ in range(horizon):
            r_multiple = r_values[rng.randrange(size)]
            equity *= 1.0 + fraction * r_multiple
            if equity <= 0.0:
                equity = 0.0
                hit = True
                break
            if equity > peak:
                peak = equity
            drawdown = (peak - equity) / peak
            if drawdown > max_drawdown:
                max_drawdown = drawdown
            if equity <= floor:
                hit = True
                break
        if hit:
            ruined += 1
        if equity < 1.0:
            lost += 1
        finals.append(equity)
        drawdowns.append(max_drawdown)
    finals.sort()
    drawdowns.sort()
    return {
        "risk_pct": risk_pct,
        "ruin_probability": _round(ruined / runs, 4),
        "loss_probability": _round(lost / runs, 4),
        "median_final_multiple": _round(_percentile(finals, 0.5), 3),
        "p05_final_multiple": _round(_percentile(finals, 0.05), 3),
        "p95_final_multiple": _round(_percentile(finals, 0.95), 3),
        "median_max_drawdown_pct": _round(
            (_percentile(drawdowns, 0.5) or 0.0) * 100.0, 1
        )
        if drawdowns
        else None,
        "p95_max_drawdown_pct": _round(
            (_percentile(drawdowns, 0.95) or 0.0) * 100.0, 1
        )
        if drawdowns
        else None,
        "expected_growth_pct": _round(fraction * expectancy_r * 100.0, 3),
    }


def build_risk_sizing(
    rows: list[Any],
    *,
    initial_capital: float | None = None,
    current_risk_pct: float | None = None,
    runs: int = DEFAULT_RUNS,
    horizon: int = DEFAULT_HORIZON,
    ruin_pct: float = DEFAULT_RUIN_PCT,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Kelly fraction and risk of ruin for a grid of risk-per-trade levels."""
    source = rows if isinstance(rows, list) else []
    r_values, unmeasured = _r_values(source)
    measured = len(r_values)
    wins = [value for value in r_values if value > 0]
    losses = [value for value in r_values if value < 0]
    win_rate = len(wins) / measured if measured else None
    loss_rate = len(losses) / measured if measured else None
    avg_win_r = _mean(wins)
    avg_loss_r = _mean([abs(value) for value in losses])
    payoff = (
        avg_win_r / avg_loss_r
        if avg_win_r is not None and avg_loss_r not in (None, 0.0)
        else None
    )
    expectancy_r = _mean(r_values)

    kelly_pct: float | None
    if measured == 0:
        kelly_pct = None
    elif not wins:
        kelly_pct = 0.0
    elif not losses or payoff is None:
        kelly_pct = None
    else:
        edge = (win_rate or 0.0) * payoff - (loss_rate or 0.0)
        kelly_pct = max(0.0, edge / payoff) * 100.0

    safe_runs = _clamp(
        int(runs) if isinstance(runs, int) and not isinstance(runs, bool) else DEFAULT_RUNS,
        1,
        MAX_RUNS,
    )
    safe_horizon = _clamp(
        int(horizon)
        if isinstance(horizon, int) and not isinstance(horizon, bool)
        else DEFAULT_HORIZON,
        1,
        MAX_HORIZON,
    )
    safe_seed = _clamp(
        int(seed) if isinstance(seed, int) and not isinstance(seed, bool) else DEFAULT_SEED,
        0,
        MAX_SEED,
    )
    safe_ruin = _finite(ruin_pct)
    if safe_ruin is None or safe_ruin <= 0.0 or safe_ruin > 100.0:
        safe_ruin = DEFAULT_RUIN_PCT

    capital = _finite(initial_capital)
    if capital is not None and capital <= 0.0:
        capital = None
    current = _finite(current_risk_pct)
    if current is not None and (current <= 0.0 or current > MAX_RISK_PCT):
        current = None

    levels: list[dict[str, Any]] = []
    if measured > 0 and expectancy_r is not None:
        rng = random.Random(safe_seed)
        for risk_pct in RISK_LEVELS:
            levels.append(
                _simulate_level(
                    r_values,
                    risk_pct,
                    runs=safe_runs,
                    horizon=safe_horizon,
                    ruin_pct=safe_ruin,
                    expectancy_r=expectancy_r,
                    rng=rng,
                )
            )

    return {
        "trades": len(source),
        "measured": measured,
        "unmeasured": unmeasured,
        "wins": len(wins),
        "losses": len(losses),
        "flats": measured - len(wins) - len(losses),
        "initial_capital": _round(capital, 2),
        "current_risk_pct": _round(current, 3),
        "win_rate": _round(win_rate, 4),
        "loss_rate": _round(loss_rate, 4),
        "avg_win_r": _round(avg_win_r, 3),
        "avg_loss_r": _round(avg_loss_r, 3),
        "payoff": _round(payoff, 3),
        "expectancy_r": _round(expectancy_r, 4),
        "kelly_pct": _round(kelly_pct, 2),
        "half_kelly_pct": _round(kelly_pct / 2.0, 2) if kelly_pct is not None else None,
        "quarter_kelly_pct": _round(kelly_pct / 4.0, 2) if kelly_pct is not None else None,
        "levels": levels,
        "runs": safe_runs,
        "horizon": safe_horizon,
        "ruin_pct": safe_ruin,
        "seed": safe_seed,
        "ready": measured >= MIN_RISK_SAMPLE,
        "small_sample": measured < MIN_RISK_SAMPLE,
        "method": "bootstrap-fixed-fraction",
        "note": NOTE,
    }
