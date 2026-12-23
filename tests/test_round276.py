"""Round 0.2.76: portfolio replay, sizing modes, presets and the portfolio API."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.76-report.json"


def test_portfolio_report_matches_the_research_report() -> None:
    from server.portfolio_report import (
        PASSING_COINS,
        VARIANTS,
        WALK_FORWARD_COINS,
        build_portfolio_report,
    )

    report = json.loads(REPORT.read_text(encoding="utf-8"))
    for variant in VARIANTS:
        summary = report["portfolio"][variant["id"]]["summary"]
        assert variant["trades"] == summary["trades"]
        assert abs(variant["pnl_net"] - summary["pnl_net"]) < 0.01
        assert abs(variant["profit_factor"] - summary["profit_factor"]) < 0.001
        assert abs(variant["avg_year"] - summary["avg_year"]) < 0.01
        assert abs(variant["cagr_pct"] - summary["cagr_pct"]) < 0.01
        assert abs(variant["max_drawdown_pct"] - summary["max_drawdown_pct"]) < 0.01
        assert abs(variant["peak_drawdown_pct"] - summary["max_drawdown_peak_pct"]) < 0.01
        assert variant["losing_years"] == summary["losing_years"]
        assert variant["capital_for_24k"] == summary["capital_for_24k"]

    balanced = {
        row["symbol"]: row
        for row in report["runs"]
        if row["section"] == "coins" and row["candidate"] == "balanced"
    }
    assert {coin["symbol"] for coin in PASSING_COINS} == set(report["passing_coins"])
    for coin in PASSING_COINS:
        row = balanced[coin["symbol"]]
        assert coin["trades"] == row["trades"]
        assert abs(coin["pnl_net"] - row["pnl_net"]) < 0.01
        assert abs(coin["profit_factor"] - row["profit_factor"]) < 0.001
        assert abs(coin["avg_year"] - row["avg_year"]) < 0.01
        assert coin["losing_years"] == row["losing_years"]

    walk = report["walk_forward_coins"]
    assert [row["year"] for row in WALK_FORWARD_COINS] == [row["year"] for row in walk]
    for mine, theirs in zip(WALK_FORWARD_COINS, walk, strict=True):
        assert mine["passing"] == theirs["passing"]
        assert mine["trades"] == theirs["trades"]
        assert abs(mine["pnl"] - theirs["pnl"]) < 0.01

    payload = build_portfolio_report()
    assert payload["available"] is True
    assert payload["walk_forward_coins"]["total_pnl"] == pytest.approx(22670.57, abs=0.01)
    assert payload["walk_forward_coins"]["cagr_pct"] == pytest.approx(24.0, abs=0.1)


def test_portfolio_api_returns_the_replay(client) -> None:
    payload = client.get("/api/portfolio").json()
    assert payload["available"] is True
    assert payload["passing"] == ["BTC", "ETH", "XRP", "ETC", "SOL", "NEAR", "AVAX", "FIL"]
    ids = {variant["id"] for variant in payload["variants"]}
    assert {"btc_alone", "portfolio_11", "portfolio_pass_5", "portfolio_pass_vol20"} <= ids
    assert payload["walk_forward_coins"]["years"] == 3
    assert "in-sample" in payload["note"]


def test_sizing_fields_round_trip_through_the_config_api(client) -> None:
    patched = client.put(
        "/api/config",
        json={
            "patch": {
                "risk": {
                    "sizing": "vol_target",
                    "target_vol_annual": 0.3,
                    "kelly_fraction": 0.25,
                    "short_risk_factor": 0.7,
                    "max_gross_leverage": 2.0,
                }
            }
        },
    )
    assert patched.status_code == 200
    risk = patched.json()["risk"]
    assert risk["sizing"] == "vol_target"
    assert risk["target_vol_annual"] == pytest.approx(0.3)
    assert risk["kelly_fraction"] == pytest.approx(0.25)
    assert risk["short_risk_factor"] == pytest.approx(0.7)
    assert risk["max_gross_leverage"] == pytest.approx(2.0)


def test_vol_target_preset_applies(client) -> None:
    applied = client.post("/api/presets/apply", json={"id": "vol_target"})
    assert applied.status_code == 200
    config = applied.json()["config"]
    assert config["risk"]["sizing"] == "vol_target"
    assert config["risk"]["target_vol_annual"] == pytest.approx(0.3)
    assert config["risk"]["risk_per_trade_pct"] == 1.0
    assert config["strategy"]["params"]["target_mode"] == "trailing"
    assert config["strategy"]["params"]["trail_atr_k"] == 4.0


def _crypto_client(tmp_path):
    from fastapi.testclient import TestClient
    from server.main import create_app

    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "auto_start": False,
                "instruments": {
                    "primary": "BTC",
                    "items": [
                        {
                            "symbol": "BTC",
                            "role": "primary",
                            "venue_symbol": "BTC-USDT-SWAP",
                            "enabled": True,
                            "tick_size": 0.1,
                            "tick_value": 0.001,
                            "lot_size": 1,
                            "contract_size": 0.01,
                            "currency": "USDT",
                            "decimals": 1,
                            "session_template": "CRYPTO24",
                        }
                    ],
                    "templates": [
                        {
                            "name": "CRYPTO24",
                            "timezone": "UTC",
                            "open": "00:00",
                            "close": "23:59",
                            "weekdays": [0, 1, 2, 3, 4, 5, 6],
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    return TestClient(app)


def test_sol_preset_uses_its_own_funding_without_the_filter(tmp_path) -> None:
    with _crypto_client(tmp_path) as client:
        applied = client.post("/api/presets/apply", json={"id": "sol"})
        assert applied.status_code == 200
        config = applied.json()["config"]
        assert config["instruments"]["primary"] == "SOL"
        assert config["execution"]["funding"] == "csv"
        assert "SOLUSDT" in config["execution"]["funding_csv"]
        assert config["execution"]["funding_instrument"] == "SOL"
        assert config["risk"]["max_funding_bps_8h"] == 0.0


def test_new_coin_presets_apply_without_funding(tmp_path) -> None:
    with _crypto_client(tmp_path) as client:
        for preset_id, coin in (("etc", "ETC"), ("near", "NEAR"), ("fil", "FIL")):
            applied = client.post("/api/presets/apply", json={"id": preset_id})
            assert applied.status_code == 200
            config = applied.json()["config"]
            assert config["instruments"]["primary"] == coin
            assert config["execution"]["funding"] == "none"
            assert config["risk"]["risk_per_trade_pct"] == 1.0


def test_engine_runs_with_vol_target_and_kelly_sizing(settings, tmp_path, synthetic_csv) -> None:
    from server.backtest import run_backtest
    from server.strategy.reference import ReferenceStrategy

    path = synthetic_csv(tmp_path / "sizing.csv")
    for sizing, extra in (
        ("vol_target", {"target_vol_annual": 0.3}),
        ("kelly", {"kelly_fraction": 0.25, "kelly_min_trades": 5}),
    ):
        settings.risk.sizing = sizing
        for key, value in extra.items():
            setattr(settings.risk, key, value)
        result = run_backtest(settings, path, ReferenceStrategy({}))
        assert result.metrics["trades"] >= 0
        assert all(trade.r_multiple == trade.r_multiple for trade in result.trades)


def test_live_status_reports_funding_and_recent_orders(client, tmp_path) -> None:
    audit = tmp_path / "live_orders.jsonl"
    audit.write_text(
        json.dumps(
            {
                "ts": "2026-12-22T10:00:00+00:00",
                "event": "dry_run_open",
                "symbol": "BTC",
                "side": "buy",
                "size": 1,
                "notional": 100.0,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    patched = client.put("/api/config", json={"patch": {"live": {"audit_path": str(audit)}}})
    assert patched.status_code == 200
    status = client.get("/api/live/status").json()
    assert status["recent_orders"][0]["event"] == "dry_run_open"
    assert status["recent_orders"][0]["symbol"] == "BTC"
    assert "funding" in status
    assert status["funding"]["rate_bps_8h"] is None
    assert status["funding"]["next_utc"].endswith("+00:00")
    assert status["funding"]["filter_bps_8h"] == 0.0
