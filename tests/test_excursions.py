"""Trade excursions: the pure rules and the API route."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.excursions import MIN_EXCURSION_SAMPLE, build_excursion_summary
from server.main import create_app
from server.market.fresh import write_market_cache
from server.models import Bar, TradeRecord

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def _bar(hour: int, high: float, low: float, close: float | None = None) -> Bar:
    stamp = T0 + timedelta(hours=hour)
    return Bar(t=stamp, o=100.0, h=high, l=low, c=close if close is not None else high, v=1.0)


def _ts(hour: int) -> str:
    return (T0 + timedelta(hours=hour)).isoformat()


def _row(**overrides):
    payload = {
        "id": 1,
        "symbol": "BTC",
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 108.0,
        "stop_price": 95.0,
        "opened_ts": _ts(0),
        "closed_ts": _ts(2),
        "pnl_gross": 80.0,
        "fees": 0.0,
        "pnl_net": 80.0,
        "r_multiple": 1.6,
        "exit_reason": "target",
    }
    payload.update(overrides)
    return payload


def test_empty_history_is_not_available_without_candles():
    summary = build_excursion_summary([], [])
    assert summary["trades"] == 0
    assert summary["covered"] == 0
    assert summary["available"] is False
    assert summary["reason"] == "no candles available"
    assert summary["ready"] is False
    assert summary["rows"] == []
    assert summary["avg_mfe_r"] is None
    assert summary["winners"]["count"] == 0
    assert "order inside one candle is unknown" in summary["note"]


def test_long_trade_mfe_mae_and_capture_are_hand_computed():
    bars = [
        _bar(0, 104.0, 98.0),
        _bar(1, 112.0, 101.0),
        _bar(2, 109.0, 106.0),
        _bar(3, 130.0, 90.0),
    ]
    summary = build_excursion_summary([_row()], bars)
    assert summary["available"] is True
    assert summary["reason"] is None
    assert summary["covered"] == 1
    assert summary["measured"] == 1
    assert summary["uncovered"] == 0
    assert summary["no_risk"] == 0
    assert summary["avg_mfe_r"] == pytest.approx(2.4)
    assert summary["avg_mae_r"] == pytest.approx(0.4)
    assert summary["avg_realized_r"] == pytest.approx(1.6)
    winners = summary["winners"]
    assert winners["count"] == 1
    assert winners["avg_mfe_r"] == pytest.approx(2.4)
    assert winners["avg_mae_r"] == pytest.approx(0.4)
    assert winners["avg_capture_pct"] == pytest.approx(66.7)
    assert winners["avg_giveback_r"] == pytest.approx(0.8)
    assert winners["pct_went_negative"] == pytest.approx(100.0)
    assert summary["left_on_table_r"] == pytest.approx(0.8)
    row = summary["rows"][0]
    assert row["covered"] is True
    assert row["mfe_r"] == pytest.approx(2.4)
    assert row["mae_r"] == pytest.approx(0.4)
    assert row["realized_r"] == pytest.approx(1.6)
    assert row["capture"] == pytest.approx(0.6667)
    assert row["giveback_r"] == pytest.approx(0.8)
    assert row["bars"] == 3


def test_short_trade_uses_low_for_favorable_and_high_for_adverse():
    bars = [_bar(0, 103.0, 91.0), _bar(1, 102.0, 95.0)]
    trade = _row(
        side="short",
        entry_price=100.0,
        exit_price=94.0,
        stop_price=105.0,
        pnl_gross=60.0,
        pnl_net=60.0,
        r_multiple=1.2,
        closed_ts=_ts(1),
        exit_reason="target",
    )
    summary = build_excursion_summary([trade], bars)
    row = summary["rows"][0]
    assert row["mfe_r"] == pytest.approx(1.8)
    assert row["mae_r"] == pytest.approx(0.6)
    assert row["realized_r"] == pytest.approx(1.2)


def test_trailing_stop_risk_comes_from_r_multiple_not_final_stop():
    bars = [_bar(0, 106.0, 99.0)]
    trade = _row(
        exit_price=105.0,
        stop_price=100.0,
        pnl_gross=50.0,
        pnl_net=50.0,
        r_multiple=0.5,
        closed_ts=_ts(0),
        exit_reason="manual",
    )
    summary = build_excursion_summary([trade], bars)
    assert summary["no_risk"] == 0
    assert summary["covered"] == 1
    row = summary["rows"][0]
    assert row["mfe_r"] == pytest.approx(0.6)
    assert row["mae_r"] == pytest.approx(0.1)


def test_trade_outside_candles_is_uncovered_and_not_guessed():
    bars = [_bar(1, 104.0, 99.0), _bar(2, 105.0, 100.0)]
    before = _row(id=1, opened_ts=_ts(0), closed_ts=_ts(2))
    after = _row(id=2, opened_ts=_ts(2), closed_ts=_ts(4))
    summary = build_excursion_summary([before, after], bars)
    assert summary["uncovered"] == 2
    assert summary["misaligned"] == 0
    assert summary["covered"] == 0
    assert summary["available"] is True
    assert summary["reason"] == "no closed trade is covered by the candles"
    assert all(row["covered"] is False for row in summary["rows"])
    assert all(row["mfe_r"] is None for row in summary["rows"])
    assert {row["reason"] for row in summary["rows"]} == {"uncovered"}


def test_trades_on_a_finer_timeframe_are_counted_as_misaligned():
    bars = [_bar(0, 104.0, 98.0), _bar(1, 112.0, 101.0)]
    opened = (T0 + timedelta(minutes=30)).isoformat()
    trade = _row(opened_ts=opened, closed_ts=_ts(1))
    summary = build_excursion_summary([trade], bars)
    assert summary["uncovered"] == 1
    assert summary["misaligned"] == 1
    assert summary["covered"] == 0
    assert summary["rows"][0]["covered"] is False
    assert summary["rows"][0]["reason"] == "misaligned"
    assert summary["rows"][0]["mfe_r"] is None


def test_trade_without_risk_is_counted_in_no_risk():
    bars = [_bar(0, 101.0, 99.0)]
    trade = _row(
        exit_price=100.0,
        stop_price=None,
        pnl_gross=0.0,
        pnl_net=0.0,
        r_multiple=0.0,
        closed_ts=_ts(0),
        exit_reason="manual",
    )
    summary = build_excursion_summary([trade], bars)
    assert summary["covered"] == 0
    assert summary["no_risk"] == 1
    assert summary["rows"][0]["reason"] == "no_risk"
    assert summary["rows"][0]["covered"] is False


def test_losers_and_stopped_trades_are_grouped():
    bars = [
        _bar(0, 103.0, 99.0),
        _bar(1, 101.0, 94.0),
        _bar(2, 106.0, 100.0),
        _bar(3, 107.0, 102.0),
    ]
    stopped = _row(
        id=1,
        exit_price=94.0,
        pnl_gross=-60.0,
        pnl_net=-60.0,
        r_multiple=-1.2,
        closed_ts=_ts(1),
        exit_reason="stop",
    )
    winner = _row(id=2, opened_ts=_ts(2), closed_ts=_ts(3), exit_reason="target")
    summary = build_excursion_summary([stopped, winner], bars)
    assert summary["covered"] == 2
    assert summary["winners"]["count"] == 1
    assert summary["losers"]["count"] == 1
    assert summary["losers"]["avg_mfe_r"] == pytest.approx(0.6)
    assert summary["losers"]["avg_mae_r"] == pytest.approx(1.2)
    stopped_group = summary["stopped"]
    assert stopped_group["count"] == 1
    assert stopped_group["avg_mfe_r"] == pytest.approx(0.6)
    assert stopped_group["pct_mfe_above_half_r"] == pytest.approx(100.0)


def test_bad_rows_are_counted_invalid():
    good = _bar(0, 101.0, 99.0)
    rows = [
        _row(id=1, side="sideways", closed_ts=_ts(0)),
        _row(id=2, opened_ts=_ts(2), closed_ts=_ts(1)),
        "not a trade",
        _row(id=3, closed_ts=_ts(0), exit_reason="manual"),
    ]
    summary = build_excursion_summary(rows, [good])
    assert summary["trades"] == 4
    assert summary["invalid"] == 3
    assert summary["covered"] == 1


def test_rows_are_newest_first_and_limited():
    bars = [_bar(0, 104.0, 98.0), _bar(1, 105.0, 99.0), _bar(2, 106.0, 100.0)]
    rows = [
        _row(id=1, opened_ts=_ts(0), closed_ts=_ts(0)),
        _row(id=2, opened_ts=_ts(0), closed_ts=_ts(1)),
        _row(id=3, opened_ts=_ts(1), closed_ts=_ts(2)),
    ]
    summary = build_excursion_summary(rows, bars, limit=2)
    assert [row["id"] for row in summary["rows"]] == [3, 2]
    assert summary["rows_total"] == 3
    assert summary["rows_truncated"] is True


def test_sample_floor_marks_the_card_not_ready():
    bars = [_bar(0, 112.0, 98.0)]
    rows = [
        _row(id=index, opened_ts=_ts(0), closed_ts=_ts(0))
        for index in range(MIN_EXCURSION_SAMPLE - 1)
    ]
    summary = build_excursion_summary(rows, bars)
    assert summary["covered"] == MIN_EXCURSION_SAMPLE - 1
    assert summary["ready"] is False
    rows.append(_row(id=99, opened_ts=_ts(0), closed_ts=_ts(0)))
    assert build_excursion_summary(rows, bars)["ready"] is True


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "review.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine, tmp_path
    client.__exit__(None, None, None)


def _insert_trade(store, **overrides) -> int:
    payload = {
        "symbol": store_symbol(store),
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 108.0,
        "stop_price": 95.0,
        "opened_ts": T0,
        "closed_ts": T0 + timedelta(hours=2),
        "pnl_gross": 80.0,
        "fees": 0.0,
        "pnl_net": 80.0,
        "r_multiple": 1.6,
        "exit_reason": "target",
    }
    payload.update(overrides)
    return store.insert_trade(TradeRecord(**payload))


def store_symbol(_store) -> str:
    return "PRIMARY"


def test_api_route_reads_the_market_cache_when_the_engine_has_no_bars(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path))
    symbol = engine.settings.instruments.primary
    timeframe = engine.settings.strategy.timeframe
    bars = [
        _bar(0, 104.0, 98.0),
        _bar(1, 112.0, 101.0),
        _bar(2, 109.0, 106.0),
    ]
    write_market_cache(symbol, timeframe, bars, source="test", directory=tmp_path)
    _insert_trade(client.app.state.store, symbol=symbol)

    response = client.get("/api/stats/excursions")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "cache"
    assert body["symbol"] == symbol
    assert body["timeframe"] == timeframe
    assert body["covered"] == 1
    assert body["avg_mfe_r"] == pytest.approx(2.4)
    assert body["avg_mae_r"] == pytest.approx(0.4)


def test_api_route_uses_the_engine_bars_first(pair):
    client, engine, _tmp_path = pair
    symbol = engine.settings.instruments.primary
    engine._chart_bars = []
    engine._chart_symbol = None
    engine._bars[symbol] = [
        _bar(0, 104.0, 98.0),
        _bar(1, 112.0, 101.0),
        _bar(2, 109.0, 106.0),
    ]
    _insert_trade(client.app.state.store, symbol=symbol)

    response = client.get("/api/stats/excursions")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "engine"
    assert body["covered"] == 1
    assert body["rows"][0]["mfe_r"] == pytest.approx(2.4)


def test_api_route_is_honest_without_candles(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path / "missing"))
    _insert_trade(client.app.state.store, symbol=engine.settings.instruments.primary)

    response = client.get("/api/stats/excursions")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["source"] == "none"
    assert body["covered"] == 0
    assert body["trades"] == 1
