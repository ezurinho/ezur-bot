from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.engine import TradingEngine
from server.models import Bar, Tick
from server.strategy.base import Signal, StrategyOutput, Warmup

DAY_ONE = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)


class _AlwaysSignalStrategy:
    id = "always"
    version = "0.0.0"
    params = {}

    def warmup_requirements(self):
        return Warmup(bars={"*": 1})

    def evaluate(self, md):
        return StrategyOutput(
            state="active",
            state_label="Asset",
            signal=Signal(
                key="always",
                side="long",
                reason="t",
                ts=md.clock,
                stop_price=md.bars[md.primary][-1].c - 5,
            ),
        )


def _tick(stamp: datetime, price: float = 100.0) -> Tick:
    return Tick(
        ts=stamp,
        bars={"PRIMARY": Bar(t=stamp, o=price, h=price + 1, l=price - 1, c=price + 0.5, v=10)},
    )


def test_startup_backfill_stale_rejection_stays_out_of_the_24h_book(settings, store, monkeypatch):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    engine._run_started_at = DAY_ONE + timedelta(minutes=30)
    monkeypatch.setattr("server.engine.now_utc", lambda: DAY_ONE + timedelta(minutes=20))

    engine._process(_tick(DAY_ONE))

    assert engine.state.block_reason == "stale_data"
    assert engine.rejection_totals()["stale_data"] == 1
    assert engine.refusal_recent() == []
    assert engine.rejection_window(DAY_ONE + timedelta(minutes=20)) == 0
    assert store.kv_get("rejection_ledger") in (None, [])
    event = next(
        row
        for row in store.list_events(limit=50)
        if row["category"] == "risk" and json.loads(row["meta"]).get("code") == "stale_data"
    )
    assert event["level"] == "info"
    assert json.loads(event["meta"])["startup_backfill"] is True


def test_live_stale_rejection_still_enters_the_24h_book(settings, store):
    engine = TradingEngine(settings, store, feed=None, strategy=_AlwaysSignalStrategy())
    engine.state.provider = "okx"
    engine.start()
    engine._run_started_at = DAY_ONE - timedelta(minutes=1)

    engine._note_rejection("stale_data", "the feed is stale", DAY_ONE)

    assert engine.rejection_totals()["stale_data"] == 1
    assert engine.rejection_window(DAY_ONE + timedelta(minutes=5)) == 1
    assert engine.refusal_recent()[-1]["code"] == "stale_data"
    assert len(store.kv_get("rejection_ledger") or []) == 1


def _bars(prices: list[float], start: datetime | None = None) -> list[tuple[datetime, float]]:
    base = start or datetime(2024, 1, 1, tzinfo=timezone.utc)
    return [(base + timedelta(days=index), price) for index, price in enumerate(prices)]


def test_market_derisk_halves_size_beyond_the_threshold():
    from tools import run_307_research as r307

    bars = {"BTC": _bars([100.0] * 10 + [90.0] * 5 + [80.0] * 5)}
    spec = {"index": "btc", "threshold": 15.0, "factor": 0.5, "peak_days": 365}
    size = r307._market_derisk(bars, spec)
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert size("BTC", "long", start + timedelta(days=5)) == 1.0
    assert size("BTC", "long", start + timedelta(days=12)) == 1.0
    assert size("BTC", "long", start + timedelta(days=17)) == 0.5
    assert size("BTC", "long", start) == 1.0


def test_market_derisk_uses_the_peak_window_and_no_look_ahead():
    from tools import run_307_research as r307

    bars = {"BTC": _bars([100.0] * 10 + [80.0] * 10)}
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    long_peak = r307._market_derisk(bars, {"index": "btc", "threshold": 15.0, "factor": 0.25, "peak_days": 365})
    short_peak = r307._market_derisk(bars, {"index": "btc", "threshold": 15.0, "factor": 0.25, "peak_days": 5})
    # The trade on day 12 sees the close of day 11 (80): 20% under the 100 peak.
    assert long_peak("BTC", "long", start + timedelta(days=12)) == 0.25
    # A 5-day peak forgets the old 100 by day 16 and sees only 80s: no drawdown.
    assert short_peak("BTC", "long", start + timedelta(days=16)) == 1.0
    assert long_peak("BTC", "long", start + timedelta(days=16)) == 0.25
    # The same day's close is never used: day 10 sees day 9 (100), not day 10 (80).
    assert long_peak("BTC", "long", start + timedelta(days=10)) == 1.0


