"""Read-only panels for the dashboard: strategy comparison and system alerts.

Both functions are pure reads: they never write to the engine, never place an
order and never touch the network. The comparison runs the same backtest
engine on the bundled seed dataset so the numbers share risk, fees and fills
with paper mode; the alert panel checks the live readiness, the feed record,
recent errors, drawdown and the alert delivery counters.
"""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .auto_preset import choose_auto_preset
from .brain import closed_summary
from .backtest import config_fingerprint, run_backtest
from .health import read_health
from .readiness import assess
from .stats import aggregate
from .strategy.registry import available, resolve_strategy

COMPARE_DATASET = Path("data") / "BTC_1m.csv"
COMPARE_MAX_POINTS = 48
DRAWDOWN_ALERT_PCT = 5.0
DRAWDOWN_CRITICAL_PCT = 10.0
RECENT_ERROR_WINDOW_MIN = 15
RECENT_ERROR_LIMIT = 50
HEALTH_STALE_S = 900.0
ALERT_HISTORY_KEY = "dashboard_alert_history_v1"
ALERT_HISTORY_MAX = 50
ALERT_HISTORY_RETURN = 10
ALERT_THRESHOLDS_KEY = "dashboard_alert_thresholds_v1"
DEFAULT_ALERT_THRESHOLDS = {
    "drawdown_alert_pct": DRAWDOWN_ALERT_PCT,
    "drawdown_critical_pct": DRAWDOWN_CRITICAL_PCT,
}
RISK_WINDOWS = ("24h", "7d", "all")
RISK_WINDOW_SECONDS = {"24h": 24 * 3600, "7d": 7 * 24 * 3600}

# The dashboard polls while it is open; a short cache keeps the endpoint cheap
# without hiding a changed config or a new dataset.
_COMPARE_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _sparkline(values: list[Any], max_points: int = COMPARE_MAX_POINTS) -> list[float]:
    curve = [number for number in (_finite(item) for item in values) if number is not None]
    if len(curve) <= max_points:
        return curve
    if max_points <= 1:
        return curve[:max_points]
    step = (len(curve) - 1) / (max_points - 1)
    picked = [curve[round(index * step)] for index in range(max_points)]
    picked[-1] = curve[-1]
    return picked


