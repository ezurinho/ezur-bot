from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.config import load_settings
from server.models import Bar, EngineState, SessionInfo
from server.research_lab import summarize
from server.snapshot import SnapshotBuilder
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy


def _report(root: Path) -> dict:
    return json.loads((root / "docs" / "research" / "round-0.3.8-report.json").read_text(encoding="utf-8"))


def test_research_report_is_honest_and_matches_the_profile() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path_file = root / "docs" / "research" / "round-0.3.8-report.json"
    prereg = root / "docs" / "research" / "round-0.3.8-preregistration.md"
    note = root / "docs" / "research" / "round-0.3.8.md"
    strategy = root / "docs" / "research" / "round-0.3.8-strategy.md"
    report = _report(root)
    strategy_text = strategy.read_text(encoding="utf-8")
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.3.8-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"day": 6, "strategy": 7, "combo": 14}
    assert report["labels"] == {
        "day": "day-of-week entry filters",
        "strategy": "near-miss refinements",
        "combo": "combinations",
    }
    assert "6 day-of-week entry filters" in report["tested_line"]
    assert len(report["day"]) == 6
    assert len(report["strategy"]) == 7
    assert len(report["combo"]) == 14

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 998
    assert baseline["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert baseline["fresh"]["pnl_net"] == pytest.approx(66788.90, abs=0.01)
    assert report["robustness"]["cagr7"] == pytest.approx(48.52, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(373596.56, abs=0.01)
    assert report["robustness"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert report["robustness"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert report["robustness"]["summary"]["losing_years"] == []

    day = report["day"]
    sun = day["skip_sun_fill"]
    assert sun["passes"] is True
    assert sun["day"] == {"weekdays": [6]}
    assert sun["cagr7"] == pytest.approx(53.79, abs=0.01)
    assert sun["summary"]["trades"] == 922
    assert sun["summary"]["profit_factor"] == pytest.approx(2.225, abs=0.001)
    assert sun["summary"]["win_rate"] == pytest.approx(0.3015, abs=0.0001)
    assert sun["summary"]["pnl_net"] == pytest.approx(483584.25, abs=0.01)
    assert sun["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert sun["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert sun["summary"]["losing_years"] == []
    assert sun["removed"] == 484
    assert sun["net_without_best"] == pytest.approx(391498.50, abs=0.01)
    assert sun["robust"]["cagr7"] == pytest.approx(48.52, abs=0.01)
    assert sun["robust"]["summary"]["pnl_net"] == pytest.approx(373596.56, abs=0.01)
    assert sun["robust"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert sun["robust"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert sun["robust"]["summary"]["losing_years"] == []
    assert sun["fresh"]["summary"]["trades"] == 475
    assert sun["fresh"]["summary"]["pnl_net"] == pytest.approx(73235.50, abs=0.01)
    assert sun["fresh"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert sun["fresh"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(26.21, abs=0.01)
    assert sun["fresh"]["summary"]["losing_years"] == []
    assert sun["full_40"]["cagr7"] == pytest.approx(52.52, abs=0.01)
    assert sun["full_40"]["summary"]["pnl_net"] == pytest.approx(454938.77, abs=0.01)
    assert sun["full_40"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(13.97, abs=0.01)
    assert sun["full_40"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert sun["full_40"]["passes"] is False
    assert "not above 53.23%" in sun["full_40"]["why"]

    assert day["skip_sat_fill"]["cagr7"] == pytest.approx(44.35, abs=0.01)
    assert day["skip_sat_fill"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(18.57, abs=0.01)
    assert day["skip_weekend_fill"]["cagr7"] == pytest.approx(46.07, abs=0.01)
    assert day["skip_weekend_fill"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(12.61, abs=0.01)
    assert day["skip_sun_us_fill"]["cagr7"] == pytest.approx(48.33, abs=0.01)
    assert day["skip_weekend_short_fill"]["cagr7"] == pytest.approx(50.09, abs=0.01)
    assert day["skip_weekend_long_fill"]["cagr7"] == pytest.approx(47.40, abs=0.01)
    assert all(item["passes"] is False for name, item in day.items() if name != "skip_sun_fill")

    strategy_items = report["strategy"]
    assert strategy_items["pyramid_075"]["cagr7"] == pytest.approx(60.88, abs=0.01)
    assert strategy_items["pyramid_100"]["cagr7"] == pytest.approx(67.45, abs=0.01)
    assert strategy_items["trail_425"]["cagr7"] == pytest.approx(52.42, abs=0.01)
    assert strategy_items["stop_25_trail_45_adx_22"]["cagr7"] == pytest.approx(78.29, abs=0.01)
    assert strategy_items["stop_25_trail_45_filter_220"]["cagr7"] == pytest.approx(73.32, abs=0.01)
    assert strategy_items["stop_25_trail_45_channel_28"]["cagr7"] == pytest.approx(74.27, abs=0.01)
    assert strategy_items["reentry_1_stop_25_skip_weekend"]["cagr7"] == pytest.approx(52.75, abs=0.01)
    assert all(item["passes"] is False for item in strategy_items.values())

    combo = report["combo"]
    assert combo["stop_25_trail_45_skip_weekend"]["cagr7"] == pytest.approx(69.55, abs=0.01)
    assert combo["stop_25_trail_45_skip_weekend"]["passes"] is False
    assert "fresh marked drawdown 36.47%" in combo["stop_25_trail_45_skip_weekend"]["why"]
    assert combo["stop_25_trail_5_skip_weekend"]["cagr7"] == pytest.approx(66.29, abs=0.01)
    assert combo["stop_25_adx_22_skip_weekend"]["cagr7"] == pytest.approx(55.66, abs=0.01)
    assert combo["trail_5_skip_weekend"]["cagr7"] == pytest.approx(57.96, abs=0.01)
    assert combo["trail_5_skip_weekend"]["robust"]["summary"]["pnl_net"] == pytest.approx(280067.68, abs=0.01)
    assert combo["trail_5_skip_weekend"]["passes"] is False
    assert combo["stop_25_skip_weekend"]["cagr7"] == pytest.approx(55.06, abs=0.01)
    assert "fresh marked drawdown 34.18%" in combo["stop_25_skip_weekend"]["why"]
    assert combo["adx_20_skip_weekend"]["cagr7"] == pytest.approx(51.39, abs=0.01)
    assert combo["filter_150_skip_weekend"]["cagr7"] == pytest.approx(51.06, abs=0.01)
    assert combo["vol_065_derisk_btc_15_05"]["cagr7"] == pytest.approx(53.83, abs=0.01)
    assert combo["vol_070_derisk_btc_15_05"]["cagr7"] == pytest.approx(56.02, abs=0.01)
    assert combo["vol_065_derisk_btc_20_05"]["cagr7"] == pytest.approx(53.65, abs=0.01)
    assert combo["vol_070_derisk_btc_20_05"]["cagr7"] == pytest.approx(55.78, abs=0.01)
    assert combo["skip_weekend_fill_derisk_btc_15_05"]["cagr7"] == pytest.approx(36.50, abs=0.01)
    regime = combo["regime_risk_125_075"]
    assert regime["passes"] is True
    assert regime["cagr7"] == pytest.approx(58.21, abs=0.01)
    assert regime["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.80, abs=0.01)
    assert regime["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert regime["regime"] == {"above": 1.25, "below": 0.75, "sma_days": 200}
    assert "does not implement" in strategy_text
    assert combo["regime_risk_150_050"]["cagr7"] == pytest.approx(57.11, abs=0.01)
    assert combo["regime_risk_150_050"]["passes"] is False
    assert all(
        item["passes"] is False
        for name, item in combo.items()
        if name not in {"regime_risk_125_075"}
    )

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

    chosen = report["chosen"]
    assert chosen["name"] == "skip_sun_fill"
    assert chosen["stage"] == "day"
    assert chosen["engine_supported"] is True
    assert chosen["day_spec"] == {"weekdays": [6]}
    assert chosen["strategy_params"]["excluded_entry_weekdays"] == [6]
    assert chosen["strategy_params"]["channel"] == 30
    assert chosen["strategy_params"]["stop_atr"] == 3.0
    assert chosen["strategy_params"]["trail_atr_k"] == 4.0
    assert chosen["net_without_best"] == pytest.approx(391498.50, abs=0.01)
    assert report["decision"]["ship"] is True
    assert report["decision"]["name"] == "skip_sun_fill"
    assert report["decision"]["stage"] == "day"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["reason"] == "skip_sun_fill passed every bar with the highest 7-year CAGR"

    assert "Round 0.3.8" in note.read_text(encoding="utf-8")
    assert "skip_sun_fill" in strategy_text
    assert "no Sun fills" in strategy_text

    block = summarize(report, report_path_file.name)
    assert block["available"] is True
    assert block["round"] == "0.3.8"
    assert block["tested"] == 27
    assert block["passed"] == 2
    assert block["hypotheses"] == {"rules": 0, "strategy": 7, "day": 6, "combo": 14}
    assert block["labels"] == {
        "rules": "coin rules",
        "strategy": "near-miss refinements",
        "day": "day-of-week entry filters",
        "combo": "combinations",
    }
    assert len(block["day"]) == 6
    assert len(block["strategy"]) == 7
    assert len(block["combo"]) == 14
    assert block["decision"]["ship"] is True
    assert block["decision"]["name"] == "skip_sun_fill"
    assert block["decision"]["engine_match"] is True
    assert block["source"] == "docs/research/round-0.3.8-report.json"

    old = summarize(
        json.loads((root / "docs" / "research" / "round-0.3.7-report.json").read_text(encoding="utf-8")),
        "round-0.3.7-report.json",
    )
    assert old["round"] == "0.3.7"
    assert old["tested"] == 52
    assert old["day"] == []

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.id == "channel_trend"
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert profile.strategy.params["channel"] == 30
    assert profile.strategy.params["stop_atr"] == 3.0
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.risk.risk_per_trade_pct == 1.0
    assert profile.risk.max_pyramid_adds == 1
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.30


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


def test_sunday_fill_filter_blocks_the_saturday_close_and_notes_the_rule():
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    saturday = datetime(2026, 1, 10, 20, tzinfo=timezone.utc)
    bars = _bars_at(saturday - timedelta(hours=4 * 15), closes)
    assert bars[-1].t.weekday() == 5 and bars[-1].t.hour == 20
    blocked = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_weekdays": [6]})
    out = blocked.evaluate(_md(bars))
    assert out.signal is None
    assert out.state == "scanning"
    assert out.phases[-1].detail == "Sunday entry excluded"

    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_weekdays": [5]})
    allowed = other.evaluate(_md(bars))
    assert allowed.signal is not None
    assert "no Saturday entries" in allowed.signal.reason


def test_snapshot_strategy_block_carries_the_excluded_entry_weekdays(settings):
    state = EngineState(
        status="stopped",
        mode="paper",
        session=SessionInfo(id="2026-01-15:RTH", label="RTH", is_open=True),
        provider="simulated",
        quality="ok",
        equity=25000.0,
    )
    default = SnapshotBuilder(settings).build(state, None)["data"]["strategy"]
    assert default["excluded_entry_weekdays"] == []

    settings.strategy.id = "channel_trend"
    settings.strategy.params = {"excluded_entry_weekdays": [6]}
    snapshot = SnapshotBuilder(settings).build(state, None)["data"]["strategy"]
    assert snapshot["excluded_entry_weekdays"] == [6]


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    root = Path(__file__).resolve().parents[1]
    index = (root / "docs" / "README.md").read_text(encoding="utf-8")
    for name in (
        "round-0.3.8-preregistration.md",
        "round-0.3.8-strategy.md",
        "round-0.3.8.md",
        "round-0.3.8-report.json",
    ):
        assert name in index
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8") + (root / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md").read_text(encoding="utf-8")
    assert "## 0.3.8 - " in changelog
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "round-0.3.8.md" in readme
    spec = (root / "installer" / "ezur.spec").read_text(encoding="utf-8")
    assert "round-0.3.8-report.json" in spec
