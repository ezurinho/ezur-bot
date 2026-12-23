"""Yearly coin list from closed trades only (walk-forward).

The file ``data/okx/walk_forward.json`` holds the per-coin stats at each
rebalance date: trades, profit factor, net and drawdown of the closed book
before that date. The rule picks the coins that pass the same bar the
research uses: enough trades, profit factor at or above the floor, positive
net and drawdown within the cap. No future trade is read.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

WALK_FORWARD_FILE = Path("data") / "okx" / "walk_forward.json"


def _resolve(path: str | Path | None = None) -> Path | None:
    from .paths import app_dir, bundle_dir

    raw = Path(path) if path is not None else WALK_FORWARD_FILE
    candidates = [raw] if raw.is_absolute() else [app_dir() / raw, bundle_dir() / raw, raw]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def load_walk_forward(path: str | Path | None = None) -> dict[str, Any] | None:
    """Read the walk-forward table, or None when the file is missing or bad."""
    target = _resolve(path)
    if target is None:
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("dates"), dict):
        return None
    return data


def rebalance_date(when: date | datetime, dates: list[str]) -> str | None:
    """The latest rebalance date on or before ``when``."""
    day = when.date() if isinstance(when, datetime) else when
    best: str | None = None
    for stamp in sorted(dates):
        try:
            parsed = date.fromisoformat(stamp)
        except ValueError:
            continue
        if parsed <= day:
            best = stamp
    return best


def passing_symbols(
    coins: dict[str, Any],
    *,
    min_trades: int,
    min_pf: float,
    max_dd_pct: float,
    initial_capital: float,
) -> list[str]:
    """Coins whose closed book passes the rule at one rebalance date."""
    passing: list[str] = []
    for symbol, stats in coins.items():
        if not isinstance(stats, dict):
            continue
        trades = stats.get("trades")
        pf = stats.get("pf")
        net = stats.get("net")
        dd = stats.get("dd")
        if not all(isinstance(value, (int, float)) for value in (trades, pf, net, dd)):
            continue
        if trades < min_trades or pf < min_pf or net <= 0:
            continue
        if dd > initial_capital * max_dd_pct / 100.0:
            continue
        passing.append(symbol)
    return sorted(passing)


def walk_forward_list(
    data: dict[str, Any] | None,
    when: date | datetime,
    *,
    min_trades: int,
    min_pf: float,
    max_dd_pct: float,
    initial_capital: float | None = None,
    core: list[str] | None = None,
) -> list[str] | None:
    """The coin list for ``when``, or None when no rebalance date applies yet.

    ``core`` coins are always in the list, even when they do not pass the bar.
    """
    if not data:
        return None
    dates = data.get("dates") or {}
    stamp = rebalance_date(when, list(dates.keys()))
    if stamp is None:
        return None
    coins = dates.get(stamp) or {}
    if not isinstance(coins, dict):
        return None
    capital = float(
        initial_capital if initial_capital is not None else data.get("initial_capital", 25_000.0)
    )
    passing = passing_symbols(
        coins,
        min_trades=min_trades,
        min_pf=min_pf,
        max_dd_pct=max_dd_pct,
        initial_capital=capital,
    )
    return sorted(set(passing) | set(core or []))
