"""Equal-risk portfolio replay: sizing, caps, selection, costs and drawdown."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from server.portfolio import (
    ReplayTrade,
    realized_vol_series,
    replay,
    summary,
    vol_lookup,
)

T0 = datetime(2024, 1, 1, tzinfo=timezone.utc)


def _trade(
    symbol: str = "BTC",
    side: str = "long",
    start: int = 0,
    end: int = 10,
    r: float = 1.0,
    **kwargs,
) -> ReplayTrade:
    return ReplayTrade(
        symbol=symbol,
        side=side,
        opened_ts=T0 + timedelta(hours=4 * start),
        closed_ts=T0 + timedelta(hours=4 * end),
        r=r,
        entry=100.0,
        stop=95.0,
        **kwargs,
    )


def test_replay_compounds_on_the_shared_equity() -> None:
    result = replay([_trade(r=1.0, start=0, end=10), _trade(r=-1.0, start=20, end=30)], risk_pct=1.0)
    assert result["trades"] == 2
    assert result["annual"]["total"]["pnl_net"] == pytest.approx(-2.5)
    assert result["equity_curve"] == pytest.approx([25000.0, 25250.0, 24997.5])


def test_max_concurrent_skips_the_extra_trade() -> None:
    trades = [_trade(r=1.0, start=0, end=10), _trade(r=1.0, start=4, end=14)]
    result = replay(trades, max_concurrent=1)
    assert result["trades"] == 1
    assert result["skipped"]["concurrent"] == 1
    assert result["peak_open"] == 1


def test_max_open_risk_skips_when_the_budget_is_full() -> None:
    trades = [_trade(r=1.0, start=0, end=10), _trade(r=1.0, start=4, end=14)]
    result = replay(trades, risk_pct=1.0, max_open_risk_pct=1.5)
    assert result["trades"] == 1
    assert result["skipped"]["open_risk"] == 1


def test_short_weight_scales_the_short_budget() -> None:
    result = replay([_trade(side="short", r=1.0)], risk_pct=1.0, short_weight=0.7)
    assert result["rows"][0]["budget"] == pytest.approx(175.0)
    assert result["rows"][0]["pnl"] == pytest.approx(175.0)


def test_vol_target_scales_the_budget() -> None:
    calm = replay([_trade(r=1.0)], vol_target=0.20, vol_at=lambda symbol, when: 0.40)
    loud = replay([_trade(r=1.0)], vol_target=0.20, vol_at=lambda symbol, when: 0.05)
    assert calm["rows"][0]["budget"] == pytest.approx(125.0)
    assert loud["rows"][0]["budget"] == pytest.approx(500.0)


def test_selection_skips_months_not_selected() -> None:
    trades = [_trade(r=1.0, start=0, end=10), _trade(r=1.0, start=200, end=210)]
    selection = {"2024-01": {"ETH"}, "2024-02": {"BTC"}}
    result = replay(trades, selection=selection)
    assert result["trades"] == 1
    assert result["skipped"]["selection"] == 1


def test_extra_cost_subtracts_from_r() -> None:
    trade = _trade(r=1.0, notional=10000.0, budget=250.0)
    result = replay([trade], extra_cost_bps=5.0)
    # 2 * 5 bps * 10,000 / 250 = 0.04 R.
    assert result["rows"][0]["r"] == pytest.approx(0.96)
    assert result["rows"][0]["pnl"] == pytest.approx(240.0)


def test_realized_vol_series_and_lookup() -> None:
    bars = []
    price = 100.0
    for index in range(40):
        price *= 1.01 if index % 2 == 0 else 0.99
        bars.append((T0 + timedelta(hours=4 * index), price))
    series = realized_vol_series(bars, days=2, per_day=6)
    assert series
    lookup = vol_lookup({"BTC": series})
    assert lookup("BTC", T0) is None
    assert lookup("BTC", series[-1][0] + timedelta(hours=1)) == pytest.approx(series[-1][1])
    assert lookup("ETH", T0) is None


def test_summary_capital_for_24k() -> None:
    result = replay([_trade(r=1.0, start=0, end=10), _trade(r=1.0, start=20, end=30)], risk_pct=1.0)
    item = summary(result)
    assert item["pnl_net"] == pytest.approx(502.5)
    assert item["capital_for_24k"] == pytest.approx(24000.0 / item["avg_year"] * 25000.0)


def test_peak_drawdown_is_measured_from_the_peak() -> None:
    # 25,000 -> 30,000 -> 24,000: the fall is 20% of the 30,000 peak.
    trades = [
        _trade(r=20.0, start=0, end=10),
        _trade(r=-20.0, start=20, end=30),
    ]
    result = replay(trades, risk_pct=1.0)
    assert result["max_drawdown_peak_pct"] == pytest.approx(20.0)
    # The same fall is 24% of the 25,000 start.
    assert result["annual"]["total"]["max_drawdown_pct"] == pytest.approx(24.0)
