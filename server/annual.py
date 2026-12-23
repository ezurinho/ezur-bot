"""Annual backtest report: how much the profile makes each calendar year.

The book is split by the UTC year of each closed trade. Every year starts
with the equity the previous year left, so the return percent is measured on
the money that was actually at work, not on the initial capital every time.
The drawdown of a year is measured on its closed trades from that starting
equity; the total also reports the marked-to-market drawdown when the curve
is given.
"""

from __future__ import annotations

import math
import random
from typing import Any, Iterable

from .models import TradeRecord
from .stats import compute_stats


def _row(trades: list[TradeRecord], start_equity: float) -> dict[str, Any]:
    stats = compute_stats(trades, initial_equity=start_equity, bootstrap=False)
    pnl = float(stats.get("pnl_net", 0.0))
    drawdown = float(stats.get("max_drawdown", 0.0))
    return {
        "trades": int(stats.get("trades", 0)),
        "wins": int(stats.get("wins", 0)),
        "losses": int(stats.get("losses", 0)),
        "win_rate": round(float(stats.get("win_rate", 0.0)), 4),
        "profit_factor": round(float(stats.get("profit_factor", 0.0)), 3),
        "pnl_net": round(pnl, 2),
        "return_pct": round(pnl / start_equity * 100.0, 2) if start_equity else 0.0,
        "max_drawdown": round(drawdown, 2),
        "max_drawdown_pct": round(drawdown / start_equity * 100.0, 2) if start_equity else 0.0,
        "fees": round(float(stats.get("fees", 0.0)), 2),
        "start_equity": round(start_equity, 2),
        "end_equity": round(start_equity + pnl, 2),
    }


def annual_report(
    trades: Iterable[TradeRecord],
    initial_capital: float,
    equity: Iterable[float] | None = None,
) -> dict[str, Any]:
    """Per-year rows, the total and the average year of a closed book."""
    records = sorted(trades, key=lambda trade: trade.closed_ts)
    by_year: dict[int, list[TradeRecord]] = {}
    for trade in records:
        by_year.setdefault(trade.closed_ts.year, []).append(trade)

    rows: list[dict[str, Any]] = []
    equity_now = float(initial_capital)
    for year in sorted(by_year):
        row = {"year": year, **_row(by_year[year], equity_now)}
        rows.append(row)
        equity_now = row["end_equity"]

    total_stats = compute_stats(
        records,
        initial_equity=initial_capital,
        equity=list(equity) if equity is not None else None,
        bootstrap=False,
    )
    total_pnl = float(total_stats.get("pnl_net", 0.0))
    total_drawdown = float(total_stats.get("max_drawdown", 0.0))
    total = {
        "trades": int(total_stats.get("trades", 0)),
        "wins": int(total_stats.get("wins", 0)),
        "losses": int(total_stats.get("losses", 0)),
        "win_rate": round(float(total_stats.get("win_rate", 0.0)), 4),
        "profit_factor": round(float(total_stats.get("profit_factor", 0.0)), 3),
        "pnl_net": round(total_pnl, 2),
        "return_pct": round(total_pnl / initial_capital * 100.0, 2) if initial_capital else 0.0,
        "max_drawdown": round(total_drawdown, 2),
        "max_drawdown_pct": round(total_drawdown / initial_capital * 100.0, 2) if initial_capital else 0.0,
        "fees": round(float(total_stats.get("fees", 0.0)), 2),
        "start_equity": round(float(initial_capital), 2),
        "end_equity": round(float(initial_capital) + total_pnl, 2),
    }

    count = len(rows)
    average = {
        "years": count,
        "trades": round(sum(row["trades"] for row in rows) / count, 1) if count else 0.0,
        "win_rate": round(sum(row["win_rate"] for row in rows) / count, 4) if count else 0.0,
        "profit_factor": round(sum(row["profit_factor"] for row in rows) / count, 3) if count else 0.0,
        "pnl_net": round(sum(row["pnl_net"] for row in rows) / count, 2) if count else 0.0,
        "return_pct": round(sum(row["return_pct"] for row in rows) / count, 2) if count else 0.0,
        "cagr_pct": 0.0,
    }
    if count and initial_capital > 0 and total["end_equity"] > 0:
        average["cagr_pct"] = round(
            ((total["end_equity"] / initial_capital) ** (1.0 / count) - 1.0) * 100.0, 2
        )

    return {
        "years": rows,
        "total": total,
        "average": average,
        "best_year": max(rows, key=lambda row: row["pnl_net"])["year"] if rows else None,
        "worst_year": min(rows, key=lambda row: row["pnl_net"])["year"] if rows else None,
        "losing_years": [row["year"] for row in rows if row["pnl_net"] < 0],
    }


