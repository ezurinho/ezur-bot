"""Equal-risk portfolio replay over the closed trades of several symbols.

The engine trades one symbol at a time. This module answers a different
question: what would one account have done if it had traded every symbol's
signals on a shared equity, with a fixed risk per trade and a cap on how many
trades can be open at once?

It is a replay, not a second engine. Each trade comes from its own
single-symbol backtest with the same rules, costs and window, and carries its
net R multiple (net P&L over the risk of the position). The replay decides
the size of each trade on the shared equity and which trades fit. The result
is a stress map of the closed book, not a promise.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Iterable

from .annual import annual_report
from .models import TradeRecord
from .risk import _drawdown_size

VOL_SCALE_MIN = 0.25
VOL_SCALE_MAX = 2.0
TARGET_PER_YEAR = 24_000.0


@dataclass(frozen=True)
class ReplayTrade:
    symbol: str
    side: str
    opened_ts: datetime
    closed_ts: datetime
    r: float
    entry: float = 0.0
    stop: float | None = None
    initial_stop: float | None = None
    budget: float | None = None
    risk_total: float | None = None
    notional: float | None = None


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def realized_vol_series(
    bars: list[tuple[datetime, float]],
    *,
    days: int = 30,
    per_day: int = 6,
) -> list[tuple[datetime, float]]:
    """Annualized close-to-close volatility at each bar.

    The value at bar ``i`` uses the closes from ``i - window`` to ``i`` (the
    same window the engine reads at the signal bar). Bars with too few closes
    are left out, so the lookup falls back to the fixed risk percent.
    """
    window = max(2, days * per_day)
    closes = [float(close) for _, close in bars]
    out: list[tuple[datetime, float]] = []
    for index in range(window, len(bars)):
        chunk = closes[index - window : index + 1]
        if any(value <= 0 for value in chunk):
            continue
        returns = [
            math.log(chunk[pos] / chunk[pos - 1]) for pos in range(1, len(chunk))
        ]
        mean = sum(returns) / len(returns)
        variance = sum((value - mean) ** 2 for value in returns) / max(1, len(returns) - 1)
        if variance <= 0:
            continue
        out.append((bars[index][0], math.sqrt(variance) * math.sqrt(365 * per_day)))
    return out


def vol_lookup(series: dict[str, list[tuple[datetime, float]]]) -> Callable[[str, datetime], float | None]:
    """A lookup that reads the last volatility at or before a timestamp."""
    stamps = {symbol: [ts for ts, _ in rows] for symbol, rows in series.items()}
    values = {symbol: [value for _, value in rows] for symbol, rows in series.items()}

    def lookup(symbol: str, when: datetime) -> float | None:
        rows = stamps.get(symbol)
        if not rows:
            return None
        position = bisect.bisect_right(rows, when) - 1
        if position < 0:
            return None
        return values[symbol][position]

    return lookup


def _unrealized_r(trade: ReplayTrade, price: float) -> float | None:
    stop = trade.initial_stop if trade.initial_stop is not None else trade.stop
    if stop is None or trade.entry <= 0:
        return None
    if trade.side == "long":
        distance = trade.entry - stop
        if distance <= 0:
            return None
        return (price - trade.entry) / distance
    distance = stop - trade.entry
    if distance <= 0:
        return None
    return (trade.entry - price) / distance


def _marked_curve(
    taken: list[dict[str, Any]],
    realized: list[tuple[datetime, float]],
    initial_capital: float,
    bars: dict[str, list[tuple[datetime, float]]],
) -> list[float]:
    """Marked-to-market equity curve: realized closes plus open P&L per bar."""
    marks: dict[datetime, float] = {}
    stamps_by_symbol = {
        symbol: [ts for ts, _ in rows] for symbol, rows in bars.items()
    }
    for item in taken:
        trade: ReplayTrade = item["trade"]
        rows = bars.get(trade.symbol)
        if not rows or trade.entry <= 0:
            continue
        if trade.initial_stop is None and trade.stop is None:
            continue
        scale = trade.risk_total if trade.risk_total is not None else item["budget"]
        stamps = stamps_by_symbol[trade.symbol]
        start = bisect.bisect_left(stamps, trade.opened_ts)
        end = bisect.bisect_left(stamps, trade.closed_ts)
        for index in range(start, end):
            ts, price = rows[index]
            value = _unrealized_r(trade, price)
            if value is None:
                continue
            marks[ts] = marks.get(ts, 0.0) + value * scale
    closes = sorted(realized, key=lambda row: row[0])
    timeline = sorted(set(marks) | {ts for ts, _ in closes})
    equity = float(initial_capital)
    curve: list[float] = [equity]
    position = 0
    for ts in timeline:
        while position < len(closes) and closes[position][0] <= ts:
            equity = closes[position][1]
            position += 1
        curve.append(equity + marks.get(ts, 0.0))
    if position < len(closes):
        curve.append(closes[-1][1])
    return curve


def replay(
    trades: Iterable[ReplayTrade],
    *,
    initial_capital: float = 25_000.0,
    risk_pct: float = 1.0,
    max_concurrent: int = 0,
    max_open_risk_pct: float = 0.0,
    long_weight: float = 1.0,
    short_weight: float = 1.0,
    vol_target: float | None = None,
    vol_at: Callable[[str, datetime], float | None] | None = None,
    selection: dict[str, set[str]] | None = None,
    extra_cost_bps: float = 0.0,
    bars: dict[str, list[tuple[datetime, float]]] | None = None,
    max_correlation: float = 0.0,
    correlation_at: Callable[[str, str, datetime], float | None] | None = None,
    size_at: Callable[[str, str, datetime], float | None] | None = None,
    drawdown_limit_pct: float = 0.0,
    drawdown_floor: float = 0.25,
    drawdown_halt_multiple: float = 1.5,
) -> dict[str, Any]:
    """Replay the closed trades of several symbols on one shared equity.

    ``max_concurrent`` 0 means no cap; ``max_open_risk_pct`` 0 means no cap.
    ``selection`` maps a ``YYYY-MM`` month to the symbols allowed to open in
    it; None allows every symbol. ``extra_cost_bps`` subtracts an extra fee
    per side from each trade's R using its entry and stop distance.
    ``max_correlation`` skips a new trade when an open trade in the same
    direction has a correlation above it (0 turns the cap off). ``size_at``
    scales each trade's risk budget (a funding tilt, for example); None keeps
    the full budget.
    ``drawdown_limit_pct`` > 0 turns on the same soft brake the engine uses:
    full size until half the limit, linear down to ``drawdown_floor`` at the
    limit, and no new trades past ``drawdown_limit_pct * drawdown_halt_multiple``
    of drawdown from the peak closed equity.
    """
    source = sorted(
        (trade for trade in trades if trade.closed_ts > trade.opened_ts),
        key=lambda trade: (trade.opened_ts, trade.closed_ts, trade.symbol),
    )
    events: list[tuple[datetime, int, int]] = []
    for index, trade in enumerate(source):
        events.append((trade.opened_ts, 1, index))
        events.append((trade.closed_ts, 0, index))
    events.sort(key=lambda item: (item[0], item[1], item[2]))

    equity = float(initial_capital)
    peak_equity = float(initial_capital)
    open_trades: dict[int, dict[str, Any]] = {}
    open_risk = 0.0
    peak_open_risk_pct = 0.0
    peak_open = 0
    skipped = {
        "concurrent": 0,
        "open_risk": 0,
        "selection": 0,
        "correlation": 0,
        "drawdown": 0,
    }
    taken: list[dict[str, Any]] = []
    realized: list[tuple[datetime, float]] = []

    for _ts, kind, index in events:
        trade = source[index]
        if kind == 1:
            if selection is not None:
                month = trade.opened_ts.strftime("%Y-%m")
                if trade.symbol not in selection.get(month, set()):
                    skipped["selection"] += 1
                    continue
            if max_concurrent and len(open_trades) >= max_concurrent:
                skipped["concurrent"] += 1
                continue
            brake = 1.0
            if drawdown_limit_pct > 0 and peak_equity > 0:
                drawdown_pct = (peak_equity - equity) / peak_equity * 100.0
                if drawdown_pct >= drawdown_limit_pct * drawdown_halt_multiple:
                    skipped["drawdown"] += 1
                    continue
                brake = _drawdown_size(drawdown_pct, drawdown_limit_pct, drawdown_floor)
            weight = long_weight if trade.side == "long" else short_weight
            budget = equity * risk_pct / 100.0 * weight * brake
            if vol_target and vol_at is not None:
                vol = vol_at(trade.symbol, trade.opened_ts)
                if vol is not None and vol > 0:
                    budget *= _clamp(vol_target / vol, VOL_SCALE_MIN, VOL_SCALE_MAX)
            if size_at is not None:
                factor = size_at(trade.symbol, trade.side, trade.opened_ts)
                if factor is not None:
                    budget *= max(0.0, float(factor))
            if max_open_risk_pct and open_risk + budget > equity * max_open_risk_pct / 100.0:
                skipped["open_risk"] += 1
                continue
            if max_correlation and correlation_at is not None:
                correlated = False
                for other in open_trades.values():
                    other_trade = other["trade"]
                    if other_trade.side != trade.side:
                        continue
                    corr = correlation_at(trade.symbol, other_trade.symbol, trade.opened_ts)
                    if corr is not None and corr > max_correlation:
                        correlated = True
                        break
                if correlated:
                    skipped["correlation"] += 1
                    continue
            r_value = float(trade.r)
            if extra_cost_bps:
                if trade.notional and trade.budget:
                    r_value -= 2.0 * extra_cost_bps / 10_000.0 * trade.notional / trade.budget
                elif trade.entry > 0 and trade.stop is not None:
                    distance = abs(trade.entry - trade.stop)
                    if distance > 0:
                        r_value -= 2.0 * extra_cost_bps / 10_000.0 * trade.entry / distance
            item = {"trade": trade, "budget": budget, "r": r_value, "equity_before": equity}
            open_trades[index] = item
            taken.append(item)
            open_risk += budget
            peak_open = max(peak_open, len(open_trades))
            if equity > 0:
                peak_open_risk_pct = max(peak_open_risk_pct, open_risk / equity * 100.0)
        else:
            item = open_trades.pop(index, None)
            if item is None:
                continue
            pnl = item["r"] * item["budget"]
            equity += pnl
            peak_equity = max(peak_equity, equity)
            open_risk -= item["budget"]
            item["pnl"] = pnl
            item["equity_after"] = equity
            realized.append((trade.closed_ts, equity))

    closed_curve = [initial_capital] + [
        value for _, value in sorted(realized, key=lambda row: row[0])
    ]
    marked_curve = (
        _marked_curve(taken, realized, initial_capital, bars) if bars else None
    )
    records = [
        TradeRecord(
            symbol=item["trade"].symbol,
            side=item["trade"].side,
            units=1,
            entry_price=item["trade"].entry if item["trade"].entry > 0 else 1.0,
            exit_price=item["trade"].entry if item["trade"].entry > 0 else 1.0,
            stop_price=item["trade"].stop,
            target_price=None,
            opened_ts=item["trade"].opened_ts,
            closed_ts=item["trade"].closed_ts,
            pnl_gross=item["pnl"],
            fees=0.0,
            funding=0.0,
            pnl_net=item["pnl"],
            r_multiple=item["r"],
            exit_reason="replay",
            mode="backtest",
        )
        for item in taken
    ]
    annual = annual_report(records, initial_capital, equity=closed_curve)
    average = annual["average"]
    marked_drawdown = 0.0
    if marked_curve:
        peak = float(initial_capital)
        for value in marked_curve:
            peak = max(peak, value)
            marked_drawdown = max(marked_drawdown, peak - value)
    peak_drawdown_pct = _peak_drawdown_pct(closed_curve)
    marked_peak_pct = _peak_drawdown_pct(marked_curve) if marked_curve else 0.0
    capital = (
        round(TARGET_PER_YEAR / average["pnl_net"] * initial_capital, 0)
        if average["pnl_net"] > 0
        else None
    )
    return {
        "initial_capital": float(initial_capital),
        "risk_pct": float(risk_pct),
        "drawdown_limit_pct": float(drawdown_limit_pct),
        "drawdown_floor": float(drawdown_floor),
        "drawdown_halt_multiple": float(drawdown_halt_multiple),
        "trades": len(taken),
        "skipped": skipped,
        "peak_open": peak_open,
        "peak_open_risk_pct": round(peak_open_risk_pct, 2),
        "equity_curve": closed_curve,
        "marked_curve": marked_curve,
        "marked_max_drawdown": round(marked_drawdown, 2),
        "marked_max_drawdown_pct": round(marked_drawdown / initial_capital * 100.0, 2)
        if initial_capital
        else 0.0,
        "max_drawdown_peak_pct": peak_drawdown_pct,
        "marked_max_drawdown_peak_pct": marked_peak_pct,
        "annual": annual,
        "capital_for_24k": capital,
        "symbols": sorted({item["trade"].symbol for item in taken}),
        "rows": [
            {
                "symbol": item["trade"].symbol,
                "side": item["trade"].side,
                "opened_ts": item["trade"].opened_ts.isoformat(),
                "closed_ts": item["trade"].closed_ts.isoformat(),
                "r": round(item["r"], 4),
                "budget": round(item["budget"], 2),
                "pnl": round(item["pnl"], 2),
                "equity_before": round(item["equity_before"], 2),
            }
            for item in taken
        ],
    }


def _peak_drawdown_pct(curve: list[float]) -> float:
    """Worst peak-to-trough fall as a percent of the peak at that moment."""
    peak = curve[0] if curve else 0.0
    worst = 0.0
    for value in curve:
        peak = max(peak, value)
        if peak > 0:
            worst = max(worst, (peak - value) / peak)
    return round(worst * 100.0, 2)


def summary(result: dict[str, Any]) -> dict[str, Any]:
    """The headline numbers of a replay, without the curve or the rows."""
    annual = result["annual"]
    total = annual["total"]
    average = annual["average"]
    return {
        "trades": total["trades"],
        "win_rate": total["win_rate"],
        "profit_factor": total["profit_factor"],
        "pnl_net": total["pnl_net"],
        "return_pct": total["return_pct"],
        "max_drawdown": total["max_drawdown"],
        "max_drawdown_pct": total["max_drawdown_pct"],
        "marked_max_drawdown": result["marked_max_drawdown"],
        "marked_max_drawdown_pct": result["marked_max_drawdown_pct"],
        "max_drawdown_peak_pct": result["max_drawdown_peak_pct"],
        "marked_max_drawdown_peak_pct": result["marked_max_drawdown_peak_pct"],
        "avg_year": average["pnl_net"],
        "avg_return_pct": average["return_pct"],
        "cagr_pct": average["cagr_pct"],
        "losing_years": annual["losing_years"],
        "capital_for_24k": result["capital_for_24k"],
        "peak_open": result["peak_open"],
        "peak_open_risk_pct": result["peak_open_risk_pct"],
        "skipped": result["skipped"],
        "years": {str(row["year"]): row["pnl_net"] for row in annual["years"]},
    }
