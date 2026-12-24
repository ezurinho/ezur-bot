"""Round 0.3.4: strategy families, more coins and timeframe combos."""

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
from server.strategy.momentum import MomentumParams, MomentumStrategy
from server.strategy.volbreak import VolBreakParams, VolBreakStrategy

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.3.4-report.json"
REPORT_301 = ROOT / "docs" / "research" / "round-0.3.1-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.3.4-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.3.4.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.3.4-strategy.md"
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
    "universe_40",
    "universe_40_core8",
    "universe_40_top8",
    "universe_40_mom90",
    "universe_40_mom180",
    "universe_40_top5_mom90",
    "universe_40_beat_btc",
]
STRATEGY_VARIANTS = [
    "trend_9_21", "trend_20_50", "trend_50_100",
    "fade_20_2", "fade_50_25", "fade_20_25",
    "donchian_20", "donchian_55", "donchian_30",
    "channel_50", "channel_30_filter_100", "channel_30_filter_0", "channel_20_filter_100",
    "momentum_30", "momentum_60", "momentum_30_10",
    "volbreak_10", "volbreak_15", "volbreak_20",
    "atr_min_10", "atr_max_25", "breakout_05",
    "funding_2", "funding_15",
    "tf_4h_filter_days_50", "tf_4h_filter_days_100", "tf_8h_filter_days_200", "tf_12h_filter_days_200",
]

NOW = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)


def _session() -> SessionInfo:
    return SessionInfo(id="2026-01-15:RTH", label="RTH", is_open=True, phase="open")


