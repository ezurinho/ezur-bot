"""Risk manager.

The single authority that can authorise a signal. Checks run in a fixed order
and every rejection carries a machine-readable code, so the UI and the tests
agree about why nothing was traded.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

from .config import InstrumentConfig, RiskConfig
from .models import PortfolioState, RiskDecision
from .strategy.base import Signal
from .timeutil import in_window, to_zone

# The vol target never scales the risk budget below a quarter or above double:
# a quiet market should not turn into a ten times bet, and a loud one should
# not stop trading.
VOL_SCALE_MIN = 0.25
VOL_SCALE_MAX = 2.0


def kelly_pct(r_values: list[float]) -> float | None:
    """Kelly fraction of a closed book, as a percent of equity per trade.

    Same formula as the risk sizing lab: ``f* = max(0, p - (1 - p) / b)`` with
    ``p`` the win rate and ``b`` the average win R over the average loss R.
    Flat closes count in the sample and in neither side. No wins means no
    edge (0); no losses means the fraction is not finite (None).
    """
    measured = [float(value) for value in r_values if math.isfinite(float(value))]
    if not measured:
        return None
    wins = [value for value in measured if value > 0]
    losses = [value for value in measured if value < 0]
    if not wins:
        return 0.0
    if not losses:
        return None
    avg_win = sum(wins) / len(wins)
    avg_loss = sum(abs(value) for value in losses) / len(losses)
    if avg_loss <= 0:
        return None
    payoff = avg_win / avg_loss
    win_rate = len(wins) / len(measured)
    loss_rate = len(losses) / len(measured)
    edge = win_rate * payoff - loss_rate
    return max(0.0, edge / payoff) * 100.0


def _aware(value: datetime) -> datetime:
    """A date without a zone is interpreted in UTC.

    Subtracting a naive date from another with zone throws TypeError and kills the engine
    on the road to cooldown; The rest of the risk is already normalized like this."""
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


class RiskManager:
    def __init__(self, config: RiskConfig) -> None:
        self.config = config

    def evaluate(
        self,
        signal: Signal,
        portfolio: PortfolioState,
        instrument: InstrumentConfig,
        *,
        clock: datetime | None = None,
        timezone_name: str | None = None,
        fee_per_unit: float = 0.0,
        realized_vol_annual: float | None = None,
        closed_r: list[float] | None = None,
    ) -> RiskDecision:
        cfg = self.config

        def reject(
            code: str,
            message: str,
            *,
            gate: str = "",
            limit: object | None = None,
            current: object | None = None,
        ) -> RiskDecision:
            # The token travels with the rejection: the panel does not rebuild the limit
            # nor the current value by reading the settings on your own.
            return RiskDecision(
                approved=False,
                code=code,
                message=message,
                gate=gate or code,
                limit="" if limit is None else str(limit),
                current="" if current is None else str(current),
            )

        if portfolio.emergency:
            return reject("emergency_active", "the emergency stop is on")
        if portfolio.has_pending_order:
            return reject("order_pending", "there is already a pending order")
        if portfolio.has_open_position:
            return reject("position_open", "there is already an open position")
        if (
            cfg.max_concurrent_positions >= 1
            and portfolio.open_positions >= cfg.max_concurrent_positions
        ):
            return reject(
                "max_concurrent",
                f"the portfolio already has {portfolio.open_positions} open trades"
                f" (max {cfg.max_concurrent_positions})",
                gate="open trades",
                limit=cfg.max_concurrent_positions,
                current=portfolio.open_positions,
            )
        if portfolio.correlation_block:
            return reject(
                "correlation",
                "another open trade in the same direction moves with this coin",
                gate="correlation",
            )
        if (
            cfg.daily_cap_enabled
            and portfolio.daily_trades >= cfg.max_trades_per_day
        ):
            return reject(
                "max_trades_reached",
                "daily trading limit",
                gate="daily trades",
                limit=cfg.max_trades_per_day,
                current=portfolio.daily_trades,
            )
        # Multiplier that soft brakes accumulate. With `soft_brakes`
        # off remains at 1 and everything behaves as before: rejection.
        factor = 1.0
        brakes: list[str] = []
        if cfg.no_trade_after_consecutive_losses and (
            portfolio.consecutive_losses >= cfg.no_trade_after_consecutive_losses
        ) and not _cooldown_elapsed(cfg, portfolio, clock):
            # A declared pause is a pause: with configured minutes it is
            # wait even though the soft brakes are active. Before this branch was
            # unreachable with `soft_brakes` and the profile announced 240 minutes
            # that never happened; the streak only trimmed the size.
            if cfg.loss_streak_cooldown_min:
                return reject(
                    "consecutive_losses",
                    f"losing streak: {cfg.loss_streak_cooldown_min} min since last departure",
                    gate="loss streak",
                    limit=cfg.no_trade_after_consecutive_losses,
                    current=portfolio.consecutive_losses,
                )
            if cfg.soft_brakes:
                factor *= max(cfg.soft_brake_floor, 0.5)
                brakes.append(f"loss streak {portfolio.consecutive_losses}")
            else:
                return reject(
                    "consecutive_losses",
                    "losing streak reached",
                    gate="loss streak",
                    limit=cfg.no_trade_after_consecutive_losses,
                    current=portfolio.consecutive_losses,
                )
        if cfg.max_drawdown_pct and portfolio.peak_equity > 0:
            # Peak-to-trough on realised equity, not on the sum of trade ratios:
            # a ratios-based guard is not a drawdown guard (freqtrade learned it).
            drawdown = (portfolio.peak_equity - portfolio.equity) / portfolio.peak_equity
            drawdown_pct = drawdown * 100
            if cfg.soft_brakes:
                if drawdown_pct >= cfg.max_drawdown_pct * cfg.soft_brake_halt_multiple:
                    return reject(
                        "max_drawdown_reached",
                        f"drawdown {drawdown_pct:.2f}% exceeds the brake hard stop",
                        gate="drawdown",
                        limit=f"{cfg.max_drawdown_pct:g}%",
                        current=f"{drawdown_pct:.2f}%",
                    )
                step = _drawdown_size(drawdown_pct, cfg.max_drawdown_pct, cfg.soft_brake_floor)
                if step < 1.0:
                    factor *= step
                    brakes.append(f"drawdown {drawdown_pct:.2f}%")
            elif drawdown_pct >= cfg.max_drawdown_pct:
                return reject(
                    "max_drawdown_reached",
                    f"drawdown {drawdown_pct:.2f}% from peak",
                    gate="drawdown",
                    limit=f"{cfg.max_drawdown_pct:g}%",
                    current=f"{drawdown_pct:.2f}%",
                )

        entry = portfolio.last_price if portfolio.last_price is not None else None
        if entry is None:
            return reject("no_price", "no reference price")

        stop_distance = abs(entry - signal.stop_price)
        if stop_distance <= 0:
            return reject("invalid_stop", "the stop cannot be at the entry price")

        # The stop has to be on the losing side and the target on the losing side.
        # win. A plugin with the sign changed opens an operation that "skips the
        # stop" on the first candle and it is noted as if it were a loss of
        # market: the ledger lies without anything failing.
        is_long = signal.side == "long"
        if (is_long and signal.stop_price > entry) or (
            not is_long and signal.stop_price < entry
        ):
            return reject(
                "invalid_stop_side",
                "the stop of a %s must sit %s the entry"
                % (signal.side, "below" if is_long else "above"),
            )
        if signal.target_price is not None and (
            (is_long and signal.target_price <= entry)
            or (not is_long and signal.target_price >= entry)
        ):
            return reject(
                "invalid_target_side",
                "the target of a %s must sit %s the entry"
                % (signal.side, "above" if is_long else "below"),
            )
        if cfg.min_reward_risk and signal.target_price is not None:
            reward = abs(signal.target_price - entry)
            reward_risk = reward / stop_distance
            if reward_risk < cfg.min_reward_risk:
                return reject(
                    "reward_too_small",
                    f"the target pays {reward_risk:.2f} R and the minimum"
                    f"is {cfg.min_reward_risk:g} R",
                    gate="reward to risk",
                    limit=f"{cfg.min_reward_risk:g} R",
                    current=f"{reward_risk:.2f} R",
                )

        stop_ticks = stop_distance / instrument.tick_size
        # 0 is no stop, same as in min_stop_ticks: if not, raise the limit
        # with --max-stop-ticks 0 it rejected all signals.
        if cfg.max_stop_ticks and stop_ticks > cfg.max_stop_ticks:
            return reject(
                "stop_too_wide",
                f"stop of {stop_ticks:.0f} ticks exceeds the maximum",
                gate="stop width",
                limit=f"{cfg.max_stop_ticks} ticks",
                current=f"{stop_ticks:.0f} ticks",
            )
        if cfg.min_stop_ticks and stop_ticks < cfg.min_stop_ticks:
            return reject(
                "stop_too_tight",
                f"stop of {stop_ticks:.0f} ticks below minimum",
                gate="stop width",
                limit=f"{cfg.min_stop_ticks} ticks",
                current=f"{stop_ticks:.0f} ticks",
            )

        risk_per_unit = stop_distance / instrument.tick_size * instrument.tick_value
        # Cost is also risk: an operation that pays 0.3 R in commission
        # he needs to hit three more out of ten just to tie. The toll is
        # It measures against the loss at the stop, which is the 1 R of the signal.
        if cfg.max_cost_r and fee_per_unit > 0 and risk_per_unit > 0:
            cost_r = fee_per_unit / risk_per_unit
            if cost_r > cfg.max_cost_r:
                return reject(
                    "cost_above_budget",
                    f"the round-trip cost is {cost_r:.3f} R and the maximum"
                    f"is {cfg.max_cost_r:g} R: the stop is too narrow",
                    gate="round-trip cost",
                    limit=f"{cfg.max_cost_r:g} R",
                    current=f"{cost_r:.3f} R",
                )

        if clock is not None and timezone_name is not None:
            window_code = self._outside_window(clock, timezone_name)
            if window_code:
                return reject(window_code[0], window_code[1])

        daily_loss_limit = -abs(cfg.initial_capital * cfg.max_daily_loss_pct / 100)
        if cfg.soft_brakes and daily_loss_limit and portfolio.daily_pnl <= daily_loss_limit * 0.8:
            # Before the wall, half a machine: the day is still alive and the limit is hard
            # sigue siendo duro.
            factor *= 0.5
            brakes.append("daily loss at 80%")
        if portfolio.daily_pnl <= daily_loss_limit:
            return reject(
                "daily_loss_limit",
                "daily loss limit reached",
                gate="daily loss",
                limit=f"{daily_loss_limit:.2f}",
                current=f"{portfolio.daily_pnl:.2f}",
            )

        if cfg.max_daily_loss_r and portfolio.daily_r <= -abs(cfg.max_daily_loss_r):
            return reject(
                "daily_loss_r",
                "daily loss guard reached in R",
                gate="daily loss R",
                limit=f"-{abs(cfg.max_daily_loss_r):g} R",
                current=f"{portfolio.daily_r:.2f} R",
            )

        if cfg.max_daily_profit_pct:
            profit_limit = cfg.initial_capital * cfg.max_daily_profit_pct / 100
            if portfolio.daily_pnl >= profit_limit:
                return reject(
                    "daily_profit_limit",
                    "daily profit limit reached",
                    gate="daily profit",
                    limit=f"{profit_limit:.2f}",
                    current=f"{portfolio.daily_pnl:.2f}",
                )

        if cfg.cooldown_minutes and portfolio.last_exit_ts is not None and clock is not None:
            elapsed = (
                _aware(clock) - _aware(portfolio.last_exit_ts)
            ).total_seconds() / 60
            if 0 <= elapsed < cfg.cooldown_minutes:
                return reject(
                    "cooldown_active",
                    "cooldown after last start",
                    gate="cooldown",
                    limit=f"{cfg.cooldown_minutes} min",
                    current=f"{elapsed:.1f} min",
                )

        budget, sizing_note = self._risk_budget(
            portfolio, signal.side, realized_vol_annual, closed_r
        )
        if budget <= 0:
            return reject(
                "kelly_no_edge",
                "Kelly sizing: the closed book has no edge, so the size is zero",
                gate="sizing",
                limit="0",
                current="0",
            )
        if cfg.max_open_risk_pct and portfolio.equity > 0:
            heat = portfolio.open_risk + budget
            heat_limit = portfolio.equity * cfg.max_open_risk_pct / 100.0
            if heat > heat_limit:
                return reject(
                    "open_risk_limit",
                    f"open risk {heat:.2f} would pass the {cfg.max_open_risk_pct:g}%"
                    f" portfolio heat limit ({heat_limit:.2f})",
                    gate="open risk",
                    limit=f"{heat_limit:.2f}",
                    current=f"{heat:.2f}",
                )
        units = int(budget // risk_per_unit) if risk_per_unit > 0 else 0
        units = min(units, cfg.max_units_per_trade)
        base_units = units
        if cfg.max_gross_leverage and instrument.contract_size:
            cap = int(
                portfolio.equity
                * cfg.max_gross_leverage
                / (entry * instrument.contract_size)
            )
            if cap < units:
                units = max(0, cap)
                brakes.append(f"gross leverage {cfg.max_gross_leverage:g}x")
        if factor < 1.0:
            units = int(units * factor)
        lot = instrument.lot_size
        if lot < 1:
            raise ValueError("lot_size must be at least 1")
        units = (units // lot) * lot
        realized_factor = units / base_units if base_units > 0 else 0.0
        if units < 1:
            return reject(
                "size_below_minimum",
                "the size is below one lot"
                + (f" with the brake at {factor:.0%}" if factor < 1.0 else ""),
                gate="minimum size",
                limit=f"{lot} units",
                current=f"{units} units",
            )
        if instrument.min_notional is not None:
            if instrument.contract_size is None:
                raise ValueError("min_notional requires contract_size")
            notional = entry * instrument.contract_size * units
            if notional < instrument.min_notional:
                return reject(
                    "below_min_notional",
                    f"notional {notional:.2f} is below the minimum {instrument.min_notional:.2f}",
                )

        details = list(brakes)
        if sizing_note:
            details.append(sizing_note)
        if units < int(base_units * factor):
            details.append("lot rounding")
        return RiskDecision(
            approved=True,
            code="approved",
            message=(
                f"size at {realized_factor:.0%} ({', '.join(details)})"
                if details and (realized_factor < 1.0 or sizing_note)
                else ""
            ),
            units=units,
            risk_per_unit=risk_per_unit,
            risk_budget=budget,
            size_factor=round(realized_factor, 4),
        )

    def _risk_budget(
        self,
        portfolio: PortfolioState,
        side: str,
        realized_vol_annual: float | None,
        closed_r: list[float] | None,
    ) -> tuple[float, str]:
        """Risk budget of one trade and a short note on how it was sized."""
        cfg = self.config
        equity = portfolio.equity
        note = ""
        if cfg.fixed_risk_amount > 0:
            budget = cfg.fixed_risk_amount
        elif (
            cfg.sizing == "vol_target"
            and cfg.target_vol_annual
            and realized_vol_annual is not None
            and math.isfinite(realized_vol_annual)
            and realized_vol_annual > 0
        ):
            scale = max(
                VOL_SCALE_MIN,
                min(VOL_SCALE_MAX, cfg.target_vol_annual / realized_vol_annual),
            )
            budget = equity * cfg.risk_per_trade_pct / 100 * scale
            note = f"vol target {scale:.2f}x"
        elif cfg.sizing == "kelly" and closed_r and len(closed_r) >= cfg.kelly_min_trades:
            pct = kelly_pct(closed_r)
            if pct is None:
                budget = equity * cfg.risk_per_trade_pct / 100
            else:
                budget = equity * cfg.kelly_fraction * pct / 100
                note = f"kelly {cfg.kelly_fraction:g}x {pct:.1f}%"
        else:
            budget = equity * cfg.risk_per_trade_pct / 100
        if side == "short" and cfg.short_risk_factor != 1.0:
            budget *= cfg.short_risk_factor
            note = (note + " " if note else "") + f"short {cfg.short_risk_factor:g}x"
        return budget, note

    def _outside_window(self, clock: datetime, timezone_name: str) -> tuple[str, str] | None:
        cfg = self.config
        local = to_zone(clock, timezone_name)
        minute_of_day = local.hour * 60 + local.minute

        if not in_window(minute_of_day, cfg.trade_window_start, cfg.trade_window_end):
            return ("outside_window", "outside the ticket window")
        if cfg.entry_exclusion_start and cfg.entry_exclusion_end:
            if in_window(minute_of_day, cfg.entry_exclusion_start, cfg.entry_exclusion_end):
                return ("excluded_window", "active exclusion window")
        return None


def _drawdown_size(drawdown_pct: float, limit: float, floor: float) -> float:
    """Size based on drawdown: full to half limit, `floor` to limit.

    Linear between the two points. Past the limit the floor is maintained: the top
    The caller makes it hard with `soft_brake_halt_multiple`."""
    half = limit / 2
    if drawdown_pct <= half or limit <= 0:
        return 1.0
    if drawdown_pct >= limit:
        return floor
    progress = (drawdown_pct - half) / (limit - half)
    return 1.0 - progress * (1.0 - floor)


def _cooldown_elapsed(
    cfg: RiskConfig, portfolio: PortfolioState, clock: datetime | None
) -> bool:
    """Has the pause that follows the losing streak passed?

    With ``loss_streak_cooldown_min == 0`` the answer is always "no": the
    Blocking lasts until the session change, which is the historical behavior."""
    if not cfg.loss_streak_cooldown_min:
        return False
    if portfolio.last_exit_ts is None:
        return False
    now = _aware(clock or datetime.now(timezone.utc))
    return (now - _aware(portfolio.last_exit_ts)).total_seconds() >= (
        cfg.loss_streak_cooldown_min * 60
    )