def _dataset_label(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.name


def strategy_comparison(
    settings: Any,
    *,
    dataset_path: str | Path | None = None,
    strategies: list[str] | None = None,
    root: Path | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Compare every installed strategy on one seed dataset, read-only.

    Rows with zero trades sort below rows that traded, and a row always carries
    the failing gates so a big expectancy cannot hide a failed check. Nothing is
    saved to the experiment ledger: this card is orientation, not selection.
    """
    from .gates import evaluate_gates

    if dataset_path is None:
        base = Path(root) if root is not None else Path.cwd()
        path = base / COMPARE_DATASET
    else:
        candidate = Path(dataset_path)
        path = candidate if candidate.is_absolute() else (Path(root or Path.cwd()) / candidate)
    if not path.is_file():
        raise ValueError("the comparison dataset is missing")
    if path.suffix.lower() != ".csv":
        raise ValueError("the comparison dataset must be a CSV")

    installed = available()
    wanted = list(strategies) if strategies else list(installed)
    unknown = [item for item in wanted if item not in installed]
    if unknown:
        raise ValueError(f"unknown strategies: {unknown}")
    if not wanted:
        raise ValueError("no strategies installed")

    stat = path.stat()
    cache_key = None
    if use_cache:
        cache_key = (
            str(path.resolve()),
            stat.st_mtime_ns,
            stat.st_size,
            config_fingerprint(settings),
            tuple(wanted),
        )
        cached = _COMPARE_CACHE.get(cache_key)
        if cached is not None:
            return cached

    initial = float(settings.risk.initial_capital)
    try:
        timezone_name = settings.instruments.template_for(settings.instruments.primary).timezone
    except (AttributeError, KeyError, ValueError):
        timezone_name = "UTC"

    # The seed dataset carries one symbol (the primary): a multi-symbol
    # profile is compared on its main coin so the other coins are not "empty".
    compare_settings = settings
    try:
        primary = settings.instruments.primary
        item = settings.instruments.by_symbol(primary)
        compare_settings = settings.model_copy(
            update={"instruments": settings.instruments.model_copy(update={"items": [item]})}
        )
    except (AttributeError, KeyError, ValueError):
        compare_settings = settings

    rows: list[dict[str, Any]] = []
    dataset_id = ""
    dataset_rows = None
    for strategy_id in wanted:
        try:
            result = run_backtest(compare_settings, path, resolve_strategy(strategy_id, None))
        except (ValueError, FileNotFoundError, KeyError) as error:
            rows.append(
                {
                    "strategy_id": strategy_id,
                    "strategy_version": "",
                    "active": strategy_id == settings.strategy.id,
                    "error": str(error)[:200],
                    "trades": 0,
                    "metrics": {},
                    "gates": {"verdict": "error", "failed": [], "not_measured": []},
                    "equity": [],
                }
            )
            continue
        dataset_id = result.dataset_id or dataset_id
        dataset_rows = result.diagnostics.get("rows", dataset_rows)
        stats = aggregate(result.trades, initial, timezone_name=timezone_name)
        report = evaluate_gates(stats, initial_capital=initial)
        metrics = result.metrics
        rows.append(
            {
                "strategy_id": result.strategy_id,
                "strategy_version": result.strategy_version,
                "active": result.strategy_id == settings.strategy.id,
                "trades": int(metrics.get("trades") or len(result.trades)),
                "metrics": {
                    key: _finite(metrics.get(key))
                    for key in (
                        "trades",
                        "win_rate",
                        "profit_factor",
                        "expectancy_r",
                        "max_drawdown",
                        "pnl_net",
                        "pnl_gross",
                        "fees",
                        "top5_share",
                    )
                },
                "gates": {
                    "verdict": report.verdict,
                    "failed": list(report.failed),
                    "not_measured": list(report.not_measured),
                },
                "equity": _sparkline(result.equity),
            }
        )

    rows.sort(
        key=lambda row: (
            row["trades"] > 0,
            (row["metrics"].get("expectancy_r") if row["metrics"] else None) or 0.0,
        ),
        reverse=True,
    )
    payload = {
        "dataset": {
            "name": path.name,
            "label": _dataset_label(path),
            "id": dataset_id,
            "rows": dataset_rows,
            "note": "seed dataset · same engine, fees and risk as paper · not a live result or a recommendation",
        },
        "active": settings.strategy.id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "rows": rows,
    }
    if cache_key is not None:
        _COMPARE_CACHE.clear()
        _COMPARE_CACHE[cache_key] = payload
    return payload


COMPARISON_CSV_COLUMNS = (
    "strategy_id",
    "active",
    "trades",
    "win_rate_pct",
    "expectancy_r",
    "max_drawdown",
    "pnl_net",
    "verdict",
    "failed_gates",
)


def _comparison_verdict(row: dict[str, Any]) -> str:
    if row.get("error"):
        return "error"
    gates = row.get("gates") or {}
    verdict = gates.get("verdict")
    if verdict:
        return str(verdict).lower()
    return "unchecked" if int(row.get("trades") or 0) > 0 else "no trades"


def comparison_csv(payload: dict[str, Any]) -> str:
    """The strategy comparison table as CSV with stable columns and order."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(COMPARISON_CSV_COLUMNS)
    for row in payload.get("rows") or []:
        metrics = row.get("metrics") or {}
        win_rate = _finite(metrics.get("win_rate"))
        expectancy = _finite(metrics.get("expectancy_r"))
        drawdown = _finite(metrics.get("max_drawdown"))
        pnl = _finite(metrics.get("pnl_net"))
        failed = (row.get("gates") or {}).get("failed") or []
        writer.writerow(
            [
                row.get("strategy_id", ""),
                "yes" if row.get("active") else "no",
                int(row.get("trades") or 0),
                "" if win_rate is None else f"{win_rate * 100:.2f}",
                "" if expectancy is None else expectancy,
                "" if drawdown is None else drawdown,
                "" if pnl is None else pnl,
                _comparison_verdict(row),
                " ".join(str(item) for item in failed),
            ]
        )
    return buffer.getvalue()


def comparison_json(payload: dict[str, Any]) -> str:
    """Canonical JSON export: sorted keys and fixed separators."""
    document = {"format": "ezur-bot.strategy-comparison.v1", **payload}
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def load_alert_thresholds(store: Any) -> dict[str, float]:
    """Saved drawdown alert thresholds, or the defaults when missing/invalid."""
    raw = None
    try:
        raw = store.kv_get(ALERT_THRESHOLDS_KEY) if store is not None else None
    except Exception:  # pragma: no cover - a broken store must not break the panel
        raw = None
    if isinstance(raw, dict):
        alert = _finite(raw.get("drawdown_alert_pct"))
        critical = _finite(raw.get("drawdown_critical_pct"))
        if (
            alert is not None
            and critical is not None
            and 0.0 < alert <= 50.0
            and 0.0 < critical <= 100.0
            and critical > alert
        ):
            return {
                "drawdown_alert_pct": round(alert, 2),
                "drawdown_critical_pct": round(critical, 2),
            }
    return dict(DEFAULT_ALERT_THRESHOLDS)


def save_alert_thresholds(store: Any, drawdown_alert_pct: Any, drawdown_critical_pct: Any) -> dict[str, float]:
    """Validate and persist the two drawdown thresholds used by alerts and risk."""
    alert = _finite(drawdown_alert_pct)
    critical = _finite(drawdown_critical_pct)
    if alert is None or critical is None:
        raise ValueError("thresholds must be finite numbers")
    if not 0.0 < alert <= 50.0:
        raise ValueError("drawdown alert must be between 0 and 50 percent")
    if not 0.0 < critical <= 100.0:
        raise ValueError("drawdown critical must be between 0 and 100 percent")
    if critical <= alert:
        raise ValueError("critical threshold must be above the alert threshold")
    saved = {
        "drawdown_alert_pct": round(alert, 2),
        "drawdown_critical_pct": round(critical, 2),
    }
    store.kv_set(ALERT_THRESHOLDS_KEY, saved)
    return saved


RISK_CURVE_MAX_POINTS = 64


def _sample_curve(points: list[dict[str, Any]], max_points: int) -> list[dict[str, Any]]:
    if len(points) <= max_points:
        return points
    if max_points <= 1:
        return points[:max_points]
    step = (len(points) - 1) / (max_points - 1)
    picked = [points[round(index * step)] for index in range(max_points)]
    picked[-1] = points[-1]
    return picked


def _drawdown_episodes(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Peak-to-trough underwater episodes, deepest first.

    An episode opens at a peak and closes when equity regains that peak, or
    stays open when the curve ends below it. Points without any loss are not
    episodes; duration and recovery are only set when both timestamps parse.
    """
    episodes: list[dict[str, Any]] = []
    peak_equity: float | None = None
    peak_ts: str | None = None
    peak_stamp: datetime | None = None
    trough_equity: float | None = None
    trough_ts: str | None = None
    trough_stamp: datetime | None = None
    worst = 0.0

    def close(recovered_at: str | None = None) -> None:
        nonlocal worst
        if peak_equity is None or trough_equity is None or worst <= 0:
            return
        recovered = recovered_at is not None
        recovered_stamp = _parse_ts(recovered_at) if recovered_at else None
        episodes.append(
            {
                "depth_pct": round(worst, 2),
                "peak_equity": round(peak_equity, 2),
                "trough_equity": round(trough_equity, 2),
                "peak_ts": peak_ts,
                "trough_ts": trough_ts,
                "recovered": recovered,
                "duration_s": (
                    round((trough_stamp - peak_stamp).total_seconds(), 1)
                    if trough_stamp is not None and peak_stamp is not None
                    else None
                ),
                "recovery_s": (
                    round((recovered_stamp - trough_stamp).total_seconds(), 1)
                    if recovered
                    and recovered_stamp is not None
                    and trough_stamp is not None
                    else None
                ),
            }
        )
        worst = 0.0

    for point in points:
        value = _finite(point.get("equity"))
        if value is None:
            continue
        stamp_text = point.get("ts") if isinstance(point.get("ts"), str) else None
        stamp = _parse_ts(stamp_text)
        if peak_equity is None or value >= peak_equity:
            close(recovered_at=stamp_text if peak_equity is not None else None)
            peak_equity = value
            peak_ts = stamp_text
            peak_stamp = stamp
            trough_equity = None
            trough_ts = None
            trough_stamp = None
            continue
        depth = (peak_equity - value) / peak_equity * 100.0 if peak_equity > 0 else 0.0
        if depth > worst or trough_equity is None:
            worst = max(worst, depth)
            trough_equity = value
            trough_ts = stamp_text
            trough_stamp = stamp
    close()
    episodes.sort(key=lambda item: (-item["depth_pct"], item["trough_ts"] or ""))
    return episodes


def risk_drawdown(
    engine: Any,
    store: Any,
    window: str = "all",
    now: datetime | None = None,
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Read-only risk and drawdown view for the dashboard.

    Uses the closed-equity curve plus the current engine state and configured
    limits. window cuts the curve to the last 24h or 7d and recomputes peak and
    drawdown inside that window; all keeps full history. Nothing is modified.
    """
    if window not in RISK_WINDOWS:
        raise ValueError(f"unknown risk window: {window}")
    thresholds = dict(thresholds) if thresholds is not None else load_alert_thresholds(store)
    alert_pct = float(thresholds["drawdown_alert_pct"])
    critical_pct = float(thresholds["drawdown_critical_pct"])
    moment = now or datetime.now(timezone.utc)
    cutoff = moment - timedelta(seconds=RISK_WINDOW_SECONDS[window]) if window != "all" else None
    cfg = engine.settings.risk
    initial = float(cfg.initial_capital or 0.0)
    state = engine.state
    day_stats = getattr(state, "day_stats", None)
    daily_pnl = float(getattr(day_stats, "pnl", 0.0) or 0.0)
    daily_trades = int(getattr(day_stats, "trades", 0) or 0)
    current_equity = _finite(getattr(state, "equity", None))
    open_risk = float(getattr(state, "open_risk", 0.0) or 0.0)
    status_engine = str(getattr(state, "status", "") or "")
    blocked = bool(getattr(state, "emergency", False) or getattr(state, "block_reason", None))

    try:
        curve = store.equity_curve(limit=1000) or []
    except Exception:  # pragma: no cover - a broken store must not break the panel
        curve = []
    points: list[dict[str, Any]] = []
    peak = initial if initial > 0 and cutoff is None else None
    worst_pct = 0.0
    worst_usd = 0.0
    for row in curve:
        value = _finite(row.get("equity"))
        if value is None:
            continue
        if cutoff is not None:
            stamp = _parse_ts(row.get("ts"))
            if stamp is None or stamp < cutoff:
                continue
        if peak is None:
            peak = value
        peak = max(peak, value)
        drawdown = ((value - peak) / peak * 100.0) if peak > 0 else 0.0
        worst_pct = max(worst_pct, abs(min(0.0, drawdown)))
        worst_usd = max(worst_usd, peak - value)
        points.append(
            {
                "ts": row.get("ts"),
                "equity": round(value, 2),
                "peak": round(peak, 2),
                "drawdown_pct": round(drawdown, 2),
            }
        )
    if current_equity is not None:
        if not points or abs(points[-1]["equity"] - current_equity) > 1e-9:
            if peak is None:
                peak = current_equity
            peak = max(peak, current_equity)
            drawdown = ((current_equity - peak) / peak * 100.0) if peak > 0 else 0.0
            worst_pct = max(worst_pct, abs(min(0.0, drawdown)))
            worst_usd = max(worst_usd, peak - current_equity)
            points.append(
                {
                    "ts": moment.isoformat(),
                    "equity": round(current_equity, 2),
                    "peak": round(peak, 2),
                    "drawdown_pct": round(drawdown, 2),
                }
            )
    current_dd = points[-1]["drawdown_pct"] if points else 0.0
    peak_equity = points[-1]["peak"] if points else (round(initial, 2) if initial else 0.0)
    latest_equity = points[-1]["equity"] if points else (round(current_equity, 2) if current_equity is not None else None)
    recovery_pct = 0.0
    if latest_equity is not None and latest_equity > 0 and peak_equity > latest_equity:
        recovery_pct = (peak_equity - latest_equity) / latest_equity * 100.0
    episode_points = points
    if cutoff is None and initial > 0 and points and points[0]["equity"] < initial:
        # The configured starting capital was the first peak even when the
        # stored curve begins below it; keep that peak in the episode math.
        episode_points = [{"ts": None, "equity": initial}] + points
    episodes = _drawdown_episodes(episode_points)

    daily_loss_limit = initial * float(cfg.max_daily_loss_pct or 0.0) / 100.0
    daily_loss_used = max(0.0, -daily_pnl)
    daily_loss_pct_used = (daily_loss_used / daily_loss_limit * 100.0) if daily_loss_limit > 0 else None
    max_trades = int(cfg.max_trades_per_day or 0)
    trades_pct_used = (daily_trades / max_trades * 100.0) if max_trades > 0 else None
    try:
        trades = store.all_trades(mode=getattr(engine, "mode", "paper")) or []
    except Exception:  # pragma: no cover
        trades = []
    try:
        auto = choose_auto_preset(
            closed_summary(engine.stats()),
            initial_capital=initial,
            r_values=[getattr(trade, "r_multiple", 0.0) for trade in trades],
            base_risk=float(getattr(engine, "base_risk", cfg.risk_per_trade_pct)),
            base_trades=int(getattr(engine, "base_trades", cfg.max_trades_per_day)),
            base_daily_loss=float(getattr(engine, "base_daily_loss", cfg.max_daily_loss_pct)),
        )
    except Exception:  # pragma: no cover
        auto = None
    if worst_pct >= critical_pct or (daily_loss_pct_used is not None and daily_loss_pct_used >= 100.0):
        status = "critical"
    elif worst_pct >= alert_pct or (daily_loss_pct_used is not None and daily_loss_pct_used >= 80.0) or blocked:
        status = "attention"
    else:
        status = "ok"
    return {
        "status": status,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": getattr(engine, "mode", None),
        "engine_status": status_engine,
        "blocked": blocked,
        "points": len(points),
        "equity": latest_equity,
        "peak_equity": peak_equity,
        "current_drawdown_pct": round(float(current_dd), 2),
        "max_drawdown_pct": round(worst_pct, 2),
        "max_drawdown_usd": round(worst_usd, 2),
        "recovery_pct": round(recovery_pct, 2),
        "underwater": bool(latest_equity is not None and peak_equity > latest_equity),
        "worst_periods": episodes[:3],
        "drawdown_alert_pct": alert_pct,
        "drawdown_critical_pct": critical_pct,
        "window": window,
        "windows": list(RISK_WINDOWS),
        "range_start": cutoff.isoformat() if cutoff is not None else None,
        "thresholds": {"drawdown_alert_pct": alert_pct, "drawdown_critical_pct": critical_pct},
        "curve": _sample_curve(points, RISK_CURVE_MAX_POINTS),
        "risk": {
            "equity": None if current_equity is None else round(current_equity, 2),
            "open_risk": round(open_risk, 2),
            "open_risk_pct": round(open_risk / current_equity * 100.0, 2) if current_equity else None,
            "daily_pnl": round(daily_pnl, 2),
            "daily_trades": daily_trades,
            "daily_loss_limit": round(daily_loss_limit, 2),
            "daily_loss_used": round(daily_loss_used, 2),
            "daily_loss_pct_used": None if daily_loss_pct_used is None else round(daily_loss_pct_used, 1),
            "trades_pct_used": None if trades_pct_used is None else round(trades_pct_used, 1),
            "risk_per_trade_pct": float(cfg.risk_per_trade_pct),
            "max_daily_loss_pct": float(cfg.max_daily_loss_pct),
            "max_trades_per_day": max_trades,
            "max_drawdown_limit_pct": float(getattr(cfg, "max_drawdown_pct", 0.0) or 0.0),
            "initial_capital": initial,
            "consecutive_losses": int(getattr(day_stats, "consecutive_losses", 0) or 0),
            "no_trade_after_consecutive_losses": int(getattr(cfg, "no_trade_after_consecutive_losses", 0) or 0),
        },
        "auto_preset": auto,
        "note": "paper/realized equity curve · read-only · not a live order or a recommendation",
    }


RISK_CSV_COLUMNS = ("ts", "equity", "peak", "drawdown_pct")


def risk_csv(payload: dict[str, Any]) -> str:
    """Underwater curve rows for the selected risk window as CSV."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(RISK_CSV_COLUMNS)
    for point in payload.get("curve") or []:
        writer.writerow(
            [
                point.get("ts") or "",
                "" if point.get("equity") is None else point.get("equity"),
                "" if point.get("peak") is None else point.get("peak"),
                "" if point.get("drawdown_pct") is None else point.get("drawdown_pct"),
            ]
        )
    return buffer.getvalue()


def risk_json(payload: dict[str, Any]) -> str:
    """Canonical JSON export of the risk and drawdown view."""
    document = {"format": "ezur-bot.risk-drawdown.v1", **payload}
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"


def _parse_ts(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def feed_health_payload(path: str | Path | None, now: datetime | None = None) -> dict[str, Any] | None:
    """Same live-age rule as /health/feed, usable from the alert panel."""
    if path is None:
        return None
    payload = read_health(Path(path))
    if payload is None:
        return None
    moment = now or datetime.now(timezone.utc)
    updated = _parse_ts(payload.get("updated_at"))
    if updated is None:
        return payload
    age_s = max(0.0, (moment - updated).total_seconds())
    payload = dict(payload)
    payload["record_age_s"] = round(age_s, 1)
    if age_s >= HEALTH_STALE_S and payload.get("status") in {"ok", "starting"}:
        payload["status"] = "stale"
    return payload


def load_alert_history(store: Any) -> list[dict[str, Any]]:
    """Read the saved alert history, newest first.

    A broken or foreign value in the kv table is treated as an empty history:
    the alert card must never fail because of its own bookkeeping.
    """
    try:
        raw = store.kv_get(ALERT_HISTORY_KEY)
    except Exception:  # pragma: no cover - a broken store must not break the panel
        return []
    if not isinstance(raw, list):
        return []
    history: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        alert_id = item.get("id")
        if not isinstance(alert_id, str) or not alert_id:
            continue
        history.append(
            {
                "id": alert_id[:80],
                "severity": "critical" if item.get("severity") == "critical" else "warning",
                "title": str(item.get("title") or alert_id)[:120],
                "detail": str(item.get("detail") or "")[:240],
                "first_seen": item.get("first_seen") if isinstance(item.get("first_seen"), str) else None,
                "last_seen": item.get("last_seen") if isinstance(item.get("last_seen"), str) else None,
                "resolved_at": item.get("resolved_at") if isinstance(item.get("resolved_at"), str) else None,
                "acked_at": item.get("acked_at") if isinstance(item.get("acked_at"), str) else None,
                "count": max(1, int(item.get("count") or 1)),
            }
        )
    return history[:ALERT_HISTORY_MAX]


def record_alert_history(store: Any, payload: dict[str, Any], now: datetime | None = None) -> list[dict[str, Any]]:
    """Update the saved alert history with one snapshot of the active alerts.

    An alert that stays active keeps one entry (first_seen, count 1) and keeps
    its acknowledgement; when it disappears the entry closes with resolved_at;
    if it comes back later it opens a new entry. Only the newest entries are
    kept. Active alerts in ``payload`` get ``acked`` set from the newest open
    entry so the card can show it.
    """
    moment = now or datetime.now(timezone.utc)
    stamp = moment.isoformat()
    history = load_alert_history(store)
    active: dict[str, dict[str, Any]] = {}
    for alert in payload.get("alerts") or []:
        if isinstance(alert, dict) and isinstance(alert.get("id"), str) and alert["id"]:
            active[alert["id"]] = alert

    for entry in history:
        if entry.get("resolved_at") is None and entry["id"] not in active:
            entry["resolved_at"] = stamp

    for alert_id, alert in active.items():
        open_entry = next(
            (entry for entry in history if entry["id"] == alert_id and entry.get("resolved_at") is None),
            None,
        )
        if open_entry is None:
            open_entry = {
                "id": alert_id,
                "severity": "critical" if alert.get("severity") == "critical" else "warning",
                "title": str(alert.get("title") or alert_id)[:120],
                "detail": str(alert.get("detail") or "")[:240],
                "first_seen": stamp,
                "last_seen": stamp,
                "resolved_at": None,
                "acked_at": None,
                "count": 1,
            }
            history.insert(0, open_entry)
        else:
            open_entry["severity"] = "critical" if alert.get("severity") == "critical" else "warning"
            open_entry["title"] = str(alert.get("title") or alert_id)[:120]
            open_entry["detail"] = str(alert.get("detail") or "")[:240]
            open_entry["last_seen"] = stamp
        alert["acked"] = bool(open_entry.get("acked_at"))

    history = history[:ALERT_HISTORY_MAX]
    try:
        store.kv_set(ALERT_HISTORY_KEY, history)
    except Exception:  # pragma: no cover
        pass
    return history


def acknowledge_alerts(store: Any, alert_id: str | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Acknowledge one open alert, or every open alert when id is None.

    The alert stays active and visible: acknowledgement is a quiet note for the
    operator, not a way to hide a fault. Returns how many entries changed.
    """
    moment = now or datetime.now(timezone.utc)
    stamp = moment.isoformat()
    wanted = (alert_id or "").strip() or None
    history = load_alert_history(store)
    changed = 0
    for entry in history:
        if entry.get("resolved_at") is not None or entry.get("acked_at") is not None:
            continue
        if wanted is not None and entry["id"] != wanted:
            continue
        entry["acked_at"] = stamp
        changed += 1
    if changed:
        try:
            store.kv_set(ALERT_HISTORY_KEY, history)
        except Exception:  # pragma: no cover
            pass
    return {"acked": changed, "id": wanted or "all", "acked_at": stamp if changed else None}


def _alert(alert_id: str, severity: str, title: str, detail: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": alert_id,
        "severity": severity,
        "title": title,
        "detail": detail,
        **extra,
    }


def build_system_alerts(
    engine: Any,
    store: Any,
    *,
    notifier: Any = None,
    health_path: str | Path | None = None,
    now: datetime | None = None,
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Short, plain-language list of what is broken right now.

    A deliberately paused or stopped engine is not an incident; the hero card
    already shows that state. Only faults become alerts: engine error or
    startup block, stale heartbeat/feed while running, stale/unhealthy feed
    record, recent error events, drawdown above the threshold and failed alert
    deliveries.
    """
    moment = now or datetime.now(timezone.utc)
    thresholds = dict(thresholds) if thresholds is not None else load_alert_thresholds(store)
    alert_pct = float(thresholds["drawdown_alert_pct"])
    critical_pct = float(thresholds["drawdown_critical_pct"])
    state = getattr(engine, "state", None)
    status = getattr(state, "status", None)
    ready = assess(engine, store, now=moment)
    alerts: list[dict[str, Any]] = []

    if status == "error":
        detail = (
            getattr(state, "last_error", None)
            or (ready.get("startup_block") or {}).get("message")
            or "the engine reported an error"
        )
        alerts.append(_alert("engine_error", "critical", "engine error", str(detail)[:240]))

    if ready.get("startup_block") is not None:
        message = str(ready["startup_block"].get("message") or ready["startup_block"].get("code") or "startup blocked")
        alerts.append(_alert("startup_blocked", "critical", "engine startup blocked", message[:240]))

    if status == "running":
        reasons = set(ready.get("reasons") or [])
        if "heartbeat_missing" in reasons:
            alerts.append(
                _alert(
                    "heartbeat_missing",
                    "critical",
                    "engine heartbeat missing",
                    "the engine loop has not written a heartbeat yet",
                )
            )
        if "heartbeat_stale" in reasons:
            alerts.append(
                _alert(
                    "heartbeat_stale",
                    "critical",
                    "engine heartbeat stale",
                    f"no heartbeat for {ready.get('heartbeat_age_s')} s",
                    value=ready.get("heartbeat_age_s"),
                )
            )
        if "feed_no_data" in reasons:
            alerts.append(
                _alert(
                    "feed_no_data",
                    "critical",
                    "market feed has no data",
                    "the feed did not deliver the first live candle in time",
                )
            )
        if "feed_stale" in reasons:
            alerts.append(
                _alert(
                    "feed_stale",
                    "critical",
                    "market feed stale",
                    f"no new candle for {ready.get('last_bar_age_s')} s",
                    value=ready.get("last_bar_age_s"),
                )
            )

    feed = feed_health_payload(health_path, now=moment)
    if feed is not None:
        feed_status = str(feed.get("status") or "unknown")
        if feed_status in {"error", "degraded", "stale"}:
            severity = "critical" if feed_status == "error" else "warning"
            reason = (
                feed.get("last_error")
                or (f"feed record is {feed_status}" if feed_status != "stale" else f"feed record has not updated for {feed.get('record_age_s', 0)} s")
            )
            alerts.append(
                _alert(
                    "feed_record_" + feed_status,
                    severity,
                    f"feed {feed_status}",
                    str(reason)[:240],
                    value=feed.get("record_age_s"),
                )
            )
        errors = int(feed.get("consecutive_errors") or 0)
        if errors >= 3:
            alerts.append(
                _alert(
                    "feed_errors",
                    "warning",
                    "repeated feed errors",
                    f"{errors} consecutive poll errors · {feed.get('last_error') or 'see feed log'}",
                    value=errors,
                )
            )

    recent_errors = 0
    last_error_message = ""
    try:
        events = store.list_events(limit=RECENT_ERROR_LIMIT, level="error")
    except Exception:  # pragma: no cover - a broken log must not break the panel
        events = []
    for event in events:
        stamp = _parse_ts(event.get("ts"))
        if stamp is None:
            continue
        age_min = (moment - stamp).total_seconds() / 60.0
        if 0.0 <= age_min <= RECENT_ERROR_WINDOW_MIN:
            recent_errors += 1
            if not last_error_message:
                last_error_message = str(event.get("message") or "")
    if recent_errors:
        alerts.append(
            _alert(
                "recent_errors",
                "critical" if recent_errors >= 3 else "warning",
                "recent engine errors",
                f"{recent_errors} error event(s) in the last {RECENT_ERROR_WINDOW_MIN} min"
                + (f" · {last_error_message[:160]}" if last_error_message else ""),
                value=recent_errors,
            )
        )

    drawdown_pct: float | None = None
    try:
        curve = store.equity_curve(limit=1000)
    except Exception:  # pragma: no cover
        curve = []
    values = [number for number in (_finite(row.get("equity")) for row in curve) if number is not None]
    if values:
        peak = values[0]
        worst = 0.0
        for value in values:
            peak = max(peak, value)
            if peak > 0:
                worst = max(worst, (peak - value) / peak * 100.0)
        drawdown_pct = round(worst, 2)
        if worst >= alert_pct:
            alerts.append(
                _alert(
                    "drawdown",
                    "critical" if worst >= critical_pct else "warning",
                    "drawdown above limit",
                    f"equity is {worst:.2f}% below its peak",
                    value=round(worst, 2),
                )
            )

    notifier_failed = 0
    notifier_dropped = 0
    if notifier is not None:
        try:
            counters = notifier.snapshot()
        except Exception:  # pragma: no cover
            counters = {}
        notifier_failed = int(counters.get("failed") or 0)
        notifier_dropped = int(counters.get("dropped") or 0)
        if notifier_failed or notifier_dropped:
            alerts.append(
                _alert(
                    "alert_delivery",
                    "warning",
                    "alert delivery failing",
                    f"{notifier_failed} failed · {notifier_dropped} dropped",
                    value=notifier_failed + notifier_dropped,
                )
            )

    order = {"critical": 0, "warning": 1}
    alerts.sort(key=lambda item: order.get(item["severity"], 2))
    critical = sum(1 for item in alerts if item["severity"] == "critical")
    overall = "critical" if critical else ("attention" if alerts else "ok")
    return {
        "status": overall,
        "summary": "all systems normal" if not alerts else f"{len(alerts)} active alert{'s' if len(alerts) != 1 else ''}",
        "checked_at": moment.isoformat(),
        "alerts": alerts,
        "checks": {
            "engine_status": status,
            "engine_mode": getattr(engine, "mode", None),
            "ready": bool(ready.get("ready")),
            "ready_reasons": list(ready.get("reasons") or []),
            "last_bar_age_s": ready.get("last_bar_age_s"),
            "feed_status": (feed or {}).get("status"),
            "feed_record_age_s": (feed or {}).get("record_age_s"),
            "recent_errors": recent_errors,
            "recent_error_window_min": RECENT_ERROR_WINDOW_MIN,
            "drawdown_pct": drawdown_pct,
            "drawdown_alert_pct": alert_pct,
            "drawdown_critical_pct": critical_pct,
            "notifier_failed": notifier_failed,
            "notifier_dropped": notifier_dropped,
        },
        "thresholds": {"drawdown_alert_pct": alert_pct, "drawdown_critical_pct": critical_pct},
    }
