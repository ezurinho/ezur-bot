"""Read-only helpers for the walk-forward grid lab.

The lab answers three questions about a walk-forward table without inventing a
single number:

* Which parameter keys can be gridded on a strategy, and inside what bounds?
  That comes straight from the installed strategy schema.
* Which value ranges did the last grid run over?  A grid crosses parameter
  axes, so each axis reports the distinct values that actually ran.
* When several combinations were tested, how much of the leading set's mean
  result could just be the best of many tries?  The deflated mean subtracts
  one standard error of the leading set's window results, scaled by the
  multiple-testing z-score for the number of sets that ran.

Nothing here places an order, records an experiment or reads the holdout.
"""

from __future__ import annotations

import math
from typing import Any, Sequence

# Two-sided 95% normal quantile (z = 1.96) used on a per-window series.
Z_TWO_SIDED_95 = 1.959963984540054

# The smallest sample we allow to claim a standard error at all.  Two windows
# give a spread; one window gives nothing, so the penalty is zero and the
# payload says so.
MIN_WINDOWS_FOR_SPREAD = 2


def grid_keys(strategy_id: str) -> list[dict[str, Any]]:
    """Parameter keys of an installed strategy that a grid can vary.

    Boolean switches and non-numeric schemas are left out: a grid value is a
    number, and the walk-forward grid parser reads numbers, not switches.
    """
    from .strategy.registry import strategy_schema

    try:
        schema = strategy_schema(strategy_id)
    except KeyError:
        raise ValueError(f"unknown strategy {strategy_id!r}") from None
    properties = (schema.get("params_schema") or {}).get("properties") or {}
    keys: list[dict[str, Any]] = []
    for name in sorted(properties):
        spec = properties[name]
        if not isinstance(spec, dict):
            continue
        kind = spec.get("type")
        if kind not in ("integer", "number"):
            continue
        entry: dict[str, Any] = {
            "key": name,
            "type": kind,
            "default": spec.get("default"),
            "minimum": spec.get("minimum"),
            "maximum": spec.get("maximum"),
        }
        exclusive = spec.get("exclusiveMinimum")
        if exclusive is not None:
            entry["exclusive_minimum"] = exclusive
        if isinstance(spec.get("description"), str):
            entry["description"] = spec["description"]
        keys.append(entry)
    return keys


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def normal_cdf(value: float) -> float:
    """Standard normal distribution function."""
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def grid_axes(grid: dict[str, Sequence[Any]]) -> list[dict[str, Any]]:
    """Distinct values per grid axis, ascending when numeric."""
    axes: list[dict[str, Any]] = []
    for key in sorted(grid or {}):
        raw = list(grid[key])
        numbers = [_finite_number(item) for item in raw]
        if raw and all(number is not None for number in numbers):
            values: list[Any] = sorted(
                {int(n) if float(n).is_integer() else float(n) for n in numbers if n is not None}
            )
        else:
            values = sorted({str(item) for item in raw})
        axes.append({"key": key, "values": values, "count": len(values)})
    return axes


def grid_trials(report: dict[str, Any]) -> int:
    """How many combinations the report actually evaluated."""
    combinations = report.get("combinations") or []
    return len(combinations) if isinstance(combinations, list) else 0


def _params_key(params: dict[str, Any]) -> str:
    return repr(sorted((str(key), repr(value)) for key, value in params.items()))


def _leading_combination(report: dict[str, Any]) -> dict[str, Any] | None:
    combinations = report.get("combinations") or []
    ranking = report.get("ranking") or []
    if not combinations:
        return None
    by_key = {
        _params_key(item.get("params") or {}): item
        for item in combinations
        if isinstance(item, dict)
    }
    for params in ranking:
        found = by_key.get(_params_key(params or {}))
        if found is not None:
            return found
    return combinations[0] if isinstance(combinations[0], dict) else None


def grid_overview(report: dict[str, Any]) -> dict[str, Any]:
    """The grid the report ran over, its axes and its trial count."""
    request = report.get("request") or {}
    parsed = request.get("grid") or {}
    axes = grid_axes(parsed if isinstance(parsed, dict) else {})
    trials = grid_trials(report)
    if not axes:
        summary = "single default set"
    else:
        parts = [f"{axis['key']} ×{axis['count']}" for axis in axes]
        summary = f"{trials} {'set' if trials == 1 else 'sets'} over {' · '.join(parts)}"
    return {"axes": axes, "trials": trials, "summary": summary}


def _expected_max_normal(trials: int) -> float:
    """Expected maximum of ``trials`` independent standard normal draws.

    Closed form ``int_0^inf (1 - Phi(x)^T) dx`` with a fixed 64-step Simpson
    rule: monotone in T and bounded, so a long tail never turns into an
    infinite penalty.
    """
    if trials < 2:
        return 0.0
    upper = 6.0
    steps = 64
    width = upper / steps
    total = 0.0
    for index in range(steps + 1):
        x = index * width
        weight = 1 if index in (0, steps) else (4 if index % 2 else 2)
        total += weight * (1.0 - normal_cdf(x) ** trials)
    return max(0.0, total * width / 3.0)


def deflated_leader(report: dict[str, Any]) -> dict[str, Any] | None:
    """Leading set's mean R with a multiple-testing penalty.

    The first part is the leading set's own error: the standard error of its
    per-window expectancy times the two-sided 95% quantile.  The second part
    is the best-of-T drift: ``sigma_windows * E[max of T normals]``, how much
    the leader of T sets gains from selection alone.  The deflated mean is
    ``mean - max(z * SE, sigma * z_T)``, the conservative Bonferroni-style
    worst case rather than a promise.

    With fewer than two windows the spread is unknown, the penalty is zero and
    ``spread_known`` is false so the caller does not present a bare mean as a
    corrected one.
    """
    leader = _leading_combination(report)
    if leader is None:
        return None
    mean = _finite_number(leader.get("mean_expectancy_r"))
    if mean is None:
        return None
    trials = grid_trials(report)
    runs = leader.get("runs") or []
    window_values = [
        value
        for value in (_finite_number(run.get("expectancy_r")) for run in runs if isinstance(run, dict))
        if value is not None
    ]
    windows = len(window_values)
    spread_known = windows >= MIN_WINDOWS_FOR_SPREAD
    if spread_known:
        window_mean = sum(window_values) / windows
        variance = sum((value - window_mean) ** 2 for value in window_values) / (windows - 1)
        sigma = math.sqrt(variance)
        standard_error = sigma / math.sqrt(windows)
        penalty = max(Z_TWO_SIDED_95 * standard_error, sigma * _expected_max_normal(trials))
    else:
        sigma = 0.0
        standard_error = 0.0
        penalty = 0.0
    return {
        "mean_r": round(mean, 4),
        "trials": trials,
        "windows": windows,
        "spread_r": round(sigma, 4),
        "penalty_r": round(penalty, 4),
        "deflated_r": round(mean - penalty, 4),
        "spread_known": spread_known,
    }
