"""Round 0.2.91: raise the annual return for real, the honest 7-year backtest."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server import goal as goal_module
from server.config import PortfolioConfig, SessionTemplate, Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.portfolio_engine import PortfolioEngine
from server.snapshot import SnapshotBuilder
from server.strategy.null_strategy import NullStrategy
from server.walk_forward import walk_forward_list

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.91-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.91-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.2.91.md"
GOAL_TS = ROOT / "frontend" / "src" / "goal.ts"
WALK_FORWARD = ROOT / "data" / "okx" / "walk_forward.json"


def _settings(coins: tuple[str, ...] = ("BTC", "ETH", "FIL", "SOL", "XRP"), **portfolio) -> Settings:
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
    assert report["schema"] == "ezur-bot-round-0.2.91-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["target_per_year"] == 24_000.0
    assert report["hypotheses"] == {"rules": 6, "variants": 24, "combos": 15, "exits": 8}
    assert len(report["rules"]) == 6
    assert len(report["construction"]) == 24
    assert len(report["combos"]) == 15
    assert len(report["exits"]) == 8

    base = report["baseline"]
    assert base["rule"] == "year_pf16_n75"
    assert base["construction"] == {
        "max_concurrent": 4,
        "max_correlation": 0.9,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 1.0,
        "vol_target": 0.44,
    }
    assert base["brake"] == {"floor": 1.0, "halt": 1.25, "limit": 20.0}
    base_summary = base["summary"]
    assert base_summary["trades"] == 589
    assert base_summary["pnl_net"] == pytest.approx(71286.49, abs=0.01)
    assert base_summary["profit_factor"] == pytest.approx(1.982, abs=0.001)
    assert base["cagr7"] == pytest.approx(21.24, abs=0.01)
    assert base_summary["max_drawdown_peak_pct"] == pytest.approx(17.02, abs=0.01)
    assert base_summary["marked_max_drawdown_peak_pct"] == pytest.approx(26.76, abs=0.01)
    assert base_summary["losing_years"] == []
    fixed = base["fixed_list"]
    assert fixed["summary"]["trades"] == 780
    assert fixed["summary"]["pnl_net"] == pytest.approx(209279.21, abs=0.01)
    assert fixed["cagr7"] == pytest.approx(37.67, abs=0.01)
    assert fixed["summary"]["max_drawdown_peak_pct"] == pytest.approx(13.42, abs=0.01)
    assert fixed["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.10, abs=0.01)

    assert report["chosen_rule"] == "year_pf16_n75_core_funding"
    assert report["chosen_rule_params"]["core"] == ["BTC", "ETH", "SOL", "XRP"]
    chosen = report["chosen"]
    assert chosen["rule"] == "year_pf16_n75_core_funding"
    assert chosen["construction"] == "corr0_vol048_short085"
    assert chosen["stage"] == "combo"
    assert chosen["brake"] == "brake_20_100_125"
    assert chosen["params"] == {
        "max_concurrent": 4,
        "max_correlation": 0.0,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 0.85,
        "vol_target": 0.48,
    }
    chosen_summary = chosen["summary"]
    assert chosen_summary["trades"] == 994
    assert chosen_summary["pnl_net"] == pytest.approx(443839.32, abs=0.01)
    assert chosen_summary["profit_factor"] == pytest.approx(2.027, abs=0.001)
    assert chosen_summary["win_rate"] == pytest.approx(0.2988, abs=0.0001)
    assert chosen_summary["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert chosen_summary["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert chosen_summary["losing_years"] == []
    assert chosen_summary["avg_year"] == pytest.approx(63405.62, abs=0.01)
    assert chosen_summary["years"] == {
        "2020": 23223.34,
        "2021": 9706.47,
        "2022": 3107.28,
        "2023": 74039.6,
        "2024": 120302.91,
        "2025": 19149.54,
        "2026": 194310.19,
    }
    assert chosen["cagr7"] == pytest.approx(52.01, abs=0.01)
    assert report["capital_for_24k"] == pytest.approx(9463.0, abs=1.0)

    robust = report["robustness"]
    assert robust["best_symbol"] == "BTC"
    assert robust["best_side"] == "long"
    assert robust["best_opened"].startswith("2026-08-17")
    assert robust["best_pnl"] == pytest.approx(89575.0, abs=0.01)
    assert robust["summary"]["pnl_net"] == pytest.approx(342446.97, abs=0.01)
    assert robust["cagr7"] == pytest.approx(46.81, abs=0.01)
    assert robust["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert robust["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert robust["summary"]["losing_years"] == []
    assert robust["passes"] is True

    fresh = report["fresh"]
    assert fresh["baseline"]["pnl_net"] == pytest.approx(54589.38, abs=0.01)
    assert fresh["chosen"]["trades"] == 497
    assert fresh["chosen"]["pnl_net"] == pytest.approx(61772.81, abs=0.01)
    assert fresh["chosen"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert fresh["chosen"]["marked_max_drawdown_peak_pct"] == pytest.approx(27.21, abs=0.01)
    assert fresh["chosen"]["losing_years"] == []
    assert fresh["passes"] is True

    engine = report["engine"]
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["2026_full"]["match"]["accepted"] is True
    assert engine["2026_full"]["match"]["within_5pct"] is True
    assert engine["2026_full"]["engine"]["pnl_net"] == pytest.approx(63428.94, abs=0.01)
    assert engine["2026_full"]["replay"]["pnl_net"] == pytest.approx(63274.82, abs=0.01)
    assert engine["walk"]["match"]["accepted"] is True

    assert report["monte_carlo"]["chosen"]["runs"] == 2000
    assert report["monte_carlo"]["chosen"]["chance_ruin"] == 0.0
    assert report["monte_carlo"]["chosen"]["chance_losing_year"] == pytest.approx(0.041, abs=0.001)
    assert report["list_2026"] == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert report["list_2027"] == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert report["walk_forward_file"] == "data/okx/walk_forward.json"

    assert report["decision"] == {
        "rule": "year_pf16_n75_core_funding",
        "construction": "corr0_vol048_short085",
        "stage": "combo",
        "engine_match": True,
        "ship": True,
    }
    assert NOTE.is_file()
    assert "Round 0.2.91" in NOTE.read_text(encoding="utf-8")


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
    assert profile.risk.max_drawdown_pct == 20.0
    assert profile.risk.soft_brakes is True
    assert profile.risk.soft_brake_floor == 1.0
    assert profile.risk.soft_brake_halt_multiple == 1.25
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    sol = profile.instruments.by_symbol("SOL")
    assert sol.contract_size == 1.0
    assert sol.tick_size == 0.01
    assert sol.tick_value == 0.01
    assert sol.venue_symbol == "SOL-USDT-SWAP"
    assert sol.role == "context"
    assert profile.live.live_enabled is False
    assert profile.live.broker == "none"

    validation = json.loads((ROOT / "config" / "okx-validation.json").read_text(encoding="utf-8"))
    assert validation["portfolio"] == profile.portfolio.model_dump()
    assert [item["symbol"] for item in validation["instruments"]["items"]] == [
        "BTC",
        "ETH",
        "FIL",
        "SOL",
        "XRP",
    ]


def test_goal_constants_match_the_report_and_the_frontend() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    chosen = report["chosen"]["summary"]
    assert goal_module.TARGET_PER_YEAR == report["target_per_year"] == 24_000.0
    assert goal_module.START_CAPITAL == report["initial_capital"] == 25_000.0
    assert goal_module.AVG_YEAR == pytest.approx(chosen["avg_year"], abs=0.01)
    assert goal_module.CAPITAL_FOR_TARGET == pytest.approx(report["capital_for_24k"], abs=1.0)
    assert goal_module.CLOSED_DD_PCT == pytest.approx(chosen["max_drawdown_peak_pct"], abs=0.01)
    assert goal_module.MARKED_DD_PCT == pytest.approx(chosen["marked_max_drawdown_peak_pct"], abs=0.01)
    assert goal_module.PROFIT_FACTOR == pytest.approx(chosen["profit_factor"], abs=0.001)
    assert goal_module.WIN_RATE == pytest.approx(chosen["win_rate"], abs=0.0001)
    assert goal_module.TRADES == chosen["trades"]
    assert goal_module.YEARS == chosen["years"]
    assert goal_module.LOSING_YEARS == chosen["losing_years"] == []
    assert goal_module.RULE == report["decision"]["rule"]
    assert goal_module.CONSTRUCTION == report["decision"]["construction"]
    assert goal_module.BRAKE == report["chosen"]["brake"]
    payload = goal_module.goal_payload()
    assert payload["target_per_year"] == 24_000.0
    assert payload["capital_for_target"] == 9_463.0
    assert payload["avg_year"] == 63_405.62
    assert payload["years"] == {
        "2020": 23_223.34,
        "2021": 9_706.47,
        "2022": 3_107.28,
        "2023": 74_039.6,
        "2024": 120_302.91,
        "2025": 19_149.54,
        "2026": 194_310.19,
    }
    assert payload["losing_years"] == []

    text = GOAL_TS.read_text(encoding="utf-8")
    for token in (
        "target_per_year: 24_000",
        "start_capital: 25_000",
        "avg_year: 63_405.62",
        "capital_for_target: 9_463",
        "closed_dd_pct: 16.91",
        "marked_dd_pct: 17.24",
        "profit_factor: 2.027",
        "win_rate: 0.2988",
        "trades: 994",
        '"2020": 23_223.34',
        '"2021": 9_706.47',
        '"2022": 3_107.28',
        '"2023": 74_039.6',
        '"2024": 120_302.91',
        '"2025": 19_149.54',
        '"2026": 194_310.19',
        'rule: "year_pf16_n75_core_funding"',
        'construction: "corr0_vol048_short085"',
        'brake: "brake_20_100_125"',
    ):
        assert token in text


def test_snapshot_carries_the_goal_payload() -> None:
    store = Store(":memory:")
    try:
        engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy())
        built = SnapshotBuilder(engine.settings).build(engine.state, None)["data"]
        assert built["goal"]["target_per_year"] == 24_000.0
        assert built["goal"]["capital_for_target"] == 9_463.0
        assert built["goal"]["years"]["2025"] == 19_149.54
        assert built["goal"]["losing_years"] == []
    finally:
        store.close()


# --- core coins in the walk-forward list ----------------------------------


def test_core_symbols_default_is_empty() -> None:
    assert PortfolioConfig().core_symbols == []


def test_walk_forward_list_adds_the_core_coins_even_when_they_fail() -> None:
    data = json.loads(WALK_FORWARD.read_text(encoding="utf-8"))
    rule = data["rule"]
    kwargs = {
        "min_trades": rule["min_trades"],
        "min_pf": rule["min_pf"],
        "max_dd_pct": rule["max_dd_pct"],
        "initial_capital": data["initial_capital"],
    }
    core = ["BTC", "ETH", "SOL", "XRP"]
    assert walk_forward_list(data, datetime(2026, 1, 1, tzinfo=timezone.utc), **kwargs) == [
        "BTC",
        "ETH",
        "FIL",
        "XRP",
    ]
    assert walk_forward_list(
        data, datetime(2026, 1, 1, tzinfo=timezone.utc), core=core, **kwargs
    ) == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert walk_forward_list(
        data, datetime(2027, 1, 1, tzinfo=timezone.utc), core=core, **kwargs
    ) == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert walk_forward_list(data, datetime(2023, 12, 31, tzinfo=timezone.utc), core=core, **kwargs) is None

    synthetic = {
        "initial_capital": 25000.0,
        "dates": {
            "2026-01-01": {
                "BTC": {"trades": 100, "pf": 2.0, "net": 500.0, "dd": 100.0},
                "ETH": {"trades": 100, "pf": 1.2, "net": 100.0, "dd": 100.0},
            }
        },
    }
    assert walk_forward_list(
        synthetic, datetime(2026, 6, 1, tzinfo=timezone.utc), core=["ETH"], **kwargs
    ) == ["BTC", "ETH"]


def test_engine_selection_keeps_the_core_coins_allowed() -> None:
    settings = _settings(
        ("BTC", "ETH", "FIL", "SOL", "XRP"),
        selection="walk_forward",
        core_symbols=["BTC", "ETH", "SOL", "XRP"],
    )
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
                    "SOL": {"trades": 100, "pf": 1.1, "net": 50.0, "dd": 100.0},
                    "XRP": {"trades": 100, "pf": 1.9, "net": 300.0, "dd": 100.0},
                }
            },
        }
        engine._selection_stamp = None
        engine._apply_selection(datetime(2026, 6, 1, tzinfo=timezone.utc))
        assert engine._selection == ["BTC", "ETH", "SOL", "XRP"]
        assert engine.members["FIL"]._symbol_allowed is False
        assert engine.members["SOL"]._symbol_allowed is True
        info = engine.portfolio_info()
        assert info["active_symbols"] == ["BTC", "ETH", "SOL", "XRP"]
    finally:
        store.close()
