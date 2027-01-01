"""REST and WebSocket API.

The API is a thin layer over the engine: it validates input, delegates, and
never computes trading state itself.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .auto_preset import choose_auto_preset, preset_patch
from .config import Settings, apply_settings, save_settings
from .journal_insights import (
    JOURNAL_TAG_MAX,
    JOURNAL_TAGS_MAX,
    build_journal_digest,
    build_journal_insights,
    journal_markdown,
    month_bounds,
    month_calendar,
    normalize_tag,
    parse_month,
)
from .holdout import (
    HoldoutSealed,
    assert_no_compare,
    consume_study,
    fail_study,
    overlaps_holdout,
    status as holdout_status,
)
from .monte_carlo import (
    DEFAULT_BLOCK,
    DEFAULT_LOT_SIZE,
    DEFAULT_RUIN_PCT,
    DEFAULT_RUNS,
    DEFAULT_SEED,
    MAX_BLOCK,
    MAX_HORIZON,
    MAX_LOT_SIZE,
    MAX_RUNS,
    MAX_SEED,
    build_monte_carlo,
)
from .month_review import build_month_review, month_review_markdown, previous_month
from .promotion import effective_settings_and_verdict
from .walkforward import grid_combinations, parse_grid, run_walk_forward
from .stats_export import summary_csv
from .streaks import build_streak_summary
from .ratios import build_ratio_summary
from .replay import build_trade_replay
from . import risk_sizing
from .capture import build_capture_summary
from .benchmark import build_benchmark
from .cost_stress import build_cost_stress
from .exit_report import build_exit_summary
from .excursions import build_excursion_summary
from .market.csv_data import validate_dataset
from .models import Bar, DayStats
from .gates import evaluate_gates
from .stats import aggregate
from .strategy.registry import available, resolve_strategy, strategy_schema

router = APIRouter(prefix="/api")

MAX_WALK_FORWARD_COMBINATIONS = 12


class EventHub:
    """One queue per connected client. A slow client never blocks the engine."""

    def __init__(self) -> None:
        self.queues: set[asyncio.Queue[dict[str, Any]]] = set()

    def register(self) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self.queues.add(queue)
        return queue

    def unregister(self, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self.queues.discard(queue)

    async def broadcast(self, payload: dict[str, Any]) -> None:
        for queue in list(self.queues):
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                pass


def _engine(request: Request):
    return request.app.state.engine


def _store(request: Request):
    return request.app.state.store


def _refresh_promotion(request: Request, engine: Any) -> None:
    """Recalculates the door when saving the profile, without waiting for boot."""
    builder = getattr(engine, "builder", None)
    if builder is None:
        return
    from .paper import promotion_state

    builder.promotion = promotion_state(Path(request.app.state.config_path).parent)


def _rebuild_notifier(request: Request, engine, alerts) -> None:
    from .alerts import build_notifier
    from .env import env

    previous = getattr(request.app.state, "notifier", None)
    if previous is not None:
        previous.close()
    notifier = build_notifier(
        alerts,
        url_override=env("ALERT_WEBHOOK_URL"),
        on_failure=lambda reason: _store(request).insert_event(
            "warn", "alerts", reason
        ),
    )
    request.app.state.notifier = notifier
    engine.notifier = notifier


async def _backtest_slot(request: Request):
    """A single heavy CPU run at a time; the others wait their turn."""
    lock = request.app.state.backtest_lock
    async with lock:
        yield


def _holdout_response(error: HoldoutSealed) -> JSONResponse:
    """Structured error: The client does not have to parse the message."""
    headers = {}
    if error.incident_id:
        headers["X-Holdout-Incident"] = error.incident_id
    return JSONResponse(
        status_code=error.status_code,
        content=error.as_dict(),
        headers=headers,
    )


class ConfigPatch(BaseModel):
    patch: dict[str, Any] = Field(default_factory=dict)


class PresetRequest(BaseModel):
    id: str


class ValidateRequest(BaseModel):
    path: str


class ResetStatsRequest(BaseModel):
    include_backtests: bool = False


class JournalRequest(BaseModel):
    note: str = ""
    tags: list[str] = Field(default_factory=list)


class JournalTagRenameRequest(BaseModel):
    """`from` is a Python keyword, so the field carries the JSON name as an alias."""

    from_: str = Field(alias="from")
    to: str

    model_config = {"populate_by_name": True}


JOURNAL_NOTE_MAX = 600


def _clean_journal(body: JournalRequest) -> tuple[str, list[str]]:
    """Trim and validate a journal entry. A bad tag is an error, not silent data loss."""
    note = body.note.strip()
    if len(note) > JOURNAL_NOTE_MAX:
        raise HTTPException(
            status_code=422,
            detail=f"note is too long (max {JOURNAL_NOTE_MAX} characters)",
        )
    tags: list[str] = []
    for raw in body.tags:
        tag = str(raw).strip().lower()
        if not tag:
            continue
        if len(tag) > JOURNAL_TAG_MAX:
            raise HTTPException(
                status_code=422,
                detail=f"tags are at most {JOURNAL_TAG_MAX} characters",
            )
        if tag not in tags:
            tags.append(tag)
    if len(tags) > JOURNAL_TAGS_MAX:
        raise HTTPException(
            status_code=422,
            detail=f"at most {JOURNAL_TAGS_MAX} tags per trade",
        )
    return note, tags


class BacktestRequest(BaseModel):
    dataset_path: str
    save: bool = True
    stress: bool = True
    run_group: str | None = None
    # The window is part of the experiment: the same CSV can contain years and
    # a backtest of 2025 should not drag 2026 just because it is in the file.
    start: str | None = None
    end: str | None = None


def _day_bound(value: str | None, field: str) -> datetime | None:
    """Converts YYYY-MM-DD to midnight UTC; The cut is exclusive."""
    if value is None or not value.strip():
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise HTTPException(
            status_code=422, detail=f"{field}must be a date YYYY-MM-DD"
        ) from error
    return datetime(parsed.year, parsed.month, parsed.day, tzinfo=timezone.utc)


def _trade_bound(value: str | None, field: str, end: bool) -> str | None:
    """Turns a day or an ISO timestamp into a stored trade boundary.

    A date-only ``end`` used to compare against the start of that day, so a
    trade closed at noon was left out of its own day. The end boundary is the
    last microsecond of the day.
    """
    if value is None or not value.strip():
        return None
    text = value.strip()
    try:
        if len(text) == 10:
            day = date.fromisoformat(text)
            stamp = datetime.combine(
                day,
                datetime.max.timetz() if end else datetime.min.timetz(),
                tzinfo=timezone.utc,
            )
            return stamp.isoformat()
        return datetime.fromisoformat(text).isoformat()
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=f"{field} must be a date YYYY-MM-DD or an ISO timestamp",
        ) from error


class CompareRequest(BaseModel):
    dataset_path: str
    strategies: list[str] | None = None
    save: bool = False
    run_group: str | None = None


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    supervisor = getattr(request.app.state, "supervisor", None)
    if supervisor is not None:
        supervisor.note_heartbeat()
    """Is the process still alive... and the engine?

    A ``200 ok`` that only tests that FastAPI responds is the kind of health that
    reassures without informing. Here is also the engine beat: condition, age
    of the last candle and if there is feed hooked."""
    from . import __version__

    payload: dict[str, Any] = {"status": "ok", "version": __version__}
    # The book this process serves: the exe and the browser must show the same.
    db_path = getattr(request.app.state, "db_path", None)
    if db_path is not None:
        payload["storage"] = {"db": str(db_path), "pid": os.getpid()}
    engine = getattr(request.app.state, "engine", None)
    if engine is None:
        return payload
    last_ts = getattr(engine.state, "last_bar_ts", None)
    age: float | None = None
    if isinstance(last_ts, datetime):
        aware = last_ts if last_ts.tzinfo else last_ts.replace(tzinfo=timezone.utc)
        age = max(0.0, (datetime.now(timezone.utc) - aware).total_seconds())
    payload["engine"] = {
        "status": engine.state.status,
        "mode": engine.mode,
        "feed": getattr(getattr(engine, "feed", None), "name", None),
        "last_bar_age_s": None if age is None else round(age, 1),
        "session": getattr(engine.state, "session", None),
    }
    return payload


@router.get("/strategies/comparison")
def get_strategy_comparison(request: Request) -> dict[str, Any]:
    """Read-only comparison of installed strategies on the bundled seed dataset."""
    from .dashboard_panels import strategy_comparison
    from .paths import app_dir

    engine = _engine(request)
    try:
        return strategy_comparison(engine.settings, root=Path(app_dir()))
    except ValueError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.get("/strategies/comparison/export")
def export_strategy_comparison(
    request: Request,
    format: str = Query("csv", pattern="^(csv|json)$"),
) -> PlainTextResponse:
    """Download the strategy comparison table as CSV or canonical JSON."""
    from .dashboard_panels import comparison_csv, comparison_json, strategy_comparison
    from .paths import app_dir

    engine = _engine(request)
    try:
        payload = strategy_comparison(engine.settings, root=Path(app_dir()))
    except ValueError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    stamp = date.today().isoformat()
    if format == "json":
        body = comparison_json(payload)
        media = "application/json"
    else:
        body = comparison_csv(payload)
        media = "text/csv; charset=utf-8"
    return PlainTextResponse(
        body,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="strategy-comparison-{stamp}.{format}"'
        },
    )


@router.get("/dashboard/risk")
def get_dashboard_risk(
    request: Request,
    window: str = Query("all", pattern="^(24h|7d|all)$"),
) -> dict[str, Any]:
    """Risk limits, usage and the underwater drawdown curve from paper equity."""
    from .dashboard_panels import risk_drawdown

    try:
        return risk_drawdown(_engine(request), _store(request), window=window)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@router.get("/dashboard/risk/export")
def export_dashboard_risk(
    request: Request,
    format: str = Query("csv", pattern="^(csv|json)$"),
    window: str = Query("all", pattern="^(24h|7d|all)$"),
) -> PlainTextResponse:
    """Download the selected risk window curve as CSV or canonical JSON."""
    from .dashboard_panels import risk_csv, risk_drawdown, risk_json

    try:
        payload = risk_drawdown(_engine(request), _store(request), window=window)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    stamp = date.today().isoformat()
    if format == "json":
        body = risk_json(payload)
        media = "application/json"
    else:
        body = risk_csv(payload)
        media = "text/csv; charset=utf-8"
    return PlainTextResponse(
        body,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="risk-drawdown-{window}-{stamp}.{format}"'
        },
    )


@router.get("/dashboard/alerts")
def get_dashboard_alerts(request: Request) -> dict[str, Any]:
    """Plain-language system faults for the dashboard: feed, engine, errors, drawdown, alerts."""
    from .dashboard_panels import (
        ALERT_HISTORY_RETURN,
        build_system_alerts,
        record_alert_history,
    )

    store = _store(request)
    payload = build_system_alerts(
        _engine(request),
        store,
        notifier=getattr(request.app.state, "notifier", None),
        health_path=getattr(request.app.state, "health_path", None),
    )
    history = record_alert_history(store, payload)
    payload["history"] = history[:ALERT_HISTORY_RETURN]
    return payload


class DashboardAlertAck(BaseModel):
    id: str | None = Field(default=None, max_length=80)


@router.post("/dashboard/alerts/ack")
def post_dashboard_alert_ack(
    body: DashboardAlertAck, request: Request
) -> dict[str, Any]:
    """Acknowledge one open alert (or all when id is omitted); never hides faults."""
    from .dashboard_panels import acknowledge_alerts

    return acknowledge_alerts(_store(request), body.id)


class DashboardAlertThresholds(BaseModel):
    drawdown_alert_pct: float
    drawdown_critical_pct: float


@router.post("/dashboard/alerts/thresholds")
def post_dashboard_alert_thresholds(
    body: DashboardAlertThresholds, request: Request
) -> dict[str, Any]:
    """Save the drawdown alert/critical thresholds used by alerts and the risk panel."""
    from .dashboard_panels import save_alert_thresholds

    try:
        saved = save_alert_thresholds(
            _store(request), body.drawdown_alert_pct, body.drawdown_critical_pct
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"saved": True, "thresholds": saved}


@router.get("/holdout/status")
def get_holdout_status() -> dict[str, Any]:
    """Read only: does not authorize, does not consume and does not expose data from the section."""
    return holdout_status()


@router.get("/ready")
def ready(request: Request) -> JSONResponse:
    """Operational readiness: engine running, fresh heartbeat and feed."""
    from .readiness import assess

    engine = _engine(request)
    payload = assess(engine, engine.store)
    return JSONResponse(status_code=200 if payload["ready"] else 503, content=payload)


@router.get("/alerts")
def alerts(request: Request) -> dict[str, Any]:
    """Delivery counters for the out-of-band notifier.

    ``enabled=false`` is not an error: alerts are off until someone enables them
    and picks a channel. The counters exist so a silently broken local file or
    webhook is visible.
    """
    notifier = getattr(request.app.state, "notifier", None)
    if notifier is None:
        config = getattr(request.app.state.settings, "alerts", None)
        channel = getattr(config, "channel", "auto")
        return {
            "enabled": False,
            "reason": "alerts are disabled: enable alerts.enabled and choose a local channel or a webhook",
            "config_enabled": bool(getattr(config, "enabled", False)),
            "channel": channel,
            "desktop_toast": bool(getattr(config, "desktop_toast", False)),
        }
    return notifier.snapshot()


@router.get("/live/status")
def get_live_status(request: Request) -> dict[str, Any]:
    """Live mode status and safety limits. Paper is the default."""
    from .broker import SafetyLimits
    from .env import env
    from .paths import app_dir

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    live = settings.live
    limits = SafetyLimits.from_config(live)
    keys = bool(
        env(live.api_key_env or "OKX_API_KEY")
        and env(live.secret_key_env or "OKX_SECRET_KEY")
        and env(live.passphrase_env or "OKX_PASSPHRASE")
    )
    broker = getattr(engine, "broker", None)
    raw_kill = Path(live.kill_switch_file or "data/LIVE_KILL")
    kill_path = raw_kill if raw_kill.is_absolute() else app_dir() / raw_kill
    recent_orders: list[dict[str, Any]] = []
    raw_audit = Path(live.audit_path or "data/live_orders.jsonl")
    audit_path = raw_audit if raw_audit.is_absolute() else app_dir() / raw_audit
    if audit_path.is_file():
        try:
            lines = audit_path.read_text(encoding="utf-8").splitlines()[-10:]
            for line in reversed(lines):
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(row, dict):
                    recent_orders.append(row)
        except OSError:
            recent_orders = []
    now = datetime.now(timezone.utc)
    rate = engine.execution.funding_rate_at(now)
    next_hour = ((now.hour // 8) + 1) * 8
    next_funding = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=next_hour)
    funding = {
        "rate_bps_8h": round(rate * 1e4, 3) if rate is not None else None,
        "next_utc": next_funding.isoformat(),
        "filter_bps_8h": settings.risk.max_funding_bps_8h,
        "source": settings.execution.funding,
        "file": settings.execution.funding_csv,
    }
    return {
        "mode": engine.mode,
        "broker": live.broker,
        "environment": live.environment,
        "can_start": live.can_start(),
        "live_enabled": live.live_enabled,
        "adapter_implemented": live.adapter_implemented,
        "confirmation_set": bool(live.live_confirmation),
        "dry_run": limits.dry_run,
        "keys_present": keys,
        "kill_switch": kill_path.exists(),
        "kill_switch_file": str(kill_path),
        "limits": {
            "max_order_notional_usd": limits.max_order_notional_usd,
            "max_position_notional_usd": limits.max_position_notional_usd,
            "max_daily_loss_usd": limits.max_daily_loss_usd,
            "max_orders_per_day": limits.max_orders_per_day,
            "allowed_symbols": list(limits.allowed_symbols),
            "leverage": limits.leverage,
            "margin_mode": limits.margin_mode,
            "attach_tp_sl": limits.attach_tp_sl,
        },
        "status": broker.status() if broker is not None else None,
        "recent_orders": recent_orders,
        "funding": funding,
    }


@router.post("/live/kill")
def post_live_kill(request: Request) -> dict[str, Any]:
    """Turn the live kill switch on: no live order is sent while the file exists."""
    from .paths import app_dir

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    raw = Path(settings.live.kill_switch_file or "data/LIVE_KILL")
    path = raw if raw.is_absolute() else app_dir() / raw
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("live orders stopped from the dashboard\n", encoding="utf-8")
    except OSError as error:
        raise HTTPException(status_code=500, detail=f"could not write the kill switch: {error}") from error
    return {"kill_switch": True, "path": str(path)}


@router.delete("/live/kill")
def delete_live_kill(request: Request) -> dict[str, Any]:
    """Turn the live kill switch off."""
    from .paths import app_dir

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    raw = Path(settings.live.kill_switch_file or "data/LIVE_KILL")
    path = raw if raw.is_absolute() else app_dir() / raw
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        raise HTTPException(status_code=500, detail=f"could not remove the kill switch: {error}") from error
    return {"kill_switch": False, "path": str(path)}


def _update_config_file(config_path: Any, updates: dict[str, Any]) -> bool:
    """Write a few keys into the profile JSON without touching the rest."""
    if config_path is None:
        return False
    path = Path(config_path)
    if not path.is_file():
        return False
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(data, dict):
        return False
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(data.get(key), dict):
            data[key].update(value)
        else:
            data[key] = value
    try:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        tmp.replace(path)
    except OSError:
        return False
    return True


@router.post("/live/arm")
async def post_live_arm(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Turn real money on: write the live fields, set MODE=live and restart in place."""
    from .env import env
    from .paths import app_dir

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    live = settings.live
    keys = bool(
        env(live.api_key_env or "OKX_API_KEY")
        and env(live.secret_key_env or "OKX_SECRET_KEY")
        and env(live.passphrase_env or "OKX_PASSPHRASE")
    )
    raw_kill = Path(live.kill_switch_file or "data/LIVE_KILL")
    kill_path = raw_kill if raw_kill.is_absolute() else app_dir() / raw_kill
    missing: list[str] = []
    if not keys:
        missing.append("keys")
    if kill_path.exists():
        missing.append("kill_switch")
    if not bool((body or {}).get("confirm")):
        missing.append("confirm")
    if missing:
        return {"armed": False, "missing": missing, "restarting": False, "mode": engine.mode}
    live_updates = {
        "broker": "okx",
        "adapter_implemented": True,
        "live_enabled": True,
        "live_confirmation": "real money on",
        "dry_run": False,
    }
    written = _update_config_file(
        getattr(request.app.state, "config_path", None),
        {"auto_start": True, "live": live_updates},
    )
    os.environ["EZUR_MODE"] = "live"
    configured = getattr(request.app.state, "configured_settings", None)
    if configured is not None:
        try:
            request.app.state.configured_settings = configured.model_copy(
                update={
                    "auto_start": True,
                    "live": configured.live.model_copy(update=live_updates),
                }
            )
        except Exception:  # noqa: BLE001 - the restart reads the file anyway
            pass
    supervisor = getattr(request.app.state, "supervisor", None)
    restarting = bool(supervisor is not None and supervisor.request_restart())
    _store(request).insert_event("warn", "live", "real money armed from the dashboard")
    return {
        "armed": True,
        "missing": [],
        "restarting": restarting,
        "written": written,
        "mode": "live" if restarting else engine.mode,
    }


