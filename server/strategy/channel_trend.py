"""Channel breakout with a long-term trend filter.

Entry: the close breaks the previous ``channel`` bars' high (long) or low
(short). Signal in the breakout direction only while the close sits on the same
side of the long moving average (``filter`` bars, 0 turns the filter off); a
breakout against the tide is skipped. Stop and target are multiples of ATR.

Why the filter: on 4h BTC/ETH the raw Donchian breakout bleeds in ranges; only
take breakouts aligned with the 200-bar mean. Numbers live in docs/STRATEGY.md.
"""

from __future__ import annotations

import math
from datetime import datetime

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
from .indicators import atr, highest, lowest, sma


class ChannelTrendParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channel: int = Field(default=100, ge=5, le=300, description="Channel bars")
    atr_period: int = Field(default=14, ge=2, le=200, description="ATR period")
    stop_atr: float = Field(default=3.0, gt=0, le=10, description="Stop on multiples of ATR")
    rr: float = Field(default=3.0, gt=0, le=10, description="Objective in multiples of risk")
    filter: int = Field(default=200, ge=0, le=500, description="Trend filter bars (0=off)")
    long_only: bool = Field(default=False, description="Take long breakouts only")


class ChannelTrendStrategy(BaseStrategy):
    id = "channel_trend"
    name = "Channel breakout with trend filter"
    version = "0.1.0"
    params_model = ChannelTrendParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = ChannelTrendParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        needed = max(self.params.channel, self.params.atr_period, self.params.filter) + 2
        return Warmup(bars={"*": needed}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        needed = max(p.channel, p.atr_period, p.filter) + 2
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
        history = bars[:-1]
        upper = highest(history, p.channel)
        lower = lowest(history, p.channel)
        volatility = atr(bars, p.atr_period)
        closes = [bar.c for bar in bars]
        tide = sma(closes, p.filter) if p.filter > 0 else None
        if upper is None or lower is None or volatility is None or volatility <= 0:
            return StrategyOutput(state="warmup", state_label="Warming up", phases=phases)

        tick_size = md.context.get("tick_size")
        buffer = 0.0
        if isinstance(tick_size, (int, float)) and math.isfinite(tick_size) and tick_size > 0:
            buffer = 0.0

        broke_up = last.c > upper + buffer
        broke_down = last.c < lower - buffer
        if tide is not None:
            if broke_up and last.c <= tide:
                broke_up = False
            if broke_down and last.c >= tide:
                broke_down = False
        if p.long_only:
            broke_down = False
        side = "long" if broke_up else "short" if broke_down else None

        phases.append(
            Phase(key="channel", label="Channel", status="done", ts=last.t, detail=f"{lower:.2f} – {upper:.2f}")
        )
        phases.append(
            Phase(key="trigger", label="Breakout", status="active" if side else "pending", ts=last.t, detail=side or "no breakout")
        )
        metrics = {
            "upper": Metric(label="Upper band", value=round(upper, 4), format="price"),
            "lower": Metric(label="Lower band", value=round(lower, 4), format="price"),
            "atr": Metric(label=f"ATR({p.atr_period})", value=round(volatility, 4), format="price"),
            "tide": Metric(label=f"SMA({p.filter})", value=round(tide, 4) if tide is not None else "off", format="price" if tide is not None else "text"),
        }
        output = StrategyOutput(
            state="armed" if side else "scanning",
            state_label="Breakout detected" if side else "Waiting for breakout",
            phases=phases,
            metrics=metrics,
            zones=[
                Zone(
                    id=f"channel-{md.session.id}",
                    kind="band",
                    label="Donchian channel",
                    from_ts=last.t,
                    price_low=round(lower, 4),
                    price_high=round(upper, 4),
                    style={"color": "#8b949e", "opacity": 0.10, "line": "dashed"},
                    active=True,
                )
            ],
        )
        if side is None:
            return output

        distance = volatility * p.stop_atr
        stop_price = last.c - distance if side == "long" else last.c + distance
        target_price = last.c + distance * p.rr if side == "long" else last.c - distance * p.rr
        output.signal = Signal(
            key=f"{md.session.id}:{side}:{_stamp(last.t)}",
            side=side,
            reason=f"channel breakout {p.channel} with trend filter {p.filter}",
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4),
            strength=min(1.0, abs(last.c - (upper if broke_up else lower)) / volatility),
        )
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
                label=f"Breakout {side}",
            )
        )
        return output


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
