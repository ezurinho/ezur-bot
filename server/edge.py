"""Save advantage versus cost.

Hope is measured out of sample when the evidence brings it; the cost
comes out of the same execution model that the profile uses. The hope of the book
It already comes **net** of commissions (`r_multiple = pnl_net / riesgo`), so the
correct condition is that it be positive: if the net exceeds zero, the gross
exceeds the cost. Comparing net to cost again would block a
Profitable strategy after paying the toll. The cost is shown for
check that it was measured with the same model. Without measurement there is no guard: no
Make up a number to block."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Settings
from .promotion import cost_per_trade_r, execution_model


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number else None


@dataclass(frozen=True)
class EdgeGuard:
    expectancy_r: float | None
    cost_r: float | None
    timeframe: str | None
    scope: str
    reason: str | None = None

    @property
    def passes(self) -> bool | None:
        """True if there is measured cost and the net expectation is positive.

        `expectancy_r` leaves `r_multiple`, which already deducts commissions and
        slippage. Additionally requiring that it exceed `cost_r` would subtract the toll two
        times; The gross is obtained by adding the cost and is the one that is compared
        with him in the detail."""
        if self.expectancy_r is None or self.cost_r is None:
            return None
        return self.expectancy_r > 0.0

    def detail(self) -> str:
        frame = f" en {self.timeframe}" if self.timeframe else ""
        if self.expectancy_r is None or self.cost_r is None:
            return (
                f"without measurement of advantage against cost{frame}: "
                f"{self.reason or 'faltan cifras'}"
            )
        gross = self.expectancy_r + self.cost_r
        if not self.passes:
            relation = "does not exceed the cost per operation"
        elif self.expectancy_r >= self.cost_r:
            relation = "exceeds the cost per operation"
        else:
            # Net hope already discounts the cost. When it is positive but
            # less than the nominal cost, it cannot be said that it "exceeds" it:
            # is compared against zero to pass and against the cost only for
            # explain where the brute comes from.
            relation = "It is positive and already discounts the cost"
        return (
            f"the net expectancy{frame} ({self.scope}, "
            f"{self.expectancy_r:+.3f} R; bruta {gross:+.3f} R) {relation} "
            f"({self.cost_r:.3f} R)"
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "expectancy_r": self.expectancy_r,
            "cost_r": self.cost_r,
            "timeframe": self.timeframe,
            "scope": self.scope,
            "passes": self.passes,
            "reason": self.reason,
            "detail": self.detail(),
        }


def measure(evidence: dict[str, Any] | None, settings: Settings) -> EdgeGuard:
    """Compare the measured expectancy with the profile's cost per operation."""
    timeframe = settings.strategy.timeframe_signal or settings.strategy.timeframe
    if not evidence:
        return EdgeGuard(
            None, None, timeframe, "sin evidencia", "no evidence of promotion"
        )
    split = evidence.get("split") or {}
    out_of_sample = split.get("out_of_sample") or {}
    expectancy = _number(out_of_sample.get("expectancy_r"))
    scope = "out of sample"
    if expectancy is None:
        expectancy = _number((evidence.get("metrics") or {}).get("expectancy_r"))
        scope = "global"
    cost, reason = cost_per_trade_r(evidence, execution_model(settings))
    if expectancy is None:
        reason = reason or "evidence does not measure hope"
    return EdgeGuard(expectancy, cost, timeframe, scope, reason or None)


def measure_path(path: str | Path | None, settings: Settings) -> EdgeGuard | None:
    """Same as `measure`, reading disk evidence; Without a file, there is no save."""
    if not path:
        return None
    target = Path(path)
    if not target.is_file():
        return None
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(document, dict):
        return None
    return measure(document, settings)
