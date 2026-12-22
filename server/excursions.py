"""Trade excursions: how far each closed trade went for and against you.

Pure functions over the rows the store returns and the candles the engine
kept. Nothing here estimates a future return.

Definitions, fixed before the data:

- The trade window is the candles with ``opened_ts <= t <= closed_ts``. The
  entry candle and the exit candle are both inside the window.
- ``mfe_r`` (maximum favorable excursion) is the best price move in the
  trade's favor while it was open, divided by the risk distance of the trade.
  ``mae_r`` (maximum adverse excursion) is the worst move against it, divided
  by the same risk distance. Both are positive numbers: 0 means the price
  never moved that way.
- The risk distance is the price distance from the entry to the initial stop.
  The stored ``stop_price`` can be a trailing stop, so the distance is derived
  from the trade's own R multiple and gross P&L when possible:
  ``risk_total = pnl_net / r_multiple`` and ``risk_distance = risk_total /
  (pnl_gross / price_move)``. When that cannot be computed (flat trade, zero
  R), ``abs(entry_price - stop_price)`` is used. If neither works the trade is
  counted in ``no_risk`` and left out of the R averages.
- ``capture`` is ``realized_r / mfe_r`` when ``mfe_r > 0``; ``giveback_r`` is
  ``mfe_r - realized_r``. A missing number stays ``null``.
- A trade is covered only when the candles reach both ends of its window
  (first candle at or before ``opened_ts`` and last candle at or after
  ``closed_ts``) and both timestamps fall on candle timestamps. Trades
  outside the candle range are counted in ``uncovered``, and trades on a
  finer timeframe than the candles are counted in both ``uncovered`` and
  ``misaligned``. Neither is guessed.
- The high and low of one candle do not say which came first. A candle that
  touched both the stop and the target counts in both MFE and MAE.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from typing import Any

from .models import Bar

MIN_EXCURSION_SAMPLE = 10
DEFAULT_ROWS = 200
MAX_ROWS = 500

NOTE = (
    "MFE and MAE use the high and low of each candle while the trade was open. "
    "The order inside one candle is unknown: a candle that touched both the stop "
    "and the target counts in both. R uses the risk distance of the trade."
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
        except Exception:  # noqa: BLE001 - a broken row is counted, not fatal
            return None
        return dumped if isinstance(dumped, dict) else None
    return None


def _row_key(row: Any) -> tuple[str, int]:
    data = _as_dict(row)
    if data is None:
        return ("", 0)
    return (str(data.get("closed_ts") or ""), _id_key(data))


def _ordered(rows: list[Any]) -> list[Any]:
    return sorted(rows, key=_row_key)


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


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _group(rows: list[dict[str, Any]]) -> dict[str, Any]:
    realized = [row["realized_r"] for row in rows if row["realized_r"] is not None]
    mfe = [row["mfe_r"] for row in rows if row["mfe_r"] is not None]
    mae = [row["mae_r"] for row in rows if row["mae_r"] is not None]
    return {
        "count": len(rows),
        "avg_mfe_r": _round(_mean(mfe)),
        "avg_mae_r": _round(_mean(mae)),
        "avg_realized_r": _round(_mean(realized)),
    }


def build_excursion_summary(
    rows: list[Any], bars: Any, *, limit: int = DEFAULT_ROWS
) -> dict[str, Any]:
    """MFE and MAE per closed trade plus the averages that answer exit questions."""
    source = rows if isinstance(rows, list) else []
    candles = _normalize_bars(bars)
    times = [bar.t for bar in candles]
    first_bar = times[0] if times else None
    last_bar = times[-1] if times else None
    cap = max(
        1,
        min(
            MAX_ROWS,
            int(limit)
            if isinstance(limit, int) and not isinstance(limit, bool)
            else DEFAULT_ROWS,
        ),
    )

    listed: list[dict[str, Any]] = []
    covered_rows: list[dict[str, Any]] = []
    uncovered = 0
    misaligned = 0
    no_risk = 0
    invalid = 0

    for raw in _ordered(source):
        trade = _as_dict(raw)
        if trade is None:
            invalid += 1
            continue
        side = str(trade.get("side") or "").strip().lower()
        opened = _parse_ts(trade.get("opened_ts"))
        closed = _parse_ts(trade.get("closed_ts"))
        entry = _finite(trade.get("entry_price"))
        exit_price = _finite(trade.get("exit_price"))
        if (
            side not in ("long", "short")
            or opened is None
            or closed is None
            or entry is None
            or entry <= 0
            or opened > closed
        ):
            invalid += 1
            continue

        realized = _finite(trade.get("r_multiple"))
        base = {
            "id": _id_key(trade) or None,
            "symbol": str(trade.get("symbol") or ""),
            "side": side,
            "opened_ts": opened.isoformat(),
            "closed_ts": closed.isoformat(),
            "exit_reason": str(trade.get("exit_reason") or "").strip().lower(),
            "realized_r": realized,
            "mfe_r": None,
            "mae_r": None,
            "capture": None,
            "giveback_r": None,
            "bars": 0,
            "covered": False,
            "reason": None,
        }

        covered = (
            first_bar is not None
            and last_bar is not None
            and first_bar <= opened
            and last_bar >= closed
        )
        lo = bisect_left(times, opened) if covered else 0
        hi = bisect_right(times, closed) if covered else 0
        window = candles[lo:hi] if covered else []
        if not covered or not window:
            uncovered += 1
            base["reason"] = "uncovered"
            listed.append(base)
            continue
        if times[lo] != opened or times[hi - 1] != closed:
            uncovered += 1
            misaligned += 1
            base["bars"] = len(window)
            base["reason"] = "misaligned"
            listed.append(base)
            continue

        high = max(bar.h for bar in window)
        low = min(bar.l for bar in window)
        if side == "long":
            favorable = max(0.0, high - entry)
            adverse = max(0.0, entry - low)
        else:
            favorable = max(0.0, entry - low)
            adverse = max(0.0, high - entry)

        risk = _risk_distance(trade, side, entry, exit_price)
        if risk is None:
            no_risk += 1
            base["bars"] = len(window)
            base["reason"] = "no_risk"
            listed.append(base)
            continue

        mfe_r = favorable / risk
        mae_r = adverse / risk
        capture = realized / mfe_r if realized is not None and mfe_r > 0 else None
        giveback = mfe_r - realized if realized is not None else None
        base.update(
            {
                "mfe_r": mfe_r,
                "mae_r": mae_r,
                "capture": capture,
                "giveback_r": giveback,
                "bars": len(window),
                "covered": True,
            }
        )
        covered_rows.append(base)
        listed.append(base)

    measured_rows = [row for row in covered_rows if row["realized_r"] is not None]
    winners = [row for row in measured_rows if row["realized_r"] > 0]
    losers = [row for row in measured_rows if row["realized_r"] < 0]
    stopped = [row for row in covered_rows if row["exit_reason"] == "stop"]

    winner_group = _group(winners)
    winner_giveback = [
        row["giveback_r"] for row in winners if row["giveback_r"] is not None
    ]
    winner_capture = [row["capture"] for row in winners if row["capture"] is not None]
    winner_mae = [row["mae_r"] for row in winners if row["mae_r"] is not None]
    winner_group["avg_giveback_r"] = _round(_mean(winner_giveback))
    winner_group["avg_capture_pct"] = _round(
        _mean(winner_capture) * 100.0 if winner_capture else None, 1
    )
    winner_group["pct_went_negative"] = _round(
        (sum(1 for value in winner_mae if value > 0) / len(winner_mae) * 100.0)
        if winner_mae
        else None,
        1,
    )

    stopped_mfe = [row["mfe_r"] for row in stopped if row["mfe_r"] is not None]
    stopped_group = {
        "count": len(stopped),
        "avg_mfe_r": _round(_mean(stopped_mfe)),
        "avg_mae_r": _round(
            _mean([row["mae_r"] for row in stopped if row["mae_r"] is not None])
        ),
        "pct_mfe_above_half_r": _round(
            (sum(1 for value in stopped_mfe if value >= 0.5) / len(stopped_mfe) * 100.0)
            if stopped_mfe
            else None,
            1,
        ),
    }

    left_on_table = sum(winner_giveback) if winner_giveback else None
    available = bool(candles)
    if not available:
        reason = "no candles available"
    elif not covered_rows:
        reason = "no closed trade is covered by the candles"
    else:
        reason = None

    display = list(reversed(listed))
    rows_out = []
    for row in display[:cap]:
        rows_out.append(
            {
                "id": row["id"],
                "symbol": row["symbol"],
                "side": row["side"],
                "opened_ts": row["opened_ts"],
                "closed_ts": row["closed_ts"],
                "exit_reason": row["exit_reason"],
                "realized_r": _round(row["realized_r"]),
                "mfe_r": _round(row["mfe_r"]),
                "mae_r": _round(row["mae_r"]),
                "capture": _round(row["capture"], 4),
                "giveback_r": _round(row["giveback_r"]),
                "bars": row["bars"],
                "covered": row["covered"],
                "reason": row["reason"],
            }
        )

    return {
        "trades": len(source),
        "covered": len(covered_rows),
        "uncovered": uncovered,
        "misaligned": misaligned,
        "no_risk": no_risk,
        "invalid": invalid,
        "measured": len(measured_rows),
        "unmeasured": len(covered_rows) - len(measured_rows),
        "available": available,
        "reason": reason,
        "ready": len(covered_rows) >= MIN_EXCURSION_SAMPLE,
        "avg_mfe_r": _round(
            _mean([row["mfe_r"] for row in covered_rows if row["mfe_r"] is not None])
        ),
        "avg_mae_r": _round(
            _mean([row["mae_r"] for row in covered_rows if row["mae_r"] is not None])
        ),
        "avg_realized_r": _round(
            _mean([row["realized_r"] for row in measured_rows])
        ),
        "winners": winner_group,
        "losers": _group(losers),
        "stopped": stopped_group,
        "left_on_table_r": _round(left_on_table),
        "rows": rows_out,
        "rows_total": len(listed),
        "rows_truncated": len(listed) > cap,
        "note": NOTE,
    }
