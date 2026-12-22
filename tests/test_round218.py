"""0.2.18: strategy variants stay off by default; forward vs base note in the Brain.

Covers:
* the new `channel_trend` options exist and default to the base rule;
* the bars in `okx-4h-trend.json` show the preset (break-even 1R since 0.2.68, no trailing);
* `forward_vs_base` states the real forward record against the 40-trade bar;
* `live_preset` and `GET /api/brain` carry `preset.forward`.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from server.brain import FORWARD_MIN_PF, FORWARD_MIN_TRADES, forward_vs_base, live_preset
from server.config import load_settings
from server.strategy.channel_trend import ChannelTrendParams
from server.strategy.registry import resolve_strategy


def test_new_options_default_to_the_base_rule():
    params = ChannelTrendParams()
    assert params.excluded_weekdays == []
    assert params.stop_mode == "atr"
    assert params.atr_pct_min == 0.0
    assert params.min_breakout_atr == 0.0
    strategy = resolve_strategy(
        "channel_trend",
        {"channel": 30, "rr": 4.0, "excluded_weekdays": [0], "stop_mode": "structural", "atr_pct_min": 1.0, "min_breakout_atr": 0.25},
    )
    assert strategy.params.rr == 4.0
    assert strategy.params.excluded_weekdays == [0]
    assert strategy.params.stop_mode == "structural"


def test_shipped_trend_preset_has_breakeven_1r_and_no_trailing():
    settings = load_settings("config/okx-4h-trend.json")
    assert settings.risk.breakeven_at_r == 1.0
    assert settings.risk.trail_after_r == 0.0
    params = settings.strategy.params
    assert params["rr"] == 6.0 and params["channel"] == 30 and params["stop_atr"] == 3.0
    assert "stop_mode" not in params and "excluded_weekdays" not in params
    # 0.2.19: the ADX regime filter won its pre-registered validation and is
    # now part of the shipped preset (it is the only filter turned on).
    assert params["adx_period"] == 14 and params["adx_min"] == 25.0


def test_forward_vs_base_is_honest_with_no_trades():
    forward = forward_vs_base({}, [])
    assert forward["trades"] == 0
    assert forward["min_trades"] == FORWARD_MIN_TRADES == 40
    assert forward["min_profit_factor"] == FORWARD_MIN_PF == 1.335
    assert forward["clears"] is False
    assert "no closed trades" in forward["text"] and "base preset stays" in forward["text"]


def test_forward_vs_base_needs_forty_trades_and_pf_above_the_bar():
    small = {"trades": 12, "win_rate": 0.5, "expectancy_r": 0.3, "profit_factor": 1.8, "max_drawdown": 0.0, "max_loss_streak": 0}
    f_small = forward_vs_base(small, [0.5, -0.2])
    assert f_small["clears"] is False
    assert "12/40 closed trades" in f_small["text"]

    weak = {"trades": 50, "win_rate": 0.3, "expectancy_r": 0.05, "profit_factor": 1.2, "max_drawdown": 0.0, "max_loss_streak": 2}
    f_weak = forward_vs_base(weak, [0.5, -0.2])
    assert f_weak["clears"] is False
    assert "PF 1.20 not above 1.335" in f_weak["text"]

    good = {"trades": 41, "win_rate": 0.41, "expectancy_r": 0.28, "profit_factor": 1.5, "max_drawdown": 0.0, "max_loss_streak": 2}
    f_good = forward_vs_base(good, [0.5, -0.2])
    assert f_good["clears"] is True
    assert "clears the 40-trade bar" in f_good["text"]


def test_live_preset_carries_the_forward_note():
    preset = live_preset({}, 25_000.0, [])
    assert preset["forward"]["trades"] == 0
    assert "base preset stays" in preset["forward"]["text"]


def test_brain_endpoint_serves_forward_vs_base(client: TestClient) -> None:
    preset = client.get("/api/brain").json()["preset"]
    forward = preset["forward"]
    assert forward["min_trades"] == 40
    assert forward["min_profit_factor"] == 1.335
    assert forward["costs"] == "real and double"
    assert "base preset stays" in forward["text"]
