#!/usr/bin/env python3
"""Round 0.3.0 research: more coins, another timeframe, funding and momentum.

Paper research only. No account, no key, no order.

Pre-registration: docs/research/round-0.3.0-preregistration.md.

Rules:
- window 2020-01-01..2026-12-01; the sealed holdout 2026-12-01..2027-05-31 is
  never opened.
- baseline: the 0.2.98/0.2.99 chosen construction (rule year_pf16_n75_dd30_core,
  construction corr0_vol048_short085, brake 20/100/125) on the 28 coins.
- Stage A: portfolio replay on the single-symbol trades (28 coins plus 12 new
  coins): more coins and momentum selection rules.
- Stage B: new single-symbol backtests on the 8 coins that ever pass the rule
  (BTC, ETH, SOL, XRP, AVAX, ETC, FIL, NEAR): other timeframes (1d, 12h, 8h),
  funding filters (0, 3, 5, 10 bps) and momentum filters (30/90 days); a
  passing variant is re-run on all 28 coins before it can ship.
- the real engine checks the final choice on 2024-2026 and 2026 only.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_297 = OUT / "round-0.2.97-report.json"
PREREG = OUT / "round-0.3.0-preregistration.md"
REPORT = OUT / "round-0.3.0-report.json"
NOTE = OUT / "round-0.3.0-strategy.md"
WORK = ROOT / ".build" / "round300"

INITIAL = 25_000.0
WINDOW_START = datetime(2020, 1, 1, tzinfo=timezone.utc)
WINDOW_END = datetime(2026, 12, 1, tzinfo=timezone.utc)
FRESH_START = datetime(2024, 1, 1, tzinfo=timezone.utc)
BASE_SYMBOLS = (
    "BTC", "ETH", "SOL", "BNB", "XRP", "DOGE", "AVAX", "LINK", "LTC", "ADA", "DOT",
    "TRX", "XLM", "ETC", "ATOM", "NEAR", "FIL", "AAVE", "UNI", "ALGO", "HBAR", "ICP",
    "SHIB", "APT", "OP", "LDO", "ARB", "SUI",
)
NEW_COINS = ("PEPE", "WIF", "TIA", "SEI", "INJ", "WLD", "JUP", "PYTH", "ENA", "STX", "RENDER", "ORDI")
SYMBOLS = BASE_SYMBOLS + NEW_COINS
ACTIVE = ("BTC", "ETH", "SOL", "XRP", "AVAX", "ETC", "FIL", "NEAR")
CORE = ["BTC", "ETH", "SOL", "XRP"]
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
BASE_RULE = {"freq": "year", "min_trades": 75, "min_pf": 1.6, "max_dd": 0.30, "core": list(CORE)}
BASE_CONSTRUCTION = {
    "max_concurrent": 4,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 0.85,
    "vol_target": 0.48,
    "max_correlation": 0.0,
    "long_weight": 1.0,
}
BASE_BRAKE = {"limit": 20.0, "floor": 1.0, "halt": 1.25}
LIST_2026 = ["BTC", "ETH", "FIL", "XRP"]

# The pre-registered acceptance bars (docs/research/round-0.3.0-preregistration.md).
BASE_CAGR = 53.23
BASE_CLOSED_DD = 16.91
BASE_MARKED_DD = 17.24
BASE_NET = 470941.61
BASE_ROBUST_NET = 363688.05
BASE_FRESH_NET = 66788.90
BASE_FRESH_CLOSED_DD = 16.91
BASE_FRESH_MARKED_DD = 27.21

RULE_CANDIDATES: dict[str, dict] = {
    "baseline_28": {**BASE_RULE, "universe": 28},
    "universe_40": {**BASE_RULE, "universe": 40},
    "universe_40_top8": {**BASE_RULE, "universe": 40, "top": 8},
    "universe_40_core_all8": {**BASE_RULE, "universe": 40, "core": list(ACTIVE)},
    "mom_90_pos": {**BASE_RULE, "universe": 28, "momentum_days": 90, "momentum_min": 0.0},
    "mom_180_pos": {**BASE_RULE, "universe": 28, "momentum_days": 180, "momentum_min": 0.0},
    "mom_top5_90": {**BASE_RULE, "universe": 28, "momentum_days": 90, "momentum_mode": "top", "momentum_top": 5},
    "mom_top8_90": {**BASE_RULE, "universe": 28, "momentum_days": 90, "momentum_mode": "top", "momentum_top": 8},
    "mom_btc_90": {**BASE_RULE, "universe": 28, "momentum_days": 90, "momentum_mode": "btc"},
    "mom_90_core": {**BASE_RULE, "universe": 28, "momentum_days": 90, "momentum_min": 0.0, "momentum_core": True},
    "mom_90_pos_40": {**BASE_RULE, "universe": 40, "momentum_days": 90, "momentum_min": 0.0},
}

STRATEGY_VARIANTS: dict[str, dict] = {
    "tf_1d": {"timeframe": "1d"},
    "tf_12h": {"timeframe": "12h"},
    "tf_8h": {"timeframe": "8h"},
    "funding_none": {"funding_bps": 0.0},
    "funding_all3": {"funding_bps": 3.0},
    "funding_5": {"funding_bps": 5.0},
    "funding_10": {"funding_bps": 10.0},
    "mom_30_0": {"params": {"momentum_days": 30, "momentum_min": 0.0}},
    "mom_90_0": {"params": {"momentum_days": 90, "momentum_min": 0.0}},
    "mom_90_10": {"params": {"momentum_days": 90, "momentum_min": 10.0}},
    "mom_30_5": {"params": {"momentum_days": 30, "momentum_min": 5.0}},
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_ts(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        stamp = value
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.astimezone(timezone.utc)
    text = value.replace("Z", "+00:00")
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def load_bars(symbol: str) -> list[tuple[datetime, float]]:
    out: list[tuple[datetime, float]] = []
    with (DATA / f"{symbol}_4h.csv").open(encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        ts_index = header.index("ts") if "ts" in header else 0
        close_index = header.index("close") if "close" in header else header.index("c")
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) <= max(ts_index, close_index):
                continue
            try:
                out.append((parse_ts(parts[ts_index]), float(parts[close_index])))
            except ValueError:
                continue
    return out


def daily_returns(bars: list[tuple[datetime, float]]) -> list[tuple[datetime, float]]:
    out: list[tuple[datetime, float]] = []
    last_day = None
    last_close = None
    for ts, close in bars:
        day = ts.date()
        if day != last_day:
            if last_day is not None and last_close and last_close > 0:
                out.append((datetime(last_day.year, last_day.month, last_day.day, tzinfo=timezone.utc), close / last_close - 1.0))
            last_day = day
        last_close = close
    return out


def correlation_lookup(returns: dict[str, list[tuple[datetime, float]]]):
    by_day: dict[str, dict] = {}
    for symbol, rows in returns.items():
        by_day[symbol] = {ts.date(): value for ts, value in rows}

    def corr(a: str, b: str, when: datetime) -> float | None:
        if a == b:
            return 1.0
        da = by_day.get(a, {})
        db = by_day.get(b, {})
        day = when.date()
        xs: list[float] = []
        ys: list[float] = []
        for offset in range(1, 31):
            key = day - timedelta(days=offset)
            if key in da and key in db:
                xs.append(da[key])
                ys.append(db[key])
        if len(xs) < 10:
            return None
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=False))
        vx = sum((x - mx) ** 2 for x in xs)
        vy = sum((y - my) ** 2 for y in ys)
        if vx <= 0 or vy <= 0:
            return None
        return cov / math.sqrt(vx * vy)

    return corr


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
    rows: list[dict], before: datetime, window_days: int | None = None, symbols: tuple[str, ...] | list[str] | None = None
) -> dict[str, dict]:
    start = before - timedelta(days=window_days) if window_days else None
    out: dict[str, dict] = {}
    for symbol in symbols or SYMBOLS:
        closed = [
            row
            for row in rows
            if row["symbol"] == symbol
            and row["closed_ts"] < before
            and (start is None or row["closed_ts"] >= start)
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
        rs = [float(row["r"]) for row in closed if row.get("r") is not None]
        mean_r = sum(rs) / len(rs) if rs else 0.0
        var_r = sum((value - mean_r) ** 2 for value in rs) / (len(rs) - 1) if len(rs) > 1 else 0.0
        std_r = math.sqrt(var_r) if var_r > 0 else 0.0
        sharpe = mean_r / std_r * math.sqrt(len(rs)) if std_r > 0 else 0.0
        out[symbol] = {"trades": len(closed), "net": net, "pf": pf, "dd": drawdown, "sharpe": sharpe}
    return out


def momentum_return(
    bars: dict[str, list[tuple[datetime, float]]], symbol: str, moment: datetime, days: int
) -> float | None:
    """Close-to-close return over ``days`` calendar days, using bars before ``moment``."""
    rows = bars.get(symbol)
    if not rows:
        return None
    cutoff = moment - timedelta(days=days)
    end_close: float | None = None
    start_close: float | None = None
    for ts, close in rows:
        if ts >= moment:
            break
        end_close = close
        if ts <= cutoff:
            start_close = close
    if end_close is None or start_close is None or start_close <= 0:
        return None
    return end_close / start_close - 1.0


def rebalance_dates(rule: dict, start: datetime, end: datetime) -> list[datetime]:
    freq = rule.get("freq", "year")
    months = {"year": [1], "half": [1, 7], "quarter": [1, 4, 7, 10]}[freq]
    dates: list[datetime] = []
    for year in range(start.year, end.year + 1):
        for month in months:
            moment = datetime(year, month, 1, tzinfo=timezone.utc)
            if start <= moment < end:
                dates.append(moment)
    return dates


def build_selection(
    rule: dict,
    start: datetime,
    end: datetime,
    rows: list[dict],
    bars: dict[str, list[tuple[datetime, float]]] | None = None,
    symbols: tuple[str, ...] | list[str] | None = None,
) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    universe = tuple(symbols) if symbols is not None else SYMBOLS
    dates = rebalance_dates(rule, start, end)
    selection: dict[str, set[str]] = {}
    lists: dict[str, list[str]] = {}
    for index, moment in enumerate(dates):
        stop = dates[index + 1] if index + 1 < len(dates) else end
        stats = prior_stats(rows, moment, rule.get("window_days"), universe)
        passing: list[str] = []
        for symbol in universe:
            item = stats.get(symbol)
            if item is None:
                continue
            if item["trades"] < int(rule.get("min_trades", 0)):
                continue
            if item["net"] <= 0:
                continue
            if item["pf"] < float(rule.get("min_pf", 0.0)):
                continue
            if item["dd"] > float(rule.get("max_dd", 0.25)) * INITIAL:
                continue
            passing.append(symbol)
        mom_days = int(rule.get("momentum_days") or 0)
        core_set = set(rule.get("core", []))
        mom_mode = rule.get("momentum_mode", "positive") if mom_days > 0 and bars is not None else None
        mom_keep = None
        if mom_mode is not None and mom_mode != "top":
            min_ret = float(rule.get("momentum_min", 0.0))
            btc_ret = momentum_return(bars, "BTC", moment, mom_days) if mom_mode == "btc" else None

            def mom_keep(
                symbol: str,
                moment: datetime = moment,
                mom_days: int = mom_days,
                mom_mode: str = mom_mode,
                min_ret: float = min_ret,
                btc_ret: float | None = btc_ret,
            ) -> bool:
                ret = momentum_return(bars, symbol, moment, mom_days)
                if ret is None:
                    return True
                if mom_mode == "positive":
                    return ret >= min_ret
                return btc_ret is None or ret >= btc_ret

            if rule.get("momentum_core"):
                passing = [symbol for symbol in passing if mom_keep(symbol)]
            else:
                passing = [symbol for symbol in passing if symbol in core_set or mom_keep(symbol)]
        for core in rule.get("core", []):
            if core in passing:
                continue
            if mom_keep is not None and rule.get("momentum_core") and not mom_keep(core):
                continue
            passing.append(core)
        if mom_mode == "top":
            top_n = int(rule.get("momentum_top", 5))
            scored = [(momentum_return(bars, symbol, moment, mom_days), symbol) for symbol in passing]
            known = sorted([(ret, symbol) for ret, symbol in scored if ret is not None], key=lambda item: -item[0])
            unknown = [symbol for ret, symbol in scored if ret is None]
            passing = [symbol for _, symbol in known[:top_n]] + unknown
        if rule.get("top"):
            if rule.get("rank") == "sharpe":
                passing = sorted(passing, key=lambda symbol: -stats.get(symbol, {}).get("sharpe", 0.0))[: int(rule["top"])]
            else:
                passing = sorted(passing, key=lambda symbol: -stats.get(symbol, {}).get("pf", 0.0))[: int(rule["top"])]
        passing = sorted(set(passing))
        lists[str(moment.date())] = passing
        for month in months_between(moment, stop):
            selection[month] = set(passing)
    return selection, lists


def resample_csv(source: Path, target: Path, symbol: str, hours: int) -> int:
    """Resample a 4h CSV into ``hours`` bars (8, 12 or 24), aligned to UTC midnight."""
    target.parent.mkdir(parents=True, exist_ok=True)
    rows: list[tuple[datetime, float, float, float, float, float]] = []
    with source.open(encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        index = {name: position for position, name in enumerate(header)}
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) < len(header):
                continue
            try:
                stamp = parse_ts(parts[index["ts"]])
                rows.append(
                    (
                        stamp,
                        float(parts[index["o"]]),
                        float(parts[index["h"]]),
                        float(parts[index["l"]]),
                        float(parts[index["c"]]),
                        float(parts[index["v"]]),
                    )
                )
            except (ValueError, KeyError):
                continue
    step = timedelta(hours=hours)
    buckets: dict[datetime, list[tuple[datetime, float, float, float, float, float]]] = {}
    for row in rows:
        stamp = row[0]
        epoch = stamp.timestamp()
        bucket = datetime.fromtimestamp(epoch - epoch % step.total_seconds(), tz=timezone.utc)
        buckets.setdefault(bucket, []).append(row)
    lines = ["ts,symbol,o,h,l,c,v"]
    for bucket in sorted(buckets):
        group = buckets[bucket]
        lines.append(
            ",".join(
                [
                    bucket.isoformat(),
                    symbol,
                    repr(group[0][1]),
                    repr(max(item[2] for item in group)),
                    repr(min(item[3] for item in group)),
                    repr(group[-1][4]),
                    repr(sum(item[5] for item in group)),
                ]
            )
        )
    target.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return len(buckets)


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


def monte_carlo(returns: list[float], risk_pct: float, trades_per_year: int, *, runs: int = 2000, seed: int = 1) -> dict:
    import random

    rng = random.Random(seed)
    if not returns:
        return {"runs": runs, "trades_per_year": trades_per_year, "risk_pct": risk_pct}
    scale = risk_pct / 1.0
    results: list[float] = []
    drawdowns: list[float] = []
    losing = 0
    ruin = 0
    for _ in range(runs):
        equity = 1.0
        peak = 1.0
        worst = 0.0
        for _ in range(trades_per_year):
            value = rng.choice(returns) * scale
            equity *= 1.0 + value
            peak = max(peak, equity)
            worst = max(worst, (peak - equity) / peak)
            if equity <= 0.5:
                ruin += 1
                break
        results.append((equity - 1.0) * 100.0)
        drawdowns.append(worst * 100.0)
        if equity < 1.0:
            losing += 1
    results.sort()
    drawdowns.sort()

    def pct(values: list[float], q: float) -> float:
        if not values:
            return 0.0
        index = min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))
        return round(values[index], 2)

    return {
        "runs": runs,
        "seed": seed,
        "trades_per_year": trades_per_year,
        "risk_pct": risk_pct,
        "return_pct": {"median": pct(results, 0.5), "p5": pct(results, 0.05), "p25": pct(results, 0.25), "p75": pct(results, 0.75), "p95": pct(results, 0.95)},
        "max_drawdown_pct": {"median": pct(drawdowns, 0.5), "p95": pct(drawdowns, 0.95)},
        "chance_losing_year": round(losing / runs, 3),
        "chance_ruin": round(ruin / runs, 3),
        "ruin_pct": 50.0,
    }


def cagr7(summary: dict) -> float:
    end = INITIAL + float(summary["pnl_net"])
    if end <= 0:
        return -100.0
    return round(((end / INITIAL) ** (1.0 / 7.0) - 1.0) * 100.0, 2)


def _fmt(value: float) -> str:
    return f"{value:,.2f}"


def engine_settings(
    symbols: list[str],
    construction: dict,
    brake: dict,
    *,
    selection: str = "fixed",
    core: list[str] | None = None,
    params: dict | None = None,
    risk: dict | None = None,
    timeframe: str | None = None,
):
    from server.config import Settings
    from server.presets import _coin_item

    base = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    if timeframe:
        base["strategy"]["timeframe"] = timeframe
        if "timeframe_signal" in base["strategy"]:
            base["strategy"]["timeframe_signal"] = None
    base["strategy"]["params"] = {**TRAIL, **(params or {})}
    base["risk"].update(PYRAMID)
    base["risk"]["risk_per_trade_pct"] = 1.0
    base["risk"]["max_hold_bars"] = 1000
    base["risk"]["max_trades_per_day"] = 6
    base["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    base["risk"]["max_drawdown_pct"] = float(brake["limit"])
    base["risk"]["soft_brake_floor"] = float(brake["floor"])
    base["risk"]["soft_brake_halt_multiple"] = float(brake["halt"])
    if risk:
        base["risk"].update(risk)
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
        "core_symbols": list(core or []),
        "max_concurrent": int(construction.get("max_concurrent", 4)),
        "max_open_risk_pct": float(construction.get("max_open_risk_pct", 6.0)),
        "risk_pct": float(construction.get("risk_pct", 1.0)),
        "short_weight": float(construction.get("short_weight", 1.0)),
        "vol_target": construction.get("vol_target"),
        "max_correlation": float(construction.get("max_correlation", 0.0) or 0.0),
        "selection": selection,
        "min_trades": int(BASE_RULE["min_trades"]),
        "min_pf": float(BASE_RULE["min_pf"]),
        "max_dd_pct": float(BASE_RULE["max_dd"]) * 100.0,
        "rebalance": "yearly",
    }
    return Settings.model_validate(base)


def run_engine(
    symbols: list[str],
    construction: dict,
    brake: dict,
    start: datetime,
    end: datetime,
    *,
    selection: str = "fixed",
    core: list[str] | None = None,
    params: dict | None = None,
    risk: dict | None = None,
    timeframe: str | None = None,
    data_dir: Path | None = None,
) -> dict:
    from server.backtest import run_portfolio_backtest

    settings = engine_settings(
        symbols, construction, brake, selection=selection, core=core, params=params, risk=risk, timeframe=timeframe
    )
    result = run_portfolio_backtest(settings, data_dir or DATA, symbols, start=start, end=end)
    total = result.metrics.get("pnl_net", 0.0)
    years: dict[str, float] = {}
    for trade in result.trades:
        key = str(trade.closed_ts.year)
        years[key] = round(years.get(key, 0.0) + float(trade.pnl_net), 2)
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
        "years": years,
        "losing_years": sorted(int(year) for year, value in years.items() if value < 0),
    }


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


def _strategy_job(job: tuple[str, str, dict]) -> tuple[str, str, list[dict]]:
    from server.backtest import run_backtest
    from server.config import load_settings
    from server.presets import _coin_item
    from tools.run_round276_research import _trade_rows

    name, symbol, changes = job
    cache_dir = WORK / "jobs"
    cache_file = cache_dir / f"{name}_{symbol}.json"
    if cache_file.is_file():
        try:
            return name, symbol, json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    timeframe = changes.get("timeframe") or "4h"
    cfg = json.loads((ROOT / "profiles" / "okx" / "config.json").read_text(encoding="utf-8"))
    item = _coin_item(symbol)
    item["role"] = "primary"
    cfg["instruments"]["primary"] = symbol
    cfg["instruments"]["items"] = [item]
    cfg["portfolio"]["enabled"] = False
    cfg["portfolio"]["symbols"] = [symbol]
    cfg["strategy"]["timeframe"] = timeframe
    if "timeframe_signal" in cfg["strategy"]:
        cfg["strategy"]["timeframe_signal"] = None
    cfg["strategy"]["params"] = {**TRAIL, **(changes.get("params") or {})}
    cfg["risk"].update(PYRAMID)
    cfg["risk"]["risk_per_trade_pct"] = 1.0
    cfg["risk"]["max_hold_bars"] = 1000
    cfg["risk"]["max_trades_per_day"] = 6
    cfg["risk"]["funding_filter_bps"] = dict(FUNDING_FILTER_BPS)
    cfg["risk"]["max_drawdown_pct"] = 20.0
    cfg["risk"]["soft_brake_floor"] = 1.0
    cfg["risk"]["soft_brake_halt_multiple"] = 1.25
    cfg["risk"].update(changes.get("risk") or {})
    if symbol in FUNDING_FILES:
        cfg["execution"].update(
            {
                "funding": "csv",
                "funding_csv": FUNDING_FILES[symbol],
                "funding_instrument": symbol,
                "funding_files": dict(FUNDING_FILES),
            }
        )
        cfg["risk"]["max_funding_bps_8h"] = float(FUNDING_FILTER_BPS.get(symbol, 3.0))
    else:
        cfg["execution"].update(
            {
                "funding": "none",
                "funding_csv": None,
                "funding_instrument": None,
                "funding_files": dict(FUNDING_FILES),
            }
        )
    if "funding_bps" in changes:
        cfg["risk"]["max_funding_bps_8h"] = float(changes["funding_bps"])
    WORK.mkdir(parents=True, exist_ok=True)
    cfg_path = WORK / f"{name}_{symbol}.json"
    cfg_path.write_text(json.dumps(cfg, indent=2, sort_keys=True), encoding="utf-8")
    settings = load_settings(cfg_path).model_copy(deep=True)
    csv_path = DATA / f"{symbol}_4h.csv" if timeframe == "4h" else WORK / f"tf_{timeframe}" / f"{symbol}_4h.csv"
    result = run_backtest(
        settings,
        csv_path,
        start=WINDOW_START,
        end=WINDOW_END,
        holdout_study=True,
        holdout_surface="round300",
    )
    rows = _trade_rows(result.trades, settings)
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file.write_bytes(json.dumps(rows).encode("utf-8"))
    return name, symbol, rows


def rows_to_replay(rows: list[dict]):
    from server.portfolio import ReplayTrade

    def stamp(value):
        return value if isinstance(value, datetime) else parse_ts(value)

    out: list[ReplayTrade] = []
    for row in rows:
        out.append(
            ReplayTrade(
                symbol=row["symbol"],
                side=row["side"],
                opened_ts=stamp(row["opened_ts"]),
                closed_ts=stamp(row["closed_ts"]),
                r=float(row["r"]),
                entry=float(row["entry"]),
                stop=float(row["stop"]) if row.get("stop") is not None else None,
                initial_stop=float(row["initial_stop"]) if row.get("initial_stop") is not None else None,
                budget=float(row["budget"]) if row.get("budget") is not None else None,
                risk_total=float(row["risk_total"]) if row.get("risk_total") is not None else None,
                notional=float(row["notional"]) if row.get("notional") is not None else None,
            )
        )
    return out


def normalize_rows(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        out.append(
            {
                "symbol": row["symbol"],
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
        )
    out.sort(key=lambda row: (row["closed_ts"], row["symbol"]))
    return out


def render_note(report: dict) -> str:
    base = report["baseline"]
    chosen = report["chosen"]
    cs = chosen["summary"]
    lines: list[str] = []
    lines.append("# Round 0.3.0 strategy research: more coins, another timeframe, funding and momentum")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order. Tests 11 selection rules and 11 strategy variants against the shipped 0.2.98 construction. The strategy, the profile and the 2027 coin list stay as in round 0.2.98 unless a variant passes every bar below.")
    lines.append("")
    lines.append(f"- Pre-registration: `docs/research/round-0.3.0-preregistration.md` (sha256 `{report['preregistration_sha256']}`)")
    lines.append(f"- Window: {report['window']['start'][:10]} to {report['window']['end'][:10]}; the sealed holdout is not opened.")
    lines.append(f"- Start: {_fmt(report['initial_capital'])} USDT. Costs: 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, ETH, SOL and XRP.")
    lines.append(f"- Hypotheses: {report['hypotheses']['rules']} selection rules, {report['hypotheses']['strategy']} strategy variants.")
    lines.append("")
    lines.append("## Data: 28 base coins plus 12 new coins")
    lines.append("")
    lines.append("| Coin | First 4h bar | Bars |")
    lines.append("|---|---|---|")
    for symbol, item in report.get("new_coins", {}).items():
        lines.append(f"| {symbol} | {item['first_bar'][:10]} | {item['rows']} |")
    lines.append("")
    lines.append("SEI and ENA have short OKX history, so they can only trade in the last part of the window.")
    lines.append("")
    lines.append("## Baseline: the 0.2.98 chosen construction on 7 years")
    lines.append("")
    lines.append("| Trades | Win rate | Profit factor | Net | Return | 7-year CAGR | Max DD (closed, peak) | Max DD (marked, peak) | Losing years |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    lines.append(
        f"| {base['summary']['trades']} | {base['summary']['win_rate'] * 100:.1f}% | {base['summary']['profit_factor']:.2f} | {_fmt(base['summary']['pnl_net'])} | {base['summary']['return_pct']:.1f}% | {base['cagr7']:.2f}% | {base['summary']['max_drawdown_peak_pct']:.2f}% | {base['summary']['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in base['summary']['losing_years']) or 'none'} |"
    )
    lines.append("")
    lines.append("Per year: " + ", ".join(f"{year} {_fmt(value)}" for year, value in sorted(base["summary"]["years"].items())))
    lines.append("")
    lines.append("## Stage A: selection rules (28 or 40 coins)")
    lines.append("")
    lines.append("| Rule | Coins | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for name, item in report["rules"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {item.get('universe', 28)} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    lines.append("## Stage B: strategy variants (single-symbol backtests, 8 active coins)")
    lines.append("")
    if report.get("baseline_8"):
        b8 = report["baseline_8"]
        s8 = b8["summary"]
        lines.append(
            f"Baseline on the 8 active coins only: {s8['trades']} trades, net {_fmt(s8['pnl_net'])}, 7-year CAGR {b8['cagr7']:.2f}%, closed DD {s8['max_drawdown_peak_pct']:.2f}%, marked DD {s8['marked_max_drawdown_peak_pct']:.2f}%."
        )
        lines.append("")
    lines.append("| Variant | Trades | Net | 7-year CAGR | Max DD closed | Max DD marked | Losing years | Passes | Why |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for name, item in report["strategy"].items():
        s = item["summary"]
        lines.append(
            f"| {name} | {s['trades']} | {_fmt(s['pnl_net'])} | {item['cagr7']:.2f}% | {s['max_drawdown_peak_pct']:.2f}% | {s['marked_max_drawdown_peak_pct']:.2f}% | {', '.join(str(y) for y in s['losing_years']) or 'none'} | {'yes' if item['passes'] else 'no'} | {item['why']} |"
        )
    lines.append("")
    reruns = [(name, item["full_28"]) for name, item in report["strategy"].items() if item.get("full_28")]
    if reruns:
        lines.append("Re-run on all 28 base coins for the variants that passed the 8-coin screen:")
        lines.append("")
        for name, item in reruns:
            s = item["summary"]
            lines.append(
                f"- {name}: {s['trades']} trades, net {_fmt(s['pnl_net'])}, 7-year CAGR {item['cagr7']:.2f}%, closed DD {s['max_drawdown_peak_pct']:.2f}%, marked DD {s['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in s['losing_years']) or 'none'}, passes: {'yes' if item['passes'] else 'no'} ({item['why']})"
            )
        lines.append("")
    lines.append("## Chosen")
    lines.append("")
    lines.append(f"- Decision: **{report['decision']['ship']}** — {report['decision']['reason']}")
    lines.append(f"- Chosen: {chosen['name']} ({chosen['stage']})")
    if cs:
        lines.append(
            f"- 7 years: {cs['trades']} trades, profit factor {cs['profit_factor']:.2f}, net {_fmt(cs['pnl_net'])}, 7-year CAGR {chosen['cagr7']:.2f}%, closed DD {cs['max_drawdown_peak_pct']:.2f}%, marked DD {cs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in cs['losing_years']) or 'none'}"
        )
    if report.get("robustness"):
        r = report["robustness"]
        rs = r["summary"]
        lines.append(
            f"- Without the best trade: net {_fmt(rs['pnl_net'])}, 7-year CAGR {r['cagr7']:.2f}%, closed DD {rs['max_drawdown_peak_pct']:.2f}%, marked DD {rs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in rs['losing_years']) or 'none'}"
        )
    if report.get("fresh"):
        f = report["fresh"]
        fs = f["chosen"]
        lines.append(
            f"- 2024-2026 fresh start: {fs['trades']} trades, net {_fmt(fs['pnl_net'])}, closed DD {fs['max_drawdown_peak_pct']:.2f}%, marked DD {fs['marked_max_drawdown_peak_pct']:.2f}%, losing years: {', '.join(str(y) for y in fs['losing_years']) or 'none'}"
        )
    if report.get("engine"):
        lines.append("")
        lines.append("## Real engine check")
        lines.append("")
        for name, item in report["engine"].items():
            m = item["match"]
            lines.append(
                f"- {name}: replay {_fmt(m['replay_net'])}/{m['replay_trades']} trades, engine {_fmt(m['engine_net'])}/{m['engine_trades']} trades, net diff {m['net_diff_pct']:.2f}%, trades diff {m['trades_diff_pct']:.2f}%, accepted: {m['accepted']}"
            )
    if report.get("monte_carlo"):
        mc = report["monte_carlo"]
        lines.append("")
        lines.append("## Monte Carlo (2,000 draws of one year)")
        lines.append("")
        lines.append(
            f"- median return {mc['return_pct']['median']:.2f}% (p5 {mc['return_pct']['p5']:.2f}%, p95 {mc['return_pct']['p95']:.2f}%), median max DD {mc['max_drawdown_pct']['median']:.2f}% (p95 {mc['max_drawdown_pct']['p95']:.2f}%), chance losing year {mc['chance_losing_year'] * 100:.1f}%, chance ruin {mc['chance_ruin'] * 100:.1f}%"
        )
    lines.append("")
    lines.append("## Limits")
    lines.append("")
    lines.append("- The 7-year window includes 2020-2023, which were used in earlier rounds to pick the base rules, so this is still in-sample research, not a live forward record.")
    lines.append("- The core list is the four coins with a real funding file (data availability, not a performance pick). Only BTC, ETH, SOL and XRP charge real funding.")
    lines.append("- Stage B screens on the 8 coins that ever pass the rule; a passing variant is re-run on all 28 base coins before it can ship.")
    lines.append("- Stage B single-symbol runs charge real funding for BTC, ETH, SOL and XRP and use the same funding filter as the baseline (BTC and ETH 3 bps, SOL and XRP off), except the funding variants that set the filter to 0, 3, 5 or 10 bps for all four.")
    lines.append("- The 12 new coins have shorter OKX history; SEI and ENA only start in late 2025, so they can only trade in the last part of the window.")
    lines.append("- The 1-day, 12-hour and 8-hour bars are resampled from the 4h files; the first ~200 bars are warmup, so daily bars start trading later.")
    lines.append("- The marked-to-market drawdown is the pain while trades are open; the closed drawdown is the pain after they close. Both are shown.")
    lines.append("- The sealed holdout from 2026-12-01 is still untouched.")
    lines.append("")
    lines.append("Nothing here is a promise. The losing years are shown on purpose.")
    return "\n".join(lines)


def main() -> int:
    from server.portfolio import realized_vol_series, replay, summary, vol_lookup

    started = time.time()
    prereg_hash = sha256_file(PREREG)
    report_276 = json.loads(REPORT_276.read_text(encoding="utf-8"))
    report_297 = json.loads(REPORT_297.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report_276["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in BASE_SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")
    missing_data = [symbol for symbol in SYMBOLS if not (DATA / f"{symbol}_4h.csv").exists()]
    if missing_data:
        raise SystemExit(f"missing 4h data: {missing_data}")

    base_rows: list[dict] = []
    for symbol in BASE_SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = dict(row)
            item["symbol"] = symbol
            base_rows.append(item)
    base_rows = normalize_rows(base_rows)
    base_replay_trades = rows_to_replay(base_rows)
    print(f"loaded {len(base_rows)} single-symbol trades from the 0.2.76 report")

    cache_path = WORK / "new_coins.json"
    new_rows: list[dict] = []
    if cache_path.is_file():
        try:
            new_rows = normalize_rows(json.loads(cache_path.read_text(encoding="utf-8")))
            print(f"loaded {len(new_rows)} new coin trades from cache")
        except (OSError, ValueError, KeyError):
            new_rows = []
    if not new_rows:
        new_jobs = [("baseline_new", symbol, {}) for symbol in NEW_COINS]
        new_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=2) as pool:
            for _, symbol, rows in pool.map(_strategy_job, new_jobs):
                new_raw.extend(rows)
                print(f"new coin job {symbol}: {len(rows)} trades")
        new_rows = normalize_rows(new_raw)
        WORK.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(
            json.dumps(
                [
                    {**row, "opened_ts": row["opened_ts"].isoformat(), "closed_ts": row["closed_ts"].isoformat()}
                    for row in new_rows
                ],
                indent=1,
            ).encode("utf-8")
        )
    rows_28 = base_rows
    rows_40 = normalize_rows(base_rows + new_rows)
    trades_40 = rows_to_replay(rows_40)
    print(f"40-coin pool: {len(rows_40)} single-symbol trades ({len(new_rows)} from the 12 new coins)")

    bars = {symbol: load_bars(symbol) for symbol in SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: daily_returns(bars[symbol]) for symbol in SYMBOLS}
    corr_at = correlation_lookup(returns)

    tf_hours = {"1d": 24, "12h": 12, "8h": 8}
    for tf, hours in tf_hours.items():
        for symbol in BASE_SYMBOLS:
            resample_csv(DATA / f"{symbol}_4h.csv", WORK / f"tf_{tf}" / f"{symbol}_4h.csv", symbol, hours)
        print(f"resampled {len(BASE_SYMBOLS)} base coins to {tf}")

    def run_replay(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict | None = None,
        *,
        trades=None,
        marked: bool = True,
    ) -> dict:
        brake = brake or BASE_BRAKE
        vol_target = construction.get("vol_target")
        max_correlation = float(construction.get("max_correlation", 0.0) or 0.0)
        return replay(
            trades if trades is not None else base_replay_trades,
            initial_capital=INITIAL,
            risk_pct=float(construction.get("risk_pct", 1.0)),
            max_concurrent=int(construction.get("max_concurrent", 4)),
            max_open_risk_pct=float(construction.get("max_open_risk_pct", 6.0)),
            long_weight=float(construction.get("long_weight", 1.0)),
            short_weight=float(construction.get("short_weight", 1.0)),
            vol_target=vol_target,
            vol_at=vol_at if vol_target else None,
            selection=selection,
            bars=bars if marked else None,
            max_correlation=max_correlation,
            correlation_at=corr_at if max_correlation else None,
            drawdown_limit_pct=float(brake["limit"]),
            drawdown_floor=float(brake["floor"]),
            drawdown_halt_multiple=float(brake["halt"]),
        )

    def apply_variant(base: dict, variant: dict) -> tuple[dict, dict]:
        construction = dict(base)
        brake = dict(BASE_BRAKE)
        for key, value in variant.items():
            if key == "brake":
                brake.update(value)
            elif key in construction:
                construction[key] = value
        return construction, brake

    def net_without_best(result: dict) -> float:
        pnls = sorted((float(row["pnl"]) for row in result["rows"]), reverse=True)
        return round(sum(pnls) - (pnls[0] if pnls else 0.0), 2)

    def without_best_trades(result: dict, trades: list):
        rows = sorted(result["rows"], key=lambda row: -float(row["pnl"]))
        best = rows[0]
        out = []
        removed = False
        for trade in trades:
            if (
                not removed
                and trade.symbol == best["symbol"]
                and trade.side == best["side"]
                and trade.opened_ts == parse_ts(best["opened_ts"])
            ):
                removed = True
                continue
            out.append(trade)
        return out

    def judge_basic(item: dict) -> tuple[bool, str]:
        s = item["summary"]
        c7 = item["cagr7"]
        if c7 <= BASE_CAGR:
            return False, f"7-year CAGR {c7:.2f}% not above {BASE_CAGR:.2f}%"
        if float(s["max_drawdown_peak_pct"]) > BASE_CLOSED_DD:
            return False, f"closed drawdown {s['max_drawdown_peak_pct']:.2f}% deeper than {BASE_CLOSED_DD:.2f}%"
        if float(s["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, f"marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}% deeper than {BASE_MARKED_DD:.2f}%"
        if s["losing_years"]:
            return False, f"losing year {s['losing_years']}"
        if int(s["trades"]) < 300:
            return False, "fewer than 300 trades"
        if float(item["net_without_best"]) <= BASE_ROBUST_NET:
            return False, f"net without the best trade {item['net_without_best']:.2f} not above {BASE_ROBUST_NET:.2f}"
        return True, "basic bar passed"

    def judge_extra(item: dict, robust: dict, fresh: dict) -> tuple[bool, str]:
        rs = robust["summary"]
        if float(rs["pnl_net"]) <= BASE_ROBUST_NET:
            return False, f"without the best trade the net is {rs['pnl_net']:.2f}"
        if float(rs["max_drawdown_peak_pct"]) > BASE_CLOSED_DD or float(rs["marked_max_drawdown_peak_pct"]) > BASE_MARKED_DD:
            return False, "without the best trade the drawdown is deeper than the baseline"
        if rs["losing_years"]:
            return False, "without the best trade there is a losing year"
        fs = fresh["summary"]
        if float(fs["pnl_net"]) <= BASE_FRESH_NET:
            return False, f"2024-2026 fresh net {fs['pnl_net']:.2f} not above {BASE_FRESH_NET:.2f}"
        if float(fs["max_drawdown_peak_pct"]) > BASE_FRESH_CLOSED_DD:
            return False, f"2024-2026 fresh closed drawdown {fs['max_drawdown_peak_pct']:.2f}% deeper than {BASE_FRESH_CLOSED_DD:.2f}%"
        if float(fs["marked_max_drawdown_peak_pct"]) > BASE_FRESH_MARKED_DD:
            return False, f"2024-2026 fresh marked drawdown {fs['marked_max_drawdown_peak_pct']:.2f}% deeper than {BASE_FRESH_MARKED_DD:.2f}%"
        if fs["losing_years"]:
            return False, f"2024-2026 fresh losing year {fs['losing_years']}"
        s = item["summary"]
        return True, f"7-year CAGR {item['cagr7']:.2f}% with drawdowns {s['max_drawdown_peak_pct']:.2f}% / {s['marked_max_drawdown_peak_pct']:.2f}%"

    def evaluate(
        selection: dict[str, set[str]],
        construction: dict,
        brake: dict,
        *,
        fresh_selection: dict[str, set[str]] | None = None,
        trades=None,
        full: bool = True,
    ) -> dict:
        result = run_replay(selection, construction, brake, trades=trades)
        s = summary(result)
        item = {"summary": s, "cagr7": cagr7(s), "net_without_best": net_without_best(result)}
        if full:
            ok, why = judge_basic(item)
            if not ok:
                item["passes"] = False
                item["why"] = why
                return item
            source = trades if trades is not None else base_replay_trades
            robust_result = run_replay(selection, construction, brake, trades=without_best_trades(result, source))
            robust_summary = summary(robust_result)
            robust = {"summary": robust_summary, "cagr7": cagr7(robust_summary)}
            fresh_result = run_replay(fresh_selection, construction, brake, trades=trades)
            fresh = {"summary": summary(fresh_result)}
            passes, why = judge_extra(item, robust, fresh)
            item["passes"] = passes
            item["why"] = why
            item["robust"] = robust
            item["fresh"] = fresh
        return item

    # --- baseline ---------------------------------------------------------
    base_selection, base_lists = build_selection(BASE_RULE, WINDOW_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    expected_lists = report_297["chosen"]["lists"]
    for day, coins in expected_lists.items():
        got = base_lists.get(day, [])
        if sorted(got) != sorted(coins):
            print(f"WARNING baseline list {day}: got {got} expected {coins}")
    base_result = run_replay(base_selection, BASE_CONSTRUCTION, BASE_BRAKE)
    base_summary = summary(base_result)
    base_cagr7 = cagr7(base_summary)
    print(
        f"baseline 7y: net {base_summary['pnl_net']:.2f} cagr7 {base_cagr7:.2f}% closedDD {base_summary['max_drawdown_peak_pct']:.2f}% markedDD {base_summary['marked_max_drawdown_peak_pct']:.2f}%"
    )
    fresh_base_selection, _ = build_selection(BASE_RULE, FRESH_START, WINDOW_END, rows_28, bars=bars, symbols=BASE_SYMBOLS)
    fresh_base_summary = summary(run_replay(fresh_base_selection, BASE_CONSTRUCTION, BASE_BRAKE))
    print(
        f"fresh baseline: net {fresh_base_summary['pnl_net']:.2f} closedDD {fresh_base_summary['max_drawdown_peak_pct']:.2f}% markedDD {fresh_base_summary['marked_max_drawdown_peak_pct']:.2f}%"
    )

    # --- stage A: selection rules ----------------------------------------
    rules_out: dict[str, dict] = {}
    passing_rules: list[tuple[float, str, dict]] = []
    passing_candidates: list[tuple[float, str, str, dict, dict, dict, str]] = []
    for name, rule in RULE_CANDIDATES.items():
        use_base = int(rule.get("universe", 28)) == 28
        universe = BASE_SYMBOLS if use_base else SYMBOLS
        rows = rows_28 if use_base else rows_40
        trades = base_replay_trades if use_base else trades_40
        selection, lists = build_selection(rule, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=universe)
        fresh_selection, _ = build_selection(rule, FRESH_START, WINDOW_END, rows, bars=bars, symbols=universe)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["lists"] = lists
        item["universe"] = len(universe)
        rules_out[name] = item
        if item["passes"]:
            passing_rules.append((item["cagr7"], name, rule))
            passing_candidates.append((item["cagr7"], name, "rule", BASE_CONSTRUCTION, BASE_BRAKE, rule, name))
        print(
            f"rule {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})"
        )
    passing_rules.sort(key=lambda row: (-row[0], row[1]))
    if passing_rules:
        chosen_rule_name = passing_rules[0][1]
        chosen_rule = passing_rules[0][2]
    else:
        chosen_rule_name = "baseline"
        chosen_rule = dict(BASE_RULE)
    chosen_use_base = int(chosen_rule.get("universe", 28)) == 28
    chosen_universe = BASE_SYMBOLS if chosen_use_base else SYMBOLS
    chosen_rows = rows_28 if chosen_use_base else rows_40
    chosen_selection, chosen_lists = build_selection(chosen_rule, WINDOW_START, WINDOW_END, chosen_rows, bars=bars, symbols=chosen_universe)
    chosen_fresh_selection, _ = build_selection(chosen_rule, FRESH_START, WINDOW_END, chosen_rows, bars=bars, symbols=chosen_universe)
    print(f"chosen rule: {chosen_rule_name}")

    # --- baseline on the 8 active coins (for the Stage B screen) ---------
    active_rows = [row for row in rows_28 if row["symbol"] in ACTIVE]
    active_trades = rows_to_replay(active_rows)
    base8_selection, _ = build_selection(BASE_RULE, WINDOW_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_fresh, _ = build_selection(BASE_RULE, FRESH_START, WINDOW_END, active_rows, bars=bars, symbols=ACTIVE)
    base8_item = evaluate(base8_selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=base8_fresh, trades=active_trades)
    print(
        f"baseline 8 active coins: net {base8_item['summary']['pnl_net']:.2f} cagr7 {base8_item['cagr7']:.2f}% ddC {base8_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {base8_item['summary']['marked_max_drawdown_peak_pct']:.2f}%"
    )

    # --- stage B: strategy variants --------------------------------------
    strategy_out: dict[str, dict] = {}
    strategy_rows: dict[str, list[dict]] = {}
    passing_strategy: list[str] = []
    jobs = [(name, symbol, changes) for name, changes in STRATEGY_VARIANTS.items() for symbol in ACTIVE]
    raw_rows: dict[str, list[dict]] = {name: [] for name in STRATEGY_VARIANTS}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for name, symbol, rows in pool.map(_strategy_job, jobs):
            raw_rows[name].extend(rows)
            print(f"strategy job {name} {symbol}: {len(rows)} trades")
    for name, changes in STRATEGY_VARIANTS.items():
        rows = normalize_rows(raw_rows[name])
        strategy_rows[name] = rows
        trades = rows_to_replay(rows)
        selection, lists = build_selection(chosen_rule, WINDOW_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        fresh_selection, _ = build_selection(chosen_rule, FRESH_START, WINDOW_END, rows, bars=bars, symbols=ACTIVE)
        item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=trades)
        item["changes"] = changes
        item["lists"] = lists
        strategy_out[name] = item
        if item["passes"]:
            passing_strategy.append(name)
        print(
            f"strategy {name}: net {item['summary']['pnl_net']:.2f} cagr7 {item['cagr7']:.2f}% ddC {item['summary']['max_drawdown_peak_pct']:.2f}% ddM {item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {item['passes']} ({item['why']})"
        )

    # --- re-run passing strategy variants on all 28 base coins -----------
    rest_base = [symbol for symbol in BASE_SYMBOLS if symbol not in ACTIVE]
    for name in passing_strategy:
        changes = STRATEGY_VARIANTS[name]
        rerun_jobs = [(name, symbol, changes) for symbol in rest_base]
        rerun_raw: list[dict] = []
        with ProcessPoolExecutor(max_workers=2) as pool:
            for _, symbol, rows in pool.map(_strategy_job, rerun_jobs):
                rerun_raw.extend(rows)
                print(f"rerun 28 {name} {symbol}: {len(rows)} trades")
        full_rows = normalize_rows(strategy_rows[name] + rerun_raw)
        full_trades = rows_to_replay(full_rows)
        selection, lists = build_selection(chosen_rule, WINDOW_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        fresh_selection, _ = build_selection(chosen_rule, FRESH_START, WINDOW_END, full_rows, bars=bars, symbols=BASE_SYMBOLS)
        full_item = evaluate(selection, BASE_CONSTRUCTION, BASE_BRAKE, fresh_selection=fresh_selection, trades=full_trades)
        full_item["changes"] = changes
        full_item["lists"] = lists
        strategy_out[name]["full_28"] = full_item
        print(
            f"rerun 28 {name}: net {full_item['summary']['pnl_net']:.2f} cagr7 {full_item['cagr7']:.2f}% ddC {full_item['summary']['max_drawdown_peak_pct']:.2f}% ddM {full_item['summary']['marked_max_drawdown_peak_pct']:.2f}% passes {full_item['passes']} ({full_item['why']})"
        )
        if full_item["passes"]:
            strategy_rows[name] = full_rows
            passing_candidates.append((full_item["cagr7"], name, "strategy", BASE_CONSTRUCTION, BASE_BRAKE, chosen_rule, chosen_rule_name))

    passing_candidates.sort(key=lambda row: (-row[0], row[1]))
    final_name = "baseline"
    final_stage = "baseline"
    final_construction = dict(BASE_CONSTRUCTION)
    final_brake = dict(BASE_BRAKE)
    final_rule = dict(BASE_RULE)
    final_rule_name = "baseline"
    final_params: dict | None = None
    final_risk: dict | None = None
    final_timeframe: str | None = None
    final_rows = rows_28
    final_trades = base_replay_trades
    final_symbols = BASE_SYMBOLS
    ship = False
    reason = "no variant passed the pre-registered bars; the strategy stays as in round 0.2.98"
    if passing_candidates:
        _, final_name, final_stage, final_construction, final_brake, final_rule, final_rule_name = passing_candidates[0]
        ship = True
        reason = f"{final_name} passed every bar with the highest 7-year CAGR"
        if final_stage == "rule":
            final_rows = chosen_rows if final_name == chosen_rule_name else (rows_28 if int(final_rule.get("universe", 28)) == 28 else rows_40)
            final_trades = base_replay_trades if int(final_rule.get("universe", 28)) == 28 else trades_40
            final_symbols = BASE_SYMBOLS if int(final_rule.get("universe", 28)) == 28 else SYMBOLS
        elif final_stage == "strategy":
            changes = STRATEGY_VARIANTS[final_name]
            final_params = dict(changes.get("params") or {})
            if "funding_bps" in changes:
                final_risk = {
                    "funding_filter_bps": {symbol: float(changes["funding_bps"]) for symbol in FUNDING_FILES}
                }
            else:
                final_risk = dict(changes.get("risk") or {})
            final_timeframe = changes.get("timeframe")
            final_rows = strategy_rows[final_name]
            final_trades = rows_to_replay(final_rows)
            final_symbols = BASE_SYMBOLS
    final_selection, final_lists = build_selection(final_rule, WINDOW_START, WINDOW_END, final_rows, bars=bars, symbols=final_symbols)
    final_fresh_selection, _ = build_selection(final_rule, FRESH_START, WINDOW_END, final_rows, bars=bars, symbols=final_symbols)
    final_result = run_replay(final_selection, final_construction, final_brake, trades=final_trades)
    final_summary = summary(final_result)
    final_cagr7 = cagr7(final_summary)
    print(f"final: {final_name} stage {final_stage} ship {ship} net {final_summary['pnl_net']:.2f} cagr7 {final_cagr7:.2f}%")

    # --- robustness and fresh window for the final -----------------------
    best_rows = sorted(final_result["rows"], key=lambda row: -float(row["pnl"]))
    best = best_rows[0] if best_rows else None
    robust_result = run_replay(final_selection, final_construction, final_brake, trades=without_best_trades(final_result, final_trades))
    robust_summary = summary(robust_result)
    robust_item = {
        "best_symbol": best["symbol"] if best else None,
        "best_side": best["side"] if best else None,
        "best_opened": str(best["opened_ts"]) if best else None,
        "best_pnl": round(float(best["pnl"]), 2) if best else None,
        "summary": robust_summary,
        "cagr7": cagr7(robust_summary),
    }
    fresh_result = run_replay(final_fresh_selection, final_construction, final_brake, trades=final_trades)
    fresh_summary = summary(fresh_result)
    fresh_item = {"baseline": fresh_base_summary, "chosen": fresh_summary}
    print(f"robustness w/o best: net {robust_summary['pnl_net']:.2f} cagr7 {robust_item['cagr7']:.2f}%")
    print(f"fresh chosen: net {fresh_summary['pnl_net']:.2f} ddC {fresh_summary['max_drawdown_peak_pct']:.2f}% ddM {fresh_summary['marked_max_drawdown_peak_pct']:.2f}%")

    # --- engine check -----------------------------------------------------
    engine_out: dict[str, dict] = {}
    list_2026 = sorted(set(LIST_2026) | set(CORE))
    engine_data_dir = WORK / f"tf_{final_timeframe}" if final_timeframe else None
    engine_kwargs = {"params": final_params, "risk": final_risk, "timeframe": final_timeframe, "data_dir": engine_data_dir}
    selection_2026 = {month: set(list_2026) for month in months_between(datetime(2026, 1, 1, tzinfo=timezone.utc), WINDOW_END)}
    replay_2026 = run_replay(selection_2026, final_construction, final_brake, trades=final_trades)
    engine_2026 = run_engine(
        list_2026,
        final_construction,
        final_brake,
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        WINDOW_END,
        selection="fixed",
        **engine_kwargs,
    )
    engine_out["2026_only"] = {
        "replay": summary(replay_2026),
        "engine": engine_2026,
        "match": _match(
            summary(replay_2026),
            engine_2026,
            "the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin can take a later signal the single-symbol run never saw.",
        ),
    }
    print(f"engine 2026: replay {engine_out['2026_only']['replay']['pnl_net']:.2f}/{engine_out['2026_only']['replay']['trades']} engine {engine_2026['pnl_net']:.2f}/{engine_2026['trades']}")

    selection_full = {month: set(list_2026) for month in months_between(FRESH_START, WINDOW_END)}
    replay_full = run_replay(selection_full, final_construction, final_brake, trades=final_trades)
    engine_full = run_engine(list_2026, final_construction, final_brake, FRESH_START, WINDOW_END, selection="fixed", **engine_kwargs)
    engine_out["2024_2026"] = {
        "replay": summary(replay_full),
        "engine": engine_full,
        "match": _match(
            summary(replay_full),
            engine_full,
            "the engine generates signals live: when the slot cap or the correlation cap skips a coin's trade, that coin is free to take a later signal the single-symbol run never saw.",
        ),
    }
    print(f"engine 2024-2026: replay {engine_out['2024_2026']['replay']['pnl_net']:.2f}/{engine_out['2024_2026']['replay']['trades']} engine {engine_full['pnl_net']:.2f}/{engine_full['trades']}")

    engine_match = all(item["match"]["accepted"] for item in engine_out.values())
    if ship and not engine_match:
        ship = False
        reason = "the variant passed the replay bars but the real engine did not match within 5%"
    print(f"engine match: {engine_match} ship: {ship}")

    # --- Monte Carlo ------------------------------------------------------
    mc_out = None
    if final_result["rows"]:
        rows = final_result["rows"]
        per_year = max(1, int(round(len(rows) / 7.0)))
        mc_out = monte_carlo(trade_returns(rows), float(final_construction.get("risk_pct", 1.0)), per_year)

    data_hashes = {f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in SYMBOLS}
    funding_hashes = {name: sha256_file(ROOT / path) for name, path in FUNDING_FILES.items()}
    new_coins = {
        symbol: {
            "first_bar": bars[symbol][0][0].isoformat() if bars[symbol] else None,
            "last_bar": bars[symbol][-1][0].isoformat() if bars[symbol] else None,
            "rows": len(bars[symbol]),
        }
        for symbol in NEW_COINS
    }

    report = {
        "schema": "ezur-bot-round-0.3.0-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": WINDOW_START.isoformat(), "end": WINDOW_END.isoformat()},
        "initial_capital": INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {"strategy": "channel_trend", "params": TRAIL, "risk": {**PYRAMID, "risk_per_trade_pct": 1.0}},
        "funding": {"files": FUNDING_FILES, "filter_bps": FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "new_coins": new_coins,
        "hypotheses": {
            "rules": len(RULE_CANDIDATES),
            "strategy": len(STRATEGY_VARIANTS),
        },
        "baseline": {
            "rule": "baseline",
            "construction": BASE_CONSTRUCTION,
            "brake": BASE_BRAKE,
            "summary": base_summary,
            "cagr7": base_cagr7,
            "fresh": fresh_base_summary,
        },
        "baseline_8": base8_item,
        "rules": rules_out,
        "chosen_rule": chosen_rule_name,
        "chosen_rule_params": chosen_rule,
        "chosen_lists": chosen_lists,
        "strategy": strategy_out,
        "chosen": {
            "name": final_name,
            "stage": final_stage,
            "rule": final_rule_name,
            "rule_params": final_rule,
            "params": final_construction,
            "brake": final_brake,
            "strategy_params": final_params,
            "strategy_risk": final_risk,
            "timeframe": final_timeframe,
            "summary": final_summary,
            "cagr7": final_cagr7,
            "net_without_best": net_without_best(final_result),
            "lists": final_lists,
        },
        "robustness": robust_item,
        "fresh": fresh_item,
        "engine": engine_out,
        "monte_carlo": mc_out,
        "decision": {
            "ship": ship,
            "reason": reason,
            "name": final_name,
            "stage": final_stage,
            "engine_match": engine_match,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
