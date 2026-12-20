"""Brain chart series: equity, drawdown and risk from real engine data.

Pure helpers over plain rows so the Brain charts are tested without a store:

* ``brain_series`` builds the three series the Brain panel draws:
  ``equity`` (closed equity curve plus the latest live mark when it is newer),
  ``drawdown`` (percent below the running peak, starting from the initial
  capital) and ``risk`` (the risk per trade after every Auto change, ending
  at the risk in force now). Nothing here invents a number: rows that are not
  finite are skipped, and an empty book gives empty series.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def _stamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


def _rows(rows: Any, limit: int) -> list[dict[str, Any]]:
    clean = [row for row in rows if isinstance(row, dict)] if isinstance(rows, (list, tuple)) else []
    return clean[-limit:] if limit > 0 else clean


def brain_series(
    curve: Any,
    marks: Any = None,
    changes: Any = None,
    risk_now: Any = None,
    initial: float = 0.0,
    limit: int = 120,
) -> dict[str, Any]:
    """Equity, drawdown and risk series for the Brain charts."""
    limit = max(1, int(limit or 120))
    start = _finite(initial) or 0.0
    points: list[tuple[str, float]] = []
    for row in _rows(curve, 1000):
        value = _finite(row.get("equity"))
        stamp = _stamp(row.get("ts"))
        if value is None or stamp is None:
            continue
        points.append((stamp.isoformat(), value))
    # Live marks follow the last closed point only when they are newer than it.
    last_closed = points[-1][0] if points else ""
    for row in _rows(marks, 1000):
        value = _finite(row.get("equity"))
        stamp = _stamp(row.get("ts"))
        if value is None or stamp is None:
            continue
        text = stamp.isoformat()
        if text > last_closed:
            points.append((text, value))
    points.sort(key=lambda item: item[0])
    points = points[-limit:]

    equity: list[list[Any]] = []
    drawdown: list[list[Any]] = []
    peak = start if start > 0 else (points[0][1] if points else 0.0)
    for stamp, value in points:
        peak = max(peak, value)
        pct = round((peak - value) / peak * 100.0, 3) if peak > 0 else 0.0
        equity.append([stamp, round(value, 4)])
        drawdown.append([stamp, pct])

    risk: list[list[Any]] = []
    for entry in _rows(changes, 1000):
        if not isinstance(entry, dict):
            continue
        after = entry.get("after") if isinstance(entry.get("after"), dict) else {}
        value = _finite(after.get("risk_per_trade_pct"))
        stamp = str(entry.get("ts") or "")
        if value is None or not stamp:
            continue
        risk.append([stamp, value])
    risk.sort(key=lambda item: item[0])
    if isinstance(risk_now, dict):
        now_value = _finite(risk_now.get("risk_per_trade_pct"))
        if now_value is not None:
            stamp = str(risk_now.get("ts") or datetime.now().astimezone().isoformat(timespec="seconds"))
            risk.append([stamp, now_value])
    risk = risk[-limit:]

    return {
        "equity": equity,
        "drawdown": drawdown,
        "risk": risk,
        "equity_now": equity[-1][1] if equity else None,
        "drawdown_now_pct": drawdown[-1][1] if drawdown else 0.0,
        "peak": round(peak, 4) if peak > 0 else None,
        "points": len(equity),
    }
