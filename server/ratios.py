"""Risk-adjusted ratios over the closed paper history.

Pure functions over the rows the store returns, read in close order
(`closed_ts`, then `id`) so the same history always gives the same answer
whatever order the rows arrive in.

Definitions, fixed before the data:

- The return series is the per-close net PnL as a fraction of the initial
  capital: ``pnl_net / initial_capital``. A close with no finite ``pnl_net``
  is unmeasured and skipped (counted, never invented).
- ``mean`` and ``std`` are the plain mean and the sample standard deviation
  (n - 1, like a spreadsheet) of the return series. ``downside`` is the square
  root of the mean of the squared negative returns only (MAR = 0).
- ``sharpe`` = mean / std; ``sortino`` = mean / downside; ``calmar`` = annualised
  return / max drawdown, where the annualised return is the compounded curve
  scaled by 252 trading days over the number of closes. Each ratio is ``null``
  when its denominator is zero or the sample is too small.
- ``max_drawdown_pct`` is the deepest peak-to-trough fall of the compounded
  curve started at ``initial_capital``, in percent (0..100).
- ``profit_factor`` is gross profit / gross loss (``null`` when there is no
  loss), ``expectancy`` is the mean net PnL per measured close.
- ``ready`` is false until ``MIN_RATIO_SAMPLE`` measured closes, so the card
  can say "small sample" instead of showing a confident number.
"""

from __future__ import annotations

import math
from typing import Any

MIN_RATIO_SAMPLE = 10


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


def _id_key(row: dict[str, Any]) -> int:
    try:
        return int(row.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def _ordered(rows: list[Any]) -> list[dict[str, Any]]:
    dict_rows = [row for row in rows if isinstance(row, dict)]
    return sorted(dict_rows, key=lambda row: (str(row.get("closed_ts") or ""), _id_key(row)))


def build_ratio_summary(rows: list[dict[str, Any]], initial_capital: float | None = None) -> dict[str, Any]:
    """Sortino, Calmar, Sharpe and friends over the closed paper history."""
    capital = _finite(initial_capital)
    if capital is None or capital <= 0:
        capital = 10000.0

    measured: list[float] = []
    unmeasured = 0
    gross_profit = 0.0
    gross_loss = 0.0
    wins = 0
    losses = 0
    source = rows if isinstance(rows, list) else []
    for row in source:
        if not isinstance(row, dict):
            unmeasured += 1
    for row in _ordered(source):
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            unmeasured += 1
            continue
        measured.append(pnl)
        if pnl > 0:
            wins += 1
            gross_profit += pnl
        elif pnl < 0:
            losses += 1
            gross_loss += -pnl

    n = len(measured)
    returns = [pnl / capital for pnl in measured]
    mean = sum(returns) / n if n else None
    if n >= 2:
        variance = sum((r - mean) ** 2 for r in returns) / (n - 1)
        std = math.sqrt(variance)
    else:
        std = None
    downside_sq = [r * r for r in returns if r < 0]
    downside = math.sqrt(sum(downside_sq) / len(downside_sq)) if downside_sq else (0.0 if n else None)

    sharpe = mean / std if mean is not None and std not in (None, 0.0) else None
    sortino = mean / downside if mean is not None and downside not in (None, 0.0) else None

    # Compounded curve from the initial capital, one point per measured close.
    equity = capital
    peak = capital
    max_dd = 0.0
    for pnl in measured:
        equity += pnl
        if equity > peak:
            peak = equity
        if peak > 0:
            drawdown = (peak - equity) / peak * 100.0
            if drawdown > max_dd:
                max_dd = drawdown

    calmar = None
    if n > 0 and max_dd > 0:
        total_return = (equity - capital) / capital
        years = n / 252.0
        if years > 0 and total_return > -1:
            annualised = (1.0 + total_return) ** (1.0 / years) - 1.0
            calmar = annualised / (max_dd / 100.0)

    profit_factor = gross_profit / gross_loss if gross_loss > 0 else None
    expectancy = sum(measured) / n if n else None

    return {
        "trades": n + unmeasured,
        "measured": n,
        "unmeasured": unmeasured,
        "wins": wins,
        "losses": losses,
        "initial_capital": _round(capital, 2),
        "mean_return_pct": _round(mean * 100.0 if mean is not None else None, 4),
        "std_return_pct": _round(std * 100.0 if std is not None else None, 4),
        "downside_pct": _round(downside * 100.0 if downside is not None else None, 4),
        "sharpe": _round(sharpe, 3),
        "sortino": _round(sortino, 3),
        "calmar": _round(calmar, 3),
        "max_drawdown_pct": _round(max_dd, 3),
        "profit_factor": _round(profit_factor, 3),
        "expectancy": _round(expectancy, 4),
        "ready": n >= MIN_RATIO_SAMPLE,
    }
