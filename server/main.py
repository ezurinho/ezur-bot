"""FastAPI application: API plus the compiled frontend, in one process."""

from __future__ import annotations

import asyncio
from ipaddress import ip_address
import logging
import shutil
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Any, AsyncIterator
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from . import __version__
from .alerts import build_notifier
from .api import EventHub, router
from .config import load_settings
from .db import Store
from .engine import TradingEngine
from .env import ensure_console_streams, env, env_flag
from .health import HealthLog, read_health
from .instance_lock import InstanceAlreadyRunning, InstanceLock
from .runtime import clear_instance, write_instance
from .market.feed import CSVFeed, LiveFeed, MarketFeed, SimulatedFeed
from .market.fresh import PublicCandleFeed
from .market.okx import OKXFeed
from .paths import app_dir, prepare_frozen_home
from .resample import timeframe_minutes
from .strategy.registry import resolve_strategy
from .timeutil import session_open_utc

DEFAULT_CONFIG = Path("data/config.json")
DEFAULT_DB = Path("data/terminal.db")


def migrate_public_feed(config_path: Path) -> bool:
    """Move an old 4h/1d profile off the OKX 1m feed to the public candle feed.

    The OKX one-minute feed tops out at 1500 bars of history, which is six 4h
    bars: the strategy never left warm-up and the bot looked stuck on old
    candles. Strategy, risk and execution settings stay byte for byte the
    same; only the feed provider and its poll interval change, after a backup
    of the previous file. Profiles already on another provider are untouched.
    """
    import json
    import os

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(raw, dict):
        return False
    feed = raw.get("feed")
    strategy = raw.get("strategy")
    if not isinstance(feed, dict) or not isinstance(strategy, dict):
        return False
    if feed.get("provider") != "okx":
        return False
    try:
        minutes = timeframe_minutes(str(strategy.get("timeframe") or "1m"))
    except ValueError:
        return False
    if minutes <= 1:
        return False
    try:
        backup = config_path.with_name(config_path.name + ".before-public-feed.bak")
        if not backup.exists():
            shutil.copy2(config_path, backup)
        feed["provider"] = "public"
        feed["poll_interval_s"] = max(15.0, float(feed.get("poll_interval_s") or 15.0))
        temporary = config_path.with_name(config_path.name + ".tmp")
        temporary.write_text(json.dumps(raw, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temporary, config_path)
    except OSError:
        return False
    return True
SHIPPED_CONFIGS = (
    DEFAULT_CONFIG,
    Path("profiles/demo/config.json"),
    Path("profiles/okx/config.json"),
)


def _seed_config(target: Path) -> None:
    """Copy a shipped default only when the active file is missing."""
    default = target.with_name(f"{target.stem}.default{target.suffix}")
    if target.exists() or not default.is_file():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(default, target)


def seed_shipped_configs() -> None:
    for target in SHIPPED_CONFIGS:
        _seed_config(target)


LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
logger = logging.getLogger(__name__)


class LocalOriginMiddleware:
    """Loopback does not prevent CSRF/CSWSH: a web can call localhost.

    Any request without Origin is accepted (curl, health checks), but a website
    it can only talk to the same Host that served the application. The Host
    `testserver` is supported only from the synthetic TestClient client."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope["headers"]
        }
        host = headers.get("host", "")
        try:
            hostname = (urlsplit(f"//{host}").hostname or "").strip("[]").lower()
        except ValueError:
            hostname = ""
        client_host = (scope.get("client") or ("", 0))[0]
        allowed_host = (env("ALLOWED_HOST") or "").strip().strip("[]").lower()
        wildcard = allowed_host in {"0.0.0.0", "::"}
        try:
            host_is_ip = bool(hostname) and ip_address(hostname) is not None
        except ValueError:
            host_is_ip = False
        host_ok = (
            hostname in LOCAL_HOSTS
            or (hostname == "testserver" and client_host == "testclient")
            or (bool(allowed_host) and hostname == allowed_host)
            or (wildcard and host_is_ip)
        )
        origin = headers.get("origin")
        fetch_site = headers.get("sec-fetch-site", "")
        allowed = host_ok and fetch_site != "cross-site"
        if allowed and origin:
            parsed = urlsplit(origin)
            same = (
                parsed.scheme in {"http", "https"}
                and parsed.netloc.lower() == host.lower()
            )
            # localhost, 127.0.0.1 and [::1] are the same machine. A dashboard
            # opened at localhost:8765 that calls 127.0.0.1:8765 (or the other
            # way round) is the same origin, but the netloc strings differ.
            if not same and parsed.scheme in {"http", "https"}:
                try:
                    origin_host = (parsed.hostname or "").strip("[]").lower()
                    default_port = 443 if parsed.scheme == "https" else 80
                    host_port = urlsplit(f"//{host}").port or default_port
                    origin_port = parsed.port or default_port
                    same = (
                        origin_host in LOCAL_HOSTS
                        and hostname in LOCAL_HOSTS
                        and origin_port == host_port
                    )
                except ValueError:
                    same = False
            allowed = same
        if allowed and scope["type"] == "http":
            if scope.get("method") in {"POST", "PUT", "PATCH", "DELETE"}:
                # A chunked request has no length to check; reject it rather than
                # letting the app read an unbounded body.
                if "chunked" in headers.get("transfer-encoding", "").lower():
                    allowed = False
                else:
                    try:
                        length = headers.get("content-length")
                        allowed = length is None or 0 <= int(length) <= 1_048_576
                    except ValueError:
                        allowed = False
        if allowed:
            await self.app(scope, receive, send)
            return
        if scope["type"] == "websocket":
            await send(
                {
                    "type": "websocket.close",
                    "code": 1008,
                    "reason": "origin not allowed",
                }
            )
        else:
            await send(
                {
                    "type": "http.response.start",
                    "status": 403,
                    "headers": [(b"content-type", b"text/plain; charset=utf-8")],
                }
            )
            await send({"type": "http.response.body", "body": b"origin not allowed"})


def resolve_paths() -> tuple[Path, Path]:
    profile = env("PROFILE_DIR")
    if profile:
        base = Path(profile)
        return base / "config.json", base / "terminal.db"
    config = env("CONFIG_PATH")
    database = env("DB_PATH")
    return (
        Path(config) if config else DEFAULT_CONFIG,
        Path(database) if database else DEFAULT_DB,
    )


def default_session_date(settings) -> str:
    """Most recent trading day for the primary instrument's session template."""
    template = settings.instruments.template_for(settings.instruments.primary)
    # The machine may sit in another zone: a 01:00 UTC launch is still the
    # previous evening in New York, and seeding tomorrow would open a session
    # that has not happened yet.
    today = datetime.now(ZoneInfo(template.timezone)).date()
    day = today
    for _ in range(10):
        if day.weekday() in template.weekdays:
            return day.isoformat()
        day -= timedelta(days=1)
    # A template with no weekdays matches nothing; still follow its clock.
    return today.isoformat()


def _backfill_bars(settings) -> int:
    """1m candles that must be ordered so that the entire warm-up fits.

    The engine adds 1m to the strategy timeframe. If the backfill is
    shorter than ``warmup * minutes``, each reset leaves the strategy in
    ``warmup`` and does not evaluate signals until the clock completes the window."""
    strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
    warmup = max(strategy.warmup_requirements().bars.values(), default=0)
    if warmup <= 0:
        return settings.feed.backfill_bars
    # The strategy reads the signal frame; if it differs from the execution one, the
    # backfill has to cover the slower of the two.
    minutes = max(
        1,
        timeframe_minutes(
            settings.strategy.timeframe_signal or settings.strategy.timeframe
        ),
    )
    return max(settings.feed.backfill_bars, warmup * minutes + 30)


def build_feed(settings, health: HealthLog | None = None) -> MarketFeed:
    symbols = settings.instruments.symbols
    provider = settings.feed.provider
    if provider == "csv":
        return CSVFeed(settings.feed.csv_path, symbols)
    if provider == "live":
        return LiveFeed()
    if provider == "public":
        strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
        warmup = max(strategy.warmup_requirements().bars.values(), default=0)
        # Public bars already have the strategy timeframe: one bar per step.
        bars = max(int(settings.feed.backfill_bars), warmup + 30)
        return PublicCandleFeed(
            symbols,
            settings.strategy.timeframe,
            bars=bars,
            poll_interval_s=max(5.0, float(settings.feed.poll_interval_s)),
            health=health,
        )
    if provider == "okx":
        return OKXFeed(
            {
                item.symbol: item.venue_symbol or item.symbol
                for item in settings.instruments.enabled
            },
            bars=_backfill_bars(settings),
            poll_interval_s=settings.feed.poll_interval_s,
            health=health,
        )
    seed = settings.feed.start_date or default_session_date(settings)
    template = settings.instruments.template_for(settings.instruments.primary)
    start = session_open_utc(template, date.fromisoformat(seed))
    return SimulatedFeed(
        seed,
        symbols,
        start=start,
        tick_size=settings.instruments.by_symbol(
            settings.instruments.primary
        ).tick_size,
        tick_sizes={item.symbol: item.tick_size for item in settings.instruments.items},
        reference_prices={
            item.symbol: item.reference_price
            for item in settings.instruments.items
            if item.reference_price is not None
        },
    )


def create_app(
    config_path: Path | str | None = None,
    db_path: Path | str | None = None,
    experiment_ledger: Path | str | None = None,
    mode: str | None = None,
) -> FastAPI:
    prepare_frozen_home()
    seed_shipped_configs()
    mode = (mode or env("MODE", "paper") or "paper").strip().lower()
    if mode not in {"paper", "live"}:
        raise ValueError(f"unknown engine mode: {mode}")
    default_config, default_db = resolve_paths()
    config_path = Path(config_path) if config_path else default_config
    db_path = Path(db_path) if db_path else default_db
    ledger_path = Path(
        experiment_ledger or env("EXPERIMENT_LEDGER", "reports/experiments.jsonl")
    )
    health_path = db_path.parent / "health.json"
    db_existed = db_path.exists() and db_path.stat().st_size > 0
    hub = EventHub()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Two processes on the same account would fight over the book and the
        # same market: the second refuses to start instead of duplicating.
        lock = InstanceLock(db_path.with_name(db_path.stem + ".lock"))
        try:
            lock.acquire()
        except InstanceAlreadyRunning as error:
            logger.error("%s", error)
            app.state.instance_busy = True
            raise
        app.state.instance_lock = lock
        # The address of the running engine, so a second window can open this
        # same dashboard instead of starting another engine on the same book.
        runtime_port = getattr(app.state, "port", None) or env("RUNTIME_PORT")
        runtime_pid: int | None = None
        if runtime_port:
            try:
                runtime_port = int(runtime_port)
            except (TypeError, ValueError):
                runtime_port = None
        if runtime_port:
            import os as _os

            runtime_pid = _os.getpid()
            write_instance(lock.path, runtime_port, runtime_pid)
        store = Store(db_path)
        # The mode can change at runtime (the Real money switch writes MODE and
        # restarts the server in place): read it again on every boot.
        runtime_mode = (env("MODE", mode) or mode).strip().lower()
        if runtime_mode not in {"paper", "live"}:
            runtime_mode = mode
        app.state.mode = runtime_mode
        # One small record beside the book: the operator can read the last
        # candle, the latency and the error run without opening the dashboard.
        feed_health_log = HealthLog(health_path, mode=runtime_mode)
        backup_dir = db_path.parent / "backups"

        def make_backup() -> Path:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            target = store.backup(backup_dir / f"terminal-{stamp}.db")
            if config_path.is_file():
                shutil.copy2(config_path, backup_dir / f"config-{stamp}.json")
            return target

        async def backup_loop() -> None:
            while True:
                await asyncio.sleep(86_400)
                try:
                    make_backup()
                except Exception:
                    logger.exception("could not create the scheduled backup")

        if db_existed:
            try:
                make_backup()
            except Exception:
                logger.exception("could not create the startup backup")
        backup_task = asyncio.create_task(backup_loop())
        config_failed = False
        config_error: str | None = None

        def _config_error(message: str) -> None:
            nonlocal config_failed, config_error
            config_failed = True
            config_error = message
            store.insert_event("error", "config", f"{message}; using default values")

        if migrate_public_feed(config_path):
            store.insert_event(
                "info", "feed", "feed switched to public closed candles (shared cache)"
            )
        settings = load_settings(config_path, on_error=_config_error)
        if config_failed:
            # An illegible profile cannot end up operating with the values ​​by
            # defect about the living book: it is left waiting to be fixed.
            settings.auto_start = False
        # The promotion reduction is applied before the engine is built, unless
        # an effective copy. Saved settings retain percentage
        # which the operator chose; so a later save does not reduce it again
        # once and the RiskManager is born with the correct size.
        configured_settings = settings.model_copy(deep=True)
        from .backtest import config_fingerprint
        from .promotion import effective_settings_and_verdict

        settings, promotion_verdict = effective_settings_and_verdict(
            configured_settings, config_hash=config_fingerprint(configured_settings)
        )
        # The live auto preset follows the real closed history (winrate, streak,
        # drawdown, volatility, hour of day) only when the saved mode is Auto:
        # Auto is opt-in and a fresh profile starts in Manual.
        # EZUR_AUTO_RISK_LIVE=0 turns it off even in Auto.
        auto_risk_live = env_flag("AUTO_RISK_LIVE", True)
        # The trade book is the only truth. When the saved curve or state does
        # not match it, rebuild the account from the book instead of leaving
        # the bot stopped. A copy of the database is kept first.
        from . import equity as equity_tool

        rebuilt_account: dict[str, Any] | None = None
        if db_existed:
            try:
                rebuilt_account = equity_tool.repair(
                    db_path,
                    settings.risk.initial_capital,
                    backup_dir=backup_dir,
                    mode=runtime_mode,
                )
            except Exception:  # noqa: BLE001 - a repair failure must not stop the app
                logger.exception("could not rebuild the account from the trade book")
                rebuilt_account = None
            if rebuilt_account and rebuilt_account.get("repaired"):
                if rebuilt_account.get("ok"):
                    store.insert_event(
                        "warn",
                        "accounting",
                        "account rebuilt from the trade book",
                        {
                            "backup": rebuilt_account.get("backup"),
                            "issues": (rebuilt_account.get("before") or {}).get("issues", []),
                        },
                    )
                else:
                    store.insert_event(
                        "error",
                        "accounting",
                        "could not rebuild the account from the trade book",
                        {
                            "issues": (rebuilt_account.get("after") or {}).get("issues", []),
                            "error": rebuilt_account.get("error"),
                        },
                    )
        from .auto_mode import mode_from, should_auto_start

        saved_mode = mode_from(store)
        notifier = build_notifier(
            settings.alerts,
            url_override=env("ALERT_WEBHOOK_URL"),
            on_failure=lambda reason: store.insert_event("warn", "alerts", reason),
        )
        from .portfolio_engine import PortfolioEngine, portfolio_symbols

        engine_class = (
            PortfolioEngine
            if settings.portfolio.enabled and len(portfolio_symbols(settings)) > 1
            else TradingEngine
        )
        engine = engine_class(
            settings,
            store,
            feed=build_feed(settings, health=feed_health_log),
            strategy=resolve_strategy(settings.strategy.id, settings.strategy.params),
            mode=runtime_mode,
            feed_factory=partial(build_feed, health=feed_health_log),
            strategy_factory=lambda cfg: resolve_strategy(
                cfg.strategy.id, cfg.strategy.params
            ),
            notifier=notifier,
        )
        if config_failed:
            engine.mark_startup_blocked(
                "config_invalid",
                config_error or "invalid configuration; using default values",
            )
        from .paper import promotion_state

        engine.builder.promotion = promotion_state(config_path.parent)
        engine.subscribe(hub.broadcast)
        engine.auto_risk_live = auto_risk_live and saved_mode == "auto"
        engine.base_risk = float(configured_settings.risk.risk_per_trade_pct)
        engine.base_trades = int(configured_settings.risk.max_trades_per_day)
        engine.base_daily_loss = float(configured_settings.risk.max_daily_loss_pct)
        if not engine.equity_audit["ok"]:
            # The engine also refuses to start; leave a record here avoid
            # Let a silent auto_start hide the reason on the panel.
            engine.mark_startup_blocked(
                "equity_mismatch",
                "equity does not fit the book; locked boot",
            )
            store.insert_event(
                "error",
                "accounting",
                "blocked start: equity doesn't fit the book",
                {
                    "issues": engine.equity_audit["issues"],
                    "differences": engine.equity_audit["differences"],
                },
            )
            settings.auto_start = False
            configured_settings.auto_start = False
        app.state.settings = settings
        app.state.configured_settings = configured_settings
        app.state.promotion_verdict = promotion_verdict
        app.state.store = store
        app.state.engine = engine
        app.state.hub = hub
        app.state.config_path = config_path
        app.state.experiment_ledger = ledger_path
        app.state.notifier = notifier
        if getattr(app.state, "supervisor", None) is None:
            from .autostart import RestartSupervisor

            app.state.supervisor = RestartSupervisor(lambda: None)
        # Automatic update: check, verify, install and restart with no clicks.
        # The thread waits `first_delay` first, so a test client that opens and
        # closes the app never touches the network.
        from .api import update_target
        from .auto_update import build_auto_updater
        from .update import installed_exe_path
        from .update_state import UpdateState

        update_state = UpdateState()
        app.state.update_state = update_state
        raw_port = getattr(app.state, "port", None)
        try:
            update_port = int(raw_port) if raw_port else None
        except (TypeError, ValueError):
            update_port = None
        frozen = bool(getattr(sys, "frozen", False))
        auto_updater = build_auto_updater(
            target=update_target(),
            port=update_port,
            installed=None if frozen else installed_exe_path(),
            frozen=frozen,
            state=update_state,
            busy_fn=lambda: bool(
                getattr(app.state, "backtest_lock", None)
                and app.state.backtest_lock.locked()
            ),
            on_event=lambda level, message: store.insert_event(level, "update", message),
        )
        app.state.auto_updater = auto_updater
        auto_updater.start()
        promoted = True
        if promotion_verdict is not None and not promotion_verdict["passed"]:
            if settings.promotion.mode == "reduce":
                before = configured_settings.risk.risk_per_trade_pct
                store.insert_event(
                    "warn",
                    "promotion",
                    f"without promotion: risk {before:.2f}% -> "
                    f"{settings.risk.risk_per_trade_pct:.2f}% "
                    f"({promotion_verdict['reason']})",
                )
            else:
                store.insert_event(
                    "warn",
                    "promotion",
                    f"auto start blocked: {promotion_verdict['reason']}",
                )
                promoted = False
                engine.mark_startup_blocked(
                    "promotion_blocked",
                    f"promotion blocked: {promotion_verdict['reason']}",
                )
        if (
            should_auto_start(settings, engine.intended_status, promoted)
            and engine.state.status in {"idle", "stopped"}
        ):
            try:
                engine.start()
                await engine.start_task()
            except Exception as error:  # noqa: BLE001 - a startup failure must stay visible without taking the UI down
                engine.mark_startup_blocked(
                    "auto_start_failed",
                    f"autostart failed:{error}",
                )
                store.insert_event("warn", "engine", f"auto_start failed:{error}")

        async def agent_loop() -> None:
            """One agent round when the schedule says so, paper mode only."""
            while True:
                await asyncio.sleep(1800)
                try:
                    from .agent import round_due, schedule_mode, start_round_thread
                    from .attribution import build_attribution

                    if schedule_mode() == "off" or not round_due(store):
                        continue
                    if engine.mode != "paper" or engine.state.status != "running":
                        continue
                    if int(build_attribution(store, mode=engine.mode).get("trades") or 0) < 5:
                        continue
                    configured = getattr(app.state, "configured_settings", None) or engine.settings
                    start_round_thread(
                        store,
                        settings=configured,
                        config_path=config_path,
                        trigger="schedule",
                        mode=engine.mode,
                        engine=engine,
                        app_state=app.state,
                    )
                except Exception:  # noqa: BLE001 - a failed round must not stop the app
                    logger.exception("agent round failed")

        agent_task = asyncio.create_task(agent_loop())
        try:
            yield
        finally:
            agent_task.cancel()
            try:
                await agent_task
            except asyncio.CancelledError:
                pass
            auto_updater.stop()
            backup_task.cancel()
            try:
                await backup_task
            except asyncio.CancelledError:
                pass
            await engine.stop_task()
            if notifier is not None:
                notifier.close()
            store.close()
            if runtime_pid is not None:
                clear_instance(lock.path, runtime_pid)
            lock.release()

    app = FastAPI(title="ezur", version=__version__, lifespan=lifespan)
    app.state.backtest_lock = asyncio.Lock()
    app.state.mode = mode
    app.state.health_path = health_path
    app.state.db_path = db_path
    app.add_middleware(LocalOriginMiddleware)
    # The history and statistics payloads carry hundreds of rows. A local
    # request is cheap, but a compressed body keeps the 500-row trade read and
    # a remote bind from moving the full JSON on every refresh.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.include_router(router)

    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        """Liveness of the process: it does not depend on the engine or the paper."""
        return {"status": "ok", "service": "ezur"}

    @app.get("/health/feed", include_in_schema=False)
    def feed_health() -> dict:
        """The last feed cycle, read from its file: no engine call, no side effect."""
        payload = read_health(app.state.health_path)
        if payload is None:
            return {"status": "unknown"}
        # The file is written by the feed loop. Its "ok" was true when written,
        # not now: a killed process leaves the last record behind. Age it here
        # so the answer is about the present, not about the last write.
        try:
            updated = datetime.fromisoformat(str(payload.get("updated_at")))
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            age_s = max(0.0, (datetime.now(timezone.utc) - updated).total_seconds())
        except (TypeError, ValueError):
            return payload
        payload = dict(payload)
        payload["record_age_s"] = int(age_s)
        if age_s >= 900 and payload.get("status") in {"ok", "starting"}:
            payload["status"] = "stale"
        return payload

    # Pinned path to repo: launched from another folder (Task Scheduler),
    # a relative "frontend/dist" does not exist and the panel is left unmounted.
    dist = app_dir() / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="ui")
    return app


