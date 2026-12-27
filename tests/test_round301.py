"""Round 0.3.1: risk management and position sizing, and the risk settings card."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from server.config import load_settings
from server.research_lab import _version, summarize

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.3.1-report.json"
REPORT_300 = ROOT / "docs" / "research" / "round-0.3.0-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.3.1-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.3.1.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.3.1-strategy.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CHANGELOG_ARCHIVE = ROOT / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md"
PROFILE = ROOT / "profiles" / "okx" / "config.json"

CONSTRUCTION = {
    "long_weight": 1.0,
    "max_concurrent": 4,
    "max_correlation": 0.0,
    "max_open_risk_pct": 6.0,
    "risk_pct": 1.0,
    "short_weight": 0.85,
    "vol_target": 0.48,
}
BRAKE = {"floor": 1.0, "halt": 1.25, "limit": 20.0}


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["schema"] == "ezur-bot-round-0.3.1-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 33, "strategy": 12}
    assert report["labels"] == {"rules": "risk settings", "strategy": "combinations"}
    assert "risk per trade" in report["tested_line"]
    assert len(report["rules"]) == 33
    assert len(report["strategy"]) == 12
    assert sorted(report["rules"]) == sorted(
        [
            "risk_050", "risk_075", "risk_125", "risk_150", "risk_200",
            "slots_1", "slots_2", "slots_3", "slots_5", "slots_6", "slots_8",
            "heat_3", "heat_4", "heat_8", "heat_10",
            "corr_050", "corr_060", "corr_070", "corr_080",
            "short_050", "short_070", "short_100",
            "vol_035", "vol_040", "vol_055", "vol_060", "vol_off",
            "brake_15", "brake_25", "brake_floor_050", "brake_floor_075", "brake_halt_150", "brake_halt_200",
        ]
    )
    assert len(report["strategy"]) == 12

    baseline = report["baseline"]
    assert baseline["rule"] == "baseline"
    assert baseline["construction"] == CONSTRUCTION
    assert baseline["brake"] == BRAKE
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
    assert chosen["name"] == "baseline"
    assert chosen["stage"] == "baseline"
    assert chosen["params"] == CONSTRUCTION
    assert chosen["brake"] == BRAKE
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
    for section in ("rules", "strategy"):
        assert all(item["passes"] is False for item in report[section].values())

    rules = report["rules"]
    assert rules["risk_125"]["cagr7"] == pytest.approx(64.99, abs=0.01)
    assert rules["risk_125"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(20.84, abs=0.01)
    assert "closed drawdown" in rules["risk_125"]["why"]
    assert rules["risk_200"]["summary"]["losing_years"] == [2023]
    assert rules["slots_1"]["cagr7"] == pytest.approx(26.14, abs=0.01)
    assert rules["slots_1"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(8.25, abs=0.01)
    assert rules["slots_1"]["change"] == "1 slot"
    assert rules["corr_050"]["cagr7"] == pytest.approx(34.20, abs=0.01)
    assert rules["heat_8"]["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert rules["brake_15"]["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    combos = report["strategy"]
    assert combos["combo_risk125_vol040"]["cagr7"] == pytest.approx(55.08, abs=0.01)
    assert combos["combo_risk125_vol040"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(17.57, abs=0.01)
    assert combos["combo_risk125_short070"]["cagr7"] == pytest.approx(62.96, abs=0.01)

    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.3.1" in NOTE.read_text(encoding="utf-8")
    strategy_text = STRATEGY.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "risk management and position sizing" in strategy_text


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


def test_research_endpoint_summarizes_the_latest_report() -> None:
    assert _version(Path("round-0.3.1-report.json")) == (0, 3, 1)
    assert _version(Path("round-0.3.0-report.json")) == (0, 3, 0)
    assert max((0, 3, 1), (0, 3, 0)) == (0, 3, 1)

    block = summarize(json.loads(REPORT.read_text(encoding="utf-8")), REPORT.name)
    assert block["available"] is True
    assert block["round"] == "0.3.1"
    assert block["tested"] == 45
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 33, "strategy": 12}
    assert block["labels"] == {"rules": "risk settings", "strategy": "combinations"}
    assert "risk per trade" in block["tested_line"]
    assert block["risk"] == {
        "risk_pct": 1.0,
        "max_concurrent": 4,
        "max_open_risk_pct": 6.0,
        "max_correlation": 0.0,
        "short_weight": 0.85,
        "vol_target": 0.48,
        "brake_limit": 20.0,
        "brake_floor": 1.0,
        "brake_halt": 1.25,
    }
    assert block["baseline"]["trades"] == 998
    assert block["baseline"]["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert block["baseline"]["max_drawdown_pct"] == pytest.approx(16.91, abs=0.01)
    assert block["decision"]["ship"] is False
    assert block["decision"]["engine_match"] is True
    assert block["engine_match"] is True
    assert len(block["rules"]) == 33
    assert len(block["strategy"]) == 12
    assert block["monte_carlo"]["runs"] == 2000
    assert block["note"] == "In-sample research, not a promise. The forward test stays the gate."
    assert block["source"] == "docs/research/round-0.3.1-report.json"


def test_older_reports_keep_the_default_labels() -> None:
    old = summarize(json.loads(REPORT_300.read_text(encoding="utf-8")), REPORT_300.name)
    assert old["round"] == "0.3.0"
    assert old["labels"] == {"rules": "coin rules", "strategy": "strategy variants"}
    assert old["tested_line"] == ""
    assert old["risk"]["risk_pct"] == 1.0
    assert old["risk"]["max_concurrent"] == 4
    assert old["risk"]["brake_limit"] == 20.0

    fake = summarize(
        {
            "hypotheses": {"rules": 1, "strategy": 0},
            "rules": {"a": {"passes": False, "cagr7": 10.0, "why": "no"}},
            "strategy": {},
            "baseline": {"summary": {"trades": 1, "pnl_net": 1.0}, "cagr7": 1.0},
            "chosen": {"name": "baseline", "stage": "baseline", "summary": {"trades": 1, "pnl_net": 1.0}, "cagr7": 1.0},
            "decision": {"ship": False, "reason": "no", "name": "baseline", "stage": "baseline", "engine_match": True},
        },
        "round-0.9.9-report.json",
    )
    assert fake["labels"] == {"rules": "coin rules", "strategy": "strategy variants"}
    assert fake["tested_line"] == ""
    assert fake["risk"] is None


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.3.1-preregistration.md",
        "round-0.3.1-strategy.md",
        "round-0.3.1.md",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8") + CHANGELOG_ARCHIVE.read_text(encoding="utf-8")
    assert "## 0.3.1 - " in changelog
    assert "round-0.3.1" in changelog