def monte_carlo_annual(
    trades: Iterable[TradeRecord],
    initial_capital: float,
    risk_pct: float,
    *,
    runs: int = 2000,
    seed: int = 1,
    ruin_pct: float = 50.0,
) -> dict[str, Any]:
    """Bootstrap one year of trades from the closed trades of the book.

    Each draw picks ``trades_per_year`` trades with replacement and compounds
    their return on the equity at the time they closed (``pnl_net`` over the
    equity before the trade). That return already carries the real size, the
    pyramid adds, fees and funding of the sample, so the stress map matches
    the backtest instead of a flat risk budget. It says how much the order and
    the luck of this sample move the answer, not a forecast.
    """
    records = sorted(trades, key=lambda trade: trade.closed_ts)
    returns: list[float] = []
    equity = float(initial_capital)
    for trade in records:
        pnl = float(trade.pnl_net or 0.0)
        if equity > 0 and math.isfinite(pnl):
            value = pnl / equity
            if math.isfinite(value) and value > -1.0:
                returns.append(value)
        equity += pnl
    years = max(1, len({trade.closed_ts.year for trade in records}))
    per_year = max(1, round(len(returns) / years)) if returns else 0
    if not returns or runs <= 0:
        return {"runs": 0, "trades_per_year": per_year, "risk_pct": risk_pct, "seed": seed}
    rng = random.Random(seed)
    finals: list[float] = []
    drawdowns: list[float] = []
    ruined = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        worst = 0.0
        for _ in range(per_year):
            value = rng.choice(returns)
            equity *= max(0.0, 1.0 + value)
            peak = max(peak, equity)
            worst = max(worst, (peak - equity) / peak if peak > 0 else 0.0)
        finals.append((equity - 1.0) * 100.0)
        drawdowns.append(worst * 100.0)
        if equity * 100.0 <= ruin_pct:
            ruined += 1
    finals.sort()
    drawdowns.sort()

    def quantile(values: list[float], p: float) -> float:
        index = min(len(values) - 1, max(0, int(p * len(values))))
        return round(values[index], 2)

    return {
        "runs": runs,
        "trades_per_year": per_year,
        "risk_pct": risk_pct,
        "seed": seed,
        "return_pct": {
            "p5": quantile(finals, 0.05),
            "p25": quantile(finals, 0.25),
            "median": quantile(finals, 0.50),
            "p75": quantile(finals, 0.75),
            "p95": quantile(finals, 0.95),
        },
        "max_drawdown_pct": {
            "median": quantile(drawdowns, 0.50),
            "p95": quantile(drawdowns, 0.95),
        },
        "chance_losing_year": round(sum(1 for value in finals if value < 0) / runs, 3),
        "chance_drawdown_over_20": round(sum(1 for value in drawdowns if value > 20) / runs, 3),
        "chance_ruin": round(ruined / runs, 3),
        "ruin_pct": ruin_pct,
    }


def format_annual(report: dict[str, Any]) -> str:
    """Plain table for the terminal: one year per line plus the average."""
    lines = ["year  trades  win%   PF     net $      return%  max DD $  max DD%"]
    for row in report["years"]:
        lines.append(
            f"{row['year']}  {row['trades']:>6}  {row['win_rate'] * 100:>5.1f}  "
            f"{row['profit_factor']:>5.2f}  {row['pnl_net']:>+9.2f}  "
            f"{row['return_pct']:>+7.2f}%  {row['max_drawdown']:>8.2f}  "
            f"{row['max_drawdown_pct']:>7.2f}%"
        )
    total = report["total"]
    average = report["average"]
    lines.append(
        f"total {total['trades']:>6}  {total['win_rate'] * 100:>5.1f}  "
        f"{total['profit_factor']:>5.2f}  {total['pnl_net']:>+9.2f}  "
        f"{total['return_pct']:>+7.2f}%  {total['max_drawdown']:>8.2f}  "
        f"{total['max_drawdown_pct']:>7.2f}%"
    )
    lines.append(
        f"average per year: {average['pnl_net']:+.2f} $ ({average['return_pct']:+.2f}%) "
        f"· CAGR {average['cagr_pct']:+.2f}% · {average['years']} years"
    )
    if report["losing_years"]:
        lines.append("losing years: " + ", ".join(str(year) for year in report["losing_years"]))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Run the annual report from the terminal with the saved profile."""
    import argparse
    import json
    from datetime import datetime, timezone
    from pathlib import Path

    from .backtest import run_backtest
    from .config import load_settings
    from .holdout import HOLDOUT_START

    parser = argparse.ArgumentParser(description="Annual backtest of the saved profile")
    parser.add_argument("--dataset", default=None, help="CSV dataset (default: the bundled swap 4h history)")
    parser.add_argument("--config", default=None, help="profile config.json (default: profiles/okx/config.json)")
    parser.add_argument("--to", dest="date_to", default=None, help="last day, YYYY-MM-DD (default: the holdout start)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    config_path = Path(args.config) if args.config else root / "profiles" / "okx" / "config.json"
    settings = load_settings(config_path).model_copy(deep=True)
    if args.dataset:
        dataset = Path(args.dataset)
    else:
        primary = settings.instruments.primary
        candidate = root / "data" / "okx" / f"{primary}_4h.csv"
        if primary != "BTC" and candidate.is_file():
            dataset = candidate
        else:
            dataset = root / "data" / "okx" / "BTC-USDT-SWAP_4h.csv"
    end = HOLDOUT_START
    if args.date_to:
        end = datetime.fromisoformat(args.date_to)
        if end.tzinfo is None:
            end = end.replace(tzinfo=timezone.utc)
    result = run_backtest(
        settings, str(dataset), end=end, holdout_study=True, holdout_surface="annual"
    )
    report = annual_report(
        result.trades, settings.risk.initial_capital, equity=result.equity
    )
    report["monte_carlo"] = monte_carlo_annual(
        result.trades, settings.risk.initial_capital, settings.risk.risk_per_trade_pct
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_annual(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
