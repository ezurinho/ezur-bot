"""Strategy presets measured on the bundled OKX 4h history.

Every number here comes from the round 0.2.76 research report
(``docs/research/round-0.2.76-report.json``): OKX spot 4h candles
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


def _funding(symbol: str) -> dict[str, str]:
    return {
        "funding": "csv",
        "funding_csv": f"data/funding/{symbol}USDT_funding_binance.csv",
        "funding_instrument": symbol,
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
    funding: bool | dict[str, Any] = True,
    coin: str | None = None,
) -> dict[str, Any]:
    if isinstance(funding, dict):
        execution = dict(funding)
    elif funding:
        execution = dict(FUNDING)
    else:
        execution = {"funding": "none", "funding_csv": None, "funding_instrument": None}
    patch: dict[str, Any] = {
        "strategy": {"id": strategy, "params": dict(params)},
        "risk": dict(risk),
        "execution": execution,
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
        "summary": "Same balanced rules on ETH-USDT-SWAP with its real contract size and ETH funding.",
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
            funding=_funding("ETH"),
            coin="ETH",
        ),
        "measured": _measured(
            trades=199,
            win_rate=0.3417,
            profit_factor=1.91,
            pnl_net=27867.19,
            return_pct=111.47,
            max_drawdown=3240.65,
            max_drawdown_pct=12.96,
            avg_year=3981.03,
            cagr_pct=11.29,
            losing_years=[],
        ),
    },
    {
        "id": "sol",
        "name": "SOL balanced",
        "summary": "Same balanced rules on SOL-USDT-SWAP with its real contract size and SOL funding.",
        "risk_pct": 1.0,
        "coin": "SOL",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 0.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            funding=_funding("SOL"),
            coin="SOL",
        ),
        "measured": _measured(
            trades=212,
            win_rate=0.2925,
            profit_factor=1.386,
            pnl_net=10432.75,
            return_pct=41.73,
            max_drawdown=3448.09,
            max_drawdown_pct=13.79,
            avg_year=1490.39,
            cagr_pct=5.11,
            losing_years=[2020, 2024, 2025],
        ),
    },
    {
        "id": "xrp",
        "name": "XRP balanced",
        "summary": "Same balanced rules on XRP-USDT-SWAP with its real contract size and XRP funding.",
        "risk_pct": 1.0,
        "coin": "XRP",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 0.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            funding=_funding("XRP"),
            coin="XRP",
        ),
        "measured": _measured(
            trades=221,
            win_rate=0.2941,
            profit_factor=1.524,
            pnl_net=19107.59,
            return_pct=76.43,
            max_drawdown=5607.93,
            max_drawdown_pct=22.43,
            avg_year=2729.66,
            cagr_pct=8.45,
            losing_years=[2025],
        ),
    },
    {
        "id": "vol_target",
        "name": "BTC vol target 30%",
        "summary": "Balanced rules with the risk scaled by 30% over realized volatility (0.25x to 2x).",
        "risk_pct": 1.0,
        "coin": "BTC",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 3.0,
                "breakeven_at_r": 1.0,
                "sizing": "vol_target",
                "target_vol_annual": 0.30,
                **PYRAMID,
            },
        ),
        "measured": _measured(
            trades=214,
            win_rate=0.3224,
            profit_factor=2.878,
            pnl_net=48526.93,
            return_pct=194.11,
            max_drawdown=2648.52,
            max_drawdown_pct=10.59,
            avg_year=6932.42,
            cagr_pct=16.66,
            losing_years=[2022, 2025],
        ),
    },
    {
        "id": "etc",
        "name": "ETC balanced",
        "summary": "Balanced rules on ETC-USDT-SWAP with its real contract size; no funding file.",
        "risk_pct": 1.0,
        "coin": "ETC",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 0.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            funding=False,
            coin="ETC",
        ),
        "measured": _measured(
            trades=225,
            win_rate=0.28,
            profit_factor=1.385,
            pnl_net=13492.63,
            return_pct=53.97,
            max_drawdown=5836.97,
            max_drawdown_pct=23.35,
            avg_year=1927.52,
            cagr_pct=6.36,
            losing_years=[2020, 2023, 2025],
        ),
    },
    {
        "id": "near",
        "name": "NEAR balanced",
        "summary": "Balanced rules on NEAR-USDT-SWAP with its real contract size; no funding file.",
        "risk_pct": 1.0,
        "coin": "NEAR",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 0.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            funding=False,
            coin="NEAR",
        ),
        "measured": _measured(
            trades=192,
            win_rate=0.3229,
            profit_factor=1.391,
            pnl_net=9410.09,
            return_pct=37.64,
            max_drawdown=3152.9,
            max_drawdown_pct=12.61,
            avg_year=1568.35,
            cagr_pct=5.47,
            losing_years=[2024, 2025],
        ),
    },
    {
        "id": "fil",
        "name": "FIL balanced",
        "summary": "Balanced rules on FIL-USDT-SWAP with its real contract size; no funding file.",
        "risk_pct": 1.0,
        "coin": "FIL",
        "patch": _patch(
            strategy="channel_trend",
            params=TRAIL_PARAMS,
            risk={
                "risk_per_trade_pct": 1.0,
                "max_funding_bps_8h": 0.0,
                "breakeven_at_r": 1.0,
                **PYRAMID,
            },
            funding=False,
            coin="FIL",
        ),
        "measured": _measured(
            trades=187,
            win_rate=0.2995,
            profit_factor=2.925,
            pnl_net=6041.87,
            return_pct=24.17,
            max_drawdown=628.15,
            max_drawdown_pct=2.51,
            avg_year=1006.98,
            cagr_pct=3.67,
            losing_years=[2023, 2025, 2026],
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
