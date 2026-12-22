"""Buy-and-hold benchmark: the pure rules and the API route."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.benchmark import MIN_BENCHMARK_SAMPLE, build_benchmark
from server.config import Settings
from server.main import create_app
from server.market.fresh import write_market_cache
from server.models import Bar, TradeRecord

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def _bar(hour: int, open_price: float, close: float, high: float | None = None, low: float | None = None) -> Bar:
    stamp = T0 + timedelta(hours=hour)
    return Bar(
        t=stamp,
        o=open_price,
        h=high if high is not None else max(open_price, close),
        l=low if low is not None else min(open_price, close),
        c=close,
        v=1.0,
    )


def _ts(hour: int) -> str:
    return (T0 + timedelta(hours=hour)).isoformat()


def _row(**overrides):
    payload = {
        "id": 1,
        "symbol": "BTC",
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 105.0,
        "opened_ts": _ts(0),
        "closed_ts": _ts(1),
        "pnl_net": 50.0,
        "fees": 0.0,
    }
    payload.update(overrides)
    return payload


def _bars():
    return [
        _bar(0, 100.0, 102.0),
        _bar(1, 102.0, 105.0),
        _bar(2, 105.0, 104.0),
        _bar(3, 104.0, 110.0),
    ]


def test_empty_history_is_not_available():
    summary = build_benchmark([], _bars())
    assert summary["available"] is False
    assert summary["reason"] == "no measured closed trades"
    assert summary["trades"] == 0
    assert summary["measured"] == 0
    assert summary["bot_return_pct"] is None
    assert summary["buy_hold_return_pct"] is None
    assert summary["ready"] is False


def test_buy_and_hold_and_bot_returns_are_hand_computed():
    rows = [
        _row(id=1, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=50.0),
        _row(id=2, opened_ts=_ts(2), closed_ts=_ts(3), pnl_net=-20.0),
    ]
    summary = build_benchmark(rows, _bars(), initial_capital=1000.0)
    assert summary["available"] is True
    assert summary["reason"] is None
    assert summary["trades"] == 2
    assert summary["measured"] == 2
    assert summary["unmeasured"] == 0
    assert summary["initial_capital"] == pytest.approx(1000.0)
    assert summary["bot_pnl"] == pytest.approx(30.0)
    assert summary["bot_return_pct"] == pytest.approx(3.0)
    assert summary["buy_hold_pnl"] == pytest.approx(40.0)
    assert summary["buy_hold_return_pct"] == pytest.approx(4.0)
    assert summary["difference_pct"] == pytest.approx(-1.0)
    assert summary["outperformed"] is False
    assert summary["bot_max_drawdown_pct"] == pytest.approx(1.9)
    assert summary["buy_hold_max_drawdown_pct"] == pytest.approx(0.95)
    window = summary["window"]
    assert window["start_ts"] == _ts(0)
    assert window["end_ts"] == _ts(3)
    assert window["start_price"] == pytest.approx(100.0)
    assert window["end_price"] == pytest.approx(104.0)
    assert window["bars"] == 3
    assert summary["ready"] is False
    assert "no fees and no funding" in summary["note"]


def test_bot_can_outperform_buy_and_hold():
    rows = [
        _row(id=1, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=100.0),
        _row(id=2, opened_ts=_ts(2), closed_ts=_ts(3), pnl_net=50.0),
    ]
    summary = build_benchmark(rows, _bars(), initial_capital=1000.0)
    assert summary["bot_return_pct"] == pytest.approx(15.0)
    assert summary["buy_hold_return_pct"] == pytest.approx(4.0)
    assert summary["difference_pct"] == pytest.approx(11.0)
    assert summary["outperformed"] is True


def test_candles_after_the_window_end_are_not_used():
    rows = [_row(id=1, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=50.0)]
    summary = build_benchmark(rows, _bars(), initial_capital=1000.0)
    assert summary["available"] is True
    assert summary["window"]["end_price"] == pytest.approx(102.0)
    assert summary["buy_hold_return_pct"] == pytest.approx(2.0)
    assert summary["window"]["bars"] == 1


def test_same_bar_window_has_zero_buy_and_hold_return():
    rows = [_row(id=1, opened_ts=_ts(0), closed_ts=_ts(0), pnl_net=10.0)]
    summary = build_benchmark(rows, _bars(), initial_capital=1000.0)
    assert summary["available"] is True
    assert summary["buy_hold_return_pct"] == pytest.approx(0.0)
    assert summary["buy_hold_max_drawdown_pct"] == pytest.approx(0.0)
    assert summary["window"]["bars"] == 1


def test_candles_that_do_not_cover_the_window_are_not_guessed():
    rows = [_row(opened_ts=_ts(0), closed_ts=_ts(3), pnl_net=50.0)]
    bars = [_bar(1, 102.0, 105.0), _bar(2, 105.0, 104.0)]
    summary = build_benchmark(rows, bars, initial_capital=1000.0)
    assert summary["available"] is False
    assert summary["reason"] == "candles do not cover the trade window"
    assert summary["bot_pnl"] == pytest.approx(50.0)
    assert summary["bot_return_pct"] == pytest.approx(5.0)
    assert summary["buy_hold_return_pct"] is None
    assert summary["difference_pct"] is None
    assert summary["window"] is None


def test_no_candles_is_honest_and_keeps_the_bot_result():
    rows = [_row(pnl_net=50.0)]
    summary = build_benchmark(rows, [], initial_capital=1000.0)
    assert summary["available"] is False
    assert summary["reason"] == "no candles available"
    assert summary["bot_pnl"] == pytest.approx(50.0)
    assert summary["bot_return_pct"] == pytest.approx(5.0)
    assert summary["buy_hold_return_pct"] is None


def test_unmeasured_rows_are_counted_not_guessed():
    rows = [
        _row(id=1, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=50.0),
        _row(id=2, opened_ts=_ts(2), closed_ts=_ts(3), pnl_net=None),
        "not a trade",
    ]
    summary = build_benchmark(rows, _bars(), initial_capital=1000.0)
    assert summary["trades"] == 3
    assert summary["measured"] == 1
    assert summary["unmeasured"] == 2
    assert summary["bot_pnl"] == pytest.approx(50.0)


def test_default_capital_is_used_when_missing():
    summary = build_benchmark([_row(pnl_net=100.0)], _bars())
    assert summary["initial_capital"] == pytest.approx(10_000.0)
    assert summary["bot_return_pct"] == pytest.approx(1.0)


def test_start_bar_is_the_first_candle_at_or_after_the_open():
    opened = (T0 + timedelta(minutes=30)).isoformat()
    rows = [_row(opened_ts=opened, closed_ts=_ts(2), pnl_net=10.0)]
    bars = [_bar(0, 100.0, 102.0), _bar(1, 102.0, 105.0), _bar(2, 105.0, 110.0)]
    summary = build_benchmark(rows, bars, initial_capital=1000.0)
    assert summary["available"] is True
    assert summary["window"]["start_price"] == pytest.approx(102.0)
    assert summary["window"]["end_price"] == pytest.approx(105.0)
    assert summary["window"]["bars"] == 1
    assert summary["buy_hold_return_pct"] == pytest.approx(2.94)


def test_sample_floor_marks_the_card_not_ready():
    rows = [
        _row(id=index, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=1.0)
        for index in range(MIN_BENCHMARK_SAMPLE - 1)
    ]
    assert build_benchmark(rows, _bars())["ready"] is False
    rows.append(_row(id=99, opened_ts=_ts(0), closed_ts=_ts(1), pnl_net=1.0))
    assert build_benchmark(rows, _bars())["ready"] is True


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "benchmark.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine, tmp_path
    client.__exit__(None, None, None)


def _insert(store, symbol: str, pnl: float) -> int:
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side="long",
            units=10,
            entry_price=100.0,
            exit_price=100.0 + pnl / 10.0,
            opened_ts=T0,
            closed_ts=T0 + timedelta(hours=3),
            pnl_gross=pnl,
            fees=0.0,
            pnl_net=pnl,
            r_multiple=0.5,
            exit_reason="target" if pnl > 0 else "stop",
        )
    )


def test_api_route_reads_the_market_cache(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path))
    symbol = engine.settings.instruments.primary
    timeframe = engine.settings.strategy.timeframe
    write_market_cache(symbol, timeframe, _bars(), source="test", directory=tmp_path)
    _insert(client.app.state.store, symbol, 50.0)

    response = client.get("/api/stats/benchmark")

    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "cache"
    assert body["symbol"] == symbol
    assert body["timeframe"] == timeframe
    assert body["available"] is True
    assert body["bot_pnl"] == pytest.approx(50.0)
    assert body["buy_hold_return_pct"] == pytest.approx(4.0)
    assert body["window"]["bars"] == 3


def test_api_route_is_honest_without_candles(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path / "missing"))
    _insert(client.app.state.store, engine.settings.instruments.primary, 50.0)

    response = client.get("/api/stats/benchmark")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["source"] == "none"
    assert body["bot_pnl"] == pytest.approx(50.0)
    assert body["buy_hold_return_pct"] is None
