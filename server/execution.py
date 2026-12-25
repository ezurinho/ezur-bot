"""Paper execution engine.

Fill, bracket and close. The rule that matters: when a bar touches both the
stop and the target, the stop wins and the trade says so in its diagnostics.

Two fill models, both declared instead of assumed:

* ``next_open`` (default) market order at the next bar's open, slippage bounded
  by ``max_slippage_ticks``. The entry bar counts: if it reaches the stop, the
  trade dies on the bar it was born on and says ``same_bar_exit``.
* ``signal_price`` uses the price the signal was generated at, but only when the
  next bar actually traded through it. If the bar opened past it, the fill
  degrades to ``next_open`` and says ``fill_fallback`` in the diagnostics. If
  OHLC cannot establish whether a stop or target extreme happened before that
  fill, it also degrades instead of using future information.
Every model rejects an entry whose opening fill is already through the stop
or has already reached the target. A later stop gap fills at the bar open with
adverse slippage, never at the stale stop price.

Cost model (from strategy_spec). The exchange fee is charged once: an explicit
commission (percentage of the notional or per unit) replaces the bps fee; the
bps fee only applies when there is no explicit commission. The half spread and
the impact are always added: they are not the exchange fee.
- commission_pct_side / commission_per_unit_side: explicit commission per side
- fee_maker_bps / fee_taker_bps: per-side fees in basis points when no explicit commission is set
- half_spread_bps: half the bid-ask spread in basis points
- assumed_fill: "taker" | "maker" | "mixed" (how the entry is classified)
- impact_model: "none" | "sqrt_law" | "ofi" (market impact model)
- cooldown_bars: minimum bars between entries

A model that does not change behaviour is a config option that lies, which is
worse than not offering it.
"""

from __future__ import annotations

from bisect import bisect_right

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Literal, Mapping
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from .config import ExecutionConfig, InstrumentConfig
from .models import Bar, Order, Position, Quote, RiskDecision, TradeRecord
from .strategy.base import Signal

ExitReason = Literal["stop", "target", "manual", "session_close", "cancel"]

# The history travels in each snapshot: limiting it prevents the state it serves
# The API grows with each signal of a months-long run.
MAX_ORDERS = 200


class ExecutionEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["fill", "exit", "cancel"]
    symbol: str
    price: float = 0.0
    units: int = 0
    reason: str = ""
    trade: TradeRecord | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class FundingSchedule:
    """Funding payments loaded from a CSV, in time order.

    Two layouts are accepted: ``ts,instrument,funding_rate[,interval_hours]``
    (Binance Vision monthly archives and the OKX funding history) or
    ``fundingTime,fundingRate`` with epoch milliseconds. ``funding_rate`` is a
    fraction of the notional per payment (0.0001 = 1 bp). A positive rate means
    the long pays. ``instrument`` keeps only the rows of one symbol; when it is
    None every row is kept.
    """

    def __init__(self, rows: Iterable[tuple[datetime, float]], instrument: str | None = None) -> None:
        self.instrument = instrument
        self.rows = sorted(rows, key=lambda item: item[0])

    @classmethod
    def from_csv(cls, path: str | Path, instrument: str | None = None) -> "FundingSchedule":
        import csv

        rows: list[tuple[datetime, float]] = []
        with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for raw in reader:
                stamp = _parse_funding_stamp(raw)
                rate = _parse_funding_rate(raw)
                if stamp is None or rate is None:
                    continue
                if instrument and not _instrument_matches(raw.get("instrument"), instrument):
                    continue
                rows.append((stamp, rate))
        return cls(rows, instrument=instrument)

    def _stamps(self) -> list[datetime]:
        stamps = getattr(self, "_stamp_cache", None)
        if stamps is None or len(stamps) != len(self.rows):
            stamps = [row[0] for row in self.rows]
            self._stamp_cache = stamps
        return stamps

    def rate_at(self, when: datetime) -> float | None:
        """Last funding rate at or before ``when``, or None when there is none."""
        stamp = when if when.tzinfo is not None else when.replace(tzinfo=timezone.utc)
        index = bisect_right(self._stamps(), stamp) - 1
        return self.rows[index][1] if index >= 0 else None

    def sum_between(self, start: datetime, end: datetime) -> float:
        """Sum of the rates paid in ``(start, end]``."""
        opened = start if start.tzinfo is not None else start.replace(tzinfo=timezone.utc)
        closed = end if end.tzinfo is not None else end.replace(tzinfo=timezone.utc)
        stamps = self._stamps()
        lo = bisect_right(stamps, opened)
        hi = bisect_right(stamps, closed)
        return sum(rate for _, rate in self.rows[lo:hi])


