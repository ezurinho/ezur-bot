"""Round 0.2.99: the honest 7-year research round and the clearer forward test card."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from server.config import load_settings

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.99-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.99-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.2.99.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.2.99-strategy.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CHANGELOG_ARCHIVE = ROOT / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md"
PROFILE = ROOT / "profiles" / "okx" / "config.json"


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["schema"] == "ezur-bot-round-0.2.99-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 9, "combos": 8, "strategy": 10}
    assert len(report["rules"]) == 9
    assert len(report["combos"]) == 8
    assert len(report["strategy"]) == 10

    baseline = report["baseline"]
    assert baseline["rule"] == "baseline"
    assert baseline["construction"] == {
        "long_weight": 1.0,
        "max_concurrent": 4,
        "max_correlation": 0.0,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 0.85,
        "vol_target": 0.48,
    }
    assert baseline["brake"] == {"floor": 1.0, "halt": 1.25, "limit": 20.0}
    summary = baseline["summary"]
    assert summary["trades"] == 998
    assert summary["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert summary["profit_factor"] == pytest.approx(2.062, abs=0.001)
    assert summary["win_rate"] == pytest.approx(0.3006, abs=0.0001)
    assert summary["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert summary["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert summary["losing_years"] == []
    assert baseline["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert baseline["fresh"]["pnl_net"] == pytest.approx(66788.9, abs=0.01)

    chosen = report["chosen"]
    assert chosen["rule"] == "baseline"
    assert chosen["rule_params"] == {
        "core": ["BTC", "ETH", "SOL", "XRP"],
        "freq": "year",
        "max_dd": 0.3,
        "min_pf": 1.6,
        "min_trades": 75,
    }
    assert chosen["params"] == baseline["construction"]
    assert chosen["brake"] == baseline["brake"]
    assert chosen["strategy_params"] is None
    assert chosen["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert chosen["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert chosen["lists"]["2026-01-01"] == ["BTC", "ETH", "FIL", "SOL", "XRP"]

    robust = report["robustness"]
    assert robust["summary"]["pnl_net"] == pytest.approx(363688.05, abs=0.01)
    assert robust["cagr7"] == pytest.approx(47.99, abs=0.01)
    assert robust["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert robust["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert robust["summary"]["losing_years"] == []

    fresh = report["fresh"]
    assert fresh["baseline"]["pnl_net"] == pytest.approx(66788.9, abs=0.01)
    assert fresh["chosen"]["trades"] == 501
    assert fresh["chosen"]["pnl_net"] == pytest.approx(66788.9, abs=0.01)
    assert fresh["chosen"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert fresh["chosen"]["marked_max_drawdown_peak_pct"] == pytest.approx(27.21, abs=0.01)
    assert fresh["chosen"]["losing_years"] == []

    engine = report["engine"]
    assert engine["2024_2026"]["match"]["accepted"] is True
    assert engine["2024_2026"]["match"]["within_5pct"] is True
    assert engine["2024_2026"]["engine"]["pnl_net"] == pytest.approx(63442.14, abs=0.01)
    assert engine["2024_2026"]["engine"]["trades"] == 441
    assert engine["2024_2026"]["replay"]["pnl_net"] == pytest.approx(63274.82, abs=0.01)
    assert engine["2024_2026"]["replay"]["trades"] == 444
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["2026_only"]["engine"]["pnl_net"] == pytest.approx(19648.35, abs=0.01)
    assert engine["2026_only"]["engine"]["trades"] == 142
    assert engine["2026_only"]["replay"]["pnl_net"] == pytest.approx(17694.86, abs=0.01)
    assert engine["2026_only"]["replay"]["trades"] == 142

    mc = report["monte_carlo"]
    assert mc["runs"] == 2000
    assert mc["chance_ruin"] == 0.0
    assert mc["chance_losing_year"] == pytest.approx(0.038, abs=0.001)
    assert mc["return_pct"]["median"] == pytest.approx(50.93, abs=0.01)
    assert mc["max_drawdown_pct"]["median"] == pytest.approx(7.59, abs=0.01)

    assert report["decision"]["ship"] is False
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["name"] == "baseline"
    assert "no variant passed" in report["decision"]["reason"]
    for section in ("rules", "combos", "strategy"):
        assert all(item["passes"] is False for item in report[section].values())
    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.2.99" in NOTE.read_text(encoding="utf-8")
    strategy_text = STRATEGY.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "What changed in the profile" in strategy_text


def test_profile_stays_on_the_tested_rules() -> None:
    profile = load_settings(PROFILE)
    assert profile.strategy.params["channel"] == 30
    assert profile.strategy.params["stop_atr"] == 3.0
    assert profile.strategy.params["rr"] == 6.0
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.strategy.params["adx_min"] == 25.0
    assert profile.strategy.params["filter"] == 200
    assert profile.strategy.params["target_mode"] == "trailing"
    assert profile.risk.risk_per_trade_pct == 1.0
    assert profile.risk.max_trades_per_day == 6
    assert profile.risk.max_daily_loss_pct == 2.0
    assert profile.risk.max_drawdown_pct == 20.0
    assert profile.risk.soft_brakes is True
    assert profile.risk.soft_brake_floor == 1.0
    assert profile.risk.soft_brake_halt_multiple == 1.25
    assert profile.risk.breakeven_at_r == 1.0
    assert profile.risk.max_hold_bars == 1000
    assert profile.risk.pyramid_at_r == 1.0
    assert profile.risk.pyramid_add_fraction == 0.5
    assert profile.risk.max_pyramid_adds == 1
    assert profile.portfolio.enabled is True
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.core_symbols == ["BTC", "ETH", "SOL", "XRP"]
    assert profile.portfolio.max_concurrent == 4
    assert profile.portfolio.max_open_risk_pct == 6.0
    assert profile.portfolio.risk_pct == 1.0
    assert profile.portfolio.short_weight == 0.85
    assert profile.portfolio.vol_target == 0.48
    assert profile.portfolio.max_correlation == 0.0
    assert profile.portfolio.max_dd_pct == 30.0
    assert profile.portfolio.min_trades == 75
    assert profile.portfolio.min_pf == 1.6
    assert profile.portfolio.selection == "walk_forward"
    assert profile.portfolio.rebalance == "yearly"
    assert profile.execution.fee_taker_bps == 5.0
    assert profile.execution.fill_model == "next_open"
    assert sorted(profile.execution.funding_files) == ["BTC", "ETH", "SOL", "XRP"]


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.2.99-preregistration.md",
        "round-0.2.99-strategy.md",
        "round-0.2.99.md",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8") + CHANGELOG_ARCHIVE.read_text(encoding="utf-8")
    assert "## 0.2.99 - " in changelog
    assert "round-0.2.99" in changelog
