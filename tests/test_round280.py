"""Round 0.2.80: the engine's soft brake in the replay, goal card, weekly report."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import equity
from server import goal as goal_module
from server.alerts import WebhookNotifier
from server.config import Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.models import SessionInfo, TradeRecord
from server.portfolio import ReplayTrade, replay, summary
from server.snapshot import SnapshotBuilder
from server.strategy.null_strategy import NullStrategy

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.80-report.json"
REPORT_291 = ROOT / "docs" / "research" / "round-0.2.91-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.80-preregistration.md"
GOAL_TS = ROOT / "frontend" / "src" / "goal.ts"


class Capture:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def __call__(self, payload: dict) -> None:
        self.sent.append(payload)


def _notifier(transport) -> WebhookNotifier:
    return WebhookNotifier(
        "http://example.test/hook",
        min_level="warn",
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
        max_retries=1,
        transport=transport,
    )


def _drain(notifier: WebhookNotifier, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while notifier.stats["queued"] > notifier.stats["sent"] + notifier.stats["failed"]:
        if time.monotonic() > deadline:
            break
        time.sleep(0.01)


# --- research report ------------------------------------------------------


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["hypotheses"] == {"brakes": 32, "variants": 15, "combos": 10}
    assert report["window"]["start"].startswith("2024-01-01")
    assert report["window"]["end"].startswith("2026-12-01")

    honest = report["honest_rule"]
    summary_honest = honest["summary"]
    assert honest["name"] == "year_pf16_n75"
    assert report["decision"]["honest_rule"] == "year_pf16_n75"
    assert honest["list_2026"] == ["BTC", "ETH", "FIL", "XRP"]
    assert summary_honest["trades"] == 509
    assert summary_honest["pnl_net"] == pytest.approx(31701.84, abs=0.01)
    assert summary_honest["max_drawdown_peak_pct"] == pytest.approx(18.97, abs=0.01)
    assert summary_honest["marked_max_drawdown_peak_pct"] == pytest.approx(39.03, abs=0.01)
    assert summary_honest["losing_years"] == [2025]

    base = report["base"]
    assert base["no_brake"]["pnl_net"] == pytest.approx(51567.70, abs=0.01)
    assert base["no_brake"]["max_drawdown_peak_pct"] == pytest.approx(12.01, abs=0.01)
    assert base["no_brake"]["marked_max_drawdown_peak_pct"] == pytest.approx(33.46, abs=0.01)
    assert base["old_brake"]["pnl_net"] == pytest.approx(49624.59, abs=0.01)
    assert base["old_brake"]["max_drawdown_peak_pct"] == pytest.approx(11.93, abs=0.01)
    assert base["old_brake"]["marked_max_drawdown_peak_pct"] == pytest.approx(33.48, abs=0.01)

    assert len(report["brake_grid"]) == 33
    assert report["brake_grid"]["no_brake"]["passes"] is True
    assert report["brake_grid"]["brake_20_25_150"]["passes"] is False
    assert report["brake_grid"]["brake_20_100_125"]["passes"] is True
    assert report["chosen_brake"] == {
        "name": "brake_20_100_125",
        "limit": 20.0,
        "floor": 1.0,
        "halt": 1.25,
        "rule": "tightest brake with net >= 99.9% of the no-brake net and drawdowns not deeper than 12.01% / 33.46%",
    }

    chosen = report["chosen"]
    assert chosen["construction"] == "slots4_vol044"
    assert chosen["stage"] == "combo"
    assert chosen["brake"] == "brake_20_100_125"
    assert chosen["params"] == {
        "max_concurrent": 4,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 1.0,
        "vol_target": 0.44,
        "max_correlation": 0.9,
    }
    chosen_summary = chosen["summary"]
    assert chosen_summary["trades"] == 447
    assert chosen_summary["pnl_net"] == pytest.approx(54589.38, abs=0.01)
    assert chosen_summary["profit_factor"] == pytest.approx(2.139, abs=0.001)
    assert chosen_summary["win_rate"] == pytest.approx(0.2796, abs=0.0001)
    assert chosen_summary["max_drawdown_peak_pct"] == pytest.approx(11.94, abs=0.01)
    assert chosen_summary["marked_max_drawdown_peak_pct"] == pytest.approx(28.40, abs=0.01)
    assert chosen_summary["losing_years"] == []
    assert chosen_summary["years"]["2024"] == pytest.approx(20178.87, abs=0.01)
    assert chosen_summary["years"]["2025"] == pytest.approx(2212.64, abs=0.01)
    assert chosen_summary["years"]["2026"] == pytest.approx(32197.87, abs=0.01)
    assert chosen_summary["avg_year"] == pytest.approx(18196.46, abs=0.01)
    assert chosen_summary["skipped"]["drawdown"] == 0
    assert report["capital_for_24k"] == pytest.approx(32973.0, abs=1.0)

    assert report["decision"]["construction"] == "slots4_vol044"
    assert report["decision"]["brake"] == "brake_20_100_125"
    assert report["decision"]["stage"] == "combo"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["ship"] is True

    engine = report["engine"]
    old = engine["old_brake_check"]
    assert old["accepted"] is True
    assert old["engine"]["pnl_net"] == pytest.approx(50139.13, abs=0.01)
    assert old["diff_pct"] == pytest.approx(0.0, abs=0.01)
    assert engine["2026_full"]["match"]["accepted"] is True
    assert engine["2026_full"]["engine"]["pnl_net"] == pytest.approx(57879.90, abs=0.01)
    assert engine["2026_full"]["replay"]["pnl_net"] == pytest.approx(56570.64, abs=0.01)
    assert engine["2026_full"]["match"]["net_diff_pct"] == pytest.approx(2.31, abs=0.01)
    assert engine["2026_full"]["engine"]["years"]["2025"] == pytest.approx(4116.99, abs=0.01)
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["walk"]["match"]["accepted"] is True

    assert report["monte_carlo"]["chosen"]["runs"] == 2000
    assert report["monte_carlo"]["chosen"]["chance_ruin"] == 0.0
    assert report["monte_carlo"]["chosen"]["chance_losing_year"] == pytest.approx(0.048, abs=0.001)
    assert report["list_2027"] == ["BTC", "ETH", "FIL"]
    assert report["walk_forward_file"] == "data/okx/walk_forward.json"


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
    assert profile.alerts.daily_summary is True
    assert profile.alerts.weekly_summary is True
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.live.live_enabled is False
    assert profile.live.broker == "none"

    validation = json.loads((ROOT / "config" / "okx-validation.json").read_text(encoding="utf-8"))
    assert validation["portfolio"] == profile.portfolio.model_dump()


# --- replay brake ---------------------------------------------------------


def _trade(key: str, opened: datetime, r: float) -> ReplayTrade:
    return ReplayTrade(
        symbol="BTC",
        side="long",
        opened_ts=opened,
        closed_ts=opened + timedelta(hours=4),
        r=r,
        entry=100.0,
        stop=101.0,
        initial_stop=101.0,
        budget=250.0,
        risk_total=250.0,
        notional=250.0,
    )


def test_replay_brake_cuts_size_and_halts_new_trades() -> None:
    start = datetime(2024, 1, 1, tzinfo=timezone.utc)
    trades = [
        _trade("loss", start, -1.0),
        _trade("win", start + timedelta(days=1), 1.0),
    ]
    selection = {"2024-01": {"BTC"}}
    off = summary(replay(trades, selection=selection, initial_capital=25_000.0))
    assert off["trades"] == 2
    assert off["pnl_net"] == pytest.approx(-2.5, abs=0.01)
    assert off["skipped"]["drawdown"] == 0

    halt = replay(
        trades,
        selection=selection,
        initial_capital=25_000.0,
        drawdown_limit_pct=0.5,
        drawdown_floor=0.5,
        drawdown_halt_multiple=1.25,
    )
    halt_summary = summary(halt)
    assert halt_summary["trades"] == 1
    assert halt_summary["pnl_net"] == pytest.approx(-250.0, abs=0.01)
    assert halt_summary["skipped"]["drawdown"] == 1
    assert halt["drawdown_limit_pct"] == 0.5
    assert halt["drawdown_floor"] == 0.5
    assert halt["drawdown_halt_multiple"] == 1.25

    soft = replay(
        trades,
        selection=selection,
        initial_capital=25_000.0,
        drawdown_limit_pct=1.0,
        drawdown_floor=0.5,
        drawdown_halt_multiple=1.5,
    )
    soft_summary = summary(soft)
    assert soft_summary["trades"] == 2
    assert soft_summary["skipped"]["drawdown"] == 0
    assert soft_summary["pnl_net"] == pytest.approx(-126.25, abs=0.01)


# --- goal card ------------------------------------------------------------


def test_goal_constants_match_the_report_and_the_frontend() -> None:
    report = json.loads(REPORT_291.read_text(encoding="utf-8"))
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


# --- weekly summary alert -------------------------------------------------


def _insert_week_trades(store: Store, symbol: str) -> None:
    start = datetime(2026, 1, 12, 0, 0, tzinfo=timezone.utc)
    for index, pnl in enumerate((10.0, -4.5)):
        store.insert_trade(
            TradeRecord(
                symbol=symbol,
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=100.0 + pnl,
                opened_ts=start + timedelta(hours=10 + index * 24),
                closed_ts=start + timedelta(hours=11 + index * 24),
                pnl_gross=pnl,
                pnl_net=pnl,
                signal_key=f"week-{index}",
            )
        )


def test_weekly_summary_is_sent_once_per_week(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "weekly.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    start = datetime(2026, 1, 18, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 1, 18, 23, 59, tzinfo=timezone.utc)
    previous = SessionInfo(
        id="2026-01-18:CRYPTO24",
        open_ts=start,
        close_ts=end,
        phase="closed",
    )
    current = SessionInfo(
        id="2026-01-19:CRYPTO24",
        is_open=True,
        open_ts=datetime(2026, 1, 19, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 20, 0, 0, tzinfo=timezone.utc),
        phase="open",
    )
    _insert_week_trades(store, engine.settings.instruments.primary)
    engine.state.session = previous
    engine.state.equity = 25_005.5
    try:
        engine._on_new_session(current)
        _drain(notifier)

        assert [item["category"] for item in capture.sent] == ["daily", "weekly"]
        payload = capture.sent[1]
        assert "Weekly summary 2026-W03" in payload["message"]
        assert "2 closed (1 won, 1 lost)" in payload["message"]
        assert "P&L +5.50" in payload["message"]
        assert "best +10.00, worst -4.50" in payload["message"]
        assert "year so far +5.50" in payload["message"]
        assert "equity 25005.50" in payload["message"]
        assert payload["meta"]["week"] == "2026-W03"
        assert payload["meta"]["trades"] == 2
        assert payload["meta"]["wins"] == 1
        assert payload["meta"]["losses"] == 1
        assert payload["meta"]["year_pnl"] == pytest.approx(5.5, abs=0.01)
        assert store.kv_get("weekly_summary:2026-W03") is True

        # The same week never repeats the report.
        engine._send_weekly_summary(
            datetime(2026, 1, 12, tzinfo=timezone.utc),
            datetime(2026, 1, 19, tzinfo=timezone.utc),
        )
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily", "weekly"]

        # A session inside the same week does not send a weekly report.
        same_week = SessionInfo(
            id="2026-01-20:CRYPTO24",
            is_open=True,
            open_ts=datetime(2026, 1, 20, 0, 0, tzinfo=timezone.utc),
            close_ts=datetime(2026, 1, 21, 0, 0, tzinfo=timezone.utc),
            phase="open",
        )
        engine.state.session = SessionInfo(
            id="2026-01-19:CRYPTO24",
            open_ts=datetime(2026, 1, 19, 0, 0, tzinfo=timezone.utc),
            close_ts=datetime(2026, 1, 19, 23, 59, tzinfo=timezone.utc),
            phase="closed",
        )
        engine._on_new_session(same_week)
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily", "weekly", "daily"]
    finally:
        notifier.close()
        store.close()


def test_weekly_summary_catches_up_after_a_stopped_weekend(
    tmp_path: Path, monkeypatch
) -> None:
    now = datetime(2026, 1, 19, 15, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("server.engine.now_utc", lambda: now)
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "weekly-boot.db")
    previous = SessionInfo(
        id="2026-01-18:CRYPTO24",
        open_ts=datetime(2026, 1, 18, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 18, 23, 59, tzinfo=timezone.utc),
        phase="closed",
    )
    store.kv_set("last_session", previous.model_dump(mode="json"))
    _insert_week_trades(store, Settings().instruments.primary)
    equity.apply(store.path, Settings().risk.initial_capital, backup_dir=tmp_path / "copies")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    try:
        engine.start()
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily", "weekly"]
        assert "Weekly summary 2026-W03" in capture.sent[1]["message"]
        assert store.kv_get("weekly_summary:2026-W03") is True

        restarted = TradingEngine(
            Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
        )
        restarted._catch_up_weekly_summary()
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily", "weekly"]
    finally:
        notifier.close()
        store.close()


def test_weekly_summary_can_be_turned_off(tmp_path: Path) -> None:
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "weekly-off.db")
    settings = Settings()
    settings.alerts.weekly_summary = False
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    engine.state.session = SessionInfo(
        id="2026-01-18:CRYPTO24",
        open_ts=datetime(2026, 1, 18, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 18, 23, 59, tzinfo=timezone.utc),
        phase="closed",
    )
    current = SessionInfo(
        id="2026-01-19:CRYPTO24",
        is_open=True,
        open_ts=datetime(2026, 1, 19, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 20, 0, 0, tzinfo=timezone.utc),
        phase="open",
    )
    try:
        engine._on_new_session(current)
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["daily"]
        assert engine._send_weekly_summary(
            datetime(2026, 1, 12, tzinfo=timezone.utc),
            datetime(2026, 1, 19, tzinfo=timezone.utc),
        ) is True
        assert store.kv_get("weekly_summary:2026-W03") is None
    finally:
        notifier.close()
        store.close()