def _parse_funding_stamp(raw: dict[str, Any]) -> datetime | None:
    value = raw.get("ts") or raw.get("fundingTime") or raw.get("funding_time") or raw.get("time")
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.lstrip("-").isdigit():
            number = int(text)
            if number > 10**11:
                number = number / 1000.0
            return datetime.fromtimestamp(number, tz=timezone.utc)
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


def _parse_funding_rate(raw: dict[str, Any]) -> float | None:
    value = raw.get("funding_rate") or raw.get("fundingRate") or raw.get("rate")
    if value is None:
        return None
    try:
        rate = float(str(value).strip())
    except (TypeError, ValueError):
        return None
    return rate if rate == rate and abs(rate) < 1.0 else None


def _instrument_matches(row_instrument: Any, wanted: str) -> bool:
    if row_instrument is None or not str(row_instrument).strip():
        return True
    left = str(row_instrument).upper().replace("-", "").replace("_", "")
    right = wanted.upper().replace("-", "").replace("_", "")
    return left.startswith(right) or right.startswith(left)


class ExecutionEngine:
    def __init__(
        self,
        config: ExecutionConfig,
        instruments: dict[str, InstrumentConfig],
        mode: str = "paper",
        funding_schedule: FundingSchedule | None = None,
        broker: Any | None = None,
    ) -> None:
        self.config = config
        self.instruments = instruments
        self.mode = mode
        self.funding_schedule = funding_schedule
        self.broker = broker
        self.position: Position | None = None
        self.orders: list[Order] = []
        self.last_price: float | None = None
        self._seen_signals: set[str] = set()
        self._armed_at: dict[str, datetime] = {}
        self._entry_bar_index: dict[str, int] = {}  # symbol -> bar index when filled
        # Bar index per symbol. `on_bar` advances it on every call unless the
        # caller passes its own index (the engine does), so the cooldown counts
        # real bars instead of staying at zero forever.
        self._bar_counter: dict[str, int] = {}
        self._current_bar_index: dict[str, int] = {}
        self.last_arm_rejection: str | None = None
        # Orders already armed for the candle being processed. The engine
        # evaluates a candle once, but a restored callback or a manual call can
        # reach arm() twice; the same order must reach the book once per candle.
        self._armed_stamp: datetime | None = None
        self._armed_shapes: set[tuple[str, str, int, float | None, float | None]] = set()
        # Last actual quote from the feed. Without quote `half_spread_bps` is used.
        self._quotes: dict[str, Quote] = {}

    # --- helpers ----------------------------------------------------------
    def _instrument(self, symbol: str) -> InstrumentConfig:
        return self.instruments[symbol]

    def set_quotes(self, quotes: Mapping[str, Quote] | None) -> None:
        """Set the current bid/ask; the feed renews it before each candle."""
        self._quotes = dict(quotes or {})

    def _half_spread_bps(self, symbol: str) -> float:
        quote = self._quotes.get(symbol)
        if quote is None:
            return self.config.half_spread_bps
        return quote.spread_bps / 2

    def _pnl(self, symbol: str, side: str, entry: float, exit_price: float, units: int) -> float:
        spec = self._instrument(symbol)
        ticks = (exit_price - entry) / spec.tick_size
        if side == "short":
            ticks = -ticks
        return ticks * spec.tick_value * units


    def _impact_bps(self, symbol: str, notional_usd: float, units: int, side: str) -> float:
        """Market impact in basis points for a given notional."""
        cfg = self.config
        if cfg.impact_model == "none" or notional_usd <= 0:
            return 0.0
        # Daily volume estimate (simplified: use a fixed ADV or derive from data)
        # For now, use a simple sqrt law: impact ~ 0.1 * sqrt(notional / adv) bps
        # where ADV is approximated from the instrument's tick value and typical volume
        adv_usd = 1_000_000_000  # $1B daily volume default (placeholder)
        if cfg.impact_model == "sqrt_law":
            return 0.1 * (notional_usd / adv_usd) ** 0.5 * 10000  # in bps
        elif cfg.impact_model == "ofi":
            # Order flow imbalance model - simplified
            return 0.05 * (notional_usd / adv_usd) ** 0.5 * 10000
        return 0.0

    def _slippage_ticks(self, units: int) -> float:
        """Slippage ticks: base plus linear impact by size, with cap."""
        cfg = self.config
        ticks = cfg.slippage_ticks + cfg.slippage_ticks_per_100_units * max(units, 0) / 100.0
        return min(ticks, float(cfg.max_slippage_ticks))

    def funding_rate_at(self, when: datetime) -> float | None:
        """Last funding rate of the loaded schedule at or before ``when``."""
        if self.funding_schedule is None:
            return None
        return self.funding_schedule.rate_at(when)

    def _funding(self, position: Position, when: datetime, price: float) -> float:
        """Accumulated funding of the position, in quote currency.

        It is charged/paid at each 8h UTC border (00, 08, 16) that the position
        open cross. Positive rate = the long pays; the short one charges. Without
        `real_timestamps` or no rate, returns 0: a charge is not invented.
        With ``funding="csv"`` the payments come from the loaded schedule: every
        payment between the open and the close is summed and applied to the
        notional at the entry price."""
        cfg = self.config
        if cfg.funding == "csv":
            if self.funding_schedule is None:
                return 0.0
            total_rate = self.funding_schedule.sum_between(position.opened_ts, when)
            if total_rate == 0:
                return 0.0
            spec = self._instrument(position.symbol)
            contract = spec.tick_value / spec.tick_size if spec.tick_size else 0.0
            notional = position.units * contract * position.entry_price
            sign = 1.0 if position.side == "long" else -1.0
            return -sign * notional * total_rate
        if cfg.funding != "real_timestamps" or cfg.funding_rate_bps_8h == 0:
            return 0.0
        opened = position.opened_ts
        opened = opened if opened.tzinfo else opened.replace(tzinfo=timezone.utc)
        closed = when if when.tzinfo else when.replace(tzinfo=timezone.utc)
        base = opened.replace(minute=0, second=0, microsecond=0)
        hours = 8 - (base.hour % 8)
        if hours == 0:
            hours = 8
        boundary = base + timedelta(hours=hours)
        periods = 0
        while boundary <= closed and periods < 10_000:
            periods += 1
            boundary += timedelta(hours=8)
        if periods == 0:
            return 0.0
        spec = self._instrument(position.symbol)
        contract = spec.tick_value / spec.tick_size if spec.tick_size else 0.0
        notional = position.units * contract * price
        sign = 1.0 if position.side == "long" else -1.0
        return -sign * notional * cfg.funding_rate_bps_8h * 1e-4 * periods

    def _fees(self, symbol: str, units: int, price: float, is_maker: bool | None = None) -> float:
        """Fee for one side (entry or exit) in quote currency.

        The exchange fee is charged once. An explicit commission (percentage of
        the notional, or per unit) replaces the bps fee; the bps fee only applies
        when there is no explicit commission. The half spread and the impact are
        always added: they are not the exchange fee. The half spread is measured
        from the live bid/ask when the feed provides one, and falls back to the
        configured `half_spread_bps` otherwise.
        """
        cfg = self.config
        spec = self._instrument(symbol)
        contract = spec.tick_value / spec.tick_size if spec.tick_size else 0.0
        notional = units * contract * price

        half_spread = self._half_spread_bps(symbol)

        if cfg.commission_pct_side > 0:
            commission = notional * cfg.commission_pct_side
            extra_bps = half_spread
        elif cfg.commission_per_unit_side > 0:
            commission = cfg.commission_per_unit_side * units
            extra_bps = half_spread
        else:
            if cfg.assumed_fill == "maker":
                fee_bps = cfg.fee_maker_bps
            elif cfg.assumed_fill == "taker":
                fee_bps = cfg.fee_taker_bps
            else:  # mixed
                fee_bps = (cfg.fee_maker_bps + cfg.fee_taker_bps) / 2
            commission = 0.0
            extra_bps = fee_bps + half_spread

        impact_bps = self._impact_bps(symbol, notional, units, "long")
        return commission + notional * (extra_bps + impact_bps) * 1e-4

    def round_trip_fee_per_unit(self, symbol: str, price: float) -> float:
        """Commission and round trip spread per unit, in quote currency.

        It is the toll that one extra unit pays. Risk compares it with
        stop loss to not accept signals whose cost eats up the edge."""
        return 2 * self._fees(symbol, 1, price)

    def _risk_capped_units(self, order: Order, fill: float) -> int:
        """Units that keep the stop loss within the budget.

        The risk is decided by the signal price; the fill can be longer
        far from the stop and the round trip pays commissions and spread. By knowing the
        fill real the size is recalculated so that the net in the stop does not exceed
        the budget that approved risk."""
        if order.stop_price is None or order.risk_budget <= 0:
            return order.units
        spec = self._instrument(order.symbol)
        risk_per_unit = abs(fill - order.stop_price) / spec.tick_size * spec.tick_value
        fees_per_unit = self._fees(order.symbol, 1, fill) + self._fees(
            order.symbol, 1, order.stop_price
        )
        total_per_unit = risk_per_unit + fees_per_unit
        if total_per_unit <= 0:
            return order.units
        units = int(order.risk_budget // total_per_unit)
        lot = spec.lot_size
        if lot < 1:
            raise ValueError("lot_size must be at least 1")
        units = (units // lot) * lot
        return min(order.units, units)

    def open_pnl(self, position: Position, price: float) -> float:
        """Which would leave the position if it were closed now at `price`.

        Collect the entry fee already paid and the exit fee: a
        mark-to-market that only looks at the price paints a lower drawdown than the
        that would take the account at closing."""
        return (
            self._pnl(
                position.symbol,
                position.side,
                position.entry_price,
                price,
                position.units,
            )
            - position.entry_fees
            - self._fees(position.symbol, position.units, price)
        )

    def has_pending(self) -> bool:
        return any(order.status == "pending" for order in self.orders)

    def seen_signal(self, key: str) -> bool:
        """The key has already been put together: reevaluating it would only inflate the rejections."""
        return key in self._seen_signals

    # --- lifecycle --------------------------------------------------------
    def arm(
        self,
        decision: RiskDecision,
        signal: Signal,
        symbol: str,
        reference_price: float,
        now: datetime | None = None,
        armed_at: datetime | None = None,
        purpose: str = "entry",
    ) -> Order | None:
        self.last_arm_rejection = None
        if not decision.approved:
            return None
        if signal.key in self._seen_signals:
            return None
        if purpose == "pyramid":
            # An add needs an open same-side position and no order in flight.
            if self.position is None or self.position.side != signal.side or self.has_pending():
                return None
        stamp = now or datetime.now(timezone.utc)
        shape = (
            symbol,
            signal.side,
            decision.units,
            signal.stop_price,
            signal.target_price,
        )
        if stamp != self._armed_stamp:
            self._armed_stamp = stamp
            self._armed_shapes = set()
        if shape in self._armed_shapes:
            return None
        if purpose != "pyramid" and (self.position is not None or self.has_pending()):
            return None
        # Cooldown check. The order fills on the next bar, so it is allowed
        # when that next bar is already past the cooldown.
        if self.config.cooldown_bars > 0:
            last_entry_bar = self._entry_bar_index.get(symbol)
            current_bar = self._current_bar_index.get(symbol)
            if (
                last_entry_bar is not None
                and current_bar is not None
                and last_entry_bar + self.config.cooldown_bars > current_bar + 1
            ):
                self.last_arm_rejection = "cooldown_active"
                return None
        order = Order(
            id=uuid4().hex[:12],
            symbol=symbol,
            side=signal.side,
            units=decision.units,
            kind="market",
            price=reference_price,
            status="pending",
            created_ts=stamp,
            stop_price=signal.stop_price,
            target_price=signal.target_price,
            signal_key=signal.key,
            risk_budget=decision.risk_budget,
            purpose="pyramid" if purpose == "pyramid" else "entry",
        )
        self.orders.append(order)
        self._armed_at[order.id] = armed_at or stamp
        self._armed_shapes.add(shape)
        self._seen_signals.add(signal.key)
        self._trim_orders()
        return order

    def _trim_orders(self) -> None:
        if len(self.orders) <= MAX_ORDERS:
            return
        pending = [order for order in self.orders if order.status == "pending"]
        history = [order for order in self.orders if order.status != "pending"]
        room = max(0, MAX_ORDERS - len(pending))
        self.orders = (history[-room:] if room else []) + pending

    def on_bar(self, bars: dict[str, Bar], bar_index: int | None = None) -> list[ExecutionEvent]:
        events: list[ExecutionEvent] = []
        for symbol in bars:
            if bar_index is None:
                self._bar_counter[symbol] = self._bar_counter.get(symbol, 0) + 1
                self._current_bar_index[symbol] = self._bar_counter[symbol]
            else:
                self._current_bar_index[symbol] = bar_index
        pending = [order for order in self.orders if order.status == "pending"]
        for order in pending:
            if order.status != "pending":
                continue
            bar = bars.get(order.symbol)
            if bar is None:
                continue
            if bar.t < order.created_ts:
                # The order was armed on this candle (or later). A restored
                # order must not fill on a candle that closed before it existed.
                continue
            current_bar = self._current_bar_index.get(order.symbol, 0)
            last_entry_bar = self._entry_bar_index.get(order.symbol)
            # Cooldown check at fill time
            if (
                self.config.cooldown_bars > 0
                and last_entry_bar is not None
                and last_entry_bar + self.config.cooldown_bars > current_bar
            ):
                order.status = "rejected"
                events.append(
                    ExecutionEvent(
                        type="cancel",
                        symbol=order.symbol,
                        units=order.units,
                        reason="cooldown_active",
                        diagnostics={
                            "signal_price": order.price,
                            "bar_open": bar.o,
                            "cooldown_bars": self.config.cooldown_bars,
                            "order_id": order.id,
                            "signal_key": order.signal_key,
                        },
                    )
                )
                continue
            plan = self._fill_plan(order, bar)
            if plan is None:
                order.status = "rejected"
                spec = self._instrument(order.symbol)
                slip = self._slippage_ticks(order.units) * spec.tick_size
                candidate_fill = bar.o + slip if order.side == "long" else bar.o - slip
                events.append(
                    ExecutionEvent(
                        type="cancel",
                        symbol=order.symbol,
                        units=order.units,
                        reason=self._entry_rejection(order, bar) or "gap_through_stop",
                        diagnostics={
                            "signal_price": order.price,
                            "bar_open": bar.o,
                            "candidate_fill": candidate_fill,
                            "stop_price": order.stop_price,
                            "target_price": order.target_price,
                            "fill_model": self.config.fill_model,
                            "order_id": order.id,
                            "signal_key": order.signal_key,
                        },
                    )
                )
                continue
            fill, reason, fill_diagnostics = plan
            fill_diagnostics["half_spread_bps"] = self._half_spread_bps(order.symbol)
            fill_diagnostics["spread_source"] = (
                "feed" if order.symbol in self._quotes else "config"
            )
            units = self._risk_capped_units(order, fill)
            if units < 1:
                order.status = "rejected"
                events.append(
                    ExecutionEvent(
                        type="cancel",
                        symbol=order.symbol,
                        units=order.units,
                        reason="risk_budget_exceeded",
                        diagnostics={
                            "fill_price": fill,
                            "signal_price": order.price,
                            "stop_price": order.stop_price,
                            "risk_budget": order.risk_budget,
                            "fill_model": self.config.fill_model,
                            "order_id": order.id,
                            "signal_key": order.signal_key,
                        },
                    )
                )
                continue
            order.units = units
            notional_rejection = self._notional_rejection(order, fill)
            if notional_rejection is not None:
                order.status = "rejected"
                events.append(
                    ExecutionEvent(
                        type="cancel",
                        symbol=order.symbol,
                        units=order.units,
                        reason=notional_rejection,
                        diagnostics={
                            "fill_price": fill,
                            "fill_model": self.config.fill_model,
                            "notional": fill * self._instrument(order.symbol).contract_size * order.units,
                            "min_notional": self._instrument(order.symbol).min_notional,
                            "contract_size": self._instrument(order.symbol).contract_size,
                            "order_id": order.id,
                            "signal_key": order.signal_key,
                        },
                    )
                )
                continue
            if self.broker is not None:
                broker_fill = self.broker.open(order, bar, self._instrument(order.symbol))
                if broker_fill is None:
                    order.status = "rejected"
                    events.append(
                        ExecutionEvent(
                            type="cancel",
                            symbol=order.symbol,
                            units=order.units,
                            reason="broker_rejected",
                            diagnostics={
                                "broker_error": getattr(self.broker, "_last_error", None),
                                "order_id": order.id,
                                "signal_key": order.signal_key,
                            },
                        )
                    )
                    continue
                fill = broker_fill.price
                order.units = broker_fill.units
                fill_diagnostics.update(broker_fill.diagnostics)
                if broker_fill.order_id:
                    fill_diagnostics["broker_order_id"] = broker_fill.order_id
            order.status = "filled"
            order.price = fill
            if (
                order.purpose == "pyramid"
                and self.position is not None
                and self.position.side == order.side
            ):
                position = self.position
                added = order.units
                total = position.units + added
                position.entry_price = (
                    position.entry_price * position.units + fill * added
                ) / total
                position.units = total
                position.entry_fees += self._fees(order.symbol, added, fill)
                position.pyramid_adds += 1
                reason = "pyramid"
                fill_diagnostics["pyramid_add"] = True
            else:
                self.position = Position(
                    symbol=order.symbol,
                    side=order.side,
                    units=order.units,
                    entry_price=fill,
                    stop_price=order.stop_price or fill,
                    initial_stop_price=order.stop_price or fill,
                    target_price=order.target_price,
                    opened_ts=bar.t,
                    entry_fees=self._fees(order.symbol, order.units, fill),
                    entry_slippage=abs(fill - bar.o),
                    signal_key=order.signal_key,
                    initial_units=order.units,
                )
            self._entry_bar_index[order.symbol] = current_bar
            events.append(
                ExecutionEvent(
                    type="fill",
                    symbol=order.symbol,
                    price=fill,
                    units=order.units,
                    reason=reason,
                    diagnostics=fill_diagnostics,
                )
            )
        if self.position is not None:
            bar = bars.get(self.position.symbol)
            if bar is not None:
                self.last_price = bar.c
                hit = self._bracket_hit(self.position, bar)
                if hit is not None:
                    diagnostics = dict(hit.diagnostics)
                    diagnostics["half_spread_bps"] = self._half_spread_bps(
                        self.position.symbol
                    )
                    diagnostics["spread_source"] = (
                        "feed" if self.position.symbol in self._quotes else "config"
                    )
                    if bar.t == self.position.opened_ts:
                        diagnostics["same_bar_exit"] = True
                    price = hit.price
                    if hit.reason == "stop":
                        price, slip = self._exit_slippage(self.position, price)
                        diagnostics["exit_slippage"] = slip
                    if self.broker is not None:
                        broker_close = self.broker.close(
                            self.position,
                            hit.reason,
                            price,
                            bar.t,
                            self._instrument(self.position.symbol),
                        )
                        if broker_close is None:
                            events.append(
                                ExecutionEvent(
                                    type="cancel",
                                    symbol=self.position.symbol,
                                    units=self.position.units,
                                    reason="broker_close_failed",
                                    diagnostics={
                                        "broker_error": getattr(self.broker, "_last_error", None),
                                        "exit_reason": hit.reason,
                                    },
                                )
                            )
                            return events
                        price = broker_close.price
                        diagnostics.update(broker_close.diagnostics)
                        if broker_close.order_id:
                            diagnostics["broker_order_id"] = broker_close.order_id
                    events.append(
                        ExecutionEvent(
                            type="exit",
                            symbol=self.position.symbol,
                            price=price,
                            units=self.position.units,
                            reason=hit.reason,
                            trade=self.close(hit.reason, price, bar.t, diagnostics),
                            diagnostics=diagnostics,
                        )
                    )
        return events

    def _entry_rejection(self, order: Order, bar: Bar) -> str | None:
        spec = self._instrument(order.symbol)
        # The same slippage that pays the fill, size included: with the base, a
        # large order passed the filter and opened beyond its own target.
        slip = self._slippage_ticks(order.units) * spec.tick_size
        slipped = bar.o + slip if order.side == "long" else bar.o - slip
        if order.stop_price is not None:
            gapped = (
                slipped <= order.stop_price
                if order.side == "long"
                else slipped >= order.stop_price
            )
            if gapped:
                return "gap_through_stop"
        if order.target_price is not None:
            reached = (
                slipped >= order.target_price
                if order.side == "long"
                else slipped <= order.target_price
            )
            if reached:
                return "gap_through_target"
        return None

    def _notional_rejection(self, order: Order, fill: float) -> str | None:
        spec = self._instrument(order.symbol)
        if spec.min_notional is None:
            return None
        if spec.contract_size is None:
            raise ValueError("min_notional requires contract_size")
        if fill * spec.contract_size * order.units < spec.min_notional:
            return "below_min_notional"
        return None

    def _fill_plan(
        self, order: Order, bar: Bar
    ) -> tuple[float, str, dict[str, Any]] | None:
        """Price, reason and diagnostics for one pending order, or None to reject."""
        spec = self._instrument(order.symbol)
        slip = self._slippage_ticks(order.units) * spec.tick_size
        slipped = bar.o + slip if order.side == "long" else bar.o - slip
        model = self.config.fill_model

        if self._entry_rejection(order, bar) is not None:
            return None

        if model == "signal_price":
            reference = order.price + slip if order.side == "long" else order.price - slip
            inside = bar.l <= reference <= bar.h
            if inside:
                if order.stop_price is not None:
                    tol = spec.tick_size / 2
                    pre_entry_stop = (
                        bar.l <= order.stop_price + tol
                        if order.side == "long"
                        else bar.h >= order.stop_price - tol
                    )
                    if pre_entry_stop:
                        return slipped, "next_open", {"fill_fallback": "pre_entry_stop_unknown"}
                if order.target_price is not None:
                    tol = spec.tick_size / 2
                    pre_entry_target = (
                        bar.h >= order.target_price - tol
                        if order.side == "long"
                        else bar.l <= order.target_price + tol
                    )
                    if pre_entry_target:
                        return slipped, "next_open", {"fill_fallback": "pre_entry_target_unknown"}
                return reference, "signal_price", {}
            return slipped, "next_open", {"fill_fallback": "outside_range"}

        return slipped, "next_open", {}

    def _bracket_hit(self, position: Position, bar: Bar) -> "_Hit | None":
        spec = self._instrument(position.symbol)
        tol = spec.tick_size / 2
        stop = position.stop_price
        target = position.target_price
        long = position.side == "long"
        stop_fill = min(bar.o, stop) if long else max(bar.o, stop)
        gap = bar.o < stop if long else bar.o > stop
        stop_hit = bar.l <= stop + tol if long else bar.h >= stop - tol
        target_hit = target is not None and (
            bar.h >= target - tol if long else bar.l <= target + tol
        )
        diagnostics: dict[str, Any] = {}
        if gap:
            diagnostics["gap_through_stop"] = True
            diagnostics["gap_stop"] = True
        if stop_hit and target_hit:
            diagnostics["ambiguous_bar"] = True
        if stop_hit:
            return _Hit(price=stop_fill, reason="stop", diagnostics=diagnostics)
        if target_hit and target is not None:
            return _Hit(price=target, reason="target", diagnostics={})
        return None

    def close(
        self,
        reason: str,
        price: float | None = None,
        when: datetime | None = None,
        diagnostics: dict[str, Any] | None = None,
        funding: float | None = None,
    ) -> TradeRecord | None:
        if self.position is None:
            return None
        position = self.position
        close_diagnostics = dict(diagnostics or {})
        if price is not None:
            exit_price = price
        elif self.last_price is not None:
            exit_price = self.last_price
        else:
            exit_price = position.entry_price
        stamp = when or datetime.now(timezone.utc)
        if funding is None:
            funding = self._funding(position, stamp, exit_price)
        if price is None:
            exit_price, slip = self._exit_slippage(position, exit_price)
            close_diagnostics["exit_slippage"] = slip
        pnl_gross = self._pnl(position.symbol, position.side, position.entry_price, exit_price, position.units)
        # The entry has already paid the current spread upon entry; is kept so as not to
        # rewrite its cost with the exit spread. The positions
        # Old restored ones without `entry_fees` are recalculated as before.
        entry_fees = position.entry_fees or self._fees(
            position.symbol, position.units, position.entry_price
        )
        fees = entry_fees + self._fees(position.symbol, position.units, exit_price)
        risk = self._risk_per_unit(position)
        pnl_net = pnl_gross - fees + funding
        trade = TradeRecord(
            symbol=position.symbol,
            side=position.side,
            units=position.units,
            entry_price=position.entry_price,
            exit_price=exit_price,
            stop_price=position.stop_price,
            target_price=position.target_price,
            opened_ts=position.opened_ts,
            closed_ts=stamp,
            pnl_gross=pnl_gross,
            fees=fees,
            funding=funding,
            pnl_net=pnl_net,
            r_multiple=(pnl_net / (risk * position.units)) if risk * position.units else 0.0,
            exit_reason=reason,
            mode=self.mode,  # type: ignore[arg-type]
            signal_key=position.signal_key,
            diagnostics=close_diagnostics,
        )
        self.position = None
        return trade

    def scale_out(
        self,
        reason: str = "partial",
        price: float | None = None,
        when: datetime | None = None,
        fraction: float = 0.5,
        diagnostics: dict[str, Any] | None = None,
    ) -> TradeRecord | None:
        """Close part of the open position at market and keep the rest open.

        The closed slice pays its proportional part of the entry fees plus its
        own exit fee and becomes a normal TradeRecord with exit reason
        `partial`. The remaining position keeps its entry, initial stop and R.
        Returns None when the position is too small to split in one lot.
        """
        position = self.position
        if position is None:
            return None
        spec = self._instrument(position.symbol)
        lot = max(1, spec.lot_size)
        close_units = int(position.units * fraction) // lot * lot
        close_units = min(close_units, position.units - lot)
        if close_units < lot:
            return None
        close_diagnostics = dict(diagnostics or {})
        if price is not None:
            exit_price = price
        elif self.last_price is not None:
            exit_price = self.last_price
        else:
            exit_price = position.entry_price
        stamp = when or datetime.now(timezone.utc)
        if price is None:
            exit_price, slip = self._exit_slippage(position, exit_price)
            close_diagnostics["exit_slippage"] = slip
        pnl_gross = self._pnl(position.symbol, position.side, position.entry_price, exit_price, close_units)
        entry_fees = position.entry_fees * close_units / position.units
        fees = entry_fees + self._fees(position.symbol, close_units, exit_price)
        risk = self._risk_per_unit(position)
        pnl_net = pnl_gross - fees
        trade = TradeRecord(
            symbol=position.symbol,
            side=position.side,
            units=close_units,
            entry_price=position.entry_price,
            exit_price=exit_price,
            stop_price=position.stop_price,
            target_price=position.target_price,
            opened_ts=position.opened_ts,
            closed_ts=stamp,
            pnl_gross=pnl_gross,
            fees=fees,
            funding=0.0,
            pnl_net=pnl_net,
            r_multiple=(pnl_net / (risk * close_units)) if risk * close_units else 0.0,
            exit_reason=reason,
            mode=self.mode,  # type: ignore[arg-type]
            # One partial per position: its own key keeps the final close
            # from colliding with it on the unique signal index.
            signal_key=f"{position.signal_key}:partial" if position.signal_key else "",
            diagnostics=close_diagnostics,
        )
        position.units -= close_units
        position.entry_fees = max(0.0, position.entry_fees - entry_fees)
        return trade

    def _risk_per_unit(self, position: Position) -> float:
        spec = self._instrument(position.symbol)
        # Trailing moves the stop; the R of the operation is measured against the
        # initial stop or the denominator shrinks and the R shoots up.
        reference = position.initial_stop_price
        if reference is None:
            reference = position.stop_price
        return abs(position.entry_price - reference) / spec.tick_size * spec.tick_value

    def expire_pending(self, max_age_s: float, now: datetime) -> int:
        """Cancels incoming orders that are too old before they can be filled."""
        if max_age_s <= 0:
            return 0
        stamp = now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)
        expired = 0
        for order in self.orders:
            if order.status != "pending":
                continue
            created = self._armed_at.get(order.id, order.created_ts)
            created = created if created.tzinfo is not None else created.replace(tzinfo=timezone.utc)
            if (stamp - created).total_seconds() > max_age_s:
                order.status = "cancelled"
                expired += 1
        return expired

    def _exit_slippage(self, position: Position, price: float) -> tuple[float, float]:
        """Exit to market: always against, with the same limit as the entry."""
        spec = self._instrument(position.symbol)
        slip = self._slippage_ticks(position.units) * spec.tick_size
        return (price - slip if position.side == "long" else price + slip), slip

    def cancel_all(self) -> int:
        cancelled = 0
        for order in self.orders:
            if order.status == "pending":
                order.status = "cancelled"
                cancelled += 1
        return cancelled

    def restore(self, position: Position | None) -> None:
        self.position = position

    def restore_state(
        self, orders: list[Order], seen_signals: Iterable[str] = ()
    ) -> None:
        """Returns the commands and signals that have already been set to the engine.

        Without this, a reset between the signal and the next candle ruled out the
        order pending in silence and the same crossing could be re-armed,
        because ``_seen_signals`` lives in memory."""
        self.orders = list(orders)[-MAX_ORDERS:]
        self._seen_signals = set(seen_signals)
        for order in self.orders:
            if order.signal_key:
                self._seen_signals.add(order.signal_key)
            self._armed_at[order.id] = order.created_ts

    def seen_signal_keys(self) -> list[str]:
        return sorted(self._seen_signals)

    def pending_orders(self) -> list[Order]:
        return [order for order in self.orders if order.status == "pending"]


class _Hit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    price: float
    reason: str
    diagnostics: dict[str, Any] = Field(default_factory=dict)
