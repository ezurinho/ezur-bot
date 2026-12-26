"""Trading engine.

Owns the cycle: session detection, execution, strategy evaluation, risk
authorisation, persistence and snapshot emission. It knows nothing about any
instrument name or any strategy rule.
"""

from __future__ import annotations

import asyncio
import csv
import json
import math
import random
import time
import logging
from collections import deque
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

from .config import Settings
from .db import Store
from .equity import BookError, audit as equity_audit
from .execution import ExecutionEngine, FundingSchedule
from .market.feed import MarketFeed
from .market.sessions import Calendar
from .models import (
    FLAT_EPSILON,
    Bar,
    DayStats,
    EngineState,
    Order,
    PortfolioState,
    Position,
    Quote,
    RiskDecision,
    SessionInfo,
    Tick,
    TradeRecord,
)
from .paper_goal import paper_goal as compute_paper_goal
from .paper_log import paper_events as compute_paper_events
from .journal_features import (
    closed_features,
    correlation_to_btc,
    skipped_features,
    strategy_filter_skip,
)
from .rejections import (
    REJECTION_LEDGER_KEY,
    REJECTION_RECENT_LIMIT,
    execution_rejection_message,
    explain_rejection,
    record_rejection,
    rejection_window_count,
)
from .risk import RiskManager
from .resample import BarAggregator, timeframe_minutes
from .edge import EdgeGuard, measure_path
from .snapshot import SnapshotBuilder
from .stats import aggregate
from .strategy.base import BaseStrategy, MarketData, Phase, Signal, StrategyOutput
from .strategy.indicators import atr
from .strategy.registry import resolve_strategy
from .timeutil import (
    now_utc,
    parse_hhmm,
    same_session,
    session_open_utc,
)

logger = logging.getLogger(__name__)

# One event per rejection reason per window keeps the console readable.
REJECTION_LOG_INTERVAL_S = 120

# At 50x replay a snapshot per tick is ~3.4 MiB/s per client for no benefit:
# the UI cannot render faster than this and the payload carries full candles.
SNAPSHOT_MIN_INTERVAL_S = 0.1

# Pause between looped replays so the restart is visible in the console.
RESTART_PAUSE_S = 0.5

# A live feed that raises is rebuilt instead of ending the night. The wait
# doubles from here to the cap, with jitter, and a healthy stream resets it.
LIVE_RETRY_BASE_S = 1.0
LIVE_RETRY_MAX_S = 60.0
# A stream that stayed up long enough is healthy: the next drop starts again at
# the base wait instead of sitting at the cap for the rest of the night.
LIVE_STABLE_TICKS = 3
LIVE_STABLE_S = 60.0


def next_live_attempt(attempt: int, ticks: int, elapsed_s: float) -> int:
    """The step for the next failure, reset by a stream that ran well."""
    if ticks >= LIVE_STABLE_TICKS and elapsed_s >= LIVE_STABLE_S:
        return 1
    return attempt + 1


def retry_wait(attempt: int, rng=random.uniform) -> float:
    """Seconds before the next rebuild, with the cap applied after jitter."""
    base = LIVE_RETRY_BASE_S * (2 ** min(max(attempt, 1) - 1, 10))
    return min(LIVE_RETRY_MAX_S, base * float(rng(0.8, 1.2)))


MAX_BARS = 500
# The signal keys seen are saved limited: the list grows one per candle
# armed and only the recent section is of interest so as not to rearrange a crossing.
SEEN_SIGNAL_LIMIT = 500
# The chart can look further back than the strategy: 500 30m candles
# They need 15,000 1m candles. This buffer does not travel in the snapshot.
CHART_MAX_BARS = 16_000
WATCHDOG_INTERVAL_S = 30
PENDING_ORDER_TTL_S = 120
# Providers whose candles arrive in real time: the wall clock can age them and
# stale data blocks new entries. `public` reads closed public candles.
LIVE_PROVIDERS = {"okx", "live", "public"}
EXECUTION_REJECTIONS = {
    "below_min_notional",
    "gap_through_stop",
    "gap_through_target",
    "risk_budget_exceeded",
}

SnapshotHook = Callable[[dict[str, Any]], Awaitable[None] | None]


