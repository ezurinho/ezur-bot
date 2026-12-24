"""Round 0.2.98: the paper replay on 2026 candles and the funding fix."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

from server.config import load_settings
from server.paper_replay import (
    CACHE_NAME,
    NOTE,
    REPLAY_END,
    REPLAY_START,
    load_cached,
    paper_replay,
    replay_key,
    save_cached,
    start_replay,
)
from server.portfolio_engine import symbol_settings

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "profiles" / "okx" / "config.json"


def test_replay_key_follows_the_rules_and_the_window() -> None:
    settings = load_settings(PROFILE)
    key = replay_key(settings)
    assert len(key) == 16
    assert replay_key(load_settings(PROFILE)) == key
    assert replay_key(settings, start="2026-02-01T00:00:00+00:00") != key
    assert replay_key(settings, end="2026-11-01T00:00:00+00:00") != key

    changed = settings.model_copy(deep=True)
    changed.strategy.params["channel"] = 31
    assert replay_key(changed) != key

    risk = settings.model_copy(deep=True)
    risk.risk.risk_per_trade_pct = 0.5
    assert replay_key(risk) != key

    portfolio = settings.model_copy(deep=True)
    portfolio.portfolio.max_concurrent = 2
    assert replay_key(portfolio) != key


def test_replay_cache_round_trip_and_stale_key(tmp_path: Path) -> None:
    settings = load_settings(PROFILE)
    key = replay_key(settings)
    assert paper_replay(settings, tmp_path) == {
        "available": False,
        "computing": False,
        "key": key,
        "window": {"start": REPLAY_START, "end": REPLAY_END},
        "note": NOTE,
    }
    payload = {
        "available": True,
        "key": key,
        "window": {"start": REPLAY_START, "end": REPLAY_END},
        "trades": 142,
        "net": 19648.35,
        "profit_factor": 2.598,
        "win_rate": 0.2676,
        "goal": {"trades": 142, "reached": True, "target_trades": 40},
        "note": NOTE,
    }
    save_cached(tmp_path, payload)
    assert (tmp_path / CACHE_NAME).is_file()
    assert load_cached(tmp_path, key) == payload
    assert load_cached(tmp_path, "another-key") is None
    ready = paper_replay(settings, tmp_path)
    assert ready["available"] is True
    assert ready["computing"] is False
    assert ready["cached"] is True
    assert ready["trades"] == 142
    assert ready["goal"]["reached"] is True

    (tmp_path / CACHE_NAME).write_text("{not json", encoding="utf-8")
    assert load_cached(tmp_path, key) is None
    assert paper_replay(settings, tmp_path)["available"] is False


def test_start_replay_runs_once_and_saves_the_cache(monkeypatch, tmp_path: Path) -> None:
    import server.paper_replay as module

    settings = load_settings(PROFILE)
    key = replay_key(settings)
    gate = threading.Event()
    calls: list[str] = []

    def fake_run(settings_arg, *, start=REPLAY_START, end=REPLAY_END, data_dir=None):
        calls.append(start)
        gate.wait(5)
        return {
            "available": True,
            "key": replay_key(settings_arg, start, end),
            "window": {"start": start, "end": end},
            "trades": 142,
            "profit_factor": 2.598,
            "goal": {"trades": 142, "reached": True},
            "note": NOTE,
        }

    monkeypatch.setattr(module, "run_replay", fake_run)
    assert start_replay(settings, tmp_path) is True
    assert start_replay(settings, tmp_path) is False
    assert paper_replay(settings, tmp_path)["computing"] is True
    gate.set()
    for _ in range(200):
        if not module.is_running(tmp_path):
            break
        time.sleep(0.01)
    assert calls == [REPLAY_START]
    cached = load_cached(tmp_path, key)
    assert cached is not None
    assert cached["trades"] == 142
    assert cached["goal"]["reached"] is True
    # A valid cache means a new start does nothing.
    assert start_replay(settings, tmp_path) is False
    assert calls == [REPLAY_START]


def test_symbol_settings_gives_no_funding_to_a_coin_without_its_file() -> None:
    settings = load_settings(PROFILE)
    assert "FIL" not in settings.execution.funding_files
    fil = symbol_settings(settings, "FIL")
    assert fil.execution.funding == "none"
    assert fil.execution.funding_csv is None
    assert fil.execution.funding_instrument is None
    eth = symbol_settings(settings, "ETH")
    assert eth.execution.funding == "csv"
    assert eth.execution.funding_csv == settings.execution.funding_files["ETH"]
    assert eth.execution.funding_instrument == "ETH"

    plain = settings.model_copy(deep=True)
    plain.execution.funding_files = {}
    plain.execution.funding = "csv"
    plain.execution.funding_csv = "data/funding/BTCUSDT_funding_binance.csv"
    plain.execution.funding_instrument = "BTC"
    kept = symbol_settings(plain, "FIL")
    assert kept.execution.funding == "csv"
    assert kept.execution.funding_csv == "data/funding/BTCUSDT_funding_binance.csv"


def test_paper_replay_endpoint_reads_the_cache(tmp_path: Path) -> None:
    from server.main import create_app

    config = tmp_path / "config.json"
    payload = json.loads(PROFILE.read_text(encoding="utf-8"))
    payload["auto_start"] = False
    config.write_text(json.dumps(payload), encoding="utf-8")
    settings = load_settings(config)
    key = replay_key(settings)
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    with TestClient(app) as client:
        empty = client.get("/api/paper-replay")
        assert empty.status_code == 200
        body = empty.json()
        assert body["available"] is False
        assert body["computing"] is False
        assert body["key"] == key
        assert body["window"] == {"start": REPLAY_START, "end": REPLAY_END}
        assert "In-sample" in body["note"]

        save_cached(
            tmp_path,
            {
                "available": True,
                "key": key,
                "window": {"start": REPLAY_START, "end": REPLAY_END},
                "symbols": ["BTC", "ETH", "FIL", "SOL", "XRP"],
                "trades": 142,
                "net": 19648.35,
                "profit_factor": 2.598,
                "win_rate": 0.2676,
                "max_drawdown_pct": 18.69,
                "goal": {"trades": 142, "reached": True, "target_trades": 40},
                "note": NOTE,
            },
        )
        ready = client.get("/api/paper-replay")
        assert ready.status_code == 200
        data = ready.json()
        assert data["available"] is True
        assert data["cached"] is True
        assert data["trades"] == 142
        assert data["goal"]["reached"] is True

        again = client.post("/api/paper-replay")
        assert again.status_code == 200
        posted = again.json()
        assert posted["started"] is False
        assert posted["available"] is True
        assert posted["trades"] == 142