def _bars(closes: list[float]) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        out.append(
            Bar(
                t=NOW + timedelta(hours=4 * index),
                o=close - 0.1,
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
    assert report["schema"] == "ezur-bot-round-0.3.4-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 7, "strategy": 28}
    assert report["labels"] == {"rules": "coin rules", "strategy": "strategy variants"}
    assert "strategy families" in report["tested_line"]
    assert sorted(report["rules"]) == sorted(RULES)
    assert sorted(report["strategy"]) == sorted(STRATEGY_VARIANTS)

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
    assert rules["universe_40"]["cagr7"] == pytest.approx(50.62, abs=0.01)
    assert rules["universe_40_core8"]["cagr7"] == pytest.approx(50.46, abs=0.01)
    assert rules["universe_40_mom90"]["cagr7"] == pytest.approx(54.28, abs=0.01)
    assert rules["universe_40_mom90"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(18.99, abs=0.01)
    assert "closed drawdown" in rules["universe_40_mom90"]["why"]
    assert rules["universe_40_mom180"]["cagr7"] == pytest.approx(54.88, abs=0.01)
    assert rules["universe_40_top5_mom90"]["cagr7"] == pytest.approx(41.94, abs=0.01)
    assert rules["universe_40_beat_btc"]["cagr7"] == pytest.approx(53.49, abs=0.01)

    strategy = report["strategy"]
    assert strategy["volbreak_15"]["cagr7"] == pytest.approx(53.49, abs=0.01)
    assert strategy["volbreak_15"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(21.09, abs=0.01)
    assert "closed drawdown" in strategy["volbreak_15"]["why"]
    assert strategy["volbreak_15"]["strategy"] == "volbreak"
    assert strategy["volbreak_10"]["cagr7"] == pytest.approx(41.97, abs=0.01)
    assert strategy["volbreak_20"]["cagr7"] == pytest.approx(41.09, abs=0.01)
    assert strategy["momentum_30"]["cagr7"] == pytest.approx(46.42, abs=0.01)
    assert strategy["momentum_30"]["strategy"] == "momentum"
    assert strategy["momentum_60"]["cagr7"] == pytest.approx(18.78, abs=0.01)
    assert strategy["momentum_30_10"]["cagr7"] == pytest.approx(17.48, abs=0.01)
    assert strategy["trend_20_50"]["cagr7"] == pytest.approx(10.52, abs=0.01)
    assert strategy["trend_9_21"]["cagr7"] == pytest.approx(-0.24, abs=0.01)
    assert strategy["donchian_20"]["cagr7"] == pytest.approx(12.06, abs=0.01)
    assert strategy["donchian_30"]["cagr7"] == pytest.approx(25.72, abs=0.01)
    assert strategy["fade_20_2"]["cagr7"] == pytest.approx(-3.74, abs=0.01)
    assert strategy["fade_50_25"]["cagr7"] == pytest.approx(-3.12, abs=0.01)
    assert strategy["channel_50"]["cagr7"] == pytest.approx(38.89, abs=0.01)
    assert strategy["channel_30_filter_100"]["cagr7"] == pytest.approx(43.43, abs=0.01)
    assert strategy["channel_30_filter_0"]["cagr7"] == pytest.approx(38.56, abs=0.01)
    assert strategy["atr_min_10"]["cagr7"] == pytest.approx(31.50, abs=0.01)
    assert strategy["atr_max_25"]["cagr7"] == pytest.approx(41.03, abs=0.01)
    assert strategy["breakout_05"]["cagr7"] == pytest.approx(40.92, abs=0.01)
    assert strategy["funding_2"]["cagr7"] == pytest.approx(49.03, abs=0.01)
    assert strategy["funding_15"]["cagr7"] == pytest.approx(51.37, abs=0.01)
    assert strategy["tf_4h_filter_days_50"]["cagr7"] == pytest.approx(48.08, abs=0.01)
    assert strategy["tf_4h_filter_days_50"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(15.71, abs=0.01)
    assert strategy["tf_4h_filter_days_100"]["cagr7"] == pytest.approx(34.13, abs=0.01)
    assert strategy["tf_8h_filter_days_200"]["cagr7"] == pytest.approx(18.14, abs=0.01)
    assert strategy["tf_12h_filter_days_200"]["cagr7"] == pytest.approx(11.36, abs=0.01)

    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.3.4" in NOTE.read_text(encoding="utf-8")
    strategy_text = STRATEGY.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "strategy families" in strategy_text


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
    assert _version(Path("round-0.3.4-report.json")) == (0, 3, 4)
    assert _version(Path("round-0.3.1-report.json")) == (0, 3, 1)
    path = report_path()
    assert path is not None and path.name == "round-0.3.4-report.json"

    block = latest_research()
    assert block["available"] is True
    assert block["round"] == "0.3.4"
    assert block["tested"] == 35
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 7, "strategy": 28}
    assert block["labels"] == {"rules": "coin rules", "strategy": "strategy variants"}
    assert "strategy families" in block["tested_line"]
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
    assert len(block["rules"]) == 7
    assert len(block["strategy"]) == 28
    assert block["monte_carlo"]["runs"] == 2000
    assert block["note"] == "In-sample research, not a promise. The forward test stays the gate."
    assert block["source"] == "docs/research/round-0.3.4-report.json"

    old = summarize(json.loads(REPORT_301.read_text(encoding="utf-8")), REPORT_301.name)
    assert old["round"] == "0.3.1"
    assert old["labels"] == {"rules": "risk settings", "strategy": "combinations"}


def test_new_research_plugins_are_registered_and_follow_the_trend() -> None:
    assert "momentum" in registry.available()
    assert "volbreak" in registry.available()
    assert isinstance(registry.resolve_strategy("momentum", {"lookback": 30}), MomentumStrategy)
    assert isinstance(registry.resolve_strategy("volbreak", {"move_atr": 1.0}), VolBreakStrategy)
    with pytest.raises(ValidationError):
        MomentumParams(look_back=30)
    with pytest.raises(ValidationError):
        VolBreakParams(move=1.0)

    momentum = MomentumStrategy(
        {"lookback": 5, "threshold_pct": 0.0, "trend": 10, "atr_period": 5, "stop_atr": 2.0, "target_mode": "trailing", "trail_atr_k": 3.0}
    )
    assert momentum.warmup_requirements().bars == {"*": 12}
    assert momentum.evaluate(_market(_bars([100.0] * 5))).state == "warmup"
    rising = momentum.evaluate(_market(_bars([100.0 + index for index in range(12)])))
    assert rising.signal is not None and rising.signal.side == "long"
    assert rising.signal.stop_price < 111.0
    assert rising.signal.target_price is None
    falling = momentum.evaluate(_market(_bars([111.0 - index for index in range(12)])))
    assert falling.signal is not None and falling.signal.side == "short"
    assert falling.signal.stop_price > 100.0
    strict = MomentumStrategy(
        {"lookback": 5, "threshold_pct": 10.0, "trend": 10, "atr_period": 5, "stop_atr": 2.0, "target_mode": "trailing", "trail_atr_k": 3.0}
    )
    assert strict.evaluate(_market(_bars([100.0 + index for index in range(12)]))).signal is None

    volbreak = VolBreakStrategy(
        {"move_atr": 1.0, "trend": 10, "atr_period": 5, "stop_atr": 2.0, "target_mode": "trailing", "trail_atr_k": 3.0}
    )
    assert volbreak.warmup_requirements().bars == {"*": 12}
    flat = [100.0] * 12
    assert volbreak.evaluate(_market(_bars(flat))).signal is None
    up = volbreak.evaluate(_market(_bars(flat + [102.5])))
    assert up.signal is not None and up.signal.side == "long"
    down = volbreak.evaluate(_market(_bars(flat + [97.5])))
    assert down.signal is not None and down.signal.side == "short"
    small = volbreak.evaluate(_market(_bars(flat + [100.3])))
    assert small.signal is None


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.3.4-preregistration.md",
        "round-0.3.4-strategy.md",
        "round-0.3.4.md",
        "round-0.3.4-report.json",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert "## 0.3.4 - " in changelog
    readme = README.read_text(encoding="utf-8")
    assert "ezur-setup-0.3.4.exe" in readme
    assert "round-0.3.4.md" in readme
    assert 'version = "0.3.4"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.3.4"' in (ROOT / "server" / "__init__.py").read_text(encoding="utf-8")
    assert '"version": "0.3.4"' in (ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '#define AppVersion "0.3.4"' in (ROOT / "installer" / "ezur.iss").read_text(encoding="utf-8")
