"""Buy and hold yardstick for the paper test: the same starting capital split across the coins.

The paper test page compares the test against simply buying the same coins at
the test start and holding them to the last closed bar. It is a yardstick,
not a trade: it never touches the book and never counts for the 40-trade gate.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paper_goal import PAPER_GOAL_START
from . import paper_shadow

NOTE = (
    "Buy and hold: the same starting capital split equally across the coins at "
    "the test start and held to the last closed bar. It is a yardstick, not a trade."
)


def _parse(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        stamp = value
    else:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def _read_bars(path: Path) -> list[tuple[datetime, float]]:
    rows: list[tuple[datetime, float]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            header = handle.readline().strip().split(",")
            index = {name: position for position, name in enumerate(header)}
            ts_index = index.get("ts", 0)
            close_index = index.get("c", index.get("close", 5))
            for line in handle:
                parts = line.strip().split(",")
                if len(parts) <= max(ts_index, close_index):
                    continue
                try:
                    rows.append((_parse(parts[ts_index]), float(parts[close_index])))
                except ValueError:
                    continue
    except OSError:
        return []
    rows.sort(key=lambda item: item[0])
    return rows


def buy_hold(
    settings: Any,
    *,
    start: str = PAPER_GOAL_START,
    end: str | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Equal-weight buy and hold of the profile coins since the paper test start."""
    from .portfolio_engine import portfolio_symbols

    symbols = list(portfolio_symbols(settings))
    directory = Path(data_dir) if data_dir is not None else paper_shadow.shadow_data_dir()
    start_at = _parse(start)
    end_at = _parse(end) if end is not None else paper_shadow.last_closed_bar(directory, symbols)
    initial = float(settings.risk.initial_capital)
    if end_at is None or end_at <= start_at:
        return {
            "available": False,
            "reason": "no closed candles after the paper test start yet",
            "start": start_at.isoformat(),
            "end": None,
            "symbols": symbols,
            "note": NOTE,
        }
    series: dict[str, list[tuple[datetime, float]]] = {}
    for symbol in symbols:
        bars = _read_bars(directory / f"{symbol}_4h.csv")
        window = [(stamp, close) for stamp, close in bars if start_at <= stamp <= end_at]
        if window:
            series[symbol] = window
    if not series:
        return {
            "available": False,
            "reason": "missing coin files: " + ", ".join(symbols),
            "start": start_at.isoformat(),
            "end": end_at.isoformat(),
            "symbols": symbols,
            "note": NOTE,
        }
    coins: list[dict[str, Any]] = []
    entries: dict[str, float] = {}
    for symbol in symbols:
        window = series.get(symbol)
        if not window:
            continue
        entry = window[0][1]
        exit_price = window[-1][1]
        if entry <= 0:
            continue
        entries[symbol] = entry
        coins.append(
            {
                "symbol": symbol,
                "start_price": round(entry, 6),
                "end_price": round(exit_price, 6),
                "return_pct": round((exit_price / entry - 1.0) * 100.0, 2),
            }
        )
    times = sorted(set.intersection(*(set(stamp for stamp, _ in series[symbol]) for symbol in entries)))
    by_symbol = {symbol: dict(series[symbol]) for symbol in entries}
    equity: list[dict[str, Any]] = []
    if not times or times[0] > start_at:
        equity.append({"ts": start_at.isoformat(), "net": 0.0})
    for stamp in times:
        ratios = [
            by_symbol[symbol][stamp] / entries[symbol]
            for symbol in entries
            if stamp in by_symbol[symbol]
        ]
        if not ratios:
            continue
        value = initial * sum(ratios) / len(ratios)
        equity.append({"ts": stamp.isoformat(), "net": round(value - initial, 2)})
    equal_weight_pct = round((equity[-1]["net"] / initial) * 100.0, 2) if initial > 0 else 0.0
    btc = next((coin for coin in coins if coin["symbol"] == "BTC"), None)
    return {
        "available": True,
        "start": start_at.isoformat(),
        "end": end_at.isoformat(),
        "symbols": list(entries),
        "initial": round(initial, 2),
        "coins": coins,
        "equal_weight_pct": equal_weight_pct,
        "equal_weight_net": equity[-1]["net"],
        "btc_pct": btc["return_pct"] if btc else None,
        "equity": equity,
        "note": NOTE,
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
