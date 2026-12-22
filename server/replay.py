"""Trade replay: the candles of one closed trade, bar by bar.

Pure functions over one trade row and the candles the engine kept (or the
shared public candle cache). The replay window is the candles with
``opened_ts <= t <= closed_ts`` plus up to ``padding`` candles before the open
and after the close when they exist.

Definitions, fixed before the data:

- A trade is covered only when the candles reach both ends of its window and
  both timestamps fall on candle timestamps, the same rule as the trade
  excursions. Trades outside the candles, on a finer timeframe than the
  candles or on another symbol are answered with ``available: false`` and a
  reason, never guessed.
- ``risk_distance`` is the price distance from the entry to the initial stop,
  derived the same way as the excursions: from the trade's own R multiple and
  gross P&L when possible, else from ``stop_price``. Without it the R fields
  stay null.
- Each bar carries the close move in R (``r_close``), the best move in R
  inside the candle (``r_high``) and the worst move in R inside the candle
  (``r_low``, zero or negative). The high and low of one candle do not say
  which came first, so the replay never claims an order inside a candle.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from typing import Any

from .models import Bar

DEFAULT_PADDING = 3
MAX_PADDING = 20

NOTE = (
    "The replay uses the candles while the trade was open plus up to "
    f"{MAX_PADDING} candles on each side. The order inside one candle is unknown."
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


def _round(value: float | None, places: int = 3) -> float | None:
    if value is None or math.isnan(value) or math.isinf(value):
        return None
    return round(value, places)


def _utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _parse_ts(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return _utc(value)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
        return _utc(parsed)
    return None


def _id_key(row: dict[str, Any]) -> int:
    try:
        return int(row.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def _as_dict(row: Any) -> dict[str, Any] | None:
    if isinstance(row, dict):
        return row
    if hasattr(row, "model_dump"):
        try:
            dumped = row.model_dump()
        except Exception:  # noqa: BLE001 - a broken row is not fatal
            return None
        return dumped if isinstance(dumped, dict) else None
    return None


def _normalize_bars(bars: Any) -> list[Bar]:
    out: list[Bar] = []
    if not isinstance(bars, (list, tuple)):
        return out
    for item in bars:
        try:
            if isinstance(item, Bar):
                bar = item
            elif isinstance(item, dict):
                bar = Bar.model_validate(item)
            elif hasattr(item, "model_dump"):
                bar = Bar.model_validate(item.model_dump())
            else:
                continue
        except Exception:  # noqa: BLE001 - a broken candle is skipped
            continue
        out.append(bar.model_copy(update={"t": _utc(bar.t)}))
    out.sort(key=lambda bar: bar.t)
    return out


def _risk_distance(
    trade: dict[str, Any],
    side: str,
    entry: float,
    exit_price: float | None,
) -> float | None:
    """Price distance from the entry to the initial stop, when it can be known."""
    r_multiple = _finite(trade.get("r_multiple"))
    pnl_net = _finite(trade.get("pnl_net"))
    pnl_gross = _finite(trade.get("pnl_gross"))
    if (
        r_multiple is not None
        and abs(r_multiple) > 1e-12
        and pnl_net is not None
        and pnl_gross is not None
        and exit_price is not None
    ):
        move = (exit_price - entry) if side == "long" else (entry - exit_price)
        if abs(move) > 1e-12:
            value_per_price = pnl_gross / move
            risk_total = pnl_net / r_multiple
            if value_per_price > 0 and risk_total > 0:
                distance = risk_total / value_per_price
                if math.isfinite(distance) and distance > 0:
                    return distance
    stop = _finite(trade.get("stop_price"))
    if stop is not None:
        distance = abs(entry - stop)
        if distance > 0:
            return distance
    return None


def _trade_summary(trade: dict[str, Any]) -> dict[str, Any]:
    units = _finite(trade.get("units"))
    return {
        "id": _id_key(trade) or None,
        "symbol": str(trade.get("symbol") or ""),
        "side": str(trade.get("side") or "").strip().lower(),
        "units": int(units) if units is not None else None,
        "entry_price": _finite(trade.get("entry_price")),
        "exit_price": _finite(trade.get("exit_price")),
        "stop_price": _finite(trade.get("stop_price")),
        "target_price": _finite(trade.get("target_price")),
        "opened_ts": str(trade.get("opened_ts") or "") or None,
        "closed_ts": str(trade.get("closed_ts") or "") or None,
        "pnl_net": _finite(trade.get("pnl_net")),
        "r_multiple": _finite(trade.get("r_multiple")),
        "exit_reason": str(trade.get("exit_reason") or "").strip().lower(),
    }


def _empty(
    summary: dict[str, Any],
    reason: str,
    *,
    padding: int,
    risk_distance: float | None = None,
) -> dict[str, Any]:
    return {
        "available": False,
        "reason": reason,
        "trade": summary,
        "bars": [],
        "open_index": None,
        "close_index": None,
        "padding": padding,
        "risk_distance": _round(risk_distance, 6),
        "realized_r": _round(summary.get("r_multiple")),
        "best_r": None,
        "worst_r": None,
        "bars_total": 0,
        "trade_bars": 0,
        "note": NOTE,
    }


def build_trade_replay(
    trade: Any,
    bars: Any,
    *,
    padding: int = DEFAULT_PADDING,
    symbol: str | None = None,
) -> dict[str, Any]:
    """Candles around one closed trade with the move in R at each bar."""
    pad = max(
        0,
        min(
            MAX_PADDING,
            int(padding)
            if isinstance(padding, int) and not isinstance(padding, bool)
            else DEFAULT_PADDING,
        ),
    )
    data = _as_dict(trade)
    if data is None:
        return _empty(_trade_summary({}), "invalid trade", padding=pad)
    summary = _trade_summary(data)
    side = summary["side"]
    opened = _parse_ts(data.get("opened_ts"))
    closed = _parse_ts(data.get("closed_ts"))
    entry = summary["entry_price"]
    exit_price = summary["exit_price"]
    if (
        side not in ("long", "short")
        or opened is None
        or closed is None
        or entry is None
        or entry <= 0
        or opened > closed
    ):
        return _empty(summary, "invalid trade", padding=pad)

    risk = _risk_distance(data, side, entry, exit_price)
    candles = _normalize_bars(bars)
    if not candles:
        return _empty(summary, "no candles available", padding=pad, risk_distance=risk)
    trade_symbol = str(summary.get("symbol") or "").upper()
    bar_symbol = str(symbol or "").upper()
    if trade_symbol and bar_symbol and trade_symbol != bar_symbol:
        return _empty(
            summary, "candles are for another symbol", padding=pad, risk_distance=risk
        )

    times = [bar.t for bar in candles]
    if times[0] > opened or times[-1] < closed:
        return _empty(summary, "uncovered", padding=pad, risk_distance=risk)
    lo = bisect_left(times, opened)
    hi = bisect_right(times, closed)
    if hi <= lo:
        return _empty(summary, "uncovered", padding=pad, risk_distance=risk)
    if times[lo] != opened or times[hi - 1] != closed:
        return _empty(summary, "misaligned", padding=pad, risk_distance=risk)

    start = max(0, lo - pad)
    end = min(len(candles), hi + pad)
    sign = 1.0 if side == "long" else -1.0
    rows: list[dict[str, Any]] = []
    best_r: float | None = None
    worst_r: float | None = None
    for index in range(start, end):
        bar = candles[index]
        in_trade = lo <= index < hi
        r_close = r_high = r_low = None
        if risk is not None:
            r_close = sign * (bar.c - entry) / risk
            if side == "long":
                favorable = max(0.0, bar.h - entry)
                adverse = max(0.0, entry - bar.l)
            else:
                favorable = max(0.0, entry - bar.l)
                adverse = max(0.0, bar.h - entry)
            r_high = favorable / risk
            r_low = -(adverse / risk) if adverse > 0 else 0.0
            if in_trade:
                best_r = r_high if best_r is None else max(best_r, r_high)
                worst_r = r_low if worst_r is None else min(worst_r, r_low)
        rows.append(
            {
                "t": bar.t.isoformat(),
                "o": bar.o,
                "h": bar.h,
                "l": bar.l,
                "c": bar.c,
                "v": bar.v,
                "r_close": _round(r_close),
                "r_high": _round(r_high),
                "r_low": _round(r_low),
                "in_trade": in_trade,
            }
        )

    return {
        "available": True,
        "reason": None,
        "trade": summary,
        "bars": rows,
        "open_index": lo - start,
        "close_index": hi - 1 - start,
        "padding": pad,
        "risk_distance": _round(risk, 6),
        "realized_r": _round(summary.get("r_multiple")),
        "best_r": _round(best_r),
        "worst_r": _round(worst_r),
        "bars_total": len(rows),
        "trade_bars": hi - lo,
        "note": NOTE,
    }