def test_market_index_is_equal_weight_and_skips_missing_coins():
    from tools import run_307_research as r307

    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    bars = {
        "BTC": _bars([100.0, 110.0, 121.0], start),
        "ETH": _bars([100.0, 100.0, 100.0], start),
    }
    days, values = r307._market_index(bars, ["BTC", "ETH"])
    assert len(days) == 3
    assert values[0] == 1.0
    assert values[1] == 1.0 + (0.10 + 0.0) / 2
    assert values[2] == values[1] * (1.0 + (0.10 + 0.0) / 2)


def test_research_report_is_honest_and_matches_the_profile() -> None:
    import hashlib

    from server.config import load_settings
    from server.research_lab import _version, latest_research, report_path, summarize

    root = Path(__file__).resolve().parents[1]
    report_path_file = root / "docs" / "research" / "round-0.3.7-report.json"
    prereg = root / "docs" / "research" / "round-0.3.7-preregistration.md"
    note = root / "docs" / "research" / "round-0.3.7.md"
    strategy = root / "docs" / "research" / "round-0.3.7-strategy.md"
    report = json.loads(report_path_file.read_text(encoding="utf-8"))
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.3.7-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"strategy": 16, "overlay": 12, "combo": 24}
    assert report["labels"] == {
        "strategy": "near-miss refinements",
        "overlay": "market drawdown-state de-risk overlays",
        "combo": "overlay combinations",
    }
    assert "market drawdown-state de-risk overlays" in report["tested_line"]
    assert len(report["strategy"]) == 16
    assert len(report["overlay"]) == 12
    assert len(report["combo"]) == 24

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 998
    assert baseline["summary"]["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert baseline["fresh"]["pnl_net"] == pytest.approx(66788.90, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(363688.05, abs=0.01)

    strategy_items = report["strategy"]
    assert strategy_items["channel_28"]["cagr7"] == pytest.approx(53.44, abs=0.01)
    assert strategy_items["channel_28"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.29, abs=0.01)
    assert strategy_items["channel_28"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.45, abs=0.01)
    assert strategy_items["channel_28"]["passes"] is False
    assert "marked drawdown" in strategy_items["channel_28"]["why"]
    assert strategy_items["stop_275"]["cagr7"] == pytest.approx(54.22, abs=0.01)
    assert strategy_items["stop_275"]["passes"] is False
    assert strategy_items["stop_25_trail_45"]["cagr7"] == pytest.approx(70.63, abs=0.01)
    assert strategy_items["trail_45"]["summary"]["losing_years"] == [2022]
    assert strategy_items["pyramid_025"]["cagr7"] == pytest.approx(45.91, abs=0.01)
    assert all(item["passes"] is False for item in strategy_items.values())

    overlay = report["overlay"]
    assert overlay["derisk_btc_15_05"]["cagr7"] == pytest.approx(43.06, abs=0.01)
    assert overlay["derisk_btc_15_05"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(13.09, abs=0.01)
    assert overlay["derisk_btc_15_05"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.01, abs=0.01)
    assert overlay["derisk_btc_15_05"]["reduced"] == 515
    assert overlay["derisk_btc_15_05"]["passes"] is False
    assert overlay["derisk_basket_15_05"]["cagr7"] == pytest.approx(29.78, abs=0.01)
    assert overlay["derisk_btc_15_00"]["cagr7"] == pytest.approx(30.61, abs=0.01)
    assert all(item["passes"] is False for item in overlay.values())

    combo = report["combo"]
    assert combo["pyramid_2_derisk_btc_15_05"]["cagr7"] == pytest.approx(52.85, abs=0.01)
    assert combo["vol_target_060_derisk_btc_15_05"]["cagr7"] == pytest.approx(50.85, abs=0.01)
    assert combo["vol_target_060_derisk_btc_15_05"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.11, abs=0.01)
    assert combo["stop_25_derisk_btc_15_05"]["cagr7"] == pytest.approx(46.14, abs=0.01)
    assert all(item["passes"] is False for item in combo.values())

    engine = report["engine"]
    assert engine["2024_2026"]["replay"]["pnl_net"] == pytest.approx(63274.82, abs=0.01)
    assert engine["2024_2026"]["engine"]["pnl_net"] == pytest.approx(63442.14, abs=0.01)
    assert engine["2024_2026"]["match"]["accepted"] is True
    assert engine["2026_only"]["replay"]["pnl_net"] == pytest.approx(17694.86, abs=0.01)
    assert engine["2026_only"]["engine"]["pnl_net"] == pytest.approx(19648.35, abs=0.01)
    assert engine["2026_only"]["match"]["accepted"] is True
    assert report["monte_carlo"]["runs"] == 2000
    assert report["monte_carlo"]["return_pct"]["median"] == pytest.approx(50.93, abs=0.01)
    assert report["chosen"]["name"] == "baseline"
    assert report["decision"]["ship"] is False
    assert report["decision"]["engine_match"] is True
    assert "no variant passed" in report["decision"]["reason"]

    assert "Round 0.3.7" in note.read_text(encoding="utf-8")
    strategy_text = strategy.read_text(encoding="utf-8")
    assert "no variant passed" in strategy_text
    assert "market drawdown-state de-risk overlay" in strategy_text

    assert _version(Path("round-0.3.7-report.json")) == (0, 3, 7)
    path = report_path()
    assert path is not None and path.name == "round-0.3.7-report.json"
    block = latest_research()
    assert block["available"] is True
    assert block["round"] == "0.3.7"
    assert block["tested"] == 52
    assert block["passed"] == 0
    assert block["hypotheses"] == {"rules": 0, "strategy": 16, "overlay": 12, "combo": 24}
    assert block["labels"] == {
        "rules": "coin rules",
        "strategy": "near-miss refinements",
        "overlay": "market drawdown-state de-risk overlays",
        "combo": "overlay combinations",
    }
    assert len(block["strategy"]) == 16
    assert len(block["overlay"]) == 12
    assert len(block["combo"]) == 24
    assert block["decision"]["ship"] is False
    assert block["decision"]["engine_match"] is True
    assert block["source"] == "docs/research/round-0.3.7-report.json"

    old = summarize(json.loads((root / "docs" / "research" / "round-0.3.6-report.json").read_text(encoding="utf-8")), "round-0.3.6-report.json")
    assert old["round"] == "0.3.6"
    assert old["tested"] == 50
    assert old["overlay"] == []

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.id == "channel_trend"
    assert profile.strategy.params["channel"] == 30
    assert profile.strategy.params["stop_atr"] == 3.0
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.risk.risk_per_trade_pct == 1.0
    assert profile.risk.max_pyramid_adds == 1
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.48


def test_round_docs_are_listed_and_the_changelog_names_the_round() -> None:
    root = Path(__file__).resolve().parents[1]
    index = (root / "docs" / "README.md").read_text(encoding="utf-8")
    for name in (
        "round-0.3.7-preregistration.md",
        "round-0.3.7-strategy.md",
        "round-0.3.7.md",
        "round-0.3.7-report.json",
    ):
        assert name in index
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## 0.3.7 - " in changelog
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "ezur-setup-0.3.7.exe" in readme
    assert "round-0.3.7.md" in readme
    assert 'version = "0.3.7"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert '__version__ = "0.3.7"' in (root / "server" / "__init__.py").read_text(encoding="utf-8")
    assert '"version": "0.3.7"' in (root / "frontend" / "package.json").read_text(encoding="utf-8")
    assert '#define AppVersion "0.3.7"' in (root / "installer" / "ezur.iss").read_text(encoding="utf-8")
    spec = (root / "installer" / "ezur.spec").read_text(encoding="utf-8")
    assert "round-0.3.7-report.json" in spec
