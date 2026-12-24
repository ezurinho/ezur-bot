"""Time-series momentum: buy what went up, sell what went down.

Entry: the close is up (long) or down (short) by at least ``threshold_pct``
over the last ``lookback`` bars, and the close sits on the same side of the
long moving average (``trend`` bars, 0 turns the filter off). Stop and target
are multiples of ATR; with ``target_mode="trailing"`` there is no fixed target
and the trailing stop (``trail_atr_k`` ATR from the best price) closes the
trade.

Not validated. Its verdict comes from the backtest with an out-of-sample split
and the promotion gate, not this docstring."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .base import (
    BaseStrategy,
    Marker,
    MarketData,
    Metric,
    Phase,
    Signal,
    StrategyOutput,
    Warmup,
    Zone,
)
from .indicators import atr, sma


class MomentumParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lookback: int = Field(default=30, ge=2, le=500, description="Bars for the return")
    threshold_pct: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Min absolute return % over the lookback"
    )
    trend: int = Field(default=200, ge=0, le=1000, description="Trend filter bars (0=off)")
    atr_period: int = Field(default=14, ge=2, le=200, description="ATR period")
    stop_atr: float = Field(default=3.0, gt=0, le=10, description="Stop on multiples of ATR")
    rr: float = Field(default=6.0, gt=0, le=10, description="Target in multiples of risk")
    target_mode: Literal["fixed", "trailing"] = Field(
        default="trailing",
        description="fixed: exit at the rr target; trailing: the trailing stop closes the trade",
    )
    trail_atr_k: float = Field(
        default=4.0, ge=0.0, le=10.0, description="ATR trailing stop multiple (0=off)"
    )


class MomentumStrategy(BaseStrategy):
    id = "momentum"
    name = "Time-series momentum with trend filter"
    version = "0.1.0"
    params_model = MomentumParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = MomentumParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        needed = max(self.params.lookback + 1, self.params.atr_period, self.params.trend) + 2
        return Warmup(bars={"*": needed}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        needed = max(p.lookback + 1, p.atr_period, p.trend) + 2
        phases = [
            Phase(
                key="warmup",
                label="Warmup",
                status="done" if len(bars) >= needed else "active",
                ts=bars[-1].t if bars else None,
                detail=f"{min(len(bars), needed)}/{needed} candles",
            )
        ]
        if len(bars) < needed:
            return StrategyOutput(
                state="warmup",
                state_label="Warming up",
                phases=phases,
                metrics={"bars": Metric(label="Bars", value=len(bars), format="number", unit="bars")},
            )

        last = bars[-1]
        past = bars[-1 - p.lookback].c
        volatility = atr(bars, p.atr_period)
        closes = [bar.c for bar in bars]
        tide = sma(closes, p.trend) if p.trend > 0 else None
        if volatility is None or volatility <= 0 or past <= 0:
            return StrategyOutput(state="warmup", state_label="Warming up", phases=phases)

        change = (last.c / past - 1.0) * 100.0
        side = None
        if change >= p.threshold_pct and (tide is None or last.c > tide):
            side = "long"
        elif change <= -p.threshold_pct and (tide is None or last.c < tide):
            side = "short"

        phases.append(
            Phase(
                key="momentum",
                label="Momentum",
                status="done",
                ts=last.t,
                detail=f"{change:+.1f}% over {p.lookback} bars",
            )
        )
        phases.append(
            Phase(
                key="trigger",
                label="Signal",
                status="active" if side else "pending",
                ts=last.t,
                detail=side or "no momentum",
            )
        )
        metrics = {
            "change": Metric(
                label=f"Return {p.lookback} bars",
                value=round(change, 2),
                format="pct",
                tone="good" if change > 0 else "bad" if change < 0 else "neutral",
            ),
            "tide": Metric(
                label=f"SMA({p.trend})",
                value=round(tide, 4) if tide is not None else "off",
                format="price" if tide is not None else "text",
            ),
            "atr": Metric(label=f"ATR({p.atr_period})", value=round(volatility, 4), format="price"),
        }
        output = StrategyOutput(
            state="armed" if side else "scanning",
            state_label="Momentum detected" if side else "Waiting for momentum",
            phases=phases,
            metrics=metrics,
        )
        if side is None:
            return output

        distance = volatility * p.stop_atr
        stop_price = last.c - distance if side == "long" else last.c + distance
        target_price = None
        if p.target_mode == "fixed":
            target_price = last.c + distance * p.rr if side == "long" else last.c - distance * p.rr
        output.signal = Signal(
            key=f"{md.session.id}:{side}:{_stamp(last.t)}",
            side=side,
            reason=f"momentum {change:+.1f}% over {p.lookback} bars",
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4) if target_price is not None else None,
            strength=min(1.0, abs(change) / max(p.threshold_pct, 1.0)),
        )
        if target_price is not None:
            output.zones.append(
                Zone(
                    id=f"risk-{_stamp(last.t)}",
                    kind="box",
                    label="Risk/objective",
                    from_ts=last.t,
                    price_low=min(stop_price, target_price),
                    price_high=max(stop_price, target_price),
                    style={"color": "#2ea043" if side == "long" else "#f85149", "opacity": 0.1},
                    active=True,
                )
            )
        output.markers.append(
            Marker(
                id=f"marker-{_stamp(last.t)}",
                ts=last.t,
                price=last.c,
                kind="entry",
                side=side,
                label=f"Momentum {side}",
            )
        )
        return output


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