app = create_app()


def _build_server(host: str, port: int):
    """One uvicorn server generation over `server.main:app`."""
    import uvicorn

    ensure_console_streams()
    config = uvicorn.Config(
        "server.main:app", host=host, port=port, log_level="info", access_log=False
    )
    return uvicorn.Server(config)


def account_lock_busy() -> bool:
    """True when another process already holds the account lock.

    A second start must exit, not retry: the restart supervisor would keep a
    duplicate worker alive forever, each one waiting for a lock it can never
    take. The keepalive and the logon entry can both fire at the same time.
    """
    from .instance_lock import InstanceAlreadyRunning, InstanceLock

    _, db_path = resolve_paths()
    lock = InstanceLock(Path(db_path).with_name(Path(db_path).stem + ".lock"))
    try:
        lock.acquire()
    except InstanceAlreadyRunning:
        return True
    lock.release()
    return False


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the app with the restart supervisor: crash -> back off -> come back.

    A second generation builds a new uvicorn server and, inside it, a fresh
    `create_app()` is NOT made: the module-level `app` is reused so the
    open WebSocket clients simply reconnect after the update restart. The
    updated Python code is the code already loaded in a source run; a packaged
    build swaps the exe and spawns it, so the old process exits cleanly.

    `EZUR_RESTART_APP` (default on) turns the loop off for a single shot run.
    A second start (the account lock is held or the port already has a
    listener) returns at once instead of starting a duplicate supervisor.
    """
    from .env import env_flag
    from .runtime import port_in_use

    ensure_console_streams()
    app.state.port = port
    app.state.host = host
    if account_lock_busy():
        logger.info("another instance already uses this account; exiting")
        return
    if port_in_use(host, port):
        logger.info("port %s is already in use on %s; exiting", port, host)
        return
    if not env_flag("RESTART_SUPERVISOR", True):
        _build_server(host, port).run()
        return

    from .autostart import RestartSupervisor, ensure_autostart

    # Start with Windows: one Run entry, idempotent, never fatal.
    try:
        ensure_autostart(enabled=env_flag("AUTOSTART", True))
    except Exception:  # noqa: BLE001 - a restricted registry must not stop the app
        logger.exception("could not register the logon entry")

    supervisor = RestartSupervisor(
        lambda: _build_server(host, port),
        should_stop=lambda: bool(getattr(app.state, "instance_busy", False)) or port_in_use(host, port),
    )
    app.state.supervisor = supervisor
    supervisor.start()
    try:
        while supervisor.running:
            import time

            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        supervisor.stop()
