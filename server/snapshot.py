"""Snapshot builder.

Contracts in, contract out. Every instrument map is produced by iterating the
configured instruments, so adding or removing a symbol is a configuration
change and never a code change.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Iterable

from .config import Settings
from .db import Store
from .goal import goal_payload
from .models import Bar, EngineState
from .phase_history import PhaseTracker
from .resample import timeframe_minutes
from .schemas import (
    SNAPSHOT_VERSION,
    ChartModel,
    CandleModel,
    DataInfo,
    InstrumentModel,
    KvEntryModel,
    MarkerModel,
    OrderModel,
    PhaseEventModel,
    PhaseModel,
    PositionModel,
    QuoteModel,
    RiskModel,
    SeriesModel,
    SessionModel,
    SignalModel,
    SnapshotData,
    StrategyBlock,
    UIModel,
    ZoneModel,
)
from .strategy.base import Marker, Metric, Phase, StrategyOutput, Zone

logger = logging.getLogger(__name__)

KNOWN_ZONE_KINDS = {"band", "line", "box", "region"}
KNOWN_MARKER_KINDS = {"entry", "exit", "phase", "note", "warning"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class SnapshotBuilder:
    def __init__(self, settings: Settings, store: Store | None = None) -> None:
        self.settings = settings
        # Filled by the engine with the resolved plugin, so the UI shows the
        # strategy that is actually running, not just what the config claims.
        self.strategy_meta: dict[str, str] | None = None
        self.store = store
        # It is set by the engine with the measurement of advantage versus cost of the profile.
        self.edge_guard = None
        # The gate is evaluated by reading the profile cycle, not on each candle:
        # The engine refreshes it when starting and saving the configuration.
        self.promotion: dict[str, Any] | None = None
        self.phase_tracker = PhaseTracker()

    # --- pieces -----------------------------------------------------------
    def _instruments(self) -> list[InstrumentModel]:
        return [
            InstrumentModel(
                symbol=item.symbol,
                role=item.role,
                enabled=item.enabled,
                tick_size=item.tick_size,
                tick_value=item.tick_value,
                point_value=item.point_value,
                currency=item.currency,
                decimals=item.decimals,
            )
            for item in self.settings.instruments.items
        ]

    def _quotes(self, quotes: dict[str, dict[str, Any]] | None) -> dict[str, QuoteModel]:
        """One entry per configured instrument, no orphans, no gaps."""
        payload = quotes or {}
        return {
            instrument.symbol: QuoteModel.model_validate(payload.get(instrument.symbol, {}))
            for instrument in self.settings.instruments.items
        }

    def observe_phases(
        self,
        output: StrategyOutput | None,
        *,
        bar_ts: datetime | None,
        bar_minutes: int,
    ) -> None:
        """Register an evaluation; The engine calls it once per signal candle."""
        if output is None:
            return
        self.phase_tracker.observe(
            output.phases, bar_ts=bar_ts, bar_minutes=bar_minutes
        )

    def reset_phase_tracking(self) -> None:
        """Forget the age when the strategy, framework or replay changes."""
        self.phase_tracker.reset()

    def _phases(self, output: StrategyOutput | None) -> list[PhaseModel]:
        if output is None:
            return []
        return [self._phase(phase) for phase in output.phases]

    def _phase(self, phase: Phase) -> PhaseModel:
        seen = self.phase_tracker.view(phase.key)
        return PhaseModel(
            key=phase.key,
            label=phase.label,
            status=phase.status,
            ts=phase.ts,
            detail=phase.detail,
            missing=phase.missing,
            since=seen.since if seen else None,
            age_bars=seen.age_bars if seen else None,
            changes=seen.changes if seen else 0,
            history=[
                PhaseEventModel(status=event.status, ts=event.ts)
                for event in (seen.history if seen else ())
            ],
        )

    @staticmethod
    def _metric(key: str, metric: Metric) -> tuple[str, KvEntryModel]:
        return key, KvEntryModel(
            label=metric.label,
            value=metric.value,
            format=metric.format,
            unit=metric.unit,
            tone=metric.tone,
            group=metric.group,
        )

    def _zones(self, output: StrategyOutput | None) -> list[ZoneModel]:
        zones: list[ZoneModel] = []
        for zone in output.zones if output else []:
            if zone.kind not in KNOWN_ZONE_KINDS:
                logger.warning("unsupported zone kind %r dropped", zone.kind)
                continue
            zones.append(self._zone(zone))
        return zones

    @staticmethod
    def _zone(zone: Zone) -> ZoneModel:
        return ZoneModel(
            id=zone.id,
            kind=zone.kind,
            from_ts=zone.from_ts,
            price_low=zone.price_low,
            price_high=zone.price_high,
            label=zone.label,
            to_ts=zone.to_ts,
            style=zone.style,
            active=zone.active,
        )

    def _markers(self, output: StrategyOutput | None) -> list[MarkerModel]:
        markers: list[MarkerModel] = []
        for marker in output.markers if output else []:
            if marker.kind not in KNOWN_MARKER_KINDS:
                logger.warning("unsupported marker kind %r dropped", marker.kind)
                continue
            markers.append(self._marker(marker))
        return markers

    @staticmethod
    def _marker(marker: Marker) -> MarkerModel:
        return MarkerModel(
            id=marker.id,
            ts=marker.ts,
            price=marker.price,
            kind=marker.kind,
            side=marker.side,
            label=marker.label,
        )

    def _series(self, series: Iterable[dict[str, Any]] | None) -> list[SeriesModel]:
        known = set(self.settings.instruments.symbols)
        result: list[SeriesModel] = []
        for item in series or []:
            if item.get("symbol") not in known:
                logger.warning("series for unconfigured symbol %r dropped", item.get("symbol"))
                continue
            result.append(SeriesModel.model_validate(item))
        return result

    def _candles(self, candles: Iterable[Bar] | None) -> list[CandleModel]:
        return [
            CandleModel(t=bar.t, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=bar.v)
            for bar in candles or []
        ]

    def _strategy(
        self,
        output: StrategyOutput | None,
        rejections: dict[str, int] | None = None,
        *,
        engine_state: EngineState | None = None,
    ) -> StrategyBlock:
        cfg = self.settings.strategy
        meta = self.strategy_meta or {}
        strategy_id = meta.get("id", cfg.id)
        strategy_name = meta.get("name", cfg.id)
        strategy_version = meta.get("version", cfg.version)
        excluded_entry_weekdays = [
            int(day) for day in ((cfg.params or {}).get("excluded_entry_weekdays") or [])
        ]
        excluded_entry_hours = [
            int(hour) for hour in ((cfg.params or {}).get("excluded_entry_hours") or [])
        ]
        if output is None:
            # The stopped engine is not "without strategy": the profile is still loaded.
            # Only the actual NullStrategy (id "null") has no rule to apply.
            pending = strategy_id == "null"
            in_position = (
                engine_state is not None
                and engine_state.status == "running"
                and engine_state.position is not None
            )
            if pending:
                state_code, state_label = "disabled", "No strategy"
            elif in_position:
                # Upon restart, the engine may have a restored position
                # before the first evaluation. He is not detained: he manages it.
                state_code, state_label = "in_position", "in position"
            elif engine_state is not None and engine_state.status == "running":
                # No position and no evaluation yet: starting, not stopping.
                state_code, state_label = "starting", "Starting"
            else:
                state_code, state_label = "idle", "Engine stopped"
            return StrategyBlock(
                id=strategy_id,
                name=strategy_name,
                version=strategy_version,
                timeframe=cfg.timeframe,
                state=state_code,
                state_label=state_label,
                rejections=dict(rejections or {}),
                excluded_entry_weekdays=excluded_entry_weekdays,
                excluded_entry_hours=excluded_entry_hours,
            )
        signal = None
        if output.signal is not None:
            signal = SignalModel(
                key=output.signal.key,
                side=output.signal.side,
                strength=output.signal.strength,
                reason=output.signal.reason,
                ts=output.signal.ts,
                valid_until=output.signal.valid_until,
                stop_price=output.signal.stop_price,
                target_price=output.signal.target_price,
            )
        managing = (
            engine_state is not None
            and engine_state.status == "running"
            and engine_state.position is not None
        )
        return StrategyBlock(
            id=strategy_id,
            name=strategy_name,
            version=strategy_version,
            timeframe=cfg.timeframe,
            # With a live position the card speaks of management, although the
            # strategy keep warming up or look for another entry.
            state="in_position" if managing else output.state,
            state_label="in position" if managing else output.state_label,
            phases=self._phases(output),
            metrics=dict(self._metric(key, metric) for key, metric in output.metrics.items()),
            signal=signal,
            rejection=output.rejection,
            rejections=dict(rejections or {}),
            excluded_entry_weekdays=excluded_entry_weekdays,
            excluded_entry_hours=excluded_entry_hours,
        )

    def _session(self, state: EngineState) -> SessionModel:
        if state.session is None:
            return SessionModel(id="none", label="none", is_open=False)
        return SessionModel(
            id=state.session.id,
            label=state.session.label,
            is_open=state.session.is_open,
            open_ts=state.session.open_ts,
            close_ts=state.session.close_ts,
            phase=state.session.phase,
        )

    def _position(self, state: EngineState) -> PositionModel | None:
        if state.position is None:
            return None
        position = state.position
        return PositionModel(
            symbol=position.symbol,
            side=position.side,
            units=position.units,
            entry_price=position.entry_price,
            stop_price=position.stop_price,
            target_price=position.target_price,
            opened_ts=position.opened_ts,
            unrealized=state.unrealized,
            r_open=(state.unrealized / state.open_risk)
            if state.open_risk
            else None,
            breakeven=(
                position.stop_price >= position.entry_price
                if position.side == "long"
                else position.stop_price <= position.entry_price
            ),
            trailing=self._trailing_armed(position),
        )

    def _trailing_armed(self, position) -> bool:
        """True when the R trailing stop is on and the stop is past the entry."""
        cfg = self.settings.risk
        trigger = float(getattr(cfg, "trail_after_r", 0.0) or 0)
        if trigger <= 0:
            return False
        initial = getattr(position, "initial_stop_price", None) or position.stop_price
        risk = abs(position.entry_price - initial)
        if risk <= 0:
            return False
        gap = float(getattr(cfg, "trail_gap_r", 0.0) or 0)
        if gap <= 0:
            gap = trigger
        floor = max(0.0, (trigger - gap)) * risk
        if position.side == "long":
            return position.stop_price > position.entry_price + floor
        return position.stop_price < position.entry_price - floor

    def _block_reason(self, state: EngineState) -> str | None:
        """The reason for the last rejection, unless the state itself denies it.

        `block_reason` stays stuck until the next rejection or change of
        session. After a replay you can say "open position" when the position
        It has already been closed, and after raising a limit in Settings it can continue saying
        “maximum operations” when it is no longer: the snapshot cannot affirm
        a blockade that its own data contradicts."""
        reason = state.block_reason
        if reason is None:
            return None
        cfg = self.settings.risk
        pending = any(order.status == "pending" for order in state.orders)
        if reason == "position_open" and state.position is None and not pending:
            return None
        if reason == "order_pending" and not pending:
            return None
        if reason == "max_trades_reached" and (
            not cfg.daily_cap_enabled
            or state.day_stats.trades < cfg.max_trades_per_day
        ):
            # With the stop off (0) the old warning is no longer true.
            return None
        loss_wall = -abs(cfg.initial_capital * cfg.max_daily_loss_pct / 100)
        if reason == "daily_loss_limit" and state.day_stats.pnl > loss_wall:
            return None
        if reason == "daily_profit_limit" and (
            cfg.max_daily_profit_pct <= 0
            or state.day_stats.pnl
            < cfg.initial_capital * cfg.max_daily_profit_pct / 100
        ):
            return None
        if reason == "consecutive_losses" and not cfg.loss_streak_cooldown_min:
            # With minutes of pause the reason expires by time and here it is not
            # knows when the last departure was; without pause, the streak is the data.
            if not cfg.no_trade_after_consecutive_losses:
                return None
            if state.day_stats.consecutive_losses < cfg.no_trade_after_consecutive_losses:
                return None
        return reason

    def _risk(
        self,
        state: EngineState,
        rejection_explain: list[dict[str, Any]] | None = None,
        rejection_window: int = 0,
        peak_equity: float | None = None,
    ) -> RiskModel:
        cfg = self.settings.risk
        reason = self._block_reason(state)
        guard = self.edge_guard
        edge = guard.as_dict() if guard is not None else None
        # The engine stores the line with its figures when it records the
        # rejection. A reason the snapshot drops cannot keep its detail either.
        block_detail = state.block_detail if reason is not None else None
        if guard is not None and guard.passes is False:
            # The guard is of the engine, not of the last candle: although the state
            # has been cleaned, the panel keeps saying why nothing opens.
            if reason is None:
                reason = "edge_below_cost"
            if reason == "edge_below_cost":
                block_detail = guard.detail()
        # The engine applies the limit on the configured initial capital, not
        # on current equity. If the UI calculates it on its own with the
        # equity of the day, announces a wall that is not the one that later applies.
        daily_loss_limit = cfg.initial_capital * cfg.max_daily_loss_pct / 100
        limits = {
            "risk_per_trade_pct": cfg.risk_per_trade_pct,
            "max_daily_loss_pct": cfg.max_daily_loss_pct,
            "daily_loss_limit": daily_loss_limit,
            # Without the initial capital the UI cannot say “you are going −2% from the
            # start» without guessing what to compare against.
            "initial_capital": cfg.initial_capital,
            # 0 = no cap; the UI decides how to display it with countCap.
            "max_trades_per_day": float(cfg.max_trades_per_day),
            "loss_streak_cooldown_min": float(cfg.loss_streak_cooldown_min),
            "no_trade_after_consecutive_losses": float(
                cfg.no_trade_after_consecutive_losses
            ),
            # 0 = gate off; the panel can show the minimum reward/risk.
            "min_reward_risk": float(cfg.min_reward_risk),
            # 1 = an opposite signal closes the open trade at market.
            "exit_on_opposite": 1.0 if cfg.exit_on_opposite else 0.0,
            # 0 = guard off; otherwise the daily loss limit in R.
            "max_daily_loss_r": float(cfg.max_daily_loss_r),
            # 0 = stop off; otherwise the drawdown stop in percent from the best.
            "max_drawdown_pct": float(cfg.max_drawdown_pct),
            "max_concurrent_positions": float(cfg.max_concurrent_positions),
            "soft_brakes": 1.0 if cfg.soft_brakes else 0.0,
            "halt_multiple": float(cfg.soft_brake_halt_multiple),
        }
        if cfg.soft_brakes:
            # Same threshold as server/risk.py: 80% of wall, half machine.
            limits["soft_brake_at"] = daily_loss_limit * 0.8
        return RiskModel(
            equity=state.equity,
            peak_equity=peak_equity,
            open_risk=state.open_risk,
            daily_pnl=state.day_stats.pnl,
            daily_trades=state.day_stats.trades,
            blocked=bool(state.emergency or reason),
            block_reason=reason,
            block_count=state.block_count,
            block_detail=block_detail,
            edge=edge,
            limits=limits,
            rejection_recent=list(rejection_explain or []),
            rejection_window=int(rejection_window),
        )

    # --- public -----------------------------------------------------------
    def build(
        self,
        state: EngineState,
        output: StrategyOutput | None = None,
        *,
        quotes: dict[str, dict[str, Any]] | None = None,
        candles: Iterable[Bar] | None = None,
        series: Iterable[dict[str, Any]] | None = None,
        stats: dict[str, Any] | None = None,
        rejections: dict[str, int] | None = None,
        rejection_explain: list[dict[str, Any]] | None = None,
        rejection_window: int = 0,
        positions: list[PositionModel] | None = None,
        portfolio: dict[str, Any] | None = None,
        paper_goal: dict[str, Any] | None = None,
        paper_events: list[dict[str, Any]] | None = None,
        peak_equity: float | None = None,
    ) -> dict[str, Any]:
        public_settings = self.settings.model_dump(mode="json")
        if public_settings["alerts"]["webhook_url"]:
            # The snapshot travels via WebSocket: it does not carry alert credentials.
            public_settings["alerts"]["webhook_url"] = "••••••"
        if public_settings["alerts"]["deadman_url"]:
            # The ping URL also carries the dead-man token.
            public_settings["alerts"]["deadman_url"] = "••••••"
        quality = state.quality
        staleness_ms = state.staleness_ms
        if (
            state.mode in {"paper", "live"}
            and state.provider in {"okx", "live", "public"}
            and state.last_bar_ts is not None
        ):
            # Without new ticks the engine cannot age its quality: the
            # snapshot yes you can, using the wall clock. A historical replay
            # It retains its quality so as not to become obsolete due to being old.
            age_s = (
                _now() - (state.last_bar_ts if state.last_bar_ts.tzinfo else state.last_bar_ts.replace(tzinfo=timezone.utc))
            ).total_seconds()
            ok_s, stale_s = 180.0, 900.0
            if state.provider == "public":
                minutes = timeframe_minutes(
                    self.settings.strategy.timeframe_signal or self.settings.strategy.timeframe
                )
                ok_s, stale_s = minutes * 60 + 180.0, minutes * 60 + 900.0
            staleness_ms = max(staleness_ms, int(max(0.0, age_s) * 1000))
            if age_s > stale_s:
                quality = "stale"
            elif age_s > ok_s:
                quality = "degraded"
        data = SnapshotData(
            status=state.status,
            mode=state.mode,
            session=self._session(state),
            data=DataInfo(
                provider=state.provider or self.settings.feed.provider,
                quality=quality,
                last_bar_ts=state.last_bar_ts,
                staleness_ms=staleness_ms,
                bars_available=state.bars_available,
            ),
            instruments=self._instruments(),
            quotes=self._quotes(quotes),
            chart=ChartModel(
                primary=self.settings.instruments.primary,
                candles=self._candles(candles),
                series=self._series(series),
                zones=self._zones(output),
                markers=self._markers(output),
            ),
            strategy=self._strategy(output, rejections, engine_state=state),
            position=(
                (positions[0] if positions else None)
                if positions is not None
                else self._position(state)
            ),
            positions=list(positions or []),
            portfolio=portfolio,
            goal=goal_payload(),
            paper_goal=paper_goal,
            paper_events=list(paper_events or []),
            orders=[OrderModel.model_validate(order.model_dump()) for order in state.orders],
            risk=self._risk(state, rejection_explain, rejection_window, peak_equity),
            promotion=self.promotion,
            stats=stats or {},
            day_stats=state.day_stats.model_dump(),
            rejections=dict(rejections or {}),
            settings=public_settings,
            ui=UIModel(
                panels=list(self.settings.ui.panels),
                theme=self.settings.ui.theme,
                locale=self.settings.ui.locale,
            ),
        )
        return {
            "type": "snapshot",
            "v": SNAPSHOT_VERSION,
            "ts": _now().isoformat(),
            "data": data.model_dump(mode="json"),
        }