@router.post("/live/disarm")
async def post_live_disarm(request: Request) -> dict[str, Any]:
    """Turn real money off: back to paper, restart in place."""
    engine = _engine(request)
    live_updates = {"live_enabled": False, "dry_run": True}
    written = _update_config_file(
        getattr(request.app.state, "config_path", None),
        {"live": live_updates},
    )
    os.environ["EZUR_MODE"] = "paper"
    configured = getattr(request.app.state, "configured_settings", None)
    if configured is not None:
        try:
            request.app.state.configured_settings = configured.model_copy(
                update={"live": configured.live.model_copy(update=live_updates)}
            )
        except Exception:  # noqa: BLE001 - the restart reads the file anyway
            pass
    supervisor = getattr(request.app.state, "supervisor", None)
    restarting = bool(supervisor is not None and supervisor.request_restart())
    _store(request).insert_event("warn", "live", "real money off from the dashboard")
    return {
        "armed": False,
        "restarting": restarting,
        "written": written,
        "mode": "paper" if restarting else engine.mode,
    }


@router.get("/presets")
def get_presets() -> dict[str, Any]:
    """Measured strategy presets: conservative, trailing, balanced, aggressive, coins, DCA."""
    from .presets import list_presets

    return {"presets": list_presets()}


@router.post("/presets/apply")
async def post_preset_apply(request: Request, body: PresetRequest) -> dict[str, Any]:
    """Apply one preset to the saved profile through the validated config path."""
    from .presets import get_preset

    preset = get_preset(body.id)
    if preset is None:
        raise HTTPException(status_code=404, detail=f"unknown preset: {body.id}")
    updated = await put_config(request, ConfigPatch(patch=preset["patch"]))
    return {"preset": preset["id"], "config": updated}


@router.get("/portfolio")
def get_portfolio() -> dict[str, Any]:
    """Measured equal-risk portfolio replay from round 0.2.76."""
    from .portfolio_report import build_portfolio_report

    return build_portfolio_report()


@router.get("/autostart")
def get_autostart() -> dict[str, Any]:
    """Is the app in the Windows logon list, and with which command."""
    from .autostart import autostart_status

    return autostart_status()


@router.post("/autostart")
def set_autostart(body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Enable or disable 'start with Windows'. No-op outside Windows."""
    from .autostart import ensure_autostart

    enabled = bool((body or {}).get("enabled", True))
    return ensure_autostart(enabled=enabled)


@router.get("/restart")
def get_restart(request: Request) -> dict[str, Any]:
    """Supervisor counters: generations, restarts, crashes, last heartbeat."""
    supervisor = getattr(request.app.state, "supervisor", None)
    if supervisor is None:
        return {"running": False, "restarts": 0, "crashes": 0, "last_error": None}
    return {
        "running": supervisor.running,
        "restarts": supervisor.restarts,
        "crashes": supervisor.crashes,
        "last_error": supervisor.last_error,
    }


def update_target() -> Path:
    """The exe that an in-app update replaces.

    The packaged app lives where it was installed (`sys.executable`). A source
    run keeps its staged exe beside the checkout. `/app/ezur.exe` was a Linux
    container path that does not exist on a Windows install, so the packaged
    install button always failed with "running executable was not found".
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable)
    return Path(__file__).resolve().parents[1] / "ezur.exe"


