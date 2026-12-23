"""Strategy presets measured on the bundled OKX 4h history.

Every number here comes from the round 0.2.75 research report
(``docs/research/round-0.2.75-report.json``): OKX spot 4h candles
(``data/okx/{SYMBOL}_4h.csv``) from 2020-01-01 to 2026-12-01 (the sealed
holdout starts on 2026-12-01 and is never opened), 5 bps taker fee per side,
one tick of slippage, next-open fills, 25,000 USDT start, real OKX contract
sizes, real Binance funding payments with the funding filter shown in each
preset. The annual backtest card uses the bundled swap file for BTC, so its
numbers differ a little.

A preset is a patch over the saved profile: strategy id and params, risk and
the funding fields. Applying one goes through the same validated path as the
configuration form. The measured numbers are a record of the research, not a
promise: the report says which years lost money and how deep the drawdown was.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

START_CAPITAL = 25_000.0
TARGET_PER_YEAR = 24_000.0

FUNDING = {
    "funding": "csv",
    "funding_csv": "data/funding/BTCUSDT_funding_binance.csv",
    "funding_instrument": "BTC",
}

BASE_PARAMS = {
    "channel": 30,
    "atr_period": 14,
    "stop_atr": 3.0,
    "rr": 6.0,
    "filter": 200,
    "long_only": False,
    "adx_period": 14,
    "adx_min": 25.0,
}

TRAIL_PARAMS = {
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


def _measured(
    *,
    trades: int,
    win_rate: float,
    profit_factor: float,
    pnl_net: float,
    return_pct: float,
    max_drawdown: float,
    max_drawdown_pct: float,
    avg_year: float,
    cagr_pct: float,
    losing_years: list[int],
) -> dict[str, Any]:
    capital = round(TARGET_PER_YEAR / avg_year * START_CAPITAL, 0) if avg_year > 0 else None
    return {
        "trades": trades,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "pnl_net": pnl_net,
        "return_pct": return_pct,
        "max_drawdown": max_drawdown,
        "max_drawdown_pct": max_drawdown_pct,
        "avg_year": avg_year,
        "cagr_pct": cagr_pct,
        "losing_years": losing_years,
        "capital_for_24k": capital,
    }


def _coin_item(symbol: str) -> dict[str, Any]:
    from .paths import app_dir

    specs: dict[str, Any] = {}
    for base in (app_dir(), Path(__file__).resolve().parents[1]):
        path = base / "data" / "okx" / "contract_specs.json"
        if path.is_file():
            try:
                specs = json.loads(path.read_text(encoding="utf-8")).get("instruments", {})
                break
            except (OSError, json.JSONDecodeError):
                continue
    row = specs.get(symbol) or {}
    ct_val = float(row.get("ct_val") or 1.0)
    tick = float(row.get("tick_sz") or 0.01)
    decimals = 6 if tick < 0.001 else 4 if tick < 0.01 else 2 if tick < 1 else 1
    return {
        "symbol": symbol,
        "role": "primary",
        "venue_symbol": str(row.get("inst_id") or f"{symbol}-USDT-SWAP"),
        "enabled": True,
        "tick_size": tick,
        "tick_value": tick * ct_val,
        "lot_size": 1,
        "min_notional": None,
        "contract_size": ct_val,
        "point_value": None,
        "reference_price": None,
        "currency": "USDT",
        "decimals": decimals,
        "session_template": "CRYPTO24",
    }


def _patch(
    *,
    strategy: str,
    params: dict[str, Any],
    risk: dict[str, Any],
    funding: bool = True,
    coin: str | None = None,
) -> dict[str, Any]:
    patch: dict[str, Any] = {
        "strategy": {"id": strategy, "params": dict(params)},
        "risk": dict(risk),
        "execution": (
            dict(FUNDING)
            if funding
            else {"funding": "none", "funding_csv": None, "funding_instrument": None}
        ),
    }
    if coin:
        patch["instruments"] = {"primary": coin, "items": [_coin_item(coin)]}
    return patch


PRESETS: list[dict[str, Any]] = [
    {
        "id": "conservative",
        "name": "Conservative",
        "summary": "Fixed 6R target, 0.5% risk, funding filter 3 bps.",
        "risk_pct": 0.5,
        "coin": "BTC",
        "patch": _patch(
            strategy="channel_trend",
            params=BASE_PARAMS,
            risk={"risk_per_trade_pct": 0.5, "max_funding_bps_8h": 3.0, "breakeven_at_r": 1.0},
        ),
        "measured": _measured(
            trades=115,
            win_rate=0.287,
            profit_factor=2.061,
            pnl_net=8748.29,
            return_pct=34.99,
            max_drawdown=1103.53,
            max_drawdown_pct=4.41,
            avg_year=1249.76,
            cagr_pct=4.38,
            losing_years=[2022],
        ),
    },
    {
        "id": "trailing",
        "name": "Trailing stop",
        "summary": "4 ATR trailing stop, no fixed target, 0.5% risk, funding filter 3 bps.",
        "risk_pct": 0.5,
        "coin": "BTC",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={"risk_per_trade_pct": 0.5, "max_funding_bps_8h": 3.0, "breakeven_at_r": 1.0},
        ),
        "measured": _measured(
            trades=214,
            win_rate=0.3551,
            profit_factor=1.986,
            pnl_net=11592.77,
            return_pct=46.37,
            max_drawdown=879.79,
            max_drawdown_pct=3.52,
            avg_year=1656.11,
            cagr_pct=5.59,
            losing_years=[],
        ),
    },
    {
        "id": "balanced",
        "name": "Balanced",
        "summary": "4 ATR trailing stop, one pyramid add at 1R, 1% risk, funding filter 3 bps.",
        "risk_pct": 1.0,
        "coin": "BTC",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
        ),
        "measured": _measured(
            trades=214,
            win_rate=0.3178,
            profit_factor=2.096,
            pnl_net=43330.78,
            return_pct=173.32,
            max_drawdown=3284.98,
            max_drawdown_pct=13.14,
            avg_year=6190.11,
            cagr_pct=15.45,
            losing_years=[2025],
        ),
    },
    {
        "id": "aggressive",
        "name": "Aggressive",
        "summary": "4 ATR trailing stop, one pyramid add at 1R, 1.5% risk, funding filter 3 bps.",
        "risk_pct": 1.5,
        "coin": "BTC",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.5,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
        ),
        "measured": _measured(
            trades=212,
            win_rate=0.3208,
            profit_factor=2.05,
            pnl_net=81074.9,
            return_pct=324.3,
            max_drawdown=7228.57,
            max_drawdown_pct=28.91,
            avg_year=11582.13,
            cagr_pct=22.93,
            losing_years=[2025],
        ),
    },
    {
        "id": "eth",
        "name": "ETH balanced",
        "summary": "Same balanced rules on ETH-USDT-SWAP with its real contract size.",
        "risk_pct": 1.0,
        "coin": "ETH",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            coin="ETH",
        ),
        "measured": _measured(
            trades=202,
            win_rate=0.3515,
            profit_factor=1.971,
            pnl_net=30997.64,
            return_pct=123.99,
            max_drawdown=3386.73,
            max_drawdown_pct=13.55,
            avg_year=4428.23,
            cagr_pct=12.21,
            losing_years=[],
        ),
    },
    {
        "id": "sol",
        "name": "SOL balanced",
        "summary": "Same balanced rules on SOL-USDT-SWAP with its real contract size.",
        "risk_pct": 1.0,
        "coin": "SOL",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            coin="SOL",
        ),
        "measured": _measured(
            trades=204,
            win_rate=0.3039,
            profit_factor=1.492,
            pnl_net=13177.82,
            return_pct=52.71,
            max_drawdown=2812.4,
            max_drawdown_pct=11.25,
            avg_year=1882.54,
            cagr_pct=6.23,
            losing_years=[2020, 2024, 2025],
        ),
    },
    {
        "id": "xrp",
        "name": "XRP balanced",
        "summary": "Same balanced rules on XRP-USDT-SWAP with its real contract size.",
        "risk_pct": 1.0,
        "coin": "XRP",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            coin="XRP",
        ),
        "measured": _measured(
            trades=209,
            win_rate=0.3014,
            profit_factor=1.54,
            pnl_net=17114.4,
            return_pct=68.46,
            max_drawdown=5164.91,
            max_drawdown_pct=20.66,
            avg_year=2444.91,
            cagr_pct=7.73,
            losing_years=[2025],
        ),
    },
    {
        "id": "dca",
        "name": "DCA (sideways)",
        "summary": "Buy every 7 days, take profit 10%, stop 10%, 1% risk. Small and steady.",
        "risk_pct": 1.0,
        "coin": "BTC",
        "patch": _patch(
            strategy="dca",
            params={"interval_days": 7, "buy_below_days": 0, "take_profit_pct": 10.0, "stop_pct": 10.0},
            risk={"risk_per_trade_pct": 1.0, "max_funding_bps_8h": 3.0, "breakeven_at_r": 1.0},
            funding=False,
        ),
        "measured": _measured(
            trades=149,
            win_rate=0.5436,
            profit_factor=1.156,
            pnl_net=2719.84,
            return_pct=10.88,
            max_drawdown=3077.29,
            max_drawdown_pct=12.31,
            avg_year=388.55,
            cagr_pct=1.49,
            losing_years=[2022, 2025, 2026],
        ),
    },
]


def list_presets() -> list[dict[str, Any]]:
    """The presets with their measured numbers, ready for the API."""
    return [
        {
            "id": item["id"],
            "name": item["name"],
            "summary": item["summary"],
            "risk_pct": item["risk_pct"],
            "coin": item["coin"],
            "measured": dict(item["measured"]),
            "patch": item["patch"],
        }
        for item in PRESETS
    ]


def get_preset(preset_id: str) -> dict[str, Any] | None:
    for item in PRESETS:
        if item["id"] == preset_id:
            return item
    return None
