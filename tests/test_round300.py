"""Round 0.3.0: more coins, another timeframe, funding and momentum, plus the research lab card."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.config import load_settings
from server.models import Bar, SessionInfo
from server.research_lab import _version, summarize
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendParams, ChannelTrendStrategy

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.3.0-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.3.0-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.3.0.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.3.0-strategy.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
CHANGELOG_ARCHIVE = ROOT / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md"
API_DOCS = ROOT / "docs" / "API.md"
PROFILE = ROOT / "profiles" / "okx" / "config.json"
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars_at(start: datetime, closes: list[float], width: float = 0.1) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * i), o=c, h=c + width, l=c - width, c=c, v=1.0)
        for i, c in enumerate(closes)
    ]


def _md(bars: list[Bar]) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    return MarketData(
        session=session,
        clock=bars[-1].t,
        primary="PRIMARY",
        bars={"PRIMARY": bars},
        context={"tick_size": 0.01},
    )


def _long_breakout_with_negative_momentum() -> list[Bar]:
    closes = [130.0 - i * 0.1 for i in range(180)] + [112.5, 113.0, 113.5, 114.0, 114.5, 116.0]
    return _bars_at(T0, closes)


def _long_breakout_with_positive_momentum() -> list[Bar]:
    closes = [100.0 + i * 0.05 for i in range(180)] + [109.5, 110.0, 110.5, 111.0, 111.5, 113.0]
    return _bars_at(T0, closes)


def _short_breakout_with_positive_momentum() -> list[Bar]:
    closes = [100.0 + i * 0.1 for i in range(180)] + [117.5, 117.0, 116.5, 116.0, 115.5, 114.0]
    return _bars_at(T0, closes)


def test_momentum_filter_blocks_a_breakout_against_the_trend() -> None:
    base = {"channel": 5, "atr_period": 3, "filter": 10}
    off = ChannelTrendStrategy(base)
    out = off.evaluate(_md(_long_breakout_with_negative_momentum()))
    assert out.signal is not None and out.signal.side == "long"

    blocked = ChannelTrendStrategy({**base, "momentum_days": 30, "momentum_min": 0.0})
    out = blocked.evaluate(_md(_long_breakout_with_negative_momentum()))
    assert out.signal is None
    assert out.state == "scanning"
    assert "momentum" in out.phases[-1].detail
    assert "below 0%" in out.phases[-1].detail

    short_blocked = ChannelTrendStrategy({**base, "momentum_days": 30, "momentum_min": 0.0})
    out = short_blocked.evaluate(_md(_short_breakout_with_positive_momentum()))
    assert out.signal is None
    assert "above -0%" in out.phases[-1].detail


def test_momentum_filter_passes_a_breakout_with_the_trend() -> None:
    base = {"channel": 5, "atr_period": 3, "filter": 10}
    strategy = ChannelTrendStrategy({**base, "momentum_days": 30, "momentum_min": 0.0})
    out = strategy.evaluate(_md(_long_breakout_with_positive_momentum()))
    assert out.signal is not None and out.signal.side == "long"

    strict = ChannelTrendStrategy({**base, "momentum_days": 30, "momentum_min": 15.0})
    out = strict.evaluate(_md(_long_breakout_with_positive_momentum()))
    assert out.signal is None
    assert "below 15%" in out.phases[-1].detail

    short = ChannelTrendStrategy({**base, "momentum_days": 30, "momentum_min": 0.0})
    out = short.evaluate(_md(_short_breakout_with_positive_momentum()))
    assert out.signal is None
    falling = [100.0 - i * 0.1 for i in range(180)] + [81.5, 81.0, 80.5, 80.0, 79.5, 78.0]
    out = short.evaluate(_md(_bars_at(T0, falling)))
    assert out.signal is not None and out.signal.side == "short"


def test_momentum_params_default_to_off_and_validate() -> None:
    from pydantic import ValidationError

    params = ChannelTrendParams()
    assert params.momentum_days == 0
    assert params.momentum_min == 0.0
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "momentum_days": 30, "momentum_min": 5.0})
    assert strategy.params.momentum_days == 30
    assert strategy.params.momentum_min == 5.0
    assert strategy.warmup_requirements().bars["*"] >= 30 * 6
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"momentum_days": 401})
    with pytest.raises(ValidationError):
        ChannelTrendStrategy({"momentum_min": -1.0})


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["schema"] == "ezur-bot-round-0.3.0-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 11, "strategy": 11}
    assert len(report["rules"]) == 11
    assert len(report["strategy"]) == 11
    assert len(report["new_coins"]) == 12
    assert sorted(report["new_coins"]) == sorted(
        ["PEPE", "WIF", "TIA", "SEI", "INJ", "WLD", "JUP", "PYTH", "ENA", "STX", "RENDER", "ORDI"]
    )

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
    assert report["baseline_8"]["summary"]["trades"] > 0

    chosen = report["chosen"]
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
    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.3.0" in NOTE.read_text(encoding="utf-8")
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
    assert profile.strategy.params.get("momentum_days", 0) == 0
    assert profile.risk.risk_per_trade_pct == 1.0
    assert profile.risk.max_trades_per_day == 6
    assert profile.risk.max_daily_loss_pct == 1.0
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
    assert profile.portfolio.vol_target == 0.30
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
    assert _version(Path("round-0.3.0-report.json")) == (0, 3, 0)
    assert _version(Path("round-0.2.99-report.json")) == (0, 2, 99)
    assert max((0, 3, 0), (0, 2, 99)) == (0, 3, 0)

    block = summarize(json.loads(REPORT.read_text(encoding="utf-8")), REPORT.name)
    assert block["available"] is True
    assert block["round"] == "0.3.0"
    assert block["tested"] == 22
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 11, "strategy": 11}
    assert block["baseline"]["trades"] == 998
    assert block["baseline"]["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert block["baseline"]["max_drawdown_pct"] == pytest.approx(16.91, abs=0.01)
    assert block["decision"]["ship"] is False
    assert block["decision"]["engine_match"] is True
    assert block["engine_match"] is True
    assert len(block["rules"]) == 11
    assert len(block["strategy"]) == 11
    assert block["monte_carlo"]["runs"] == 2000
    assert block["note"] == "In-sample research, not a promise. The forward test stays the gate."
    assert block["source"] == "docs/research/round-0.3.0-report.json"

    fake = summarize(
        {
            "hypotheses": {"rules": 1, "strategy": 1},
            "rules": {"a": {"passes": True, "cagr7": 60.0, "why": "ok"}},
            "strategy": {},
            "baseline": {
                "summary": {
                    "trades": 10,
                    "profit_factor": 2.0,
                    "win_rate": 0.5,
                    "pnl_net": 100.0,
                    "max_drawdown_peak_pct": 5.0,
                    "marked_max_drawdown_peak_pct": 6.0,
                    "losing_years": [],
                },
                "cagr7": 10.0,
            },
            "chosen": {
                "name": "a",
                "stage": "rule",
                "summary": {
                    "trades": 10,
                    "profit_factor": 2.0,
                    "win_rate": 0.5,
                    "pnl_net": 100.0,
                    "max_drawdown_peak_pct": 5.0,
                    "marked_max_drawdown_peak_pct": 6.0,
                    "losing_years": [],
                },
                "cagr7": 10.0,
            },
            "decision": {"ship": True, "reason": "a passed", "name": "a", "stage": "rule", "engine_match": True},
            "engine": {"2024_2026": {"match": {"accepted": True}}},
        },
        "round-0.9.9-report.json",
    )
    assert fake["round"] == "0.9.9"
    assert fake["passed"] == 1
    assert fake["tested"] == 1
    assert fake["decision"]["ship"] is True
    assert fake["engine_match"] is True
    assert fake["monte_carlo"] is None


def test_research_route_is_documented() -> None:
    from server.api import router

    paths = {getattr(route, "path", "") for route in router.routes}
    assert "/api/research" in paths
    assert "GET /api/research" in API_DOCS.read_text(encoding="utf-8")


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.3.0-preregistration.md",
        "round-0.3.0-strategy.md",
        "round-0.3.0.md",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8") + CHANGELOG_ARCHIVE.read_text(encoding="utf-8")
    assert "## 0.3.0 - " in changelog
    assert "round-0.3.0" in changelog
