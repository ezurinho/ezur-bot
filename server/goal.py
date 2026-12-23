"""The goal card: 24,000 USDT a year, and what the honest test says it takes.

The numbers come from ``docs/research/round-0.2.80-report.json`` (the chosen
construction on the walk-forward coin list, 2024-2026). They are a test on old
prices, not a promise. ``tests/test_round280.py`` checks every number here
against the report.
"""
from __future__ import annotations

from typing import Any

TARGET_PER_YEAR = 24_000.0
START_CAPITAL = 25_000.0
AVG_YEAR = 18_196.46
CAPITAL_FOR_TARGET = 32_973.0
CLOSED_DD_PCT = 11.94
MARKED_DD_PCT = 28.40
PROFIT_FACTOR = 2.139
WIN_RATE = 0.2796
TRADES = 447
YEARS = {"2024": 20_178.87, "2025": 2_212.64, "2026": 32_197.87}
LOSING_YEARS: list[int] = []
RULE = "year_pf16_n75"
CONSTRUCTION = "slots4_vol044"
BRAKE = "brake_20_100_125"


def goal_payload() -> dict[str, Any]:
    """The goal card numbers, safe to send in the snapshot."""
    return {
        "target_per_year": TARGET_PER_YEAR,
        "start_capital": START_CAPITAL,
        "avg_year": AVG_YEAR,
        "capital_for_target": CAPITAL_FOR_TARGET,
        "closed_dd_pct": CLOSED_DD_PCT,
        "marked_dd_pct": MARKED_DD_PCT,
        "profit_factor": PROFIT_FACTOR,
        "win_rate": WIN_RATE,
        "trades": TRADES,
        "years": dict(YEARS),
        "losing_years": list(LOSING_YEARS),
        "rule": RULE,
        "construction": CONSTRUCTION,
        "brake": BRAKE,
    }
