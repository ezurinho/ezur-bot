"""Shadow of the paper test: the same rules on the same candles since the test started.

The forward paper test waits for live trades: 40 closed trades take months.
The shadow replays the shipped strategy, risk, portfolio construction, brake
and costs on the same 4h candles from the test start to the last closed bar,
so a person can see how the rules would have done while the real test waits.

The shadow is not the test. It never counts for the 40-trade gate, it never
touches the live book, and the API and the UI mark it as shadow. It runs the
portfolio engine loop directly (no holdout guard) because the test window is
inside the sealed holdout: the shadow is a display of the forward window, not
a research study.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .paper_goal import PAPER_GOAL_START

CACHE_NAME = "paper_shadow.json"
SHADOW_VERSION = 3
NOTE = (
    "Shadow: the same strategy on the same candles since the paper test started. "
    "It is not the test and never counts for the 40-trade gate."
)

logger = logging.getLogger(__name__)
_LOCK = threading.Lock()
_RUNNING: dict[str, bool] = {}


def _parse(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        stamp = value
    else:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def shadow_data_dir() -> Path:
    """The live market cache when it has the 4h coin files, else the repo data."""
    from .paths import app_dir, bundle_dir, market_data_dir

    symbols = ("BTC", "ETH", "FIL", "SOL", "XRP")
    candidates = [
        market_data_dir(),
        app_dir() / "data" / "okx",
        bundle_dir() / "data" / "okx",
    ]
    for folder in candidates:
        if all((folder / f"{symbol}_4h.csv").is_file() for symbol in symbols):
            return folder
    return candidates[1]


def last_closed_bar(directory: Path, symbols: list[str] | tuple[str, ...]) -> datetime | None:
    """The newest bar time across the coin files (the last closed candle)."""
    latest: datetime | None = None
    for symbol in symbols:
        path = Path(directory) / f"{symbol}_4h.csv"
        if not path.is_file():
            continue
        try:
            with path.open("rb") as handle:
                handle.seek(0, 2)
                size = handle.tell()
                handle.seek(max(0, size - 4096))
                tail = handle.read().decode("utf-8", errors="ignore").strip().splitlines()
        except OSError:
            continue
        for line in reversed(tail):
            parts = line.split(",")
            if len(parts) < 2:
                continue
            try:
                stamp = _parse(parts[0])
            except ValueError:
                continue
            if latest is None or stamp > latest:
                latest = stamp
            break
    return latest


def _file_stamp(directory: Path, symbols: list[str] | tuple[str, ...]) -> str:
    """Size and last bar of each coin file: stable when the same candles are rewritten."""
    parts = []
    for symbol in symbols:
        path = Path(directory) / f"{symbol}_4h.csv"
        try:
            with path.open("rb") as handle:
                handle.seek(0, 2)
                size = handle.tell()
                handle.seek(max(0, size - 4096))
                tail = handle.read().decode("utf-8", errors="ignore").strip().splitlines()
        except OSError:
            parts.append(f"{symbol}:missing")
            continue
        last = ""
        for line in reversed(tail):
            fields = line.split(",")
            if len(fields) >= 6:
                last = f"{fields[0]}:{fields[5]}"
                break
        parts.append(f"{symbol}:{size}:{last}")
    return "|".join(parts)


def shadow_key(
    settings: Any,
    start: str,
    end: str,
    directory: Path,
    symbols: list[str],
) -> str:
    """Hash of the settings, the window and the coin files that change the shadow."""
    parts = {
        "v": SHADOW_VERSION,
        "strategy": settings.strategy.model_dump(mode="json"),
        "risk": settings.risk.model_dump(mode="json"),
        "portfolio": settings.portfolio.model_dump(mode="json"),
        "execution": settings.execution.model_dump(mode="json"),
        "instruments": settings.instruments.model_dump(mode="json"),
        "start": start,
        "end": end,
        "files": _file_stamp(directory, symbols),
    }
    raw = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _window(
    settings: Any,
    start: str,
    end: str | None,
    data_dir: Path | None,
) -> tuple[list[str], Path, datetime, datetime | None]:
    from .portfolio_engine import portfolio_symbols

    symbols = list(portfolio_symbols(settings))
    directory = Path(data_dir) if data_dir is not None else shadow_data_dir()
    start_at = _parse(start)
    end_at = _parse(end) if end is not None else last_closed_bar(directory, symbols)
    return symbols, directory, start_at, end_at


def _not_ready(
    symbols: list[str],
    start_at: datetime,
    end_at: datetime | None,
    reason: str,
) -> dict[str, Any]:
    return {
        "available": False,
        "reason": reason,
        "computing": False,
        "start": start_at.isoformat(),
        "end": end_at.isoformat() if end_at is not None else None,
        "symbols": symbols,
        "note": NOTE,
    }


def run_shadow(
    settings: Any,
    *,
    start: str = PAPER_GOAL_START,
    end: str | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the portfolio engine on the shadow window and summarize it."""
    from .backtest import _trade_row
    from .db import Store
    from .market.feed import MultiCSVFeed
    from .models import TradeRecord
    from .portfolio_engine import PortfolioEngine
    from .resample import timeframe_minutes
    from .strategy import resolve_strategy

    symbols, directory, start_at, end_at = _window(settings, start, end, data_dir)
    if end_at is None or end_at <= start_at:
        return _not_ready(symbols, start_at, end_at, "no closed candles after the paper test start yet")
    paths = {symbol: directory / f"{symbol}_4h.csv" for symbol in symbols}
    missing = [symbol for symbol, path in paths.items() if not path.is_file()]
    if missing:
        return _not_ready(symbols, start_at, end_at, "missing coin files: " + ", ".join(missing))

    engine_strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
    minutes = timeframe_minutes(settings.strategy.timeframe_signal or settings.strategy.timeframe)
    warmup_bars = max(engine_strategy.warmup_requirements().bars.values(), default=0) + 5
    if float(settings.portfolio.max_correlation or 0.0) > 0:
        bars_per_day = max(1, 1440 // max(1, minutes))
        warmup_bars = max(warmup_bars, 91 * bars_per_day + 5)
    feed_start = start_at - timedelta(minutes=minutes * warmup_bars)

    store = Store(":memory:")
    try:
        engine = PortfolioEngine(
            settings,
            store,
            feed=MultiCSVFeed(paths, start=feed_start, end=end_at),
            strategy=engine_strategy,
            mode="backtest",
        )
        engine.start()
        for tick in MultiCSVFeed(paths, start=feed_start, end=end_at).iter_ticks():
            if tick.ts <= start_at:
                tick = tick.model_copy(update={"live": False})
            engine._process(tick)
        raw_rows = list(reversed(store.list_trades(limit=1_000_000, mode="backtest")))
        open_positions = engine.positions()
    finally:
        store.close()

    trades = [TradeRecord.model_validate(_trade_row(row)) for row in raw_rows]
    closed = sorted(trades, key=lambda item: item.closed_ts)
    rows: list[dict[str, Any]] = []
    equity: list[dict[str, Any]] = [{"ts": start_at.isoformat(), "net": 0.0}]
    cumulative = 0.0
    for trade in closed:
        pnl = float(trade.pnl_net or 0.0)
        cumulative += pnl
        equity.append({"ts": trade.closed_ts.isoformat(), "net": round(cumulative, 2)})
        rows.append(
            {
                "status": "closed",
                "symbol": trade.symbol,
                "side": trade.side,
                "units": trade.units,
                "entry_price": trade.entry_price,
                "exit_price": trade.exit_price,
                "stop_price": trade.stop_price,
                "target_price": trade.target_price,
                "opened_ts": trade.opened_ts.isoformat(),
                "closed_ts": trade.closed_ts.isoformat(),
                "pnl_net": round(pnl, 2),
                "r_multiple": round(float(trade.r_multiple or 0.0), 4),
                "exit_reason": trade.exit_reason,
            }
        )
    if _parse(equity[-1]["ts"]) < end_at:
        equity.append({"ts": end_at.isoformat(), "net": round(cumulative, 2)})
    for position in open_positions:
        r_open = float(position.r_open) if position.r_open is not None else None
        rows.append(
            {
                "status": "open",
                "symbol": position.symbol,
                "side": position.side,
                "units": position.units,
                "entry_price": position.entry_price,
                "exit_price": None,
                "stop_price": position.stop_price,
                "target_price": position.target_price,
                "opened_ts": position.opened_ts.isoformat(),
                "closed_ts": None,
                "pnl_net": round(float(position.unrealized or 0.0), 2),
                "r_multiple": round(r_open, 4) if r_open is not None else None,
                "exit_reason": "",
                "unrealized": round(float(position.unrealized or 0.0), 2),
                "r_open": round(r_open, 4) if r_open is not None else None,
            }
        )
    rows.sort(key=lambda item: item["opened_ts"])

    pnls = [float(trade.pnl_net or 0.0) for trade in closed]
    wins = [value for value in pnls if value > 0]
    losses = [value for value in pnls if value < 0]
    gross_profit = sum(wins)
    gross_loss = -sum(losses)
    r_values = [float(trade.r_multiple) for trade in closed if trade.r_multiple is not None]
    peak = 0.0
    drawdown = 0.0
    running = 0.0
    for value in pnls:
        running += value
        peak = max(peak, running)
        drawdown = max(drawdown, peak - running)
    initial = float(settings.risk.initial_capital)
    return {
        "available": True,
        "key": shadow_key(settings, start_at.isoformat(), end_at.isoformat(), directory, symbols),
        "start": start_at.isoformat(),
        "end": end_at.isoformat(),
        "symbols": symbols,
        "trades": len(closed),
        "open": len(open_positions),
        "net": round(sum(pnls), 2),
        "profit_factor": round(gross_profit / gross_loss, 3) if gross_loss > 0 else None,
        "win_rate": round(len(wins) / len(pnls), 4) if pnls else 0.0,
        "avg_r": round(sum(r_values) / len(r_values), 4) if r_values else 0.0,
        "max_drawdown": round(drawdown, 2),
        "max_drawdown_pct": round(drawdown / initial * 100.0, 2) if initial > 0 else 0.0,
        "equity": equity,
        "rows": rows,
        "note": NOTE,
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def cache_path(profile_dir: Path) -> Path:
    return Path(profile_dir) / CACHE_NAME


def load_cached(profile_dir: Path, key: str) -> dict[str, Any] | None:
    """The cached shadow for this key, or None when missing, bad or stale."""
    path = cache_path(profile_dir)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("key") != key:
        return None
    payload = data.get("payload")
    if not isinstance(payload, dict) or not payload.get("available"):
        return None
    return payload


def save_cached(profile_dir: Path, payload: dict[str, Any]) -> None:
    path = cache_path(profile_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps({"key": payload.get("key"), "payload": payload}, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(path)


def is_running(profile_dir: Path) -> bool:
    with _LOCK:
        return bool(_RUNNING.get(str(profile_dir)))


def start_shadow(
    settings: Any,
    profile_dir: Path,
    *,
    start: str = PAPER_GOAL_START,
    end: str | None = None,
    data_dir: Path | None = None,
    force: bool = False,
) -> bool:
    """Start the shadow in a background thread when the cache is missing or stale.

    Returns True when a new run started. A second call while one is running
    returns False, so the engine never runs two shadows at once.
    """
    symbols, directory, start_at, end_at = _window(settings, start, end, data_dir)
    if end_at is None or end_at <= start_at:
        return False
    key = shadow_key(settings, start_at.isoformat(), end_at.isoformat(), directory, symbols)
    folder = str(profile_dir)
    with _LOCK:
        if _RUNNING.get(folder):
            return False
        if not force and load_cached(profile_dir, key) is not None:
            return False
        _RUNNING[folder] = True

    def work() -> None:
        try:
            payload = run_shadow(settings, start=start, end=end_at.isoformat(), data_dir=directory)
            if payload.get("available"):
                save_cached(profile_dir, payload)
        except Exception:  # noqa: BLE001 - a failed shadow must not stop the app
            logger.exception("paper shadow failed")
        finally:
            with _LOCK:
                _RUNNING[folder] = False

    thread = threading.Thread(target=work, name="paper-shadow", daemon=True)
    thread.start()
    return True


def paper_shadow(
    settings: Any,
    profile_dir: Path,
    *,
    start: str = PAPER_GOAL_START,
    end: str | None = None,
) -> dict[str, Any]:
    """The cached shadow for these settings, or a small not-ready answer."""
    symbols, directory, start_at, end_at = _window(settings, start, end, None)
    if end_at is None or end_at <= start_at:
        return _not_ready(symbols, start_at, end_at, "no closed candles after the paper test start yet")
    key = shadow_key(settings, start_at.isoformat(), end_at.isoformat(), directory, symbols)
    cached = load_cached(profile_dir, key)
    if cached is not None:
        return {**cached, "computing": False, "cached": True}
    return {
        "available": False,
        "computing": is_running(profile_dir),
        "key": key,
        "start": start_at.isoformat(),
        "end": end_at.isoformat(),
        "symbols": symbols,
        "note": NOTE,
    }
