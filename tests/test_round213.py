"""0.2.13: Brain charts (equity, drawdown, risk) and the effect of every Auto change."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from server.auto_mode import change_entry, effect_text
from server.brain_series import brain_series


def test_effect_text_names_what_each_change_means():
    assert effect_text({"risk_per_trade_pct": [1.0, 0.5]}) == "each trade risks 0.5% instead of 1.0%"
    assert effect_text({"max_trades_per_day": [3, 2], "cooldown_minutes": [0, 60]}) == (
        "up to 2 trades a day instead of 3 · 60 min cooldown after a loss instead of 0"
    )
    assert effect_text({}) == "no change"
    assert effect_text(None) == "no change"


def test_change_entry_carries_the_effect_line():
    before = {"risk_per_trade_pct": 1.0, "max_trades_per_day": 3}
    after = {"risk_per_trade_pct": 0.5, "max_trades_per_day": 3}
    entry = change_entry(before, after, {"reasons": ["low win rate"]}, {"trades": 10})
    assert entry["effect"] == "each trade risks 0.5% instead of 1.0%"


def test_series_use_only_real_rows_and_track_the_peak():
    curve = [
        {"ts": "2026-12-18T10:00:00+00:00", "equity": 10000},
        {"ts": "2026-12-18T11:00:00+00:00", "equity": 10500},
        {"ts": "not-a-date", "equity": 99999},
        {"ts": "2026-12-18T12:00:00+00:00", "equity": "nan"},
        {"ts": "2026-12-18T13:00:00+00:00", "equity": 10290},
    ]
    marks = [
        {"ts": "2026-12-18T12:30:00+00:00", "equity": 10400},
        {"ts": "2026-12-18T13:30:00+00:00", "equity": 10290},
    ]
    changes = [
        {"ts": "2026-12-18T13:05:00+00:00", "after": {"risk_per_trade_pct": 0.75}},
        {"ts": "2026-12-18T13:10:00+00:00", "after": {"risk_per_trade_pct": 0.5}},
    ]
    series = brain_series(curve, marks, changes, {"risk_per_trade_pct": 0.5, "ts": "2026-12-18T14:00:00+00:00"}, initial=10000, limit=10)
    # A live mark older than the last closed point is not added twice.
    assert series["points"] == 4
    assert [row[1] for row in series["equity"]] == [10000, 10500, 10290, 10290]
    # 10500 peak: 10290 is 2% under it.
    assert series["drawdown"][1] == ["2026-12-18T11:00:00+00:00", 0.0]
    assert series["drawdown"][-1][1] == 2.0
    assert series["equity_now"] == 10290
    assert series["drawdown_now_pct"] == 2.0
    assert series["peak"] == 10500
    assert series["risk"] == [
        ["2026-12-18T13:05:00+00:00", 0.75],
        ["2026-12-18T13:10:00+00:00", 0.5],
        ["2026-12-18T14:00:00+00:00", 0.5],
    ]


def test_series_are_empty_on_an_empty_book_and_never_invent_numbers():
    series = brain_series([], [], [], {"risk_per_trade_pct": 1.0, "ts": "t"}, initial=10000, limit=0)
    assert series["equity"] == []
    assert series["drawdown"] == []
    assert series["equity_now"] is None
    assert series["drawdown_now_pct"] == 0.0
    assert series["peak"] == 10000
    assert series["risk"] == [["t", 1.0]]


def test_brain_api_exposes_curves(client: TestClient):
    body = client.get("/api/brain").json()
    assert "curves" in body
    curves = body["curves"]
    for key in ("equity", "drawdown", "risk", "equity_now", "drawdown_now_pct", "peak", "points"):
        assert key in curves
    assert isinstance(curves["equity"], list)
    assert isinstance(curves["drawdown"], list)
    assert curves["risk"][-1][1] == body["risk_now"]["risk_per_trade_pct"]
    _ = datetime.now(timezone.utc)
