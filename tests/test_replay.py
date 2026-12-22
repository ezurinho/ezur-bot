"""Trade replay: the pure rules and the API route."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.market.fresh import write_market_cache
from server.models import Bar, TradeRecord
from server.replay import MAX_PADDING, build_trade_replay

T0 = datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc)


def _ts(hour: int) -> str:
    return (T0 + timedelta(hours=hour)).isoformat()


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


def _bars() -> list[Bar]:
    return [
        _bar(0, 100.0, 101.0, 102.0, 99.0),
        _bar(1, 101.0, 103.0, 104.0, 100.0),
        _bar(2, 103.0, 106.0, 108.0, 98.0),
        _bar(3, 106.0, 109.0, 111.0, 105.0),
        _bar(4, 109.0, 110.0, 112.0, 107.0),
        _bar(5, 110.0, 108.0, 111.0, 106.0),
        _bar(6, 108.0, 107.0, 109.0, 105.0),
    ]


def _trade(**overrides):
    payload = {
        "id": 7,
        "symbol": "BTC",
        "side": "long",
        "units": 10,
        "entry_price": 100.0,
        "exit_price": 110.0,
        "stop_price": 95.0,
        "target_price": 120.0,
        "opened_ts": _ts(2),
        "closed_ts": _ts(4),
        "pnl_gross": 100.0,
        "fees": 0.0,
        "pnl_net": 100.0,
        "r_multiple": 2.0,
        "exit_reason": "target",
    }
    payload.update(overrides)
    return payload


def test_invalid_trade_is_not_available():
    summary = build_trade_replay({}, _bars())
    assert summary["available"] is False
    assert summary["reason"] == "invalid trade"
    assert summary["bars"] == []
    assert summary["open_index"] is None
    assert summary["close_index"] is None
    assert summary["best_r"] is None


def test_no_candles_is_not_available():
    summary = build_trade_replay(_trade(), [])
    assert summary["available"] is False
    assert summary["reason"] == "no candles available"
    assert summary["trade"]["id"] == 7
    assert summary["trade"]["side"] == "long"


def test_uncovered_and_misaligned_trades_are_not_guessed():
    short = [_bar(3, 100.0, 101.0), _bar(4, 101.0, 102.0)]
    uncovered = build_trade_replay(_trade(), short)
    assert uncovered["available"] is False
    assert uncovered["reason"] == "uncovered"
    shifted = [
        _bar(1, 100.0, 101.0),
        _bar(2, 101.0, 102.0),
        _bar(3, 102.0, 103.0),
        _bar(4, 103.0, 104.0),
        _bar(5, 104.0, 105.0),
    ]
    trade = _trade(opened_ts=(T0 + timedelta(hours=2, minutes=30)).isoformat())
    misaligned = build_trade_replay(trade, shifted)
    assert misaligned["available"] is False
    assert misaligned["reason"] == "misaligned"


def test_another_symbol_is_not_available():
    summary = build_trade_replay(_trade(), _bars(), symbol="ETH")
    assert summary["available"] is False
    assert summary["reason"] == "candles are for another symbol"
    same = build_trade_replay(_trade(), _bars(), symbol="btc")
    assert same["available"] is True


def test_replay_has_padding_and_r_values_hand_computed():
    summary = build_trade_replay(_trade(), _bars(), padding=1)
    assert summary["available"] is True
    assert summary["reason"] is None
    assert summary["bars_total"] == 5
    assert summary["trade_bars"] == 3
    assert summary["open_index"] == 1
    assert summary["close_index"] == 3
    assert summary["padding"] == 1
    assert summary["risk_distance"] == pytest.approx(5.0)
    assert summary["realized_r"] == pytest.approx(2.0)
    bars = summary["bars"]
    assert [bar["in_trade"] for bar in bars] == [False, True, True, True, False]
    assert bars[0]["t"] == _ts(1)
    assert bars[-1]["t"] == _ts(5)
    # Hour 2: open 103, high 108, low 98, close 106; entry 100, risk 5.
    assert bars[1]["r_close"] == pytest.approx(1.2)
    assert bars[1]["r_high"] == pytest.approx(1.6)
    assert bars[1]["r_low"] == pytest.approx(-0.4)
    # Best and worst only count the candles inside the trade window.
    assert summary["best_r"] == pytest.approx(2.4)
    assert summary["worst_r"] == pytest.approx(-0.4)


def test_short_trade_r_signs_are_flipped():
    trade = _trade(
        side="short",
        entry_price=100.0,
        exit_price=90.0,
        stop_price=105.0,
        pnl_gross=100.0,
        pnl_net=100.0,
        r_multiple=2.0,
    )
    bars = [
        _bar(1, 100.0, 99.0, 101.0, 98.0),
        _bar(2, 99.0, 96.0, 102.0, 95.0),
        _bar(3, 96.0, 94.0, 97.0, 93.0),
        _bar(4, 94.0, 90.0, 95.0, 89.0),
        _bar(5, 90.0, 91.0, 92.0, 88.0),
    ]
    summary = build_trade_replay(trade, bars, padding=0)
    assert summary["available"] is True
    assert summary["risk_distance"] == pytest.approx(5.0)
    first = summary["bars"][0]
    assert first["r_close"] == pytest.approx(0.8)
    assert first["r_high"] == pytest.approx(1.0)
    assert first["r_low"] == pytest.approx(-0.4)
    assert summary["best_r"] == pytest.approx(2.2)
    assert summary["worst_r"] == pytest.approx(-0.4)


def test_missing_risk_leaves_r_null():
    trade = _trade(stop_price=None, r_multiple=0.0, pnl_net=0.0, pnl_gross=0.0)
    summary = build_trade_replay(trade, _bars(), padding=0)
    assert summary["available"] is True
    assert summary["risk_distance"] is None
    assert summary["best_r"] is None
    assert summary["worst_r"] is None
    for bar in summary["bars"]:
        assert bar["r_close"] is None
        assert bar["r_high"] is None
        assert bar["r_low"] is None


def test_padding_is_clamped():
    wide = build_trade_replay(_trade(), _bars(), padding=100)
    assert wide["padding"] == MAX_PADDING
    assert wide["bars_total"] == len(_bars())
    none = build_trade_replay(_trade(), _bars(), padding=-3)
    assert none["padding"] == 0
    assert none["bars_total"] == 3
    assert none["open_index"] == 0
    assert none["close_index"] == 2


@pytest.fixture
def pair(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "replay.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    client = TestClient(app)
    client.__enter__()
    yield client, app.state.engine, tmp_path
    client.__exit__(None, None, None)


def _insert(store, symbol: str) -> int:
    return store.insert_trade(
        TradeRecord(
            symbol=symbol,
            side="long",
            units=10,
            entry_price=100.0,
            exit_price=110.0,
            stop_price=95.0,
            target_price=120.0,
            opened_ts=T0 + timedelta(hours=2),
            closed_ts=T0 + timedelta(hours=4),
            pnl_gross=100.0,
            fees=0.0,
            pnl_net=100.0,
            r_multiple=2.0,
            exit_reason="target",
        )
    )


def test_api_route_reads_the_market_cache(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path))
    symbol = engine.settings.instruments.primary
    timeframe = engine.settings.strategy.timeframe
    write_market_cache(symbol, timeframe, _bars(), source="test", directory=tmp_path)
    trade_id = _insert(client.app.state.store, symbol)

    response = client.get(f"/api/trades/{trade_id}/replay?padding=1")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["source"] == "cache"
    assert body["symbol"] == symbol
    assert body["timeframe"] == timeframe
    assert body["trade"]["id"] == trade_id
    assert body["bars_total"] == 5
    assert body["open_index"] == 1
    assert body["close_index"] == 3
    assert body["best_r"] == pytest.approx(2.4)
    assert body["worst_r"] == pytest.approx(-0.4)


def test_api_route_is_honest_without_candles(pair, monkeypatch):
    client, engine, tmp_path = pair
    monkeypatch.setenv("EZUR_MARKET_DIR", str(tmp_path / "missing"))
    trade_id = _insert(client.app.state.store, engine.settings.instruments.primary)

    response = client.get(f"/api/trades/{trade_id}/replay")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["reason"] == "no candles available"
    assert body["source"] == "none"
    assert body["bars"] == []


def test_api_route_returns_404_for_unknown_trade(pair):
    client, _, _ = pair
    response = client.get("/api/trades/999999/replay")
    assert response.status_code == 404


def test_api_route_rejects_out_of_range_padding(pair):
    client, engine, _ = pair
    trade_id = _insert(client.app.state.store, engine.settings.instruments.primary)
    assert client.get(f"/api/trades/{trade_id}/replay?padding=21").status_code == 422
    assert client.get(f"/api/trades/{trade_id}/replay?padding=-1").status_code == 422
