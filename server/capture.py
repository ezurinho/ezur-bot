"""Share of the gross profit taken by the few best closes.

Pure functions over the rows the store returns, read in close order
(``closed_ts``, then ``id``) so the same history always gives the same answer.

Definitions, fixed before the data:

- ``gross_profit`` is the sum of every positive net PnL; ``gross_loss`` is the
  absolute sum of every negative net PnL. A close with no finite ``pnl_net`` is
  unmeasured and skipped (counted, never guessed).
- ``top`` holds the one, three and five best winning closes under the keys
  ``"1"``, ``"3"`` and ``"5"``. Each entry: ``sum`` (the sum of those closes),
  ``count`` (how many winners exist up to that number), ``share_pct`` that sum
  as a percent of ``gross_profit`` (``null`` when there is no gross profit) and
  ``without_pnl`` the net result of the history once those closes are removed
  (``null`` when nothing is measured).
- Each win in ``rows`` is one close, best first, with its ``pnl_net``, the
  ``share_pct`` of gross profit it holds, the ``cumulative_pct`` up to that
  row, the UTC ``date`` of the close and ``exit_reason`` when stored. At most
  ``limit`` rows come out; ``rows_total`` is how many winning closes exist.
"""

from __future__ import annotations

import math
from typing import Any

TOP_SIZES = (1, 3, 5)
MIN_CAPTURE_SAMPLE = 10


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


def _round(value: float | None, places: int = 2) -> float | None:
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
    return sorted(
        dict_rows, key=lambda row: (str(row.get("closed_ts") or ""), _id_key(row))
    )


def build_capture_summary(rows: list[Any], limit: int = 100) -> dict[str, Any]:
    """How much of the gross profit sits in the best closes, and what is left without them."""
    source = rows if isinstance(rows, list) else []
    cap = max(
        1,
        min(
            1000,
            int(limit)
            if isinstance(limit, int) and not isinstance(limit, bool)
            else 100,
        ),
    )

    measured: list[tuple[dict[str, Any], float]] = []
    unmeasured = 0
    for row in source:
        if not isinstance(row, dict):
            unmeasured += 1
    for row in _ordered(source):
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            unmeasured += 1
            continue
        measured.append((row, pnl))

    winners = [(row, pnl) for row, pnl in measured if pnl > 0]
    winners.sort(
        key=lambda pair: (
            -pair[1],
            str(pair[0].get("closed_ts") or ""),
            _id_key(pair[0]),
        )
    )
    gross_profit = sum(pnl for _row, pnl in winners)
    gross_loss = sum(-pnl for _row, pnl in measured if pnl < 0)
    net = sum(pnl for _row, pnl in measured) if measured else None

    top: dict[str, Any] = {}
    for size in TOP_SIZES:
        picked = winners[:size]
        total = sum(pnl for _row, pnl in picked)
        top[str(size)] = {
            "sum": _round(total),
            "count": len(picked),
            "share_pct": _round(total / gross_profit * 100.0)
            if gross_profit > 0
            else None,
            "without_pnl": _round(net - total) if net is not None else None,
        }

    listed: list[dict[str, Any]] = []
    running = 0.0
    for index, (row, pnl) in enumerate(winners[:cap]):
        running += pnl
        listed.append(
            {
                "rank": index + 1,
                "id": _id_key(row),
                "pnl_net": _round(pnl),
                "date": str(row.get("closed_ts") or "")[:10] or None,
                "exit_reason": str(row.get("exit_reason") or "") or None,
                "share_pct": _round(pnl / gross_profit * 100.0)
                if gross_profit > 0
                else None,
                "cumulative_pct": _round(running / gross_profit * 100.0)
                if gross_profit > 0
                else None,
            }
        )

    return {
        "trades": len(measured) + unmeasured,
        "measured": len(measured),
        "unmeasured": unmeasured,
        "wins": len(winners),
        "losses": sum(1 for _row, pnl in measured if pnl < 0),
        "gross_profit": _round(gross_profit),
        "gross_loss": _round(gross_loss),
        "net_pnl": _round(net),
        "top": top,
        "rows": listed,
        "rows_total": len(winners),
        "ready": len(measured) >= MIN_CAPTURE_SAMPLE,
    }
