"""Exit-reason breakdown: how each kind of close actually ends.

Pure functions over the rows the store returns, read in close order
(``closed_ts``, then ``id``) so the same history always gives the same answer
whatever order the rows arrive in. Nothing here estimates a future return.

Definitions, fixed before the data:

- The reason is the stored ``exit_reason`` trimmed and lowercased; an empty
  reason is grouped under ``"unlabelled"`` so the total stays honest.
- A close with no finite ``pnl_net`` is unmeasured: it is counted in the
  reason's ``unmeasured`` and never guessed into wins or losses.
- Each reason bucket carries ``trades`` (measured closes), ``wins``,
  ``losses``, ``win_rate`` (percent, ``null`` when there is no measured close),
  ``net_pnl``, ``gross_profit``, ``gross_loss``, ``profit_factor``
  (``gross_profit / gross_loss``, ``null`` when there is no loss and
  ``None``-free when there is no measured close), ``avg_pnl`` and
  ``avg_r`` (mean ``r_multiple`` of the measured closes that have a finite
  one, ``null`` otherwise).
- ``reasons`` is sorted by ``trades`` descending, then name ascending.
- ``best`` is the reason with the highest ``net_pnl``, ``worst`` the lowest,
  both ``null`` when nothing is measured. ``overall`` repeats the same
  bucket shape for the whole history in ``all``.
"""
from __future__ import annotations

import math
from typing import Any

MIN_EXIT_SAMPLE = 10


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


def _reason_of(row: dict[str, Any]) -> str:
    reason = str(row.get("exit_reason") or "").strip().lower()
    return reason or "unlabelled"


def _bucket(pairs: list[tuple[dict[str, Any], float]], unmeasured: int) -> dict[str, Any]:
    wins = [pnl for _row, pnl in pairs if pnl > 0]
    losses = [-pnl for _row, pnl in pairs if pnl < 0]
    gross_profit = sum(wins)
    gross_loss = sum(losses)
    net = sum(pnl for _row, pnl in pairs) if pairs else None
    measured = len(pairs)
    win_rate = (len(wins) / measured * 100.0) if measured else None
    profit_factor = None
    if measured:
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else None
    rs = []
    for row, _pnl in pairs:
        value = _finite(row.get("r_multiple"))
        if value is not None:
            rs.append(value)
    return {
        "trades": measured,
        "unmeasured": unmeasured,
        "wins": len(wins),
        "losses": len(losses),
        "win_rate": _round(win_rate, 1),
        "gross_profit": _round(gross_profit),
        "gross_loss": _round(gross_loss),
        "net_pnl": _round(net),
        "profit_factor": _round(profit_factor),
        "avg_pnl": _round(net / measured) if measured else None,
        "avg_r": _round(sum(rs) / len(rs), 3) if rs else None,
    }


def build_exit_summary(rows: list[Any]) -> dict[str, Any]:
    """Break the closed history down by exit reason."""
    source = rows if isinstance(rows, list) else []
    ordered = _ordered(source)
    groups: dict[str, list[tuple[dict[str, Any], float]]] = {}
    unmeasured: dict[str, int] = {}
    all_pairs: list[tuple[dict[str, Any], float]] = []
    total_unmeasured = 0

    junk = sum(1 for row in source if not isinstance(row, dict))
    total_unmeasured += junk

    for row in ordered:
        reason = _reason_of(row)
        groups.setdefault(reason, [])
        unmeasured.setdefault(reason, 0)
        pnl = _finite(row.get("pnl_net"))
        if pnl is None:
            unmeasured[reason] += 1
            total_unmeasured += 1
            continue
        groups[reason].append((row, pnl))
        all_pairs.append((row, pnl))

    reasons = []
    for reason, pairs in groups.items():
        bucket = _bucket(pairs, unmeasured.get(reason, 0))
        bucket["reason"] = reason
        reasons.append(bucket)
    reasons.sort(key=lambda item: (-item["trades"], item["reason"]))

    measured = [item for item in reasons if item["trades"] > 0]
    best = None
    worst = None
    if measured:
        best = sorted(measured, key=lambda item: (-(item["net_pnl"] or 0.0), item["reason"]))[0]
        worst = sorted(measured, key=lambda item: ((item["net_pnl"] or 0.0), item["reason"]))[0]

    overall = _bucket(all_pairs, total_unmeasured)
    overall["reason"] = "all"
    return {
        "trades": len(all_pairs) + total_unmeasured,
        "measured": len(all_pairs),
        "unmeasured": total_unmeasured,
        "reasons": reasons,
        "best": best["reason"] if best else None,
        "worst": worst["reason"] if worst else None,
        "all": overall,
        "ready": len(all_pairs) >= MIN_EXIT_SAMPLE,
    }
