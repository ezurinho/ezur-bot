"""Buy-and-hold benchmark for the closed paper book.

Pure functions over the rows the store returns and the candles of the primary
symbol. Nothing here estimates a future return.

Definitions, fixed before the data:

- The window starts at the first ``opened_ts`` of a valid close and ends at
  the last ``closed_ts``. A close is valid when its timestamps parse and
  ``opened_ts <= closed_ts``.
- The benchmark buys at the open of the first candle at or after the window
  start and sells at the close of the last candle that closed at or before
  the window end. It pays no fees and no funding.
- ``buy_hold_return_pct`` is ``(end_price / start_price - 1) * 100``.
  ``bot_return_pct`` is the sum of ``pnl_net`` over the measured closes divided
  by the initial capital, times 100. ``buy_hold_pnl`` is the same initial
  capital times the buy-and-hold return.
- ``buy_hold_max_drawdown_pct`` is the deepest fall of the candle closes from
  their running peak inside the window, starting from the buy price.
  ``bot_max_drawdown_pct`` is the deepest fall of the additive equity curve
  (initial capital plus the measured closes in order) from its running peak.
- The window is covered only when the first candle is at or before the window
  start and at least one candle closed inside the window. Otherwise
  ``available`` is false and no number is invented.
- ``ready`` is false until ``MIN_BENCHMARK_SAMPLE`` measured closes.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from typing import Any

from .models import Bar

MIN_BENCHMARK_SAMPLE = 10
DEFAULT_CAPITAL = 10_000.0

NOTE = (
    "Buy and hold buys at the open of the first trade candle and sells at the "
    "close of the last trade candle, with no fees and no funding. The bot line "
    "is the net result of the closed paper trades over the same window."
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


def _round(value: float | None, places: int = 2) -> float | None:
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
        except Exception:  # noqa: BLE001 - a broken row is counted, not fatal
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


def _max_drawdown_pct(closes: list[float], start_peak: float) -> float:
    peak = start_peak
    worst = 0.0
    for close in closes:
        if close > peak:
            peak = close
        if peak > 0:
            drop = (peak - close) / peak * 100.0
            if drop > worst:
                worst = drop
    return worst


def _bot_drawdown_pct(pnls: list[float], capital: float) -> float:
    equity = capital
    peak = capital
    worst = 0.0
    for pnl in pnls:
        equity += pnl
        if equity > peak:
            peak = equity
        if peak > 0:
            drop = (peak - equity) / peak * 100.0
            if drop > worst:
                worst = drop
    return worst


def _empty_payload(
    *,
    reason: str,
    trades: int,
    measured: int,
    unmeasured: int,
    capital: float,
) -> dict[str, Any]:
    return {
        "available": False,
        "reason": reason,
        "trades": trades,
        "measured": measured,
        "unmeasured": unmeasured,
        "initial_capital": _round(capital),
        "ready": False,
        "window": None,
        "bot_pnl": None,
        "bot_return_pct": None,
        "buy_hold_pnl": None,
        "buy_hold_return_pct": None,
        "difference_pct": None,
        "outperformed": None,
        "bot_max_drawdown_pct": None,
        "buy_hold_max_drawdown_pct": None,
        "note": NOTE,
    }


def build_benchmark(
    rows: list[Any],
    bars: Any,
    *,
    initial_capital: float | None = None,
) -> dict[str, Any]:
    """The closed book against simply holding the primary symbol."""
    source = rows if isinstance(rows, list) else []
    capital = _finite(initial_capital)
    if capital is None or capital <= 0:
        capital = DEFAULT_CAPITAL

    valid_rows: list[dict[str, Any]] = []
    for raw in source:
        row = _as_dict(raw)
        if row is None:
            continue
        opened = _parse_ts(row.get("opened_ts"))
        closed = _parse_ts(row.get("closed_ts"))
        if opened is None or closed is None or opened > closed:
            continue
        valid_rows.append({"row": row, "opened": opened, "closed": closed})
    valid_rows.sort(
        key=lambda item: (
            item["closed"].isoformat(),
            _id_key(item["row"]),
        )
    )
    measured_rows = [
        item for item in valid_rows if _finite(item["row"].get("pnl_net")) is not None
    ]
    trades = len(source)
    measured = len(measured_rows)
    unmeasured = max(0, trades - measured)
    if not measured_rows:
        return _empty_payload(
            reason="no measured closed trades",
            trades=trades,
            measured=0,
            unmeasured=unmeasured,
            capital=capital,
        )

    pnls = [float(item["row"]["pnl_net"]) for item in measured_rows]
    net_total = sum(pnls)
    bot_return_pct = net_total / capital * 100.0
    bot_dd = _bot_drawdown_pct(pnls, capital)

    start_ts = min(item["opened"] for item in valid_rows)
    end_ts = max(item["closed"] for item in valid_rows)

    def unavailable(reason: str) -> dict[str, Any]:
        payload = _empty_payload(
            reason=reason,
            trades=trades,
            measured=measured,
            unmeasured=unmeasured,
            capital=capital,
        )
        payload["bot_pnl"] = _round(net_total)
        payload["bot_return_pct"] = _round(bot_return_pct)
        payload["bot_max_drawdown_pct"] = _round(bot_dd)
        return payload

    candles = _normalize_bars(bars)
    if not candles:
        return unavailable("no candles available")
    times = [bar.t for bar in candles]
    if candles[0].t > start_ts:
        return unavailable("candles do not cover the trade window")
    start_index = bisect_left(times, start_ts)
    if start_index >= len(candles):
        return unavailable("candles do not cover the trade window")
    same_bar = end_ts <= start_ts
    if same_bar:
        end_index = start_index
        end_price = candles[start_index].o
    else:
        gaps = [
            times[index] - times[index - 1] for index in range(1, len(times))
        ]
        positive = [gap for gap in gaps if gap.total_seconds() > 0]
        step = min(positive) if positive else None
        cutoff = end_ts - step if step is not None else end_ts
        end_index = bisect_right(times, cutoff) - 1
        if end_index < start_index:
            return unavailable("candles do not cover the trade window")
        end_price = candles[end_index].c

    used = candles[start_index : end_index + 1]
    start_price = used[0].o
    buy_hold_return_pct = (end_price / start_price - 1.0) * 100.0
    buy_hold_pnl = capital * buy_hold_return_pct / 100.0
    closes = [end_price] if same_bar else [bar.c for bar in used]
    buy_hold_dd = _max_drawdown_pct(closes, start_price)
    difference = bot_return_pct - buy_hold_return_pct

    return {
        "available": True,
        "reason": None,
        "trades": trades,
        "measured": measured,
        "unmeasured": unmeasured,
        "initial_capital": _round(capital),
        "ready": measured >= MIN_BENCHMARK_SAMPLE,
        "window": {
            "start_ts": start_ts.isoformat(),
            "end_ts": end_ts.isoformat(),
            "start_price": _round(start_price, 4),
            "end_price": _round(end_price, 4),
            "bars": len(used),
        },
        "bot_pnl": _round(net_total),
        "bot_return_pct": _round(bot_return_pct),
        "buy_hold_pnl": _round(buy_hold_pnl),
        "buy_hold_return_pct": _round(buy_hold_return_pct),
        "difference_pct": _round(difference),
        "outperformed": bool(difference > 0),
        "bot_max_drawdown_pct": _round(bot_dd),
        "buy_hold_max_drawdown_pct": _round(buy_hold_dd),
        "note": NOTE,
    }
