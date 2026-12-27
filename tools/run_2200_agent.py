#!/usr/bin/env python3
"""Round 0.22.0 research: the native research agent on the 0.6.0 baseline with new families.

Paper research only. No account, no key, no order.

The tool does what the in-app agent does, on the 0.6.0 shipped book plus the
round 0.15.0 promotion (chandelier_mode confirm) and the round 0.19.0
promotion (Know Sure Thing confirms the trade), with families no earlier
round touched:

1. Loads the 0.2.76 single-symbol trades, drops the Sunday fills and applies
   the 0.6.0 volatility percentile filter (vol_percentile_max 90): 868 trades.
2. Replays the shipped construction and brake and checks the 0.6.0 numbers.
3. Builds the enriched journal features and the deterministic attribution,
   now with the Heikin-Ashi candle colour, the Chande Kroll stop, the
   zero-lag EMA slope, the Laguerre RSI, the volume oscillator, the
   accumulation/distribution line slope, the VTV/VUG value/growth ratio,
   the QQQ/SPX Nasdaq ratio, the HYG/LQD credit risk ratio, XBI, KRE and
   the presidential cycle year.
4. Loads the memory of every earlier round (0.3.9 to 0.21.0) and asks
   the agent for up to four proposals from the new families.
5. Writes the pre-registration BEFORE running the gate, hashes it, then runs
   the strict gate on every proposal in hidden workers.
6. Writes the report JSON and the strategy note.

Pre-registration: docs/research/round-0.22.0-preregistration.md.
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
REPORT_1600 = OUT / "round-0.16.0-report.json"
REPORT_1700 = OUT / "round-0.17.0-report.json"
REPORT_1800 = OUT / "round-0.18.0-report.json"
REPORT_1900 = OUT / "round-0.19.0-report.json"
REPORT_2000 = OUT / "round-0.20.0-report.json"
REPORT_2100 = OUT / "round-0.21.0-report.json"
PREREG = OUT / "round-0.22.0-preregistration.md"
REPORT = OUT / "round-0.22.0-report.json"
NOTE = OUT / "round-0.22.0-strategy.md"
WORK = ROOT / ".build" / "round2200"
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
    "XLF_1d.csv",
    "XLK_1d.csv",
    "LQD_1d.csv",
    "GVZ_1d.csv",
    "EWJ_1d.csv",
    "XLP_1d.csv",
    "XLY_1d.csv",
    "XLV_1d.csv",
    "TIP_1d.csv",
    "GDX_1d.csv",
    "EWG_1d.csv",
    "VTV_1d.csv",
    "VUG_1d.csv",
    "QQQ_1d.csv",
    "XBI_1d.csv",
    "KRE_1d.csv",
)

MAX_PROPOSALS = 4
MAX_WORKERS = 2
NEW_FAMILY_PROBES: list[dict] = [
    {
        "family": "ha",
        "name": "Only trade with the Heikin-Ashi candle colour",
        "rule": "Longs need a green Heikin-Ashi candle and shorts need a red one.",
        "params": {"ha_mode": "confirm"},
        "why": "Heikin-Ashi candles average the open, high, low and close of the last bars; a green candle reads a calm up tape and a red one a calm down tape.",
    },
    {
        "family": "cks",
        "name": "Only trade with the Chande Kroll stop",
        "rule": "Longs need a close above the long stop and shorts need a close below the short stop.",
        "params": {"cks_mode": "confirm", "cks_bars": 10, "cks_atr": 10, "cks_mult": 1.0},
        "why": "The Chande Kroll stop trails the price by a volatility band; a close on the right side of the stop reads a trend that still holds.",
    },
    {
        "family": "zlema",
        "name": "Only trade when the ZLEMA slope is above 0",
        "rule": "Skip entries when the zero-lag EMA(20) slope is negative.",
        "params": {"zlema_mode": "above", "zlema_bars": 20, "zlema_min": 0.0},
        "why": "The zero-lag EMA removes the lag of a normal EMA by doubling the newest price; its slope reads direction sooner.",
    },
    {
        "family": "laguerre",
        "name": "Only trade when the Laguerre RSI is above 0.5",
        "rule": "Skip entries when the Laguerre RSI with gamma 0.5 is below 0.5.",
        "params": {"laguerre_mode": "above", "laguerre_gamma": 0.5, "laguerre_min": 0.5},
        "why": "Ehlers Laguerre RSI filters the price with four cascaded all-pass stages; above 0.5 the buyers hold the tape.",
    },
    {
        "family": "vol_osc",
        "name": "Only trade when the volume oscillator is above 0",
        "rule": "Skip entries when the 5/20 volume oscillator is below 0%.",
        "params": {"vol_osc_mode": "above", "vol_osc_short": 5, "vol_osc_long": 20, "vol_osc_min": 0.0},
        "why": "The volume oscillator compares a fast and a slow EMA of volume; above zero the crowd is joining the move.",
    },
    {
        "family": "ad",
        "name": "Only trade when the A/D line slope is above 0",
        "rule": "Skip entries when the 20-bar accumulation/distribution line slope is negative.",
        "params": {"ad_mode": "above", "ad_bars": 20, "ad_min": 0.0},
        "why": "The accumulation/distribution line weighs volume by where the close sits in the bar range; a rising line reads real buying.",
    },
    {
        "family": "value_growth",
        "name": "Only trade when value beats growth (VTV/VUG above its SMA(50))",
        "rule": "Skip entries when the VTV/VUG ratio is below its SMA(50).",
        "params": {"value_growth_mode": "all_above", "value_growth_days": 50},
        "why": "Value against growth reads the rotation between cheap cash-flow stocks and long-duration growth.",
    },
    {
        "family": "nasdaq",
        "name": "Only trade when tech leads (QQQ/SPX above its SMA(50))",
        "rule": "Skip entries when the QQQ/SPX ratio is below its SMA(50).",
        "params": {"nasdaq_mode": "all_above", "nasdaq_days": 50},
        "why": "Tech against the broad S&P 500 reads the risk appetite of the equity market.",
    },
    {
        "family": "credit_ratio",
        "name": "Only trade when credit risk is calm (HYG/LQD above its SMA(50))",
        "rule": "Skip entries when the HYG/LQD ratio is below its SMA(50).",
        "params": {"credit_ratio_mode": "all_above", "credit_ratio_days": 50},
        "why": "High-yield credit against investment-grade bonds reads the credit risk appetite.",
    },
    {
        "family": "xbi",
        "name": "Only trade when XBI is above its SMA(50)",
        "rule": "Skip entries when the biotech ETF is below its SMA(50).",
        "params": {"xbi_mode": "all_above", "xbi_days": 50},
        "why": "Biotech is the long-duration risk sector of the equity market.",
    },
    {
        "family": "kre",
        "name": "Only trade when KRE is above its SMA(50)",
        "rule": "Skip entries when the regional banks ETF is below its SMA(50).",
        "params": {"kre_mode": "all_above", "kre_days": 50},
        "why": "Regional banks read the credit and rate stress of the real economy.",
    },
    {
        "family": "presidential",
        "name": "Skip year 1 of the presidential term",
        "rule": "Skip entries in year 1 of the four-year US presidential term.",
        "params": {"presidential_mode": "skip", "presidential_year": 1},
        "why": "The presidential cycle is the old seasonal test: year 1 after the election is the weakest and year 3 the strongest.",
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
    for report_path, tag, prefix in (
        (REPORT_1500, "round-0.15.0", "seed-150"),
        (REPORT_1600, "round-0.16.0", "seed-160"),
        (REPORT_1700, "round-0.17.0", "seed-170"),
        (REPORT_1800, "round-0.18.0", "seed-180"),
        (REPORT_1900, "round-0.19.0", "seed-190"),
        (REPORT_2000, "round-0.20.0", "seed-200"),
        (REPORT_2100, "round-0.21.0", "seed-210"),
    ):
        if not report_path.is_file():
            continue
        earlier = json.loads(report_path.read_text(encoding="utf-8"))
        for item in earlier.get("proposals") or []:
            if (item.get("result") or {}).get("passes"):
                # A passing idea is not a failure: it is the baseline now.
                continue
            full = {**gate.BASE_PARAMS, **(item.get("params") or {})}
            add(
                f"{prefix}-{item.get('family')}-{item.get('name')}",
                str(item.get("family") or agent.family_of(full)),
                full,
                str(item.get("why") or ""),
                tag,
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
    lines.append("# Round 0.22.0 pre-registration: the native research agent on the 0.6.0 baseline with new families")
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
    lines.append("    round 0.15.0 promotion (chandelier_mode confirm) and the round 0.19.0 promotion (Know Sure Thing confirms the trade).")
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
        "- New families in this round, none touched by an earlier round: the Heikin-Ashi candle "
        "colour, the Chande Kroll stop, the zero-lag EMA slope, the Laguerre RSI, the volume "
        "oscillator, the accumulation/distribution line slope, the value/growth ratio (VTV/VUG), "
        "the Nasdaq/S&P 500 ratio (QQQ/SPX), the credit risk ratio (HYG/LQD), XBI against its "
        "SMA(50), KRE against its SMA(50) and the presidential cycle year."
    )
    lines.append(
        "- VTV, VUG, QQQ, XBI, KRE, XLY, XLP, XLE, XLV, TIP, TLT, GDX and EWG are Yahoo daily "
        "closes; the Heikin-Ashi candle colour, the Chande Kroll stop, the zero-lag EMA slope, "
        "the Laguerre RSI, the volume oscillator and the accumulation/distribution line slope "
        "are computed from the coin's own 4h candles. Every daily value is "
        "stamped at the next day 00:00 UTC, so a signal on day D never reads a close that was not known yet."
    )
    lines.append(
        f"- The memory: {memory_count} ideas from rounds 0.3.9, 0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.8.0, "
        "0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0 and 0.21.0 already tested and failed. The "
        "agent never proposes a signature already in memory, and leaves a family alone after two "
        "failures. The catalog now maps the Heikin-Ashi candle colour, the Chande Kroll stop, the "
        "zero-lag EMA slope, the Laguerre RSI, the volume oscillator, the accumulation/distribution "
        "line slope, the value/growth ratio, the Nasdaq/S&P 500 ratio, the credit risk ratio, XBI, "
        "KRE and the presidential cycle year to engine params, so the agent can "
        "propose ideas no earlier round tested."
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
        f"0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0 and 0.21.0 ({gate.PRIOR_TRIALS + len(proposals) + len(probes)} or more "
        "trials); Bonferroni p below 0.05 / trials."
    )
    lines.append("")
    lines.append("### The bars are the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way")
    lines.append("")
    lines.append(
        "The bars were measured in round 0.22.0 through this same gate pipeline: the single-symbol engine rows on the 28 base coins with the 0.6.0 params, the round 0.15.0 promotion (chandelier_mode confirm), the round 0.19.0 promotion (Know Sure Thing confirms the trade) and the shipped replay. No proposal passed in round 0.21.0, so the baseline is unchanged. That baseline is "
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
        "the baseline measured the same way as the proposals: a proposal must beat the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions on the same pipeline."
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
    lines.append("# Round 0.22.0 strategy note: the native research agent on the 0.6.0 baseline with new families")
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
        f"0.8.0, 0.9.0, 0.10.0, 0.11.0, 0.12.0, 0.13.0, 0.14.0, 0.15.0, 0.16.0, 0.17.0, 0.18.0, 0.19.0, 0.20.0 and 0.21.0, {report['memory']['prior_trials']} prior trials counted in the deflated Sharpe."
    )
    gate_base = report.get("gate_baseline") or {}
    if gate_base:
        lines.append(
            f"- Gate baseline (the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions measured the same way as the proposals): "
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
        key = f"r210-{index}-{item['family']}"
        slug = f"r210-{item['family']}"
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
                [sys.executable, str(ROOT / "tools" / "run_2200_worker.py"), str(job_file), str(out_file)],
                cwd=str(ROOT),
                stdout=log,
                stderr=log,
                stdin=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            running.append((key, proc, log, out_file))
            print(f"started gate {key}", flush=True)
        done = next((item for item in running if item[1].poll() is not None), None)
        if done is None:
            time.sleep(1.0)
            continue
        running.remove(done)
        key, proc, log, out_file = done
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
            key = f"r210-{index}-{item['family']}"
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
        "schema": "ezur-bot-round-0.22.0-report",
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
                "The 0.6.0 shipped strategy plus the round 0.15.0 promotion (chandelier_mode confirm) and the round 0.19.0 promotion (Know Sure Thing confirms the trade) measured through the same gate pipeline (single-symbol engine rows on the 28 base coins + replay). No proposal passed in round 0.21.0, so the baseline is unchanged. The 0.6.0 research numbers (868 trades, 58.13% CAGR) came from the 0.2.76 rows replay; the engine rows are lower because the 400-day volatility warmup skips 2020 and the per-coin soft brake halts a coin that draws down 25%. The bars are this baseline, so a proposal must beat the 0.6.0 strategy plus the 0.15.0 and 0.19.0 promotions on the same pipeline."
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
            "rounds": ["0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.10.0", "0.11.0", "0.12.0", "0.13.0", "0.14.0", "0.15.0", "0.16.0", "0.17.0", "0.18.0", "0.19.0", "0.20.0", "0.21.0"],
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
            "promoted_version": "agent-round-0.22.0" if ship else None,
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
