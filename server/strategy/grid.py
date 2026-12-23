"""Grid around a moving-average anchor, for sideways markets.

The anchor is the SMA of ``anchor_bars`` bars. A long level opens when the close
falls ``step_pct`` percent below the anchor and closes at ``take_pct`` percent
above the entry; a short level (when ``long_only`` is off) opens when the close
rises ``step_pct`` percent above the anchor and closes ``take_pct`` percent
below it. The stop sits ``stop_pct`` percent on the other side of the entry.

The engine holds one position at a time, so the grid trades one level at a time:
each fill is a new level, not a stack of orders. ``max_slope_pct`` keeps the
grid out of strong trends: when the anchor moved more than that percent over
``slope_bars`` bars, no new level opens.

**Not validated.** The verdict belongs in the ledger and the research report.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from .base import (
    BaseStrategy,
    MarketData,
    Marker,
    Metric,
    Phase,
    Signal,
    StrategyOutput,
    Warmup,
    Zone,
)
from .indicators import rsi, sma


class GridParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    anchor_bars: int = Field(default=200, ge=10, le=2000, description="Anchor SMA bars")
    step_pct: float = Field(default=2.0, gt=0, le=50, description="Distance from the anchor to open a level, percent")
    take_pct: float = Field(default=2.0, gt=0, le=50, description="Target distance from the entry, percent")
    stop_pct: float = Field(default=6.0, gt=0, le=90, description="Stop distance from the entry, percent")
    long_only: bool = Field(default=True, description="Take the lower level only")
    rsi_period: int = Field(default=14, ge=0, le=100, description="RSI filter period (0=off)")
    rsi_max: float = Field(default=45.0, ge=0.0, le=100.0, description="Largest RSI allowed for a long level")
    rsi_min: float = Field(default=55.0, ge=0.0, le=100.0, description="Smallest RSI allowed for a short level")
    slope_bars: int = Field(default=30, ge=1, le=500, description="Bars back for the anchor slope check")
    max_slope_pct: float = Field(
        default=0.0, ge=0.0, le=100.0, description="Skip levels when the anchor moved more than this percent (0=off)"
    )


class GridStrategy(BaseStrategy):
    id = "grid"
    name = "Grid around a moving average"
    version = "0.1.0"
    params_model = GridParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = GridParams.model_validate(params or {})

    def _needed(self) -> int:
        p = self.params
        anchor = p.anchor_bars + (p.slope_bars if p.max_slope_pct > 0 else 0)
        return max(anchor, p.rsi_period + 1 if p.rsi_period > 0 else 0) + 2

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": self._needed()}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        needed = self._needed()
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
        closes = [bar.c for bar in bars]
        anchor = sma(closes, p.anchor_bars)
        earlier = sma(closes[: -p.slope_bars], p.anchor_bars) if p.max_slope_pct > 0 else None
        if anchor is None or anchor <= 0:
            return StrategyOutput(state="warmup", state_label="Warming up", phases=phases)
        slope_pct = ((anchor / earlier - 1.0) * 100.0) if earlier and earlier > 0 else 0.0
        rsi_value = rsi(closes, p.rsi_period) if p.rsi_period > 0 else None

        lower = anchor * (1.0 - p.step_pct / 100.0)
        upper = anchor * (1.0 + p.step_pct / 100.0)
        blocked: str | None = None
        side: str | None = None
        if last.c <= lower:
            side = "long"
            if rsi_value is not None and rsi_value > p.rsi_max:
                blocked = f"RSI {rsi_value:.0f} above {p.rsi_max:g}"
                side = None
        elif not p.long_only and last.c >= upper:
            side = "short"
            if rsi_value is not None and rsi_value < p.rsi_min:
                blocked = f"RSI {rsi_value:.0f} below {p.rsi_min:g}"
                side = None
        if side is not None and p.max_slope_pct > 0 and abs(slope_pct) > p.max_slope_pct:
            blocked = f"anchor slope {slope_pct:+.2f}% above {p.max_slope_pct:g}%"
            side = None

        phases.append(
            Phase(key="anchor", label="Anchor", status="done", ts=last.t, detail=f"SMA({p.anchor_bars}) {anchor:.2f}")
        )
        phases.append(
            Phase(
                key="level",
                label="Level",
                status="active" if side else "pending",
                ts=last.t,
                detail=blocked or side or "price inside the band",
            )
        )
        metrics = {
            "anchor": Metric(label=f"SMA({p.anchor_bars})", value=round(anchor, 4), format="price"),
            "lower": Metric(label="Lower level", value=round(lower, 4), format="price"),
            "upper": Metric(label="Upper level", value=round(upper, 4), format="price"),
            "distance": Metric(
                label="Distance to anchor",
                value=round((last.c / anchor - 1.0) * 100.0, 2),
                format="pct",
                unit="%",
            ),
            "slope": Metric(label=f"Slope {p.slope_bars} bars", value=round(slope_pct, 2), format="pct", unit="%"),
        }
        if rsi_value is not None:
            metrics["rsi"] = Metric(label=f"RSI({p.rsi_period})", value=round(rsi_value, 2), format="number")
        output = StrategyOutput(
            state="armed" if side else "scanning",
            state_label="Grid level ready" if side else "Waiting for a level",
            phases=phases,
            metrics=metrics,
            zones=[
                Zone(
                    id=f"grid-{md.session.id}",
                    kind="band",
                    label="Grid band",
                    from_ts=last.t,
                    price_low=round(lower, 4),
                    price_high=round(upper, 4),
                    style={"color": "#d29922", "opacity": 0.10, "line": "dashed"},
                    active=True,
                ),
                Zone(
                    id=f"anchor-{md.session.id}",
                    kind="line",
                    label="Anchor",
                    from_ts=last.t,
                    price_low=round(anchor, 4),
                    price_high=round(anchor, 4),
                    style={"color": "#8b949e", "line": "solid"},
                    active=True,
                ),
            ],
        )
        if side is None:
            return output

        if side == "long":
            stop_price = last.c * (1.0 - p.stop_pct / 100.0)
            target_price = last.c * (1.0 + p.take_pct / 100.0)
        else:
            stop_price = last.c * (1.0 + p.stop_pct / 100.0)
            target_price = last.c * (1.0 - p.take_pct / 100.0)
        output.signal = Signal(
            key=f"{md.session.id}:{side}:{_stamp(last.t)}",
            side=side,
            reason=f"grid {side} at {p.step_pct:g}% from SMA({p.anchor_bars})",
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4),
            strength=min(1.0, abs(last.c / anchor - 1.0) * 100.0 / max(p.step_pct, 0.01)),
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
                label=f"Grid {side}",
            )
        )
        return output


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
