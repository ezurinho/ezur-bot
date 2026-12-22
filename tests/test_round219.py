"""Round 0.2.19: forward record counts the real paper book everywhere.

The Brain (`/api/brain`) unwrapped `engine.stats()["closed"]` before building
the auto preset, but `/api/risk/auto` (preview and apply) and the dashboard's
risk panel handed the whole aggregate `{"closed": {...}, ...}` straight to the
preset code. Those flat keys (`trades`, `profit_factor`, ...) live one level
down, so the preview read `trades = 0` and said "no closed trades on this book
yet" even when the paper book had closed trades. One rule now: unwrap once.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from server.brain import closed_summary, forward_vs_base, live_preset
from server.config import load_settings
from server.dashboard_panels import risk_drawdown
from server.models import TradeRecord

BASE = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _paper_trade(i: int, win: bool) -> TradeRecord:
    return TradeRecord(
        symbol="BTC-USDT",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=110.0 if win else 95.0,
        stop_price=97.0,
        target_price=118.0,
        opened_ts=BASE + timedelta(hours=4 * i),
        closed_ts=BASE + timedelta(hours=4 * i + 2),
        pnl_gross=10.0 if win else -5.0,
        fees=0.1,
        funding=0.0,
        pnl_net=9.9 if win else -5.1,
        r_multiple=1.9 if win else -1.0,
        exit_reason="target" if win else "stop",
        mode="paper",
    )


def _seed(client: TestClient, n: int = 45) -> int:
    store = client.app.state.store
    for i in range(n):
        store.insert_trade(_paper_trade(i, i % 3 != 0))
    engine = client.app.state.engine
    engine.invalidate_stats()
    return len(store.all_trades(mode=engine.mode))


def test_closed_summary_unwraps_the_aggregate():
    aggregate = {"closed": {"trades": 41, "profit_factor": 1.5}, "open": {}}
    flat = {"trades": 41, "profit_factor": 1.5}
    assert closed_summary(aggregate)["trades"] == 41
    assert closed_summary(flat)["trades"] == 41
    assert closed_summary(None) == {}
    assert closed_summary({}) == {}


def test_forward_and_preset_accept_the_aggregate_summary():
    aggregate = {
        "closed": {
            "trades": 45,
            "win_rate": 0.667,
            "expectancy_r": 0.93,
            "profit_factor": 3.88,
            "max_drawdown": 0.0,
            "max_loss_streak": 1,
        }
    }
    forward = forward_vs_base(aggregate, [1.9, -1.0, 1.9])
    assert forward["trades"] == 45
    assert forward["clears"] is True
    assert "45 closed" in forward["text"]
    preset = live_preset(aggregate, 25_000.0, [1.9, -1.0, 1.9])
    assert preset["basis"]["trades"] == 45
    assert preset["forward"]["trades"] == 45
    assert "no history yet" not in " ".join(preset["reasons"])


def test_brain_endpoint_counts_real_closed_trades(client: TestClient):
    assert _seed(client) == 45
    preset = client.get("/api/brain").json()["preset"]
    assert preset["forward"]["trades"] == 45
    assert preset["basis"]["trades"] == 45
    assert "45 closed" in preset["forward"]["text"]
    assert "no closed trades" not in preset["forward"]["text"]
    assert preset["forward"]["clears"] is True


def test_risk_auto_preview_and_apply_read_the_closed_book(client: TestClient):
    assert _seed(client) == 45
    preview = client.get("/api/risk/auto")
    assert preview.status_code == 200
    body = preview.json()
    assert body["basis"]["trades"] == 45
    assert body["forward"]["trades"] == 45
    assert "45 closed" in body["forward"]["text"]
    assert "no history yet" not in " ".join(body["reasons"])
    assert "sample too small" not in " ".join(body["reasons"])

    applied = client.post("/api/risk/auto")
    assert applied.status_code == 200
    payload = applied.json()
    # Apply uses `choose_auto_preset` (1.25 % for this book); the preview adds
    # the live time-of-day trim on top, so only the non-empty-book value matters.
    assert payload["preset"]["risk_per_trade_pct"] == 1.25
    assert "no history yet" not in " ".join(payload["preset"]["reasons"])
    assert payload["config"]["risk"]["risk_per_trade_pct"] == 1.25


def test_shipped_trend_preset_uses_the_adx_regime_filter():
    settings = load_settings("config/okx-4h-trend.json")
    params = settings.strategy.params
    assert params["adx_period"] == 14 and params["adx_min"] == 25.0
    assert settings.risk.breakeven_at_r == 1.0
    assert settings.risk.trail_after_r == 0.0


def test_dashboard_risk_panel_uses_the_closed_book(client: TestClient):
    assert _seed(client) == 45
    engine = client.app.state.engine
    store = client.app.state.store
    panel = risk_drawdown(engine, store)
    auto = panel["auto_preset"]
    assert auto is not None
    assert "no history yet" not in " ".join(auto["reasons"])
    assert auto["risk_per_trade_pct"] != 0.5
