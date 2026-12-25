"""Multi-symbol portfolio engine.

One shared account, one ``TradingEngine`` per coin. The portfolio engine owns
the account equity, the day stats and the open risk; each member owns its
bars, its strategy, its execution and its saved state under its own key
prefix. A tick carries the bars of every coin that closed at that time, so
all members see the same clock and the same account.
"""

from __future__ import annotations

import math
from datetime import date, datetime, timezone
from typing import Any

from .config import Settings
from .db import Store
from .engine import MAX_BARS, REJECTION_RECENT_LIMIT, TradingEngine
from .models import Bar, DayStats, Order, SessionInfo, Tick, TradeRecord
from .schemas import PositionModel
from .strategy.base import BaseStrategy
from .strategy.registry import resolve_strategy
from .walk_forward import load_walk_forward, rebalance_date, walk_forward_list


class NamespacedStore:
    """Store wrapper that prefixes the key-value keys of one member."""

    def __init__(self, store: Store, prefix: str) -> None:
        self._store = store
        self._prefix = prefix

    def kv_get(self, key: str) -> Any:
        return self._store.kv_get(self._prefix + key)

    def kv_set(self, key: str, value: Any) -> None:
        self._store.kv_set(self._prefix + key, value)

    def kv_delete(self, key: str) -> None:
        self._store.kv_delete(self._prefix + key)

    def kv_set_many(self, values: dict[str, Any], *, delete: tuple[str, ...] = ()) -> None:
        prefixed = {self._prefix + key: value for key, value in values.items()}
        removed = tuple(self._prefix + key for key in delete)
        self._store.kv_set_many(prefixed, delete=removed)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._store, name)


def portfolio_symbols(settings: Settings) -> list[str]:
    """The coins the portfolio engine trades, primary first."""
    primary = settings.instruments.primary
    if not settings.portfolio.enabled:
        return [primary]
    known = {item.symbol for item in settings.instruments.items}
    ordered: list[str] = [primary]
    for symbol in settings.portfolio.symbols:
        if symbol in known and symbol not in ordered:
            ordered.append(symbol)
    return ordered


def symbol_settings(settings: Settings, symbol: str) -> Settings:
    """A single-coin view of the portfolio settings for one member."""
    item = settings.instruments.by_symbol(symbol)
    primary_item = item.model_copy(update={"role": "primary"})
    instruments = settings.instruments.model_copy(
        update={"items": [primary_item], "primary": symbol}
    )
    risk_updates: dict[str, Any] = {
        "max_concurrent_positions": max(1, int(settings.portfolio.max_concurrent)),
        "max_open_risk_pct": float(settings.portfolio.max_open_risk_pct),
    }
    if settings.portfolio.risk_pct is not None:
        risk_updates["risk_per_trade_pct"] = float(settings.portfolio.risk_pct)
    if settings.portfolio.short_weight != 1.0:
        risk_updates["short_risk_factor"] = float(settings.portfolio.short_weight)
    if settings.portfolio.vol_target is not None:
        risk_updates["sizing"] = "vol_target"
        risk_updates["target_vol_annual"] = float(settings.portfolio.vol_target)
    if symbol in settings.risk.funding_filter_bps:
        risk_updates["max_funding_bps_8h"] = float(
            settings.risk.funding_filter_bps[symbol]
        )
    risk = settings.risk.model_copy(update=risk_updates)
    execution_updates: dict[str, Any] = {}
    funding_csv = settings.execution.funding_files.get(symbol)
    if funding_csv:
        execution_updates["funding"] = "csv"
        execution_updates["funding_csv"] = funding_csv
        execution_updates["funding_instrument"] = symbol
    elif settings.execution.funding_files:
        # A coin without its own funding file pays no funding. It must never
        # borrow the default coin's file.
        execution_updates["funding"] = "none"
        execution_updates["funding_csv"] = None
        execution_updates["funding_instrument"] = None
    execution = (
        settings.execution.model_copy(update=execution_updates)
        if execution_updates
        else settings.execution
    )
    return settings.model_copy(
        update={"instruments": instruments, "risk": risk, "execution": execution}
    )


