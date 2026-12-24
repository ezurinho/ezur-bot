"""Round 0.2.79: more profit with the honest method, round 2, walk-forward list."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server.config import SessionTemplate, Settings, load_settings
from server.db import Store
from server.portfolio_engine import PortfolioEngine
from server.walk_forward import (
    load_walk_forward,
    passing_symbols,
    rebalance_date,
    walk_forward_list,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.79-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.79-preregistration.md"
WALK_FORWARD = ROOT / "data" / "okx" / "walk_forward.json"


def _settings(coins: tuple[str, ...] = ("BTC", "ETH", "FIL", "XRP"), **portfolio) -> Settings:
    base = Settings()
    template = SessionTemplate(
        name="CRYPTO24",
        timezone="UTC",
        open="00:00",
        close="23:59",
        weekdays=[0, 1, 2, 3, 4, 5, 6],
    )
    items = []
    for index, symbol in enumerate(coins):
        item = base.instruments.items[0].model_copy(
            update={
                "symbol": symbol,
                "role": "primary" if index == 0 else "context",
                "tick_size": 0.1,
                "tick_value": 0.001,
                "contract_size": 0.01,
                "venue_symbol": f"{symbol}-USDT-SWAP",
                "session_template": "CRYPTO24",
            }
        )
        items.append(item)
    base.instruments = base.instruments.model_copy(
        update={"items": items, "primary": coins[0], "templates": [template]}
    )
    base.portfolio = base.portfolio.model_copy(
        update={"enabled": True, "symbols": list(coins), **portfolio}
    )
    return base


# --- research report ------------------------------------------------------


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["hypotheses"] == {"rules": 42, "variants": 16, "combos": 8, "yearly_eligible": 36}
    assert report["window"]["start"].startswith("2024-01-01")
    assert report["window"]["end"].startswith("2026-12-01")

    honest = report["honest_rule"]
    summary = honest["summary"]
    assert honest["name"] == "year_pf16_n75"
    assert report["decision"]["honest_rule"] == "year_pf16_n75"
    assert honest["list_2026"] == ["BTC", "ETH", "FIL", "XRP"]
    assert summary["trades"] == 509
    assert summary["pnl_net"] == pytest.approx(31701.84, abs=0.01)
    assert summary["profit_factor"] == pytest.approx(1.474, abs=0.001)
    assert summary["max_drawdown_peak_pct"] == pytest.approx(18.97, abs=0.01)
    assert summary["marked_max_drawdown_peak_pct"] == pytest.approx(39.03, abs=0.01)
    assert summary["losing_years"] == [2025]
    assert summary["years"]["2025"] == pytest.approx(-1520.44, abs=0.01)

    chosen = report["chosen"]
    assert chosen["construction"] == "vol_042"
    assert chosen["stage"] == "variant"
    assert chosen["params"] == {
        "max_concurrent": 5,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 1.0,
        "vol_target": 0.42,
        "max_correlation": 0.9,
    }
    chosen_summary = chosen["summary"]
    assert chosen_summary["trades"] == 487
    assert chosen_summary["pnl_net"] == pytest.approx(51567.70, abs=0.01)
    assert chosen_summary["profit_factor"] == pytest.approx(2.075, abs=0.001)
    assert chosen_summary["max_drawdown_peak_pct"] == pytest.approx(12.01, abs=0.01)
    assert chosen_summary["marked_max_drawdown_peak_pct"] == pytest.approx(33.46, abs=0.01)
    assert chosen_summary["losing_years"] == []
    assert chosen_summary["years"]["2024"] == pytest.approx(19829.60, abs=0.01)
    assert chosen_summary["years"]["2025"] == pytest.approx(1685.95, abs=0.01)
    assert chosen_summary["years"]["2026"] == pytest.approx(30052.14, abs=0.01)
    assert report["capital_for_24k"] == pytest.approx(34906.0, abs=1.0)

    assert report["decision"]["construction"] == "vol_042"
    assert report["decision"]["stage"] == "variant"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["ship"] is True
    engine = report["engine"]
    assert engine["2026_full"]["match"]["accepted"] is True
    assert engine["2026_full"]["engine"]["pnl_net"] == pytest.approx(50139.13, abs=0.01)
    assert engine["2026_full"]["replay"]["pnl_net"] == pytest.approx(52894.62, abs=0.01)
    assert engine["2026_full"]["match"]["net_diff_pct"] == pytest.approx(5.21, abs=0.01)
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["walk"]["match"]["accepted"] is True

    assert report["monte_carlo"]["honest"]["runs"] == 2000
    assert report["monte_carlo"]["honest"]["chance_ruin"] == 0.0
    assert report["monte_carlo"]["honest"]["chance_losing_year"] == pytest.approx(0.048, abs=0.001)

    regime = report["regime"]
    assert regime["above_honest_default"]["pnl_net"] == pytest.approx(35089.12, abs=0.01)
    assert regime["above_base"]["pnl_net"] == pytest.approx(30623.97, abs=0.01)
    assert regime["below_short_honest_default"]["pnl_net"] == pytest.approx(32756.36, abs=0.01)
    assert regime["below_short_base"]["pnl_net"] == pytest.approx(32542.77, abs=0.01)

    assert report["list_2027"] == ["BTC", "ETH", "FIL"]
    assert report["walk_forward_file"] == "data/okx/walk_forward.json"


def test_profile_and_validation_carry_the_chosen_construction() -> None:
    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.portfolio.enabled is True
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.core_symbols == ["BTC", "ETH", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.48
    assert profile.portfolio.max_correlation == 0.0
    assert profile.portfolio.short_weight == 0.85
    assert profile.portfolio.selection == "walk_forward"
    assert profile.portfolio.rebalance == "yearly"
    assert profile.portfolio.min_trades == 75
    assert profile.portfolio.min_pf == 1.6
    assert profile.portfolio.max_dd_pct == 30.0
    assert profile.portfolio.risk_pct == 1.0
    assert profile.portfolio.max_concurrent == 4
    assert profile.portfolio.max_open_risk_pct == 6.0
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.live.live_enabled is False
    assert profile.live.broker == "none"

    validation = json.loads((ROOT / "config" / "okx-validation.json").read_text(encoding="utf-8"))
    assert validation["portfolio"] == profile.portfolio.model_dump()


# --- walk-forward coin list -----------------------------------------------


def test_walk_forward_file_holds_the_yearly_lists() -> None:
    data = json.loads(WALK_FORWARD.read_text(encoding="utf-8"))
    assert data["rule"] == {
        "min_trades": 75,
        "min_pf": 1.6,
        "max_dd_pct": 30.0,
        "rebalance": "yearly",
    }
    assert data["initial_capital"] == 25000.0
    assert sorted(data["dates"]) == ["2024-01-01", "2025-01-01", "2026-01-01", "2027-01-01"]
    for stamp in data["dates"]:
        assert len(data["dates"][stamp]) == 28
        assert {"BTC", "ETH", "FIL", "XRP"} <= set(data["dates"][stamp])

    rule = data["rule"]
    kwargs = {
        "min_trades": rule["min_trades"],
        "min_pf": rule["min_pf"],
        "max_dd_pct": rule["max_dd_pct"],
        "initial_capital": data["initial_capital"],
    }
    assert walk_forward_list(data, datetime(2024, 1, 1, tzinfo=timezone.utc), **kwargs) == [
        "AVAX",
        "BTC",
        "ETC",
        "ETH",
        "FIL",
        "NEAR",
        "SOL",
        "XRP",
    ]
    assert walk_forward_list(data, datetime(2025, 1, 1, tzinfo=timezone.utc), **kwargs) == [
        "BTC",
        "DOGE",
        "ETC",
        "ETH",
        "FIL",
        "XRP",
    ]
    assert walk_forward_list(data, datetime(2026, 1, 1, tzinfo=timezone.utc), **kwargs) == [
        "BTC",
        "ETH",
        "FIL",
        "XRP",
    ]
    assert walk_forward_list(data, datetime(2027, 1, 1, tzinfo=timezone.utc), **kwargs) == [
        "BTC",
        "ETH",
        "FIL",
    ]
    assert walk_forward_list(data, datetime(2023, 12, 31, tzinfo=timezone.utc), **kwargs) is None
    assert walk_forward_list(None, datetime(2027, 1, 1, tzinfo=timezone.utc), **kwargs) is None


def test_walk_forward_helpers_read_the_rule() -> None:
    data = load_walk_forward()
    assert data is not None
    assert rebalance_date(datetime(2026, 6, 1, tzinfo=timezone.utc), ["2024-01-01", "2026-01-01"]) == "2026-01-01"
    assert rebalance_date(datetime(2023, 6, 1, tzinfo=timezone.utc), ["2024-01-01"]) is None
    coins = {
        "GOOD": {"trades": 80, "pf": 1.7, "net": 100.0, "dd": 1000.0},
        "FEW": {"trades": 74, "pf": 3.0, "net": 100.0, "dd": 100.0},
        "WEAK": {"trades": 80, "pf": 1.59, "net": 100.0, "dd": 100.0},
        "LOSS": {"trades": 80, "pf": 1.7, "net": -1.0, "dd": 100.0},
        "DEEP": {"trades": 80, "pf": 1.7, "net": 100.0, "dd": 7000.0},
        "BAD": {"trades": "x"},
    }
    assert passing_symbols(
        coins, min_trades=75, min_pf=1.6, max_dd_pct=25.0, initial_capital=25000.0
    ) == ["GOOD"]


# --- engine selection -----------------------------------------------------


def test_engine_blocks_coins_outside_the_yearly_list() -> None:
    settings = _settings(("BTC", "ETH", "FIL", "XRP"), selection="walk_forward")
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(settings, store, mode="backtest")
        engine._walk_forward = {
            "initial_capital": 25000.0,
            "dates": {
                "2026-01-01": {
                    "BTC": {"trades": 100, "pf": 2.0, "net": 500.0, "dd": 100.0},
                    "ETH": {"trades": 100, "pf": 1.8, "net": 400.0, "dd": 100.0},
                    "FIL": {"trades": 100, "pf": 1.2, "net": 100.0, "dd": 100.0},
                    "XRP": {"trades": 100, "pf": 1.9, "net": 300.0, "dd": 100.0},
                },
                "2027-01-01": {
                    "BTC": {"trades": 100, "pf": 2.0, "net": 500.0, "dd": 100.0},
                    "ETH": {"trades": 100, "pf": 1.8, "net": 400.0, "dd": 100.0},
                    "FIL": {"trades": 100, "pf": 1.7, "net": 300.0, "dd": 100.0},
                    "XRP": {"trades": 100, "pf": 1.2, "net": 100.0, "dd": 100.0},
                },
            },
        }
        engine._selection_stamp = None
        engine._apply_selection(datetime(2026, 6, 1, tzinfo=timezone.utc))
        assert engine._selection == ["BTC", "ETH", "XRP"]
        assert engine.members["BTC"]._symbol_allowed is True
        assert engine.members["FIL"]._symbol_allowed is False
        info = engine.portfolio_info()
        assert info["selection"] == "walk_forward"
        assert info["active_symbols"] == ["BTC", "ETH", "XRP"]
        assert info["rebalance_date"] == "2026-01-01"
        selected = {row["symbol"]: row["selected"] for row in info["members"]}
        assert selected == {"BTC": True, "ETH": True, "FIL": False, "XRP": True}

        engine.members["FIL"]._evaluate(None, None)  # type: ignore[arg-type]
        assert engine.members["FIL"].state.block_reason == "not_selected"

        engine._apply_selection(datetime(2027, 1, 2, tzinfo=timezone.utc))
        assert engine._selection == ["BTC", "ETH", "FIL"]
        assert engine.members["FIL"]._symbol_allowed is True
        assert engine.members["FIL"].state.block_reason is None
        assert engine.members["XRP"]._symbol_allowed is False
        assert engine.portfolio_info()["rebalance_date"] == "2027-01-01"
    finally:
        store.close()


def test_fixed_selection_keeps_every_coin_allowed() -> None:
    settings = _settings(("BTC", "ETH"), selection="fixed")
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(settings, store, mode="backtest")
        assert engine._walk_forward is None
        assert all(member._symbol_allowed for member in engine.members.values())
        info = engine.portfolio_info()
        assert info["selection"] == "fixed"
        assert info["active_symbols"] == ["BTC", "ETH"]
        assert info["rebalance_date"] is None
    finally:
        store.close()
