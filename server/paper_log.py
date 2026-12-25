"""Recent paper trade events for the dashboard log and the in-app alerts.

The paper card shows the last opens and closes so a person can see what the
bot did without opening History. The events come from the closed paper trades
and the open positions: every closed trade gives an "opened" event at its
entry and a "closed" event at its exit; every open position gives an
"opened" event. Newest first, capped at ``limit``.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Iterable

DEFAULT_LIMIT = 8


def _field(item: Any, name: str, default: Any = None) -> Any:
    if isinstance(item, dict):
        return item.get(name, default)
    return getattr(item, name, default)


def _iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, str) and value.strip():
        try:
            moment = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).isoformat()


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _units(value: Any) -> int | None:
    number = _number(value)
    return int(number) if number is not None else None


def _event(
    kind: str,
    ts: str,
    symbol: str,
    side: str,
    units: int | None,
    price: float | None,
    *,
    stop_price: float | None = None,
    target_price: float | None = None,
    pnl_net: float | None = None,
    r_multiple: float | None = None,
    exit_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "ts": ts,
        "symbol": symbol,
        "side": side,
        "units": units,
        "price": price,
        "stop_price": stop_price,
        "target_price": target_price,
        "pnl_net": pnl_net,
        "r_multiple": r_multiple,
        "exit_reason": exit_reason,
    }


def paper_events(
    trades: Iterable[Any] | None,
    positions: Iterable[Any] | None = None,
    *,
    limit: int = DEFAULT_LIMIT,
    mode: str = "paper",
) -> list[dict[str, Any]]:
    """The newest paper trade opens and closes, newest first."""
    events: list[dict[str, Any]] = []
    for trade in trades or []:
        trade_mode = _field(trade, "mode", "paper")
        if trade_mode not in (None, mode):
            continue
        symbol = str(_field(trade, "symbol") or "")
        if not symbol:
            continue
        side = str(_field(trade, "side") or "")
        units = _units(_field(trade, "units"))
        opened = _iso(_field(trade, "opened_ts"))
        closed = _iso(_field(trade, "closed_ts"))
        if opened:
            events.append(
                _event(
                    "opened",
                    opened,
                    symbol,
                    side,
                    units,
                    _number(_field(trade, "entry_price")),
                    stop_price=_number(_field(trade, "stop_price")),
                    target_price=_number(_field(trade, "target_price")),
                )
            )
        if closed:
            events.append(
                _event(
                    "closed",
                    closed,
                    symbol,
                    side,
                    units,
                    _number(_field(trade, "exit_price")),
                    pnl_net=_number(_field(trade, "pnl_net")),
                    r_multiple=_number(_field(trade, "r_multiple")),
                    exit_reason=str(_field(trade, "exit_reason") or ""),
                )
            )
    for position in positions or []:
        symbol = str(_field(position, "symbol") or "")
        opened = _iso(_field(position, "opened_ts"))
        if not symbol or not opened:
            continue
        events.append(
            _event(
                "opened",
                opened,
                symbol,
                str(_field(position, "side") or ""),
                _units(_field(position, "units")),
                _number(_field(position, "entry_price")),
                stop_price=_number(_field(position, "stop_price")),
                target_price=_number(_field(position, "target_price")),
            )
        )
    events.sort(key=lambda item: item["ts"], reverse=True)
    return events[: max(1, int(limit))]
