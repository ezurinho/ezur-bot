"""Round 0.2.27: the steady-edge step up needs a real sample.

`live_preset()` stepped the risk up to 1.5% with only three closed trades when
the profit factor was hot (PF 25.8 on a 2-of-3 win rate), while the base rule
said "sample too small: base preset stays". The overlay now waits for
`MIN_SAMPLE` closed trades before it raises the size.
"""

from __future__ import annotations

from datetime import datetime, timezone

from server.brain import live_preset

MIDDAY = datetime(2026, 12, 21, 16, 0, tzinfo=timezone.utc)
OPEN = datetime(2026, 12, 21, 13, 0, tzinfo=timezone.utc)
CLOSE = datetime(2026, 12, 21, 20, 30, tzinfo=timezone.utc)


def _summary(trades: int, win_rate: float, profit_factor: float) -> dict:
    return {
        "trades": trades,
        "win_rate": win_rate,
        "expectancy_r": 0.3,
        "max_drawdown": 100.0,
        "max_loss_streak": 1,
        "profit_factor": profit_factor,
    }


def test_three_hot_trades_keep_the_base_risk():
    preset = live_preset(
        _summary(3, 0.667, 25.84),
        25000.0,
        [1.39, 0.29, -1.06],
        now=MIDDAY,
        timezone_name="UTC",
    )
    assert preset["risk_per_trade_pct"] == 1.0
    assert preset["bucket"] == "midday"
    assert any("sample too small" in reason for reason in preset["reasons"])
    assert not any("steady edge" in reason for reason in preset["reasons"])


def test_small_sample_at_open_hour_does_not_step_up_either():
    preset = live_preset(
        _summary(5, 0.8, 9.0),
        25000.0,
        [2.0, 2.0, 2.0, 2.0, -1.0],
        now=OPEN,
        timezone_name="UTC",
    )
    assert preset["risk_per_trade_pct"] == 1.0


def test_small_sample_keeps_the_close_hour_trim():
    preset = live_preset(
        _summary(3, 0.667, 25.84),
        25000.0,
        [1.39, 0.29, -1.06],
        now=CLOSE,
        timezone_name="UTC",
    )
    assert preset["risk_per_trade_pct"] == 0.5
    assert any("close hour" in reason for reason in preset["reasons"])


def test_a_full_sample_with_a_steady_edge_still_steps_up():
    preset = live_preset(
        _summary(30, 0.6, 1.7),
        25000.0,
        [0.5, 1.0, -0.3, 0.8, 0.2, 0.9],
        now=MIDDAY,
        timezone_name="UTC",
    )
    assert preset["risk_per_trade_pct"] == 1.5
    assert any("steady edge" in reason for reason in preset["reasons"])
