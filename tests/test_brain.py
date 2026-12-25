"""The brain panel: one sentence, panic mode, daily summary and the live preset."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from server.brain import daily_summary, decide, live_preset, panic_state, time_bucket
from server.auto_preset import dispersion


def snap(**overrides):
    """A snapshot with the real shape `SnapshotBuilder.build()` returns."""
    base = {
        "status": "running",
        "mode": "paper",
        "risk": {
            "equity": 25000.0,
            "daily_trades": 0,
            "daily_pnl": 0.0,
            "open_risk": 0.0,
            "limits": {
                "risk_per_trade_pct": 1.0,
                "max_trades_per_day": 3.0,
                "no_trade_after_consecutive_losses": 0.0,
                "initial_capital": 25000.0,
                "max_daily_loss_pct": 3.0,
            },
        },
        "day_stats": {
            "trades": 0,
            "wins": 0,
            "losses": 0,
            "pnl": 0.0,
            "consecutive_losses": 0,
        },
        "stats": {
            "closed": {
                "trades": 20,
                "win_rate": 0.5,
                "expectancy_r": 0.1,
                "max_loss_streak": 1,
            },
            "equity": [{"ts": "2026-01-01T00:00:00+00:00", "equity": 25000.0}],
        },
        "data": {"quality": "ok", "staleness_ms": 0},
        "position": None,
    }
    risk_override = dict(overrides.pop("risk", {}))
    limits_override = risk_override.pop("limits", {})
    base["risk"].update(risk_override)
    base["risk"]["limits"].update(limits_override)
    base["day_stats"].update(overrides.pop("day_stats", {}))
    stats_override = dict(overrides.pop("stats", {}))
    closed_override = stats_override.pop("closed", {})
    base["stats"].update(stats_override)
    base["stats"]["closed"].update(closed_override)
    base.update(overrides)
    return base


def test_running_bot_says_who_and_how_much():
    d = decide(snap())
    assert d["action"] == "trade" and d["tone"] == "ok"
    assert d["sentence"].startswith("Scanning paper:")
    assert "win rate 50%" in d["sentence"] and "1%" in d["sentence"]


def test_stopped_bot_says_it_is_off():
    d = decide(snap(status="stopped"))
    assert d["action"] == "off" and "off" in d["sentence"]


def test_panic_fires_on_daily_loss_streak_or_stale_data():
    assert panic_state(snap(risk={"daily_pnl": -600}))["on"] is True
    assert panic_state(snap(day_stats={"consecutive_losses": 4}))["on"] is True
    assert panic_state(snap(data={"quality": "stale"}))["on"] is True
    assert panic_state(snap(risk={"equity": 21500.0}))["on"] is True
    assert panic_state(snap(data={"staleness_ms": 20 * 60 * 1000}))["on"] is True
    assert panic_state(snap())["on"] is False
    d = decide(snap(day_stats={"consecutive_losses": 4}))
    assert d["panic"] is True and d["action"] == "brake" and d["tone"] == "bad"
    assert "Panic mode" in d["sentence"]


def test_panic_stale_uses_the_real_bar_age_and_the_strategy_timeframe():
    from server.timeutil import now_utc

    now = now_utc()
    fresh_4h = snap(
        data={
            "quality": "ok",
            "provider": "public",
            "staleness_ms": 4 * 3600 * 1000,
            "last_bar_ts": (now - timedelta(hours=2, minutes=19)).isoformat(),
        },
        strategy={"timeframe": "4h"},
    )
    assert panic_state(fresh_4h)["on"] is False

    stale_4h = snap(
        data={
            "quality": "ok",
            "provider": "public",
            "staleness_ms": 4 * 3600 * 1000,
            "last_bar_ts": (now - timedelta(hours=5, minutes=20)).isoformat(),
        },
        strategy={"timeframe": "4h"},
    )
    state = panic_state(stale_4h)
    assert state["on"] is True
    assert any("last candle 5 h 20 min ago" in reason for reason in state["reasons"])

    stale_1m = snap(
        data={
            "quality": "ok",
            "provider": "public",
            "last_bar_ts": (now - timedelta(minutes=20)).isoformat(),
        },
        strategy={"timeframe": "1m"},
    )
    assert panic_state(stale_1m)["on"] is True
    assert any("last candle 20 min ago" in reason for reason in panic_state(stale_1m)["reasons"])


def test_manual_panic_wins_over_a_healthy_snapshot():
    d = decide(snap(), manual_panic=True)
    assert d["panic"] is True and "panic mode on" in d["reasons"]


def test_brake_and_cap_and_position_branches():
    d = decide(
        snap(
            day_stats={"consecutive_losses": 2},
            risk={"limits": {"no_trade_after_consecutive_losses": 2.0}},
        )
    )
    assert d["action"] == "brake" and "2 losses" in d["sentence"]
    d = decide(snap(risk={"daily_trades": 3}))
    assert "3 of 3" in d["sentence"]
    d = decide(snap(risk={"open_risk": 250.0}))
    assert d["action"] == "trade" and "In a trade" in d["sentence"]
    d = decide(snap(status="paused"))
    assert d["action"] == "wait" and "Paused" in d["sentence"]


def test_brain_reads_the_real_snapshot_builder_shape(settings, store):
    from server.engine import TradingEngine
    from server.snapshot import SnapshotBuilder
    from server.strategy.null_strategy import NullStrategy

    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy())
    engine.state.status = "running"
    engine.state.equity = 25000.0
    engine.state.day_stats.consecutive_losses = 4
    engine.state.day_stats.pnl = -600.0
    built = SnapshotBuilder(settings).build(engine.state, None, stats=engine.stats())["data"]
    assert "limits" in built["risk"] and "risk_per_trade_pct" not in built["risk"]
    assert "consecutive_losses" in built["day_stats"]
    assert "staleness_ms" in built["data"]

    panic = panic_state(built)
    assert panic["on"] is True
    assert panic["loss_streak"] == 4
    assert any("daily loss" in reason for reason in panic["reasons"])
    decision = decide(built, engine.stats())
    assert decision["panic"] is True and decision["action"] == "brake"
    assert "1%" in decide(snap())["sentence"]


def test_daily_summary_counts_today_only():
    now = datetime(2026, 12, 17, 15, 0, tzinfo=timezone.utc)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = [
        SimpleNamespace(closed_ts=now - timedelta(hours=1), pnl_net=120.0),
        SimpleNamespace(closed_ts=now - timedelta(hours=2), pnl_net=-40.0),
        SimpleNamespace(closed_ts=start - timedelta(hours=1), pnl_net=500.0),
    ]
    out = daily_summary(rows, start, now=now)
    assert out["trades"] == 2 and out["wins"] == 1 and out["losses"] == 1
    assert out["pnl"] == 80.0 and out["day"] == "2026-12-17"
    assert out["sentence"] == "2 trades today: 1 won, 1 lost, up 80."
    empty = daily_summary([], start, now=now)
    assert empty["trades"] == 0 and empty["sentence"] == "No trades closed yet today."


def test_time_buckets_and_close_hour_trim():
    assert time_bucket(datetime(2026, 12, 27, 13, 45, tzinfo=timezone.utc), "UTC") == "open"
    assert time_bucket(datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc), "UTC") == "midday"
    assert time_bucket(datetime(2026, 12, 27, 20, 30, tzinfo=timezone.utc), "UTC") == "close"
    summary = {"trades": 30, "win_rate": 0.6, "expectancy_r": 0.2, "max_drawdown": 300.0, "max_loss_streak": 1, "profit_factor": 1.7}
    r_values = [0.5, 1.0, -0.3, 0.8, 0.2, 0.9]
    midday = live_preset(summary, 25000.0, r_values, now=datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc), timezone_name="UTC")
    close = live_preset(summary, 25000.0, r_values, now=datetime(2026, 12, 27, 20, 30, tzinfo=timezone.utc), timezone_name="UTC")
    assert midday["risk_per_trade_pct"] == 1.5, "steady edge steps one small step up"
    assert close["risk_per_trade_pct"] == 0.62, "close hour halves the stepped-up size (1.25 / 2)"
    assert any("close hour" in reason for reason in close["reasons"])


def test_volatility_above_2_5_forces_the_minimum_size():
    summary = {"trades": 30, "win_rate": 0.6, "expectancy_r": 0.2, "max_drawdown": 300.0, "max_loss_streak": 1, "profit_factor": 1.7}
    wild = [4.0, -3.0, 3.5, -4.5, 2.0, -2.5]
    assert (dispersion(wild) or 0) > 2.5
    preset = live_preset(summary, 25000.0, wild, now=datetime(2026, 12, 17, 16, 0, tzinfo=timezone.utc), timezone_name="UTC")
    assert preset["risk_per_trade_pct"] == 0.25
    assert any("minimum size" in reason for reason in preset["reasons"])


def test_changed_map_reports_real_differences():
    preset = live_preset(
        {"trades": 25, "win_rate": 0.5, "expectancy_r": 0.1, "max_drawdown": 500.0, "max_loss_streak": 1},
        25000.0,
        [],
        now=datetime(2026, 12, 27, 16, 0, tzinfo=timezone.utc),
        timezone_name="UTC",
        current={"risk_per_trade_pct": 1.0, "max_trades_per_day": 3, "max_daily_loss_pct": 3.0},
    )
    assert preset["changed"] == {}


def test_brain_shows_the_confirmation_filter_decision():
    from server.brain import confirmation_phase, decide

    snap = {
        "status": "running",
        "mode": "paper",
        "risk": {"risk_per_trade_pct": 0.5, "daily_trades": 0, "max_trades_per_day": 6},
        "data": {"quality": "ok"},
        "stats": {},
        "strategy": {"phases": [{"key": "confirm", "label": "Confirmation", "detail": "ADX 18 below 25"}]},
    }
    assert confirmation_phase(snap) == ("Confirmation", "ADX 18 below 25")
    decision = decide(snap, {})
    assert "waiting for confirmation (ADX 18 below 25)" in decision["sentence"]
    assert "confirm: ADX 18 below 25" in decision["reasons"]
    snap["strategy"]["phases"][0]["detail"] = "passed"
    decision = decide(snap, {})
    assert "confirm: passed" in decision["reasons"]
    assert "waiting for confirmation" not in decision["sentence"]
    assert confirmation_phase({"strategy": {"phases": [{"key": "trigger"}]}}) == (None, None)
