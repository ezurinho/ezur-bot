"""Paper replay: the same rules and costs on the 2026 candles.

The forward paper test (``server/paper_goal.py``) waits for live trades. At
about 140 trades a year, 40 closed trades take months. This module replays the
same strategy, risk, portfolio construction, brake and costs on the most recent
closed candles before the sealed holdout (2026-01-01 to 2026-12-01) with the
real portfolio engine, and scores the replay with the same 40-trade paper goal.

It is a replay, not a promise. The 2026 candles are in-sample for the strategy
params, so the replay says what the rules did on that year, not what they will
do next. The forward test stays the gate. The replay never touches the live
book, the holdout window or real money.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPLAY_START = "2026-01-01T00:00:00+00:00"
REPLAY_END = "2026-12-01T00:00:00+00:00"
CACHE_NAME = "paper_replay.json"
NOTE = (
    "Paper replay: the same rules and costs on 2026 candles, before the sealed "
    "holdout. In-sample, not a promise. The forward test stays the gate."
)

logger = logging.getLogger(__name__)
_LOCK = threading.Lock()
_RUNNING: dict[str, bool] = {}


def replay_key(
    settings: Any,
    start: str = REPLAY_START,
    end: str = REPLAY_END,
) -> str:
    """Hash of the settings that change the replay, plus the window."""
    parts = {
        "strategy": settings.strategy.model_dump(mode="json"),
        "risk": settings.risk.model_dump(mode="json"),
        "portfolio": settings.portfolio.model_dump(mode="json"),
        "execution": settings.execution.model_dump(mode="json"),
        "instruments": settings.instruments.model_dump(mode="json"),
        "start": start,
        "end": end,
    }
    raw = json.dumps(parts, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def replay_data_dir() -> Path:
    """The folder with the 4h coin files, in source and in the exe."""
    from .paths import app_dir, bundle_dir

    for base in (app_dir(), bundle_dir()):
        candidate = base / "data" / "okx"
        if candidate.is_dir():
            return candidate
    return app_dir() / "data" / "okx"


def run_replay(
    settings: Any,
    *,
    start: str = REPLAY_START,
    end: str = REPLAY_END,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    """Run the portfolio engine on the replay window and score the goal."""
    from .backtest import run_portfolio_backtest
    from .paper_goal import paper_goal
    from .portfolio_engine import portfolio_symbols

    start_at = datetime.fromisoformat(start)
    end_at = datetime.fromisoformat(end)
    symbols = portfolio_symbols(settings)
    directory = Path(data_dir) if data_dir is not None else replay_data_dir()
    result = run_portfolio_backtest(
        settings,
        directory,
        symbols,
        start=start_at,
        end=end_at,
    )
    trades = list(result.trades)
    rows: list[dict[str, Any]] = []
    for trade in trades:
        row = trade.model_dump(mode="json") if hasattr(trade, "model_dump") else dict(trade)
        row["mode"] = "paper"
        rows.append(row)
    goal = paper_goal(rows, start=start_at, now=end_at)
    years: dict[str, float] = {}
    for trade in trades:
        key = str(trade.closed_ts.year)
        years[key] = round(years.get(key, 0.0) + float(trade.pnl_net), 2)
    metrics = result.metrics or {}
    initial = float(settings.risk.initial_capital)
    drawdown = float(metrics.get("max_drawdown", 0.0))
    return {
        "available": True,
        "key": replay_key(settings, start, end),
        "window": {"start": start, "end": end},
        "symbols": symbols,
        "trades": len(trades),
        "net": round(float(metrics.get("pnl_net", sum(float(t.pnl_net) for t in trades))), 2),
        "return_pct": round(float(metrics.get("pnl_net", 0.0)) / initial * 100.0, 2) if initial > 0 else 0.0,
        "profit_factor": round(float(metrics.get("profit_factor", 0.0)), 3),
        "win_rate": round(float(metrics.get("win_rate", 0.0)), 4),
        "max_drawdown": round(drawdown, 2),
        "max_drawdown_pct": round(drawdown / initial * 100.0, 2) if initial > 0 else 0.0,
        "fees": round(sum(float(t.fees) for t in trades), 2),
        "funding": round(sum(float(t.funding) for t in trades), 2),
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
        "goal": goal,
        "note": NOTE,
        "computed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def cache_path(profile_dir: Path) -> Path:
    return Path(profile_dir) / CACHE_NAME


def load_cached(profile_dir: Path, key: str) -> dict[str, Any] | None:
    """The cached replay for this key, or None when missing, bad or stale."""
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


def start_replay(
    settings: Any,
    profile_dir: Path,
    *,
    start: str = REPLAY_START,
    end: str = REPLAY_END,
    data_dir: Path | None = None,
    force: bool = False,
) -> bool:
    """Start the replay in a background thread when the cache is missing or stale.

    Returns True when a new run started. A second call while one is running
    returns False, so the engine never runs two replays at once.
    """
    key = replay_key(settings, start, end)
    folder = str(profile_dir)
    with _LOCK:
        if _RUNNING.get(folder):
            return False
        if not force and load_cached(profile_dir, key) is not None:
            return False
        _RUNNING[folder] = True

    def work() -> None:
        try:
            payload = run_replay(settings, start=start, end=end, data_dir=data_dir)
            save_cached(profile_dir, payload)
        except Exception:  # noqa: BLE001 - a failed replay must not stop the app
            logger.exception("paper replay failed")
        finally:
            with _LOCK:
                _RUNNING[folder] = False

    thread = threading.Thread(target=work, name="paper-replay", daemon=True)
    thread.start()
    return True


def paper_replay(
    settings: Any,
    profile_dir: Path,
    *,
    start: str = REPLAY_START,
    end: str = REPLAY_END,
) -> dict[str, Any]:
    """The cached replay for these settings, or a small not-ready answer."""
    key = replay_key(settings, start, end)
    cached = load_cached(profile_dir, key)
    if cached is not None:
        return {**cached, "computing": False, "cached": True}
    return {
        "available": False,
        "computing": is_running(profile_dir),
        "key": key,
        "window": {"start": start, "end": end},
        "note": NOTE,
    }
