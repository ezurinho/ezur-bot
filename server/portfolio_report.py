"""Measured equal-risk portfolio replay from round 0.2.76.

Every number comes from ``docs/research/round-0.2.76-report.json``: the
balanced candidate (trailing 4 ATR, one pyramid add at 1R, 1% risk, funding
filter 3 bps on BTC and ETH, real funding on SOL and XRP) on 28 OKX spot 4h
symbols, 2020-01-01 to 2026-12-01, 5 bps fee per side, one tick of slippage,
25,000 USDT start. The replay is a stress map of the closed books, not a live
portfolio engine: the engine still trades one symbol at a time, and the
passing list is chosen with the full window. The card says so.
"""

from __future__ import annotations

from typing import Any

WINDOW = {"start": "2020-01-01", "end": "2026-12-01", "holdout": "2026-12-01..2027-05-31 sealed"}
START_CAPITAL = 25_000.0
TARGET_PER_YEAR = 24_000.0

NOTE = (
    "Equal-risk replay of the closed books: one shared account, each trade risks 1% of "
    "the shared equity at its open, P&L = R x budget, closes before opens at the same "
    "time. The passing coins are chosen with the full 2020-2026 window, so the passing "
    "lines are an in-sample selection; the walk-forward coin list uses only the trades "
    "closed before each year. The engine still trades one symbol at a time."
)

