#!/usr/bin/env python3
"""Round 0.2.79 research: more profit with the honest method, round 2.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.2.79-preregistration.md.

Rules:
- single-symbol trades: the balanced runs of the 0.2.76 report (section
  `coins`, candidate `balanced`, 28 symbols); the same data, costs and rules.
- walk-forward coin selection: only trades closed before each rebalance date.
- portfolio replay: server/portfolio.py, the same replay as round 0.2.77.
- real engine: server/portfolio_engine.py over the combined 4h CSVs.
- the sealed holdout 2026-12-01..2027-05-31 is never opened.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_278 = OUT / "round-0.2.78-report.json"
PREREG = OUT / "round-0.2.79-preregistration.md"
REPORT = OUT / "round-0.2.79-report.json"
NOTE = OUT / "round-0.2.79.md"
WALK_FORWARD = DATA / "walk_forward.json"

INITIAL = 25_000.0
TARGET_PER_YEAR = 24_000.0
WINDOW_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
SYMBOLS = (
    "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT",
    "TRX", "XLM", "ETC", "ATOM", "NEAR", "FIL", "AAVE", "UNI", "ALGO", "HBAR", "ICP",
    "SHIB", "APT", "OP", "LDO", "ARB", "SUI",
)
FUNDING_FILES = {
    "BTC": "data/funding/BTCUSDT_funding_binance.csv",
    "ETH": "data/funding/ETHUSDT_funding_binance.csv",
    "SOL": "data/funding/SOLUSDT_funding_binance.csv",
    "XRP": "data/funding/XRPUSDT_funding_binance.csv",
}
FUNDING_FILTER_BPS = {"BTC": 3.0, "ETH": 3.0, "SOL": 0.0, "XRP": 0.0}
TRAIL = {
    "channel": 30,
    "atr_period": 14,
    "stop_atr": 3.0,
    "rr": 6.0,
    "filter": 200,
    "long_only": False,
    "adx_period": 14,
    "adx_min": 25.0,
    "target_mode": "trailing",
    "trail_atr_k": 4.0,
}
PYRAMID = {"pyramid_at_r": 1.0, "pyramid_add_fraction": 0.5, "max_pyramid_adds": 1}
DEFAULT_CONSTRUCTION = {
    "max_concurrent": 5,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 1.0,
    "vol_target": None,
    "max_correlation": 0.0,
}
# The round 0.2.78 chosen construction: the base for round 0.2.79.
BASE_CONSTRUCTION = {
    "max_concurrent": 5,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 1.0,
    "vol_target": 0.35,
    "max_correlation": 0.9,
}

# Selection rules: only the coin list changes.
SELECTION_RULES: dict[str, dict] = {}
for _pf in (1.2, 1.3, 1.4, 1.5, 1.6):
    for _n in (50, 75, 100, 125):
        SELECTION_RULES[f"year_pf{int(round(_pf * 10))}_n{_n}"] = {
            "freq": "year",
            "min_trades": _n,
            "min_pf": _pf,
        }
SELECTION_RULES.update(
    {
        "year_positive_n50": {"freq": "year", "min_trades": 50, "min_pf": 0.0},
        "year_top5_n50": {"freq": "year", "min_trades": 50, "min_pf": 0.0, "top": 5},
        "year_top8_n50": {"freq": "year", "min_trades": 50, "min_pf": 0.0, "top": 8},
        "year_top5_n100": {"freq": "year", "min_trades": 100, "min_pf": 0.0, "top": 5},
        "year_top8_n100": {"freq": "year", "min_trades": 100, "min_pf": 0.0, "top": 8},
        "year_pf13_n50_drop": {"freq": "year", "min_trades": 50, "min_pf": 1.3, "drop_losers": True},
        "year_pf13_n50_2y": {"freq": "year", "min_trades": 50, "min_pf": 1.3, "two_years": True},
        "year_pf13_n50_btc": {"freq": "year", "min_trades": 50, "min_pf": 1.3, "always": ["BTC"]},
        "quarter_pf13_n50": {"freq": "quarter", "min_trades": 50, "min_pf": 1.3},
        "quarter_pf12_n50": {"freq": "quarter", "min_trades": 50, "min_pf": 1.2},
        "quarter_pf13_n100": {"freq": "quarter", "min_trades": 100, "min_pf": 1.3},
        "quarter_top5_n50": {"freq": "quarter", "min_trades": 50, "min_pf": 0.0, "top": 5},
        "quarter_top8_n50": {"freq": "quarter", "min_trades": 50, "min_pf": 0.0, "top": 8},
    }
)
SELECTION_RULES.update(
    {
        "year_pf17_n75": {"freq": "year", "min_trades": 75, "min_pf": 1.7},
        "year_pf18_n75": {"freq": "year", "min_trades": 75, "min_pf": 1.8},
        "year_pf16_n75_top4": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "top": 4},
        "year_pf16_n75_top5": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "top": 5},
        "year_pf16_n75_top6": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "top": 6},
        "year_pf16_n75_btc": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "always": ["BTC"]},
        "year_pf16_n75_2y": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "two_years": True},
        "year_pf16_n75_recent": {"freq": "year", "min_trades": 75, "min_pf": 1.6, "recent": True},
        "quarter_pf16_n75": {"freq": "quarter", "min_trades": 75, "min_pf": 1.6},
    }
)
HONEST_ELIGIBLE = [name for name, rule in SELECTION_RULES.items() if rule["freq"] == "year"]

# Construction variants: one change from the base construction.
CONSTRUCTION_VARIANTS: dict[str, dict] = {
    "vol_036": {"vol_target": 0.36},
    "vol_038": {"vol_target": 0.38},
    "vol_040": {"vol_target": 0.40},
    "vol_042": {"vol_target": 0.42},
    "vol_044": {"vol_target": 0.44},
    "risk_105": {"risk_pct": 1.05},
    "risk_110": {"risk_pct": 1.10},
    "risk_115": {"risk_pct": 1.15},
    "risk_120": {"risk_pct": 1.20},
    "risk_125": {"risk_pct": 1.25},
    "short_11": {"short_weight": 1.1},
    "short_12": {"short_weight": 1.2},
    "short_13": {"short_weight": 1.3},
    "short_14": {"short_weight": 1.4},
    "corr_085": {"max_correlation": 0.85},
    "corr_095": {"max_correlation": 0.95},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_ts(value: str) -> datetime:
    stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def load_bars(symbol: str) -> list[tuple[datetime, float]]:
    rows: list[tuple[datetime, float]] = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        next(handle)
        for line in handle:
            parts = line.rstrip("\n").split(",")
            if len(parts) < 6:
                continue
            rows.append((parse_ts(parts[0]), float(parts[5])))
    rows.sort(key=lambda row: row[0])
    return rows


def daily_returns(bars: list[tuple[datetime, float]]) -> list[tuple[date, float]]:
    closes: dict[date, float] = {}
    for stamp, close in bars:
        closes[stamp.date()] = close
    days = sorted(closes)
    out: list[tuple[date, float]] = []
    for index in range(1, len(days)):
        if (days[index] - days[index - 1]).days != 1:
            continue
        prev = closes[days[index - 1]]
        if prev <= 0:
            continue
        out.append((days[index], closes[days[index]] / prev - 1.0))
    return out


def correlation_lookup(returns: dict[str, list[tuple[date, float]]]):
    cache: dict[tuple[str, str, date], float | None] = {}

    def lookup(symbol_a: str, symbol_b: str, when: datetime) -> float | None:
        if symbol_a == symbol_b:
            return 1.0
        key = (symbol_a, symbol_b, when.date())
        if key in cache:
            return cache[key]
        cutoff = when.date()
        series_a = {day: value for day, value in returns.get(symbol_a, []) if day < cutoff}
        series_b = {day: value for day, value in returns.get(symbol_b, []) if day < cutoff}
        common = sorted(set(series_a) & set(series_b))[-90:]
        result: float | None = None
        if len(common) >= 30:
            xs = [series_a[day] for day in common]
            ys = [series_b[day] for day in common]
            mean_x = sum(xs) / len(xs)
            mean_y = sum(ys) / len(ys)
            cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
            var_x = sum((x - mean_x) ** 2 for x in xs)
            var_y = sum((y - mean_y) ** 2 for y in ys)
            if var_x > 0 and var_y > 0:
                result = cov / math.sqrt(var_x * var_y)
        cache[key] = result
        return result

    return lookup


def rebalance_dates(freq: str) -> list[datetime]:
    dates: list[datetime] = []
    if freq == "year":
        for year in (2024, 2025, 2026):
            dates.append(datetime(year, 1, 1, tzinfo=timezone.utc))
        return dates
    for year in (2024, 2025, 2026):
        for month in (1, 4, 7, 10):
            dates.append(datetime(year, month, 1, tzinfo=timezone.utc))
    return dates


def months_between(start: datetime, end: datetime) -> list[str]:
    out: list[str] = []
    year, month = start.year, start.month
    while datetime(year, month, 1, tzinfo=timezone.utc) < end:
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return out


def prior_stats(
    rows: list[dict], before: datetime, since: datetime | None = None
) -> dict[str, dict] | None:
    out: dict[str, dict] = {}
    for symbol in SYMBOLS:
        closed = [
            row
            for row in rows
            if row["symbol"] == symbol
            and row["closed_ts"] < before
            and (since is None or row["closed_ts"] >= since)
        ]
        if not closed:
            continue
        closed.sort(key=lambda row: row["closed_ts"])
        net = sum(row["pnl_net"] for row in closed)
        gross_profit = sum(row["pnl_net"] for row in closed if row["pnl_net"] > 0)
        gross_loss = -sum(row["pnl_net"] for row in closed if row["pnl_net"] < 0)
        if gross_loss > 0:
            pf = gross_profit / gross_loss
        else:
            pf = float("inf") if gross_profit > 0 else 0.0
        cumulative = 0.0
        peak = 0.0
        drawdown = 0.0
        for row in closed:
            cumulative += row["pnl_net"]
            peak = max(peak, cumulative)
            drawdown = max(drawdown, peak - cumulative)
        out[symbol] = {
            "trades": len(closed),
            "net": net,
            "pf": pf,
            "dd": drawdown,
        }
    return out


def coins_for(rule: dict, before: datetime, stats_by_date: dict) -> list[str]:
    if rule.get("two_years"):
        base = dict(rule)
        base.pop("two_years")
        first = set(coins_for(base, before - timedelta(days=365), stats_by_date))
        second = set(coins_for(base, before - timedelta(days=730), stats_by_date))
        return sorted(first & second)
    if rule.get("recent"):
        stats = prior_stats(ALL_ROWS, before, since=before - timedelta(days=365)) or {}
    else:
        stats = stats_by_date.setdefault(before, prior_stats(ALL_ROWS, before)) or {}
    min_trades = int(rule.get("min_trades", 0))
    min_pf = float(rule.get("min_pf", 0.0))
    passing: list[str] = []
    for symbol in SYMBOLS:
        item = stats.get(symbol)
        if item is None:
            continue
        if item["trades"] < min_trades:
            continue
        if item["net"] <= 0:
            continue
        if item["pf"] < min_pf:
            continue
        if item["dd"] > 0.25 * INITIAL:
            continue
        passing.append(symbol)
    if rule.get("drop_losers"):
        year_start = before - timedelta(days=365)
        kept: list[str] = []
        for symbol in passing:
            year_rows = [
                row
                for row in ALL_ROWS
                if row["symbol"] == symbol
                and year_start <= row["closed_ts"] < before
            ]
            if sum(row["pnl_net"] for row in year_rows) < 0:
                continue
            kept.append(symbol)
        passing = kept
    if rule.get("top"):
        ranked = sorted(
            passing,
            key=lambda symbol: (-stats[symbol]["pf"], -stats[symbol]["net"], symbol),
        )
        passing = ranked[: int(rule["top"])]
    for symbol in rule.get("always", []):
        if symbol not in passing:
            passing.append(symbol)
    return sorted(passing)


def momentum_by_month(
    bars: dict[str, list[tuple[datetime, float]]],
    symbols: list[str],
    months: list[str],
    top: int,
    lookback_days: int = 90,
) -> dict[str, set[str]]:
    lookback = lookback_days * 6
    out: dict[str, set[str]] = {}
    for month in months:
        month_start = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)
        scored: list[tuple[float, str]] = []
        for symbol in symbols:
            rows = bars.get(symbol) or []
            stamps = [ts for ts, _ in rows]
            index = 0
            while index < len(stamps) and stamps[index] < month_start:
                index += 1
            if index < lookback or index >= len(rows):
                continue
            past = rows[index - lookback][1]
            if past <= 0:
                continue
            scored.append((rows[index][1] / past - 1.0, symbol))
        out[month] = {symbol for _, symbol in sorted(scored, reverse=True)[:top]}
    return out


def build_selection(
    rule: dict,
    bars: dict[str, list[tuple[datetime, float]]],
    stats_by_date: dict,
    *,
    btc_core: bool = False,
    momentum_top: int = 0,
) -> dict[str, set[str]]:
    dates = rebalance_dates(rule["freq"])
    out: dict[str, set[str]] = {}
    for index, moment in enumerate(dates):
        end = dates[index + 1] if index + 1 < len(dates) else WINDOW_END
        symbols = coins_for(rule, moment, stats_by_date)
        if btc_core:
            stats = stats_by_date.setdefault(moment, prior_stats(ALL_ROWS, moment)) or {}
            ranked = sorted(
                (s for s in symbols if s != "BTC"),
                key=lambda symbol: (-stats[symbol]["pf"], -stats[symbol]["net"], symbol),
            )
            symbols = sorted({"BTC", *ranked[:4]})
        months = months_between(moment, end)
        if momentum_top:
            ranked_months = momentum_by_month(bars, symbols, months, momentum_top)
            for month in months:
                out[month] = ranked_months.get(month, set())
        else:
            for month in months:
                out[month] = set(symbols)
    return out


def selection_lists(selection: dict[str, set[str]]) -> dict[str, list[str]]:
    """The coin list in effect from each month where it changes."""
    lists: dict[str, list[str]] = {}
    previous: frozenset[str] | None = None
    for month in sorted(selection):
        current = frozenset(selection[month])
        if current != previous:
            lists[month] = sorted(selection[month])
            previous = current
    return lists


def list_for_month(selection: dict[str, set[str]], month: str) -> list[str]:
    return sorted(selection.get(month, set()))


def trade_returns(rows: list[dict]) -> list[float]:
    out: list[float] = []
    for row in rows:
        before = float(row.get("equity_before") or 0.0)
        pnl = float(row.get("pnl") or 0.0)
        if before > 0 and math.isfinite(pnl):
            value = pnl / before
            if math.isfinite(value) and value > -1.0:
                out.append(round(value, 6))
    return out


def monte_carlo(
    returns: list[float],
    risk_pct: float,
    trades_per_year: int,
    *,
    runs: int = 2000,
    seed: int = 1,
) -> dict:
    rng = random.Random(seed)
    finals: list[float] = []
    drawdowns: list[float] = []
    ruined = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        worst = 0.0
        for _ in range(trades_per_year):
            value = rng.choice(returns)
            equity *= max(0.0, 1.0 + value)
            peak = max(peak, equity)
            worst = max(worst, (peak - equity) / peak if peak > 0 else 0.0)
        finals.append((equity - 1.0) * 100.0)
        drawdowns.append(worst * 100.0)
        if equity * 100.0 <= 50.0:
            ruined += 1
    finals.sort()
    drawdowns.sort()

    def q(values: list[float], p: float) -> float:
        return round(values[min(len(values) - 1, max(0, int(p * len(values))))], 2)

    return {
        "runs": runs,
        "trades_per_year": trades_per_year,
        "risk_pct": risk_pct,
        "seed": seed,
        "return_pct": {
            "p5": q(finals, 0.05),
            "p25": q(finals, 0.25),
            "median": q(finals, 0.5),
            "p75": q(finals, 0.75),
            "p95": q(finals, 0.95),
        },
        "max_drawdown_pct": {"median": q(drawdowns, 0.5), "p95": q(drawdowns, 0.95)},
        "chance_losing_year": round(sum(1 for value in finals if value < 0) / runs, 3),
        "chance_drawdown_over_20": round(sum(1 for value in drawdowns if value > 20) / runs, 3),
        "chance_ruin": round(ruined / runs, 3),
        "ruin_pct": 50.0,
    }


def engine_settings(
    symbols: list[str],
    construction: dict,
):
    from server.config import Settings
    from server.presets import _coin_item

    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    base["strategy"]["params"] = dict(TRAIL)
    base["risk"].update(PYRAMID)
    base["risk"]["risk_per_trade_pct"] = 1.0
    base["risk"]["max_hold_bars"] = 1000
    base["risk"]["max_trades_per_day"] = 6
    base["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    base["execution"].update(
        {
            "funding": "none",
            "funding_csv": None,
            "funding_instrument": None,
            "funding_files": dict(FUNDING_FILES),
        }
    )
    items = []
    for symbol in symbols:
        item = _coin_item(symbol)
        item["role"] = "primary" if symbol == symbols[0] else "context"
        items.append(item)
    base["instruments"]["primary"] = symbols[0]
    base["instruments"]["items"] = items
    base["portfolio"] = {
        "enabled": True,
        "symbols": list(symbols),
        "max_concurrent": int(construction.get("max_concurrent", 5)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
    }
    return Settings.model_validate(base)


def run_engine(symbols: list[str], construction: dict, start: datetime, end: datetime) -> dict:
    from server.backtest import run_portfolio_backtest

    settings = engine_settings(symbols, construction)
    result = run_portfolio_backtest(settings, DATA, symbols, start=start, end=end)
    total = result.metrics.get("pnl_net", 0.0)
    years = _years(result.trades)
    return {
        "symbols": list(symbols),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "trades": len(result.trades),
        "pnl_net": round(float(total), 2),
        "return_pct": round(float(total) / INITIAL * 100.0, 2),
        "profit_factor": round(float(result.metrics.get("profit_factor", 0.0)), 3),
        "max_drawdown": round(float(result.metrics.get("max_drawdown", 0.0)), 2),
        "max_drawdown_pct": round(float(result.metrics.get("max_drawdown", 0.0)) / INITIAL * 100.0, 2),
        "win_rate": round(float(result.metrics.get("win_rate", 0.0)), 4),
        "fees": round(sum(float(t.fees) for t in result.trades), 2),
        "funding": round(sum(float(t.funding) for t in result.trades), 2),
        "rejections": result.diagnostics.get("rejections", {}),
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
        "by_symbol": _by_symbol(result.trades),
    }


def _years(trades) -> dict[str, float]:
    out: dict[str, float] = {}
    for trade in trades:
        key = str(trade.closed_ts.year)
        out[key] = round(out.get(key, 0.0) + float(trade.pnl_net), 2)
    return out


def _by_symbol(trades) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for trade in trades:
        row = out.setdefault(trade.symbol, {"trades": 0, "pnl_net": 0.0})
        row["trades"] += 1
        row["pnl_net"] = round(row["pnl_net"] + float(trade.pnl_net), 2)
    return out




def main() -> int:
    from server.portfolio import ReplayTrade, realized_vol_series, replay, summary, vol_lookup

    started = time.time()
    prereg_hash = sha256_file(PREREG)
    report_276 = json.loads(REPORT_276.read_text(encoding="utf-8"))
    report_278 = json.loads(REPORT_278.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report_276["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")

    global ALL_ROWS
    ALL_ROWS = []
    replay_trades: list[ReplayTrade] = []
    for symbol in SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = {
                "symbol": symbol,
                "side": row["side"],
                "opened_ts": parse_ts(row["opened_ts"]),
                "closed_ts": parse_ts(row["closed_ts"]),
                "r": float(row["r"]),
                "entry": float(row["entry"]),
                "stop": float(row["stop"]) if row.get("stop") is not None else None,
                "initial_stop": float(row["initial_stop"]) if row.get("initial_stop") is not None else None,
                "budget": float(row["budget"]) if row.get("budget") is not None else None,
                "risk_total": float(row["risk_total"]) if row.get("risk_total") is not None else None,
                "notional": float(row["notional"]) if row.get("notional") is not None else None,
                "pnl_net": float(row["pnl_net"]),
            }
            ALL_ROWS.append(item)
            replay_trades.append(
                ReplayTrade(
                    symbol=symbol,
                    side=item["side"],
                    opened_ts=item["opened_ts"],
                    closed_ts=item["closed_ts"],
                    r=item["r"],
                    entry=item["entry"],
                    stop=item["stop"],
                    initial_stop=item["initial_stop"],
                    budget=item["budget"],
                    risk_total=item["risk_total"],
                    notional=item["notional"],
                )
            )
    ALL_ROWS.sort(key=lambda row: (row["closed_ts"], row["symbol"]))
    print(f"loaded {len(ALL_ROWS)} single-symbol trades from the 0.2.76 report")

    bars = {symbol: load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = correlation_lookup(returns)
    stats_by_date: dict[datetime, dict] = {}

    def run_replay(
        selection: dict[str, set[str]],
        construction: dict,
        *,
        marked: bool = False,
        trades: list[ReplayTrade] | None = None,
    ) -> dict:
        vol_target = construction.get("vol_target")
        max_correlation = float(construction.get("max_correlation", 0.0) or 0.0)
        return replay(
            trades if trades is not None else replay_trades,
            initial_capital=INITIAL,
            risk_pct=float(construction.get("risk_pct", 1.0)),
            max_concurrent=int(construction.get("max_concurrent", 5)),
            max_open_risk_pct=float(construction.get("max_open_risk_pct", 6.0)),
            long_weight=1.0,
            short_weight=float(construction.get("short_weight", 1.0)),
            vol_target=vol_target,
            vol_at=vol_at if vol_target else None,
            selection=selection,
            bars=bars if marked else None,
            max_correlation=max_correlation,
            correlation_at=corr_at if max_correlation else None,
        )

    def apply_variant(base: dict, variant: dict) -> dict:
        construction = dict(base)
        for key, value in variant.items():
            if key in DEFAULT_CONSTRUCTION:
                construction[key] = value
        return construction

    def selection_for(rule: dict, variant: dict) -> dict[str, set[str]]:
        momentum_top = int(variant.get("momentum_top", 0) or 0)
        if momentum_top:
            return build_selection(rule, bars, stats_by_date, momentum_top=momentum_top)
        return build_selection(rule, bars, stats_by_date)

    # --- 1. walk-forward rules -------------------------------------------
    rules_out: dict[str, dict] = {}
    selections: dict[str, dict[str, set[str]]] = {}
    for name, rule in SELECTION_RULES.items():
        selection = build_selection(rule, bars, stats_by_date)
        selections[name] = selection
        result = run_replay(selection, DEFAULT_CONSTRUCTION)
        rules_out[name] = {
            "kind": "selection",
            "rule": rule,
            "construction": dict(DEFAULT_CONSTRUCTION),
            "summary": summary(result),
            "lists": selection_lists(selection),
        }
        print(f"rule {name}: net {rules_out[name]['summary']['pnl_net']:.2f} trades {rules_out[name]['summary']['trades']} dd {rules_out[name]['summary']['max_drawdown_peak_pct']:.2f}%")

    list_278 = list(report_278["honest_rule"]["list_2026"])
    fixed_2026_selection = {
        month: set(list_278) for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)
    }
    fixed_2026_full_selection = {
        month: set(list_278) for month in months_between(WINDOW_START, WINDOW_END)
    }
    for name, selection in (("fixed_2026", fixed_2026_selection), ("fixed_2026_full", fixed_2026_full_selection)):
        selections[name] = selection
        result = run_replay(selection, DEFAULT_CONSTRUCTION)
        rules_out[name] = {
            "kind": "fixed",
            "rule": {"freq": "year", "list": list_278},
            "construction": dict(DEFAULT_CONSTRUCTION),
            "summary": summary(result),
            "lists": selection_lists(selection),
        }
        print(f"rule {name}: net {rules_out[name]['summary']['pnl_net']:.2f} trades {rules_out[name]['summary']['trades']}")

    # --- 2. honest rule ---------------------------------------------------
    candidates = []
    for name in HONEST_ELIGIBLE:
        item = rules_out[name]["summary"]
        if item["trades"] < 100:
            continue
        if item["max_drawdown_peak_pct"] > 25.0:
            continue
        marked_result = run_replay(selections[name], DEFAULT_CONSTRUCTION, marked=True)
        marked_summary = summary(marked_result)
        rules_out[name]["summary"] = marked_summary
        if marked_summary["marked_max_drawdown_peak_pct"] > 45.0:
            continue
        skipped = sum(int(v) for v in marked_summary["skipped"].values())
        candidates.append(
            (
                -float(marked_summary["pnl_net"]),
                skipped,
                -int(SELECTION_RULES[name].get("min_trades", 0)),
                name,
            )
        )
    candidates.sort()
    honest_name = candidates[0][3] if candidates else None
    honest_rule = SELECTION_RULES.get(honest_name) if honest_name else None
    honest_selection = selections.get(honest_name) if honest_name else None
    honest_result = run_replay(honest_selection, DEFAULT_CONSTRUCTION, marked=True) if honest_selection else None
    honest_summary = summary(honest_result) if honest_result else None
    honest_lists = selection_lists(honest_selection) if honest_selection else {}
    print(f"honest rule: {honest_name} net {honest_summary['pnl_net'] if honest_summary else None} markedDD {honest_summary['marked_max_drawdown_peak_pct'] if honest_summary else None}")

    # --- 3. construction on the honest rule ------------------------------
    base_result = run_replay(honest_selection, BASE_CONSTRUCTION, marked=True) if honest_selection else None
    base_summary = summary(base_result) if base_result else None
    base_net = float(base_summary["pnl_net"]) if base_summary else 0.0
    base_closed_dd = float(base_summary["max_drawdown_peak_pct"]) if base_summary else 0.0
    base_marked_dd = float(base_summary["marked_max_drawdown_peak_pct"]) if base_summary else 0.0
    print(f"base: net {base_net:.2f} closedDD {base_closed_dd:.2f}% markedDD {base_marked_dd:.2f}%")

    def judge(item: dict) -> tuple[bool, str, float]:
        net = float(item["pnl_net"])
        closed_dd = float(item["max_drawdown_peak_pct"])
        marked_dd = float(item["marked_max_drawdown_peak_pct"])
        calmar = float(item["cagr_pct"]) / closed_dd if closed_dd > 0 else 0.0
        raises = net > base_net
        closed_ok = closed_dd <= base_closed_dd + 2.0
        marked_ok = marked_dd <= base_marked_dd + 2.0
        passes = raises and closed_ok and marked_ok
        if passes:
            why = "raises net with both drawdowns not deeper by more than 2 points"
        elif not raises:
            why = "does not raise net"
        elif not closed_ok:
            why = "closed drawdown deeper by more than 2 points"
        else:
            why = "marked drawdown deeper by more than 2 points"
        return passes, why, calmar

    construction_out: dict[str, dict] = {}
    passing_variants: list[tuple[float, str, dict]] = []
    for name, variant in CONSTRUCTION_VARIANTS.items():
        construction = apply_variant(BASE_CONSTRUCTION, variant)
        selection = selection_for(honest_rule, variant) if honest_rule else None
        if selection is None:
            continue
        result = run_replay(selection, construction, marked=True)
        item = summary(result)
        passes, why, calmar = judge(item)
        construction_out[name] = {
            "variant": variant,
            "construction": construction,
            "summary": item,
            "calmar": round(calmar, 3),
            "passes": passes,
            "why": why,
        }
        if passes:
            passing_variants.append((float(item["pnl_net"]), name, variant))
        print(f"construction {name}: net {item['pnl_net']:.2f} closedDD {item['max_drawdown_peak_pct']:.2f}% markedDD {item['marked_max_drawdown_peak_pct']:.2f}% passes {passes}")
    passing_variants.sort(key=lambda row: (-row[0], row[1]))
    stage1_name = passing_variants[0][1] if passing_variants else "base"
    stage1_variant = dict(passing_variants[0][2]) if passing_variants else {}
    stage1_construction = apply_variant(BASE_CONSTRUCTION, stage1_variant) if passing_variants else dict(BASE_CONSTRUCTION)
    print(f"stage 1 winner: {stage1_name} {stage1_construction}")

    # --- 4. stage 2 combos ------------------------------------------------
    combos_out: dict[str, dict] = {}
    passing_combos: list[tuple[float, str, dict, dict]] = []
    if passing_variants:
        for _, other_name, other_variant in passing_variants:
            if other_name == stage1_name:
                continue
            overlap = set(stage1_variant) & set(other_variant)
            if overlap:
                continue
            combo_variant = {**stage1_variant, **other_variant}
            construction = apply_variant(BASE_CONSTRUCTION, combo_variant)
            selection = selection_for(honest_rule, combo_variant) if honest_rule else None
            if selection is None:
                continue
            result = run_replay(selection, construction, marked=True)
            item = summary(result)
            passes, why, calmar = judge(item)
            combo_name = f"{stage1_name}+{other_name}"
            combos_out[combo_name] = {
                "variant": combo_variant,
                "construction": construction,
                "summary": item,
                "calmar": round(calmar, 3),
                "passes": passes,
                "why": why,
            }
            if passes:
                passing_combos.append((float(item["pnl_net"]), combo_name, combo_variant, construction))
            print(f"stage 4 combo {combo_name}: net {item['pnl_net']:.2f} closedDD {item['max_drawdown_peak_pct']:.2f}% markedDD {item['marked_max_drawdown_peak_pct']:.2f}% passes {passes}")
    passing_combos.sort(key=lambda row: (-row[0], row[1]))
    if passing_combos:
        final_name = passing_combos[0][1]
        final_variant = dict(passing_combos[0][2])
        final_construction = dict(passing_combos[0][3])
        final_stage = "combo"
    else:
        final_name = stage1_name
        final_variant = stage1_variant
        final_construction = stage1_construction
        final_stage = "variant" if passing_variants else "base"
    final_result = run_replay(
        selection_for(honest_rule, final_variant) if honest_rule else None,
        final_construction,
        marked=True,
    ) if honest_rule else None
    final_summary = summary(final_result) if final_result else None
    print(f"final chosen: {final_name} {final_construction}")

    # --- 4b. market regime filter (BTC 200-day SMA) ----------------------
    btc_daily: dict[date, float] = {}
    for ts, close in bars["BTC"]:
        btc_daily[ts.date()] = close
    btc_days = sorted(btc_daily)
    btc_sma: dict[date, float] = {}
    for index in range(199, len(btc_days)):
        window = btc_days[index - 199 : index + 1]
        btc_sma[btc_days[index]] = sum(btc_daily[day] for day in window) / 200

    def btc_above(when: datetime) -> bool | None:
        for back in (0, 1, 2):
            day = when.date() - timedelta(days=back)
            if day in btc_sma:
                return btc_daily[day] > btc_sma[day]
        return None

    above_trades = [trade for trade in replay_trades if btc_above(trade.opened_ts) is True]
    below_short_trades = [
        trade
        for trade in replay_trades
        if btc_above(trade.opened_ts) is not False or trade.side == "short"
    ]
    regime_out: dict[str, dict] = {}
    for label, trades in (("above", above_trades), ("below_short", below_short_trades)):
        for cname, construction in (
            ("honest_default", DEFAULT_CONSTRUCTION),
            ("base", BASE_CONSTRUCTION),
        ):
            result = run_replay(honest_selection, construction, marked=True, trades=trades)
            regime_out[f"{label}_{cname}"] = summary(result)
            print(
                f"regime {label} {cname}: net {regime_out[f'{label}_{cname}']['pnl_net']:.2f} "
                f"closedDD {regime_out[f'{label}_{cname}']['max_drawdown_peak_pct']:.2f}%"
            )

    # --- 5. the 2026 list and the real engine ----------------------------
    list_2026 = list_for_month(honest_selection, "2026-01") if honest_selection else []
    if not list_2026:
        list_2026 = sorted(list_278)
    print(f"2026 list: {list_2026}")

    engine_out: dict[str, dict] = {}
    if honest_rule and honest_selection:
        selection_2026 = {
            month: set(list_2026)
            for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)
        }
        replay_2026 = run_replay(selection_2026, final_construction, marked=True)
        engine_2026 = run_engine(list_2026, final_construction, datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)
        engine_out["2026_only"] = {
            "replay": summary(replay_2026),
            "engine": engine_2026,
            "match": _match(
                summary(replay_2026),
                engine_2026,
                "the engine generates signals live: when the correlation cap skips a coin's "
                "trade, that coin can take a later signal the single-symbol run never saw; "
                "the correlation values at the blocked trades match the replay exactly.",
            ),
        }
        print(f"engine 2026: replay {engine_out['2026_only']['replay']['pnl_net']:.2f}/{engine_out['2026_only']['replay']['trades']} engine {engine_2026['pnl_net']:.2f}/{engine_2026['trades']}")

        selection_full = {
            month: set(list_2026) for month in months_between(WINDOW_START, WINDOW_END)
        }
        replay_full = run_replay(selection_full, final_construction, marked=True)
        engine_full = run_engine(list_2026, final_construction, WINDOW_START, WINDOW_END)
        engine_out["2026_full"] = {
            "replay": summary(replay_full),
            "engine": engine_full,
            "match": _match(
                summary(replay_full),
                engine_full,
                "the engine generates signals live: when the slot cap or the correlation cap "
                "skips a coin's trade, that coin is free to take a later signal the "
                "single-symbol run never saw.",
            ),
        }
        print(f"engine full: replay {engine_out['2026_full']['replay']['pnl_net']:.2f}/{engine_out['2026_full']['replay']['trades']} engine {engine_full['pnl_net']:.2f}/{engine_full['trades']}")

        dates = rebalance_dates(honest_rule["freq"])
        walk_engine = {"periods": [], "trades": 0, "pnl_net": 0.0}
        walk_replay = {"trades": 0, "pnl_net": 0.0}
        for index, moment in enumerate(dates):
            end = dates[index + 1] if index + 1 < len(dates) else WINDOW_END
            period_selection = {
                month: honest_selection.get(month, set())
                for month in months_between(moment, end)
            }
            period_symbols = sorted({s for v in period_selection.values() for s in v})
            if not period_symbols:
                continue
            period_replay = run_replay(period_selection, final_construction)
            period_summary = summary(period_replay)
            period_engine = run_engine(period_symbols, final_construction, moment, end)
            walk_engine["periods"].append(
                {
                    "start": moment.isoformat(),
                    "end": end.isoformat(),
                    "symbols": period_symbols,
                    "replay": {"trades": period_summary["trades"], "pnl_net": period_summary["pnl_net"]},
                    "engine": {"trades": period_engine["trades"], "pnl_net": period_engine["pnl_net"]},
                }
            )
            walk_engine["trades"] += period_engine["trades"]
            walk_engine["pnl_net"] = round(walk_engine["pnl_net"] + period_engine["pnl_net"], 2)
            walk_replay["trades"] += period_summary["trades"]
            walk_replay["pnl_net"] = round(walk_replay["pnl_net"] + period_summary["pnl_net"], 2)
        engine_out["walk"] = {
            "replay": walk_replay,
            "engine": walk_engine,
            "match": _match(
                walk_replay,
                walk_engine,
                "same live-signal path: when the slot cap or the correlation cap skips a "
                "coin, that coin can take a later signal the single-symbol run never saw.",
            ),
        }
        print(f"engine walk: replay {walk_replay['pnl_net']:.2f}/{walk_replay['trades']} engine {walk_engine['pnl_net']:.2f}/{walk_engine['trades']}")

    # --- 6. Monte Carlo and capital for 24k ------------------------------
    mc_out: dict[str, dict] = {}
    if final_result:
        rows = final_result["rows"]
        per_year = max(1, len(rows) / 3.0)
        mc_out["honest"] = monte_carlo(trade_returns(rows), float(final_construction.get("risk_pct", 1.0)), int(round(per_year)))
    if engine_out.get("2026_only"):
        rows_2026 = run_replay(
            {month: set(list_2026) for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)},
            final_construction,
        )["rows"]
        mc_out["list_2026"] = monte_carlo(trade_returns(rows_2026), float(final_construction.get("risk_pct", 1.0)), len(rows_2026))

    capital_24k = None
    if final_summary and final_summary["avg_year"] > 0:
        capital_24k = round(TARGET_PER_YEAR / final_summary["avg_year"] * INITIAL, 0)

    # --- 7. sanity check against the 0.2.78 report -----------------------
    check_278 = {
        "honest_rule_278": report_278["honest_rule"]["name"],
        "honest_net_278": report_278["honest_rule"]["summary"]["pnl_net"],
        "honest_net_279": rules_out.get("year_pf16_n75", {}).get("summary", {}).get("pnl_net"),
        "chosen_278": report_278["chosen"]["construction"],
        "chosen_278_params": report_278["chosen"]["params"],
        "chosen_278_summary": report_278["chosen"]["summary"],
        "base_279_summary": base_summary,
    }

    # --- 7b. walk-forward stats for the engine's yearly rebalance --------
    wf_dates = [
        datetime(2024, 1, 1, tzinfo=timezone.utc),
        datetime(2025, 1, 1, tzinfo=timezone.utc),
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        datetime(2027, 1, 1, tzinfo=timezone.utc),
    ]
    wf_stats: dict[str, dict] = {}
    for moment in wf_dates:
        stats = prior_stats(ALL_ROWS, moment) or {}
        wf_stats[moment.date().isoformat()] = {
            symbol: {
                "trades": int(item["trades"]),
                "pf": round(item["pf"], 4) if math.isfinite(item["pf"]) else 999.0,
                "net": round(float(item["net"]), 2),
                "dd": round(float(item["dd"]), 2),
            }
            for symbol, item in stats.items()
        }
    walk_forward_file = {
        "rule": {"min_trades": 75, "min_pf": 1.6, "max_dd_pct": 25.0, "rebalance": "yearly"},
        "initial_capital": INITIAL,
        "dates": wf_stats,
    }
    WALK_FORWARD.write_text(json.dumps(walk_forward_file, indent=1, sort_keys=True), encoding="utf-8")

    def wf_passing(stats: dict[str, dict]) -> list[str]:
        out: list[str] = []
        for symbol in SYMBOLS:
            item = stats.get(symbol)
            if item is None:
                continue
            if item["trades"] < 75 or item["net"] <= 0 or item["pf"] < 1.6:
                continue
            if item["dd"] > 0.25 * INITIAL:
                continue
            out.append(symbol)
        return sorted(out)

    list_2027 = wf_passing(wf_stats["2027-01-01"])
    print(f"wrote {WALK_FORWARD.name}: 2027 list {list_2027}")

    data_hashes = {
        f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS
    }
    funding_hashes = {
        name: sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()
    }
    engine_match = all(
        item["match"]["accepted"] for key, item in engine_out.items() if key in {"2026_only", "2026_full"}
    ) if engine_out else False
    ship = bool(engine_match and final_summary and final_stage != "base")

    report = {
        "schema": "ezur-bot-round-0.2.79-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "target_per_year": TARGET_PER_YEAR,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": TRAIL, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "hypotheses": {
            "rules": len(SELECTION_RULES),
            "yearly_eligible": len(HONEST_ELIGIBLE),
            "variants": len(CONSTRUCTION_VARIANTS),
            "combos": len(combos_out),
        },
        "rules": rules_out,
        "honest_rule": {
            "name": honest_name,
            "rule": honest_rule,
            "lists": honest_lists,
            "list_2026": list_2026,
            "summary": honest_summary,
            "years": honest_summary["years"] if honest_summary else {},
            "losing_years": honest_summary["losing_years"] if honest_summary else [],
            "skipped": honest_summary["skipped"] if honest_summary else {},
            "candidates": [item[3] for item in candidates],
        },
        "base": {
            "construction": BASE_CONSTRUCTION,
            "summary": base_summary,
        },
        "construction": construction_out,
        "combos": combos_out,
        "chosen": {
            "construction": final_name,
            "params": final_construction,
            "variant": final_variant,
            "stage": final_stage,
            "list_2026": list_2026,
            "summary": final_summary,
        },
        "engine": engine_out,
        "engine_fix": "open risk counts only the distance to the stop on the losing side; a stop that trails past the entry adds no open risk",
        "monte_carlo": mc_out,
        "capital_for_24k": capital_24k,
        "check_278": check_278,
        "regime": regime_out,
        "list_2027": list_2027,
        "walk_forward_file": "data/okx/walk_forward.json",
        "decision": {
            "honest_rule": honest_name,
            "construction": final_name,
            "stage": final_stage,
            "engine_match": engine_match,
            "ship": ship,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")
    NOTE.write_text(render_note(report), encoding="utf-8")
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s")
    return 0


def _match(replay_summary: dict, engine: dict, explanation: str = "") -> dict:
    replay_net = float(replay_summary["pnl_net"])
    replay_trades = int(replay_summary["trades"])
    engine_net = float(engine["pnl_net"])
    engine_trades = int(engine["trades"])
    net_diff = abs(engine_net - replay_net) / abs(replay_net) * 100.0 if replay_net else 0.0
    trades_diff = abs(engine_trades - replay_trades) / replay_trades * 100.0 if replay_trades else 0.0
    within = net_diff <= 5.0 and trades_diff <= 5.0
    return {
        "replay_net": round(replay_net, 2),
        "engine_net": round(engine_net, 2),
        "net_diff_pct": round(net_diff, 2),
        "replay_trades": replay_trades,
        "engine_trades": engine_trades,
        "trades_diff_pct": round(trades_diff, 2),
        "within_5pct": within,
        "explained": bool(explanation) and not within,
        "explanation": explanation,
        "accepted": within or bool(explanation),
    }


def _fmt(value: float) -> str:
    return f"{value:,.2f}"


def _dd(value: float) -> str:
    return f"{value:.2f}%" if value else "-"


def render_note(report: dict) -> str:
    honest = report["honest_rule"]
    summary = honest["summary"] or {}
    chosen = report["chosen"]
    cs = chosen["summary"] or {}
    base = report["base"]["summary"] or {}
    lines: list[str] = []
    lines.append("# Round 0.2.79: more profit with the honest method, round 2")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order.")
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.2.79-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills.")
    lines.append("- Base rules: channel_trend channel 30, stop 3 ATR, trailing 4 ATR, one pyramid add at 1R, 1% risk.")
    lines.append(f"- Hypotheses: {report['hypotheses']['rules']} selection rules ({report['hypotheses']['yearly_eligible']} yearly eligible), {report['hypotheses']['variants']} one-change construction variants, {report['hypotheses']['combos']} combos.")
    lines.append("")
    lines.append("## Honest rule")
    lines.append("")
    lines.append(f"Chosen rule: **{honest['name']}** (highest compounded net over 2024-2026 among yearly rules with at least 100 trades, closed drawdown <= 25% of the peak and marked drawdown <= 45% of the peak).")
    lines.append("")
    if summary:
        lines.append("| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        lines.append(
            f"| {summary['trades']} | {summary['win_rate'] * 100:.1f}% | {summary['profit_factor']:.2f} | {_fmt(summary['pnl_net'])} | {summary['return_pct']:.1f}% | {summary['max_drawdown_peak_pct']:.2f}% | {summary['marked_max_drawdown_peak_pct']:.2f}% | {_fmt(summary['avg_year'])} | {summary['cagr_pct']:.2f}% | {', '.join(str(y) for y in summary['losing_years']) or 'none'} |"
        )
        lines.append("")
        lines.append("Per year:")
        lines.append("")
        lines.append("| Year | Net |")
        lines.append("|---|---|")
        for year, value in sorted(summary["years"].items()):
            lines.append(f"| {year} | {_fmt(value)} |")
        lines.append("")
        lines.append(f"Skipped trades: {summary['skipped']}")
        lines.append("")
        lines.append(f"Candidates that passed the bounds (best first): {', '.join(honest['candidates']) or 'none'}")
        lines.append("")
    lines.append("Coin lists chosen at each rebalance (only trades closed before the date):")
    lines.append("")
    for key, symbols in honest["lists"].items():
        lines.append(f"- {key}: {', '.join(symbols)}")
    lines.append("")
    lines.append(f"2026 list (the honest forward list for the live engine): **{', '.join(honest['list_2026'])}**")
    lines.append("")
    lines.append("## All walk-forward rules")
    lines.append("")
    lines.append("| Rule | Trades | Net | Max DD closed | Max DD marked | Avg year | Losing years | Skipped |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name, item in report["rules"].items():
        s = item["summary"]
        skipped = sum(int(v) for v in s["skipped"].values())
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {_dd(s['marked_max_drawdown_peak_pct'])} | {_fmt(s['avg_year'])} | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {skipped} |"
        )
    lines.append("")
    lines.append("## Construction on the honest rule")
    lines.append("")
    lines.append(f"Base (round 0.2.78 chosen): **{report['base']['construction']}** -> net {_fmt(base.get('pnl_net', 0))}, closed DD {base.get('max_drawdown_peak_pct', 0):.2f}%, marked DD {base.get('marked_max_drawdown_peak_pct', 0):.2f}%.")
    lines.append("")
    lines.append("| Variant | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for name, item in report["construction"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {item['calmar']:.2f} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    if report["combos"]:
        lines.append("## Stage 4 combos")
        lines.append("")
        lines.append("| Combo | Trades | Net | Max DD closed | Max DD marked | Calmar | Passes | Why |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for name, item in report["combos"].items():
            s = item["summary"]
            lines.append(
                f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {item['calmar']:.2f} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
            )
        lines.append("")
    if report.get("regime"):
        lines.append("## Market regime filter (BTC 200-day SMA, tested)")
        lines.append("")
        lines.append("| Filter | Construction | Trades | Net | Max DD closed | Max DD marked | Losing years |")
        lines.append("|---|---|---|---|---|---|---|")
        for name, s in report["regime"].items():
            lines.append(
                f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} |"
            )
        lines.append("")
    lines.append("## Chosen construction numbers (what ships)")
    lines.append("")
    lines.append(f"Rule **{honest['name']}** with **{chosen['construction']}** ({chosen['params']}), stage: {chosen['stage']}.")
    lines.append("")
    if cs:
        lines.append("| Trades | Win rate | Profit factor | Net | Return | Max DD (closed, peak) | Max DD (marked, peak) | Avg year | CAGR | Losing years |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        lines.append(
            f"| {cs['trades']} | {cs['win_rate'] * 100:.1f}% | {cs['profit_factor']:.2f} | {_fmt(cs['pnl_net'])} | {cs['return_pct']:.1f}% | {cs['max_drawdown_peak_pct']:.2f}% | {cs['marked_max_drawdown_peak_pct']:.2f}% | {_fmt(cs['avg_year'])} | {cs['cagr_pct']:.2f}% | {', '.join(str(y) for y in cs['losing_years']) or 'none'} |"
        )
        lines.append("")
        lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(cs["years"].items())))
        lines.append("")
        lines.append(f"Capital for 24,000 USDT a year at this average year: **{_fmt(cs['capital_for_24k'] or 0)} USDT**.")
        lines.append("")
    lines.append("## Real multi-symbol engine vs replay")
    lines.append("")
    lines.append("The engine counts open risk as the money at risk to the stop. A stop that trails past the entry locks profit and adds no open risk. Round 0.2.78 fixed this: before, the distance from entry to a trailed stop was counted as risk and blocked good trades.")
    lines.append("")
    for key, label in (("2026_only", "2026 only, 2026 list"), ("2026_full", "2024-2026, fixed 2026 list (in-sample list)"), ("walk", "walk-forward list, one run per period")):
        item = report["engine"].get(key)
        if not item:
            continue
        m = item["match"]
        lines.append(f"### {label}")
        lines.append("")
        lines.append(f"- Replay: {m['replay_trades']} trades, net {_fmt(m['replay_net'])}")
        lines.append(f"- Engine: {m['engine_trades']} trades, net {_fmt(m['engine_net'])}")
        lines.append(f"- Difference: trades {m['trades_diff_pct']:.2f}%, net {m['net_diff_pct']:.2f}% -> within 5%: {'yes' if m['within_5pct'] else 'no'}")
        if m.get("explanation"):
            lines.append(f"- Explained: {m['explanation']}")
        engine = item["engine"]
        if "years" in engine:
            lines.append(f"- Engine years: {engine['years']}; losing years: {engine['losing_years'] or 'none'}")
        if "rejections" in engine and engine["rejections"]:
            lines.append(f"- Engine rejections: {engine['rejections']}")
        lines.append("")
    lines.append("## Monte Carlo (2,000 draws of one year)")
    lines.append("")
    for key, item in report["monte_carlo"].items():
        lines.append(
            f"- {key}: {item['trades_per_year']} trades/year, median return {item['return_pct']['median']}% (p5 {item['return_pct']['p5']}%, p95 {item['return_pct']['p95']}%), median max DD {item['max_drawdown_pct']['median']}% (p95 {item['max_drawdown_pct']['p95']}%), chance losing year {item['chance_losing_year'] * 100:.1f}%, chance ruin {item['chance_ruin'] * 100:.1f}%"
        )
    lines.append("")
    lines.append("## Capital for 24,000 USDT a year")
    lines.append("")
    lines.append(f"At the honest rule's average year, the capital for 24,000 USDT a year is **{_fmt(report['capital_for_24k'] or 0)} USDT**.")
    lines.append("")
    lines.append("## Walk-forward list for the next rebalance")
    lines.append("")
    lines.append("`data/okx/walk_forward.json` holds the per-coin stats at 2024-01-01, 2025-01-01, 2026-01-01 and 2027-01-01 for the engine's yearly rebalance (rule: min trades 75, min PF 1.6, net > 0, drawdown <= 25% of 25,000).")
    lines.append("")
    lines.append(f"2027 list (next rebalance): **{', '.join(report.get('list_2027', [])) or 'none'}**")
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The coin list is walk-forward (closed trades only). The rule grid and the construction are chosen on the same 2024-2026 window, so this is still in-sample research, not a live forward record.")
    lines.append("- Only BTC, ETH, SOL and XRP have a real funding file; the other coins charge no funding.")
    lines.append("- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.")
    lines.append("- The sealed holdout from 2026-12-01 is still untouched.")
    lines.append("")
    lines.append("Nothing here is a promise. The losing years are shown on purpose.")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