@router.post("/update/install")
def post_update_install(request: Request) -> dict[str, Any]:
    """Download, verify, install and restart. Works for the packaged exe and for a source run.

    The client sends no URL or digest: the server reads the release again, so a
    page cannot point the updater at another file. Packaged builds swap
    `ezur.exe` and spawn it; source runs keep the verified exe as
    `ezur.exe.staged` and the supervisor restarts the server in this process on
    the same port, so the tab reconnects by itself.
    """
    from . import __version__ as current_version
    from .env import env
    from .update import DEFAULT_URL, check, install, installed_exe_path
    from .update_state import UpdateState

    state = getattr(request.app.state, "update_state", None) or UpdateState()
    url = env("UPDATE_URL", DEFAULT_URL) or DEFAULT_URL
    status = check(url, current_version, state=state)
    if not status.get("available"):
        raise HTTPException(
            status_code=409,
            detail=status.get("error")
            or status.get("blocked_reason")
            or "no newer release is available",
        )
    if not status.get("installable"):
        raise HTTPException(
            status_code=409,
            detail=status.get("blocked_reason")
            or status.get("signature_error")
            or "the release is not installable",
        )
    frozen = bool(getattr(sys, "frozen", False))
    target = update_target()
    port = getattr(request.app.state, "port", None)
    try:
        result = install(
            status,
            target,
            port=port,
            installed=None if frozen else installed_exe_path(),
            state=state,
        )
    except (OSError, ValueError) as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    if result.get("takeover"):
        # `install` already started the verified exe with `--updated --port N`,
        # for a packaged app and for a source engine (the Brave session) alike.
        # This process only has to leave: exiting releases the account lock and
        # the port so the new exe becomes the one engine on the same URL.
        # Restarting the old Python code in place (what a source run did before)
        # kept the old version forever: the update never applied.
        def stop() -> None:
            time.sleep(1.0)
            os._exit(0)

        threading.Thread(target=stop, daemon=True).start()
        return {**result, "restart": True}

    supervisor = getattr(request.app.state, "supervisor", None)
    restart = bool(supervisor is not None and supervisor.request_restart())
    return {**result, "restart": restart}


@router.get("/update")
def get_update(request: Request) -> dict[str, Any]:
    """Published version vs. running version: read-only and cached.

    It does not download or install anything; returns what is published, where
    and if it passed the signature and rollback guards (`installable`). The
    automatic updater runs in the background and reports its state here too.
    `EZUR_UPDATE_CHECK=0` turns the check off, `EZUR_AUTO_UPDATE=0` turns the
    automatic install off, and `EZUR_UPDATE_URL` points to another manifest."""
    from . import __version__ as current_version
    from .env import env, env_flag
    from .update import DEFAULT_URL, current_status, empty_status

    state = getattr(request.app.state, "update_state", None)
    if not env_flag("UPDATE_CHECK", True):
        payload = empty_status(current_version, "check disabled")
    else:
        payload = current_status(
            env("UPDATE_URL", DEFAULT_URL) or DEFAULT_URL, current_version, state=state
        )
    payload = dict(payload)
    auto = getattr(request.app.state, "auto_updater", None)
    auto_status = auto.status() if auto is not None else None
    payload["auto_update"] = (
        bool(auto_status["enabled"])
        if auto_status is not None
        else env_flag("AUTO_UPDATE", True)
    )
    payload["auto_state"] = auto_status["state"] if auto_status is not None else None
    payload["auto_error"] = auto_status["last_error"] if auto_status is not None else None
    payload["auto_version"] = auto_status["version"] if auto_status is not None else None
    payload["auto_last_check"] = auto_status["last_check"] if auto_status is not None else None
    return payload


@router.get("/doctor")
def get_doctor(request: Request) -> dict[str, Any]:
    """Read-only file checks for Check my setup. No write and no engine start."""
    from .doctor import run_checks
    from .paths import app_dir

    checks = run_checks(
        app_dir(),
        Path(request.app.state.config_path),
        _store(request),
    )
    return {"ok": all(check["ok"] for check in checks), "checks": checks}


@router.post("/alerts/test")
def post_alerts_test(request: Request) -> dict[str, Any]:
    """Deliver a test alert and respond if it arrived, not if it was queued."""
    notifier = getattr(request.app.state, "notifier", None)
    if notifier is None:
        return {
            "sent": False,
            "reason": (
                "alerts are disabled: enable alerts.enabled and choose a local "
                "channel, or set alerts.webhook_url / EZUR_ALERT_WEBHOOK_URL, "
                "Telegram (token + chat id) or a Discord webhook URL"
            ),
            "config_enabled": bool(
                getattr(request.app.state.settings.alerts, "enabled", False)
            ),
        }
    return notifier.send_now(
        "warn",
        "test",
        "test alert from ezur interface",
        {"source": "ui"},
    )


def _snapshot_payload(engine: Any) -> dict[str, Any]:
    """The plain snapshot the brain reads, also when `engine.snapshot()` is an envelope.

    `TradingEngine.snapshot()` returns `{"type": "snapshot", "v": 1, "ts": ..., "data": {...}}`
    (the WebSocket frame the dashboard unwraps). Passing that envelope to the brain made
    `snap.get("status")` None, so `/api/brain` always said "The bot is off." and the panic
    guard read no risk or data at all. Unwrap `data` when it is there.
    """
    raw = engine.snapshot()
    if isinstance(raw, dict):
        inner = raw.get("data")
        if isinstance(inner, dict) and "status" in inner:
            return inner
    return raw


@router.get("/history-lab")
def get_history_lab() -> dict[str, Any]:
    """History lab memory: walk-forward on old Binance candles + the preset.

    Read-only. The file is written offline by ``python -m server.history_lab``;
    when it is missing the panel gets ``available: false`` and an empty state.
    """
    from .history_lab import load_memory, memory_preset

    memory = load_memory()
    if not memory:
        return {"available": False, "memory": None, "preset": None}
    oos = memory.get("oos") or {}
    return {
        "available": True,
        "generated_at": memory.get("generated_at"),
        "method": memory.get("method"),
        "symbols": memory.get("symbols", []),
        "rounds": memory.get("rounds", []),
        "oos": {k: v for k, v in oos.items() if k != "curve"},
        "curve": oos.get("curve", []),
        "memory": memory.get("memory"),
        "preregistration_sha256": memory.get("preregistration_sha256"),
        "range": memory.get("range"),
        "candles": memory.get("candles"),
        "preset": memory_preset(memory),
    }


class AnnualRequest(BaseModel):
    dataset_path: str | None = None


def _annual_cache_path(request: Request) -> Path:
    return Path(request.app.state.config_path).parent / "annual-backtest.json"


def _annual_dataset(request: Request, requested: str | None) -> Path:
    from .paths import app_dir

    if requested and requested.strip():
        path = Path(requested.strip())
        return path if path.is_absolute() else app_dir() / path
    settings = getattr(request.app.state, "configured_settings", None)
    if settings is None:
        engine = getattr(request.app.state, "engine", None)
        settings = getattr(engine, "settings", None)
    primary = getattr(getattr(settings, "instruments", None), "primary", None)
    if primary and primary != "BTC":
        candidate = app_dir() / "data" / "okx" / f"{primary}_4h.csv"
        if candidate.is_file():
            return candidate
    return app_dir() / "data" / "okx" / "BTC-USDT-SWAP_4h.csv"


def _dataset_range(dataset: Path) -> dict[str, Any]:
    manifest = dataset.with_suffix(dataset.suffix + ".manifest.json")
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
            return {
                "rows": data.get("rows"),
                "first_ts": data.get("first_ts"),
                "last_ts": data.get("last_ts"),
                "sha256": data.get("sha256"),
            }
        except (OSError, json.JSONDecodeError):
            pass
    return {}


@router.get("/backtest/annual")
def get_annual_backtest(request: Request) -> dict[str, Any]:
    """Last annual backtest saved for this profile, if any.

    Read-only: the report is written by ``POST /api/backtest/annual``. When it
    is missing the card gets ``available: false`` and offers the run button.
    """
    path = _annual_cache_path(request)
    if path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict) and payload.get("available"):
                return payload
        except (OSError, json.JSONDecodeError):
            pass
    return {"available": False}


