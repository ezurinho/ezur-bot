"""Round 0.3.5: funding carry, cross-sectional momentum, volatility targeting, breakout filters, mean reversion on 4h/1d, more coins and timeframes."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from server.config import load_settings
from server.models import Bar, SessionInfo
from server.research_lab import _version, latest_research, report_path, summarize
from server.strategy import registry
from server.strategy.base import MarketData
from server.strategy.zscore import ZScoreParams, ZScoreStrategy

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.3.5-report.json"
REPORT_304 = ROOT / "docs" / "research" / "round-0.3.4-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.3.5-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.3.5.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.3.5-strategy.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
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

RULES = [
    "universe_40_mom30",
    "universe_40_mom60",
    "universe_40_top10_mom90",
    "universe_40_min_pf_18",
    "universe_40_min_pf_20",
    "universe_40_min_trades_100",
    "universe_40_core4_top4",
    "universe_40_beat_btc_180",
]
STRATEGY_VARIANTS = [
    "adx_20", "adx_30", "filter_150", "filter_250", "channel_25", "channel_40",
    "long_only", "trail_3", "trail_5", "rr_4", "rr_8", "stop_25", "stop_35",
    "min_breakout_025", "min_breakout_10", "atr_min_05", "atr_max_20", "atr_max_30",
    "fade_1d_20_2", "fade_1d_50_25", "fade_4h_30_2",
    "zscore_4h_20_2", "zscore_4h_50_25", "zscore_1d_20_2", "zscore_1d_50_25",
    "funding_5", "funding_10", "funding_20", "funding_30",
    "tf_1d_filter_days_100", "tf_1d_filter_days_200", "tf_1d_channel_20", "tf_1d_channel_50",
    "tf_2d_filter_days_100",
]
VOL_TARGET = ["vol_target_030", "vol_target_040", "vol_target_060", "vol_target_080"]
XSMOM = ["xsmom_30_top5", "xsmom_90_top5", "xsmom_180_top5", "xsmom_90_top10", "xsmom_90_top5_long"]

NOW = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)


def _session() -> SessionInfo:
    return SessionInfo(id="2026-01-15:RTH", label="RTH", is_open=True, phase="open")


def _bars(closes: list[float]) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        out.append(
            Bar(
                t=NOW + timedelta(hours=4 * index),
                o=close - 0.2,
                h=close + 0.5,
                l=close - 0.5,
                c=close,
                v=10,
            )
        )
    return out


def _market(bars: list[Bar]) -> MarketData:
    return MarketData(
        session=_session(),
        clock=bars[-1].t,
        primary="PRIMARY",
        bars={"PRIMARY": bars},
        context={"tick_size": 0.25},
    )


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["schema"] == "ezur-bot-round-0.3.5-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 8, "strategy": 34, "vol_target": 4, "xsmom": 5}
    assert report["labels"] == {
        "rules": "coin rules",
        "strategy": "strategy variants",
        "vol_target": "volatility target variants",
        "xsmom": "cross-sectional momentum book variants",
    }
    assert "cross-sectional momentum" in report["tested_line"]
    assert sorted(report["rules"]) == sorted(RULES)
    assert sorted(report["strategy"]) == sorted(STRATEGY_VARIANTS)
    assert sorted(report["vol_target"]) == sorted(VOL_TARGET)
    assert sorted(report["xsmom"]) == sorted(XSMOM)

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
    assert chosen["strategy_id"] == "channel_trend"
    assert chosen["timeframe"] is None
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
    assert engine["2026_only"]["match"]["accepted"] is True

    mc = report["monte_carlo"]
    assert mc["runs"] == 2000
    assert mc["chance_ruin"] == 0.0

    assert report["decision"]["ship"] is False
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["name"] == "baseline"
    assert "no variant passed" in report["decision"]["reason"]
    for section in ("rules", "strategy", "vol_target", "xsmom"):
        assert all(item["passes"] is False for item in report[section].values())

    rules = report["rules"]
    assert rules["universe_40_mom60"]["cagr7"] == pytest.approx(54.28, abs=0.01)
    assert rules["universe_40_mom60"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(18.99, abs=0.01)
    assert "closed drawdown" in rules["universe_40_mom60"]["why"]
    assert rules["universe_40_min_pf_20"]["cagr7"] == pytest.approx(53.81, abs=0.01)
    assert "fresh net" in rules["universe_40_min_pf_20"]["why"]
    assert rules["universe_40_min_trades_100"]["cagr7"] == pytest.approx(54.07, abs=0.01)
    assert "fresh marked drawdown" in rules["universe_40_min_trades_100"]["why"]
    assert rules["universe_40_beat_btc_180"]["cagr7"] == pytest.approx(54.09, abs=0.01)
    assert rules["universe_40_core4_top4"]["cagr7"] == pytest.approx(31.54, abs=0.01)
    assert rules["universe_40_core4_top4"]["lists"]["2024-01-01"] == [
        "AVAX",
        "BTC",
        "ETH",
        "FIL",
        "NEAR",
        "SOL",
        "XRP",
    ]

    vol = report["vol_target"]
    assert vol["vol_target_030"]["cagr7"] == pytest.approx(33.45, abs=0.01)
    assert vol["vol_target_040"]["cagr7"] == pytest.approx(44.75, abs=0.01)
    assert vol["vol_target_060"]["cagr7"] == pytest.approx(60.43, abs=0.01)
    assert vol["vol_target_060"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(20.85, abs=0.01)
    assert "closed drawdown" in vol["vol_target_060"]["why"]
    assert vol["vol_target_080"]["cagr7"] == pytest.approx(66.13, abs=0.01)

    xsmom = report["xsmom"]
    assert xsmom["xsmom_30_top5"]["cagr7"] == pytest.approx(12.03, abs=0.01)
    assert xsmom["xsmom_90_top5"]["cagr7"] == pytest.approx(-14.16, abs=0.01)
    assert xsmom["xsmom_180_top5"]["cagr7"] == pytest.approx(-19.11, abs=0.01)
    assert xsmom["xsmom_90_top10"]["cagr7"] == pytest.approx(-9.82, abs=0.01)
    assert xsmom["xsmom_90_top5_long"]["cagr7"] == pytest.approx(35.46, abs=0.01)
    assert xsmom["xsmom_90_top5_long"]["long_only"] is True
    assert xsmom["xsmom_30_top5"]["summary"]["trades"] == 3560

    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.3.5" in NOTE.read_text(encoding="utf-8")
    strategy_text = STRATEGY.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "cross-sectional momentum" in strategy_text


def test_profile_stays_on_the_tested_rules() -> None:
    profile = load_settings(PROFILE)
    assert profile.strategy.id == "channel_trend"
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
    assert _version(Path("round-0.3.5-report.json")) == (0, 3, 5)
    assert _version(Path("round-0.3.4-report.json")) == (0, 3, 4)
    path = report_path()
    assert path is not None and path.name == "round-0.3.5-report.json"

    block = latest_research()
    assert block["available"] is True
    assert block["round"] == "0.3.5"
    assert block["tested"] == 42
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 8, "strategy": 34}
    assert block["labels"] == {"rules": "coin rules", "strategy": "strategy variants"}
    assert "cross-sectional momentum" in block["tested_line"]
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
    assert len(block["rules"]) == 8
    assert len(block["strategy"]) == 34
    assert block["monte_carlo"]["runs"] == 2000
    assert block["note"] == "In-sample research, not a promise. The forward test stays the gate."
    assert block["source"] == "docs/research/round-0.3.5-report.json"

    old = summarize(json.loads(REPORT_304.read_text(encoding="utf-8")), REPORT_304.name)
    assert old["round"] == "0.3.4"
    assert old["hypotheses"] == {"rules": 7, "strategy": 28}


def test_new_research_plugin_is_registered_and_fades_stretches() -> None:
    assert "zscore_fade" in registry.available()
    assert isinstance(registry.resolve_strategy("zscore_fade", {"N": 20, "z": 2.0}), ZScoreStrategy)
    with pytest.raises(ValidationError):
        ZScoreParams(n=20)
    with pytest.raises(ValidationError):
        ZScoreStrategy({"N": 2})

    strategy = ZScoreStrategy({"N": 5, "atr_period": 5, "z": 2.0})
    assert strategy.warmup_requirements().bars == {"*": 7}
    assert strategy.evaluate(_market(_bars([100.0] * 3))).state == "warmup"
    flat = strategy.evaluate(_market(_bars([100.0] * 8)))
    assert flat.state == "warmup"
    assert flat.signal is None
    oscillating = [100.0, 101.0, 100.0, 101.0, 100.0, 101.0, 100.0, 101.0, 100.0, 101.0]
    up = strategy.evaluate(_market(_bars(oscillating + [110.0])))
    assert up.signal is not None and up.signal.side == "short"
    assert up.signal.stop_price > 110.0
    down = strategy.evaluate(_market(_bars(oscillating + [90.0])))
    assert down.signal is not None and down.signal.side == "long"
    assert down.signal.target_price > 90.0
    inside = strategy.evaluate(_market(_bars(oscillating + [100.2])))
    assert inside.state == "scanning"
    assert inside.signal is None


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.3.5-preregistration.md",
        "round-0.3.5-strategy.md",
        "round-0.3.5.md",
        "round-0.3.5-report.json",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert "## 0.3.5 - " in changelog
    readme = README.read_text(encoding="utf-8")
    assert "ezur-setup-0.3.5.exe" in readme
    assert "round-0.3.5.md" in readme
    assert 'version = "0.3.5"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.3.5"' in (ROOT / "server" / "__init__.py").read_text(encoding="utf-8")
    assert '"version": "0.3.5"' in (ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '#define AppVersion "0.3.5"' in (ROOT / "installer" / "ezur.iss").read_text(encoding="utf-8")
