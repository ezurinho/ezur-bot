"""Domain models.

No instrument name and no strategy concept lives here. Every symbol is a string
key supplied by configuration.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Side = Literal["long", "short"]
EngineStatus = Literal["stopped", "running", "paused", "error"]
RunMode = Literal["backtest", "dry_run", "paper", "live"]

# A net result below this is flat: 1.1 - 1.0 - 0.1 leaves 9.7e-18 in binary
# floating point, and that residue is not a win, a loss or a broken streak.
FLAT_EPSILON = 1e-9


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bar(_Model):
    t: datetime
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0

    @model_validator(mode="after")
    def _prices(self) -> "Bar":
        # The OKX parser checks this, but the CSV paths built a Bar straight
        # from the text: a `nan` or an inverted range went into the indicators
        # and poisoned every later signal.
        if not all(math.isfinite(value) for value in (self.o, self.h, self.l, self.c, self.v)):
            raise ValueError("bar values must be finite")
        if min(self.o, self.h, self.l, self.c) <= 0 or self.v < 0:
            raise ValueError("prices must be positive and volume cannot be negative")
        if self.h < self.l:
            raise ValueError("high cannot be below low")
        return self


class Quote(_Model):
    """Bid/ask an instrument in an instant.

    The engine uses the measured spread to charge the execution cost; without this
    quote (replay, CSV, simulator) drops to the configured `half_spread_bps`."""

    bid: float
    ask: float
    last: float | None = None
    ts: datetime | None = None

    @model_validator(mode="after")
    def _ordered(self) -> "Quote":
        # NaN compares false with every limit, so a bare `bid <= 0` lets it
        # through and the mid price poisons the execution cost.
        for name in ("bid", "ask"):
            if not math.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite")
        if self.last is not None and not math.isfinite(self.last):
            raise ValueError("last must be finite")
        if self.bid <= 0 or self.ask <= 0:
            raise ValueError("bid/ask must be positive")
        if self.ask < self.bid:
            raise ValueError("ask cannot be less than bid")
        return self

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread_bps(self) -> float:
        mid = self.mid
        return (self.ask - self.bid) / mid * 1e4 if mid > 0 else 0.0


class Tick(_Model):
    ts: datetime
    bars: dict[str, Bar]
    quotes: dict[str, Quote] = Field(default_factory=dict)
    # A historical backfill is not a living candle: readiness awaits the first
    # delivery of the survey, not the story that only feeds the indicators.
    live: bool = True


class SessionInfo(_Model):
    id: str
    label: str = "session"
    is_open: bool = False
    open_ts: datetime | None = None
    close_ts: datetime | None = None
    phase: Literal["pre", "open", "close", "closed"] = "closed"


class Order(_Model):
    id: str
    symbol: str
    side: Side
    units: int
    kind: Literal["market", "limit"] = "market"
    price: float
    status: Literal["pending", "filled", "cancelled", "rejected"] = "pending"
    created_ts: datetime
    stop_price: float | None = None
    target_price: float | None = None
    signal_key: str = ""
    # Budget captured by approving the signal; execution reapplies it to the actual fill.
    risk_budget: float = 0.0
    # "entry" opens a new position; "pyramid" adds units to the open one.
    purpose: Literal["entry", "pyramid"] = "entry"


class Position(_Model):
    symbol: str
    side: Side
    units: int
    entry_price: float
    stop_price: float
    # Stop with which it opened: R is measured against it, not against trailing.
    initial_stop_price: float | None = None
    target_price: float | None = None
    opened_ts: datetime
    entry_fees: float = 0.0
    entry_slippage: float = 0.0
    signal_key: str = ""
    # Units at the first fill; scale-outs and pyramid adds change `units`.
    initial_units: int | None = None
    # True once the scale-out level has been taken; it fires once per position.
    partial_taken: bool = False
    # Number of pyramid adds already filled into this position.
    pyramid_adds: int = 0


class TradeRecord(_Model):
    id: str | None = None
    symbol: str
    side: Side
    units: int
    entry_price: float
    exit_price: float
    stop_price: float | None = None
    target_price: float | None = None
    opened_ts: datetime
    closed_ts: datetime
    pnl_gross: float = 0.0
    fees: float = 0.0
    # Positive = funding collected; negative = funding paid. The net must
    # cumplir pnl_gross - fees + funding.
    funding: float = 0.0
    pnl_net: float = 0.0
    r_multiple: float = 0.0
    exit_reason: str = ""
    mode: RunMode = "paper"
    signal_key: str = ""
    diagnostics: dict[str, Any] = Field(default_factory=dict)


class DayStats(_Model):
    trades: int = 0
    wins: int = 0
    losses: int = 0
    pnl: float = 0.0
    consecutive_losses: int = 0
    # Sum of the R multiples closed today: the daily loss guard in R reads it.
    r_sum: float = 0.0


class PortfolioState(_Model):
    equity: float = 0.0
    peak_equity: float = 0.0
    open_risk: float = 0.0
    # P&L of the open position, net of commissions on both sides.
    unrealized: float = 0.0
    daily_pnl: float = 0.0
    daily_r: float = 0.0
    daily_trades: int = 0
    consecutive_losses: int = 0
    last_exit_ts: datetime | None = None
    emergency: bool = False
    has_open_position: bool = False
    has_pending_order: bool = False
    last_price: float | None = None
    # Open trades of the whole portfolio (multi-symbol engine).
    open_positions: int = 0
    # Another open trade in the same direction moves with this coin.
    correlation_block: bool = False


class RiskDecision(_Model):
    approved: bool
    code: str = ""
    message: str = ""
    units: int = 0
    risk_per_unit: float = 0.0
    # Maximum stop loss, in quote currency, captured upon approval.
    risk_budget: float = 0.0
    # 1.0 = full size; Below, the brake is operating at half speed.
    size_factor: float = 1.0
    # Token of the door that rejected: name, limit and current value, for
    # explain the rejection without rereading the configuration separately.
    gate: str = ""
    limit: str = ""
    current: str = ""


class EngineState(_Model):
    status: EngineStatus = "stopped"
    mode: RunMode = "paper"
    session: SessionInfo | None = None
    provider: str = ""
    quality: Literal["ok", "degraded", "stale", "unknown"] = "unknown"
    last_bar_ts: datetime | None = None
    staleness_ms: int = 0
    bars_available: int = 0
    position: Position | None = None
    orders: list[Order] = Field(default_factory=list)
    day_stats: DayStats = Field(default_factory=DayStats)
    open_positions: int = 0
    equity: float = 0.0
    open_risk: float = 0.0
    unrealized: float = 0.0
    emergency: bool = False
    block_reason: str | None = None
    # Readable line for block_reason: the rule and the figures that tripped it.
    block_detail: str | None = None
    block_count: int = 0