@router.post("/backtest/annual", dependencies=[Depends(_backtest_slot)])
def post_annual_backtest(request: Request, body: AnnualRequest | None = None) -> dict[str, Any]:
    """Run the saved profile over the bundled swap 4h history, year by year.

    The sealed holdout from 2026-12-01 stays untouched: the run stops at that
    date even when the dataset has newer bars. The report is saved next to the
    profile config so the next open is instant.
    """
    from .annual import annual_report, monte_carlo_annual
    from .backtest import run_backtest
    from .holdout import HOLDOUT_START, HoldoutSealed

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    dataset = _annual_dataset(request, body.dataset_path if body else None)
    if not dataset.is_file():
        raise HTTPException(status_code=404, detail=f"dataset not found: {dataset.name}")
    try:
        result = run_backtest(
            settings,
            str(dataset),
            end=HOLDOUT_START,
            holdout_study=True,
            holdout_surface="annual",
        )
    except HoldoutSealed as error:
        return _holdout_response(error)
    except (ValueError, FileNotFoundError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    report = annual_report(
        result.trades, settings.risk.initial_capital, equity=result.equity
    )
    report["monte_carlo"] = monte_carlo_annual(
        result.trades, settings.risk.initial_capital, settings.risk.risk_per_trade_pct
    )
    info = _dataset_range(dataset)
    payload = {
        "available": True,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "primary": settings.instruments.primary,
        "dataset": {
            "name": dataset.name,
            "id": result.dataset_id,
            "rows": info.get("rows") or result.diagnostics.get("rows"),
            "first_ts": info.get("first_ts"),
            "last_ts": info.get("last_ts"),
            "sha256": info.get("sha256"),
        },
        "window": {
            "start": info.get("first_ts"),
            "end": HOLDOUT_START.date().isoformat(),
        },
        "strategy": {"id": result.strategy_id, "version": result.strategy_version},
        "initial_capital": settings.risk.initial_capital,
        "risk_per_trade_pct": settings.risk.risk_per_trade_pct,
        "breakeven_at_r": settings.risk.breakeven_at_r,
        "fee_taker_bps": settings.execution.fee_taker_bps,
        "metrics": result.metrics,
        **report,
    }
    path = _annual_cache_path(request)
    try:
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except OSError:
        pass
    return payload


@router.get("/brain")
def get_brain(request: Request) -> dict[str, Any]:
    """The brain panel: one sentence on what the bot is doing, panic state, today's
    summary in words, and the live auto preset recomputed from the real history."""
    from .brain import daily_summary, decide, feed_status, forward_equity, live_preset, panic_state, recent_forward_trades
    from .paper_goal import paper_goal

    engine = _engine(request)
    snapshot = _snapshot_payload(engine)
    stats = engine.stats()
    store = _store(request)
    try:
        trades = store.all_trades(mode=engine.mode) or []
    except Exception:  # noqa: BLE001 - a broken read must not break the panel
        trades = []
    tz = getattr(
        engine.settings.instruments.template_for(engine.settings.instruments.primary),
        "timezone",
        "UTC",
    )
    manual_panic = bool(getattr(request.app.state, "manual_panic", False))
    decision = decide(
        snapshot,
        stats,
        manual_panic=manual_panic,
        timezone_name=tz,
    )
    today = daily_summary(trades)
    closed_stats = (
        stats.get("closed") if isinstance(stats.get("closed"), dict) else stats
    )
    configured = getattr(request.app.state, "configured_settings", None) or engine.settings
    preset = live_preset(
        closed_stats,
        initial_capital=engine.settings.risk.initial_capital,
        r_values=[getattr(trade, "r_multiple", 0.0) for trade in trades],
        timezone_name=tz,
        current={
            "risk_per_trade_pct": engine.settings.risk.risk_per_trade_pct,
            "max_trades_per_day": engine.settings.risk.max_trades_per_day,
            "max_daily_loss_pct": engine.settings.risk.max_daily_loss_pct,
        },
        base_risk=configured.risk.risk_per_trade_pct,
        base_trades=configured.risk.max_trades_per_day,
        base_daily_loss=configured.risk.max_daily_loss_pct,
    )
    from .auto_mode import describe_change, load_changes, mode_from
    from .brain_series import brain_series

    auto_mode = mode_from(store)
    changes = load_changes(store, limit=12)
    for row in changes:
        row.setdefault("line", describe_change(row))
    try:
        events = store.list_events(limit=80)
    except Exception:  # noqa: BLE001 - a broken read must not break the panel
        events = []
    risk_now = {
        "risk_per_trade_pct": engine.settings.risk.risk_per_trade_pct,
        "max_trades_per_day": engine.settings.risk.max_trades_per_day,
        "max_daily_loss_pct": engine.settings.risk.max_daily_loss_pct,
    }
    try:
        closed_curve = store.equity_curve(limit=240) or []
        live_marks = store.equity_marks(limit=120) or []
    except Exception:  # noqa: BLE001 - a broken read must not break the panel
        closed_curve, live_marks = [], []
    curves = brain_series(
        closed_curve,
        marks=live_marks,
        changes=load_changes(store),
        risk_now=risk_now,
        initial=float(engine.settings.risk.initial_capital or 0.0),
        limit=120,
    )
    feed = [
        {
            "ts": item.get("ts"),
            "kind": item.get("category"),
            "level": item.get("level"),
            "message": item.get("message"),
        }
        for item in events
        if item.get("category") in {"risk", "engine", "auto"}
    ][:12]
    feed_ok_s, feed_stale_s = 180.0, 900.0
    try:
        if getattr(engine.settings.feed, "provider", None) == "public":
            from .resample import timeframe_minutes

            tf_min = timeframe_minutes(
                engine.settings.strategy.timeframe_signal or engine.settings.strategy.timeframe
            )
            feed_ok_s, feed_stale_s = tf_min * 60 + 180.0, tf_min * 60 + 900.0
    except Exception:  # noqa: BLE001 - the chip must still render
        pass
    feed_health = feed_status(
        getattr(engine.state, "last_bar_ts", None),
        quality=getattr(engine.state, "quality", None),
        ok_s=feed_ok_s,
        stale_s=feed_stale_s,
    )
    return {
        "decision": decision,
        "feed": feed_health,
        "panic": panic_state(snapshot),
        "manual_panic": manual_panic,
        "today": today,
        "forward_trades": recent_forward_trades(trades, limit=5),
        "forward_equity": forward_equity(trades, limit=20),
        "paper_goal": paper_goal(trades),
        "preset": preset,
        "curves": curves,
        "auto_mode": auto_mode,
        "auto_live": bool(engine.auto_risk_live),
        "auto_changes": changes,
        "decisions": feed,
        "risk_now": risk_now,
        "stats": {
            "trades": closed_stats.get("trades", 0),
            "win_rate": closed_stats.get("win_rate", 0.0),
            "expectancy_r": closed_stats.get("expectancy_r", 0.0),
            "profit_factor": closed_stats.get("profit_factor", 0.0),
            "max_loss_streak": closed_stats.get("max_loss_streak", 0),
            "max_drawdown": closed_stats.get("max_drawdown", 0.0),
        },
    }


@router.get("/paper-goal")
def get_paper_goal(request: Request) -> dict[str, Any]:
    """The paper forward test: 40 closed paper trades with a profit factor above 1.335."""
    from .paper_goal import paper_goal

    engine = _engine(request)
    store = _store(request)
    try:
        trades = store.all_trades(mode=engine.mode) or []
    except Exception:  # noqa: BLE001 - a broken read must not break the panel
        trades = []
    return paper_goal(trades)


@router.get("/gate")
def get_gate(request: Request) -> dict[str, Any]:
    """The real-money gate: 40 closed paper trades with PF above 1.335, plus the OOS PF."""
    from .oos import current_gate

    profile_dir = Path(request.app.state.config_path).parent
    return current_gate(profile_dir=profile_dir)


@router.get("/paper-replay")
def get_paper_replay(request: Request) -> dict[str, Any]:
    """The paper replay: the same rules and costs on the 2026 candles."""
    from .paper_replay import paper_replay

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    return paper_replay(settings, profile_dir)


@router.post("/paper-replay")
def post_paper_replay(request: Request, force: bool = False) -> dict[str, Any]:
    """Start the paper replay in the background; GET reads the result."""
    from .paper_replay import paper_replay, start_replay

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    started = start_replay(settings, profile_dir, force=force)
    return {**paper_replay(settings, profile_dir), "started": started}


def _paper_test_row(row: dict[str, Any], *, status: str) -> dict[str, Any]:
    r_value = row.get("r_multiple")
    return {
        "status": status,
        "symbol": row.get("symbol"),
        "side": row.get("side"),
        "units": row.get("units"),
        "entry_price": row.get("entry_price"),
        "exit_price": row.get("exit_price"),
        "stop_price": row.get("stop_price"),
        "target_price": row.get("target_price"),
        "opened_ts": row.get("opened_ts"),
        "closed_ts": row.get("closed_ts"),
        "pnl_net": round(float(row.get("pnl_net") or 0.0), 2),
        "r_multiple": round(float(r_value), 4) if r_value is not None else None,
        "exit_reason": row.get("exit_reason") or "",
    }


PAPER_CSV_COLUMNS = [
    "status",
    "symbol",
    "side",
    "units",
    "entry_price",
    "exit_price",
    "stop_price",
    "target_price",
    "opened_ts",
    "closed_ts",
    "pnl_net",
    "r_multiple",
    "exit_reason",
    "unrealized",
    "r_open",
]


def _paper_csv(rows: list[dict[str, Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=PAPER_CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row.get(name, "") for name in PAPER_CSV_COLUMNS})
    return buffer.getvalue()


def _paper_test_payload(request: Request) -> dict[str, Any]:
    """The paper test page: the goal, every trade since the start, the equity curve and the shadow."""
    from .paper_goal import PAPER_GOAL_START, paper_goal
    from .paper_hold import buy_hold
    from .paper_shadow import paper_shadow, start_shadow

    engine = _engine(request)
    store = _store(request)
    try:
        trades = store.all_trades(mode=engine.mode) or []
    except Exception:  # noqa: BLE001 - a broken read must not break the page
        trades = []
    goal = paper_goal(trades)
    start_at = datetime.fromisoformat(PAPER_GOAL_START)
    closed: list[dict[str, Any]] = []
    for trade in trades:
        row = trade.model_dump(mode="json") if hasattr(trade, "model_dump") else dict(trade)
        closed_at = row.get("closed_ts")
        if not closed_at:
            continue
        try:
            stamp = datetime.fromisoformat(str(closed_at).replace("Z", "+00:00"))
        except ValueError:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        if stamp < start_at:
            continue
        closed.append(row)
    closed.sort(key=lambda row: str(row.get("closed_ts") or ""))
    rows: list[dict[str, Any]] = []
    equity: list[dict[str, Any]] = [{"ts": PAPER_GOAL_START, "net": 0.0}]
    cumulative = 0.0
    for row in closed:
        pnl = float(row.get("pnl_net") or 0.0)
        cumulative += pnl
        equity.append({"ts": row.get("closed_ts"), "net": round(cumulative, 2)})
        rows.append(_paper_test_row(row, status="closed"))
    positions = engine.positions() if hasattr(engine, "positions") else []
    if not positions and getattr(engine.state, "position", None) is not None:
        positions = [engine.state.position]
    for position in positions:
        data = position.model_dump(mode="json") if hasattr(position, "model_dump") else dict(position)
        r_open = data.get("r_open")
        unrealized = float(data.get("unrealized") or 0.0)
        row = _paper_test_row(
            {
                **data,
                "exit_price": None,
                "closed_ts": None,
                "pnl_net": unrealized,
                "r_multiple": r_open,
                "exit_reason": "",
            },
            status="open",
        )
        row["unrealized"] = round(unrealized, 2)
        row["r_open"] = round(float(r_open), 4) if r_open is not None else None
        rows.append(row)
    rows.sort(key=lambda item: str(item.get("opened_ts") or ""))
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    shadow = paper_shadow(settings, profile_dir)
    if not shadow.get("available") and not shadow.get("computing") and shadow.get("reason") is None:
        start_shadow(settings, profile_dir)
        shadow = paper_shadow(settings, profile_dir)
    last_bar = getattr(engine.state, "last_bar_ts", None)
    if isinstance(last_bar, datetime):
        last_bar = last_bar if last_bar.tzinfo else last_bar.replace(tzinfo=timezone.utc)
    else:
        last_bar = None
    next_check: datetime | None = None
    if last_bar is not None:
        try:
            from .resample import timeframe_minutes

            minutes = timeframe_minutes(settings.strategy.timeframe_signal or settings.strategy.timeframe)
        except Exception:  # noqa: BLE001 - a bad timeframe must not break the page
            minutes = 240
        next_check = last_bar + timedelta(minutes=minutes)
    return {
        "start": PAPER_GOAL_START,
        "goal": goal,
        "trades": rows,
        "equity": equity,
        "shadow": shadow,
        "buy_hold": buy_hold(settings, start=PAPER_GOAL_START),
        "last_bar": last_bar.isoformat() if last_bar is not None else None,
        "next_check": next_check.isoformat() if next_check is not None else None,
    }


@router.get("/paper-test")
def get_paper_test(request: Request) -> dict[str, Any]:
    """The paper test page: the goal, every trade since the start, the equity curve and the shadow."""
    return _paper_test_payload(request)


@router.get("/paper-test/trades.csv", response_class=PlainTextResponse)
def export_paper_test_trades(request: Request) -> PlainTextResponse:
    """Every paper test trade since the start as a CSV file."""
    payload = _paper_test_payload(request)
    return PlainTextResponse(
        _paper_csv(payload["trades"]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ezur-paper-test-trades.csv"'},
    )


@router.get("/paper-shadow/trades.csv", response_class=PlainTextResponse)
def export_paper_shadow_trades(request: Request) -> PlainTextResponse:
    """Every shadow trade since the start as a CSV file."""
    from .paper_shadow import paper_shadow, start_shadow

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    payload = paper_shadow(settings, profile_dir)
    if not payload.get("available") and not payload.get("computing") and payload.get("reason") is None:
        start_shadow(settings, profile_dir)
        payload = paper_shadow(settings, profile_dir)
    return PlainTextResponse(
        _paper_csv(payload.get("rows") or []),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="ezur-paper-shadow-trades.csv"'},
    )


@router.get("/paper-shadow")
def get_paper_shadow(request: Request) -> dict[str, Any]:
    """The shadow of the paper test: the same rules on the same candles since the test started."""
    from .paper_shadow import paper_shadow, start_shadow

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    payload = paper_shadow(settings, profile_dir)
    if not payload.get("available") and not payload.get("computing") and payload.get("reason") is None:
        start_shadow(settings, profile_dir)
        payload = paper_shadow(settings, profile_dir)
    return payload


@router.post("/paper-shadow")
def post_paper_shadow(request: Request, force: bool = False) -> dict[str, Any]:
    """Start the shadow in the background; GET reads the result."""
    from .paper_shadow import paper_shadow, start_shadow

    engine = _engine(request)
    settings = getattr(request.app.state, "configured_settings", None) or engine.settings
    profile_dir = Path(request.app.state.config_path).parent
    started = start_shadow(settings, profile_dir, force=force)
    return {**paper_shadow(settings, profile_dir), "started": started}


@router.get("/research")
def get_research() -> dict[str, Any]:
    """The latest research round: what was tested, what passed and the decision."""
    from .research_lab import latest_research

    return latest_research()


@router.get("/research/history")
def get_research_history() -> dict[str, Any]:
    """Every research round with proposals: the best family of each and the decision."""
    from .research_lab import research_history

    return research_history()


class AgentRunRequest(BaseModel):
    max_proposals: int = Field(default=3, ge=1, le=4)


class AgentRollbackRequest(BaseModel):
    version_id: int = Field(ge=1)


class RepoAgentRunRequest(BaseModel):
    dry_run: bool = False


@router.get("/agent")
def get_agent(request: Request) -> dict[str, Any]:
    """The AI research card: what the agent learned, proposed and promoted."""
    from .agent import agent_payload

    engine = _engine(request)
    return agent_payload(_store(request), mode=engine.mode)


@router.get("/attribution")
def get_attribution(request: Request) -> dict[str, Any]:
    """The deterministic attribution summary over the saved journal."""
    from .attribution import build_attribution

    engine = _engine(request)
    return build_attribution(_store(request), mode=engine.mode)


@router.post("/agent/run")
def run_agent_round(request: Request, body: AgentRunRequest | None = None) -> dict[str, Any]:
    """Start one agent round in the background. One round at a time."""
    from .agent import round_status, start_round_thread

    engine = _engine(request)
    configured = getattr(request.app.state, "configured_settings", None) or engine.settings
    payload = body or AgentRunRequest()
    started = start_round_thread(
        _store(request),
        settings=configured,
        config_path=getattr(request.app.state, "config_path", None),
        trigger="manual",
        mode=engine.mode,
        max_proposals=payload.max_proposals,
        engine=engine,
        app_state=request.app.state,
    )
    return {
        "started": started,
        "running": True if started else bool(round_status().get("running")),
        "progress": round_status(),
    }


@router.get("/repo-agent")
def get_repo_agent() -> dict[str, Any]:
    """The repo agent row: memory summary and the one-line report."""
    from .repo_agent import agent_payload

    return agent_payload()


@router.post("/repo-agent/run")
def run_repo_agent_cycle(body: RepoAgentRunRequest | None = None) -> dict[str, Any]:
    """Run one repo agent cycle: observe, decide, act the best action and learn."""
    from .repo_agent import RepoAgentBusy, RepoAgentUnavailable, run_cycle

    payload = body or RepoAgentRunRequest()
    try:
        return run_cycle({"dryRun": payload.dry_run})
    except (RepoAgentBusy, RepoAgentUnavailable) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


@router.post("/agent/rollback")
def rollback_agent(request: Request, body: AgentRollbackRequest) -> dict[str, Any]:
    """Return the strategy to an earlier version (strategy params only)."""
    from .agent import agent_payload, rollback

    engine = _engine(request)
    configured = getattr(request.app.state, "configured_settings", None) or engine.settings
    try:
        active = rollback(
            _store(request),
            version_id=body.version_id,
            configured_settings=configured,
            config_path=getattr(request.app.state, "config_path", None),
            engine=engine,
            app_state=request.app.state,
        )
    except (ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {"active": active, "agent": agent_payload(_store(request), mode=engine.mode)}


@router.post("/panic")
async def panic_on(request: Request) -> dict[str, Any]:
    """Panic mode: stop new entries right now, keep managing what is open."""
    from .brain import panic_state

    engine = _engine(request)
    request.app.state.manual_panic = True
    engine.emergency_on()
    return {"panic": True, "state": panic_state(_snapshot_payload(engine))}


@router.delete("/panic")
async def panic_off(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    request.app.state.manual_panic = False
    engine.emergency_off()
    return {"panic": False}


@router.get("/status")
def status(request: Request) -> dict[str, Any]:
    return _engine(request).snapshot()


@router.get("/config")
def get_config(request: Request) -> dict[str, Any]:
    # The rest of the configuration is the live one (alerts, feed, etc.); only the
    # configured risk is kept separately so that the effective reduction by
    # promotion does not become the new saved value.
    engine = _engine(request)
    payload = engine.settings.model_dump(mode="json")
    configured = getattr(request.app.state, "configured_settings", None)
    if configured is not None:
        payload["risk"]["risk_per_trade_pct"] = configured.risk.risk_per_trade_pct
    return payload


@router.put("/config")
async def put_config(request: Request, body: ConfigPatch) -> dict[str, Any]:
    engine = _engine(request)
    previous_alerts = engine.settings.alerts
    configured = (
        getattr(request.app.state, "configured_settings", None) or engine.settings
    )
    try:
        updated = apply_settings(configured, body.patch)
        risk_patch = body.patch.get("risk")
        if isinstance(risk_patch, dict) and "initial_capital" in risk_patch:
            if float(
                risk_patch["initial_capital"]
            ) != engine.settings.risk.initial_capital and (
                _store(request).count_trades()
                or engine.execution.position is not None
                or engine.execution.has_pending()
            ):
                raise ValueError(
                    "You cannot change the initial capital with registered operations"
                )
        # Validate the plugin parameters before they reach the running engine:
        # a bad payload must be a 422, not a dead replay loop.
        resolve_strategy(updated.strategy.id, updated.strategy.params)
        effective, verdict = effective_settings_and_verdict(updated)
        engine.update_settings(effective)
    except (ValueError, KeyError, OSError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    save_settings(updated, request.app.state.config_path)
    request.app.state.settings = effective
    request.app.state.configured_settings = updated
    request.app.state.promotion_verdict = verdict
    engine.base_risk = float(updated.risk.risk_per_trade_pct)
    engine.base_trades = int(updated.risk.max_trades_per_day)
    engine.base_daily_loss = float(updated.risk.max_daily_loss_pct)
    _refresh_promotion(request, engine)

    # Activating alerts from the interface has to actually activate them: the
    # notifier is built at boot, so a change to `alerts` is
    # rebuild here. If not, the UI would say “saved” and nothing would arrive.
    if updated.alerts != previous_alerts:
        _rebuild_notifier(request, engine, updated.alerts)
    return updated.model_dump(mode="json")


@router.get("/risk/auto")
def preview_risk_auto(request: Request) -> dict[str, Any]:
    """Propose the auto risk preset for the closed history. Nothing is saved."""
    from .brain import closed_summary, live_preset

    engine = _engine(request)
    summary = closed_summary(engine.stats())
    trades = _store(request).all_trades(mode=engine.mode)
    tz = getattr(
        engine.settings.instruments.template_for(engine.settings.instruments.primary),
        "timezone",
        "UTC",
    )
    configured = getattr(request.app.state, "configured_settings", None) or engine.settings
    return live_preset(
        summary,
        initial_capital=engine.settings.risk.initial_capital,
        r_values=[trade.r_multiple for trade in trades],
        timezone_name=tz,
        current={
            "risk_per_trade_pct": engine.settings.risk.risk_per_trade_pct,
            "max_trades_per_day": engine.settings.risk.max_trades_per_day,
            "max_daily_loss_pct": engine.settings.risk.max_daily_loss_pct,
        },
        base_risk=configured.risk.risk_per_trade_pct,
        base_trades=configured.risk.max_trades_per_day,
        base_daily_loss=configured.risk.max_daily_loss_pct,
    )


@router.post("/risk/auto")
async def apply_risk_auto(request: Request) -> dict[str, Any]:
    """Apply the auto risk preset as a normal risk patch (validated and saved)."""
    from .brain import closed_summary

    engine = _engine(request)
    summary = closed_summary(engine.stats())
    trades = _store(request).all_trades(mode=engine.mode)
    configured = getattr(request.app.state, "configured_settings", None) or engine.settings
    preset = choose_auto_preset(
        summary,
        initial_capital=engine.settings.risk.initial_capital,
        r_values=[trade.r_multiple for trade in trades],
        base_risk=configured.risk.risk_per_trade_pct,
        base_trades=configured.risk.max_trades_per_day,
        base_daily_loss=configured.risk.max_daily_loss_pct,
    )
    updated = await put_config(request, ConfigPatch(patch=preset_patch(preset)))
    return {"preset": preset, "config": updated}


@router.get("/auto-mode")
def get_auto_mode(request: Request) -> dict[str, Any]:
    """Manual | Auto: the saved mode and the recent Auto re-tunes."""
    from .auto_mode import describe_change, load_changes, mode_from

    store = _store(request)
    engine = _engine(request)
    changes = load_changes(store, limit=20)
    for row in changes:
        row.setdefault("line", describe_change(row))
    return {
        "mode": mode_from(store),
        "live": bool(engine.auto_risk_live),
        "changes": changes,
        "risk_now": {
            "risk_per_trade_pct": engine.settings.risk.risk_per_trade_pct,
            "max_trades_per_day": engine.settings.risk.max_trades_per_day,
            "max_daily_loss_pct": engine.settings.risk.max_daily_loss_pct,
        },
    }


@router.post("/auto-mode")
async def set_auto_mode(request: Request, body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Save Manual | Auto. Auto tunes risk by itself and stays in Auto."""
    from .auto_mode import load_changes, save_mode

    engine = _engine(request)
    store = _store(request)
    wanted = (body or {}).get("mode")
    if str(wanted).strip().lower() not in {"auto", "manual"}:
        raise HTTPException(status_code=422, detail="mode must be auto or manual")
    mode = save_mode(store, str(wanted))
    engine.auto_risk_live = mode == "auto"
    applied = None
    if mode == "auto":
        applied = engine.sync_auto_preset()
    store.insert_event("info", "auto", f"risk mode set to {mode} by hand")
    await engine.publish_now()
    return {
        "mode": mode,
        "live": bool(engine.auto_risk_live),
        "applied": applied,
        "changes": load_changes(store, limit=20),
        "risk_now": {
            "risk_per_trade_pct": engine.settings.risk.risk_per_trade_pct,
            "max_trades_per_day": engine.settings.risk.max_trades_per_day,
            "max_daily_loss_pct": engine.settings.risk.max_daily_loss_pct,
        },
    }


@router.post("/config/reset")
async def reset_config(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    if (
        _store(request).count_trades()
        or engine.execution.position is not None
        or engine.execution.has_pending()
    ):
        raise HTTPException(
            status_code=409,
            detail="cannot reset capital while trades or exposure are recorded; stop the engine and close the position first",
        )
    fresh = Settings()
    effective, verdict = effective_settings_and_verdict(fresh)
    engine.update_settings(effective)
    save_settings(fresh, request.app.state.config_path)
    request.app.state.settings = effective
    request.app.state.configured_settings = fresh
    request.app.state.promotion_verdict = verdict
    engine.base_risk = float(fresh.risk.risk_per_trade_pct)
    engine.base_trades = int(fresh.risk.max_trades_per_day)
    engine.base_daily_loss = float(fresh.risk.max_daily_loss_pct)
    _refresh_promotion(request, engine)
    _rebuild_notifier(request, engine, fresh.alerts)
    return fresh.model_dump(mode="json")


@router.get("/strategy/schema")
def get_strategy_schema(
    request: Request, strategy_id: str | None = None
) -> dict[str, Any]:
    engine = _engine(request)
    active = engine.settings.strategy.id
    engine_id = strategy_id or active
    try:
        schema = strategy_schema(engine_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {
        "available": available(),
        "active": active,
        **schema,
    }


@router.post("/bot/{action}")
async def bot_action(request: Request, action: str) -> dict[str, Any]:
    engine = _engine(request)
    if action == "start":
        verdict = getattr(request.app.state, "promotion_verdict", None)
        if (
            engine.settings.promotion.required
            and engine.settings.promotion.mode == "block"
            and verdict is not None
            and not verdict.get("passed")
        ):
            reason = verdict.get("reason") or "the strategy is not promoted"
            raise HTTPException(status_code=409, detail=f"not promoted: {reason}")
        try:
            engine.start()
            await engine.start_task()
        except RuntimeError as error:
            if engine.state.block_reason == "equity_mismatch":
                rebuilt = engine.rebuild_equity()
                if rebuilt.get("ok"):
                    try:
                        engine.start()
                        await engine.start_task()
                    except RuntimeError as retry_error:
                        raise HTTPException(status_code=409, detail=str(retry_error)) from retry_error
                else:
                    raise HTTPException(status_code=409, detail=str(error)) from error
            else:
                raise HTTPException(status_code=409, detail=str(error)) from error
    elif action == "pause":
        engine.pause()
    elif action == "stop":
        engine.stop()
        await engine.stop_task()
    else:
        raise HTTPException(status_code=404, detail=f"unknown action {action}")
    # Capture the state before publishing: `publish_now` yields the turn and a
    # replay that ends immediately would change the answer under our feet.
    status = engine.state.status
    await engine.publish_now()
    return {"status": status}


@router.post("/equity/rebuild")
async def rebuild_equity(request: Request) -> dict[str, Any]:
    """Rebuild the saved account from the trade book and start the bot again.

    The book is the only truth. When the saved curve or state does not match
    it, the account is rebuilt from the closed trades (a copy of the database
    is kept first). If the bot was stopped because of the mismatch, it starts
    again after the rebuild.
    """
    engine = _engine(request)
    was_blocked = engine.state.block_reason == "equity_mismatch" or engine.state.status == "error"
    result = engine.rebuild_equity()
    started = False
    error = result.get("error")
    if result.get("ok") and was_blocked and not engine.state.emergency:
        try:
            engine.start()
            await engine.start_task()
            started = True
        except RuntimeError as cause:
            error = str(cause)
    await engine.publish_now()
    audit = result.get("after") or {}
    return {
        "rebuilt": bool(result.get("repaired")),
        "ok": bool(result.get("ok")),
        "started": started,
        "backup": result.get("backup"),
        "issues": audit.get("issues", []),
        "equity": audit.get("expected_equity"),
        "error": error,
    }


@router.post("/position/close")
async def close_position(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    trades = engine.close_positions("manual")
    if not trades:
        return {"closed": False}
    return {"closed": True, "closed_count": len(trades)}


@router.post("/orders/cancel")
async def cancel_orders(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    # The actual number of canceled orders: answer "true" with zero
    # pending actions caused the terminal to announce a non-existent action.
    cancelled = engine.cancel_orders()
    return {"cancelled": cancelled > 0, "count": cancelled}


@router.get("/orders")
def list_orders(request: Request) -> list[dict[str, Any]]:
    engine = _engine(request)
    return [order.model_dump(mode="json") for order in engine.all_orders()]


@router.post("/emergency")
async def emergency_on(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    engine.emergency_on()
    return {"emergency": True}


@router.delete("/emergency")
async def emergency_off(request: Request) -> dict[str, Any]:
    engine = _engine(request)
    engine.emergency_off()
    return {"emergency": False}


@router.get("/trades")
def list_trades(
    request: Request,
    limit: int = Query(100, ge=1, le=5000),
    offset: int = Query(0, ge=0),
    mode: str | None = None,
    side: str | None = None,
    start: str | None = None,
    end: str | None = None,
):
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    return _store(request).list_trades(
        limit=limit, offset=offset, mode=mode, side=side, start=start_ts, end=end_ts
    )


@router.get("/trades/export.csv", response_class=PlainTextResponse)
def export_trades(
    request: Request,
    limit: int = Query(5000, ge=1, le=5000),
    mode: str | None = None,
    side: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> str:
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    rows = _store(request).list_trades(
        limit=limit, mode=mode, side=side, start=start_ts, end=end_ts
    )
    if not rows:
        return ""
    journal = _store(request).list_journal()
    for row in rows:
        entry = journal.get(str(row.get("id")))
        row["note"] = entry["note"] if entry else ""
        row["tags"] = " ".join(entry["tags"]) if entry else ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


@router.get("/trades/{trade_id}/replay")
def get_trade_replay(
    request: Request,
    trade_id: int,
    padding: int = Query(3, ge=0, le=20),
) -> dict[str, Any]:
    """Candles around one closed trade, bar by bar, for the replay card."""
    trade = _store(request).get_trade(trade_id)
    if trade is None:
        raise HTTPException(status_code=404, detail="trade not found")
    engine = _engine(request)
    bars, source, timeframe, symbol = _review_bars(engine)
    payload = build_trade_replay(trade, bars, padding=padding, symbol=symbol)
    payload["source"] = source
    payload["timeframe"] = timeframe
    payload["symbol"] = symbol or payload["trade"].get("symbol") or ""
    return payload


@router.get("/journal")
def get_journal(request: Request) -> dict[str, Any]:
    """Every trade note and tag, keyed by trade id."""
    return {"entries": _store(request).list_journal()}


@router.get("/journal/insights")
def journal_insights(
    request: Request,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Per-tag result for journaled trades in an optional date range."""
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    store = _store(request)
    rows = store.list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    payload = build_journal_insights(rows, store.list_journal())
    payload["start"] = start_ts
    payload["end"] = end_ts
    return payload


@router.get("/journal/digest")
def journal_digest(
    request: Request,
    start: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Journal notes and results by UTC close day and by week (Monday to Sunday)."""
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    store = _store(request)
    rows = store.list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    payload = build_journal_digest(rows, store.list_journal())
    payload["start"] = start_ts
    payload["end"] = end_ts
    return payload


@router.get("/journal/export.md", response_class=PlainTextResponse)
def export_journal_markdown(
    request: Request,
    start: str | None = None,
    end: str | None = None,
) -> PlainTextResponse:
    """Journal notes and tags as markdown, with the tag summary up front."""
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    store = _store(request)
    rows = store.list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    body = journal_markdown(rows, store.list_journal(), start=start_ts, end=end_ts)
    return PlainTextResponse(body, media_type="text/markdown; charset=utf-8")


@router.post("/journal/tags/rename")
def rename_journal_tag(
    body: JournalTagRenameRequest, request: Request
) -> dict[str, Any]:
    """Rename or merge one journal tag across every saved entry."""
    try:
        old = normalize_tag(body.from_)
        new = normalize_tag(body.to)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if old == new:
        raise HTTPException(
            status_code=422, detail="the new tag must differ from the old one"
        )
    return _store(request).rename_journal_tag(old, new)


@router.put("/journal/{trade_id}")
def put_journal(
    trade_id: int, body: JournalRequest, request: Request
) -> dict[str, Any]:
    store = _store(request)
    if not store.trade_exists(trade_id):
        raise HTTPException(status_code=404, detail="trade not found")
    note, tags = _clean_journal(body)
    return store.save_journal_entry(trade_id, note, tags)


@router.delete("/journal/{trade_id}")
def delete_journal(trade_id: int, request: Request) -> dict[str, Any]:
    store = _store(request)
    if not store.trade_exists(trade_id):
        raise HTTPException(status_code=404, detail="trade not found")
    return store.save_journal_entry(trade_id, "", [])


@router.get("/events")
def list_events(
    request: Request, limit: int = Query(200, ge=1, le=5000), level: str | None = None
):
    return _store(request).list_events(limit=limit, level=level)


@router.get("/stats")
def get_stats(request: Request) -> dict[str, Any]:
    store = _store(request)
    engine = _engine(request)
    # The engine already groups the closed trades and runs the bootstrap for the
    # snapshot, and clears the result when a trade closes or history is reset.
    # Rebuilding it here repeated that work on every Statistics refresh.
    stats = dict(engine.stats())
    # Intraday marks live on your chart and are not closes: they are sent as
    # separate series so that the graph does not mix them with the audited curve.
    stats["equity_marks"] = store.equity_marks()
    return stats


@router.get("/stats/calendar")
def get_stats_calendar(request: Request, month: str | None = None) -> dict[str, Any]:
    """Daily net result and trade count for one UTC month (YYYY-MM)."""
    try:
        key = parse_month(month)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    start_ts, end_ts = month_bounds(key)
    rows = _store(request).list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    payload = month_calendar(rows, key)
    payload["start"] = start_ts
    payload["end"] = end_ts
    return payload


@router.get("/stats/month-review")
def get_stats_month_review(
    request: Request, month: str | None = None
) -> dict[str, Any]:
    """Month summary plus the previous month for comparison (YYYY-MM, UTC)."""
    try:
        key = parse_month(month)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    start_ts, end_ts = month_bounds(previous_month(key))[0], month_bounds(key)[1]
    store = _store(request)
    rows = store.list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    payload = build_month_review(rows, store.list_journal(), key)
    payload["start"], payload["end"] = month_bounds(key)
    return payload


@router.get("/stats/month-review.md", response_class=PlainTextResponse)
def export_month_review_markdown(
    request: Request, month: str | None = None
) -> PlainTextResponse:
    """The month review as plain markdown for download."""
    payload = get_stats_month_review(request, month)
    return PlainTextResponse(
        month_review_markdown(payload), media_type="text/markdown; charset=utf-8"
    )


@router.get("/stats/ratios")
def get_stats_ratios(request: Request) -> dict[str, Any]:
    """Risk-adjusted ratios over the closed history: Sharpe, Sortino, Calmar and drawdown."""
    rows = _store(request).list_trades(limit=1_000_000)
    engine = _engine(request)
    risk = getattr(getattr(engine, "settings", None), "risk", None)
    capital = getattr(risk, "initial_capital", None)
    return build_ratio_summary(rows, initial_capital=capital)


@router.get("/stats/capture")
def get_stats_capture(
    request: Request, limit: int = Query(100, ge=1, le=1000)
) -> dict[str, Any]:
    """Share of the gross profit held by the best closes and the result without them."""
    rows = _store(request).list_trades(limit=1_000_000)
    return build_capture_summary(rows, limit=limit)


@router.get("/stats/exits")
def get_stats_exits(request: Request) -> dict[str, Any]:
    """Closed history broken down by exit reason: win rate, net and profit factor."""
    rows = _store(request).list_trades(limit=1_000_000)
    return build_exit_summary(rows)


REVIEW_BARS_LIMIT = 16_000


def _review_bars(engine: Any) -> tuple[list[Bar], str, str, str]:
    """Candles for the closed-trade review.

    The engine keeps the raw bars it already processed, at the same timeframe
    the trades were executed on. When it has none (a fresh start, a stopped
    engine), the shared public candle cache is read at the strategy timeframe.
    Returns the candles, their source and timeframe, and the symbol. An empty
    list is honest.
    """
    settings = getattr(engine, "settings", None)
    strategy = getattr(settings, "strategy", None)
    timeframe = str(getattr(strategy, "timeframe", None) or "1m")
    feed = getattr(settings, "feed", None)
    provider = str(getattr(feed, "provider", None) or "")
    engine_timeframe = timeframe if provider == "public" else "1m"
    instruments = getattr(settings, "instruments", None)
    primary = str(getattr(instruments, "primary", None) or "BTC")
    try:
        raw = engine.raw_bars(REVIEW_BARS_LIMIT)
        bars = [item if isinstance(item, Bar) else Bar.model_validate(item) for item in raw]
        if bars:
            return bars, "engine", engine_timeframe, primary
    except Exception:  # noqa: BLE001 - a missing history is answered by the cache
        pass
    try:
        from .market.fresh import read_market_cache

        payload = read_market_cache([primary], timeframe)
        cached = payload["bars"].get(primary.upper()) or []
        if cached:
            return list(cached), "cache", timeframe, primary
    except Exception:  # noqa: BLE001 - no cache, no candles: the panel says so
        pass
    return [], "none", timeframe, primary


@router.get("/stats/excursions")
def get_stats_excursions(request: Request) -> dict[str, Any]:
    """Maximum favorable and adverse excursion of every closed trade."""
    store = _store(request)
    engine = _engine(request)
    rows = store.list_trades(limit=1_000_000)
    bars, source, timeframe, symbol = _review_bars(engine)
    payload = build_excursion_summary(rows, bars)
    payload["source"] = source
    payload["timeframe"] = timeframe
    payload["symbol"] = symbol
    return payload


@router.get("/stats/cost-stress")
def get_stats_cost_stress(request: Request) -> dict[str, Any]:
    """Closed paper book under higher fees and extra slippage."""
    store = _store(request)
    engine = _engine(request)
    rows = store.list_trades(limit=1_000_000)
    settings = getattr(engine, "settings", None)
    risk = getattr(settings, "risk", None)
    capital = getattr(risk, "initial_capital", None)
    instruments = getattr(settings, "instruments", None)
    multipliers: dict[str, float] = {}
    for item in getattr(instruments, "items", []) or []:
        try:
            tick_size = float(item.tick_size)
            tick_value = float(item.tick_value)
        except (TypeError, ValueError):
            continue
        if tick_size > 0 and tick_value > 0:
            multipliers[str(item.symbol).upper()] = tick_value / tick_size
    return build_cost_stress(rows, initial_capital=capital, multipliers=multipliers)


@router.get("/stats/benchmark")
def get_stats_benchmark(request: Request) -> dict[str, Any]:
    """Closed paper book against buying and holding the primary symbol."""
    store = _store(request)
    engine = _engine(request)
    rows = store.list_trades(limit=1_000_000)
    bars, source, timeframe, symbol = _review_bars(engine)
    risk = getattr(getattr(engine, "settings", None), "risk", None)
    capital = getattr(risk, "initial_capital", None)
    payload = build_benchmark(rows, bars, initial_capital=capital)
    payload["source"] = source
    payload["timeframe"] = timeframe
    payload["symbol"] = symbol
    return payload


@router.get("/stats/risk-sizing")
def get_stats_risk_sizing(
    request: Request,
    runs: int = Query(risk_sizing.DEFAULT_RUNS, ge=1, le=risk_sizing.MAX_RUNS),
    horizon: int = Query(
        risk_sizing.DEFAULT_HORIZON, ge=1, le=risk_sizing.MAX_HORIZON
    ),
    ruin_pct: float = Query(risk_sizing.DEFAULT_RUIN_PCT, gt=0, le=100),
    seed: int = Query(risk_sizing.DEFAULT_SEED, ge=0, le=risk_sizing.MAX_SEED),
) -> dict[str, Any]:
    """Kelly fraction and risk of ruin across risk levels for the closed book."""
    rows = _store(request).list_trades(limit=1_000_000)
    engine = _engine(request)
    risk = getattr(getattr(engine, "settings", None), "risk", None)
    return risk_sizing.build_risk_sizing(
        rows,
        initial_capital=getattr(risk, "initial_capital", None),
        current_risk_pct=getattr(risk, "risk_per_trade_pct", None),
        runs=runs,
        horizon=horizon,
        ruin_pct=ruin_pct,
        seed=seed,
    )


@router.get("/stats/streaks")
def get_stats_streaks(request: Request) -> dict[str, Any]:
    """Current streak, longest runs and the win rate after a loss or a win."""
    rows = _store(request).list_trades(limit=1_000_000)
    return build_streak_summary(rows)


@router.get("/stats/monte-carlo")
def get_stats_monte_carlo(
    request: Request,
    runs: int = Query(DEFAULT_RUNS, ge=1, le=MAX_RUNS),
    horizon: int | None = Query(None, ge=1, le=MAX_HORIZON),
    seed: int = Query(DEFAULT_SEED, ge=0, le=MAX_SEED),
    ruin_pct: float = Query(DEFAULT_RUIN_PCT, gt=0, le=100),
    lot_size: int | None = Query(None, ge=1, le=MAX_LOT_SIZE),
    block: int = Query(DEFAULT_BLOCK, ge=1, le=MAX_BLOCK),
) -> dict[str, Any]:
    """Bootstrap over the closed history: final result and drawdown percentiles."""
    rows = _store(request).list_trades(limit=1_000_000)
    engine = _engine(request)
    risk = getattr(getattr(engine, "settings", None), "risk", None)
    capital = getattr(risk, "initial_capital", None)
    # The integer-lot replay uses the primary instrument's lot unless the
    # query asks for a coarser one (a lot stress, not a config change).
    instrument_lot = DEFAULT_LOT_SIZE
    instruments = getattr(getattr(engine, "settings", None), "instruments", None)
    if instruments is not None:
        try:
            instrument_lot = int(instruments.by_symbol(instruments.primary).lot_size)
        except (AttributeError, KeyError, TypeError, ValueError):
            instrument_lot = DEFAULT_LOT_SIZE
    return build_monte_carlo(
        rows,
        initial_capital=capital,
        runs=runs,
        horizon=horizon,
        seed=seed,
        ruin_pct=ruin_pct,
        lot_size=lot_size if lot_size is not None else instrument_lot,
        block=block,
    )


MAX_WALK_FORWARD_EXPORT_COMBINATIONS = 12


def _walk_forward_report(
    settings: Settings,
    *,
    windows: int,
    days: int,
    bars: int,
    strategy: str,
    grid: str,
) -> dict[str, Any]:
    """The one walk-forward table both the lab route and the export return."""
    from .grid_lab import deflated_leader, grid_overview

    try:
        parsed = parse_grid(grid)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if len(grid_combinations(parsed)) > MAX_WALK_FORWARD_COMBINATIONS:
        raise HTTPException(
            status_code=422,
            detail=f"grid yields more than {MAX_WALK_FORWARD_COMBINATIONS} combinations",
        )
    try:
        report = run_walk_forward(
            settings,
            strategy_id=strategy,
            grid=parsed,
            windows=windows,
            days_per_window=days,
            bars=bars,
            ledger=None,
        )
    except (KeyError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    report["schema"] = "ezur-bot.walk-forward.v1"
    report["request"] = {
        "strategy": strategy,
        "windows": windows,
        "days_per_window": days,
        "bars": bars,
        "grid": parsed,
    }
    report["grid"] = grid_overview(report)
    report["deflated"] = deflated_leader(report)
    return report


@router.get("/stats/walk-forward")
def get_stats_walk_forward(
    request: Request,
    windows: int = Query(3, ge=2, le=6),
    days: int = Query(5, ge=1, le=20),
    bars: int = Query(120, ge=30, le=390),
    strategy: str = Query("reference", min_length=1, max_length=64),
    grid: str = Query("", max_length=240),
) -> dict[str, Any]:
    """Run the deterministic walk-forward table over synthetic development windows.

    The route reports the same table as the CLI and never records experiments or
    touches the holdout: it is a read-only lab, not a winner picker.  Besides
    the table it returns `grid` (axes and trial count) and `deflated` (the
    leading set's mean R after a multiple-testing penalty).
    """
    return _walk_forward_report(
        _engine(request).settings,
        windows=windows,
        days=days,
        bars=bars,
        strategy=strategy,
        grid=grid,
    )


@router.get("/stats/walk-forward/keys")
def get_stats_walk_forward_keys(
    strategy: str = Query("reference", min_length=1, max_length=64),
) -> dict[str, Any]:
    """Numeric parameter keys of a strategy that a grid can vary, with bounds."""
    from .grid_lab import grid_keys

    try:
        keys = grid_keys(strategy)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "schema": "ezur-bot.walk-forward-keys.v1",
        "strategy": strategy,
        "keys": keys,
    }


@router.get("/stats/walk-forward/export", response_class=PlainTextResponse)
def export_stats_walk_forward(
    request: Request,
    windows: int = Query(3, ge=2, le=6),
    days: int = Query(5, ge=1, le=20),
    bars: int = Query(120, ge=30, le=390),
    strategy: str = Query("reference", min_length=1, max_length=64),
    grid: str = Query("", max_length=240),
) -> PlainTextResponse:
    """The same table as canonical JSON: sorted keys, fixed separators, LF end.

    Two identical requests give byte-identical bodies, so a saved file can be
    diffed and checked against the card.
    """
    report = _walk_forward_report(
        _engine(request).settings,
        windows=windows,
        days=days,
        bars=bars,
        strategy=strategy,
        grid=grid,
    )
    body = (
        json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        + "\n"
    )
    stamp = date.today().isoformat()
    return PlainTextResponse(
        body,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="ezur-bot-walk-forward-{stamp}.json"'
        },
    )


@router.get("/stats/summary.csv", response_class=PlainTextResponse)
def export_stats_summary(
    request: Request,
    start: str | None = None,
    end: str | None = None,
) -> PlainTextResponse:
    """Every breakdown the Statistics page shows, as one CSV (UTC groups)."""
    start_ts = _trade_bound(start, "start", False)
    end_ts = _trade_bound(end, "end", True)
    if start_ts is not None and end_ts is not None and start_ts > end_ts:
        raise HTTPException(status_code=422, detail="start must be before end")
    store = _store(request)
    rows = store.list_trades(limit=1_000_000, start=start_ts, end=end_ts)
    body = summary_csv(rows, store.list_journal())
    return PlainTextResponse(body, media_type="text/csv; charset=utf-8")


@router.get("/stats/reset/preview")
def preview_stats_reset(request: Request) -> dict[str, Any]:
    return {"would_delete": _store(request).stats_counts()}


@router.post("/stats/reset")
async def reset_stats(
    request: Request, body: ResetStatsRequest | None = None
) -> dict[str, Any]:
    engine = _engine(request)
    if (
        engine.state.status != "stopped"
        or engine.execution.position is not None
        or engine.execution.has_pending()
    ):
        raise HTTPException(
            status_code=409,
            detail="stop the engine and close the position before deleting the history",
        )
    payload = body or ResetStatsRequest()
    deleted = _store(request).reset_stats(
        include_backtests=payload.include_backtests, mode=engine.mode
    )
    engine.execution.orders = []
    engine.state.orders = []
    engine.state.position = None
    engine.state.day_stats = DayStats()
    engine.state.equity = engine.settings.risk.initial_capital
    engine.peak_equity = engine.settings.risk.initial_capital
    engine.state.block_reason = None
    engine.state.block_detail = None
    engine.state.block_count = 0
    engine._rejections.clear()
    engine._rejection_totals.clear()
    engine.invalidate_stats()
    engine._persist()
    return {"deleted": deleted}


@router.get("/validation")
def get_validation(request: Request) -> dict[str, Any]:
    store = _store(request)
    engine = _engine(request)
    payload = aggregate(
        store.all_trades(mode=engine.mode),
        engine.settings.risk.initial_capital,
        timezone_name=engine.settings.instruments.template_for(
            engine.settings.instruments.primary
        ).timezone,
    )
    report = evaluate_gates(
        payload, initial_capital=engine.settings.risk.initial_capital
    )
    return report.model_dump(mode="json")


@router.get("/review/2025-15m")
def get_review_2025() -> dict[str, Any]:
    """Comparison 2025 read from the review artifacts.

    It is read only: it does not recalculate operations. If the artifacts or the
    dataset, the card must be able to say it without inventing figures."""
    from .review import ReviewUnavailable, review_2025

    try:
        return review_2025()
    except ReviewUnavailable as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@router.get("/chart/history")
def chart_history(
    request: Request,
    tf: str = "1m",
    limit: int = Query(500, ge=1, le=500),
    symbol: str | None = None,
) -> dict[str, Any]:
    engine = _engine(request)
    primary = engine.settings.instruments.primary
    chosen = (symbol or primary).strip().upper() or primary
    try:
        candles = engine.history(tf, limit, symbol=chosen)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return {
        "primary": primary,
        "symbol": chosen,
        "timeframe": tf,
        "candles": candles,
    }


@router.get("/datasets")
def list_datasets_endpoint(request: Request) -> list[str]:
    from .datasets import list_datasets

    return list_datasets()


@router.post("/data/validate")
def post_validate(request: Request, body: ValidateRequest) -> dict[str, Any]:
    from .datasets import data_dir

    engine = _engine(request)
    root = data_dir().resolve()
    candidate = Path(body.path)
    path = (candidate if candidate.is_absolute() else root / candidate).resolve()
    if not path.is_relative_to(root) or candidate.is_symlink() or path.is_symlink():
        raise HTTPException(
            status_code=422, detail="the dataset must stay inside the data directory"
        )
    if path.suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="the dataset must be a CSV")
    try:
        size = path.stat().st_size
    except OSError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if size > 250 * 1024 * 1024:
        raise HTTPException(
            status_code=422, detail="the dataset exceeds the 250 MB limit"
        )
    report = validate_dataset(path, engine.settings.instruments.symbols)
    if (
        report.first_ts is not None
        and report.last_ts is not None
        and overlaps_holdout(report.first_ts, report.last_ts)
    ):
        return _holdout_response(
            HoldoutSealed(
                "holdout leg cannot be validated without an authorized read",
                code="HO-001",
                state=holdout_status()["state"],
            )
        )
    return report.as_dict()


@router.get("/experiments")
def list_experiments(
    request: Request, limit: int = Query(50, ge=1, le=500)
) -> dict[str, Any]:
    from .experiments import load, summary

    path = request.app.state.experiment_ledger
    entries = load(path)
    return {"summary": summary(path), "entries": list(reversed(entries))[:limit]}


@router.get("/funnel")
def get_funnel(request: Request) -> dict[str, Any]:
    from .experiments import load
    from .funnel import build_funnel

    return build_funnel(load(request.app.state.experiment_ledger))


@router.post("/backtest/run", dependencies=[Depends(_backtest_slot)])
def post_backtest(request: Request, body: BacktestRequest) -> dict[str, Any]:
    from .backtest import run_backtest
    from .experiments import record
    from .gates import evaluate_gates
    from .stats import aggregate
    from .stress import measure_gates

    engine = _engine(request)
    # The backtest reproduces the saved profile, not the effective copy to which
    # The promotion reduced your risk: the CLI starts from the config file and
    # This button must give the same run as that command.
    settings = (
        getattr(request.app.state, "configured_settings", None) or engine.settings
    )
    initial = settings.risk.initial_capital
    start = _day_bound(body.start, "start")
    end = _day_bound(body.end, "end")
    if start is not None and end is not None and start >= end:
        raise HTTPException(status_code=422, detail="start must be before end")
    permit_id: str | None = None
    try:
        result = run_backtest(
            settings,
            body.dataset_path,
            run_group=body.run_group,
            start=start,
            end=end,
            holdout_study=True,
            holdout_surface="api",
        )
        permit_id = (result.diagnostics.get("holdout") or {}).get("permit_id")
        stats = aggregate(
            result.trades,
            initial,
            timezone_name=settings.instruments.template_for(
                settings.instruments.primary
            ).timezone,
        )
        measured = {}
        if body.stress:
            # G8 and G2 need a second and third run: do them, do not estimate
            # them. In holdout they share the permission of the base study.
            measured = measure_gates(
                settings,
                body.dataset_path,
                start=start,
                end=end,
                holdout_permit=permit_id,
            )
        report = evaluate_gates(
            stats,
            initial_capital=initial,
            measured=measured,
        )
        if body.save:
            _store(request).save_backtest(result.run_id, result.model_dump(mode="json"))
        entry = record(
            request.app.state.experiment_ledger,
            kind="backtest",
            strategy_id=result.strategy_id,
            strategy_version=result.strategy_version,
            dataset_id=result.dataset_id,
            config=settings.model_dump(mode="json"),
            metrics={**result.metrics, "validation": report.model_dump(mode="json")},
            verdict=report.verdict,
            notes="" if body.stress else "costs and determinism not measured",
            run_id=result.run_id,
            run_group=result.run_group or "",
            holdout=result.diagnostics.get("holdout"),
        )
    except HoldoutSealed as error:
        if permit_id:
            fail_study(
                permit_id, str(error), code=error.code, request_id=body.run_group
            )
        return _holdout_response(error)
    except (ValueError, FileNotFoundError) as error:
        if permit_id:
            fail_study(permit_id, str(error), code="HO-012", request_id=body.run_group)
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        if permit_id:
            fail_study(permit_id, str(error), code="HO-012", request_id=body.run_group)
        raise

    payload = {
        "run_id": result.run_id,
        "dataset_id": result.dataset_id,
        "config_hash": result.config_hash,
        "run_group": result.run_group,
        "metrics": result.metrics,
        # The DD of `result.metrics` is peak-valley on the curve marked at
        # market; G6 and the CLI report use closed operations. HE
        # return both so that the card does not show a DD that the door does not
        # is measuring.
        "metrics_closed": stats["closed"],
        "trades": len(result.trades),
        # Without this, a 0 trade run seems like a dumb strategy
        # when in reality you may have ruled out a hundred signs.
        "diagnostics": result.diagnostics,
        "verdict": report.verdict,
        "validation": report.model_dump(mode="json"),
        "experiment_id": entry["experiment_id"],
    }
    if permit_id:
        try:
            attestation = consume_study(permit_id, payload, request_id=body.run_group)
        except HoldoutSealed as error:
            fail_study(
                permit_id, str(error), code=error.code, request_id=body.run_group
            )
            return _holdout_response(error)
        payload["holdout"] = attestation
        payload["diagnostics"]["holdout"] = {
            **(result.diagnostics.get("holdout") or {}),
            **attestation,
        }
    return payload


@router.get("/backtest/strategies")
def get_backtest_strategies(request: Request) -> dict[str, Any]:
    """Installed plugins, with default version and parameters for each one."""
    from .strategy.registry import available, resolve_strategy

    engine = _engine(request)
    items = []
    for strategy_id in available():
        try:
            strategy = resolve_strategy(strategy_id, None)
            items.append(
                {
                    "id": strategy.id,
                    "version": strategy.version,
                    "params": strategy.params.model_dump(mode="json"),
                }
            )
        except (KeyError, ValueError):
            continue
    return {"active": engine.settings.strategy.id, "items": items}


@router.post("/backtest/compare", dependencies=[Depends(_backtest_slot)])
def post_backtest_compare(request: Request, body: CompareRequest) -> dict[str, Any]:
    """Same dataset, several strategies, one verdict per row.

    Does not choose winner: sorts by hope in R and leaves written which door fails
    each one. A ranking without the reason for the failure invites you to keep the number
    big and forget that G5 didn't happen."""
    from .backtest import config_fingerprint, run_backtest
    from .experiments import record
    from .gates import evaluate_gates
    from .stats import aggregate
    from .strategy.registry import available, resolve_strategy

    engine = _engine(request)
    settings = engine.settings
    initial = settings.risk.initial_capital
    try:
        # Comparing on the final section is selection: it is rejected before
        # execute any strategy, even if the seal is valid.
        assert_no_compare(body.dataset_path, settings.instruments.symbols)
    except HoldoutSealed as error:
        return _holdout_response(error)
    wanted = body.strategies or available()
    unknown = [item for item in wanted if item not in available()]
    if unknown:
        raise HTTPException(
            status_code=422, detail=f"unknown strategies: {unknown}"
        )

    group = body.run_group or f"cmp-{config_fingerprint(settings)[:8]}"
    rows: list[dict[str, Any]] = []
    for strategy_id in wanted:
        try:
            result = run_backtest(
                settings,
                body.dataset_path,
                resolve_strategy(strategy_id, None),
                run_group=group,
            )
        except HoldoutSealed as error:
            return _holdout_response(error)
        except (ValueError, FileNotFoundError) as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        stats = aggregate(
            result.trades,
            initial,
            timezone_name=settings.instruments.template_for(
                settings.instruments.primary
            ).timezone,
        )
        report = evaluate_gates(stats, initial_capital=initial)
        if body.save:
            _store(request).save_backtest(result.run_id, result.model_dump(mode="json"))
        entry = record(
            request.app.state.experiment_ledger,
            kind="backtest_compare",
            strategy_id=result.strategy_id,
            strategy_version=result.strategy_version,
            dataset_id=result.dataset_id,
            config=settings.model_dump(mode="json"),
            metrics={**result.metrics, "validation": report.model_dump(mode="json")},
            verdict=report.verdict,
            notes="comparison without stress: G8 and G2 not measured",
            run_id=result.run_id,
            run_group=group,
        )
        rows.append(
            {
                "run_id": result.run_id,
                "strategy_id": result.strategy_id,
                "strategy_version": result.strategy_version,
                "dataset_id": result.dataset_id,
                "config_hash": result.config_hash,
                "run_group": group,
                "verdict": report.verdict,
                "trades": len(result.trades),
                "gates": report.model_dump(mode="json"),
                "metrics": {
                    key: result.metrics.get(key)
                    for key in (
                        "trades",
                        "win_rate",
                        "profit_factor",
                        "expectancy_r",
                        "expectancy_ci80_low",
                        "max_drawdown",
                        "pnl_net",
                        "pnl_gross",
                        "fees",
                        "top5_share",
                    )
                },
                "rejections": result.diagnostics.get("rejections", {}),
                "open_position": result.diagnostics.get("open_position"),
                "pending_orders": result.diagnostics.get("pending_orders", 0),
                "experiment_id": entry["experiment_id"],
            }
        )

    # A strategy that did not operate cannot top a ranking by hope:
    # 0.00 R with 0 operations is absence of data, not the best result.
    rows.sort(
        key=lambda row: (row["trades"] > 0, row["metrics"].get("expectancy_r") or 0),
        reverse=True,
    )
    return {
        "dataset_id": rows[0]["dataset_id"] if rows else "",
        "run_group": group,
        "rows": rows,
    }


@router.get("/backtest/runs")
def get_backtest_runs(
    request: Request, cursor: str | None = None, limit: int = Query(25, ge=1, le=200)
):
    return _store(request).list_backtest_runs(cursor=cursor, limit=limit)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    engine = websocket.app.state.engine
    hub: EventHub = websocket.app.state.hub
    queue = hub.register()
    try:
        await websocket.send_json(engine.snapshot())
        while True:
            try:
                payload = await asyncio.wait_for(queue.get(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            await websocket.send_json(payload)
    except WebSocketDisconnect:
        pass
    finally:
        hub.unregister(queue)
