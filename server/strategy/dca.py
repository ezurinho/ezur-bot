"""Dollar-cost averaging on a fixed calendar schedule.

Every ``interval_days`` days, on the first bar of the UTC day, the strategy
opens one long with a target ``take_profit_pct`` above the entry and a stop
``stop_pct`` below it. With ``buy_below_days`` above zero it only buys when the
close sits below the SMA of that many days, so the schedule accumulates in
downtrends instead of at any price.

The engine holds one position at a time: a new buy waits until the previous one
closed at its target or stop. That is the honest shape of DCA inside a bracket
engine, and the research report measures it against the trend strategy.

**Not validated.** The verdict belongs in the ledger and the research report.
"""

from __future__ import annotations

from datetime import date, datetime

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
from .indicators import sma

EPOCH = date(2020, 1, 1)


class DcaParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interval_days: int = Field(default=7, ge=1, le=90, description="Days between scheduled buys")
    buy_below_days: int = Field(
        default=0, ge=0, le=400, description="Only buy when the close is below the SMA of this many days (0=always)"
    )
    take_profit_pct: float = Field(default=20.0, ge=0.0, le=200.0, description="Target above the entry, percent (0=no target)")
    stop_pct: float = Field(default=50.0, gt=0, le=95, description="Stop below the entry, percent")


class DcaStrategy(BaseStrategy):
    id = "dca"
    name = "Scheduled DCA with a bracket"
    version = "0.1.0"
    params_model = DcaParams

    def __init__(self, params: dict | None = None) -> None:
        self.params = DcaParams.model_validate(params or {})

    def warmup_requirements(self) -> Warmup:
        # The SMA in days needs the timeframe; 6 bars a day (4h) is the default
        # profile and evaluate() enforces the exact count once bars are known.
        needed = (self.params.buy_below_days * 6 if self.params.buy_below_days > 0 else 0) + 2
        return Warmup(bars={"*": needed}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        p = self.params
        bars = md.bars.get(md.primary, [])
        bars_per_day = _bars_per_day(bars)
        filter_bars = int(round(p.buy_below_days * bars_per_day)) if p.buy_below_days > 0 and bars_per_day > 0 else 0
        needed = max(filter_bars, 1) + 2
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
        tide = sma(closes, filter_bars) if filter_bars > 0 else None
        days_since = (last.t.date() - EPOCH).days
        scheduled = (
            days_since % p.interval_days == 0
            and last.t.hour == 0
            and last.t.minute == 0
        )
        blocked: str | None = None
        side: str | None = None
        if scheduled:
            if tide is not None and last.c >= tide:
                blocked = f"close {last.c:.2f} at or above SMA({filter_bars}) {tide:.2f}"
            else:
                side = "long"
        phases.append(
            Phase(
                key="schedule",
                label="Schedule",
                status="done" if scheduled else "pending",
                ts=last.t,
                detail=f"every {p.interval_days} days" if scheduled else "not a buy day",
            )
        )
        phases.append(
            Phase(
                key="trigger",
                label="Buy",
                status="active" if side else "pending",
                ts=last.t,
                detail=blocked or side or "waiting for the next buy day",
            )
        )
        metrics = {
            "interval": Metric(label="Interval", value=p.interval_days, format="number", unit="days"),
            "take_profit": Metric(label="Take profit", value=p.take_profit_pct, format="pct", unit="%"),
            "stop": Metric(label="Stop", value=p.stop_pct, format="pct", unit="%"),
        }
        if tide is not None:
            metrics["tide"] = Metric(label=f"SMA({filter_bars})", value=round(tide, 4), format="price")
        output = StrategyOutput(
            state="armed" if side else "scanning",
            state_label="Buy day" if side else "Waiting for a buy day",
            phases=phases,
            metrics=metrics,
        )
        if side is None:
            return output

        stop_price = last.c * (1.0 - p.stop_pct / 100.0)
        target_price = last.c * (1.0 + p.take_profit_pct / 100.0) if p.take_profit_pct > 0 else None
        output.signal = Signal(
            key=f"{md.session.id}:{side}:{_stamp(last.t)}",
            side=side,
            reason=f"DCA buy every {p.interval_days} days",
            ts=last.t,
            stop_price=round(stop_price, 4),
            target_price=round(target_price, 4) if target_price is not None else None,
            strength=1.0,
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
                    style={"color": "#2ea043", "opacity": 0.1},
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
                label="DCA buy",
            )
        )
        return output


def _bars_per_day(bars: list) -> float:
    """Bars per day from the median step of the tail (0 when unknown)."""
    deltas: list[float] = []
    start = max(1, len(bars) - 60)
    for index in range(start, len(bars)):
        delta = (bars[index].t - bars[index - 1].t).total_seconds() / 60.0
        if delta > 0:
            deltas.append(delta)
    if not deltas:
        return 0.0
    deltas.sort()
    step = deltas[len(deltas) // 2]
    return 1440.0 / step if step > 0 else 0.0


def _stamp(value: datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")