class TradingEngine:
    def __init__(
        self,
        settings: Settings,
        store: Store,
        feed: MarketFeed | None = None,
        strategy: BaseStrategy | None = None,
        mode: str = "paper",
        feed_factory: Callable[[Settings], MarketFeed] | None = None,
        strategy_factory: Callable[[Settings], Any] | None = None,
        notifier: Any | None = None,
        broker: Any | None = None,
    ) -> None:
        self.settings = settings
        self.notifier = notifier
        self.store = store
        self.calendar = Calendar.from_config(settings.calendar)
        self.feed = feed
        self.feed_factory = feed_factory
        self.strategy_factory = strategy_factory
        self._strategy_key = _strategy_key(settings)
        self.strategy = strategy or resolve_strategy(
            settings.strategy.id, settings.strategy.params
        )
        if mode == "live" and not settings.live.can_start():
            raise RuntimeError("LIVE requires an implemented adapter, live_enabled and confirmation")
        self.mode = mode
        self.broker = broker
        if mode == "live" and broker is None:
            from .broker import BrokerError, build_live_broker

            try:
                self.broker = build_live_broker(settings)
            except BrokerError as error:
                raise RuntimeError(f"LIVE broker is not ready: {error}") from None
        self.risk = RiskManager(settings.risk)
        self.execution = ExecutionEngine(
            settings.execution,
            {item.symbol: item for item in settings.instruments.items},
            mode=mode,
            funding_schedule=_funding_schedule(settings),
            broker=self.broker,
        )
        self.builder = SnapshotBuilder(settings, store)
        self.builder.strategy_meta = {
            "id": self.strategy.id,
            "name": getattr(self.strategy, "name", self.strategy.id),
            "version": self.strategy.version,
        }
        self.state = EngineState(
            status="stopped",
            mode=mode,  # type: ignore[arg-type]
            provider=settings.feed.provider,
            equity=settings.risk.initial_capital,
        )
        self.edge_guard: EdgeGuard | None = None
        self._refresh_edge_guard()
        # Peak equity is what the trailing drawdown guard measures against.
        self.peak_equity = settings.risk.initial_capital
        self._bars: dict[str, list[Bar]] = {
                    symbol: [] for symbol in settings.instruments.symbols
        }
        # Last quote by instrument; empty in replay/simulator.
        self._quotes: dict[str, Quote] = {}
        self._chart_bars: list[Bar] = []
        self._chart_symbol: str | None = None
        self._aggregated = self._aggregators_for(settings)
        self._aggregated_minutes = timeframe_minutes(settings.strategy.timeframe)
        # Signal timeframe aggregators (what the strategy reads)
        self._signal_aggregated = self._signal_aggregators_for(settings)
        self._signal_minutes = timeframe_minutes(
                    settings.strategy.timeframe_signal or settings.strategy.timeframe
        )
        self._bar_index = 0
        self._last_signal_ts: datetime | None = None
        self._output: StrategyOutput | None = None
        self._subscribers: list[SnapshotHook] = []
        self._task: asyncio.Task[None] | None = None
        self._watchdog_task: asyncio.Task[None] | None = None
        self._lifecycle_lock = asyncio.Lock()
        self.last_exit_ts: datetime | None = None
        # Pending re-entry plan after a stop-out (None when off or unused).
        self._reentry: dict | None = None
        self._previous_tick_ts: datetime | None = None
        # Latest feed quality that was already announced; avoid repeating the notice in
        # each turn of the watchdog while the situation does not change.
        self._last_feed_quality = "unknown"
        # Quality that was warned about. The first read only fixes the line
        # basis: a recall of that reading is not a real warning.
        self._feed_alerted_quality: str | None = None
        # Run boundary: the above candles are bootstrap backfill,
        # not live data that should generate an operational alert.
        self._run_started_at: datetime | None = None
        # First accepted candle of a live tick. Feed backfill does not count:
        # readiness should not declare the feed operational just because of its history.
        self._first_live_bar_ts: datetime | None = None
        # Reason why the automatic start did not leave the engine operational.
        # It is a deliberate stop: the watchdog warns, but does not restart.
        self.startup_block: dict[str, str] | None = None
        # Last session that the engine has resolved. It is persisted to be able to close
        # your summary if the session change occurred with the engine stopped.
        self._last_known_session: SessionInfo | None = None
        self._summaries_from: datetime | None = None
        # Backfill barrier: candles prior to the restored position are not
        # process (they would close the operation before it existed).
        self._replay_barrier: datetime | None = None
        self._last_publish_at = 0.0
        self._stats_cache: dict[str, Any] | None = None
        self._paper_goal_cache: dict[str, Any] | None = None
        # Live auto preset: when on, the risk v2 values are re-read from the
        # closed history on every publish (winrate, streak, drawdown, vol, hour).
        self.auto_risk_live = False
        self._last_live_preset: dict[str, Any] | None = None
        # The configured base risk: Auto compares its preset against these
        # numbers and the Brain panel shows them as the base preset.
        self.base_risk = float(self.settings.risk.risk_per_trade_pct)
        self.base_trades = int(self.settings.risk.max_trades_per_day)
        self.base_daily_loss = float(self.settings.risk.max_daily_loss_pct)
        # First accepted candle of a live tick. The startup backfill replay is
        # history, not the present: wall-clock freshness only applies after it.
        self._live_tick_seen = False
        # Intended run state: "running" survives restarts, pauses by hand and
        # updates; only an explicit stop sets "stopped" and keeps the bot off.
        self.intended_status: str | None = None
        self._rejections: dict[str, dict[str, object]] = {}
        # R multiples of the closed book, in close order: the Kelly sizing reads
        # them without a query on every signal.
        self._closed_r: list[float] = []
        # Portfolio members leave the mark to the portfolio engine.
        self.record_marks = True
        # Walk-forward selection: a coin outside this year's list still manages
        # its open trade but does not open a new one.
        self._symbol_allowed = True
        # Portfolio members read every coin's bars through this shared map so
        # market filters (breadth, ETH/BTC, BTC volatility) see the whole market.
        self._shared_bars: dict[str, list[Bar]] | None = None
        # Accumulated of the entire run: `_rejections` is emptied in each session and
        # In a backtest of years only the last day would remain.
        self._rejection_totals: dict[str, int] = {}
        # Last rejected signals with their line readable: the panel has no
        # You guess why the door said no.
        self._rejection_recent: list[dict[str, Any]] = []
        self._restore()
        self._last_known_session = self._stored_session()
        self._load_chart_seed()
        if self.state.session is None:
            self.state.session = self._session_at(now_utc())
        if self._last_known_session is None:
            self._last_known_session = self.state.session
        self._restore_day_stats()
        self.equity_audit = self._equity_snapshot()
        if not self.equity_audit["ok"]:
            self.state.block_reason = "equity_mismatch"
            self.state.block_detail = "the equity does not match the trade book"
            logger.error(
                "equity doesn't fit the book: %s",
                ", ".join(self.equity_audit["issues"]),
            )

    def _refresh_edge_guard(self) -> None:
        """Measures benefit versus cost once per startup.

        Only paper/live: a backtest is the measurement and cannot be vetoed with its
        own result. Without evidence there is no guard, one is not invented."""
        guard = (
            measure_path(self.settings.promotion.evidence, self.settings)
            if self.mode in {"paper", "live"}
            else None
        )
        self.edge_guard = guard
        self.builder.edge_guard = guard
        if self.state.block_reason == "edge_below_cost" and (
            guard is None or guard.passes is not False
        ):
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0

    # --- lifecycle --------------------------------------------------------
    def _equity_snapshot(self) -> dict[str, Any]:
        """The guard only applies to engines with a persistent base.

        Backtest, simulations and walk-forward use `:memory:`: there is no
        saved curve that can contradict the book, and open the path as
        file would fail. The real paper is audited."""
        if self.mode not in {"paper", "live"} or str(self.store.path) == ":memory:":
            return {
                "ok": True,
                "uninitialized": True,
                "issues": [],
                "differences": {},
            }
        try:
            return equity_audit(
                self.store.path, self.settings.risk.initial_capital, self.mode
            )
        except BookError as error:
            return {
                "ok": False,
                "uninitialized": False,
                "issues": ["unreadable_book"],
                "differences": {"error": str(error)},
            }

    def _require_reconciled_equity(self) -> None:
        """The starter cannot operate on a deviated curve or state.

        It is recalculated with each attempt: if someone corrected the base with
        `python -m server.equity --apply` while the process was stopped,
        the next boot should be able to continue without restarting the process."""
        self.equity_audit = self._equity_snapshot()
        if self.equity_audit["ok"]:
            return
        self.state.status = "error"
        self.state.block_reason = "equity_mismatch"
        detail = ", ".join(self.equity_audit["issues"]) or "unknown"
        self.state.block_detail = f"the equity does not match the trade book: {detail}"
        self._event(
            "error",
            "accounting",
            "blocked start: equity doesn't fit the book",
            {
                "issues": self.equity_audit["issues"],
                "differences": self.equity_audit["differences"],
            },
        )
        raise RuntimeError(
            "equity does not fit the book ("
            f"{detail}). Rebuild the account and start again."
        )

    def rebuild_equity(self) -> dict[str, Any]:
        """Rebuild the saved account from the trade book and clear the block.

        The book is the only truth: the curve, the saved state and the derived
        pnl_net are rewritten from it, with a copy of the database kept first.
        A clean account is left untouched.
        """
        from . import equity as equity_tool

        backup_dir = None
        if str(self.store.path) != ":memory:":
            backup_dir = Path(self.store.path).parent / "backups"
        result = equity_tool.repair(
            self.store.path,
            self.settings.risk.initial_capital,
            backup_dir=backup_dir,
            mode=self.mode,
        )
        self.equity_audit = self._equity_snapshot()
        if result.get("ok"):
            if self.state.block_reason == "equity_mismatch":
                self.state.block_reason = None
                self.state.block_detail = None
            if self.state.status == "error":
                self.state.status = "stopped"
            self._restore()
            self._restore_day_stats()
            self._event(
                "warn",
                "accounting",
                "account rebuilt from the trade book",
                {
                    "backup": result.get("backup"),
                    "issues": (result.get("before") or {}).get("issues", []),
                },
            )
            self._persist()
        return result

    def mark_startup_blocked(self, code: str, message: str) -> None:
        """It records a blocked start without turning it into a crash.

        The first reason remains: if config and equity fail at the same time, the
        operator sees the root cause and not a chain of symptoms."""
        if self.startup_block is None:
            self.startup_block = {"code": code, "message": message}

    def start(self) -> None:
        self.invalidate_publish()
        if self.state.emergency:
            raise RuntimeError("emergency stop is active; disable it first")
        self._require_reconciled_equity()
        if self.state.block_reason == "equity_mismatch":
            self.state.block_reason = None
            self.state.block_detail = None
        self.startup_block = None
        self.state.status = "running"
        self.intended_status = "running"
        self._run_started_at = now_utc()
        self._first_live_bar_ts = None
        self._live_tick_seen = False
        self._event("info", "engine", "engine started", {"mode": self.mode})
        self._catch_up_daily_summary()
        self._check_paper_goal_alert()
        self._persist()

    def pause(self) -> None:
        self.invalidate_publish()
        if self.state.status == "running":
            self.state.status = "paused"
            # Pausing by hand does not change the intent: the next boot or
            # update resumes alone instead of sitting paused forever.
            if self.intended_status is None:
                self.intended_status = "running"
            self._event("info", "engine", "engine paused")
            self._persist()

    def stop(self) -> None:
        self.invalidate_publish()
        self.state.status = "stopped"
        self.intended_status = "stopped"
        self._event("info", "engine", "engine stopped")
        self._persist()

    def emergency_on(self) -> None:
        self.invalidate_publish()
        self.state.emergency = True
        self.state.block_reason = "emergency_active"
        self.state.block_detail = "the emergency stop is on"
        self.execution.cancel_all()
        self.state.status = "paused"
        self._event("warn", "risk", "emergency stop on")
        self._persist()

    def emergency_off(self) -> None:
        self.invalidate_publish()
        self.state.emergency = False
        if self.state.block_reason == "emergency_active":
            self.state.block_reason = None
            self.state.block_detail = None
        self._event("info", "risk", "emergency stop off")
        self._persist()

    def subscribe(self, hook: SnapshotHook) -> None:
        self._subscribers.append(hook)

    def update_settings(self, settings: Settings) -> None:
        """Apply validated settings at runtime without restarting the process."""
        exposed = {
            order.symbol for order in self.execution.orders if order.status == "pending"
        }
        if self.execution.position is not None:
            exposed.add(self.execution.position.symbol)
        if exposed:
            new_symbols = set(settings.instruments.symbols)
            missing = exposed - new_symbols
            old_primary = self.settings.instruments.primary
            if missing or settings.instruments.primary != old_primary:
                raise ValueError(
                    "cannot change the main instrument or remove one with exposure"
                )

        next_calendar = Calendar.from_config(settings.calendar)
        # Build before touching status: If the feed or plugin rejects the
        # configuration, the engine continues with the last one that was valid.
        next_strategy_key = _strategy_key(settings)
        next_strategy = (
            self.strategy_factory(settings)
            if self.strategy_factory is not None and next_strategy_key != self._strategy_key
            else None
        )
        next_feed = self.feed_factory(settings) if self.feed_factory is not None else None
        next_timeframe = timeframe_minutes(settings.strategy.timeframe)
        next_signal_timeframe = timeframe_minutes(
            settings.strategy.timeframe_signal or settings.strategy.timeframe
        )
        phases_changed = (
            next_strategy is not None
            or next_feed is not None
            or next_timeframe != self._aggregated_minutes
            or next_signal_timeframe != self._signal_minutes
        )

        self.settings = settings
        self.calendar = next_calendar
        self.state.provider = settings.feed.provider
        self.risk = RiskManager(settings.risk)
        self.execution.config = settings.execution
        self.execution.instruments = {
            item.symbol: item for item in settings.instruments.items
        }
        self.builder.settings = settings
        if phases_changed:
            self.builder.reset_phase_tracking()
        self._refresh_edge_guard()
        self.invalidate_stats()
        if next_strategy is not None:
            self.strategy = next_strategy
            self._strategy_key = next_strategy_key
            self._output = None
            self._rejections.clear()
            if self.state.block_reason not in {"equity_mismatch", "emergency_active"}:
                self.state.block_reason = None
                self.state.block_detail = None
                self.state.block_count = 0
        self._sync_strategy_meta()
        for symbol in settings.instruments.symbols:
            self._bars.setdefault(symbol, [])
        minutes = next_timeframe
        if minutes != self._aggregated_minutes:
            # Another framework is another system: buckets from the previous one are not mixed
            # with the new ones, and the strategy heats up again.
            self._aggregated_minutes = minutes
            self._aggregated = self._aggregators_for(settings)
        if next_strategy is not None or next_signal_timeframe != self._signal_minutes:
            self._signal_minutes = next_signal_timeframe
            self._signal_aggregated = self._signal_aggregators_for(settings)
        if next_feed is not None and self.feed is not None:
            self.feed = next_feed
            self._bars = {symbol: [] for symbol in settings.instruments.symbols}
            self._chart_bars = []
            self._chart_symbol = None
            self._aggregated = self._aggregators_for(settings)
            self._previous_tick_ts = None
            self.state.bars_available = 0
            self.state.last_bar_ts = None
            if self.state.status == "running":
                try:
                    asyncio.get_running_loop().create_task(self.refresh_task())
                except RuntimeError:
                    pass
        if self.state.status == "running":
            try:
                self._start_watchdog()
            except RuntimeError:
                pass

    def _sync_strategy_meta(self) -> None:
        self.builder.strategy_meta = {
            "id": self.strategy.id,
            "name": getattr(self.strategy, "name", self.strategy.id),
            "version": self.strategy.version,
        }

    async def refresh_task(self) -> None:
        async with self._lifecycle_lock:
            if self.state.status in {"stopped", "error"}:
                return
            await self._stop_tasks_unlocked()
            if self.state.status in {"stopped", "error"}:
                return
            self._start_task_unlocked()

    async def run(self) -> None:
        if self.feed is None:
            raise RuntimeError("engine has no feed")
        delay = 1.0 / max(self.settings.feed.replay_speed, 0.01)
        stream = getattr(self.feed, "iter_ticks_async", None)
        try:
            if stream is not None:
                # Live venues pace themselves; the engine must not sleep between
                # ticks or it would fall behind the market. A dropped venue is
                # retried here, with a growing wait, instead of ending the run.
                await self._run_live_resilient()
                return
            while True:
                for tick in self.feed.iter_ticks():
                    self._process(tick)
                    await self._publish()
                    await asyncio.sleep(delay)
                if not self.settings.feed.loop_sessions or self.state.status != "running":
                    break
                # A looped demo replay starts the session again from scratch: the
                # bars are rebuilt, the trades and the equity keep accumulating.
                self._bars = {symbol: [] for symbol in self.settings.instruments.symbols}
                self._chart_bars = []
                self._chart_symbol = None
                self._aggregated = self._aggregators_for(self.settings)
                self.builder.reset_phase_tracking()
                self._previous_tick_ts = None
                self.state.bars_available = 0
                self.state.last_bar_ts = None
                if self.feed_factory is not None:
                    self.feed = self.feed_factory(self.settings)
                self._event("info", "engine", "replay restarted", {"mode": "loop"})
                await asyncio.sleep(RESTART_PAUSE_S)
            if self.state.status == "running":
                # The feed ended and looping is off: claiming "running" would be a lie.
                self.state.status = "stopped"
                self._event("info", "engine", "replay finished")
                self._persist()
                await self._publish()
        except asyncio.CancelledError:
            raise
        except Exception as error:  # a dead replay loop must be visible, not silent
            logger.exception("replay loop failed")
            self.state.status = "error"
            self._event("error", "engine", f"loop stopped: {error}")
            self._persist()

    async def _run_live(
        self, stream: Any, on_tick: Callable[[], None] | None = None
    ) -> None:
        async for tick in stream():
            self._process(tick)
            await self._publish()
            if on_tick is not None:
                on_tick()
        # A live stream that ends is a stop, not a pause.
        if self.state.status == "running":
            self.state.status = "stopped"
            self._event("info", "engine", "feed en vivo terminado")
            self._persist()
            await self._publish()

    async def _run_live_resilient(self) -> None:
        """Keep a live session alive across venue failures.

        A backfill that fails used to end `run()` with status error: the bot
        was dead until someone opened the dashboard. The feed is rebuilt with
        a growing wait; only a stream that ends cleanly stops the session.
        """
        attempt = 0
        while self.state.status == "running":
            feed = self.feed
            stream = getattr(feed, "iter_ticks_async", None) if feed is not None else None
            if stream is None:
                raise RuntimeError("engine has no feed")
            started = time.monotonic()
            ticks = 0

            def note_tick() -> None:
                nonlocal ticks
                ticks += 1

            try:
                await self._run_live(stream, note_tick)
                return
            except asyncio.CancelledError:
                raise
            except Exception as error:
                if self.feed_factory is None:
                    # Without a factory there is nothing to rebuild: the
                    # caller keeps the old error path.
                    raise
                attempt = next_live_attempt(
                    attempt, ticks, time.monotonic() - started
                )
                wait = retry_wait(attempt)
                logger.warning("live feed failed; rebuilding in %.1f s", wait)
                health = getattr(feed, "health", None)
                if health is not None:
                    health.feed_restarted(wait, error=error)
                self._event(
                    "warn",
                    "feed",
                    f"feed failed: {error}; retrying in {wait:.0f} s",
                )
                await asyncio.sleep(wait)
                self.feed = self.feed_factory(self.settings)
                self._event("info", "feed", "feed restarted")

    def _start_watchdog(self) -> None:
        if self.mode not in {"paper", "live"} or self.state.provider not in LIVE_PROVIDERS:
            return
        if self._watchdog_task is None or self._watchdog_task.done():
            self._watchdog_task = asyncio.create_task(self._watchdog())

    async def _watchdog(self) -> None:
        while True:
            await asyncio.sleep(WATCHDOG_INTERVAL_S)
            if self._task is None or self._task.done():
                return
            try:
                if self._check_live_freshness():
                    await self._publish()
            except Exception:
                logger.exception("freshness watchdog failed; continue watching")

    def _cancel_stale_pending(self) -> None:
        if self.state.block_reason != "stale_data":
            self.state.block_reason = "stale_data"
            self.state.block_detail = "the feed is stale"
            self.state.block_count = 0
        if not self.execution.has_pending():
            return
        cancelled = self.execution.cancel_all()
        self.state.orders = list(self.execution.orders)
        self._event(
            "warn",
            "risk",
            "pending order canceled due to obsolete data",
            {"cancelled": cancelled},
        )

    def _freshness_limits_ms(self) -> tuple[int, int]:
        """Age limits for the feed's bar interval.

        One-minute feeds keep the original 3 and 15 minute limits. A public
        feed delivers closed bars at the strategy timeframe, so a 4h bar that
        closes on time is already 0 minutes old and stays fresh until 3
        minutes after the next close; 15 minutes later it is stale and new
        entries are blocked.
        """
        if self.state.provider == "public":
            tf_ms = max(1, int(self._aggregated_minutes or 1)) * 60_000
            return tf_ms + 180_000, tf_ms + 900_000
        return 180_000, 900_000

    def _pending_ttl_s(self) -> float:
        """How long a pending order may wait for its next candle.

        A public feed delivers closed bars at the strategy timeframe: a 4h
        order waits up to 4h for the next bar, so the 1m TTL canceled it
        before it could fill.
        """
        if self.state.provider == "public":
            return max(
                float(PENDING_ORDER_TTL_S),
                self._aggregated_minutes * 60.0 + 120.0,
            )
        return float(PENDING_ORDER_TTL_S)

    def _check_live_freshness(self, tick_ts: datetime | None = None) -> bool:
        """Aging live data and canceling pending entries even without ticks."""
        if self.mode not in {"paper", "live"} or self.state.provider not in LIVE_PROVIDERS:
            return False
        stamp = tick_ts or self.state.last_bar_ts
        if stamp is None:
            return False
        before = (self.state.quality, self.state.staleness_ms, self.state.block_reason)
        age_ms = max(0.0, (now_utc() - _aware(stamp)).total_seconds() * 1000)
        ok_ms, stale_ms = self._freshness_limits_ms()
        self.state.staleness_ms = max(self.state.staleness_ms, int(age_ms))
        if age_ms > stale_ms:
            self.state.quality = "stale"
        elif age_ms > ok_ms:
            self.state.quality = "degraded"
        else:
            self.state.quality = "ok"
        if self.state.quality == "stale":
            self._cancel_stale_pending()
        elif self.execution.has_pending():
            expired = self.execution.expire_pending(self._pending_ttl_s(), now_utc())
            if expired:
                self.state.orders = list(self.execution.orders)
                self.state.block_reason = "stale_order"
                self.state.block_detail = "the pending order outlived its time to live"
                self.state.block_count = 0
                self._event(
                    "warn",
                    "execution",
                    "pending order canceled due to old signal",
                    {"expired": expired},
                )
        self._announce_feed_quality(age_ms, stamp)
        return before != (self.state.quality, self.state.staleness_ms, self.state.block_reason)

    def _announce_feed_quality(self, age_ms: float, stamp: datetime) -> None:
        quality = self.state.quality
        previous = self._last_feed_quality
        if quality == previous:
            return
        self._last_feed_quality = quality
        # The first reading only fixes the baseline: starting with an old candle
        # must not report "stale" before a fresh tick arrives.
        if previous == "unknown":
            return
        minutes = age_ms / 60_000
        meta = {
            "previous": previous,
            "quality": quality,
            "age_s": round(age_ms / 1000, 1),
            "last_bar_ts": _aware(stamp).isoformat(),
        }
        if quality == "stale":
            self._feed_alerted_quality = quality
            self._event(
                "error",
                "feed",
                f"outdated feed: last candle {minutes:.0f} min ago; entries blocked",
                meta,
                force=True,
            )
        elif quality == "degraded" and previous == "ok":
            self._feed_alerted_quality = quality
            self._event(
                "warn",
                "feed",
                f"delayed feed: last candle ago{minutes:.0f} min",
                meta,
                force=True,
            )
        elif quality == "ok" and previous in {"degraded", "stale"}:
            if self._feed_alerted_quality is None:
                return
            self._feed_alerted_quality = None
            self._event(
                "info",
                "feed",
                "feed recovered: fresh data again",
                meta,
                force=True,
            )

    async def _stop_tasks_unlocked(self) -> None:
        if self._watchdog_task is not None and not self._watchdog_task.done():
            self._watchdog_task.cancel()
            try:
                await self._watchdog_task
            except asyncio.CancelledError:
                pass
        self._watchdog_task = None
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    def _start_task_unlocked(self) -> None:
        self._require_reconciled_equity()
        self._run_started_at = now_utc()
        self._first_live_bar_ts = None
        # Each consumer starts with an empty history: a replay or backfill does not
        # duplicates candles that were already on the chart.
        self._bars = {symbol: [] for symbol in self.settings.instruments.symbols}
        self._chart_bars = []
        self._chart_symbol = None
        self._previous_tick_ts = None
        self.builder.reset_phase_tracking()
        if self.execution.position is not None:
            self._replay_barrier = self.execution.position.opened_ts
        self._task = asyncio.create_task(self.run())
        self._start_watchdog()

    async def start_task(self) -> None:
        async with self._lifecycle_lock:
            if self.state.status in {"stopped", "error"}:
                return
            await self._stop_tasks_unlocked()
            if self.state.status in {"stopped", "error"}:
                return
            self._start_task_unlocked()

    async def stop_task(self) -> None:
        async with self._lifecycle_lock:
            await self._stop_tasks_unlocked()

    # --- cycle ------------------------------------------------------------
    def _ingest_bars(self, tick: Tick) -> None:
        """Adds candles to buffers without executing or evaluating.

        The backfill of a reset brings the story the strategy needs
        to exit ``warmup``. Before, it was discarded entirely so as not to close the
        position restored with candles prior to its entry, and the bot
        It stayed warm for hours. Now those candles feed only the
        indicators; the execution continues starting at the position barrier."""
        primary = self.settings.instruments.primary
        needed = max(self.strategy.warmup_requirements().bars.values(), default=0)
        bar_limit = max(MAX_BARS, needed + 1)
        for symbol, bar in tick.bars.items():
            if symbol not in self._bars:
                continue
            self._bars[symbol].append(bar)
            # A strategy with warmup greater than the general cap could never
            # exit warm-up. The limit grows only what she declares.
            del self._bars[symbol][:-bar_limit]
            if symbol == primary:
                if self._chart_symbol != primary:
                    self._chart_bars = []
                    self._chart_symbol = primary
                self._chart_bars.append(bar)
                del self._chart_bars[:-CHART_MAX_BARS]
            # Execution timeframe aggregator
            aggregator = self._aggregated.get(symbol)
            if aggregator is not None:
                aggregator.add(bar)
                aggregator.close_closed(tick.ts)
            # Signal timeframe aggregator
            sig_aggregator = self._signal_aggregated.get(symbol)
            if sig_aggregator is not None:
                sig_aggregator.add(bar)
                sig_aggregator.close_closed(tick.ts)

    def _process(self, tick: Tick) -> None:
        if not self._begin_tick(tick):
            return
        self._process_symbol(tick, self._session_at(tick.ts))
        self._finish_tick(tick)

    def _begin_tick(self, tick: Tick) -> bool:
        """Shared start of a tick: backfill, barrier, dedupe, session, freshness.

        Returns False when the tick was consumed without trading (startup
        backfill, a candle before the restored position, or a repeated one).
        """
        # The startup backfill replays hours of old candles in milliseconds.
        # Those candles feed the indicators, but they must not execute orders
        # or open trades in the live book: a restart would add historical
        # trades that happened before the process existed.
        if not getattr(tick, "live", True):
            self._ingest_bars(tick)
            self._previous_tick_ts = tick.ts
            self.state.bars_available = len(
                self._bars.get(self.settings.instruments.primary, [])
            )
            return False
        # A backfilled feed repeats previous candles to the restored position.
        # Those candles do feed the indicators, but not the execution: use them
        # to manage the position I would close it “in the past”.
        barrier = self._replay_barrier
        if barrier is not None and tick.ts < barrier:
            self._ingest_bars(tick)
            self._previous_tick_ts = tick.ts
            self.state.bars_available = len(
                self._bars.get(self.settings.instruments.primary, [])
            )
            return False
        if barrier is not None:
            self._replay_barrier = None
            self._event(
                "info",
                "engine",
                "the market reached the restored position",
                {"since": barrier.isoformat()},
            )

        # The feed can repeat or deliver out of order an already processed candle
        # (backfill that overlaps with polling, reconnection). Running it would close
        # a position with an old bar and the book would end with an exit
        # prior to the entrance, which is an impossible line.
        previous = self._previous_tick_ts
        if previous is not None and tick.ts <= previous:
            return False

        session = self._session_at(tick.ts)

        if not same_session(self.state.session, session):
            self._on_new_session(session)

        self._ingest_bars(tick)

        # The measured spread is set before executing: the same candle that triggers
        # An order uses the bid/ask of that tick, not the previous candle.
        self._quotes = dict(tick.quotes)
        self.execution.set_quotes(tick.quotes)

        self.state.session = session
        self.state.last_bar_ts = tick.ts
        if getattr(tick, "live", True) and self._first_live_bar_ts is None:
            self._first_live_bar_ts = tick.ts
        primary = self.settings.instruments.primary
        self.state.bars_available = len(self._bars.get(primary, []))
        # Freshness is measured against the previous tick, not the wall clock:
        # a replay of an old session is not stale, a stalled feed is.
        gap_ms = 0.0
        if self._previous_tick_ts is not None:
            gap_ms = (tick.ts - self._previous_tick_ts).total_seconds() * 1000
        self.state.staleness_ms = max(0, int(gap_ms))
        ok_ms, stale_ms = self._freshness_limits_ms()
        if self._previous_tick_ts is None:
            self.state.quality = "ok"
        elif gap_ms <= ok_ms:
            self.state.quality = "ok"
        elif gap_ms <= stale_ms:
            self.state.quality = "degraded"
        else:
            self.state.quality = "stale"
        self._previous_tick_ts = tick.ts
        if getattr(tick, "live", True):
            # The startup backfill (`live=False`) replays hours of old candles
            # in milliseconds. Measuring those against the wall clock said
            # "outdated feed: last candle 375 min ago" on every start and
            # blocked entries while the history was being fed. Freshness is
            # about the live market; gap-based quality above still applies.
            self._live_tick_seen = True
            self._check_live_freshness(tick.ts)
        return True

    def _process_symbol(self, tick: Tick, session: SessionInfo) -> None:
        """Per-symbol work of a tick: orders, exits, evaluation, rejections."""
        rejections_before = dict(self._rejection_totals)
        execution_rejections: list[tuple[str, str]] = []
        self._bar_index += 1
        for event in self.execution.on_bar(tick.bars, bar_index=self._bar_index):
            if event.type == "exit" and event.trade is not None:
                self._on_trade_closed(event.trade)
            elif event.type == "fill":
                self._event(
                    "info",
                    "execution",
                    "order executed",
                    {"symbol": event.symbol, "price": event.price, "units": event.units},
                    notify=False,
                )
                self._notify_position_open()
            elif event.type == "cancel":
                # The cancel event carries the figures. Build the sentence here
                # so the state and the rejection book show the reason, not the
                # generic "order not executed".
                detail = execution_rejection_message(event.reason, event.diagnostics)
                if event.reason in EXECUTION_REJECTIONS:
                    execution_rejections.append((event.reason, detail))
                    self.state.block_reason = event.reason
                    self.state.block_detail = detail
                self._event(
                    "warn",
                    "execution",
                    "order not executed",
                    {
                        "symbol": event.symbol,
                        "units": event.units,
                        "reason": event.reason,
                        "detail": detail,
                        "diagnostics": event.diagnostics,
                    },
                )

        if not execution_rejections and self.state.block_reason in EXECUTION_REJECTIONS:
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0

        self._update_trailing_stop()
        self._maybe_arm_breakeven(tick)
        self._update_trailing_r(tick)
        self._maybe_partial_exit(tick)
        self._maybe_close_at_time_stop(tick)

        if self.execution.position is None and self.state.position is not None:
            self.state.position = None
        if self.execution.position is not None and self.settings.risk.close_at_session_end:
            self._maybe_close_at_session_end(tick, session)
        self.state.position = self.execution.position
        self.state.orders = list(self.execution.orders)

        self._expire_blocks(tick.ts)
        if self.state.status == "running":
            self._evaluate(tick, session)
        for reason, detail in execution_rejections:
            # If the evaluation of this candle already counted the same reason, do not duplicate.
            if self._rejection_totals.get(reason, 0) == rejections_before.get(reason, 0):
                self._note_rejection(reason, detail, tick.ts)

    def _finish_tick(self, tick: Tick) -> None:
        # In a backtest the state lives in memory and no one restarts halfway: no
        # there is nothing to restore. Persist it in each candle is ~250,000
        # writes per run that only cost time (17.9 s -> 13.1 s).
        if self.mode != "backtest":
            self._persist()
        self._update_open_risk()
        self._record_equity_point(tick.ts)

    def _record_equity_point(self, stamp: datetime) -> None:
        """Brand to market while there is a position.

        Goes to `equity_marks`, not the audited curve: that curve has a row
        by closed operation. Mixing brands with closures left 463 rows in front
        At 14 trades, he deflected the last point and blocked the start."""
        if not self.record_marks:
            return
        if self.execution.position is None:
            return
        self.store.append_equity_mark(
            self.state.equity + self.state.unrealized, stamp
        )

    def _update_trailing_stop(self) -> None:
        """Raise the stop of the open position with the maximum from the entry.

        It only acts if the spec declares `trail_atr_k`; Without that key the engine will not
        hit the stop. It is executed after processing the candle, so the level
        new rules from the next and never uses the sail path that
        It is still being evaluated."""
        position = self.execution.position
        if position is None:
            return
        params = self.settings.strategy.params or {}
        raw_k = params.get("trail_atr_k")
        if raw_k is None:
            return
        try:
            trail_k = float(raw_k)
            period = int(params.get("atr_period", 14) or 14)
        except (TypeError, ValueError):
            return
        if trail_k <= 0 or period <= 0:
            return
        bars = self._bar_source().get(position.symbol, [])
        if len(bars) < period + 1:
            return
        start = next(
            (index for index, bar in enumerate(bars) if bar.t >= position.opened_ts),
            None,
        )
        if start is None:
            return
        since = bars[start:]
        if not since:
            return
        volatility = atr(bars, period)
        if volatility is None or volatility <= 0:
            return
        tick_size = self.settings.instruments.by_symbol(position.symbol).tick_size
        last_close = since[-1].c
        if position.side == "long":
            candidate = min(
                max(bar.h for bar in since) - trail_k * volatility,
                last_close - tick_size,
            )
            if candidate > position.stop_price:
                position.stop_price = round(candidate, 10)
        else:
            candidate = max(
                min(bar.l for bar in since) + trail_k * volatility,
                last_close + tick_size,
            )
            if candidate < position.stop_price:
                position.stop_price = round(candidate, 10)

    def _maybe_arm_breakeven(self, tick: Tick) -> None:
        """Move the stop to the entry once the open profit reaches `breakeven_at_r`.

        R is measured against the initial stop, not the trailing one, so the
        level does not move when the stop has already been raised. The stop
        only moves in the favourable direction and never past the last close.
        """
        position = self.execution.position
        if position is None:
            return
        trigger = float(self.settings.risk.breakeven_at_r or 0)
        if trigger <= 0:
            return
        initial = position.initial_stop_price or position.stop_price
        risk = abs(position.entry_price - initial)
        if risk <= 0:
            return
        bar = tick.bars.get(position.symbol)
        if bar is None:
            return
        tick_size = self.settings.instruments.by_symbol(position.symbol).tick_size
        if position.side == "long":
            if bar.c < position.entry_price + trigger * risk:
                return
            candidate = min(position.entry_price + tick_size, bar.c - tick_size)
            if candidate > position.stop_price:
                position.stop_price = round(candidate, 10)
        else:
            if bar.c > position.entry_price - trigger * risk:
                return
            candidate = max(position.entry_price - tick_size, bar.c + tick_size)
            if candidate < position.stop_price:
                position.stop_price = round(candidate, 10)

    def _update_trailing_r(self, tick: Tick) -> None:
        """Trail the stop by R once the open profit reaches `trail_after_r`.

        R is the initial risk (entry to the initial stop). The peak is the best
        price of the current bar; the stop follows it by `trail_gap_r` R (0
        uses the trigger, which parks the stop at the entry). The stop only
        moves in the favourable direction and never past the last close.
        """
        position = self.execution.position
        if position is None:
            return
        trigger = float(self.settings.risk.trail_after_r or 0)
        if trigger <= 0:
            return
        gap = float(self.settings.risk.trail_gap_r or 0)
        if gap <= 0:
            gap = trigger
        initial = position.initial_stop_price or position.stop_price
        risk = abs(position.entry_price - initial)
        if risk <= 0:
            return
        bar = tick.bars.get(position.symbol)
        if bar is None:
            return
        tick_size = self.settings.instruments.by_symbol(position.symbol).tick_size
        if position.side == "long":
            peak_r = (bar.h - position.entry_price) / risk
            if peak_r < trigger:
                return
            candidate = min(
                position.entry_price + (peak_r - gap) * risk,
                bar.c - tick_size,
            )
            if candidate > position.stop_price:
                position.stop_price = round(candidate, 10)
        else:
            peak_r = (position.entry_price - bar.l) / risk
            if peak_r < trigger:
                return
            candidate = max(
                position.entry_price - (peak_r - gap) * risk,
                bar.c + tick_size,
            )
            if candidate < position.stop_price:
                position.stop_price = round(candidate, 10)

    def _plan_reentry(self, trade: TradeRecord) -> None:
        """Remember a stopped-out entry so a reclaim can re-enter once."""
        cfg = self.settings.risk
        if cfg.reentry_after_stop <= 0 or trade.exit_reason not in {"stop", "trailing", "breakeven"}:
            return
        if self.execution.position is not None:
            return
        stop = trade.stop_price
        entry = trade.entry_price
        if stop is None:
            return
        if trade.side == "long" and stop >= entry:
            return
        if trade.side == "short" and stop <= entry:
            return
        bars = int(cfg.reentry_window_bars or 3)
        minutes = self._signal_minutes or self._aggregated_minutes or 1
        self._reentry = {
            "symbol": trade.symbol,
            "side": trade.side,
            "failed_entry": entry,
            "stop": stop,
            "target": trade.target_price,
            "attempts": int(cfg.reentry_after_stop),
            "expires_ts": trade.closed_ts + timedelta(minutes=minutes * bars),
        }

    def _maybe_reentry(self, tick: Tick) -> Signal | None:
        """Signal to reclaim the failed entry after a stop-out, or None."""
        plan = self._reentry
        if plan is None:
            return None
        if self.execution.position is not None or self.execution.has_pending():
            return None
        bar = tick.bars.get(plan["symbol"])
        if bar is None:
            return None
        if _aware(tick.ts) > _aware(plan["expires_ts"]):
            self._reentry = None
            return None
        side = str(plan["side"])
        entry = float(plan["failed_entry"])
        reclaim = bar.c > entry if side == "long" else bar.c < entry
        if not reclaim:
            return None
        stop = float(plan["stop"])
        if side == "long" and bar.c <= stop:
            return None
        if side == "short" and bar.c >= stop:
            return None
        target = plan.get("target")
        self._reentry = None
        return Signal(
            key=f"reentry:{plan['symbol']}:{side}:{_aware(tick.ts).isoformat()}",
            side=side,
            reason="re-entry after stop",
            ts=tick.ts,
            stop_price=stop,
            target_price=float(target) if target is not None else None,
            strength=0.5,
        )

    def _maybe_partial_exit(self, tick: Tick) -> None:
        """Take the scale-out fraction once the open profit reaches the trigger.

        Exit is at market at the candle close (with exit slippage). The record
        is a normal closed trade with reason `partial`; the rest of the
        position keeps its entry, initial stop and R.
        """
        cfg = self.settings.risk
        trigger = float(cfg.partial_exit_at_r or 0)
        position = self.execution.position
        if trigger <= 0 or position is None or position.partial_taken:
            return
        bar = tick.bars.get(position.symbol)
        if bar is None:
            return
        initial = position.initial_stop_price or position.stop_price
        risk = abs(position.entry_price - initial)
        if risk <= 0:
            return
        profit_r = (
            (bar.c - position.entry_price) / risk
            if position.side == "long"
            else (position.entry_price - bar.c) / risk
        )
        if profit_r < trigger:
            return
        trade = self.execution.scale_out(
            "partial",
            when=tick.ts,
            fraction=float(cfg.partial_exit_fraction),
            diagnostics={"partial_exit_r": round(profit_r, 4)},
        )
        if trade is None:
            return
        position.partial_taken = True
        self._on_trade_closed(trade)

    def _maybe_pyramid(self, tick: Tick, signal) -> bool:
        """Arm a same-side add when the open position is already in profit.

        The add is `pyramid_add_fraction` of the current units, filled at the
        next open by the normal execution path and capped by
        `max_pyramid_adds`. The original stop and R remain the reference.
        """
        cfg = self.settings.risk
        trigger = float(cfg.pyramid_at_r or 0)
        position = self.execution.position
        if trigger <= 0 or cfg.max_pyramid_adds <= 0 or position is None:
            return False
        if signal.side != position.side or position.pyramid_adds >= cfg.max_pyramid_adds:
            return False
        if self.execution.has_pending():
            return False
        bar = tick.bars.get(position.symbol)
        if bar is None:
            return False
        initial = position.initial_stop_price or position.stop_price
        risk = abs(position.entry_price - initial)
        if risk <= 0:
            return False
        profit_r = (
            (bar.c - position.entry_price) / risk
            if position.side == "long"
            else (position.entry_price - bar.c) / risk
        )
        if profit_r < trigger:
            return False
        spec = self.settings.instruments.by_symbol(position.symbol)
        lot = max(1, spec.lot_size)
        add_units = int(position.units * cfg.pyramid_add_fraction) // lot * lot
        if add_units < lot:
            add_units = lot
        decision = RiskDecision(
            approved=True,
            code="pyramid",
            message="same-side pyramid add",
            units=add_units,
            risk_per_unit=risk,
            risk_budget=0.0,
        )
        order = self.execution.arm(
            decision,
            signal,
            position.symbol,
            bar.c,
            tick.ts,
            purpose="pyramid",
        )
        return order is not None

    def _maybe_exit_on_opposite(self, signal, tick: Tick) -> None:
        """Close the open position when the strategy calls the other side.

        Only runs when `exit_on_opposite` is on and the signal is still fresh.
        The close is at market (reason `opposite`); the same signal then goes
        through the normal risk gate, so the trade can open on the other side
        on the same bar if every limit allows it.
        """
        if not self.settings.risk.exit_on_opposite:
            return
        position = self.execution.position
        if position is None or signal.side == position.side:
            return
        if signal.valid_until is not None:
            live = self.mode in {"paper", "live"} and self.state.provider in LIVE_PROVIDERS
            clock = now_utc() if live else tick.ts
            if _aware(clock) > _aware(signal.valid_until):
                return
        trade = self.execution.close("opposite", when=tick.ts)
        if trade is not None:
            self._on_trade_closed(trade)

    def _bar_limit(self) -> int:
        """Bars kept by the aggregators: the general cap or the strategy warmup."""
        needed = max(self.strategy.warmup_requirements().bars.values(), default=0)
        return max(MAX_BARS, needed + 1)

    def _aggregators_for(self, settings: Settings) -> dict[str, BarAggregator]:
        minutes = timeframe_minutes(settings.strategy.timeframe)
        if minutes <= 1:
            return {}
        limit = self._bar_limit()
        return {
            symbol: BarAggregator(minutes, limit)
            for symbol in settings.instruments.symbols
        }

    def _signal_aggregators_for(self, settings: Settings) -> dict[str, BarAggregator]:
        minutes = timeframe_minutes(
            settings.strategy.timeframe_signal or settings.strategy.timeframe
        )
        if minutes <= 1:
            return {}
        limit = self._bar_limit()
        return {
            symbol: BarAggregator(minutes, limit)
            for symbol in settings.instruments.symbols
        }

    def _bar_source(self) -> dict[str, list[Bar]]:
        """What the strategy reads: closed buckets of the signal timeframe."""
        if self._shared_bars is not None:
            return self._shared_bars
        # Use signal timeframe aggregators if available
        if self._signal_aggregated:
            return {
                symbol: aggregator.bars
                for symbol, aggregator in self._signal_aggregated.items()
            }
        # Fall back to execution timeframe aggregators
        if self._aggregated:
            return {
                symbol: aggregator.bars
                for symbol, aggregator in self._aggregated.items()
            }
        return self._bars

    def _realized_vol_annual(self, symbol: str) -> float | None:
        """Annualized close-to-close volatility of the last `vol_lookback_days`.

        The vol target sizing scales the risk budget by target / realized. It
        reads the same closed bars the strategy sees; with too few bars it
        returns None and the fixed percent stays.
        """
        bars = self._bar_source().get(symbol) or []
        minutes = timeframe_minutes(
            self.settings.strategy.timeframe_signal or self.settings.strategy.timeframe
        )
        if minutes <= 0:
            return None
        per_day = max(1, int(round(1440 / minutes)))
        window = self.settings.risk.vol_lookback_days * per_day
        closes = [bar.c for bar in bars[-(window + 1):] if bar.c > 0]
        if len(closes) < max(20, window // 2):
            return None
        returns = [
            math.log(closes[index] / closes[index - 1])
            for index in range(1, len(closes))
        ]
        mean = sum(returns) / len(returns)
        variance = sum((value - mean) ** 2 for value in returns) / max(1, len(returns) - 1)
        if variance <= 0:
            return None
        return math.sqrt(variance) * math.sqrt(365 * per_day)

    def _strategy_bars(self, clock: datetime) -> dict[str, list[Bar]]:
        """Strategy Candles – Adds the feed to the configured frame.

        OKX delivers 1m. A 15m strategy cannot look at the 1m candle: it
        grouped by UTC cube and the still open cube is discarded, so that the
        signal use the same closure as the backtest."""
        minutes = _timeframe_minutes(self.settings.strategy.timeframe)
        if minutes <= 1:
            return {symbol: list(values) for symbol, values in self._bars.items()}
        step = minutes * 60
        result: dict[str, list[Bar]] = {}
        for symbol, bars in self._bars.items():
            buckets: dict[int, Bar] = {}
            for bar in bars:
                bucket = int(bar.t.timestamp()) // step
                current = buckets.get(bucket)
                if current is None:
                    buckets[bucket] = Bar(
                        t=datetime.fromtimestamp(bucket * step, tz=timezone.utc),
                        o=bar.o,
                        h=bar.h,
                        l=bar.l,
                        c=bar.c,
                        v=bar.v,
                    )
                else:
                    current.h = max(current.h, bar.h)
                    current.l = min(current.l, bar.l)
                    current.c = bar.c
                    current.v += bar.v
            result[symbol] = [
                bar
                for bar in buckets.values()
                if bar.t + timedelta(minutes=minutes) <= clock
            ]
        return result

    def _warmup_progress(self, clock: datetime) -> tuple[bool, str]:
        requirement = self.strategy.warmup_requirements()
        if not requirement.bars:
            return True, ""
        series = self._bar_source()
        for symbol, needed in requirement.bars.items():
            targets = (
                series.values() if symbol == "*" else [series.get(symbol, [])]
            )
            have = min((len(values) for values in targets), default=0)
            if have < needed:
                return False, f"{have}/{needed} candles"
        return True, ""

    def _correlation_block(self, symbol: str, side: str, when: datetime) -> bool:
        """A single-symbol engine has no other open trade to compare with."""
        return False

    def _evaluate(self, tick: Tick, session: SessionInfo) -> None:
        primary = self.settings.instruments.primary
        if not self._symbol_allowed:
            self.state.block_reason = "not_selected"
            self.state.block_detail = "this coin is not in the walk-forward list for this year"
            return
        bars = self._bar_source()
        if not bars.get(primary):
            return
        # A new signal sail for evaluation: with 5 m version, the same
        # 1 hour sail arrived twelve times and repeated the entry and trailing.
        signal_ts = bars[primary][-1].t
        if signal_ts == self._last_signal_ts:
            return
        self._last_signal_ts = signal_ts
        ready, detail = self._warmup_progress(tick.ts)
        if not ready:
            self._output = StrategyOutput(
                state="warmup",
                state_label="Warming up",
                phases=[Phase(key="warmup", label="Warmup", status="active", detail=detail)],
            )
            self.builder.observe_phases(
                self._output, bar_ts=signal_ts, bar_minutes=self._signal_minutes
            )
            return
        md = MarketData(
            session=session,
            clock=tick.ts,
            primary=primary,
            bars=bars,
            params=self.strategy.params,
            context={
                "tick_size": self.settings.instruments.by_symbol(primary).tick_size,
                "macro": self._macro_series(),
                "funding_bps": self._funding_bps_at(signal_ts),
            },
        )
        output = self.strategy.evaluate(md)
        if output.signal is None or self.execution.seen_signal(output.signal.key):
            reentry = self._maybe_reentry(tick)
            if reentry is not None:
                output = output.model_copy(update={"signal": reentry})
        self._output = output
        self.builder.observe_phases(
            output, bar_ts=signal_ts, bar_minutes=self._signal_minutes
        )
        if output.signal is not None:
            self._maybe_exit_on_opposite(output.signal, tick)
        if output.signal is None:
            # A geometry/size veto belongs to the previous signal; without
            # new signal can no longer be presented as current blocking.
            if self.state.block_reason in {
                "risk_per_trade",
                "stop_too_wide",
                "stop_too_tight",
                "invalid_stop",
                "invalid_stop_side",
                "invalid_target_side",
                "reward_too_small",
                "size_below_minimum",
                "no_price",
            }:
                self.state.block_reason = None
                self.state.block_detail = None
                self.state.block_count = 0
            self._capture_strategy_filter(output, bars, primary)
            return
        if self.execution.seen_signal(output.signal.key):
            # `arm` discards a repeated key; evaluate it before risk
            # It told of a rejection that could never become order.
            return
        if not session.is_open:
            self.state.block_reason = "outside_window"
            self.state.block_detail = "the session is closed"
            self._note_rejection("outside_window", "the session is closed", tick.ts)
            self._skip_signal("outside_window", "the session is closed", output, bars, primary)
            return
        if (
            self.mode in {"paper", "live"}
            and self.state.provider in LIVE_PROVIDERS
            and self.state.quality == "stale"
        ):
            # A living connection is not enough: without fresh candles a connection is not authorized.
            # new entry. The feed can continue to manage the position.
            self.state.block_reason = "stale_data"
            self.state.block_detail = "the feed is stale"
            self._note_rejection("stale_data", "the feed is stale", tick.ts)
            self._skip_signal("stale_data", "the feed is stale", output, bars, primary)
            return
        guard = self.edge_guard
        if guard is not None and guard.passes is False:
            # Without an advantage measured above the cost, nothing opens up: getting it right
            # More than what is lost is not enough if the toll eats up the advantage.
            self.state.block_reason = "edge_below_cost"
            self.state.block_detail = guard.detail()
            self._note_rejection("edge_below_cost", guard.detail(), tick.ts)
            self._skip_signal("edge_below_cost", guard.detail(), output, bars, primary)
            return
        funding_limit = float(self.settings.risk.max_funding_bps_8h or 0)
        if funding_limit > 0:
            rate = self.execution.funding_rate_at(tick.ts)
            if rate is not None:
                bps = rate * 1e4
                if output.signal.side == "long" and bps > funding_limit:
                    detail = f"funding {bps:.2f} bps/8h above {funding_limit:g} bps: the long pays too much"
                    self.state.block_reason = "funding_too_high"
                    self.state.block_detail = detail
                    self._note_rejection("funding_too_high", detail, tick.ts)
                    self._skip_signal("funding_too_high", detail, output, bars, primary)
                    return
                if output.signal.side == "short" and bps < -funding_limit:
                    detail = f"funding {bps:.2f} bps/8h below -{funding_limit:g} bps: the short pays too much"
                    self.state.block_reason = "funding_too_low"
                    self.state.block_detail = detail
                    self._note_rejection("funding_too_low", detail, tick.ts)
                    self._skip_signal("funding_too_low", detail, output, bars, primary)
                    return
        if self.execution.position is not None and self._maybe_pyramid(tick, output.signal):
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0
            return
        spec = self.settings.instruments.by_symbol(primary)
        template = self.settings.instruments.template_for(primary)
        last_price = tick.bars[primary].c if primary in tick.bars else None
        portfolio = PortfolioState(
            equity=self.state.equity,
            peak_equity=max(self.peak_equity, self.state.equity),
            open_risk=self.state.open_risk,
            unrealized=self.state.unrealized,
            daily_pnl=self.state.day_stats.pnl,
            daily_r=self.state.day_stats.r_sum,
            daily_trades=self.state.day_stats.trades,
            consecutive_losses=self.state.day_stats.consecutive_losses,
            last_exit_ts=self.last_exit_ts,
            emergency=self.state.emergency,
            has_open_position=self.execution.position is not None,
            has_pending_order=self.execution.has_pending(),
            last_price=last_price,
            open_positions=self.state.open_positions,
            correlation_block=self._correlation_block(primary, output.signal.side, tick.ts),
        )
        # Actual round trip toll per unit. Risk compares it with what is
        # loses at the stop: if the commission eats a large part of the risk,
        # The signal has no edge even if it is right.
        fee_per_unit = (
            self.execution.round_trip_fee_per_unit(primary, last_price)
            if last_price
            else 0.0
        )
        decision = self.risk.evaluate(
            output.signal,
            portfolio,
            spec,
            clock=tick.ts,
            timezone_name=template.timezone,
            fee_per_unit=fee_per_unit,
            realized_vol_annual=self._realized_vol_annual(primary),
            closed_r=self._closed_r,
        )
        if not decision.approved:
            self.state.block_reason = decision.code
            self.state.block_detail = decision.message
            self._note_rejection(decision.code, decision.message, tick.ts, decision)
            self._skip_signal(decision.code, decision.message, output, bars, primary)
            return
        if output.signal.valid_until is not None:
            live = self.mode in {"paper", "live"} and self.state.provider in LIVE_PROVIDERS
            clock = now_utc() if live else tick.ts
            if _aware(clock) > _aware(output.signal.valid_until):
                # Risk has already evaluated the hard state so as not to mask a wall
                # asset; expiry veto before creating any order.
                self.state.block_reason = "stale_signal"
                self.state.block_detail = "the signal expired"
                self._note_rejection("stale_signal", "the signal expired", clock)
                self._skip_signal("stale_signal", "the signal expired", output, bars, primary)
                return

        prior_block = self.state.block_reason
        live = self.mode in {"paper", "live"} and self.state.provider in LIVE_PROVIDERS
        order = self.execution.arm(
            decision,
            output.signal,
            primary,
            last_price or output.signal.stop_price,
            tick.ts,
            armed_at=now_utc() if live else None,
        )
        if order is not None:
            self._reentry = None
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0
            self.state.orders = list(self.execution.orders)
            self._event(
                "info",
                "execution",
                "armed order",
                {"symbol": primary, "units": decision.units, "side": output.signal.side},
            )
        elif self.execution.last_arm_rejection == "cooldown_active":
            detail = execution_rejection_message("cooldown_active")
            self.state.block_reason = "cooldown_active"
            self.state.block_detail = detail
            self._note_rejection("cooldown_active", detail, tick.ts)
            self._skip_signal("cooldown_active", detail, output, bars, primary, source="execution")
        elif prior_block == "stale_order" or prior_block in EXECUTION_REJECTIONS:
            self.state.block_reason = prior_block
            self.state.block_count = 0
        else:
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0
            if self.execution.last_arm_rejection:
                self._skip_signal(
                    str(self.execution.last_arm_rejection),
                    execution_rejection_message(str(self.execution.last_arm_rejection)),
                    output,
                    bars,
                    primary,
                    source="execution",
                )

    def _expire_blocks(self, clock: datetime) -> None:
        """A lock expires when its condition is no longer met, not just on reassessment."""
        reason = self.state.block_reason
        if reason is None:
            return
        cfg = self.settings.risk
        expired = False
        if reason == "consecutive_losses":
            if not cfg.no_trade_after_consecutive_losses:
                expired = True
            elif self.state.day_stats.consecutive_losses < cfg.no_trade_after_consecutive_losses:
                expired = True
            elif cfg.loss_streak_cooldown_min and self.last_exit_ts is not None:
                elapsed = (_aware(clock) - _aware(self.last_exit_ts)).total_seconds()
                expired = elapsed >= cfg.loss_streak_cooldown_min * 60
        elif reason == "cooldown_active":
            expired = (
                self.last_exit_ts is None
                or (_aware(clock) - _aware(self.last_exit_ts)).total_seconds()
                >= cfg.cooldown_minutes * 60
            )
        elif reason == "outside_window":
            template = self.settings.instruments.template_for(self.settings.instruments.primary)
            expired = bool(self.state.session and self.state.session.is_open) and self.risk._outside_window(
                clock, template.timezone
            ) is None
        elif reason == "max_drawdown_reached" and self.peak_equity > 0:
            drawdown_pct = (self.peak_equity - self.state.equity) / self.peak_equity * 100
            threshold = cfg.max_drawdown_pct * (
                cfg.soft_brake_halt_multiple if cfg.soft_brakes else 1.0
            )
            expired = drawdown_pct < threshold
        elif reason == "stale_data":
            expired = self.state.quality != "stale"
        if expired:
            self.state.block_reason = None
            self.state.block_detail = None
            self.state.block_count = 0

    def rejection_totals(self) -> dict[str, int]:
        """Signals rejected throughout the run, by risk code."""
        return dict(self._rejection_totals)

    def refusal_recent(self) -> list[dict[str, Any]]:
        """The last rejected signals, with the line that explains them."""
        return list(self._rejection_recent)

    def rejection_window(self, now: datetime | None = None) -> int:
        """Rejections in the last 24 hours, from the saved book."""
        try:
            entries = self.store.kv_get(REJECTION_LEDGER_KEY) or []
        except Exception:  # noqa: BLE001 - a missing kv row is zero, not a crash
            entries = []
        return rejection_window_count(entries if isinstance(entries, list) else [], now)

    def _record_rejection(
        self, code: str, when: datetime
    ) -> dict[str, Any] | None:
        """Note the rejection once in the book and return your entry.

        The console event is output once per window; this book saves every
        rejection so that the panel can count 24 h without inflating events. alone
        runs on paper/live: a backtest should not dirty the real account. The
        panel and account read the same entry that this call returns."""
        if self.mode not in {"paper", "live", "dry_run"}:
            return None
        try:
            entries = self.store.kv_get(REJECTION_LEDGER_KEY) or []
            if not isinstance(entries, list):
                entries = []
            saved, entry = record_rejection(entries, code, _aware(when))
            # The book is stored with its cover; the window is decided by the reader.
            self.store.kv_set(REJECTION_LEDGER_KEY, saved)
            return entry
        except Exception:  # noqa: BLE001 - a blocked kv must not stop trading
            logger.warning("could not save reject book", exc_info=True)
            return None

    def _is_startup_backfill(self, when: datetime) -> bool:
        """Is sailing the story of the start, prior to this bullfight?"""
        if self._run_started_at is None:
            return False
        if self.mode not in {"paper", "live"} or self.state.provider not in LIVE_PROVIDERS:
            return False
        if self.state.provider == "public":
            # Public bars are real closed candles; an old one is stale data,
            # not a replay step, and must block entries.
            return False
        return _aware(when) < _aware(self._run_started_at)

    def _note_rejection(
        self,
        code: str,
        message: str,
        when: datetime,
        facts: object | None = None,
    ) -> None:
        """Count each rejection and record the first plus one per window.

        A strategy that fires on every candle should not bury the console. A
        reject for old backfill data still counts and blocks, but it is saved
        as information: it is not an operational problem of the live feed, so
        it stays out of the 24 h book and the recent list."""
        entry = self._rejections.setdefault(
            code, {"count": 0, "last": None, "message": message}
        )
        entry["message"] = message
        explain = explain_rejection(code, facts, fallback=message)
        moment = _aware(when)
        startup = code == "stale_data" and self._is_startup_backfill(when)
        recorded = None if startup else self._record_rejection(code, moment)
        if startup or recorded is not None:
            # The book decides: a future or broken notice does not count in the panel or in
            # the totals if the 24h window ignores it.
            entry["count"] = int(entry["count"]) + 1
            self._rejection_totals[code] = self._rejection_totals.get(code, 0) + 1
            self.state.block_count = int(entry["count"])
        if recorded is not None:
            self._rejection_recent.append(
                {"ts": recorded["ts"], "code": code, "explain": explain}
            )
            del self._rejection_recent[:-REJECTION_RECENT_LIMIT]
        meta: dict[str, Any] = {"code": code, "count": entry["count"], "explain": explain}
        for name in ("gate", "limit", "current"):
            value = str(getattr(facts, name, "") or "")
            if value:
                meta[name] = value
        if startup:
            # The backfill has its own window: it should not consume the one of the
            # live notices and cover up a real rejection that comes right after.
            previous = entry.get("startup_last")
            entry["startup_last"] = when
            if previous is not None and (when - previous).total_seconds() < REJECTION_LOG_INTERVAL_S:
                return
            self._event(
                "info",
                "risk",
                f"rejected signal: {message}",
                {**meta, "startup_backfill": True},
                notify=False,
            )
            return
        if recorded is None and self.mode in {"paper", "live", "dry_run"}:
            # A broken or future brand does not announce anything or move the clock.
            # deduplication: the following real warning cannot remain silent.
            return
        last = entry["last"]
        first = last is None
        if not first and (when - last).total_seconds() < REJECTION_LOG_INTERVAL_S:
            return
        entry["last"] = when
        self._event(
            "warn" if first else "info",
            "risk",
            f"rejected signal: {message}",
            meta,
        )

    def _session_close_deadline(self, session: SessionInfo) -> datetime | None:
        """Moment of preventive closure, anchored to the calendar window.

        The session border is decided by the calendar (holidays and closures
        early included); ``session_close_time`` only contributes the margin
        prior. Comparing the clock time against that margin closed the
        newly opened position in a night session: at 23:01 it was already
        "later" than 05:55, even if the session was still open."""
        if session.close_ts is None:
            return None
        template = self.settings.instruments.template_for(self.settings.instruments.primary)
        close_h, close_m = parse_hhmm(self.settings.risk.session_close_time)
        normal = template.close_time
        margin = timedelta(
            minutes=(normal.hour * 60 + normal.minute) - (close_h * 60 + close_m)
        )
        # A negative margin (close order after border) cannot
        # delay closing: the session edge is the last useful moment.
        if margin < timedelta(0):
            margin = timedelta(0)
        return _aware(session.close_ts) - margin

    def _maybe_close_at_session_end(self, tick: Tick, session: SessionInfo) -> None:
        deadline = self._session_close_deadline(session)
        if deadline is None or _aware(tick.ts) < deadline:
            return
        trade = self.execution.close("session_close", when=tick.ts)
        if trade is not None:
            self._on_trade_closed(trade)

    def _maybe_close_at_time_stop(self, tick: Tick) -> None:
        """Close a position held for `max_hold_bars` bars of the signal timeframe.

        A stop ten ATR away on 15m bars can stay open for days; with one
        position at a time every new signal is rejected as `position_open`.
        The time stop closes at market once the hold is reached, so the engine
        keeps operating. 0 turns it off.
        """
        position = self.execution.position
        if position is None:
            return
        limit = int(self.settings.risk.max_hold_bars or 0)
        if limit <= 0:
            return
        minutes = self._signal_minutes or self._aggregated_minutes
        if not minutes:
            return
        held = (_aware(tick.ts) - _aware(position.opened_ts)).total_seconds() / 60.0
        if held < limit * minutes:
            return
        trade = self.execution.close("time_stop", when=tick.ts)
        if trade is not None:
            self._on_trade_closed(trade)

    def _session_at(self, clock: datetime) -> SessionInfo:
        """The current session, with holidays and profile closures.

        Before the engine called ``session_for`` and I couldn't see a holiday or
        an early closing: it operated on a day when the market was closed."""
        primary = self.settings.instruments.primary
        template = self.settings.instruments.template_for(primary)
        return self.calendar.session(clock, template)

    def _stored_session(self) -> SessionInfo | None:
        """Recovers the last session that the engine saved.

        The summary needs the opening and closing times, not just the id: yes
        the process was turned off at the session change, `session_id` no longer
        enough to rebuild the window. The bases prior to
        `last_session` are migrated from that id."""
        raw = self.store.kv_get("last_session")
        if isinstance(raw, dict):
            try:
                saved = SessionInfo.model_validate(raw)
                if saved.open_ts is not None and saved.close_ts is not None:
                    return saved
            except ValueError:
                logger.warning("discarded unreadable last_session")
        session_id = self.store.kv_get("session_id")
        if not isinstance(session_id, str) or ":" not in session_id:
            return None
        day_text, _, template_name = session_id.partition(":")
        primary = self.settings.instruments.primary
        template = self.settings.instruments.template_for(primary)
        if template_name != template.name:
            return None
        try:
            day = date.fromisoformat(day_text)
        except ValueError:
            return None
        # One hour into the session: +1 minute from opening too
        # works with sessions that cross midnight.
        probe = self._session_at(
            session_open_utc(template, day) + timedelta(minutes=1)
        )
        if probe.id != session_id:
            return None
        self.store.kv_set("last_session", probe.model_dump(mode="json"))
        return probe

    def _summary_due(self, session: SessionInfo) -> bool:
        """The digest cannot preempt old backfill sessions."""
        if self._summaries_from is None or session.close_ts is None:
            return True
        return _aware(session.close_ts) >= self._summaries_from

    def _advance_last_session(self, session: SessionInfo) -> None:
        """Saves the resolved session without letting a backfill roll it back."""
        known = self._last_known_session
        if (
            known is not None
            and known.id != session.id
            and known.open_ts is not None
            and session.open_ts is not None
            and _aware(session.open_ts) < _aware(known.open_ts)
        ):
            return
        self.store.kv_set("last_session", session.model_dump(mode="json"))
        self._last_known_session = session

    def _catch_up_daily_summary(self) -> None:
        """Sends the summary that was pending if the engine was stopped.

        The normal session change is covered by ``_on_new_session``. If the process
        He was stopped at that moment, there was no candle that would trigger him: at
        boot compares the last saved session with the current one and sends
        just once. The ``daily_summary:<id>`` flag avoids repeating it in each
        reboot."""
        now = now_utc()
        current = self._session_at(now)
        previous = self._last_known_session
        self._summaries_from = now
        settled = previous is None or previous.id == current.id
        if previous is not None and previous.id != current.id:
            if (
                previous.close_ts is not None
                and current.open_ts is not None
                and _aware(previous.close_ts) <= _aware(current.open_ts)
            ):
                settled = self._send_daily_summary(previous)
            else:
                settled = True
        if settled:
            self._catch_up_weekly_summary()
            self._advance_last_session(current)

    def _restore_day_stats(self) -> None:
        """Reconstruct the day from the book, never from a cache that may be left half done.

        The closing of a transaction and its `kv` are not a single transaction: if the
        process dies between them, relying on `day_stats` would make the limit
        diary will tell less than what really happened."""
        current = self.state.session
        self.state.day_stats = DayStats()
        if current is None:
            return
        start, end = _aware(current.open_ts), _aware(current.close_ts)
        try:
            trades = self.store.all_trades(mode=self.mode)
        except (BookError, ValueError):
            return
        closed = [
            trade
            for trade in trades
            if start <= _aware(trade.closed_ts) <= end
        ]
        closed.sort(key=lambda trade: _aware(trade.closed_ts))
        for trade in closed:
            self.state.day_stats.trades += 1
            self.state.day_stats.pnl += trade.pnl_net
            self.state.day_stats.r_sum += _finite_r(trade.r_multiple)
            # A flat close is not a loss, and `_on_trade_closed` does not run for
            # the live account. Handling it only here when rebuilding the day could
            # turn a tie into a losing streak after a restart and cut size for an
            # event that never happened.
            if trade.pnl_net > FLAT_EPSILON:
                self.state.day_stats.wins += 1
                self.state.day_stats.consecutive_losses = 0
            elif trade.pnl_net < -FLAT_EPSILON:
                self.state.day_stats.losses += 1
                self.state.day_stats.consecutive_losses += 1
        self.store.kv_set("session_id", current.id)
        self.store.kv_set("day_stats", self.state.day_stats.model_dump(mode="json"))

    def _on_new_session(self, session: SessionInfo) -> None:
        previous = self.state.session
        settled = previous is None
        advanced = previous is None
        if previous is not None and previous.id != session.id:
            # A backfill that crosses midnight can deliver a candle of the
            # previous session after one of the current one. That order is not
            # converts the current session to a finished session: only
            # summarizes what you already closed before you open the new one.
            if (
                previous.close_ts is None
                or session.open_ts is None
                or _aware(previous.close_ts) <= _aware(session.open_ts)
            ):
                advanced = True
                # Closing on margin depends on a tick arriving; if the
                # session ended in a data gap, the position was still
                # open until closing the next day.
                if self.settings.risk.close_at_session_end:
                    self._flatten_after_session_end(previous)
                    self._cancel_pending_session_orders()
                settled = (
                    self._send_daily_summary(previous)
                    if self._summary_due(previous)
                    else True
                )
                if (
                    previous.open_ts is not None
                    and session.open_ts is not None
                    and _week_key(previous.open_ts) != _week_key(session.open_ts)
                    and self._summary_due(previous)
                ):
                    week_start = _week_start(previous.open_ts)
                    self._send_weekly_summary(week_start, week_start + timedelta(days=7))
        self.state.session = session
        self.state.day_stats = DayStats()
        self._rejections.clear()
        self.state.block_count = 0
        if session.is_open:
            self._event("info", "session", f"new session{session.id}", {"session": session.id})
            self.store.kv_set("session_id", session.id)
        else:
            self._cancel_pending_session_orders()
        if advanced and settled:
            self._advance_last_session(session)

    def _cancel_pending_session_orders(self) -> None:
        """A pending order cannot cross the close: it would be executed with a
        old signal on the first candle of the next session."""
        pending = [order for order in self.execution.orders if order.status == "pending"]
        if not pending:
            return
        self.execution.cancel_all()
        self._event(
            "info",
            "execution",
            f"{len(pending)}Pending order(s) canceled upon logout",
        )

    def _flatten_after_session_end(self, previous: SessionInfo) -> None:
        """Flat a position that survived the edge of your session.

        ``_maybe_close_at_session_end`` only acts when a tick arrives inside
        from the margin; a data gap (weekend, reconnection) left the
        Open position until the close of the next day. The closure is anchored
        at the edge of the previous session, which is when it should have happened."""
        if self.execution.position is None or previous.close_ts is None:
            return
        trade = self.execution.close("session_close", when=previous.close_ts)
        if trade is not None:
            self._on_trade_closed(trade)

    # --- journal features -------------------------------------------------
    def _journal_enabled(self) -> bool:
        return self.mode in {"paper", "live", "dry_run"}

    def _feature_bars(self, symbol: str) -> list[Bar]:
        if self._chart_symbol == symbol and self._chart_bars:
            return list(self._chart_bars)
        bars = self._bar_source().get(symbol)
        if bars:
            return list(bars)
        return list(self._bars.get(symbol) or [])

    def _btc_bars(self) -> list[Bar]:
        parent = getattr(self, "_portfolio_parent", None)
        if parent is not None:
            bars = parent._bars.get("BTC") or parent._bar_source().get("BTC")
            if bars:
                return list(bars)
            member = getattr(parent, "_members", {}).get("BTC")
            if member is not None:
                return member._feature_bars("BTC")
        if self.settings.instruments.primary == "BTC":
            return self._feature_bars("BTC")
        bars = self._bar_source().get("BTC") or self._bars.get("BTC")
        return list(bars) if bars else []

    def _market_bars(self) -> dict[str, list[Bar]]:
        parent = getattr(self, "_portfolio_parent", None)
        source = parent if parent is not None else self
        out: dict[str, list[Bar]] = {}
        for symbol in source.settings.instruments.symbols:
            bars = source._bar_source().get(symbol)
            if bars:
                out[symbol] = list(bars)
        if not out:
            for symbol in source.settings.instruments.symbols:
                bars = self._feature_bars(symbol)
                if bars:
                    out[symbol] = bars
        return out

    def _strategy_params(self) -> dict[str, Any]:
        params = getattr(self.strategy, "params", None)
        if hasattr(params, "model_dump"):
            try:
                return dict(params.model_dump())
            except Exception:  # noqa: BLE001 - a feature row must not stop trading
                return {}
        return dict(params) if isinstance(params, dict) else {}

    def _funding_bps_at(self, when: datetime) -> float | None:
        try:
            rate = self.execution.funding_rate_at(when)
        except Exception:  # noqa: BLE001
            return None
        if rate is None:
            return None
        return float(rate) * 1e4

    def _macro_series(self) -> dict[str, Any]:
        """The macro and flow series for the strategy filters, read once."""
        cached = getattr(self, "_macro_cache", None)
        if cached is None:
            from .market.macro import macro_series

            cached = macro_series()
            self._macro_cache = cached
        return cached

    def _correlation_at(self, symbol: str, when: datetime) -> float | None:
        parent = getattr(self, "_portfolio_parent", None)
        if parent is not None and hasattr(parent, "_correlation_between"):
            try:
                return parent._correlation_between(symbol, "BTC", when)
            except Exception:  # noqa: BLE001
                return None
        if symbol == "BTC":
            return 1.0
        return correlation_to_btc(self._feature_bars(symbol), self._btc_bars(), when)

    def _capture_trade_features(self, trade: TradeRecord, trade_id: int) -> None:
        if not self._journal_enabled():
            return
        try:
            features = closed_features(
                trade,
                bars=self._feature_bars(trade.symbol),
                btc_bars=self._btc_bars(),
                market_bars=self._market_bars(),
                funding_bps=self._funding_bps_at(trade.opened_ts),
                correlation=self._correlation_at(trade.symbol, trade.opened_ts),
                params=self._strategy_params(),
            )
            self.store.save_trade_features(
                kind="closed",
                ref_key=f"trade:{trade_id}",
                trade_id=trade_id,
                signal_key=trade.signal_key,
                symbol=trade.symbol,
                side=trade.side,
                ts=trade.closed_ts.isoformat(),
                reason=trade.exit_reason,
                features=features,
            )
        except Exception:  # noqa: BLE001 - a journal row must never stop trading
            logger.warning("could not save trade features", exc_info=True)

    def _capture_skipped(
        self, signal: dict[str, Any], bars: dict[str, list[Bar]], primary: str
    ) -> None:
        if not self._journal_enabled():
            return
        try:
            when = signal.get("ts")
            if not isinstance(when, datetime):
                return
            features = skipped_features(
                {**signal, "symbol": primary},
                bars=bars.get(primary) or [],
                btc_bars=self._btc_bars(),
                market_bars=self._market_bars(),
                funding_bps=self._funding_bps_at(when),
                correlation=self._correlation_at(primary, when),
                params=self._strategy_params(),
            )
            key = str(
                signal.get("key")
                or f"{primary}:{when.isoformat()}:{signal.get('side')}:{signal.get('reason')}"
            )
            self.store.save_trade_features(
                kind="skipped",
                ref_key=f"skip:{key}",
                trade_id=None,
                signal_key=key,
                symbol=primary,
                side=str(signal.get("side") or ""),
                ts=when.isoformat(),
                reason=str(signal.get("reason") or "unknown"),
                features=features,
            )
        except Exception:  # noqa: BLE001
            logger.warning("could not save skipped signal features", exc_info=True)

    def _skip_signal(
        self,
        code: str,
        detail: str,
        output: StrategyOutput,
        bars: dict[str, list[Bar]],
        primary: str,
        source: str = "risk",
    ) -> None:
        signal = output.signal
        if signal is None:
            return
        window = bars.get(primary) or []
        entry = float(window[-1].c) if window else None
        self._capture_skipped(
            {
                "key": signal.key,
                "side": signal.side,
                "entry": entry,
                "stop": signal.stop_price,
                "target": signal.target_price,
                "ts": signal.ts,
                "strength": signal.strength,
                "reason": code,
                "detail": detail,
                "source": source,
            },
            bars,
            primary,
        )

    def _capture_strategy_filter(
        self, output: StrategyOutput, bars: dict[str, list[Bar]], primary: str
    ) -> None:
        skip = strategy_filter_skip(output, bars.get(primary) or [], self._strategy_params())
        if skip is not None:
            self._capture_skipped(skip, bars, primary)

    def _on_trade_closed(self, trade: TradeRecord) -> None:
        new_equity = self.state.equity + trade.pnl_net
        try:
            trade_id, is_new = self.store.insert_trade_with_equity(trade, new_equity)
        except ValueError as error:
            # An impossible closure (exit before entry) is not saved or
            # It adds up: it didn't happen. The event remains to be able to reconstruct what
            # bar provoked it.
            logger.error("discarded operation: %s", error)
            self._event(
                "error",
                "execution",
                "discarded trade: close before opening",
                {"opened_ts": trade.opened_ts.isoformat(), "closed_ts": trade.closed_ts.isoformat()},
            )
            self.state.position = self.execution.position
            return
        if not is_new:
            # The row was already in the book: adding it again would count the number twice.
            # same P&L in equity, day and curve (reset with backfill,
            # retry, replay). The registration is the same, so is the account.
            logger.warning("operation %s already registered; is not counted again", trade_id)
            self.state.position = self.execution.position
            return
        self.invalidate_stats()
        self._capture_trade_features(trade, trade_id)
        self._closed_r.append(_finite_r(trade.r_multiple))
        self.state.equity = new_equity
        self.peak_equity = max(self.peak_equity, self.state.equity)
        self.state.day_stats.trades += 1
        self.state.day_stats.pnl += trade.pnl_net
        self.state.day_stats.r_sum += _finite_r(trade.r_multiple)
        if trade.pnl_net > FLAT_EPSILON:
            self.state.day_stats.wins += 1
            self.state.day_stats.consecutive_losses = 0
        elif trade.pnl_net < -FLAT_EPSILON:
            self.state.day_stats.losses += 1
            self.state.day_stats.consecutive_losses += 1
        self.last_exit_ts = trade.closed_ts
        self._plan_reentry(trade)
        self.state.position = self.execution.position
        self._event(
            "info",
            "execution",
            f"closed operation ({trade.exit_reason})",
            {"pnl_net": trade.pnl_net, "r": trade.r_multiple},
            notify=False,
        )
        self._notify_position_closed(trade)
        self._check_paper_goal_alert()

    # --- persistence ------------------------------------------------------
    def _load_chart_seed(self) -> None:
        """Gives context to the chart even if the paper is stopped.

        The feed only fills ``_bars`` when the engine runs; with the engine
        stopped, the dashboard had no candles. The last 1m candles already
        downloaded are used only as chart history: they touch neither the
        feed nor the paper.

        The seed touches **only** the chart. ``_bars`` is the input of the
        strategy and ``last_bar_ts`` is the health of the feed; seeding them with an
        old CSV made the terminal announce a market that had been gone for weeks
        (and let the strategy evaluate October candles mixed with today's).
        A chart history is not a tick."""
        if self.settings.feed.provider != "okx":
            return
        path = Path("data/recent_1m.csv")
        if not path.is_file():
            return
        primary = self.settings.instruments.primary
        bars: deque[Bar] = deque(maxlen=CHART_MAX_BARS)
        try:
            with path.open(newline="", encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    if row.get("symbol") != primary:
                        continue
                    try:
                        stamp = datetime.fromisoformat(
                            str(row["ts"]).replace("Z", "+00:00")
                        )
                        bars.append(
                            Bar(
                                t=stamp,
                                o=float(row["o"]),
                                h=float(row["h"]),
                                l=float(row["l"]),
                                c=float(row["c"]),
                                v=float(row["v"]),
                            )
                        )
                    except (KeyError, TypeError, ValueError):
                        continue
        except OSError:
            return
        if not bars:
            return
        self._chart_bars = list(bars)
        self._chart_symbol = primary

    def _restore(self) -> None:
        position_raw = self.store.kv_get("position")
        if position_raw:
            try:
                self.execution.restore(Position.model_validate(position_raw))
                self.state.position = self.execution.position
            except ValueError:
                logger.warning("discarded unreadable position state")
        if self.state.position is not None:
            self._replay_barrier = self.state.position.opened_ts
        saved_intent = self.store.kv_get("intended_status")
        if saved_intent in {"running", "stopped"}:
            self.intended_status = str(saved_intent)
        self.state.emergency = bool(self.store.kv_get("emergency") or False)
        if self.state.emergency:
            self.state.block_reason = "emergency_active"
        # The equity is recalculated from the book. The copy in `kv` may come from
        # a closing counted twice (passed: 24,210.09 saved vs.
        # 24,356.41 reais) and then the panel lies until someone
        # reconstruya a mano.
        computed = self.settings.risk.initial_capital + self.store.realized_pnl(mode=self.mode)
        saved = self.store.kv_get("equity")
        if saved is not None:
            # The copy is a repair aid, not the truth: a hand-edited row must not
            # take the engine down before the panel can say what is wrong.
            try:
                stored = float(saved)
            except (TypeError, ValueError):
                stored = None
            if stored is None or not math.isfinite(stored):
                logger.warning("discarded unreadable stored equity: %r", saved)
                self.store.insert_event(
                    "warn",
                    "accounting",
                    "discarded an unreadable stored equity; the book sets it",
                    {"stored": repr(saved)},
                )
            elif abs(stored - computed) > 0.01:
                logger.warning(
                    "stored equity %.2f != book %.2f; the book wins",
                    stored,
                    computed,
                )
        self.state.equity = computed
        # The peak is what measures the drawdown: if it is not saved, each restart
        # returns the brake to full size as if nothing had happened.
        saved_peak = self.store.kv_get("peak_equity")
        if saved_peak is not None:
            try:
                self.peak_equity = max(float(saved_peak), self.state.equity)
            except (TypeError, ValueError):
                logger.warning("discarded unreadable peak equity")
        # Without copy (or illegible), the initial capital is not the peak of an account
        # that has already won: the peak can never be below equity.
        self.peak_equity = max(self.peak_equity, self.state.equity)
        # The break after a streak is counted from the last start: without this, a
        # Restarting the process would leave the block dateless and without end.
        last_exit = self.store.kv_get("last_exit_ts")
        if last_exit:
            try:
                self.last_exit_ts = datetime.fromisoformat(str(last_exit))
            except ValueError:
                logger.warning("discarded unreadable last_exit_ts")
        if self.last_exit_ts is None:
            recent = self.store.list_trades(limit=1)
            if recent:
                closed = recent[0].get("closed_ts")
                if closed:
                    try:
                        self.last_exit_ts = datetime.fromisoformat(str(closed))
                    except ValueError:
                        pass
        try:
            self._closed_r = [
                float(trade.r_multiple)
                for trade in self.store.all_trades(mode=self.mode)
                if math.isfinite(float(trade.r_multiple))
            ]
        except (BookError, ValueError):
            self._closed_r = []
        self._restore_orders()

    def _restore_orders(self) -> None:
        """Recovers commands and signal keys that survived the process.

        A reset between the signal and the next candle discarded the order
        pending and the panel lost the history; Furthermore, the same crossing could
        put back together because the keys seen only lived in memory."""
        raw_orders = self.store.kv_get("orders")
        orders: list[Order] = []
        if isinstance(raw_orders, list):
            for raw in raw_orders:
                try:
                    orders.append(Order.model_validate(raw))
                except ValueError:
                    logger.warning("discarded unreadable order state")
        raw_seen = self.store.kv_get("seen_signals")
        seen = (
            [key for key in raw_seen if isinstance(key, str)]
            if isinstance(raw_seen, list)
            else []
        )
        self.execution.restore_state(orders, seen)
        self.state.orders = list(self.execution.orders)

    def _persist(self) -> None:
        """Write the whole state in one transaction, once per cycle.

        One commit per key let a crash store the equity of this candle next
        to the position of the previous one, and the equity audit then
        refused the next start.
        """
        values: dict[str, Any] = {
            "emergency": self.state.emergency,
            "equity": self.state.equity,
            "peak_equity": self.peak_equity,
            # Heartbeat to let maintenance tools know that the base
            # It is alive and do not rewrite it under an engine that continues to operate.
            "heartbeat": datetime.now(timezone.utc).isoformat(),
            "day_stats": self.state.day_stats.model_dump(mode="json"),
            "orders": [order.model_dump(mode="json") for order in self.execution.orders],
            "seen_signals": self.execution.seen_signal_keys()[-SEEN_SIGNAL_LIMIT:],
        }
        if self.intended_status is not None:
            values["intended_status"] = self.intended_status
        if self.last_exit_ts is not None:
            values["last_exit_ts"] = self.last_exit_ts.isoformat()
        delete: tuple[str, ...] = ()
        if self.execution.position is not None:
            values["position"] = self.execution.position.model_dump(mode="json")
        else:
            delete = ("position",)
        self.store.kv_set_many(values, delete=delete)

    def _update_open_risk(self) -> None:
        position = self.execution.position
        if position is None:
            self.state.open_risk = 0.0
            self.state.unrealized = 0.0
            return
        spec = self.settings.instruments.by_symbol(position.symbol)
        if position.side == "long":
            distance = position.entry_price - position.stop_price
        else:
            distance = position.stop_price - position.entry_price
        ticks = max(0.0, distance) / spec.tick_size
        self.state.open_risk = ticks * spec.tick_value * position.units
        bars = self._bars.get(position.symbol) or []
        self.state.unrealized = (
            self.execution.open_pnl(position, bars[-1].c) if bars else 0.0
        )

    # --- output -----------------------------------------------------------
    def quotes(self) -> dict[str, dict[str, Any]]:
        payload: dict[str, dict[str, Any]] = {}
        for symbol, bars in self._bars.items():
            if not bars:
                continue
            last = bars[-1]
            first = bars[0]
            quote = self._quotes.get(symbol)
            price = (quote.last or quote.mid) if quote else last.c
            change = price - first.o
            payload[symbol] = {
                "last": price,
                "bid": quote.bid if quote else last.c,
                "ask": quote.ask if quote else last.c,
                "change": change,
                "change_pct": (change / first.o * 100) if first.o else 0.0,
                "spread_bps": quote.spread_bps if quote else None,
                "ts": (quote.ts or last.t) if quote else last.t,
            }
        return payload

    def series(self) -> list[dict[str, Any]]:
        primary = self.settings.instruments.primary
        base = self._bars.get(primary) or []
        if not base:
            return []
        base_close = base[0].o or 1.0
        result: list[dict[str, Any]] = []
        for symbol, bars in self._bars.items():
            if symbol == primary or not bars:
                continue
            result.append(
                {
                    "symbol": symbol,
                    "label": symbol,
                    "mode": "normalized",
                    "axis": "overlay",
                    "visible": True,
                    "values": [
                        {"t": bar.t, "v": (bar.c / (bars[0].o or 1.0)) - 1.0}
                        for bar in bars
                    ],
                }
            )
        _ = base_close
        return result

    def raw_bars(self, limit: int = 16_000) -> list[Bar]:
        """Raw bars the engine processed, at the feed timeframe."""
        primary = self.settings.instruments.primary
        bars = (
            self._chart_bars
            if self._chart_symbol == primary and self._chart_bars
            else self._bars.get(primary, [])
        )
        cap = max(1, int(limit))
        return list(bars[-cap:])

    def history(
        self, timeframe: str = "1m", limit: int = 500, symbol: str | None = None
    ) -> list[dict[str, Any]]:
        """Resample one symbol's series into the requested timeframe."""
        primary = self.settings.instruments.primary
        chosen = (symbol or primary).strip().upper() or primary
        if chosen not in self._bars:
            raise ValueError(f"unknown symbol: {chosen}")
        minutes = _timeframe_minutes(timeframe)
        bars = (
            self._chart_bars
            if chosen == primary and self._chart_symbol == primary and self._chart_bars
            else self._bars.get(chosen, [])
        )
        if minutes <= 1:
            return [bar.model_dump(mode="json") for bar in bars][-limit:]
        buckets: dict[int, dict[str, Any]] = {}
        for bar in bars:
            bucket = int(bar.t.timestamp()) // (minutes * 60)
            current = buckets.get(bucket)
            if current is None:
                buckets[bucket] = {
                    "t": bar.t,
                    "o": bar.o,
                    "h": bar.h,
                    "l": bar.l,
                    "c": bar.c,
                    "v": bar.v,
                }
            else:
                current["h"] = max(current["h"], bar.h)
                current["l"] = min(current["l"], bar.l)
                current["c"] = bar.c
                current["v"] += bar.v
        return list(buckets.values())[-limit:]

    def stats(self) -> dict[str, Any]:
        """Aggregate stats, cached until a trade closes.

        The WebSocket snapshot carries stats too; recomputing them on every
        publish would read the whole trade table ten times per second.
        """
        if self._stats_cache is None:
            try:
                trades = self.store.all_trades(mode=self.mode)
            except (BookError, ValueError):
                trades = []
            self._stats_cache = aggregate(
                trades,
                self.settings.risk.initial_capital,
                timezone_name=self.settings.instruments.template_for(
                    self.settings.instruments.primary
                ).timezone,
            )
            self._stats_cache["year"] = _year_stats(
                trades, self.settings.risk.initial_capital
            )
        return self._stats_cache

    def paper_goal(self) -> dict[str, Any]:
        """Progress of the paper forward test, cached until a trade closes."""
        if self._paper_goal_cache is None:
            try:
                trades = self.store.all_trades(mode=self.mode)
            except (BookError, ValueError):
                trades = []
            self._paper_goal_cache = compute_paper_goal(trades)
        return self._paper_goal_cache

    def paper_events(self, limit: int = 8) -> list[dict[str, Any]]:
        """The newest paper trade opens and closes for the home log and alerts."""
        try:
            trades = self.store.all_trades(mode=self.mode)
        except (BookError, ValueError):
            trades = []
        positions = self.positions() if hasattr(self, "positions") else []
        if not positions and self.state.position is not None:
            positions = [self.state.position]
        return compute_paper_events(trades, positions, limit=limit, mode=self.mode)

    def invalidate_stats(self) -> None:
        self._stats_cache = None
        self._paper_goal_cache = None

    def apply_history_memory(self) -> dict[str, Any] | None:
        """Wire the winning walk-forward preset into the live strategy (Auto mode).

        The history lab saves the parameter set that survived out-of-sample
        into ``config/history-memory.json``. When its strategy is the one
        running, Auto applies those parameters once; a manual mode never calls
        this. Returns the applied params, or None when nothing moved.
        """
        try:
            from .history_lab import load_memory, memory_preset
            from .config import apply_settings

            preset = memory_preset(load_memory())
        except Exception:  # noqa: BLE001 - a missing memory file is fine
            return None
        if not preset or preset.get("strategy") != self.settings.strategy.id:
            return None
        wanted = {k: v for k, v in (preset.get("params") or {}).items() if k in {"channel", "stop_atr", "rr"}}
        current = self.settings.strategy.params
        current = current.model_dump() if hasattr(current, "model_dump") else dict(current or {})
        if not wanted or all(current.get(k) == v for k, v in wanted.items()):
            return None
        try:
            updated = apply_settings(
                self.settings, {"strategy": {"params": {**current, **wanted}}}
            )
            self.update_settings(updated)
        except Exception:  # noqa: BLE001 - a rejected preset keeps the strategy that runs
            logger.exception("history memory preset could not be applied")
            return None
        self.store.kv_set("strategy_memory_applied", {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "params": wanted})
        self._event(
            "info",
            "auto",
            f"strategy from history memory: channel {wanted.get('channel')} · stop {wanted.get('stop_atr')} ATR · RR {wanted.get('rr')}",
            {"params": wanted, "oos_net_pct": preset.get("oos_net_pct")},
        )
        return wanted

    def sync_auto_preset(self, *, now: datetime | None = None) -> dict[str, Any] | None:
        """Recompute the live auto preset from the real closed history and follow it.

        Called on every publish when `auto_risk_live` is on. Returns the preset
        when it changed the running risk, None when nothing moved (or the live
        mode is off). A changed preset is saved in the engine settings only —
        the user's configured profile file is not rewritten; the next restart
        starts from the saved config and the loop picks up again from the book.
        """
        if not self.auto_risk_live:
            return None
        self.apply_history_memory()
        from .brain import live_preset

        try:
            trades = self.store.all_trades(mode=self.mode) or []
            stats = self.stats()
            tz = "UTC"
            try:
                tz = self.settings.instruments.template_for(self.settings.instruments.primary).timezone
            except Exception:  # noqa: BLE001 - a missing template keeps UTC
                pass
            closed = stats.get("closed") if isinstance(stats.get("closed"), dict) else stats
            preset = live_preset(
                closed,
                initial_capital=self.settings.risk.initial_capital,
                r_values=[getattr(trade, "r_multiple", 0.0) for trade in trades],
                now=now,
                timezone_name=tz,
                current={
                    "risk_per_trade_pct": self.settings.risk.risk_per_trade_pct,
                    "max_trades_per_day": self.settings.risk.max_trades_per_day,
                    "max_daily_loss_pct": self.settings.risk.max_daily_loss_pct,
                },
                base_risk=self.base_risk,
                base_trades=self.base_trades,
                base_daily_loss=self.base_daily_loss,
            )
        except Exception:  # noqa: BLE001 - the live preset must never break the loop
            logger.exception("live auto preset failed; keeping the current risk")
            return None
        changed = preset.get("changed") or {}
        if not changed:
            self._last_live_preset = preset
            return None
        from .auto_mode import (
            append_change,
            change_entry,
            describe_change,
            load_changes,
            risk_snapshot,
            save_changes,
        )

        before = risk_snapshot(self.settings.risk)
        try:
            from .auto_preset import preset_patch
            from .config import apply_settings

            updated = apply_settings(self.settings, preset_patch(preset))
            self.update_settings(updated)
        except Exception:  # noqa: BLE001 - a rejected preset keeps the old one
            logger.exception("live auto preset could not be applied")
            return None
        self._last_live_preset = preset
        try:
            after = risk_snapshot(self.settings.risk)
            summary = {**closed, "_initial_capital": self.settings.risk.initial_capital}
            entry = change_entry(before, after, preset, summary, now=now)
            entry["line"] = describe_change(entry)
            if entry["changed"]:
                changes = append_change(load_changes(self.store), entry)
                save_changes(self.store, changes)
                preset["change"] = entry
        except Exception:  # noqa: BLE001 - the log must never break the loop
            logger.exception("could not record the auto change")
        self._event(
            "info",
            "risk",
            f"auto preset: risk {preset['risk_per_trade_pct']}% "
            f"({', '.join(preset.get('reasons') or [])[:120]})",
            {"preset": preset},
        )
        return preset

    def all_orders(self) -> list[Order]:
        """Every order of the account; the portfolio engine adds its members."""
        return list(self.execution.orders)

    def close_positions(self, reason: str = "manual") -> list[TradeRecord]:
        """Close the open trade; the portfolio engine closes every member."""
        trade = self.execution.close(reason)
        if trade is None:
            return []
        self._on_trade_closed(trade)
        self._persist()
        return [trade]

    def cancel_orders(self) -> int:
        """Cancel pending orders and return how many were cancelled."""
        cancelled = self.execution.cancel_all()
        self.state.orders = list(self.execution.orders)
        return cancelled

    def snapshot(self, stats: dict[str, Any] | None = None) -> dict[str, Any]:
        primary = self.settings.instruments.primary
        # With the engine stopped there are no strategy candles: the chart continues
        # showing the history already downloaded, which is the only thing that exists.
        candles = self._bars.get(primary) or (
            self._chart_bars[-MAX_BARS:] if self._chart_symbol == primary else []
        )
        return self.builder.build(
            self.state,
            self._output,
            quotes=self.quotes(),
            candles=candles,
            series=self.series(),
            stats=stats if stats is not None else self.stats(),
            rejections=self.rejection_totals(),
            rejection_explain=self.refusal_recent(),
            rejection_window=self.rejection_window(),
            paper_goal=self.paper_goal(),
            paper_events=self.paper_events(),
            peak_equity=self.peak_equity,
        )

    async def publish_now(self) -> None:
        """Push a snapshot after a control action.

        The publish loop is throttled, so a button could change the state and the
        UI would keep showing the old one until the next tick. A control that
        answers «running» while the screen says «stopped» is a bug the operator
        reads as a broken terminal.
        """
        self.invalidate_publish()
        await self._publish()

    def invalidate_publish(self) -> None:
        """Force the next tick to publish, e.g. after a control action."""
        self._last_publish_at = 0.0
        self._stats_cache: dict[str, Any] | None = None
        self._paper_goal_cache: dict[str, Any] | None = None

    async def _publish(self) -> None:
        if not self._subscribers:
            return
        now = time.monotonic()
        if now - self._last_publish_at < SNAPSHOT_MIN_INTERVAL_S:
            return
        self._last_publish_at = now
        # Live auto preset: re-read the real history (winrate, streak, drawdown,
        # volatility, hour of day) and follow the preset when it moves.
        self.sync_auto_preset()
        snapshot = self.snapshot()
        for hook in list(self._subscribers):
            result = hook(snapshot)
            if asyncio.iscoroutine(result):
                await result

    # --- events -----------------------------------------------------------
    def _event(
        self,
        level: str,
        category: str,
        message: str,
        meta: dict[str, Any] | None = None,
        *,
        notify: bool = True,
        force: bool = False,
    ) -> None:
        self.store.insert_event(level, category, message, meta)
        # The notifier filters by level and dedupes; it never blocks this call.
        # Lifecycle events pass notify=False and call their explicit alert below,
        # so they do not depend on min_level and are not delivered twice.
        if notify and self.notifier is not None:
            self.notifier.enqueue(level, category, message, meta, force=force)

    def _notify_position_open(self) -> None:
        if self.notifier is None or not self.settings.alerts.position_events:
            return
        position = self.execution.position
        if position is None:
            return
        target = (
            f"{position.target_price:.2f}"
            if position.target_price is not None
            else "no target"
        )
        self.notifier.enqueue(
            "info",
            "position",
            f"Open position: {position.symbol} {_side_label(position.side)} "
            f"{position.units} u at {position.entry_price:.2f}. "
            f"Stop {position.stop_price:.2f}; target {target}.",
            {
                "action": "open",
                "symbol": position.symbol,
                "side": position.side,
                "units": position.units,
                "price": position.entry_price,
                "stop": position.stop_price,
                "target": position.target_price,
            },
            force=True,
        )

    def _notify_position_closed(self, trade: TradeRecord) -> None:
        if self.notifier is None or not self.settings.alerts.position_events:
            return
        reasons = {
            "stop": "stop",
            "target": "target",
            "manual": "manual close",
            "session_close": "logout",
            "time_stop": "time stop",
            "opposite": "opposite signal",
            "end_of_data": "end of data",
            "risk": "risk",
        }
        reason = reasons.get(trade.exit_reason, trade.exit_reason or "close")
        self.notifier.enqueue(
            "info",
            "position",
            f"Closed position: {trade.symbol} {_side_label(trade.side)} "
            f"{trade.units} u, exit {trade.exit_price:.2f} ({reason}). "
            f"Net P&L {trade.pnl_net:+.2f}.",
            {
                "action": "close",
                "symbol": trade.symbol,
                "side": trade.side,
                "units": trade.units,
                "price": trade.exit_price,
                "reason": trade.exit_reason,
                "pnl_net": trade.pnl_net,
                "r": trade.r_multiple,
            },
            force=True,
        )

    def _send_daily_summary(self, session: SessionInfo) -> bool:
        """Sends the closure of a session and says if it was resolved.

        Returns ``True`` when nothing is pending (alerts off or the
        notice was already marked) and also when the channel accepted it. Just one
        actual rejection of the notifier leaves the summary for another attempt."""
        if self.notifier is None or not self.settings.alerts.daily_summary:
            return True
        key = f"daily_summary:{session.id}"
        if self.store.kv_get(key):
            return True
        trades, wins, losses, pnl = self._session_closed_stats(session)
        closed = self._session_closed_trades(session) if trades else []
        best = max((trade.pnl_net for trade in closed), default=None)
        worst = min((trade.pnl_net for trade in closed), default=None)
        position = self.state.position
        if trades:
            result = (
                f"{trades} closed ({wins} won, "
                f"{losses} lost), P&L {pnl:+.2f}"
            )
            # Totals hide whether the result came from one good trade or many:
            # the two extremes are the same line the operator reads in the book.
            if best is not None and worst is not None:
                result += f", best {best:+.2f}, worst {worst:+.2f}"
        else:
            result = "no closed operations"
        if position is not None:
            where = (
                f"open position {position.symbol} {_side_label(position.side)} "
                f"{position.units} u"
            )
            following = "close open position"
        else:
            where = "no open position"
            pending = any(order.status == "pending" for order in self.execution.orders)
            following = (
                "wait for the pending order to be executed"
                if pending
                else "wait for the next signal"
            )
        goal = self.paper_goal()
        goal_text = _paper_goal_text(goal)
        message = (
            f"Daily summary {session.id}: {result}; {where}; "
            f"equity {self.state.equity:.2f}; {goal_text}; next: {following}."
        )
        accepted = self.notifier.enqueue(
            "info",
            "daily",
            message,
            {
                "session": session.id,
                "trades": trades,
                "wins": wins,
                "losses": losses,
                "pnl": pnl,
                "best": best,
                "worst": worst,
                "equity": self.state.equity,
                "paper_goal": goal,
                "position": position.model_dump(mode="json") if position else None,
            },
            force=True,
        )
        if accepted:
            self.store.kv_set(key, True)
        return bool(accepted)

    def _check_paper_goal_alert(self) -> bool:
        """Send one alert when the paper forward test ends: passed or below target."""
        if self.notifier is None or not self.settings.alerts.paper_goal:
            return False
        goal = self.paper_goal()
        reached = bool(goal.get("reached"))
        if reached:
            if self.store.kv_get("paper_goal_reached"):
                return False
        else:
            if self.store.kv_get("paper_goal_failed"):
                return False
            if goal.get("trades", 0) < goal.get("target_trades", 0):
                return False
        pf = goal.get("profit_factor")
        if isinstance(pf, (int, float)):
            pf_text = f"{pf:.2f}"
        else:
            pf_text = "no losses yet" if reached else "no winning trade yet"
        if reached:
            level = "info"
            key = "paper_goal_reached"
            message = (
                f"Paper goal reached: {goal['trades']} trades closed, "
                f"profit factor {pf_text} (target above {goal['target_pf']:.3f})."
            )
        else:
            level = "warn"
            key = "paper_goal_failed"
            message = (
                f"Paper test finished below target: {goal['trades']} trades closed, "
                f"profit factor {pf_text} (target above {goal['target_pf']:.3f})."
            )
        accepted = self.notifier.enqueue(
            level,
            "goal",
            message,
            {
                "trades": goal["trades"],
                "target_trades": goal["target_trades"],
                "profit_factor": pf,
                "target_pf": goal["target_pf"],
                "win_rate": goal["win_rate"],
                "avg_r": goal["avg_r"],
                "net": goal["net"],
                "max_drawdown": goal["max_drawdown"],
                "start": goal["start"],
                "reached": reached,
            },
            force=True,
        )
        if accepted:
            self.store.kv_set(key, True)
        return bool(accepted)

    def _send_weekly_summary(self, week_start: datetime, week_end: datetime) -> bool:
        """Sends the report of one finished week and says if it was resolved.

        Same contract as the daily summary: ``True`` when nothing is pending
        (alerts off or the notice was already marked) and when the channel
        accepted it. One key per ISO week keeps it from repeating on reboot."""
        if self.notifier is None or not self.settings.alerts.weekly_summary:
            return True
        key = f"weekly_summary:{_week_key(week_start)}"
        if self.store.kv_get(key):
            return True
        try:
            trades = self.store.all_trades(mode=self.mode)
        except (BookError, ValueError):
            trades = []
        closed = [
            trade
            for trade in trades
            if week_start <= _aware(trade.closed_ts) < week_end
        ]
        closed.sort(key=lambda trade: _aware(trade.closed_ts))
        count = len(closed)
        wins = sum(1 for trade in closed if trade.pnl_net > FLAT_EPSILON)
        losses = sum(1 for trade in closed if trade.pnl_net < -FLAT_EPSILON)
        pnl = sum(trade.pnl_net for trade in closed)
        best = max((trade.pnl_net for trade in closed), default=None)
        worst = min((trade.pnl_net for trade in closed), default=None)
        year_start = datetime(week_start.year, 1, 1, tzinfo=timezone.utc)
        year_pnl = sum(
            trade.pnl_net
            for trade in trades
            if year_start <= _aware(trade.closed_ts) < week_end
        )
        fees = sum(float(getattr(trade, "fees", 0.0) or 0.0) for trade in closed)
        funding = sum(float(getattr(trade, "funding", 0.0) or 0.0) for trade in closed)
        if count:
            result = f"{count} closed ({wins} won, {losses} lost), P&L {pnl:+.2f}"
            if best is not None and worst is not None:
                result += f", best {best:+.2f}, worst {worst:+.2f}"
            if fees:
                result += f", fees {fees:.2f}"
            if funding:
                result += f", funding {funding:+.2f}"
        else:
            result = "no closed operations"
        goal = self.paper_goal()
        goal_text = _paper_goal_text(goal)
        message = (
            f"Weekly summary {_week_key(week_start)}: {result}; "
            f"year so far {year_pnl:+.2f}; equity {self.state.equity:.2f}; "
            f"{goal_text}."
        )
        accepted = self.notifier.enqueue(
            "info",
            "weekly",
            message,
            {
                "week": _week_key(week_start),
                "start": week_start.isoformat(),
                "end": week_end.isoformat(),
                "trades": count,
                "wins": wins,
                "losses": losses,
                "pnl": pnl,
                "best": best,
                "worst": worst,
                "fees": round(fees, 2),
                "funding": round(funding, 2),
                "year_pnl": year_pnl,
                "equity": self.state.equity,
                "paper_goal": goal,
            },
            force=True,
        )
        if accepted:
            self.store.kv_set(key, True)
        return bool(accepted)

    def _catch_up_weekly_summary(self) -> None:
        """Sends the weekly report that was pending if the engine was stopped.

        Only the last finished week is sent, once. A fresh install with no
        saved session has nothing to report yet."""
        previous = self._last_known_session
        if previous is None or previous.open_ts is None:
            return
        now = now_utc()
        if _week_key(previous.open_ts) == _week_key(now):
            return
        last_start = _week_start(now) - timedelta(days=7)
        self._send_weekly_summary(last_start, last_start + timedelta(days=7))

    def _session_closed_trades(self, session: SessionInfo) -> list[TradeRecord]:
        """Closed trades inside the session, oldest first."""
        if session.open_ts is None or session.close_ts is None:
            return []
        start = _aware(session.open_ts)
        end = _aware(session.close_ts)
        closed = [
            trade
            for trade in self.store.all_trades(mode=self.mode)
            if start <= _aware(trade.closed_ts) <= end
        ]
        closed.sort(key=lambda trade: _aware(trade.closed_ts))
        return closed

    def _session_closed_stats(self, session: SessionInfo) -> tuple[int, int, int, float]:
        """Close the summary from the workbook, not from a process cache.

        After a restart, ``day_stats`` may already belong to the new day. The
        book preserves the previous session and allows the correct summary to be sent
        without counting it twice."""
        if session.open_ts is None or session.close_ts is None:
            stats = self.state.day_stats
            return stats.trades, stats.wins, stats.losses, stats.pnl
        closed = self._session_closed_trades(session)
        return (
            len(closed),
            sum(1 for trade in closed if trade.pnl_net > 0),
            sum(1 for trade in closed if trade.pnl_net < 0),
            sum(trade.pnl_net for trade in closed),
        )



def _side_label(side: str) -> str:
    return "long" if side == "long" else "short"



TIMEFRAMES: tuple[str, ...] = ("1m", "5m", "15m", "30m")


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _week_key(moment: datetime) -> str:
    """ISO week of a moment, like ``2026-W52``."""
    iso = _aware(moment).isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _paper_goal_text(goal: dict[str, Any]) -> str:
    """One plain line for the paper forward test, shared by the daily and weekly reports."""
    goal_pf = goal.get("profit_factor")
    if goal_pf is not None:
        goal_pf_text = f"{goal_pf:.2f}"
    elif goal.get("has_wins"):
        goal_pf_text = "no losses yet"
    else:
        goal_pf_text = "no trades yet"
    return f"paper goal {goal['trades']}/{goal['target_trades']} trades, PF {goal_pf_text}"


def _week_start(moment: datetime) -> datetime:
    """Monday 00:00 UTC of the week that holds ``moment``."""
    day = _aware(moment).date()
    monday = day - timedelta(days=day.weekday())
    return datetime(monday.year, monday.month, monday.day, tzinfo=timezone.utc)


def _finite_r(value: object) -> float:
    """R multiple of a closed trade, or 0.0 when the book has no usable value."""
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return number if math.isfinite(number) else 0.0


def _funding_schedule(settings: Settings) -> FundingSchedule | None:
    """Load the funding CSV when the profile asks for real funding payments."""
    cfg = settings.execution
    if cfg.funding != "csv" or not cfg.funding_csv:
        return None
    from .paths import app_dir

    raw = Path(cfg.funding_csv).expanduser()
    candidates = [raw] if raw.is_absolute() else [app_dir() / raw, raw]
    for candidate in candidates:
        if candidate.is_file():
            instrument = cfg.funding_instrument or settings.instruments.primary
            return FundingSchedule.from_csv(candidate, instrument=instrument)
    return None


def _year_stats(trades: list[TradeRecord], initial_capital: float) -> dict[str, Any]:
    """Money made this year: closed trades of the current UTC year."""
    year = datetime.now(timezone.utc).year
    before = sum(float(t.pnl_net) for t in trades if t.closed_ts.year < year)
    rows = [t for t in trades if t.closed_ts.year == year]
    pnl = sum(float(t.pnl_net) for t in rows)
    start_equity = initial_capital + before
    return {
        "year": year,
        "trades": len(rows),
        "pnl_net": round(pnl, 2),
        "start_equity": round(start_equity, 2),
        "return_pct": round(pnl / start_equity * 100.0, 2) if start_equity > 0 else 0.0,
        "wins": sum(1 for t in rows if t.pnl_net > 0),
        "losses": sum(1 for t in rows if t.pnl_net < 0),
    }


def _strategy_key(settings: Settings) -> tuple[str, str, str]:
    """Identity of the configured plugin: id, timeframe and params."""
    return (
        settings.strategy.id,
        settings.strategy.timeframe,
        json.dumps(settings.strategy.params, sort_keys=True, default=str),
    )


def _timeframe_minutes(timeframe: str) -> int:
    """Closed enum: an unknown timeframe is an error, not a silent downgrade.

    Returning 1m candles labelled as "7m" would make the chart lie.
    """
    if timeframe not in TIMEFRAMES:
        raise ValueError(f"invalid timeframe: {timeframe!r}; valid: {TIMEFRAMES}")
    return int(timeframe.rstrip("m"))