class _SymbolStrategy:
    """Prefix the signal key with the coin so two coins never share a key."""

    def __init__(self, strategy: BaseStrategy, symbol: str) -> None:
        self._strategy = strategy
        self._symbol = symbol
        self.id = strategy.id
        self.name = getattr(strategy, "name", strategy.id)
        self.version = strategy.version
        self.params = strategy.params

    def warmup_requirements(self):
        return self._strategy.warmup_requirements()

    def evaluate(self, md):
        output = self._strategy.evaluate(md)
        signal = output.signal
        if signal is not None and not signal.key.startswith(f"{self._symbol}:"):
            output = output.model_copy(
                update={
                    "signal": signal.model_copy(
                        update={"key": f"{self._symbol}:{signal.key}"}
                    )
                }
            )
        return output

    def __getattr__(self, name: str) -> Any:
        return getattr(self._strategy, name)


class PortfolioEngine(TradingEngine):
    """Runs one strategy per coin on one shared account."""

    def __init__(
        self,
        settings: Settings,
        store: Store,
        feed: Any | None = None,
        strategy: BaseStrategy | None = None,
        mode: str = "paper",
        feed_factory: Any | None = None,
        strategy_factory: Any | None = None,
        notifier: Any | None = None,
        broker: Any | None = None,
    ) -> None:
        self._members: dict[str, TradingEngine] = {}
        self._member_risk: dict[str, float] = {}
        self._member_unrealized: dict[str, float] = {}
        self._returns_cache: dict[str, tuple[datetime, dict[date, float]]] = {}
        self._corr_cache: dict[tuple[str, str, date], float | None] = {}
        self._equity = float(settings.risk.initial_capital)
        self._day_stats = DayStats()
        primary = settings.instruments.primary
        primary_settings = symbol_settings(settings, primary).model_copy(
            update={"instruments": settings.instruments}
        )
        super().__init__(
            primary_settings,
            store,
            feed=feed,
            strategy=strategy,
            mode=mode,
            feed_factory=feed_factory,
            strategy_factory=strategy_factory,
            notifier=notifier,
            broker=broker,
        )
        primary = self.settings.instruments.primary
        self._bars = {primary: self._bars.get(primary, [])}
        self._aggregated = {
            symbol: aggregator
            for symbol, aggregator in self._aggregated.items()
            if symbol == primary
        }
        self._signal_aggregated = {
            symbol: aggregator
            for symbol, aggregator in self._signal_aggregated.items()
            if symbol == primary
        }
        self._equity = float(self.state.equity)
        self._day_stats = self.state.day_stats.model_copy()
        self._build_members()
        self._init_selection()

    # --- walk-forward selection -------------------------------------------
    def _init_selection(self) -> None:
        cfg = self.settings.portfolio
        self._selection: list[str] | None = None
        self._selection_stamp: str | None = None
        self._walk_forward = (
            load_walk_forward() if cfg.enabled and cfg.selection == "walk_forward" else None
        )
        if self._walk_forward is not None:
            self._apply_selection(datetime.now(timezone.utc))

    def _apply_selection(self, when: datetime) -> None:
        """Pick the coin list for the year of ``when`` from closed trades only."""
        data = getattr(self, "_walk_forward", None)
        if data is None:
            return
        cfg = self.settings.portfolio
        stamp = rebalance_date(when, list((data.get("dates") or {}).keys()))
        if stamp is None or stamp == self._selection_stamp:
            return
        chosen = walk_forward_list(
            data,
            when,
            min_trades=int(cfg.min_trades),
            min_pf=float(cfg.min_pf),
            max_dd_pct=float(cfg.max_dd_pct),
            initial_capital=float(self.settings.risk.initial_capital),
            core=list(cfg.core_symbols),
        )
        if not chosen:
            return
        allowed = [symbol for symbol in self._members if symbol in set(chosen)]
        if not allowed:
            return
        self._selection = allowed
        self._selection_stamp = stamp
        for symbol, member in self._members.items():
            member._symbol_allowed = symbol in allowed
            if member._symbol_allowed and member.state.block_reason == "not_selected":
                member.state.block_reason = None
                member.state.block_detail = None
                member.state.block_count = 0

    # --- members ----------------------------------------------------------
    def _build_members(self) -> None:
        primary = self.settings.instruments.primary
        members: dict[str, TradingEngine] = {primary: self}
        for symbol in portfolio_symbols(self.settings):
            if symbol == primary:
                continue
            member_settings = symbol_settings(self.settings, symbol)
            # The paper goal is one book for the whole account: only the parent
            # sends the goal alert, and it uses the real store keys.
            member_settings = member_settings.model_copy(
                update={
                    "alerts": member_settings.alerts.model_copy(
                        update={"paper_goal": False}
                    )
                }
            )
            member = TradingEngine(
                member_settings,
                NamespacedStore(self.store, f"pf:{symbol}:"),
                feed=None,
                strategy=_SymbolStrategy(
                    resolve_strategy(
                        member_settings.strategy.id, member_settings.strategy.params
                    ),
                    symbol,
                ),
                mode=self.mode,
                notifier=self.notifier,
                broker=self.broker,
            )
            member.record_marks = False
            member.auto_risk_live = False
            # The journal reads BTC's candles and the correlation from the parent.
            member._portfolio_parent = self
            member.edge_guard = self.edge_guard
            member._correlation_block = self._correlation_block  # type: ignore[method-assign]
            member.state.status = self.state.status
            member.state.mode = self.state.mode
            member.state.provider = self.state.provider
            member.state.emergency = self.state.emergency
            members[symbol] = member
        self._members = members
        # Every member reads the whole market: the regime filters (breadth,
        # ETH/BTC, BTC volatility) need the other coins' closed bars.
        shared: dict[str, list[Bar]] = {}
        for symbol, engine in members.items():
            own = engine._signal_aggregated or engine._aggregated
            bars = own[symbol].bars if own and symbol in own else engine._bars.get(symbol)
            if bars is not None:
                shared[symbol] = bars
        for engine in members.values():
            engine._shared_bars = shared
        self._member_day_trades = {
            symbol: member.state.day_stats.trades for symbol, member in members.items()
        }
        self._member_risk = {
            symbol: float(member.state.open_risk) for symbol, member in members.items()
        }
        self._member_unrealized = {
            symbol: float(member.state.unrealized) for symbol, member in members.items()
        }
        self._sync_members()

    @property
    def members(self) -> dict[str, TradingEngine]:
        return self._members

    def _others(self) -> list[TradingEngine]:
        return [member for member in self._members.values() if member is not self]

    def _open_count(self) -> int:
        return sum(
            1
            for member in self._members.values()
            if member.execution.position is not None or member.execution.has_pending()
        )

    def _sync_members(self) -> None:
        open_count = self._open_count()
        open_risk = sum(self._member_risk.values())
        unrealized = sum(self._member_unrealized.values())
        last_exit = max(
            (
                member.last_exit_ts
                for member in self._members.values()
                if member.last_exit_ts is not None
            ),
            default=None,
        )
        for member in self._members.values():
            member.state.equity = self._equity
            member.peak_equity = self.peak_equity
            member.state.day_stats = self._day_stats.model_copy()
            member.state.open_risk = open_risk
            member.state.unrealized = unrealized
            member.state.open_positions = open_count
            member.state.emergency = self.state.emergency
            member.last_exit_ts = last_exit

    # --- correlation cap --------------------------------------------------
    def _daily_returns(self, symbol: str) -> dict[date, float]:
        member = self._members.get(symbol)
        if member is None:
            return {}
        bars = member._chart_bars or member._bars.get(symbol) or []
        if not bars:
            return {}
        last = bars[-1].t
        cached = self._returns_cache.get(symbol)
        if cached is not None and cached[0] == last:
            return cached[1]
        closes: dict[date, float] = {}
        for bar in bars:
            closes[bar.t.date()] = bar.c
        days = sorted(closes)
        out: dict[date, float] = {}
        for index in range(1, len(days)):
            if (days[index] - days[index - 1]).days != 1:
                continue
            prev = closes[days[index - 1]]
            if prev > 0:
                out[days[index]] = closes[days[index]] / prev - 1.0
        self._returns_cache[symbol] = (last, out)
        return out

    def _correlation_between(self, symbol_a: str, symbol_b: str, when: datetime) -> float | None:
        if symbol_a == symbol_b:
            return 1.0
        key = (symbol_a, symbol_b, when.date())
        if key in self._corr_cache:
            return self._corr_cache[key]
        cutoff = when.date()
        returns_a = self._daily_returns(symbol_a)
        returns_b = self._daily_returns(symbol_b)
        common = sorted(day for day in returns_a if day in returns_b and day < cutoff)[-90:]
        result: float | None = None
        if len(common) >= 30:
            xs = [returns_a[day] for day in common]
            ys = [returns_b[day] for day in common]
            mean_x = sum(xs) / len(xs)
            mean_y = sum(ys) / len(ys)
            cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
            var_x = sum((x - mean_x) ** 2 for x in xs)
            var_y = sum((y - mean_y) ** 2 for y in ys)
            if var_x > 0 and var_y > 0:
                result = cov / math.sqrt(var_x * var_y)
        self._corr_cache[key] = result
        return result

    def _correlation_block(self, symbol: str, side: str, when: datetime) -> bool:
        limit = float(self.settings.portfolio.max_correlation or 0.0)
        if limit <= 0:
            return False
        for other_symbol, member in self._members.items():
            if other_symbol == symbol:
                continue
            position = member.execution.position
            if position is None or position.side != side:
                continue
            corr = self._correlation_between(symbol, other_symbol, when)
            if corr is not None and corr > limit:
                return True
        return False

    def _absorb(self, member: TradingEngine) -> None:
        member._update_open_risk()
        symbol = member.settings.instruments.primary
        if member.state.equity != self._equity:
            self._equity = float(member.state.equity)
            self.peak_equity = max(self.peak_equity, self._equity)
            self.invalidate_stats()
        day_trades = member.state.day_stats.trades
        if self._member_day_trades.get(symbol) != day_trades:
            # A member closed a trade (a flat trade changes the count, not the
            # equity): the account stats and the paper goal must read the book again.
            self._member_day_trades[symbol] = day_trades
            self.invalidate_stats()
        self._day_stats = member.state.day_stats.model_copy()
        self._member_risk[symbol] = float(member.state.open_risk)
        self._member_unrealized[symbol] = float(member.state.unrealized)

    def _combine_state(self) -> None:
        self.state.equity = self._equity
        self.state.day_stats = self._day_stats.model_copy()
        self.state.open_risk = sum(self._member_risk.values())
        self.state.unrealized = sum(self._member_unrealized.values())
        self.state.open_positions = self._open_count()
        self.state.orders = self.all_orders()
        self.state.position = self._featured_position()

    def _featured_position(self):
        if self.execution.position is not None:
            return self.execution.position
        for member in self._others():
            if member.execution.position is not None:
                return member.execution.position
        return None

    # --- tick -------------------------------------------------------------
    def _process(self, tick: Tick) -> None:
        previous = self._previous_tick_ts
        if not self._begin_tick(tick):
            duplicate = previous is not None and tick.ts <= previous
            if not duplicate:
                for member in self._others():
                    member._ingest_bars(tick)
                    member._previous_tick_ts = tick.ts
            return
        self._apply_selection(tick.ts)
        session = self.state.session
        for member in self._others():
            member._ingest_bars(tick)
            member._quotes = dict(tick.quotes)
            member.execution.set_quotes(tick.quotes)
            member.state.session = session
            member.state.last_bar_ts = tick.ts
            member.state.quality = self.state.quality
            member.state.staleness_ms = self.state.staleness_ms
            member._previous_tick_ts = tick.ts
            member.state.bars_available = len(
                member._bars.get(member.settings.instruments.primary, [])
            )
        self._sync_members()
        self._process_symbol(tick, session)
        self._absorb(self)
        for member in self._others():
            if member._replay_barrier is not None and tick.ts < member._replay_barrier:
                continue
            if member._replay_barrier is not None:
                member._replay_barrier = None
            self._sync_members()
            member._process_symbol(tick, session)
            self._absorb(member)
        self._sync_members()
        self._combine_state()
        self._finish_tick(tick)

    def _finish_tick(self, tick: Tick) -> None:
        if self.mode != "backtest":
            self._persist()
            for member in self._others():
                member._persist()
        self._combine_state()
        self._check_paper_goal_alert()
        self._record_portfolio_mark(tick.ts)

    def _record_portfolio_mark(self, stamp: datetime) -> None:
        if self._open_count() == 0:
            return
        self.store.append_equity_mark(
            self._equity + sum(self._member_unrealized.values()), stamp
        )

    def _on_new_session(self, session: SessionInfo) -> None:
        super()._on_new_session(session)
        self._day_stats = DayStats()
        for member in self._others():
            member.state.session = session
            member.state.day_stats = DayStats()
            member._rejections.clear()
            member.state.block_count = 0

    # --- lifecycle --------------------------------------------------------
    def start(self) -> None:
        super().start()
        for member in self._others():
            member.state.status = self.state.status
            member.state.emergency = self.state.emergency
            member.intended_status = self.intended_status

    def pause(self) -> None:
        super().pause()
        for member in self._others():
            member.state.status = self.state.status

    def stop(self) -> None:
        super().stop()
        for member in self._others():
            member.state.status = self.state.status

    def emergency_on(self) -> None:
        super().emergency_on()
        for member in self._others():
            member.state.emergency = True
            member.state.status = "paused"
            member.state.block_reason = "emergency_active"
            member.state.block_detail = "the emergency stop is on"
            member.execution.cancel_all()
            member._persist()

    def emergency_off(self) -> None:
        super().emergency_off()
        for member in self._others():
            member.state.emergency = False
            if member.state.block_reason == "emergency_active":
                member.state.block_reason = None
                member.state.block_detail = None
            member._persist()

    def rebuild_equity(self) -> dict[str, Any]:
        result = super().rebuild_equity()
        if result.get("ok"):
            self._equity = float(self.state.equity)
            self._build_members()
            self._init_selection()
        return result

    def update_settings(self, settings: Settings) -> None:
        exposed: set[str] = set()
        for member in self._members.values():
            exposed.update(
                order.symbol
                for order in member.execution.orders
                if order.status == "pending"
            )
            if member.execution.position is not None:
                exposed.add(member.execution.position.symbol)
        if exposed:
            missing = exposed - set(settings.instruments.symbols)
            if missing:
                raise ValueError("cannot remove an instrument with exposure")
        super().update_settings(settings)
        primary = settings.instruments.primary
        self._bars = {primary: self._bars.get(primary, [])}
        self._aggregated = {
            symbol: aggregator
            for symbol, aggregator in self._aggregated.items()
            if symbol == primary
        }
        self._signal_aggregated = {
            symbol: aggregator
            for symbol, aggregator in self._signal_aggregated.items()
            if symbol == primary
        }
        self._build_members()
        self._init_selection()

    # --- orders and positions --------------------------------------------
    def all_orders(self) -> list[Order]:
        orders: list[Order] = []
        for member in self._members.values():
            orders.extend(member.execution.orders)
        return orders

    def positions(self) -> list[PositionModel]:
        result: list[PositionModel] = []
        for symbol, member in self._members.items():
            position = member.execution.position
            if position is None:
                continue
            risk = float(self._member_risk.get(symbol, 0.0))
            unrealized = float(self._member_unrealized.get(symbol, 0.0))
            result.append(
                PositionModel(
                    symbol=position.symbol,
                    side=position.side,
                    units=position.units,
                    entry_price=position.entry_price,
                    stop_price=position.stop_price,
                    target_price=position.target_price,
                    opened_ts=position.opened_ts,
                    unrealized=unrealized,
                    r_open=(unrealized / risk) if risk else None,
                    breakeven=(
                        position.stop_price >= position.entry_price
                        if position.side == "long"
                        else position.stop_price <= position.entry_price
                    ),
                    trailing=member.builder._trailing_armed(position),
                )
            )
        return result

    def portfolio_info(self) -> dict[str, Any]:
        cfg = self.settings.portfolio
        members: list[dict[str, Any]] = []
        for symbol, member in self._members.items():
            position = member.execution.position
            bars = member._bars.get(symbol) or []
            members.append(
                {
                    "symbol": symbol,
                    "status": member.state.status,
                    "has_position": position is not None,
                    "has_pending": member.execution.has_pending(),
                    "side": position.side if position else None,
                    "units": position.units if position else 0,
                    "open_risk": round(float(self._member_risk.get(symbol, 0.0)), 2),
                    "unrealized": round(
                        float(self._member_unrealized.get(symbol, 0.0)), 2
                    ),
                    "last_price": bars[-1].c if bars else None,
                    "block_reason": member.state.block_reason,
                    "selected": bool(getattr(member, "_symbol_allowed", True)),
                }
            )
        return {
            "enabled": bool(cfg.enabled),
            "symbols": list(self._members.keys()),
            "selection": cfg.selection,
            "active_symbols": (
                list(self._selection)
                if getattr(self, "_selection", None) is not None
                else list(self._members.keys())
            ),
            "rebalance_date": getattr(self, "_selection_stamp", None),
            "open_positions": self._open_count(),
            "max_concurrent": int(cfg.max_concurrent),
            "open_risk": round(sum(self._member_risk.values()), 2),
            "max_open_risk_pct": float(cfg.max_open_risk_pct),
            "unrealized": round(sum(self._member_unrealized.values()), 2),
            "members": members,
        }

    def close_positions(self, reason: str = "manual") -> list[TradeRecord]:
        trades: list[TradeRecord] = []
        self._sync_members()
        for member in self._members.values():
            trade = member.execution.close(reason)
            if trade is None:
                continue
            member._on_trade_closed(trade)
            self._absorb(member)
            self._sync_members()
            trades.append(trade)
        self._combine_state()
        if self.mode != "backtest":
            self._persist()
            for member in self._others():
                member._persist()
            self._check_paper_goal_alert()
        return trades

    def cancel_orders(self) -> int:
        cancelled = 0
        for member in self._members.values():
            cancelled += member.execution.cancel_all()
        self._combine_state()
        return cancelled

    def any_position(self) -> bool:
        return any(
            member.execution.position is not None for member in self._members.values()
        )

    def any_pending(self) -> bool:
        return any(member.execution.has_pending() for member in self._members.values())

    # --- output -----------------------------------------------------------
    def quotes(self) -> dict[str, dict[str, Any]]:
        payload: dict[str, dict[str, Any]] = {}
        for member in self._members.values():
            if member is self:
                payload.update(super().quotes())
            else:
                payload.update(member.quotes())
        return payload

    def rejection_totals(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for member in self._members.values():
            for reason, count in member._rejection_totals.items():
                totals[reason] = totals.get(reason, 0) + int(count)
        return totals

    def refusal_recent(self) -> list[dict[str, Any]]:
        recent: list[dict[str, Any]] = []
        for member in self._members.values():
            recent.extend(member._rejection_recent)
        recent.sort(key=lambda item: str(item.get("ts") or ""))
        return recent[-REJECTION_RECENT_LIMIT:]

    def snapshot(self, stats: dict[str, Any] | None = None) -> dict[str, Any]:
        primary = self.settings.instruments.primary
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
            positions=self.positions(),
            portfolio=self.portfolio_info(),
            paper_goal=self.paper_goal(),
            paper_events=self.paper_events(),
            peak_equity=self.peak_equity,
        )
