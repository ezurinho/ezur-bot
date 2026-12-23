"""Configuration groups, validation and atomic persistence.

Nothing in this module names an instrument or a strategy rule: instruments are
data and strategy parameters are an opaque validated mapping.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable
from datetime import date, time
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .resample import timeframe_minutes

DEFAULT_CONFIG_PATH = Path("data/config.json")
MIN_TICK_SIZE = 1e-12
_MONTH_RE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")
_SYMBOL_RE = re.compile(r"^[A-Z0-9]+(?:_\d{6})?$")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def _parse_hhmm(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


class SessionTemplate(_Model):
    name: str
    timezone: str = "America/New_York"
    open: str = "09:30"
    close: str = "16:00"
    weekdays: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])

    @field_validator("open", "close")
    @classmethod
    def _valid_hhmm(cls, value: str) -> str:
        _parse_hhmm(value)
        return value

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"unknown timezone {value!r}") from error
        return value

    @field_validator("weekdays")
    @classmethod
    def _valid_weekdays(cls, value: list[int]) -> list[int]:
        if not value or any(day < 0 or day > 6 for day in value):
            raise ValueError("weekdays must contain ISO days 0..6")
        if len(value) != len(set(value)):
            raise ValueError("duplicate weekday")
        return value

    @property
    def open_time(self) -> time:
        return _parse_hhmm(self.open)

    @property
    def close_time(self) -> time:
        return _parse_hhmm(self.close)


class InstrumentConfig(_Model):
    symbol: str
    role: Literal["primary", "context"] = "context"
    # Exchange-side identifier; defaults to ``symbol`` when the venue is internal.
    venue_symbol: str | None = None
    enabled: bool = True
    tick_size: float = 0.25
    tick_value: float = 0.5
    lot_size: int = Field(default=1, strict=True)
    min_notional: float | None = None
    contract_size: float | None = None
    point_value: float | None = None
    reference_price: float | None = None
    currency: str = "USD"
    decimals: int = 2
    session_template: str = "RTH"

    @field_validator("tick_size")
    @classmethod
    def _tick_size_range(cls, value: float) -> float:
        if value < MIN_TICK_SIZE:
            raise ValueError(f"tick_size must be at least {MIN_TICK_SIZE}")
        return value

    @field_validator("tick_value", "point_value", "reference_price", "contract_size")
    @classmethod
    def _positive_metadata(cls, value: float | None) -> float | None:
        if value is not None and value <= 0:
            raise ValueError("instrument metadata must be positive")
        return value

    @field_validator("decimals")
    @classmethod
    def _decimals_range(cls, value: int) -> int:
        if not 0 <= value <= 12:
            raise ValueError("decimals must be in [0, 12]")
        return value

    @field_validator("lot_size")
    @classmethod
    def _lot_size_range(cls, value: int) -> int:
        if value < 1:
            raise ValueError("lot_size must be at least 1")
        return value

    @field_validator("min_notional")
    @classmethod
    def _min_notional_range(cls, value: float | None) -> float | None:
        if value is not None and value <= 0:
            raise ValueError("min_notional must be positive")
        return value

    @model_validator(mode="after")
    def _notional_requires_contract_size(self) -> "InstrumentConfig":
        if self.min_notional is not None and self.contract_size is None:
            raise ValueError("min_notional requires an explicit contract_size")
        return self


class InstrumentsConfig(_Model):
    items: list[InstrumentConfig] = Field(
        default_factory=lambda: [InstrumentConfig(symbol="PRIMARY", role="primary")]
    )
    primary: str = "PRIMARY"
    templates: list[SessionTemplate] = Field(
        default_factory=lambda: [SessionTemplate(name="RTH")]
    )

    @model_validator(mode="after")
    def _consistent(self) -> "InstrumentsConfig":
        symbols = [item.symbol for item in self.items]
        if len(symbols) != len(set(symbols)):
            raise ValueError("duplicate instrument symbols")
        if self.primary not in symbols:
            raise ValueError(f"primary {self.primary!r} is not in instruments")
        roles = {item.symbol: item.role for item in self.items}
        if roles[self.primary] != "primary":
            raise ValueError("primary instrument must have role=primary")
        enabled_primary = [i for i in self.items if i.role == "primary" and i.enabled]
        if len(enabled_primary) != 1:
            raise ValueError("exactly one enabled primary instrument is required")
        template_names = [template.name for template in self.templates]
        if len(template_names) != len(set(template_names)):
            raise ValueError("duplicate session template names")
        missing = sorted({item.session_template for item in self.items} - set(template_names))
        if missing:
            raise ValueError(f"unknown session templates: {', '.join(missing)}")
        return self

    def by_symbol(self, symbol: str) -> InstrumentConfig:
        for item in self.items:
            if item.symbol == symbol:
                return item
        raise KeyError(symbol)

    @property
    def enabled(self) -> list[InstrumentConfig]:
        return [item for item in self.items if item.enabled]

    @property
    def symbols(self) -> list[str]:
        return [item.symbol for item in self.items]

    def template_for(self, symbol: str) -> SessionTemplate:
        name = self.by_symbol(symbol).session_template
        for template in self.templates:
            if template.name == name:
                return template
        raise KeyError(f"unknown session template {name!r}")


class StrategyConfig(_Model):
    id: str = "null"
    enabled: bool = True
    version: str = "0.0.0"
    # What the strategy sees. The engine continues to run on each candle of the
    # feed; this only adds the ones that the plugin reads. Change it without going back
    # measuring does not change the system: the parameters are in the sails of this framework.
    timeframe: str = "1m"
    # Timeframe that sees the strategy (signal timeframe). If not specified,
    # use timeframe. It allows you to execute risk/execution in 1m and strategy in 1h/4h/1d.
    timeframe_signal: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)

    @field_validator("timeframe")
    @classmethod
    def _known_timeframe(cls, value: str) -> str:
        timeframe_minutes(value)
        return value

    @field_validator("timeframe_signal")
    @classmethod
    def _known_timeframe_signal(cls, value: str | None) -> str | None:
        if value is not None:
            timeframe_minutes(value)
        return value


class RiskConfig(_Model):
    initial_capital: float = 25000.0
    risk_per_trade_pct: float = 1.0
    # Fixed risk budget per trade in quote currency. When > 0 it replaces the
    # percent-of-equity budget (0 turns it off and keeps the percent sizing).
    fixed_risk_amount: float = 0.0
    max_daily_loss_pct: float = 3.0
    max_daily_profit_pct: float = 0.0
    max_drawdown_pct: float = 0.0
    max_trades_per_day: int = 3
    max_concurrent_positions: int = 1
    max_units_per_trade: int = 5
    # 0 = no cap; An intraday profile limits it so as not to operate huge candles.
    max_stop_ticks: int = 200
    min_stop_ticks: int = 0
    # Maximum round trip toll, in fraction of the risk of the sign (1 R).
    # 0 turns it off. A truly operating profile fixes you at the limit of
    # study (0.25 R); synthetic scenarios with unrealistic costs leave it
    # turned off to continue measuring the infrastructure.
    max_cost_r: float = 0.0
    # Minimum reward-to-risk of the signal target, measured as
    # |target - entry| / |entry - stop|. 0 turns it off. A signal without a
    # target has nothing to measure and passes this gate.
    min_reward_risk: float = 0.0
    trade_window_start: str = "09:00"
    trade_window_end: str = "15:30"
    entry_exclusion_start: str | None = None
    entry_exclusion_end: str | None = None
    close_at_session_end: bool = True
    session_close_time: str = "15:55"
    # Time stop: close a position that has been open for this many bars of the
    # signal timeframe when neither the stop nor the target was hit. 0 = off.
    # A 10 ATR stop on 15m bars can sit open for days and block every new
    # signal with `position_open`; the time stop bounds that hold.
    max_hold_bars: int = 0
    # Break-even stop: once the open profit reaches this many R (multiples of
    # the initial risk), the stop moves to the entry price plus one tick. The
    # trade can no longer close at a loss. 0 turns it off.
    breakeven_at_r: float = 0.0
    # R trailing stop: once the open profit reaches this many R (multiples of
    # the initial risk), the stop trails the best price by `trail_gap_r` R
    # (0 = the trigger itself, so the stop parks at the entry). It only moves
    # in the favourable direction and never past the last close. 0 turns it off.
    trail_after_r: float = 0.0
    trail_gap_r: float = 0.5
    # Exit on opposite signal: while a position is open, a valid signal for the
    # other side closes it at market (reason `opposite`) and the new signal is
    # evaluated as usual. False turns it off.
    exit_on_opposite: bool = False
    # Partial exit: once the open profit reaches this many R, close
    # `partial_exit_fraction` of the open units at market and let the rest run.
    # It fires once per position. 0 turns it off.
    partial_exit_at_r: float = 0.0
    partial_exit_fraction: float = 0.5
    # Pyramiding: on a same-side breakout signal while a position is open and
    # its open profit is at least `pyramid_at_r` R, add `pyramid_add_fraction` of
    # the open units (at the next open) up to `max_pyramid_adds` times. The
    # original stop and R stay the reference. 0 turns it off.
    pyramid_at_r: float = 0.0
    pyramid_add_fraction: float = 0.5
    max_pyramid_adds: int = 1
    # Re-entry after a stop-out: once a position closes at its stop, a close
    # back beyond the failed entry price within `reentry_window_bars` bars of
    # the signal timeframe arms one new entry with the same stop and target.
    # 0 turns it off.
    reentry_after_stop: int = 0
    reentry_window_bars: int = 3
    # Funding filter: skip a long when the last funding rate is above this many
    # bps per 8h (the long pays), and a short when it is below the negative of
    # it. Needs `execution.funding="csv"` with a schedule. 0 turns it off.
    max_funding_bps_8h: float = 0.0
    # Daily loss guard in R: once the sum of today's closed R multiples is at or
    # below -max_daily_loss_r, no new entry is allowed until the next session.
    # It works next to the percent limit, so a wide stop cannot hide the day's
    # loss in a small percentage. 0 turns it off.
    max_daily_loss_r: float = 0.0
    cooldown_minutes: int = 0
    no_trade_after_consecutive_losses: int = 0
    loss_streak_cooldown_min: int = 0
    soft_brakes: bool = False
    soft_brake_floor: float = 0.25
    soft_brake_halt_multiple: float = 2.0
    # Vol targeting sizing (Barroso & Santa-Clara): the risk budget is scaled by
    # target_vol_annual / realized_vol_annual, clamped to [0.25, 2.0]. Needs
    # `sizing="vol_target"` and a target; without them the fixed percent stays.
    sizing: Literal["fixed_fractional", "vol_target", "kelly"] = "fixed_fractional"
    target_vol_annual: float | None = Field(default=None, gt=0, le=3)
    max_gross_leverage: float | None = Field(default=None, gt=0)
    max_mdd_budget: float = 0.0
    # Kelly sizing: the risk budget is equity * kelly_fraction * f*, where f* is
    # the Kelly fraction of the closed book (same formula as the risk sizing
    # lab). Before `kelly_min_trades` closes it uses the fixed percent.
    kelly_fraction: float = Field(default=0.5, ge=0.0, le=1.0, description="Kelly fraction to use (0.5 = half-Kelly)")
    kelly_min_trades: int = Field(default=20, ge=5, le=500, description="Closed trades needed before Kelly sizing")
    # Days of bars used for the realized volatility of the vol target.
    vol_lookback_days: int = Field(default=30, ge=5, le=180, description="Days of bars for the realized volatility")
    # Risk share of a short trade: 0.7 gives shorts 70% of the long risk budget
    # (the 70/30 long-short split of the trend papers). 1.0 = same as long.
    short_risk_factor: float = Field(default=1.0, gt=0, le=2, description="Risk share for short trades")
    # Portfolio heat: the sum of the risk of the open trades plus the new one
    # cannot pass this percent of equity. 0 turns it off (single-symbol default).
    max_open_risk_pct: float = Field(default=0.0, ge=0, le=100, description="Max open risk as percent of equity (0 = off)")
    # Per-symbol funding filter (bps per 8h) for a multi-symbol portfolio. A
    # symbol not in the map uses `max_funding_bps_8h`.
    funding_filter_bps: dict[str, float] = Field(default_factory=dict)

    @field_validator("soft_brake_floor")
    @classmethod
    def _floor_range(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("soft_brake_floor must be in (0, 1]")
        return value

    @field_validator("soft_brake_halt_multiple")
    @classmethod
    def _halt_range(cls, value: float) -> float:
        if value < 1:
            raise ValueError("soft_brake_halt_multiple cannot be less than 1")
        return value

    @field_validator("loss_streak_cooldown_min")
    @classmethod
    def _cooldown_range(cls, value: int) -> int:
        if value < 0 or value > 1440:
            raise ValueError("loss_streak_cooldown_min must be between 0 and 1440")
        return value

    @field_validator("max_hold_bars")
    @classmethod
    def _hold_range(cls, value: int) -> int:
        if value < 0 or value > 10000:
            raise ValueError("max_hold_bars must be between 0 and 10000")
        return value

    @field_validator("breakeven_at_r")
    @classmethod
    def _breakeven_range(cls, value: float) -> float:
        if value < 0 or value > 10:
            raise ValueError("breakeven_at_r must be between 0 and 10")
        return value

    @field_validator("partial_exit_at_r", "pyramid_at_r")
    @classmethod
    def _exit_trigger_range(cls, value: float) -> float:
        if value < 0 or value > 10:
            raise ValueError("partial and pyramid triggers must be between 0 and 10")
        return value

    @field_validator("partial_exit_fraction", "pyramid_add_fraction")
    @classmethod
    def _fraction_range(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("partial and pyramid fractions must be in (0, 1]")
        return value

    @field_validator("reentry_after_stop")
    @classmethod
    def _reentry_range(cls, value: int) -> int:
        if value < 0 or value > 10:
            raise ValueError("reentry_after_stop must be between 0 and 10")
        return value

    @field_validator("reentry_window_bars")
    @classmethod
    def _reentry_window_range(cls, value: int) -> int:
        if value < 1 or value > 1000:
            raise ValueError("reentry_window_bars must be between 1 and 1000")
        return value

    @field_validator("max_pyramid_adds")
    @classmethod
    def _pyramid_adds_range(cls, value: int) -> int:
        if value < 0 or value > 5:
            raise ValueError("max_pyramid_adds must be between 0 and 5")
        return value

    @field_validator("max_drawdown_pct")
    @classmethod
    def _drawdown_range(cls, value: float) -> float:
        if not 0 <= value <= 100:
            raise ValueError("max_drawdown_pct must be in [0, 100]")
        return value

    @field_validator("risk_per_trade_pct")
    @classmethod
    def _pct_range(cls, value: float) -> float:
        if not 0 < value <= 100:
            raise ValueError("risk_per_trade_pct must be in (0, 100]")
        return value

    @field_validator("fixed_risk_amount")
    @classmethod
    def _fixed_risk_range(cls, value: float) -> float:
        if value < 0:
            raise ValueError("fixed_risk_amount cannot be negative")
        return value

    @field_validator(
        "initial_capital",
        "max_daily_loss_pct",
        "max_concurrent_positions",
        "max_units_per_trade",
        "max_stop_ticks",
    )
    @classmethod
    def _positive_limit(cls, value: float | int) -> float | int:
        if value <= 0:
            raise ValueError("risk limits must be positive")
        return value

    @property
    def daily_cap_enabled(self) -> bool:
        """0 turns off the daily cap; engine and UI ask this, not zero."""
        return self.max_trades_per_day > 0

    @field_validator("trail_gap_r")
    @classmethod
    def _trail_gap_range(cls, value: float) -> float:
        if value < 0 or value > 10:
            raise ValueError("trail_gap_r must be between 0 and 10")
        return value

    @field_validator(
        "max_daily_profit_pct",
        "breakeven_at_r",
        "trail_after_r",
        "max_daily_loss_r",
        "cooldown_minutes",
        "no_trade_after_consecutive_losses",
        "min_stop_ticks",
        "max_cost_r",
        "min_reward_risk",
        # 0 turns it off: it is used to measure that I block the daily limit.
        "max_trades_per_day",
    )
    @classmethod
    def _nonnegative_limit(cls, value: float | int) -> float | int:
        if value < 0:
            raise ValueError("risk limits cannot be negative")
        return value

    @field_validator(
        "trade_window_start",
        "trade_window_end",
        "session_close_time",
        "entry_exclusion_start",
        "entry_exclusion_end",
    )
    @classmethod
    def _valid_clock(cls, value: str | None) -> str | None:
        if value is not None:
            _parse_hhmm(value)
        return value

    @field_validator("target_vol_annual")
    @classmethod
    def _vol_range(cls, value: float | None) -> float | None:
        if value is not None and (value <= 0 or value > 3):
            raise ValueError("target_vol_annual must be in (0, 3]")
        return value

    @field_validator("max_gross_leverage")
    @classmethod
    def _leverage_range(cls, value: float | None) -> float | None:
        if value is not None and value <= 0:
            raise ValueError("max_gross_leverage must be positive")
        return value

    @field_validator("max_mdd_budget")
    @classmethod
    def _mdd_budget_range(cls, value: float) -> float:
        if not 0 <= value <= 1:
            raise ValueError("max_mdd_budget must be in [0, 1]")
        return value


class ExecutionConfig(_Model):
    commission_per_unit_side: float = 0.62
    commission_pct_side: float = 0.0
    slippage_ticks: int = 1
    max_slippage_ticks: int = 4
    fill_model: Literal["next_open", "signal_price"] = "next_open"
    simulate_partial_fills: bool = False
    partial_fill_ratio: float = 0.6
    # Cost model fields (from strategy_spec)
    fee_maker_bps: float = 2.0
    fee_taker_bps: float = 5.0
    half_spread_bps: float = 0.07
    # Funding of perpetuals every 8 hours, in bps over the notional. Positive = the
    # long pays. The spot profile leaves it at 0; Without a rate, a charge is not invented.
    funding_rate_bps_8h: float = 0.0
    # Impact by size: extra ticks per 100 units, capped at
    # `max_slippage_ticks`. With no measured depth it stays at 0.
    slippage_ticks_per_100_units: float = 0.0
    assumed_fill: Literal["taker", "maker", "mixed"] = "taker"
    impact_model: Literal["none", "sqrt_law", "ofi"] = "none"
    funding: Literal["real_timestamps", "none", "csv"] = "none"
    # CSV of real funding payments (Binance Vision or OKX format) used when
    # `funding` is "csv". Relative paths resolve from the app folder.
    funding_csv: str | None = None
    funding_instrument: str | None = None
    # Per-symbol funding files for a multi-symbol portfolio: symbol -> CSV path.
    # A symbol not in the map uses `funding_csv`.
    funding_files: dict[str, str] = Field(default_factory=dict)
    cooldown_bars: int = 0
    stop_floor_frac: float = 0.0

    @field_validator("commission_per_unit_side")
    @classmethod
    def _nonnegative_fee(cls, value: float) -> float:
        if value < 0:
            raise ValueError("commission cannot be negative")
        return value

    @field_validator("slippage_ticks", "max_slippage_ticks", "cooldown_bars")
    @classmethod
    def _nonnegative_slippage(cls, value: int) -> int:
        if value < 0:
            raise ValueError("slippage/cooldown cannot be negative")
        return value

    @field_validator("partial_fill_ratio")
    @classmethod
    def _fill_ratio(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("partial_fill_ratio must be in (0, 1]")
        return value

    @field_validator("stop_floor_frac")
    @classmethod
    def _stop_floor_range(cls, value: float) -> float:
        if not 0 <= value <= 0.2:
            raise ValueError("stop_floor_frac must be in [0, 0.2]")
        return value

    @field_validator(
        "fee_maker_bps", "fee_taker_bps", "half_spread_bps",
        "slippage_ticks_per_100_units",
    )
    @classmethod
    def _nonnegative_cost(cls, value: float) -> float:
        if value < 0:
            raise ValueError("cost cannot be negative")
        return value

    @model_validator(mode="after")
    def _partial_fills_are_not_silently_ignored(self) -> "ExecutionConfig":
        if self.simulate_partial_fills:
            raise ValueError("partial fills are not implemented yet")
        return self

    @model_validator(mode="after")
    def _inert_options_are_not_silently_ignored(self) -> "ExecutionConfig":
        # `funding` and `slippage_ticks_per_100_units` already change the fills; he
        # The only neutral that remains not implemented is the stop floor.
        if self.stop_floor_frac != 0.0:
            raise ValueError("stop_floor_frac is not implemented: only 0 is supported")
        return self


class DataConfig(_Model):
    """Historical dataset contract; it does not change the live feed or the engine.

    ``symbol`` is the exact name of the vendor. The bot's CSV uses the symbol
    normalized (``BTC-USDT``), so the engine does not learn names of
    exchange. ``provider=simulated`` is still the full path for
    defect; ``vision`` only enables the data constructor."""

    provider: Literal["simulated", "vision"] = "simulated"
    market: Literal["spot", "um", "quarterly"] = "spot"
    symbol: str = "BTCUSDT"
    interval: Literal["1m"] = "1m"
    history_start: str = "2020-01"
    # Optional: Without it, the builder uses the last closed month.
    history_end: str | None = None
    manifest: str = "data/vision/manifest.json"

    @field_validator("symbol")
    @classmethod
    def _valid_symbol(cls, value: str) -> str:
        if not _SYMBOL_RE.fullmatch(value):
            raise ValueError("symbol must be an uppercase Binance symbol")
        return value

    @field_validator("history_start", "history_end")
    @classmethod
    def _valid_month(cls, value: str | None) -> str | None:
        if value is not None and not _MONTH_RE.fullmatch(value):
            raise ValueError("expected a month in YYYY-MM")
        return value

    @field_validator("manifest")
    @classmethod
    def _manifest_is_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("manifest cannot be empty")
        return value

    @model_validator(mode="after")
    def _market_matches_symbol(self) -> "DataConfig":
        contract = "_" in self.symbol
        if self.market == "quarterly" and not contract:
            raise ValueError("market=quarterly needs a BTCUSDT_YYMMDD contract")
        if self.market != "quarterly" and contract:
            raise ValueError("a dated contract needs market=quarterly")
        if self.history_end is not None and self.history_end < self.history_start:
            raise ValueError("history_end cannot be earlier than history_start")
        return self

    @property
    def normalized_symbol(self) -> str:
        """``BTCUSDT`` y ``BTCUSDT_240329`` → ``BTC-USDT``."""
        underlying = self.symbol.split("_", 1)[0]
        for quote in ("USDT", "USDC", "BUSD"):
            if underlying.endswith(quote):
                return f"{underlying[:-len(quote)]}-{quote}"
        return underlying


class FeedConfig(_Model):
    provider: Literal["simulated", "csv", "live", "okx", "public"] = "simulated"
    csv_path: str = "data/bars.csv"
    replay_speed: float = 2.5
    loop_sessions: bool = False
    start_date: str | None = None
    latency_ms: int = 0
    poll_interval_s: float = 5.0
    backfill_bars: int = 240


class LiveConfig(_Model):
    broker: str = "none"
    environment: str = "demo"
    account_ref: str | None = None
    data_feed: str | None = None
    live_enabled: bool = False
    live_confirmation: str | None = None
    adapter_implemented: bool = False
    # Safety limits of the real OKX adapter. Dry run is the default: the order
    # is written to the audit log and never sent until dry_run is turned off.
    dry_run: bool = True
    max_order_notional_usd: float = 100.0
    max_position_notional_usd: float = 250.0
    max_daily_loss_usd: float = 50.0
    max_orders_per_day: int = 10
    allowed_symbols: list[str] = Field(default_factory=list)
    kill_switch_file: str = "data/LIVE_KILL"
    leverage: int = Field(default=1, ge=1, le=10)
    margin_mode: Literal["cross", "isolated"] = "isolated"
    attach_tp_sl: bool = True
    api_key_env: str = "OKX_API_KEY"
    secret_key_env: str = "OKX_SECRET_KEY"
    passphrase_env: str = "OKX_PASSPHRASE"
    base_url: str = "https://www.okx.com"
    timeout_s: float = 10.0
    audit_path: str = "data/live_orders.jsonl"

    def can_start(self) -> bool:
        return bool(
            self.adapter_implemented
            and self.live_enabled
            and self.live_confirmation
            and self.broker != "none"
        )


class AlertsConfig(_Model):
    """Out-of-band notifications. Off by default: no channel, no traffic.

    With alerts enabled, the local JSONL file is always written. ``channel``
    only controls the optional webhook: ``auto`` and ``webhook`` add it when a
    URL exists; ``file`` suppresses it. A forced webhook without URL still
    leaves the durable local file working.

    ``deadman_url`` is a liveness ping, not an event destination. It is
    independent of ``enabled`` and ``channel``: a dead-man service can watch
    the watchdog even when local alerts are off. Empty means disabled.
    """

    enabled: bool = False
    channel: Literal["auto", "webhook", "file"] = "auto"
    webhook_url: str | None = None
    # Chat channels: Telegram Bot API (token + chat id) and a Discord webhook.
    # The environment variables EZUR_TELEGRAM_BOT_TOKEN, EZUR_TELEGRAM_CHAT_ID
    # and EZUR_DISCORD_WEBHOOK_URL override these and enable alerts on their own.
    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    discord_webhook_url: str | None = None
    # Dead-man heartbeat that sends the watchdog to an external endpoint. The URL
    # holds a token: it is not published in the snapshot.
    deadman_url: str | None = None
    deadman_interval_s: float = 60.0
    # Local logging: Durable JSONL and, on Windows, a floating prompt. Does not use
    # no external services or credentials.
    file_path: str = "data/alerts.jsonl"
    desktop_toast: bool = True
    min_level: Literal["warn", "error"] = "warn"
    # They are sent with force=True: they are the operational notice the user asked for,
    # not the technical detail that min_level filters.
    position_events: bool = True
    daily_summary: bool = True
    weekly_summary: bool = True
    # One alert when the paper forward test passes (40 closed trades with a
    # profit factor above 1.335) and one when it finishes below target.
    paper_goal: bool = True
    timeout_s: float = 5.0
    max_retries: int = 3
    dedupe_window_s: float = 60.0

    @field_validator("file_path")
    @classmethod
    def _file_path_is_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("file_path cannot be empty")
        return value

    @field_validator("deadman_url")
    @classmethod
    def _deadman_url_is_http(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            raise ValueError("deadman_url must be an http(s) URL with host")
        return value

    @field_validator("deadman_interval_s")
    @classmethod
    def _deadman_interval_range(cls, value: float) -> float:
        if not 5 <= value <= 86_400:
            raise ValueError("deadman_interval_s must be between 5 and 86400 s")
        return value


class UIConfig(_Model):
    panels: list[str] = Field(
        default_factory=lambda: ["strategy_state", "quotes", "position"]
    )
    theme: Literal["dark", "light"] = "dark"
    locale: str = "es"


class PromotionConfig(_Model):
    """The study promotion door, applied before starting.

    Off by default: activating it is a profile decision, not the code.
    With `mode="block"` a configuration without promotion does not start; with
    `mode="reduce"` starts with the risk per trade multiplied by
    `size_factor`, to continue measuring without bleeding at full size."""

    required: bool = False
    mode: Literal["block", "reduce"] = "block"
    size_factor: float = 0.25
    evidence: str | None = None
    stress_evidence: str | None = None
    cycle: str | None = None
    # The promotion is not satisfied with a JSON that says "passed": it requires a
    # CONSUMED holdout ledger attestation. It can be turned off alone
    # explicit research, never to operate.
    require_holdout: bool = True
    holdout_evidence: str | None = None

    @field_validator("size_factor")
    @classmethod
    def _factor_range(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("size_factor must be in (0, 1]")
        return value


class CalendarConfig(_Model):
    """Holidays and early profile closings: data, never code.

    The engine only looks at them if the profile declares them; a profile without a calendar
    It behaves exactly as before."""

    holidays: list[date] = Field(default_factory=list)
    early_closes: dict[date, time] = Field(default_factory=dict)


class PortfolioConfig(_Model):
    """Multi-symbol portfolio: one shared account, one strategy per coin.

    ``symbols`` is the coin list the engine trades (the walk-forward list).
    ``max_concurrent`` caps the open trades and ``max_open_risk_pct`` caps the
    total open risk (portfolio heat). ``risk_pct``, ``short_weight`` and
    ``vol_target`` override the single-symbol risk settings when set.
    """

    enabled: bool = False
    symbols: list[str] = Field(default_factory=list)
    core_symbols: list[str] = Field(default_factory=list)
    max_concurrent: int = Field(default=5, ge=1, le=50)
    max_open_risk_pct: float = Field(default=6.0, ge=0, le=100)
    risk_pct: float | None = Field(default=None, gt=0, le=10)
    short_weight: float = Field(default=1.0, gt=0, le=2)
    vol_target: float | None = Field(default=None, gt=0, le=3)
    max_correlation: float = Field(default=0.0, ge=0, le=1)
    selection: Literal["fixed", "walk_forward"] = "fixed"
    rebalance: Literal["yearly", "quarterly"] = "yearly"
    min_trades: int = Field(default=50, ge=1, le=1000)
    min_pf: float = Field(default=1.3, ge=0, le=10)
    max_dd_pct: float = Field(default=25.0, ge=0, le=100)


class Settings(_Model):
    version: Literal[1] = 1
    instruments: InstrumentsConfig = Field(default_factory=InstrumentsConfig)
    strategy: StrategyConfig = Field(default_factory=StrategyConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    portfolio: PortfolioConfig = Field(default_factory=PortfolioConfig)
    promotion: PromotionConfig = Field(default_factory=PromotionConfig)
    execution: ExecutionConfig = Field(default_factory=ExecutionConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    feed: FeedConfig = Field(default_factory=FeedConfig)
    live: LiveConfig = Field(default_factory=LiveConfig)
    alerts: AlertsConfig = Field(default_factory=AlertsConfig)
    calendar: CalendarConfig = Field(default_factory=CalendarConfig)
    ui: UIConfig = Field(default_factory=UIConfig)
    # The engine runs by itself on boot. A terminal that needs a human to press
    # "start" every morning is a toy; this is the default and the UI says so.
    auto_start: bool = True


def load_settings(
    path: str | Path | None = None,
    *,
    on_error: Callable[[str], None] | None = None,
) -> Settings:
    """Load settings, archiving a corrupt file and falling back to a stopped profile.

    The support keeps the interface standing, but it is a different profile: whoever
    call can be passed ``on_error`` to record instead of the
    boot appears normal. Without valid configuration the engine will not start by itself."""
    target = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    if not target.exists():
        # First boot without profile: UI can work, but engine doesn't
        # It starts with limits that no one has confirmed.
        return Settings(auto_start=False)
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        execution = raw.get("execution") if isinstance(raw, dict) else None
        if isinstance(execution, dict) and execution.get("fill_model") == "intrabar":
            # Historical alias: had the same behavior as next_open.
            execution["fill_model"] = "next_open"
        return Settings.model_validate(raw)
    except (json.JSONDecodeError, ValueError) as error:
        shutil.copy2(target, target.with_suffix(target.suffix + ".broken"))
        if on_error is not None:
            on_error(f"invalid config in{target}: {error}")
        return Settings(auto_start=False)


def save_settings(settings: Settings, path: str | Path | None = None) -> None:
    """Write settings atomically: temp file in the same directory, then replace."""
    target = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    tmp.write_text(
        json.dumps(settings.model_dump(mode="json"), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    os.replace(tmp, target)


def apply_settings(settings: Settings, patch: dict[str, Any]) -> Settings:
    """Apply a partial, validated patch without mutating the input."""
    merged = settings.model_dump(mode="python")
    for key, value in patch.items():
        if key not in Settings.model_fields:
            raise ValueError(f"unknown settings group {key!r}")
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    return Settings.model_validate(merged)
