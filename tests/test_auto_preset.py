from __future__ import annotations

from server.auto_preset import choose_auto_preset, dispersion, preset_patch


def summary(**overrides):
    base = {
        "trades": 25,
        "win_rate": 0.5,
        "expectancy_r": 0.1,
        "max_drawdown": 500.0,
        "max_loss_streak": 1,
    }
    base.update(overrides)
    return base


def test_no_history_takes_the_small_size():
    preset = choose_auto_preset(summary(trades=0, win_rate=0.0), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 0.5
    assert preset["max_daily_loss_pct"] == 2.0
    assert preset["max_trades_per_day"] == 2
    assert "no history" in preset["reasons"][0]


def test_a_tiny_sample_keeps_the_base_preset():
    # One loss is a 0% win rate, not a bad system: the size must not be cut.
    preset = choose_auto_preset(summary(trades=1, win_rate=0.0), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 1.0
    assert preset["max_trades_per_day"] == 3
    assert preset["no_trade_after_consecutive_losses"] == 0
    assert "sample too small" in preset["reasons"][0]


def test_normal_band_keeps_the_base_preset():
    preset = choose_auto_preset(summary(), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 1.0
    assert preset["max_daily_loss_pct"] == 3.0
    assert preset["max_trades_per_day"] == 3
    assert preset["no_trade_after_consecutive_losses"] == 0


def test_low_win_rate_halves_the_size_and_adds_a_cooldown():
    preset = choose_auto_preset(summary(win_rate=0.3), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 0.5
    assert preset["max_trades_per_day"] == 2
    assert preset["no_trade_after_consecutive_losses"] == 2
    assert preset["cooldown_minutes"] == 60
    assert preset["max_daily_loss_r"] == 2.0


def test_good_win_rate_with_edge_steps_up():
    preset = choose_auto_preset(summary(win_rate=0.6, expectancy_r=0.2), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 1.25
    assert preset["max_trades_per_day"] == 4
    assert preset["max_daily_loss_pct"] == 3.5


def test_deep_drawdown_forces_quarter_size_and_one_trade():
    preset = choose_auto_preset(summary(max_drawdown=7000.0), initial_capital=25000.0)
    assert preset["risk_per_trade_pct"] == 0.25
    assert preset["max_trades_per_day"] == 1
    assert preset["max_daily_loss_pct"] <= 1.5


def test_loss_streak_adds_the_guard():
    preset = choose_auto_preset(summary(max_loss_streak=4), initial_capital=25000.0)
    assert preset["no_trade_after_consecutive_losses"] == 2
    assert preset["cooldown_minutes"] == 45
    assert preset["max_daily_loss_r"] == 2.0


def test_normal_band_leaves_the_r_guard_off():
    preset = choose_auto_preset(summary(), initial_capital=25000.0)
    assert preset["max_daily_loss_r"] == 0.0


def test_high_dispersion_cuts_the_size():
    low = choose_auto_preset(summary(), initial_capital=25000.0, r_values=[1, 1, 1, 1, 1])
    high = choose_auto_preset(summary(), initial_capital=25000.0, r_values=[-3, 3, -3, 3, 3])
    assert high["risk_per_trade_pct"] < low["risk_per_trade_pct"]
    assert any("dispersion" in reason for reason in high["reasons"])


def test_dispersion_needs_five_values():
    assert dispersion([1, 2, 3, 4]) is None
    assert dispersion([1, 2, 3, 4, 5]) is not None


def test_patch_only_touches_risk_fields():
    preset = choose_auto_preset(summary(), initial_capital=25000.0)
    patch = preset_patch(preset)
    assert set(patch) == {"risk"}
    assert set(patch["risk"]) == {
        "risk_per_trade_pct",
        "max_daily_loss_pct",
        "max_daily_loss_r",
        "max_trades_per_day",
        "no_trade_after_consecutive_losses",
        "cooldown_minutes",
        "max_concurrent_positions",
    }


def test_preview_and_apply_endpoints(client):
    preview = client.get("/api/risk/auto")
    assert preview.status_code == 200
    body = preview.json()
    assert body["risk_per_trade_pct"] == 0.5
    before = client.get("/api/config").json()["risk"]["risk_per_trade_pct"]
    applied = client.post("/api/risk/auto")
    assert applied.status_code == 200
    payload = applied.json()
    assert payload["config"]["risk"]["risk_per_trade_pct"] == body["risk_per_trade_pct"]
    assert payload["config"]["risk"]["max_trades_per_day"] == body["max_trades_per_day"]
    assert payload["preset"]["reasons"]
    assert client.get("/api/config").json()["risk"]["risk_per_trade_pct"] == body["risk_per_trade_pct"]
    # Put the configured value back so another test does not see this patch.
    client.put("/api/config", json={"patch": {"risk": {"risk_per_trade_pct": before}}})
