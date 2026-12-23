"""The goal card: 24,000 USDT a year, and what the honest test says it takes.

The numbers come from ``docs/research/round-0.2.91-report.json`` (the chosen
construction on the walk-forward coin list with the core coins, 2020-2026).
They are a test on old prices, not a promise. ``tests/test_round291.py`` checks
every number here against the report.
"""
from __future__ import annotations

from typing import Any

TARGET_PER_YEAR = 24_000.0
START_CAPITAL = 25_000.0
AVG_YEAR = 63_405.62
CAPITAL_FOR_TARGET = 9_463.0
CLOSED_DD_PCT = 16.91
MARKED_DD_PCT = 17.24
PROFIT_FACTOR = 2.027
WIN_RATE = 0.2988
TRADES = 994
YEARS = {
    "2020": 23_223.34,
    "2021": 9_706.47,
    "2022": 3_107.28,
    "2023": 74_039.60,
    "2024": 120_302.91,
    "2025": 19_149.54,
    "2026": 194_310.19,
}
LOSING_YEARS: list[int] = []
RULE = "year_pf16_n75_core_funding"
CONSTRUCTION = "corr0_vol048_short085"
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