VARIANTS: list[dict[str, Any]] = [
    {
        "id": "btc_alone",
        "name": "BTC alone",
        "summary": "The balanced candidate on BTC, the 0.2.75 baseline.",
        "slots": 1,
        "risk_pct": 1.0,
        "trades": 212,
        "profit_factor": 2.143,
        "pnl_net": 44716.54,
        "avg_year": 6388.08,
        "cagr_pct": 15.78,
        "max_drawdown_pct": 13.41,
        "peak_drawdown_pct": 7.33,
        "losing_years": [2025],
        "capital_for_24k": 93925.0,
    },
    {
        "id": "portfolio_11",
        "name": "11 coins, 3 slots",
        "summary": "The 11 coins of 0.2.75, no selection, 3 open trades at most.",
        "slots": 3,
        "risk_pct": 1.0,
        "trades": 1130,
        "profit_factor": 1.177,
        "pnl_net": 43295.47,
        "avg_year": 6185.07,
        "cagr_pct": 15.44,
        "max_drawdown_pct": 96.43,
        "peak_drawdown_pct": 30.97,
        "losing_years": [2022, 2023, 2026],
        "capital_for_24k": 97008.0,
    },
    {
        "id": "portfolio_pass_3",
        "name": "Passing, 3 slots",
        "summary": "The 8 passing coins, 3 open trades at most, 6% max open risk.",
        "slots": 3,
        "risk_pct": 1.0,
        "trades": 1009,
        "profit_factor": 1.447,
        "pnl_net": 295317.16,
        "avg_year": 42188.16,
        "cagr_pct": 43.96,
        "max_drawdown_pct": 352.35,
        "peak_drawdown_pct": 26.86,
        "losing_years": [],
        "capital_for_24k": 14222.0,
    },
    {
        "id": "portfolio_pass_5",
        "name": "Passing, 5 slots",
        "summary": "The 8 passing coins, 5 open trades at most, 6% max open risk.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 1391,
        "profit_factor": 1.334,
        "pnl_net": 412368.45,
        "avg_year": 58909.78,
        "cagr_pct": 50.51,
        "max_drawdown_pct": 595.47,
        "peak_drawdown_pct": 32.27,
        "losing_years": [2025],
        "capital_for_24k": 10185.0,
    },
    {
        "id": "portfolio_pass_vol20",
        "name": "Passing, 5 slots, vol 20%",
        "summary": "Same trades with the volatility target at 20% a year.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 1391,
        "profit_factor": 1.768,
        "pnl_net": 87663.62,
        "avg_year": 12523.37,
        "cagr_pct": 24.0,
        "max_drawdown_pct": 47.68,
        "peak_drawdown_pct": 11.5,
        "losing_years": [],
        "capital_for_24k": 47910.0,
    },
    {
        "id": "portfolio_pass_short07_vol20",
        "name": "Passing, 5 slots, shorts 70% + vol 20%",
        "summary": "Shorts get 70% of the long risk, volatility target 20%.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 1391,
        "profit_factor": 1.887,
        "pnl_net": 83176.43,
        "avg_year": 11882.35,
        "cagr_pct": 23.28,
        "max_drawdown_pct": 42.25,
        "peak_drawdown_pct": 10.75,
        "losing_years": [],
        "capital_for_24k": 50495.0,
    },
    {
        "id": "portfolio_pass_top5",
        "name": "Passing, top 5 momentum",
        "summary": "Each month only the top 5 coins by trailing 90-day return.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 422,
        "profit_factor": 1.597,
        "pnl_net": 59217.59,
        "avg_year": 8459.65,
        "cagr_pct": 18.95,
        "max_drawdown_pct": 30.47,
        "peak_drawdown_pct": 11.84,
        "losing_years": [2024],
        "capital_for_24k": 70925.0,
    },
    {
        "id": "portfolio_pass_top8",
        "name": "Passing, top 8 momentum",
        "summary": "Each month only the top 8 coins by trailing 90-day return.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 603,
        "profit_factor": 1.549,
        "pnl_net": 131724.09,
        "avg_year": 18817.73,
        "cagr_pct": 29.98,
        "max_drawdown_pct": 82.75,
        "peak_drawdown_pct": 14.57,
        "losing_years": [2024],
        "capital_for_24k": 31885.0,
    },
    {
        "id": "portfolio_pass_cost10",
        "name": "Passing, 5 slots, 10 bps",
        "summary": "Same trades with 10 bps per side and 2 ticks of slippage.",
        "slots": 5,
        "risk_pct": 1.0,
        "trades": 1391,
        "profit_factor": 1.294,
        "pnl_net": 325319.04,
        "avg_year": 46474.15,
        "cagr_pct": 45.81,
        "max_drawdown_pct": 533.45,
        "peak_drawdown_pct": 34.54,
        "losing_years": [2025],
        "capital_for_24k": 12910.0,
    },
    {
        "id": "portfolio_pass_r05",
        "name": "Passing, 5 slots, 0.5% risk",
        "summary": "Same trades with half the risk per trade.",
        "slots": 5,
        "risk_pct": 0.5,
        "trades": 1391,
        "profit_factor": 1.462,
        "pnl_net": 99199.19,
        "avg_year": 14171.31,
        "cagr_pct": 25.73,
        "max_drawdown_pct": 86.45,
        "peak_drawdown_pct": 17.26,
        "losing_years": [2025],
        "capital_for_24k": 42339.0,
    },
]

