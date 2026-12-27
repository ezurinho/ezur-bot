#!/usr/bin/env python3
"""Round 0.16.0 research: the native research agent on the 0.6.0 baseline with new families.

Paper research only. No account, no key, no order.

The tool does what the in-app agent does, on the 0.6.0 shipped book plus the
round 0.15.0 promotion (chandelier_mode confirm), with families no earlier
round touched:

1. Loads the 0.2.76 single-symbol trades, drops the Sunday fills and applies
   the 0.6.0 volatility percentile filter (vol_percentile_max 90): 868 trades.
2. Replays the shipped construction and brake and checks the 0.6.0 numbers.
3. Builds the enriched journal features and the deterministic attribution,
   now with the TTM squeeze, the Chaikin oscillator, the Detrended price
   oscillator, the Know Sure Thing, the Mass index, the Balance of Power, the
   Fisher transform, the Price Volume Trend, the realized skewness, the
   variance risk premium, TLT against its SMA(50) and the return
   autocorrelation.
4. Loads the memory of every earlier round (0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0,
   0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0 and 0.15.0) and asks
   the agent for up to four proposals from the new families.
5. Writes the pre-registration BEFORE running the gate, hashes it, then runs
   the strict gate on every proposal in hidden workers.
6. Writes the report JSON and the strategy note.

Pre-registration: docs/research/round-0.16.0-preregistration.md.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server import agent  # noqa: E402
from server import agent_gate as gate  # noqa: E402
from server import attribution as attr  # noqa: E402
from server import journal_features as jf  # noqa: E402
from server.execution import FundingSchedule  # noqa: E402
from server.market.macro import macro_series  # noqa: E402
from server.portfolio import realized_vol_series, replay, summary, vol_lookup  # noqa: E402
from server.selection import sharpe_daily  # noqa: E402
from tools import run_300_research as r300  # noqa: E402
from tools import run_600_research as r600  # noqa: E402

OUT = ROOT / "docs" / "research"
DATA = ROOT / "data" / "okx"
REPORT_276 = OUT / "round-0.2.76-report.json"
REPORT_309 = OUT / "round-0.3.9-report.json"
REPORT_400 = OUT / "round-0.4.0-report.json"
REPORT_500 = OUT / "round-0.5.0-report.json"
REPORT_600 = OUT / "round-0.6.0-report.json"
REPORT_700 = OUT / "round-0.7.0-report.json"
REPORT_800 = OUT / "round-0.8.0-report.json"
REPORT_900 = OUT / "round-0.9.0-report.json"
REPORT_1000 = OUT / "round-0.10.0-report.json"
REPORT_1100 = OUT / "round-0.11.0-report.json"
REPORT_1200 = OUT / "round-0.12.0-report.json"
REPORT_1300 = OUT / "round-0.13.0-report.json"
REPORT_1400 = OUT / "round-0.14.0-report.json"
REPORT_1500 = OUT / "round-0.15.0-report.json"
PREREG = OUT / "round-0.16.0-preregistration.md"
REPORT = OUT / "round-0.16.0-report.json"
NOTE = OUT / "round-0.16.0-strategy.md"
WORK = ROOT / ".build" / "round1600"
MACRO_DIR = ROOT / "data" / "macro"
MACRO_FILES = (
    "SPX_1d.csv",
    "DXY_1d.csv",
    "VIX_1d.csv",
    "TNX_1d.csv",
    "GOLD_1d.csv",
    "STABLES_1d.csv",
    "ETF_FLOW_1d.csv",
    "BTC_OI_1d.csv",
    "BTC_BASIS_1d.csv",
    "TAKER_RATIO_1d.csv",
    "TOP_TRADER_1d.csv",
    "DVOL_1d.csv",
    "YIELD_CURVE_1d.csv",
    "CREDIT_1d.csv",
    "COPPER_GOLD_1d.csv",
    "OIL_1d.csv",
    "CARRY_1d.csv",
    "VIX3M_1d.csv",
    "MOVE_1d.csv",
    "SKEW_1d.csv",
    "RUT_1d.csv",
    "ARKK_1d.csv",
    "EEM_1d.csv",
    "WGMI_1d.csv",
    "VIX9D_1d.csv",
    "VVIX_1d.csv",
    "TLT_1d.csv",
)

MAX_PROPOSALS = 4
MAX_WORKERS = 3
NEW_FAMILY_PROBES: list[dict] = [
    {
        "family": "ttm_squeeze",
        "name": "Only trade when the TTM squeeze is off",
        "rule": "Skip entries while the TTM squeeze (20 bars, 2.0 Bollinger, 1.5 Keltner) is on.",
        "params": {"ttm_mode": "off_only"},
        "why": (
            "The TTM squeeze marks a volatility contraction inside the Bollinger bands and the "
            "Keltner channel; the round tests entries only after the squeeze releases."
        ),
    },
    {
        "family": "chaikin_oscillator",
        "name": "Chaikin oscillator confirms the trade",
        "rule": "Longs need the Chaikin oscillator (3, 10) above 0; shorts need it below 0.",
        "params": {"chaikin_mode": "confirm"},
        "why": (
            "The Chaikin oscillator is the 3-bar EMA minus the 10-bar EMA of the accumulation-"
            "distribution line; the round tests entries only when the money flow is on the trade side."
        ),
    },
    {
        "family": "dpo",
        "name": "Detrended price oscillator confirms the trade",
        "rule": "Longs need the Detrended price oscillator (20 bars) above 0; shorts need it below 0.",
        "params": {"dpo_mode": "confirm"},
        "why": (
            "The Detrended price oscillator subtracts a displaced moving average from the close, so "
            "it reads the cycle position without the trend; the round tests entries only when it is "
            "on the trade side."
        ),
    },
    {
        "family": "kst",
        "name": "Know Sure Thing confirms the trade",
        "rule": "Longs need the Know Sure Thing above its 9-bar signal; shorts need it below.",
        "params": {"kst_mode": "confirm"},
        "why": (
            "The Know Sure Thing sums four smoothed rate-of-change lines; the round tests entries "
            "only when the KST is on the trade side of its signal."
        ),
    },
    {
        "family": "mass_index",
        "name": "Mass index cap 27",
        "rule": "Skip entries when the Mass index (25 bars) is above 27.",
        "params": {"mass_mode": "below", "mass_max": 27.0},
        "why": (
            "The Mass index sums the 9-bar EMA of the high-low range over the 9-bar EMA of that "
            "EMA; above 27 it warns of a reversal. The round tests a cap at 27."
        ),
    },
    {
        "family": "bop",
        "name": "Balance of Power confirms the trade",
        "rule": "Longs need the Balance of Power (14 bars) above 0; shorts need it below 0.",
        "params": {"bop_mode": "confirm"},
        "why": (
            "The Balance of Power is the EMA of (close - open) / (high - low); the round tests "
            "entries only when buyers or sellers hold the bar."
        ),
    },
    {
        "family": "fisher",
        "name": "Fisher transform confirms the trade",
        "rule": "Longs need the Fisher transform (10 bars) above 0; shorts need it below 0.",
        "params": {"fisher_mode": "confirm"},
        "why": (
            "The Fisher transform turns the price position in its range into a Gaussian-like "
            "oscillator; the round tests entries only when it is on the trade side."
        ),
    },
    {
        "family": "pvt",
        "name": "Price Volume Trend confirms the trade",
        "rule": "Longs need the Price Volume Trend (20 bars) above 0; shorts need it below 0.",
        "params": {"pvt_mode": "confirm"},
        "why": (
            "The Price Volume Trend adds volume weighted by the bar return to a running total; the "
            "round tests entries only when the trend is on the trade side."
        ),
    },
    {
        "family": "realized_skew",
        "name": "Only trade when the realized skew is above 0",
        "rule": "Skip entries when the 20-bar realized skewness of returns sits below 0.",
        "params": {"realized_skew_mode": "above", "realized_skew_min": 0.0},
        "why": (
            "Realized skewness measures the lopsidedness of recent returns; crypto returns often "
            "turn negative-skewed before drops. The round tests entries only while the skew is positive."
        ),
    },
    {
        "family": "vrp",
        "name": "Only trade when the variance risk premium is above 0",
        "rule": "Skip entries when the DVOL index sits below its 30-day realized volatility.",
        "params": {"vrp_mode": "above", "vrp_min": 0.0},
        "why": (
            "The variance risk premium is the DVOL index minus the 30-day realized volatility; a "
            "positive premium means options price more vol than has shown up. The round tests "
            "entries only while it is positive."
        ),
    },
    {
        "family": "tlt",
        "name": "Only trade when TLT is above its SMA(50)",
        "rule": "Skip entries when the long bond ETF is below its SMA(50).",
        "params": {"tlt_mode": "all_above", "tlt_days": 50},
        "why": (
            "TLT is the 20-year Treasury bond ETF; it reads the long end of the rate market. The "
            "round tests entries only while it sits above its 50-day average."
        ),
    },
    {
        "family": "autocorr",
        "name": "Only trade when the return autocorrelation is above 0",
        "rule": "Skip entries when the 20-bar return autocorrelation sits below 0.",
        "params": {"autocorr_mode": "above", "autocorr_min": 0.0},
        "why": (
            "Return autocorrelation measures whether recent moves persist or fade; the round tests "
            "entries only while the 20-bar autocorrelation is positive."
        ),
    },
]
VOL_FILTER = {"kind": "vol_pct", "side": "all", "op": "gt", "value": 90.0}
BASE_CAGR = 58.13
BASE_CLOSED_DD = 13.38
BASE_MARKED_DD = 14.00
BASE_NET = 593086.23
BASE_ROBUST_NET = 459655.30
BASE_FRESH_NET = 90104.48
BASE_FRESH_CLOSED_DD = 13.38
BASE_FRESH_MARKED_DD = 24.69
BASE_TRADES = 868
BASE_FRESH_TRADES = 451


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def baseline_rows() -> list[dict]:
    report = json.loads(REPORT_276.read_text(encoding="utf-8"))
    coin_runs = {
        run["symbol"]: run
        for run in report["runs"]
        if run.get("section") == "coins" and run.get("candidate") == "balanced"
    }
    missing = [symbol for symbol in r600.BASE_SYMBOLS if symbol not in coin_runs]
    if missing:
        raise SystemExit(f"missing balanced runs in the 0.2.76 report: {missing}")
    rows: list[dict] = []
    for symbol in r600.BASE_SYMBOLS:
        for row in coin_runs[symbol]["trade_rows"]:
            item = dict(row)
            item["symbol"] = symbol
            rows.append(item)
    rows = r300.normalize_rows(rows)
    return r600.r309.r308._filter_rows(rows, {"weekdays": [6]})


def build_context() -> tuple[dict, dict, dict, dict, dict]:
    bars = {symbol: r300.load_bars(symbol) for symbol in r600.SYMBOLS}
    vol_series = {symbol: realized_vol_series(bars[symbol]) for symbol in r600.SYMBOLS}
    vol_at = vol_lookup(vol_series)
    returns = {symbol: r300.daily_returns(bars[symbol]) for symbol in r600.SYMBOLS}
    corr_at = r300.correlation_lookup(returns)
    profile_bars = {symbol: r600._load_full_bars(symbol) for symbol in r600.PROFILE_COINS}
    ethbtc = r600._ethbtc_series(profile_bars["ETH"], profile_bars["BTC"])
    funding = r600.r306._load_funding()
    funding_agg = r600._funding_aggregate(funding)
    funding_pct = r600._funding_percentile_series(funding_agg)
    fng = r600._load_fng()
    onchain = r600._onchain_series()
    ctx = {
        "profile_bars": profile_bars,
        "ethbtc": ethbtc,
        "funding_pct": funding_pct,
        "fng": fng,
        "onchain": onchain,
        "btc_bars": profile_bars["BTC"],
        "macro": macro_series(MACRO_DIR),
        "vol_cache": {},
    }
    return bars, vol_at, corr_at, profile_bars, ctx


def replay_rows(rows: list[dict], bars: dict, vol_at, corr_at, *, start, end, symbols, rule):
    selection, lists = r300.build_selection(rule, start, end, rows, bars=bars, symbols=symbols)
    max_correlation = float(r600.BASE_CONSTRUCTION.get("max_correlation", 0.0) or 0.0)
    result = replay(
        r300.rows_to_replay(rows),
        initial_capital=r600.INITIAL,
        risk_pct=float(r600.BASE_CONSTRUCTION.get("risk_pct", 1.0)),
        max_concurrent=int(r600.BASE_CONSTRUCTION.get("max_concurrent", 4)),
        max_open_risk_pct=float(r600.BASE_CONSTRUCTION.get("max_open_risk_pct", 6.0)),
        long_weight=float(r600.BASE_CONSTRUCTION.get("long_weight", 1.0)),
        short_weight=float(r600.BASE_CONSTRUCTION.get("short_weight", 1.0)),
        vol_target=r600.BASE_CONSTRUCTION.get("vol_target"),
        vol_at=vol_at,
        selection=selection,
        bars=bars,
        max_correlation=max_correlation,
        correlation_at=corr_at if max_correlation else None,
        drawdown_limit_pct=float(r600.BASE_BRAKE["limit"]),
        drawdown_floor=float(r600.BASE_BRAKE["floor"]),
        drawdown_halt_multiple=float(r600.BASE_BRAKE["halt"]),
    )
    return result, selection, lists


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
            and trade.opened_ts == r300.parse_ts(best["opened_ts"])
        ):
            removed = True
            continue
        out.append(trade)
    return out


def trade_dict(row: dict) -> dict:
    return {
        "symbol": row["symbol"],
        "side": row["side"],
        "entry_price": row["entry"],
        "exit_price": None,
        "stop_price": row.get("initial_stop") or row.get("stop"),
        "target_price": None,
        "r_multiple": row.get("r_multiple") or row.get("r"),
        "pnl_net": row.get("pnl_net"),
        "pnl_gross": None,
        "exit_reason": "unknown",
        "opened_ts": row["opened_ts"],
        "closed_ts": row["closed_ts"],
        "mode": "paper",
        "signal_key": "",
    }


def build_attribution(
    taken: list[dict],
    rows: list[dict],
    feature_bars: dict,
    profile_bars: dict,
    xs_bars: dict,
    macro: dict,
) -> dict:
    """Attribution over the trades the baseline replay actually took."""
    btc_bars = profile_bars["BTC"]
    lookup = {(row["symbol"], row["side"], row["opened_ts"]): row for row in rows}
    funding: dict[str, FundingSchedule] = {}
    for symbol, path in r600.FUNDING_FILES.items():
        file = ROOT / path
        if file.is_file():
            funding[symbol] = FundingSchedule.from_csv(file, instrument=symbol)
    trades: list[dict] = []
    features: dict[int, dict] = {}
    for index, item in enumerate(taken, start=1):
        symbol = item["symbol"]
        opened = r300.parse_ts(item["opened_ts"])
        original = lookup.get((symbol, item["side"], opened))
        if original is None:
            continue
        schedule = funding.get(symbol)
        rate = schedule.rate_at(opened) if schedule is not None else None
        funding_bps = rate * 1e4 if rate is not None else None
        correlation = 1.0 if symbol == "BTC" else jf.correlation_to_btc(feature_bars[symbol], btc_bars, opened)
        feature = jf.closed_features(
            trade_dict(original),
            bars=feature_bars[symbol],
            btc_bars=btc_bars,
            market_bars=profile_bars,
            xs_bars=xs_bars,
            macro=macro,
            funding_bps=funding_bps,
            correlation=correlation,
            params=gate.BASE_PARAMS,
        )
        trades.append(
            {
                "id": index,
                "symbol": symbol,
                "side": item["side"],
                "pnl_net": item["pnl"],
                "r_multiple": original.get("r_multiple") if original.get("r_multiple") is not None else item["r"],
                "exit_reason": "unknown",
                "opened_ts": item["opened_ts"],
                "closed_ts": item["closed_ts"],
            }
        )
        features[index] = feature
    return attr.summarize_attribution(trades, features, {}, [], mode="paper")


def seed_memory() -> list[dict]:
    """Every idea the earlier rounds tested, so the agent never repeats one."""
    memory: list[dict] = []
    seen: set[str] = set()

    def add(
        mid: str,
        family: str,
        full: dict,
        why: str,
        source: str,
        extra: dict | None = None,
    ) -> None:
        sig = agent.signature(full)
        if sig in seen:
            return
        seen.add(sig)
        result = {"family": family, "why": why, "source": source}
        if extra:
            result.update(extra)
        memory.append(
            {"id": mid, "status": "failed", "family": family, "signature": sig, "result": result}
        )

    if REPORT_309.is_file():
        report_309 = json.loads(REPORT_309.read_text(encoding="utf-8"))
        for family in ("strategy", "month"):
            for name, item in (report_309.get(family) or {}).items():
                if family == "strategy":
                    params = {**gate.BASE_PARAMS, **((item.get("changes") or {}).get("params") or {})}
                else:
                    months = ((item.get("month") or {}).get("months")) or []
                    params = {
                        **gate.BASE_PARAMS,
                        "excluded_entry_months": [int(month) for month in months],
                    }
                add(
                    f"seed-039-{family}-{name}",
                    agent.family_of(params),
                    params,
                    str(item.get("why") or ""),
                    "round-0.3.9",
                    {"cagr7": item.get("cagr7")},
                )
    if REPORT_400.is_file():
        report_400 = json.loads(REPORT_400.read_text(encoding="utf-8"))
        for item in report_400.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-040-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.4.0",
                {"cagr7": (item.get("result") or {}).get("cagr7")},
            )
    if REPORT_500.is_file():
        report_500 = json.loads(REPORT_500.read_text(encoding="utf-8"))
        for name, item in (report_500.get("strategy") or {}).items():
            params = {**gate.BASE_PARAMS, **((item.get("changes") or {}).get("params") or {})}
            add(
                f"seed-050-strategy-{name}",
                agent.family_of(params),
                params,
                str(item.get("why") or ""),
                "round-0.5.0",
                {"cagr7": item.get("cagr7")},
            )
        for name, item in (report_500.get("hour") or {}).items():
            hours = ((item.get("hour") or {}).get("hours")) or []
            params = {**gate.BASE_PARAMS, "excluded_entry_hours": [int(hour) for hour in hours]}
            add(
                f"seed-050-hour-{name}",
                agent.family_of(params),
                params,
                str(item.get("why") or ""),
                "round-0.5.0",
                {"cagr7": item.get("cagr7")},
            )
        for name, item in (report_500.get("combo") or {}).items():
            combo = item.get("combo") or {}
            base_name = combo.get("base")
            hour_name = combo.get("hour")
            base_params = (
                (((report_500.get("strategy") or {}).get(base_name) or {}).get("changes") or {})
                .get("params")
                or {}
            )
            hours = (
                (((report_500.get("hour") or {}).get(hour_name) or {}).get("hour") or {}).get("hours")
                or []
            )
            params = {
                **gate.BASE_PARAMS,
                **base_params,
                "excluded_entry_hours": [int(hour) for hour in hours],
            }
            add(
                f"seed-050-combo-{name}",
                agent.family_of(params),
                params,
                str(item.get("why") or ""),
                "round-0.5.0",
                {"cagr7": item.get("cagr7")},
            )
    if REPORT_600.is_file():
        report_600 = json.loads(REPORT_600.read_text(encoding="utf-8"))
        for item in agent._seed_060_ideas(report_600):
            add(
                f"seed-060-{item['family']}-{item['name']}",
                item["family"],
                item["params"],
                str(item.get("why") or ""),
                "round-0.6.0",
                {"cagr7": item.get("cagr7")},
            )
    if REPORT_700.is_file():
        report_700 = json.loads(REPORT_700.read_text(encoding="utf-8"))
        for item in report_700.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-070-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.7.0",
                {"cagr7": (item.get("result") or {}).get("cagr7")},
            )
    if REPORT_800.is_file():
        report_800 = json.loads(REPORT_800.read_text(encoding="utf-8"))
        for item in report_800.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-080-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.8.0",
                {"cagr7": (item.get("result") or {}).get("cagr7")},
            )
    if REPORT_900.is_file():
        report_900 = json.loads(REPORT_900.read_text(encoding="utf-8"))
        for item in report_900.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-090-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.9.0",
                {"cagr7": (item.get("result") or {}).get("cagr7")},
            )
    if REPORT_1000.is_file():
        report_1000 = json.loads(REPORT_1000.read_text(encoding="utf-8"))
        for item in report_1000.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-100-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.10.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    if REPORT_1100.is_file():
        report_1100 = json.loads(REPORT_1100.read_text(encoding="utf-8"))
        for item in report_1100.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-110-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.11.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    if REPORT_1200.is_file():
        report_1200 = json.loads(REPORT_1200.read_text(encoding="utf-8"))
        for item in report_1200.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-120-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.12.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    if REPORT_1300.is_file():
        report_1300 = json.loads(REPORT_1300.read_text(encoding="utf-8"))
        for item in report_1300.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-130-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.13.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    if REPORT_1400.is_file():
        report_1400 = json.loads(REPORT_1400.read_text(encoding="utf-8"))
        for item in report_1400.get("proposals") or []:
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-140-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.14.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    if REPORT_1500.is_file():
        report_1500 = json.loads(REPORT_1500.read_text(encoding="utf-8"))
        for item in report_1500.get("proposals") or []:
            if (item.get("result") or {}).get("passes"):
                # A passing idea is not a failure: it is the baseline now.
                continue
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"seed-150-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                "round-0.15.0",
                {"cagr7": ((item.get("result") or {}).get("base_28") or {}).get("cagr7")},
            )
    return memory


def render_preregistration(
    *,
    baseline: dict,
    attribution: dict,
    proposals: list[dict],
    probes: list[dict],
    memory_count: int,
    data_hashes: dict[str, str],
    funding_hashes: dict[str, str],
) -> str:
    s = baseline["summary"]
    fresh = baseline["fresh"]
    lines: list[str] = []
    lines.append("# Round 0.16.0 pre-registration: the native research agent on the 0.6.0 baseline with new families")
    lines.append("")
    lines.append("Paper research only. No account, no key, no order. Written before the gate runs.")
    lines.append("")
    lines.append("- Window: 2020-01-01 to 2026-12-01. The sealed holdout 2026-12-01 to")
    lines.append("  2027-05-31 is never opened.")
    lines.append("- Start: 25,000.00 USDT. Costs: 5 bps taker per side, one tick slippage,")
    lines.append("  next-open fills. Real Binance funding for BTC, ETH, SOL and XRP.")
    lines.append("- Baseline: the 0.6.0 shipped construction (channel_trend channel 30, stop 3 ATR,")
    lines.append("  trailing 4 ATR, one pyramid add at 1R, break-even at 1R, 1% risk, ADX 14 above 25,")
    lines.append("  200-bar trend filter, no Sunday fills, BTC volatility percentile at most 90; rule")
    lines.append("  year_pf16_n75_dd30_core; construction corr0_vol048_085; brake 20/100/125) plus the")
    lines.append("  round 0.15.0 promotion (chandelier_mode confirm: longs need the Chandelier exit up,")
    lines.append("  shorts need it down).")
    lines.append(
        f"  - 7 years: {s['trades']} trades, profit factor {s['profit_factor']:.3f}, net "
        f"{s['pnl_net']:,.2f}, 7-year CAGR {baseline['cagr7']:.2f}%, closed drawdown "
        f"{s['max_drawdown_peak_pct']:.2f}%, marked drawdown {s['marked_max_drawdown_peak_pct']:.2f}%, "
        f"losing years {s['losing_years'] or 'none'}."
    )
    lines.append(
        f"  - Without the best trade: net {baseline['net_without_best']:,.2f} (replay without it: "
        f"{baseline['robust']['summary']['pnl_net']:,.2f})."
    )
    lines.append(
        f"  - 2024-2026 fresh: {fresh['trades']} trades, net {fresh['pnl_net']:,.2f}, closed drawdown "
        f"{fresh['max_drawdown_peak_pct']:.2f}%, marked drawdown {fresh['marked_max_drawdown_peak_pct']:.2f}%, "
        f"losing years {fresh['losing_years'] or 'none'}."
    )
    lines.append(f"  - Daily Sharpe of the baseline replay: {baseline['daily_sharpe']:.4f} (563 days).")
    lines.append("")
    lines.append("## What the agent read")
    lines.append("")
    lines.append(
        f"- The deterministic attribution over {attribution['trades']} closed trades. Every feature is "
        "read on the entry bar from the 4h candles: weekday, month, hour, ADX(14), RSI(14), ATR(14) as "
        "a percent of the close, breakout distance in ATR, volume against its 20-bar average, close "
        "strength in the bar range, BTC against its SMA(200), BTC 30-day volatility, market breadth "
        "over the five profile coins, ETH/BTC against its SMA(200), correlation with BTC, funding at "
        "entry, MFE and MAE in R."
    )
    lines.append(
        "- New families in this round, none touched by an earlier round: the TTM squeeze, the "
        "Chaikin oscillator, the Detrended price oscillator, the Know Sure Thing, the Mass index, "
        "the Balance of Power, the Fisher transform, the Price Volume Trend, the realized "
        "skewness, the variance risk premium, TLT against its SMA(50) and the return "
        "autocorrelation."
    )
    lines.append(
        "- TLT is the Yahoo TLT close; the TTM squeeze, Chaikin oscillator, Detrended price "
        "oscillator, Know Sure Thing, Mass index, Balance of Power, Fisher transform, Price "
        "Volume Trend, realized skewness, return autocorrelation and 30-day realized volatility "
        "values are computed from the coin's own 4h candles. Every daily value is stamped at the "
        "next day 00:00 UTC, so a signal on day D never reads a close that was not known yet."
    )
    lines.append(
        f"- The memory: {memory_count} ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, "
        "0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0 and 0.15.0 already tested and failed. The "
        "agent never proposes a signature already in memory, and leaves a family alone after two "
        "failures. The catalog now maps the TTM squeeze, the Chaikin oscillator, the Detrended "
        "price oscillator, the Know Sure Thing, the Mass index, the Balance of Power, the Fisher "
        "transform, the Price Volume Trend, the realized skewness, the variance risk premium, TLT "
        "and the return autocorrelation to engine params, so the agent can propose ideas no "
        "earlier round tested."
    )
    lines.append("")
    lines.append("### Top mistakes in the baseline book")
    lines.append("")
    for item in attribution.get("top_mistakes") or []:
        lines.append(f"- {item['line']}")
    if not attribution.get("top_mistakes"):
        lines.append("- None with at least 5 trades.")
    lines.append("")
    lines.append("### Top wins in the baseline book")
    lines.append("")
    for item in attribution.get("top_wins") or []:
        lines.append(f"- {item['line']}")
    if not attribution.get("top_wins"):
        lines.append("- None with at least 5 trades.")
    lines.append("")
    lines.append("## Proposals (pre-registered before the gate)")
    lines.append("")
    if not proposals:
        lines.append("No hypothesis in the catalog had evidence in the journal.")
    for index, item in enumerate(proposals, start=1):
        lines.append(f"### {index}. {item['name']}")
        lines.append("")
        lines.append(f"- Rule: {item['rule']}")
        lines.append(f"- Params: `{json.dumps(item['params'], sort_keys=True)}`")
        lines.append(f"- Why: {item['why']}")
        lines.append(f"- Expected: {item['expected']['statement']}")
        lines.append(f"- Signature: `{item['signature']}`")
        lines.append("")
    lines.append("## New family probes (pre-registered before the gate)")
    lines.append("")
    lines.append(
        "The journal had no negative bucket for the new families, so the agent did not propose them. "
        "The round still tests one fixed probe per new family through the same gate, so every new "
        "family is measured directly instead of only read in the attribution."
    )
    lines.append("")
    for index, item in enumerate(probes, start=1):
        lines.append(f"### P{index}. {item['name']}")
        lines.append("")
        lines.append(f"- Family: {item['family']}")
        lines.append(f"- Rule: {item['rule']}")
        lines.append(f"- Params: `{json.dumps(item['params'], sort_keys=True)}`")
        lines.append(f"- Why: {item['why']}")
        lines.append(f"- Signature: `{item['signature']}`")
        lines.append("")
    lines.append("## The gate (every bar must pass)")
    lines.append("")
    lines.append(
        "1. Strategy backtest on the 28 base coins with the real engine (4h candles, 2020-01-01 to "
        "2026-12-01, 5 bps taker per side, one tick slippage, next-open fills, real funding for BTC, "
        "ETH, SOL and XRP)."
    )
    lines.append("2. Portfolio replay with the shipped construction and brake.")
    bars = gate.GATE_BARS
    base = gate.GATE_BASELINE
    lines.append(
        f"3. Bars: 7-year CAGR above {bars['cagr7_min']:.2f}%; closed drawdown at most "
        f"{bars['closed_dd_max']:.2f}%; marked drawdown at most {bars['marked_dd_max']:.2f}%; no "
        f"losing year; at least {bars['min_trades']} trades; net without the best trade above "
        f"{bars['robust_net_min']:,.2f}; 2024-2026 fresh net above {bars['fresh_net_min']:,.2f} with "
        f"closed drawdown at most {bars['fresh_closed_dd_max']:.2f}% and marked drawdown at most "
        f"{bars['fresh_marked_dd_max']:.2f}%; no fresh losing year."
    )
    lines.append("4. Re-run on the 40-coin pool with the same bars.")
    lines.append(
        "5. Real engine check on 2026 only and 2024-2026: the engine matches the replay within 5% "
        "(or the difference is explained by the live engine's slot cap, the same rule the research "
        "rounds use)."
    )
    lines.append(
        "6. Monte Carlo (2000 one-year draws, seed 1): chance of ruin at most 5%, chance of a losing "
        "year at most 10%, median return above 0, p95 drawdown at most 20%."
    )
    lines.append(
        "7. Walk-forward: 5 expanding folds over the last 70% of the window; at least 4 of 5 folds "
        "positive and the out-of-sample profit factor at least 1.3."
    )
    lines.append(
        f"8. Multiple testing: deflated Sharpe at least 0.95 against the baseline, every proposal "
        f"tested and the {gate.PRIOR_TRIALS} ideas of rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, "
        f"0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0 and 0.15.0 ({gate.PRIOR_TRIALS + len(proposals) + len(probes)} or more "
        "trials); Bonferroni p below 0.05 / trials."
    )
    lines.append("")
    lines.append("### The bars are the 0.6.0 strategy plus the 0.15.0 promotion measured the same way")
    lines.append("")
    lines.append(
        "The bars were measured in round 0.16.0 through this same gate pipeline: the "
        f"single-symbol engine rows on the 28 base coins with the 0.6.0 params, the round 0.15.0 "
        f"promotion (chandelier_mode confirm) and the shipped replay. That baseline is "
        f"{base['trades']} trades, net {base['net']:,.2f}, 7-year CAGR "
        f"{base['cagr7']:.2f}%, closed drawdown {base['closed_dd']:.2f}%, marked drawdown "
        f"{base['marked_dd']:.2f}%, net without the best trade {base['net_without_best']:,.2f}, "
        f"2024-2026 fresh {base['fresh_trades']} trades and net {base['fresh_net']:,.2f} with "
        f"drawdowns {base['fresh_closed_dd']:.2f}% / {base['fresh_marked_dd']:.2f}%, daily Sharpe "
        f"{base['daily_sharpe']:.5f} over {base['days']} days."
    )
    lines.append(
        "The 0.6.0 research numbers (868 trades, net 593,086.23, CAGR 58.13%) came from the 0.2.76 "
        "rows replay. The engine rows are lower because the engine's 400-day volatility warmup "
        "skips 2020 and the per-coin soft brake halts a coin that draws down 25%. Comparing a "
        "proposal's engine rows to the 0.2.76 replay would be apples to oranges, so the bars are "
        "the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 "
        "strategy plus the 0.15.0 promotion on the same pipeline."
    )
    lines.append("")
    lines.append(
        "Only a proposal that passes every bar is promoted to the live paper profile (strategy "
        "params only; risk is never touched). The rest is recorded as learned in the agent's memory."
    )
    lines.append("")
    lines.append("## Data hashes")
    lines.append("")
    for name, digest in sorted(data_hashes.items()):
        lines.append(f"- `{name}`: `{digest}`")
    for name, digest in sorted(funding_hashes.items()):
        lines.append(f"- `{name}`: `{digest}`")
    lines.append("")
    return "\n".join(lines)


def render_note(report: dict) -> str:
    lines: list[str] = []
    lines.append("# Round 0.16.0 strategy note: the native research agent on the 0.6.0 baseline with new families")
    lines.append("")
    lines.append(f"Generated {report['generated_utc']}. Paper research only.")
    lines.append("")
    lines.append(
        f"- Baseline: {report['baseline']['summary']['trades']} trades, net "
        f"{report['baseline']['summary']['pnl_net']:,.2f}, 7-year CAGR "
        f"{report['baseline']['cagr7']:.2f}%, closed drawdown "
        f"{report['baseline']['summary']['max_drawdown_peak_pct']:.2f}%, marked drawdown "
        f"{report['baseline']['summary']['marked_max_drawdown_peak_pct']:.2f}%."
    )
    lines.append(
        f"- Attribution: {report['attribution']['trades']} closed trades, "
        f"{report['attribution']['skipped']} skipped signals."
    )
    lines.append(
        f"- Memory: {report['memory']['seeded']} ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, "
        f"0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0 and 0.15.0, {report['memory']['prior_trials']} prior trials counted in the deflated Sharpe."
    )
    gate_base = report.get("gate_baseline") or {}
    if gate_base:
        lines.append(
            f"- Gate baseline (the 0.6.0 strategy plus the 0.15.0 promotion measured the same way as the proposals): "
            f"{gate_base['trades']} trades, net {gate_base['net']:,.2f}, 7-year CAGR "
            f"{gate_base['cagr7']:.2f}%, closed drawdown {gate_base['closed_dd']:.2f}%, marked "
            f"drawdown {gate_base['marked_dd']:.2f}%, fresh net {gate_base['fresh_net']:,.2f}."
        )
    lines.append("")
    lines.append("## Proposals")
    lines.append("")
    for item in report["proposals"]:
        result = item["result"]
        lines.append(f"### {item['name']}")
        lines.append("")
        lines.append(f"- Rule: {item['rule']}")
        lines.append(f"- Why: {item['why']}")
        lines.append(f"- Result: {'PASSED' if result['passes'] else 'FAILED'} — {result['why']}")
        for stage in ("base_28", "pool_40"):
            block = result.get(stage)
            if isinstance(block, dict):
                lines.append(
                    f"- {stage}: CAGR {block.get('cagr7')}%, trades {block.get('trades')}, "
                    f"net {block.get('net')}, closed DD {block.get('closed_dd')}%, marked DD "
                    f"{block.get('marked_dd')}%, without best {block.get('net_without_best')}"
                )
        if result.get("monte_carlo"):
            mc = result["monte_carlo"]
            lines.append(
                f"- Monte Carlo: ruin {mc.get('chance_ruin')}, losing year "
                f"{mc.get('chance_losing_year')}, median return {mc.get('median_return_pct')}%, "
                f"p95 drawdown {mc.get('p95_drawdown_pct')}%"
            )
        if result.get("walk_forward"):
            wf = result["walk_forward"]
            lines.append(
                f"- Walk-forward: {wf.get('positive_folds')} of {wf.get('folds')} folds positive, "
                f"out-of-sample PF {wf.get('oos_pf')}"
            )
        if result.get("multiple_testing"):
            mt = result["multiple_testing"]
            lines.append(
                f"- Multiple testing: deflated Sharpe {mt.get('dsr')}, Bonferroni p "
                f"{mt.get('bonferroni_p')}, trials {mt.get('trials')}"
            )
        lines.append("")
    decision = report["decision"]
    lines.append("## Decision")
    lines.append("")
    lines.append(f"- Ship: {decision['ship']} — {decision['reason']}")
    lines.append("")
    return "\n".join(lines)


def run_gate_jobs(candidates: list[dict]) -> dict[str, dict]:
    """Run the strict gate for every proposal in its own hidden worker, a few at a time."""
    WORK.mkdir(parents=True, exist_ok=True)
    jobs_dir = WORK / "gate_jobs"
    jobs_dir.mkdir(parents=True, exist_ok=True)
    pending = []
    slugs: set[str] = set()
    for index, item in enumerate(candidates, start=1):
        key = f"r160-{index}-{item['family']}"
        slug = f"r160-{item['family']}"
        if slug in slugs:
            slug = f"{slug}-probe"
        slugs.add(slug)
        job = {
            "proposal": {
                "id": key,
                "slug": slug,
                "name": item["name"],
                "params": item["params"],
            },
            "trial_sharpes": [],
            "prior_trials": gate.PRIOR_TRIALS + max(0, len(candidates) - 1),
        }
        job_file = jobs_dir / f"{key}.json"
        out_file = jobs_dir / f"{key}.out.json"
        job_file.write_bytes(json.dumps(job).encode("utf-8"))
        if out_file.is_file():
            out_file.unlink()
        pending.append((key, job_file, out_file))
    results: dict[str, dict] = {}
    running: list[tuple[str, subprocess.Popen, object, Path]] = []

    def finish(key: str, proc: subprocess.Popen, log: object, out_file: Path) -> None:
        code = proc.wait()
        log.close()
        if code != 0 or not out_file.is_file():
            results[key] = {"passes": False, "why": f"the gate worker failed with exit {code}", "checks": {}, "stages": {}}
            return
        results[key] = json.loads(out_file.read_text(encoding="utf-8"))

    while pending or running:
        while pending and len(running) < MAX_WORKERS:
            key, job_file, out_file = pending.pop(0)
            log = (jobs_dir / f"{key}.log").open("wb")
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "tools" / "run_1600_worker.py"), str(job_file), str(out_file)],
                cwd=str(ROOT),
                stdout=log,
                stderr=log,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            running.append((key, proc, log, out_file))
            print(f"started gate {key}", flush=True)
        key, proc, log, out_file = running.pop(0)
        finish(key, proc, log, out_file)
        print(f"gate {key}: passes {results[key]['passes']} ({results[key]['why']})", flush=True)
    return results


def main() -> int:
    started = time.time()
    sun_rows = baseline_rows()
    print(f"loaded {len(sun_rows)} baseline trades after the Sunday fill filter", flush=True)
    bars, vol_at, corr_at, profile_bars, ctx = build_context()
    print("bars and features loaded", flush=True)
    chosen_rows = r600._filter_rows(sun_rows, VOL_FILTER, ctx)
    print(f"0.6.0 vol filter kept {len(chosen_rows)} trades", flush=True)
    result, selection, lists = replay_rows(
        chosen_rows,
        bars,
        vol_at,
        corr_at,
        start=r600.WINDOW_START,
        end=r600.WINDOW_END,
        symbols=r600.BASE_SYMBOLS,
        rule=r600.BASE_RULE,
    )
    s = summary(result)
    cagr7 = r300.cagr7(s)
    print(
        f"baseline: trades {s['trades']} net {s['pnl_net']:.2f} cagr7 {cagr7:.2f}% "
        f"ddC {s['max_drawdown_peak_pct']:.2f}% ddM {s['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )
    for key, expected in (
        ("trades", BASE_TRADES),
        ("pnl_net", BASE_NET),
        ("max_drawdown_peak_pct", BASE_CLOSED_DD),
        ("marked_max_drawdown_peak_pct", BASE_MARKED_DD),
    ):
        if abs(float(s[key]) - float(expected)) > 0.01:
            raise SystemExit(f"baseline {key}: got {s[key]} expected {expected}")
    if abs(cagr7 - BASE_CAGR) > 0.01:
        raise SystemExit(f"baseline cagr7: got {cagr7} expected {BASE_CAGR}")
    fresh_result, _, _ = replay_rows(
        chosen_rows,
        bars,
        vol_at,
        corr_at,
        start=r600.FRESH_START,
        end=r600.WINDOW_END,
        symbols=r600.BASE_SYMBOLS,
        rule=r600.BASE_RULE,
    )
    fresh = summary(fresh_result)
    print(
        f"fresh baseline: trades {fresh['trades']} net {fresh['pnl_net']:.2f} "
        f"ddC {fresh['max_drawdown_peak_pct']:.2f}% ddM {fresh['marked_max_drawdown_peak_pct']:.2f}%",
        flush=True,
    )
    for key, expected in (
        ("trades", BASE_FRESH_TRADES),
        ("pnl_net", BASE_FRESH_NET),
        ("max_drawdown_peak_pct", BASE_FRESH_CLOSED_DD),
        ("marked_max_drawdown_peak_pct", BASE_FRESH_MARKED_DD),
    ):
        if abs(float(fresh[key]) - float(expected)) > 0.01:
            raise SystemExit(f"fresh baseline {key}: got {fresh[key]} expected {expected}")
    robust_trades = without_best_trades(result, r300.rows_to_replay(chosen_rows))
    robust_result = replay(
        robust_trades,
        initial_capital=r600.INITIAL,
        risk_pct=float(r600.BASE_CONSTRUCTION.get("risk_pct", 1.0)),
        max_concurrent=int(r600.BASE_CONSTRUCTION.get("max_concurrent", 4)),
        max_open_risk_pct=float(r600.BASE_CONSTRUCTION.get("max_open_risk_pct", 6.0)),
        long_weight=float(r600.BASE_CONSTRUCTION.get("long_weight", 1.0)),
        short_weight=float(r600.BASE_CONSTRUCTION.get("short_weight", 1.0)),
        vol_target=r600.BASE_CONSTRUCTION.get("vol_target"),
        vol_at=vol_at,
        selection=selection,
        bars=bars,
        max_correlation=0.0,
        drawdown_limit_pct=float(r600.BASE_BRAKE["limit"]),
        drawdown_floor=float(r600.BASE_BRAKE["floor"]),
        drawdown_halt_multiple=float(r600.BASE_BRAKE["halt"]),
    )
    robust_net = net_without_best(result)
    if abs(robust_net - 474883.0) > 0.01:
        raise SystemExit(f"baseline net_without_best: got {robust_net} expected 474883.0")
    robust_summary = summary(robust_result)
    if abs(float(robust_summary["pnl_net"]) - BASE_ROBUST_NET) > 0.01:
        raise SystemExit(
            f"baseline robust replay net: got {robust_summary['pnl_net']} expected {BASE_ROBUST_NET}"
        )
    daily = gate.daily_returns(result["rows"])
    baseline_sharpe = round(float(sharpe_daily(__import__("numpy").asarray(daily, dtype=float))), 6)
    print(f"baseline daily Sharpe {baseline_sharpe} over {len(daily)} days", flush=True)
    baseline = {
        "summary": s,
        "cagr7": cagr7,
        "fresh": fresh,
        "daily_sharpe": baseline_sharpe,
        "net_without_best": robust_net,
        "robust": {"summary": summary(robust_result)},
        "lists": lists,
    }
    print("building the attribution over the baseline book", flush=True)
    feature_bars = {symbol: r600._load_full_bars(symbol) for symbol in r600.SYMBOLS}
    xs_bars = {symbol: feature_bars[symbol] for symbol in r600.BASE_SYMBOLS}
    macro = ctx["macro"]
    attribution = build_attribution(result["rows"], chosen_rows, feature_bars, profile_bars, xs_bars, macro)
    print(
        f"attribution: {attribution['trades']} trades; top mistakes "
        f"{[item['label'] for item in attribution['top_mistakes']]}; top wins "
        f"{[item['label'] for item in attribution['top_wins']]}",
        flush=True,
    )
    memory = seed_memory()
    print(f"memory: {len(memory)} ideas", flush=True)
    candidates = agent.propose(
        attribution,
        memory,
        max_proposals=MAX_PROPOSALS,
        baseline_params=gate.BASE_PARAMS,
    )
    for item in candidates:
        item["source"] = "agent"
    probes = []
    for probe in NEW_FAMILY_PROBES:
        full = {**gate.BASE_PARAMS, **probe["params"]}
        probes.append(
            {
                **probe,
                "full_params": full,
                "signature": agent.signature(full),
                "score": 0.0,
                "source": "probe",
            }
        )
    all_candidates = candidates + probes
    print(f"proposals: {[item['name'] for item in candidates]}", flush=True)
    print(f"probes: {[item['name'] for item in probes]}", flush=True)
    data_hashes = {f"{symbol}_4h.csv": sha256_file(DATA / f"{symbol}_4h.csv") for symbol in r600.SYMBOLS}
    for name in MACRO_FILES:
        data_hashes[f"macro/{name}"] = sha256_file(MACRO_DIR / name)
    funding_hashes = {name: sha256_file(ROOT / path) for name, path in r600.FUNDING_FILES.items()}
    prereg_text = render_preregistration(
        baseline=baseline,
        attribution=attribution,
        proposals=candidates,
        probes=probes,
        memory_count=len(memory),
        data_hashes=data_hashes,
        funding_hashes=funding_hashes,
    )
    PREREG.write_bytes((prereg_text + "\n").encode("utf-8"))
    prereg_hash = sha256_file(PREREG)
    print(f"wrote {PREREG.name} sha256 {prereg_hash[:16]}", flush=True)

    proposals: list[dict] = []
    gate_results: dict[str, dict] = {}
    if all_candidates:
        results = run_gate_jobs(all_candidates)
        for index, item in enumerate(all_candidates, start=1):
            key = f"r160-{index}-{item['family']}"
            result_gate = results.get(key) or {"passes": False, "why": "the gate did not run"}
            gate_results[key] = result_gate
            print(f"gate {key}: passes {result_gate['passes']} ({result_gate['why']})", flush=True)
            expected = item.get("expected") or {
                "statement": (
                    f"Raises the 7-year CAGR above {gate.GATE_BARS['cagr7_min']:.2f}% with drawdowns at or "
                    f"below {gate.GATE_BARS['closed_dd_max']:.2f}% / {gate.GATE_BARS['marked_dd_max']:.2f}%."
                )
            }
            proposals.append(
                {
                    "id": key,
                    "name": item["name"],
                    "family": item["family"],
                    "source": item.get("source", "agent"),
                    "rule": item["rule"],
                    "params": item["params"],
                    "full_params": item["full_params"],
                    "why": item["why"],
                    "expected": expected,
                    "signature": item["signature"],
                    "score": item["score"],
                    "result": agent._gate_summary(result_gate),
                }
            )
    passed = [item for item in proposals if item["result"]["passes"]]
    report_600 = json.loads(REPORT_600.read_text(encoding="utf-8"))
    if passed:
        best = max(passed, key=lambda item: float((item["result"].get("base_28") or {}).get("cagr7") or 0.0))
        ship = True
        reason = f"{best['name']} passed every bar with the highest 7-year CAGR"
        chosen_name = best["name"]
        best_stage = (best["result"].get("base_28") or {})
        chosen_block = {
            "name": best["name"],
            "stage": "agent",
            "cagr7": best_stage.get("cagr7"),
            "summary": {
                "trades": best_stage.get("trades"),
                "profit_factor": best_stage.get("profit_factor"),
                "win_rate": best_stage.get("win_rate"),
                "pnl_net": best_stage.get("net"),
                "max_drawdown_peak_pct": best_stage.get("closed_dd"),
                "marked_max_drawdown_peak_pct": best_stage.get("marked_dd"),
                "losing_years": best_stage.get("losing_years") or [],
            },
            "params": dict(r600.BASE_CONSTRUCTION),
            "brake": dict(r600.BASE_BRAKE),
            "rule": dict(r600.BASE_RULE),
            "strategy_params": best["full_params"],
        }
        engine_block = (gate_results.get(best["id"]) or {}).get("stages", {}).get("engine") or report_600.get("engine") or {}
    else:
        ship = False
        chosen_name = "baseline"
        if proposals:
            reason = "no proposal passed every bar; the strategy stays as in round 0.6.0"
        else:
            reason = "no hypothesis in the catalog had evidence in the journal"
        chosen_block = {
            "name": "baseline",
            "stage": "baseline",
            "cagr7": cagr7,
            "summary": s,
            "params": dict(r600.BASE_CONSTRUCTION),
            "brake": dict(r600.BASE_BRAKE),
            "rule": dict(r600.BASE_RULE),
            "strategy_params": dict(gate.BASE_PARAMS),
        }
        engine_block = report_600.get("engine") or {}
    report = {
        "schema": "ezur-bot-round-0.16.0-report",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "preregistration_sha256": prereg_hash,
        "window": {"start": r600.WINDOW_START.isoformat(), "end": r600.WINDOW_END.isoformat()},
        "initial_capital": r600.INITIAL,
        "costs": {"fee_taker_bps": 5.0, "slippage_ticks": 1, "fill_model": "next_open"},
        "base_rules": {
            "strategy": "channel_trend",
            "params": gate.BASE_PARAMS,
            "risk": {**r600.PYRAMID, "risk_per_trade_pct": 1.0},
        },
        "funding": {"files": r600.FUNDING_FILES, "filter_bps": r600.FUNDING_FILTER_BPS},
        "data_sha256": data_hashes,
        "funding_sha256": funding_hashes,
        "bars": gate.GATE_BARS,
        "gate_baseline": {
            **gate.GATE_BASELINE,
            "note": (
                "The 0.6.0 shipped strategy plus the round 0.15.0 promotion (chandelier_mode "
                "confirm) measured through the same gate pipeline (single-symbol engine rows on the "
                "28 base coins + replay). The 0.6.0 research numbers (868 trades, 58.13% CAGR) came "
                "from the 0.2.76 rows replay; the engine rows are lower because the 400-day "
                "volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws "
                "down 25%. The bars are this baseline, so a proposal must beat the 0.6.0 strategy "
                "plus the 0.15.0 promotion on the same pipeline."
            ),
        },
        "baseline": baseline,
        "chosen": chosen_block,
        "engine": engine_block,
        "attribution": {
            "trades": attribution["trades"],
            "skipped": attribution["skipped"],
            "overall": attribution["overall"],
            "top_wins": attribution["top_wins"],
            "top_mistakes": attribution["top_mistakes"],
            "skipped_top": attribution["skipped_top"],
            "groups": attribution["groups"],
            "note": attribution["note"],
        },
        "memory": {
            "seeded": len(memory),
            "prior_trials": gate.PRIOR_TRIALS,
            "rounds": ["0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0", "0.13.0", "0.14.0", "0.15.0"],
            "families": sorted({item["family"] for item in memory}),
        },
        "hypotheses": {"proposals": len(proposals)},
        "labels": {"proposals": "agent proposals and new family probes"},
        "tested_line": (
            f"What was tested: {len(proposals)} proposals (agent ideas and new family probes) on the "
            "0.6.0 baseline."
        ),
        "proposals": proposals,
        "decision": {
            "ship": ship,
            "reason": reason,
            "name": chosen_name,
            "stage": "agent" if ship else "baseline",
            "engine_match": bool(engine_block) and all(
                bool((item or {}).get("match", {}).get("accepted")) for item in engine_block.values()
            ),
            "promoted_version": "agent-round-0.16.0" if ship else None,
        },
        "elapsed_s": round(time.time() - started, 1),
    }
    REPORT.write_bytes((json.dumps(report, indent=1, sort_keys=True, default=str) + "\n").encode("utf-8"))
    NOTE.write_bytes((render_note(report) + "\n").encode("utf-8"))
    print(f"wrote {REPORT.name} and {NOTE.name} in {report['elapsed_s']}s", flush=True)
    print(f"decision: ship {ship} — {reason}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
