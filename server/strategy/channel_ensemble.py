"""Donchian channel ensemble: several channel lengths vote on the breakout.

Hypothesis (Concretum "Catching Crypto Trends", 2025; Enigma 2026): one
channel length is a fragile choice; averaging several Donchian breakouts into
one vote keeps the trend edge and cuts the whipsaws. Each channel votes +1
when the close breaks its high, -1 when it breaks its low, 0 otherwise. The
trade opens when the votes reach ``min_votes`` and the close is on the same
side of the long trend filter; stop and target are multiples of ATR, with the
same trailing stop as the shipped channel_trend.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
from .indicators import adx, atr, highest, lowest, sma


class ChannelEnsembleParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    channels: list[int] = Field(
        default_factory=lambda: [20, 40, 80, 160],
        description="Channel lengths that vote",
    )
    min_votes: int = Field(default=2, ge=1, le=10, description="Votes needed to open a trade")
    atr_period: int = Field(default=14, ge=2, le=200, description="ATR period")
    stop_atr: float = Field(default=3.0, gt=0, le=10, description="Stop on multiples of ATR")
    rr: float = Field(default=6.0, gt=0, le=10, description="Target in multiples of risk")
    filter: int = Field(default=200, ge=0, le=500, description="Trend filter bars (0=off)")
    adx_period: int = Field(default=14, ge=0, le=100, description="ADX filter period (0=off)")
    adx_min: float = Field(default=25.0, ge=0.0, le=100.0, description="Minimum ADX allowed")
    long_only: bool = Field(default=False, description="Take long breakouts only")
    target_mode: Literal["fixed", "trailing"] = Field(
        default="trailing",
        description="fixed: exit at the rr target; trailing: the trailing stop closes the trade",
    )
    trail_atr_k: float = Field(
        default=4.0, ge=0.0, le=10.0, description="ATR trailing stop multiple (0=off)"
    )

    @field_validator("channels")
    @classmethod
    def _valid_channels(cls, value: list[int]) -> list[int]:
        if not value:
            raise ValueError("channels must not be empty")
        if any(item < 5 or item > 300 for item in value):
            raise ValueError("channels must be between 5 and 300")
        if len(value) != len(set(value)):
            raise ValueError("duplicate channel length")
        return sorted(value)


class ChannelEnsembleStrategy(BaseStrategy):
    id = "channel_ensemble"
    name = "Channel breakout ensemble (unvalidated)"
    version = "0.1.0"
    params_model = ChannelEnsembleParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = ChannelEnsembleParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": _needed(self.params)}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        needed = _needed(p)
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
        volatility = atr(bars, p.atr_period)
        closes = [bar.c for bar in bars]
        tide = sma(closes, p.filter) if p.filter > 0 else None
        if volatility is None or volatility <= 0:
            return StrategyOutput(state="warmup", state_label="Warming up", phases=phases)

        votes = 0
        bands: list[tuple[int, float, float]] = []
        for length in p.channels:
            upper = highest(history, length)
            lower = lowest(history, length)
            if upper is None or lower is None:
                continue
            bands.append((length, lower, upper))
            if last.c > upper:
                votes += 1
            elif last.c < lower:
                votes -= 1

        side = None
        if votes >= p.min_votes:
            side = "long"
        elif votes <= -p.min_votes and not p.long_only:
            side = "short"
        if side == "long" and tide is not None and last.c <= tide:
            side = None
        if side == "short" and tide is not None and last.c >= tide:
            side = None
        adx_value = adx(bars, p.adx_period) if p.adx_period > 0 else None
        blocked = None
        if side is not None and adx_value is not None and adx_value < p.adx_min:
            blocked = f"ADX {adx_value:.0f} below {p.adx_min:g}"
            side = None

        phases.append(
            Phase(
                key="channel",
                label="Votes",
                status="done",
                ts=last.t,
                detail=f"{votes:+d} of {len(p.channels)}",
            )
        )
        phases.append(
            Phase(
                key="trigger",
                label="Breakout",
                status="active" if side else "pending",
                ts=last.t,
                detail=side or "no breakout",
            )
        )
        if blocked is not None or adx_value is not None:
            phases.append(
                Phase(
                    key="confirm",
                    label="Confirmation",
                    status="done" if side else "pending",
                    ts=last.t,
                    detail=blocked or "passed",
                )
            )
        metrics = {
            "votes": Metric(label="Votes", value=f"{votes:+d}/{len(p.channels)}", format="text"),
            "atr": Metric(label=f"ATR({p.atr_period})", value=round(volatility, 4), format="price"),
            "tide": Metric(
                label=f"SMA({p.filter})",
                value=round(tide, 4) if tide is not None else "off",
                format="price" if tide is not None else "text",
            ),
        }
        if adx_value is not None:
            metrics["adx"] = Metric(label=f"ADX({p.adx_period})", value=round(adx_value, 2), format="number")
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
                    price_low=round(bands[-1][1], 4) if bands else round(last.c, 4),
                    price_high=round(bands[-1][2], 4) if bands else round(last.c, 4),
                    style={"color": "#8b949e", "opacity": 0.10, "line": "dashed"},
                    active=True,
                )
            ],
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
            reason=f"channel ensemble {votes:+d}/{len(p.channels)} with trend filter {p.filter}",
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4) if target_price is not None else None,
            strength=min(1.0, abs(votes) / len(p.channels)),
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


def _needed(p: ChannelEnsembleParams) -> int:
    return max(
        max(p.channels),
        p.atr_period,
        p.filter + 1 if p.filter > 0 else 0,
        2 * p.adx_period + 1 if p.adx_period > 0 else 0,
    ) + 2


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