PASSING_COINS: list[dict[str, Any]] = [
    {"symbol": "BTC", "trades": 214, "win_rate": 0.3178, "profit_factor": 2.096, "pnl_net": 43330.78, "max_drawdown_pct": 13.14, "avg_year": 6190.11, "cagr_pct": 15.45, "losing_years": [2025]},
    {"symbol": "ETH", "trades": 199, "win_rate": 0.3417, "profit_factor": 1.91, "pnl_net": 27867.19, "max_drawdown_pct": 12.96, "avg_year": 3981.03, "cagr_pct": 11.29, "losing_years": []},
    {"symbol": "XRP", "trades": 221, "win_rate": 0.2941, "profit_factor": 1.524, "pnl_net": 19107.59, "max_drawdown_pct": 22.43, "avg_year": 2729.66, "cagr_pct": 8.45, "losing_years": [2025]},
    {"symbol": "ETC", "trades": 225, "win_rate": 0.28, "profit_factor": 1.385, "pnl_net": 13492.63, "max_drawdown_pct": 23.35, "avg_year": 1927.52, "cagr_pct": 6.36, "losing_years": [2020, 2023, 2025]},
    {"symbol": "SOL", "trades": 212, "win_rate": 0.2925, "profit_factor": 1.386, "pnl_net": 10432.75, "max_drawdown_pct": 13.79, "avg_year": 1490.39, "cagr_pct": 5.11, "losing_years": [2020, 2024, 2025]},
    {"symbol": "NEAR", "trades": 192, "win_rate": 0.3229, "profit_factor": 1.391, "pnl_net": 9410.09, "max_drawdown_pct": 12.61, "avg_year": 1568.35, "cagr_pct": 5.47, "losing_years": [2024, 2025]},
    {"symbol": "AVAX", "trades": 208, "win_rate": 0.2981, "profit_factor": 1.341, "pnl_net": 9096.41, "max_drawdown_pct": 14.26, "avg_year": 1299.49, "cagr_pct": 4.53, "losing_years": [2020, 2022, 2024, 2026]},
    {"symbol": "FIL", "trades": 187, "win_rate": 0.2995, "profit_factor": 2.925, "pnl_net": 6041.87, "max_drawdown_pct": 2.51, "avg_year": 1006.98, "cagr_pct": 3.67, "losing_years": [2023, 2025, 2026]},
]

WALK_FORWARD_COINS: list[dict[str, Any]] = [
    {"year": 2021, "passing": [], "trades": 0, "pnl": 0.0, "profit_factor": 0.0},
    {"year": 2022, "passing": [], "trades": 0, "pnl": 0.0, "profit_factor": 0.0},
    {"year": 2023, "passing": [], "trades": 0, "pnl": 0.0, "profit_factor": 0.0},
    {"year": 2024, "passing": ["ALGO", "AVAX", "BTC", "ETC", "ETH", "SOL", "XRP"], "trades": 203, "pnl": 17009.17, "profit_factor": 1.81},
    {"year": 2025, "passing": ["AVAX", "BTC", "ETC", "ETH", "FIL", "NEAR", "SOL", "UNI", "XLM", "XRP"], "trades": 243, "pnl": 3450.86, "profit_factor": 1.141},
    {"year": 2026, "passing": ["AVAX", "BTC", "ETC", "ETH", "FIL", "NEAR", "SOL", "XLM", "XRP"], "trades": 218, "pnl": 2210.54, "profit_factor": 1.113},
]


def _compounded_walk_forward() -> dict[str, Any]:
    """Compound the walk-forward coin years on one account."""
    equity = START_CAPITAL
    rows = []
    for row in WALK_FORWARD_COINS:
        start = equity
        equity += row["pnl"]
        rows.append({**row, "start_equity": round(start, 2), "end_equity": round(equity, 2)})
    years = sum(1 for row in WALK_FORWARD_COINS if row["trades"] > 0)
    growth = equity / START_CAPITAL
    cagr = ((growth ** (1.0 / years) - 1.0) * 100.0) if years and growth > 0 else 0.0
    return {
        "rows": rows,
        "total_pnl": round(equity - START_CAPITAL, 2),
        "end_equity": round(equity, 2),
        "return_pct": round((growth - 1.0) * 100.0, 2),
        "years": years,
        "cagr_pct": round(cagr, 2),
    }


def build_portfolio_report() -> dict[str, Any]:
    """The payload of GET /api/portfolio."""
    return {
        "available": True,
        "window": WINDOW,
        "start_capital": START_CAPITAL,
        "target_per_year": TARGET_PER_YEAR,
        "note": NOTE,
        "variants": VARIANTS,
        "passing": [row["symbol"] for row in PASSING_COINS],
        "coins": PASSING_COINS,
        "walk_forward_coins": _compounded_walk_forward(),
    }
