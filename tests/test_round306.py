"""Round 0.3.6: funding crowding filter, funding tilt, Donchian channel ensemble, ATR compression, body quality, volume and slope filters, partial exits, re-entry, break-even and trail-by-R."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.config import load_settings
from server.models import Bar, SessionInfo
from server.research_lab import _version, latest_research, report_path, summarize
from server.strategy import registry
from server.strategy.base import MarketData
from server.strategy.channel_ensemble import ChannelEnsembleStrategy

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.3.6-report.json"
REPORT_305 = ROOT / "docs" / "research" / "round-0.3.5-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.3.6-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.3.6.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.3.6-strategy.md"
DOCS_INDEX = ROOT / "docs" / "README.md"
CHANGELOG = ROOT / "CHANGELOG.md"
README = ROOT / "README.md"
PROFILE = ROOT / "profiles" / "okx" / "config.json"

STRATEGY_VARIANTS = [
    "vol_12", "vol_15", "slope_10", "slope_20", "filter_days_100", "filter_days_200",
    "mom_30", "mom_60", "compression_08", "compression_09", "body_70",
    "partial_10", "partial_15", "reentry_1", "be_05", "be_15", "trail_r_10",
    "pyramid_2", "hold_100", "funding_0", "funding_1", "funding_2",
]
ENSEMBLE_VARIANTS = [
    "ensemble_2of4", "ensemble_3of4", "ensemble_4of4",
    "ensemble_2of3", "ensemble_3of3", "ensemble_3of5",
]
CROWD_VARIANTS = [
    "crowd_long_90", "crowd_long_95", "crowd_long_99", "crowd_both_90",
    "crowd_both_95", "crowd_long_95_180d", "crowd_abs_38", "crowd_abs_50",
]
COMBO_VARIANTS = [
    "baseline_crowd_long_95", "baseline_crowd_both_95", "baseline_tilt",
    "trail_5_crowd_long_95", "trail_5_crowd_both_95", "stop_25_crowd_long_95",
    "adx_20_crowd_long_95", "vol_target_060_crowd_long_95",
    "universe_40_mom60_crowd_long_95", "ensemble_2of4_crowd_long_95",
    "ensemble_3of4_crowd_long_95", "partial_15_crowd_long_95",
    "vol_15_crowd_long_95", "compression_08_crowd_long_95",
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
    assert report["schema"] == "ezur-bot-round-0.3.6-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"strategy": 22, "ensemble": 6, "crowd": 8, "combo": 14}
    assert report["labels"] == {
        "strategy": "strategy and risk variants",
        "ensemble": "channel ensemble variants",
        "crowd": "funding crowding filters",
        "combo": "combinations",
    }
    assert "funding crowding filters" in report["tested_line"]
    assert "Donchian channel ensemble" in report["tested_line"]
    assert sorted(report["strategy"]) == sorted(STRATEGY_VARIANTS + ENSEMBLE_VARIANTS)
    assert sorted(report["crowd"]) == sorted(CROWD_VARIANTS)
    assert sorted(report["combo"]) == sorted(COMBO_VARIANTS)

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 998
    assert baseline["summary"]["profit_factor"] == pytest.approx(2.062, abs=0.001)
    assert baseline["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert baseline["summary"]["losing_years"] == []
    assert baseline["fresh"]["pnl_net"] == pytest.approx(66788.90, abs=0.01)
    assert baseline["fresh"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert baseline["fresh"]["marked_max_drawdown_peak_pct"] == pytest.approx(27.21, abs=0.01)
    assert report["baseline_8"]["cagr7"] == pytest.approx(52.01, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(363688.05, abs=0.01)
    assert report["robustness"]["cagr7"] == pytest.approx(47.99, abs=0.01)

    strategy = report["strategy"]
    assert strategy["pyramid_2"]["cagr7"] == pytest.approx(65.53, abs=0.01)
    assert strategy["pyramid_2"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(17.69, abs=0.01)
    assert strategy["pyramid_2"]["passes"] is False
    assert "closed drawdown" in strategy["pyramid_2"]["why"]
    assert strategy["reentry_1"]["cagr7"] == pytest.approx(52.53, abs=0.01)
    assert strategy["vol_12"]["cagr7"] == pytest.approx(49.62, abs=0.01)
    assert strategy["vol_15"]["cagr7"] == pytest.approx(46.83, abs=0.01)
    assert strategy["slope_10"]["cagr7"] == pytest.approx(35.77, abs=0.01)
    assert strategy["slope_20"]["cagr7"] == pytest.approx(33.13, abs=0.01)
    assert strategy["filter_days_100"]["cagr7"] == pytest.approx(34.13, abs=0.01)
    assert strategy["filter_days_200"]["cagr7"] == pytest.approx(34.82, abs=0.01)
    assert strategy["mom_30"]["cagr7"] == pytest.approx(40.70, abs=0.01)
    assert strategy["mom_60"]["cagr7"] == pytest.approx(46.05, abs=0.01)
    assert strategy["compression_08"]["cagr7"] == pytest.approx(2.24, abs=0.01)
    assert strategy["compression_09"]["cagr7"] == pytest.approx(13.20, abs=0.01)
    assert strategy["body_70"]["cagr7"] == pytest.approx(43.02, abs=0.01)
    assert strategy["partial_10"]["cagr7"] == pytest.approx(17.51, abs=0.01)
    assert strategy["partial_15"]["cagr7"] == pytest.approx(14.46, abs=0.01)
    assert strategy["be_05"]["cagr7"] == pytest.approx(40.75, abs=0.01)
    assert strategy["be_15"]["cagr7"] == pytest.approx(49.78, abs=0.01)
    assert strategy["trail_r_10"]["cagr7"] == pytest.approx(15.91, abs=0.01)
    assert strategy["hold_100"]["cagr7"] == pytest.approx(49.44, abs=0.01)
    assert strategy["funding_0"]["cagr7"] == pytest.approx(51.66, abs=0.01)
    assert strategy["funding_1"]["cagr7"] == pytest.approx(45.72, abs=0.01)
    assert strategy["funding_2"]["cagr7"] == pytest.approx(49.03, abs=0.01)
    assert strategy["ensemble_2of4"]["cagr7"] == pytest.approx(50.00, abs=0.01)
    assert strategy["ensemble_2of4"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.01, abs=0.01)
    assert strategy["ensemble_2of4"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.23, abs=0.01)
    assert strategy["ensemble_3of4"]["cagr7"] == pytest.approx(37.13, abs=0.01)
    assert strategy["ensemble_4of4"]["cagr7"] == pytest.approx(35.22, abs=0.01)
    assert strategy["ensemble_2of3"]["cagr7"] == pytest.approx(50.00, abs=0.01)
    assert strategy["ensemble_3of3"]["cagr7"] == pytest.approx(37.13, abs=0.01)
    assert strategy["ensemble_3of5"]["cagr7"] == pytest.approx(50.00, abs=0.01)
    assert all(item["passes"] is False for item in strategy.values())

    crowd = report["crowd"]
    assert crowd["crowd_long_90"]["cagr7"] == pytest.approx(37.00, abs=0.01)
    assert crowd["crowd_long_90"]["dropped"] == 146
    assert crowd["crowd_long_95"]["cagr7"] == pytest.approx(47.76, abs=0.01)
    assert crowd["crowd_long_99"]["cagr7"] == pytest.approx(46.81, abs=0.01)
    assert crowd["crowd_both_90"]["cagr7"] == pytest.approx(37.15, abs=0.01)
    assert crowd["crowd_both_95"]["cagr7"] == pytest.approx(48.77, abs=0.01)
    assert crowd["crowd_long_95_180d"]["cagr7"] == pytest.approx(44.06, abs=0.01)
    assert crowd["crowd_abs_38"]["cagr7"] == pytest.approx(51.77, abs=0.01)
    assert crowd["crowd_abs_50"]["cagr7"] == pytest.approx(51.82, abs=0.01)
    assert all(item["passes"] is False for item in crowd.values())

    combo = report["combo"]
    assert combo["baseline_crowd_long_95"]["cagr7"] == pytest.approx(47.76, abs=0.01)
    assert combo["baseline_crowd_both_95"]["cagr7"] == pytest.approx(48.77, abs=0.01)
    assert combo["baseline_tilt"]["cagr7"] == pytest.approx(49.75, abs=0.01)
    assert combo["trail_5_crowd_long_95"]["cagr7"] == pytest.approx(45.70, abs=0.01)
    assert combo["trail_5_crowd_both_95"]["cagr7"] == pytest.approx(46.74, abs=0.01)
    assert combo["stop_25_crowd_long_95"]["cagr7"] == pytest.approx(52.73, abs=0.01)
    assert combo["stop_25_crowd_long_95"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(17.80, abs=0.01)
    assert combo["adx_20_crowd_long_95"]["cagr7"] == pytest.approx(51.22, abs=0.01)
    assert combo["vol_target_060_crowd_long_95"]["cagr7"] == pytest.approx(55.19, abs=0.01)
    assert combo["vol_target_060_crowd_long_95"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(19.91, abs=0.01)
    assert combo["vol_target_060_crowd_long_95"]["passes"] is False
    assert combo["universe_40_mom60_crowd_long_95"]["cagr7"] == pytest.approx(48.83, abs=0.01)
    assert combo["ensemble_2of4_crowd_long_95"]["cagr7"] == pytest.approx(45.23, abs=0.01)
    assert combo["ensemble_3of4_crowd_long_95"]["cagr7"] == pytest.approx(32.92, abs=0.01)
    assert combo["partial_15_crowd_long_95"]["cagr7"] == pytest.approx(14.24, abs=0.01)
    assert combo["vol_15_crowd_long_95"]["cagr7"] == pytest.approx(42.14, abs=0.01)
    assert combo["compression_08_crowd_long_95"]["cagr7"] == pytest.approx(1.27, abs=0.01)
    assert all(item["passes"] is False for item in combo.values())

    engine = report["engine"]
    assert engine["2024_2026"]["replay"]["pnl_net"] == pytest.approx(63274.82, abs=0.01)
    assert engine["2024_2026"]["replay"]["trades"] == 444
    assert engine["2024_2026"]["engine"]["pnl_net"] == pytest.approx(63442.14, abs=0.01)
    assert engine["2024_2026"]["engine"]["trades"] == 441
    assert engine["2024_2026"]["match"]["accepted"] is True
    assert engine["2026_only"]["replay"]["pnl_net"] == pytest.approx(17694.86, abs=0.01)
    assert engine["2026_only"]["replay"]["trades"] == 142
    assert engine["2026_only"]["engine"]["pnl_net"] == pytest.approx(19648.35, abs=0.01)
    assert engine["2026_only"]["engine"]["trades"] == 142
    assert engine["2026_only"]["match"]["accepted"] is True

    mc = report["monte_carlo"]
    assert mc["runs"] == 2000
    assert mc["return_pct"]["median"] == pytest.approx(50.93, abs=0.01)
    assert mc["max_drawdown_pct"]["median"] == pytest.approx(7.59, abs=0.01)
    assert mc["chance_losing_year"] == pytest.approx(0.038, abs=0.001)
    assert mc["chance_ruin"] == 0.0

    assert report["chosen"]["name"] == "baseline"
    assert report["chosen"]["stage"] == "baseline"
    assert report["decision"]["ship"] is False
    assert report["decision"]["engine_match"] is True
    assert "no variant passed" in report["decision"]["reason"]

    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.3.6" in NOTE.read_text(encoding="utf-8")
    strategy_text = STRATEGY.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "funding crowding filter" in strategy_text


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
    assert profile.promotion.required is False
    assert profile.promotion.mode == "reduce"
    assert profile.promotion.size_factor == 0.25


def test_research_endpoint_summarizes_the_latest_report() -> None:
    assert _version(Path("round-0.3.6-report.json")) == (0, 3, 6)
    assert _version(Path("round-0.3.5-report.json")) == (0, 3, 5)
    path = report_path()
    assert path is not None and path.name == "round-0.3.6-report.json"

    block = latest_research()
    assert block["available"] is True
    assert block["round"] == "0.3.6"
    assert block["tested"] == 50
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 0, "strategy": 22, "ensemble": 6, "crowd": 8, "combo": 14}
    assert block["labels"] == {
        "rules": "coin rules",
        "strategy": "strategy and risk variants",
        "ensemble": "channel ensemble variants",
        "crowd": "funding crowding filters",
        "combo": "combinations",
    }
    assert "funding crowding filters" in block["tested_line"]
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
    assert len(block["strategy"]) == 28
    assert len(block["crowd"]) == 8
    assert len(block["combo"]) == 14
    assert block["monte_carlo"]["runs"] == 2000
    assert block["note"] == "In-sample research, not a promise. The forward test stays the gate."
    assert block["source"] == "docs/research/round-0.3.6-report.json"

    old = summarize(json.loads(REPORT_305.read_text(encoding="utf-8")), REPORT_305.name)
    assert old["round"] == "0.3.5"
    assert old["tested"] == 42
    assert old["hypotheses"] == {"rules": 8, "strategy": 34}
    assert old["crowd"] == []
    assert old["combo"] == []


def test_new_research_plugin_is_registered_and_votes_across_channels() -> None:
    assert "channel_ensemble" in registry.available()
    strategy = registry.resolve_strategy("channel_ensemble", {"channels": [5, 10], "min_votes": 2})
    assert isinstance(strategy, ChannelEnsembleStrategy)
    assert strategy.warmup_requirements().bars == {"*": 203}

    fast = registry.resolve_strategy(
        "channel_ensemble", {"channels": [5, 10], "min_votes": 2, "filter": 0, "adx_period": 0}
    )
    assert fast.warmup_requirements().bars == {"*": 16}
    rising = [100.0 + index for index in range(20)]
    signal = fast.evaluate(_market(_bars(rising)))
    assert signal.signal is not None and signal.signal.side == "long"
    assert signal.signal.stop_price < rising[-1]
    flat = fast.evaluate(_market(_bars([100.0] * 20)))
    assert flat.state == "scanning"
    assert flat.signal is None


def test_update_launch_drops_pyinstaller_private_env(monkeypatch) -> None:
    """A new exe started with the old _MEI folder dies with missing modules."""
    from server import update

    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "C:/Temp/_MEIold")
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", "C:/old/ezur.exe")
    monkeypatch.setenv("_PYI_PARENT_PROCESS_LEVEL", "1")
    monkeypatch.setenv("_PYI_SPLASH_IPC", "0")
    monkeypatch.setenv("_MEIPASS2", "C:/Temp/_MEIold")
    monkeypatch.setenv("EZUR_KEEP_ME", "yes")
    env = update._child_env()
    for name in update.PYI_ENV_VARS:
        assert name not in env
    assert env["EZUR_KEEP_ME"] == "yes"

    seen: dict[str, object] = {}

    class FakePopen:
        def __init__(self, command, **kwargs):
            seen["command"] = command
            seen["env"] = kwargs.get("env")

    monkeypatch.setattr(subprocess, "Popen", FakePopen)
    update._launch_command(["C:/ezur.exe", "--updated", "--port", "8765"])
    assert seen["command"] == ["C:/ezur.exe", "--updated", "--port", "8765"]
    child_env = seen["env"]
    assert isinstance(child_env, dict)
    assert "_PYI_APPLICATION_HOME_DIR" not in child_env
    assert "_PYI_PARENT_PROCESS_LEVEL" not in child_env
    assert child_env["EZUR_KEEP_ME"] == "yes"


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    index = DOCS_INDEX.read_text(encoding="utf-8")
    for name in (
        "round-0.3.6-preregistration.md",
        "round-0.3.6-strategy.md",
        "round-0.3.6.md",
        "round-0.3.6-report.json",
    ):
        assert name in index
    changelog = CHANGELOG.read_text(encoding="utf-8")
    assert "## 0.3.6 - " in changelog
    readme = README.read_text(encoding="utf-8")
    assert "ezur-setup-0.3.6.exe" in readme
    assert "round-0.3.6.md" in readme
    assert 'version = "0.3.6"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.3.6"' in (ROOT / "server" / "__init__.py").read_text(encoding="utf-8")
    assert '"version": "0.3.6"' in (ROOT / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '#define AppVersion "0.3.6"' in (ROOT / "installer" / "ezur.iss").read_text(encoding="utf-8")
    spec = (ROOT / "installer" / "ezur.spec").read_text(encoding="utf-8")
    assert "round-0.3.6-report.json" in spec
