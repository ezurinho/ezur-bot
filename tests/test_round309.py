from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from server.config import load_settings
from server.research_lab import summarize


def _report(root: Path) -> dict:
    return json.loads((root / "docs" / "research" / "round-0.3.9-report.json").read_text(encoding="utf-8"))


def test_research_report_is_honest_and_matches_the_profile() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path_file = root / "docs" / "research" / "round-0.3.9-report.json"
    prereg = root / "docs" / "research" / "round-0.3.9-preregistration.md"
    note = root / "docs" / "research" / "round-0.3.9.md"
    strategy = root / "docs" / "research" / "round-0.3.9-strategy.md"
    report = _report(root)
    strategy_text = strategy.read_text(encoding="utf-8")
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.3.9-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"regime": 8, "month": 6, "vol": 3, "strategy": 6, "combo": 5}
    assert report["labels"] == {
        "regime": "regime risk scaling variants",
        "month": "month-of-year entry filters",
        "vol": "Bitcoin volatility regime filters",
        "strategy": "breakout, RSI and ADX variants",
        "combo": "combinations",
    }
    assert "8 regime risk scaling variants" in report["tested_line"]
    assert len(report["regime"]) == 8
    assert len(report["month"]) == 6
    assert len(report["vol"]) == 3
    assert len(report["strategy"]) == 6
    assert len(report["combo"]) == 5

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 922
    assert baseline["summary"]["profit_factor"] == pytest.approx(2.225, abs=0.001)
    assert baseline["summary"]["win_rate"] == pytest.approx(0.3015, abs=0.0001)
    assert baseline["summary"]["pnl_net"] == pytest.approx(483584.25, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.79, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert baseline["summary"]["losing_years"] == []
    assert baseline["fresh"]["trades"] == 475
    assert baseline["fresh"]["pnl_net"] == pytest.approx(73235.50, abs=0.01)
    assert baseline["fresh"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["fresh"]["marked_max_drawdown_peak_pct"] == pytest.approx(26.21, abs=0.01)
    assert baseline["fresh"]["losing_years"] == []
    assert report["baseline_8"]["summary"]["trades"] == 922
    assert report["baseline_8"]["cagr7"] == pytest.approx(53.79, abs=0.01)

    regime = report["regime"]
    assert regime["regime_125_075"]["cagr7"] == pytest.approx(57.00, abs=0.01)
    assert regime["regime_125_075"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(17.17, abs=0.01)
    assert regime["regime_125_075"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.46, abs=0.01)
    assert regime["regime_125_075"]["reduced"] == 349
    assert regime["regime_125_075"]["passes"] is False
    assert regime["regime_125_075"]["why"] == "closed drawdown 17.17% deeper than 14.97%"
    assert regime["regime_150_075"]["cagr7"] == pytest.approx(63.84, abs=0.01)
    assert regime["regime_150_075"]["passes"] is False
    assert regime["regime_below_075"]["cagr7"] == pytest.approx(49.69, abs=0.01)
    assert regime["regime_below_075"]["why"] == "7-year CAGR 49.69% not above 53.79%"
    assert all(item["passes"] is False for item in regime.values())

    month = report["month"]
    assert month["skip_sep"]["cagr7"] == pytest.approx(54.68, abs=0.01)
    assert month["skip_sep"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(15.78, abs=0.01)
    assert month["skip_sep"]["removed"] == 440
    assert month["skip_sep"]["passes"] is False
    assert month["skip_aug"]["cagr7"] == pytest.approx(39.27, abs=0.01)
    assert month["skip_jun"]["summary"]["losing_years"] == [2022]
    assert month["skip_q3"]["summary"]["losing_years"] == [2025]
    assert month["skip_may_sep"]["cagr7"] == pytest.approx(28.79, abs=0.01)
    assert month["skip_dec"]["cagr7"] == pytest.approx(54.92, abs=0.01)
    assert all(item["passes"] is False for item in month.values())

    vol = report["vol"]
    assert vol["btc_vol_gt_60"]["cagr7"] == pytest.approx(47.08, abs=0.01)
    assert vol["btc_vol_gt_60"]["summary"]["losing_years"] == [2021]
    assert vol["btc_vol_gt_80"]["cagr7"] == pytest.approx(54.57, abs=0.01)
    assert vol["btc_vol_gt_80"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(15.78, abs=0.01)
    assert vol["btc_vol_gt_100"]["cagr7"] == pytest.approx(53.26, abs=0.01)
    assert all(item["passes"] is False for item in vol.values())

    strategy_items = report["strategy"]
    assert strategy_items["max_breakout_15"]["cagr7"] == pytest.approx(37.53, abs=0.01)
    assert strategy_items["max_breakout_20"]["cagr7"] == pytest.approx(47.00, abs=0.01)
    assert strategy_items["rsi_40_70"]["cagr7"] == pytest.approx(15.63, abs=0.01)
    assert strategy_items["rsi_40_70"]["summary"]["losing_years"] == [2026]
    assert strategy_items["rsi_50_80"]["summary"]["losing_years"] == [2022, 2026]
    assert strategy_items["adx_max_40"]["cagr7"] == pytest.approx(37.02, abs=0.01)
    assert strategy_items["adx_max_40"]["summary"]["losing_years"] == [2025]
    assert strategy_items["adx_max_35"]["cagr7"] == pytest.approx(28.12, abs=0.01)
    assert all(item["passes"] is False for item in strategy_items.values())

    combo = report["combo"]
    assert combo["regime_125_075_skip_sep"]["cagr7"] == pytest.approx(57.78, abs=0.01)
    assert combo["regime_125_075_skip_sep"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(17.26, abs=0.01)
    assert combo["regime_125_075_btc_vol_gt_80"]["cagr7"] == pytest.approx(59.09, abs=0.01)
    assert combo["regime_125_075_btc_vol_gt_80"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(19.36, abs=0.01)
    assert combo["regime_125_075_max_breakout_20"]["cagr7"] == pytest.approx(49.01, abs=0.01)
    assert combo["regime_125_075_rsi_40_70"]["summary"]["losing_years"] == [2026]
    assert combo["regime_125_075_adx_max_40"]["summary"]["losing_years"] == [2025]
    assert all(item["passes"] is False for item in combo.values())

    engine = report["engine"]
    assert engine["2024_2026"]["replay"]["pnl_net"] == pytest.approx(74182.58, abs=0.01)
    assert engine["2024_2026"]["replay"]["trades"] == 419
    assert engine["2024_2026"]["engine"]["pnl_net"] == pytest.approx(66308.63, abs=0.01)
    assert engine["2024_2026"]["engine"]["trades"] == 430
    assert engine["2024_2026"]["match"]["accepted"] is True
    assert engine["2024_2026"]["match"]["net_diff_pct"] == pytest.approx(10.61, abs=0.01)
    assert engine["2024_2026"]["match"]["trades_diff_pct"] == pytest.approx(2.63, abs=0.01)
    assert engine["2026_only"]["replay"]["pnl_net"] == pytest.approx(21105.46, abs=0.01)
    assert engine["2026_only"]["replay"]["trades"] == 135
    assert engine["2026_only"]["engine"]["pnl_net"] == pytest.approx(20889.85, abs=0.01)
    assert engine["2026_only"]["engine"]["trades"] == 137
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["2026_only"]["match"]["net_diff_pct"] == pytest.approx(1.02, abs=0.01)
    assert engine["2026_only"]["match"]["trades_diff_pct"] == pytest.approx(1.48, abs=0.01)

    mc = report["monte_carlo"]
    assert mc["runs"] == 2000
    assert mc["return_pct"]["median"] == pytest.approx(52.29, abs=0.01)
    assert mc["return_pct"]["p5"] == pytest.approx(2.43, abs=0.01)
    assert mc["return_pct"]["p95"] == pytest.approx(196.74, abs=0.01)
    assert mc["max_drawdown_pct"]["median"] == pytest.approx(7.27, abs=0.01)
    assert mc["max_drawdown_pct"]["p95"] == pytest.approx(13.23, abs=0.01)
    assert mc["chance_losing_year"] == pytest.approx(0.034, abs=0.0005)
    assert mc["chance_ruin"] == 0.0

    assert report["robustness"]["cagr7"] == pytest.approx(48.52, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(373596.56, abs=0.01)
    assert report["robustness"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert report["robustness"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert report["robustness"]["summary"]["losing_years"] == []

    chosen = report["chosen"]
    assert chosen["name"] == "baseline"
    assert chosen["stage"] == "baseline"
    assert chosen["engine_supported"] is True
    assert chosen["strategy_params"]["excluded_entry_weekdays"] == [6]
    assert chosen["strategy_params"]["channel"] == 30
    assert chosen["strategy_params"]["stop_atr"] == 3.0
    assert chosen["strategy_params"]["trail_atr_k"] == 4.0
    assert "adx_max" not in chosen["strategy_params"]
    assert "max_breakout_atr" not in chosen["strategy_params"]
    assert "excluded_entry_months" not in chosen["strategy_params"]
    assert chosen["net_without_best"] == pytest.approx(391498.50, abs=0.01)
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["reason"] == "no variant passed the pre-registered bars; the strategy stays as in round 0.3.8"

    assert "Round 0.3.9" in note.read_text(encoding="utf-8")
    assert "regime_125_075" in strategy_text
    assert "no variant passed" in strategy_text

    block = summarize(report, report_path_file.name)
    assert block["available"] is True
    assert block["round"] == "0.3.9"
    assert block["tested"] == 28
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 0, "strategy": 6, "regime": 8, "month": 6, "vol": 3, "combo": 5}
    assert block["labels"] == {
        "rules": "coin rules",
        "strategy": "breakout, RSI and ADX variants",
        "regime": "regime risk scaling variants",
        "month": "month-of-year entry filters",
        "vol": "Bitcoin volatility regime filters",
        "combo": "combinations",
    }
    assert len(block["regime"]) == 8
    assert len(block["month"]) == 6
    assert len(block["vol"]) == 3
    assert len(block["strategy"]) == 6
    assert len(block["combo"]) == 5
    assert block["decision"]["ship"] is False
    assert block["decision"]["name"] == "baseline"
    assert block["decision"]["engine_match"] is True
    assert block["source"] == "docs/research/round-0.3.9-report.json"

    old = summarize(
        json.loads((root / "docs" / "research" / "round-0.3.8-report.json").read_text(encoding="utf-8")),
        "round-0.3.8-report.json",
    )
    assert old["round"] == "0.3.8"
    assert old["tested"] == 27
    assert old["passed"] == 2
    assert old["regime"] == []
    assert old["month"] == []
    assert old["vol"] == []

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.id == "channel_trend"
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert profile.strategy.params["channel"] == 30
    assert profile.strategy.params["stop_atr"] == 3.0
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert "adx_max" not in profile.strategy.params
    assert "max_breakout_atr" not in profile.strategy.params
    assert "excluded_entry_months" not in profile.strategy.params
    assert profile.risk.risk_per_trade_pct == 1.0
    assert profile.risk.max_pyramid_adds == 1
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.30


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    root = Path(__file__).resolve().parents[1]
    index = (root / "docs" / "README.md").read_text(encoding="utf-8")
    for name in (
        "round-0.3.9-preregistration.md",
        "round-0.3.9-strategy.md",
        "round-0.3.9.md",
        "round-0.3.9-report.json",
    ):
        assert name in index
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8") + (root / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md").read_text(encoding="utf-8")
    assert "## 0.3.9 - " in changelog
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "round-0.3.9.md" in readme
    spec = (root / "installer" / "ezur.spec").read_text(encoding="utf-8")
    assert "round-0.3.9-report.json" in spec
