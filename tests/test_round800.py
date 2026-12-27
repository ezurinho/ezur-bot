"""Round 0.8.0 tests: paper test page data, shadow of the paper test, endpoints."""
from __future__ import annotations

import csv
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.backtest import run_portfolio_backtest
from server.config import SessionTemplate, Settings
from server.main import create_app
from server.market.synthetic import generate_session
from server.models import TradeRecord
from server.paper_goal import PAPER_GOAL_START
from server.paper_shadow import (
    NOTE,
    is_running,
    last_closed_bar,
    load_cached,
    paper_shadow,
    run_shadow,
    save_cached,
    shadow_data_dir,
    shadow_key,
    start_shadow,
)

ROOT = Path(__file__).resolve().parents[1]


def _settings(coins: tuple[str, ...] = ("BTC", "ETH"), **portfolio) -> Settings:
    base = Settings()
    template = SessionTemplate(
        name="CRYPTO24",
        timezone="UTC",
        open="00:00",
        close="23:59",
        weekdays=[0, 1, 2, 3, 4, 5, 6],
    )
    items = []
    for index, symbol in enumerate(coins):
        item = base.instruments.items[0].model_copy(
            update={
                "symbol": symbol,
                "role": "primary" if index == 0 else "context",
                "tick_size": 0.1,
                "tick_value": 0.001,
                "contract_size": 0.01,
                "venue_symbol": f"{symbol}-USDT-SWAP",
                "session_template": "CRYPTO24",
            }
        )
        items.append(item)
    base.instruments = base.instruments.model_copy(
        update={"items": items, "primary": coins[0], "templates": [template]}
    )
    base.risk = base.risk.model_copy(
        update={
            "max_stop_ticks": 400000,
            "max_units_per_trade": 300,
            "max_trades_per_day": 6,
            "close_at_session_end": False,
            "trade_window_start": "00:00",
            "trade_window_end": "23:59",
            "max_daily_loss_pct": 2.0,
            "max_drawdown_pct": 20.0,
            "soft_brakes": True,
        }
    )
    base.strategy.id = "reference"
    base.strategy.params = {}
    base.portfolio = base.portfolio.model_copy(
        update={"enabled": True, "symbols": list(coins), **portfolio}
    )
    return base


def _write_coin_csv(
    path: Path,
    symbol: str,
    *,
    start: datetime,
    bars: int = 260,
    price: float = 100.0,
) -> Path:
    rows = generate_session(
        start.date().isoformat(),
        symbol,
        start=start,
        bars=bars,
        interval_minutes=240,
        tick_size=0.1,
        reference_price=price,
        volatility_pct=0.004,
    )
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for bar in rows:
            writer.writerow([bar.t.isoformat(), symbol, bar.o, bar.h, bar.l, bar.c, bar.v])
    return path


def _coin_dir(tmp_path: Path, *, start: datetime, bars: int = 260) -> Path:
    prices = {"BTC": 60000.0, "ETH": 3000.0}
    for symbol in ("BTC", "ETH"):
        _write_coin_csv(
            tmp_path / f"{symbol}_4h.csv",
            symbol,
            start=start,
            bars=bars,
            price=prices[symbol],
        )
    return tmp_path


def test_shadow_matches_the_portfolio_backtest_on_the_same_window(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=260)
    settings = _settings()
    window_start = "2026-01-10T00:00:00+00:00"
    window_end = "2026-02-10T00:00:00+00:00"
    shadow = run_shadow(settings, start=window_start, end=window_end, data_dir=data_dir)
    assert shadow["available"] is True
    assert shadow["start"] == window_start
    assert shadow["end"] == window_end
    assert shadow["symbols"] == ["BTC", "ETH"]
    assert shadow["note"] == NOTE
    assert "not the test" in shadow["note"]
    assert "never counts" in shadow["note"]
    assert shadow["key"]
    result = run_portfolio_backtest(
        settings,
        data_dir,
        ["BTC", "ETH"],
        start=datetime.fromisoformat(window_start),
        end=datetime.fromisoformat(window_end),
    )
    assert shadow["trades"] == len(result.trades)
    assert shadow["net"] == round(float(result.metrics["pnl_net"]), 2)
    assert shadow["open"] == result.diagnostics.get("open_positions", 0)
    assert shadow["equity"][0] == {"ts": window_start, "net": 0.0}
    assert shadow["equity"][-1] == {"ts": window_end, "net": shadow["net"]}
    assert len(shadow["equity"]) in (shadow["trades"] + 1, shadow["trades"] + 2)
    closed_rows = [row for row in shadow["rows"] if row["status"] == "closed"]
    open_rows = [row for row in shadow["rows"] if row["status"] == "open"]
    assert len(closed_rows) == shadow["trades"]
    assert len(open_rows) == shadow["open"]
    assert all(row["closed_ts"] for row in closed_rows)
    assert all(row["closed_ts"] is None for row in open_rows)
    assert all(row["exit_price"] is None for row in open_rows)
    assert all("unrealized" in row for row in open_rows)
    if shadow["trades"]:
        assert shadow["profit_factor"] is not None
        assert 0.0 <= shadow["win_rate"] <= 1.0
        assert shadow["max_drawdown"] >= 0.0


def test_shadow_equity_spans_the_window_even_with_no_trades(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=260)
    settings = _settings()
    window_start = "2026-02-09T20:00:00+00:00"
    window_end = "2026-02-10T00:00:00+00:00"
    shadow = run_shadow(settings, start=window_start, end=window_end, data_dir=data_dir)
    assert shadow["available"] is True
    assert shadow["trades"] == 0
    assert shadow["equity"] == [
        {"ts": window_start, "net": 0.0},
        {"ts": window_end, "net": 0.0},
    ]


def test_shadow_runs_inside_the_sealed_holdout_without_a_permit(tmp_path: Path) -> None:
    from server.holdout import HoldoutSealed

    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=800)
    settings = _settings()
    window_start = PAPER_GOAL_START
    window_end = "2027-01-10T00:00:00+00:00"
    shadow = run_shadow(settings, start=window_start, end=window_end, data_dir=data_dir)
    assert shadow["available"] is True
    assert shadow["end"] == window_end
    try:
        run_portfolio_backtest(
            settings,
            data_dir,
            ["BTC", "ETH"],
            start=datetime.fromisoformat(window_start),
            end=datetime.fromisoformat(window_end),
        )
    except HoldoutSealed:
        pass
    else:
        raise AssertionError("the research backtest must stay sealed in the holdout window")


def test_shadow_reports_not_ready_without_a_window_or_files(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=20)
    settings = _settings()
    late = run_shadow(settings, start="2027-01-01T00:00:00+00:00", data_dir=data_dir)
    assert late["available"] is False
    assert "no closed candles" in late["reason"]
    empty = tmp_path / "empty"
    empty.mkdir()
    no_bars = run_shadow(settings, start="2026-01-02T00:00:00+00:00", data_dir=empty)
    assert no_bars["available"] is False
    assert "no closed candles" in no_bars["reason"]
    assert last_closed_bar(empty, ["BTC", "ETH"]) is None
    partial = tmp_path / "partial"
    partial.mkdir()
    _write_coin_csv(partial / "BTC_4h.csv", "BTC", start=start, bars=20, price=60000.0)
    missing = run_shadow(settings, start="2026-01-02T00:00:00+00:00", data_dir=partial)
    assert missing["available"] is False
    assert "missing coin files: ETH" in missing["reason"]


def test_last_closed_bar_reads_the_newest_coin_file(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=10)
    last_line = (data_dir / "BTC_4h.csv").read_text(encoding="utf-8").strip().splitlines()[-1]
    expected = datetime.fromisoformat(last_line.split(",")[0])
    assert last_closed_bar(data_dir, ["BTC", "ETH"]) == expected
    assert last_closed_bar(data_dir, ["BTC"]) == expected


def test_shadow_key_changes_with_settings_window_and_new_bars(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=10)
    settings = _settings()
    symbols = ["BTC", "ETH"]
    end = last_closed_bar(data_dir, symbols)
    assert end is not None
    key = shadow_key(settings, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols)
    same = shadow_key(settings, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols)
    assert key == same
    other_window = shadow_key(
        settings, "2026-01-03T00:00:00+00:00", end.isoformat(), data_dir, symbols
    )
    assert other_window != key
    changed = _settings()
    changed.risk = changed.risk.model_copy(update={"risk_per_trade_pct": 0.5})
    assert shadow_key(changed, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols) != key
    _write_coin_csv(data_dir / "BTC_4h.csv", "BTC", start=start, bars=11, price=60000.0)
    newer = last_closed_bar(data_dir, symbols)
    assert newer is not None and newer > end
    assert shadow_key(settings, "2026-01-02T00:00:00+00:00", newer.isoformat(), data_dir, symbols) != key


def test_shadow_key_ignores_identical_rewrites(tmp_path: Path) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=10)
    settings = _settings()
    symbols = ["BTC", "ETH"]
    end = last_closed_bar(data_dir, symbols)
    assert end is not None
    key = shadow_key(settings, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols)
    path = data_dir / "BTC_4h.csv"
    before = path.read_bytes()
    path.write_bytes(before)
    os.utime(path, (1_800_000_000, 1_800_000_000))
    assert path.read_bytes() == before
    assert shadow_key(settings, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols) == key
    _write_coin_csv(path, "BTC", start=start, bars=11, price=60000.0)
    assert shadow_key(settings, "2026-01-02T00:00:00+00:00", end.isoformat(), data_dir, symbols) != key


def test_shadow_cache_roundtrip_and_background_start(tmp_path: Path, monkeypatch) -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=260)
    settings = _settings()
    profile = tmp_path / "profile"
    profile.mkdir()
    monkeypatch.setattr("server.paper_shadow.shadow_data_dir", lambda: data_dir)
    window_start = "2026-01-10T00:00:00+00:00"
    window_end = "2026-02-10T00:00:00+00:00"
    before = paper_shadow(settings, profile, start=window_start, end=window_end)
    assert before["available"] is False
    assert before["computing"] is False
    assert before["key"]
    assert before["note"] == NOTE
    payload = run_shadow(settings, start=window_start, end=window_end, data_dir=data_dir)
    save_cached(profile, payload)
    assert load_cached(profile, payload["key"]) == payload
    assert load_cached(profile, "other-key") is None
    cached = paper_shadow(settings, profile, start=window_start, end=window_end)
    assert cached["available"] is True
    assert cached["cached"] is True
    assert cached["computing"] is False
    assert cached["trades"] == payload["trades"]
    assert start_shadow(settings, profile, start=window_start, end=window_end) is False
    assert is_running(profile) is False
    fresh_profile = tmp_path / "fresh"
    fresh_profile.mkdir()
    started = start_shadow(settings, fresh_profile, start=window_start, end=window_end)
    assert started is True
    deadline = time.time() + 60
    while time.time() < deadline:
        ready = paper_shadow(settings, fresh_profile, start=window_start, end=window_end)
        if ready["available"]:
            break
        time.sleep(0.1)
    else:
        raise AssertionError("the shadow did not finish in time")
    assert ready["available"] is True
    assert ready["trades"] == payload["trades"]
    assert ready["net"] == payload["net"]
    assert is_running(fresh_profile) is False
    assert start_shadow(settings, fresh_profile, start="2027-01-01T00:00:00+00:00", end=window_end) is False


def test_shadow_data_dir_prefers_the_live_market_cache(tmp_path: Path, monkeypatch) -> None:
    from server import paper_shadow

    live = tmp_path / "market"
    live.mkdir()
    for symbol in ("BTC", "ETH", "FIL", "SOL", "XRP"):
        (live / f"{symbol}_4h.csv").write_text("ts,symbol,o,h,l,c,v\n", encoding="utf-8")
    monkeypatch.setattr("server.paths.market_data_dir", lambda: live)
    assert shadow_data_dir() == live
    (live / "FIL_4h.csv").unlink()
    repo = tmp_path / "repo" / "data" / "okx"
    repo.mkdir(parents=True)
    for symbol in ("BTC", "ETH", "FIL", "SOL", "XRP"):
        (repo / f"{symbol}_4h.csv").write_text("ts,symbol,o,h,l,c,v\n", encoding="utf-8")
    monkeypatch.setattr("server.paths.app_dir", lambda: tmp_path / "repo")
    monkeypatch.setattr("server.paths.bundle_dir", lambda: tmp_path / "bundle")
    assert shadow_data_dir() == repo
    assert paper_shadow.NOTE == NOTE


def _trade(closed: datetime, pnl: float, r: float, **over) -> TradeRecord:
    base = {
        "symbol": "BTC",
        "side": "long",
        "units": 8,
        "entry_price": 47000.0,
        "exit_price": 47500.0,
        "stop_price": 46000.0,
        "target_price": 49000.0,
        "opened_ts": closed - timedelta(hours=8),
        "closed_ts": closed,
        "pnl_gross": pnl + 1.0,
        "fees": 1.0,
        "funding": 0.0,
        "pnl_net": pnl,
        "r_multiple": r,
        "exit_reason": "target" if pnl > 0 else "stop",
        "mode": "paper",
    }
    base.update(over)
    return TradeRecord(**base)


def _api_client(tmp_path: Path, settings: Settings, data_dir: Path):
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    client = TestClient(app)
    client.__enter__()
    client.app.state.configured_settings = settings
    return client


def test_paper_test_endpoint_returns_goal_trades_equity_and_shadow(tmp_path: Path, monkeypatch) -> None:
    start = datetime(2026, 9, 1, tzinfo=timezone.utc)
    data_dir = _coin_dir(tmp_path, start=start, bars=800)
    monkeypatch.setattr("server.paper_shadow.shadow_data_dir", lambda: data_dir)
    settings = _settings()
    client = _api_client(tmp_path, settings, data_dir)
    try:
        store = client.app.state.store
        store.insert_trade(_trade(datetime(2026, 12, 22, 12, tzinfo=timezone.utc), 30.0, 0.5))
        store.insert_trade(_trade(datetime(2026, 12, 24, 12, tzinfo=timezone.utc), 50.0, 1.0))
        store.insert_trade(
            _trade(
                datetime(2026, 12, 25, 4, tzinfo=timezone.utc),
                -20.0,
                -0.5,
                symbol="ETH",
                side="short",
            )
        )
        engine = client.app.state.engine
        from server.models import Position

        engine.state.position = Position(
            symbol="BTC",
            side="long",
            units=8,
            entry_price=47000.0,
            stop_price=46000.0,
            target_price=49000.0,
            opened_ts=datetime(2026, 12, 25, 8, tzinfo=timezone.utc),
        )
        response = client.get("/api/paper-test")
        assert response.status_code == 200
        body = response.json()
        assert body["start"] == PAPER_GOAL_START
        assert body["goal"]["trades"] == 2
        assert body["goal"]["net"] == 30.0
        assert body["goal"]["profit_factor"] == 2.5
        closed = [row for row in body["trades"] if row["status"] == "closed"]
        open_rows = [row for row in body["trades"] if row["status"] == "open"]
        assert [row["pnl_net"] for row in closed] == [50.0, -20.0]
        assert [row["r_multiple"] for row in closed] == [1.0, -0.5]
        assert closed[0]["closed_ts"] == "2026-12-24T12:00:00Z"
        assert len(open_rows) == 1
        assert open_rows[0]["symbol"] == "BTC"
        assert open_rows[0]["closed_ts"] is None
        assert open_rows[0]["exit_price"] is None
        assert open_rows[0]["unrealized"] == 0.0
        assert body["equity"] == [
            {"ts": PAPER_GOAL_START, "net": 0.0},
            {"ts": "2026-12-24T12:00:00Z", "net": 50.0},
            {"ts": "2026-12-25T04:00:00Z", "net": 30.0},
        ]
        shadow = body["shadow"]
        if not shadow["available"]:
            assert shadow["computing"] is True
            deadline = time.time() + 60
            while time.time() < deadline:
                body = client.get("/api/paper-test").json()
                shadow = body["shadow"]
                if shadow["available"]:
                    break
                time.sleep(0.1)
        assert shadow["available"] is True
        assert shadow["note"] == NOTE
        assert shadow["start"] == PAPER_GOAL_START
        assert shadow["end"] == last_closed_bar(data_dir, ["BTC", "ETH"]).isoformat()
        assert shadow["symbols"] == ["BTC", "ETH"]
        assert shadow["equity"][0] == {"ts": PAPER_GOAL_START, "net": 0.0}
        assert shadow["equity"][-1] == {"ts": shadow["end"], "net": shadow["net"]}
        assert len(shadow["equity"]) in (shadow["trades"] + 1, shadow["trades"] + 2)
        assert (tmp_path / "paper_shadow.json").is_file()
        again = client.get("/api/paper-shadow").json()
        assert again["available"] is True
        assert again["cached"] is True
        forced = client.post("/api/paper-shadow?force=true").json()
        assert forced["available"] is True
        assert "started" in forced
    finally:
        client.__exit__(None, None, None)


def test_family_of_new_knobs() -> None:
    from server import agent
    from server import agent_gate as gate

    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "atr_ratio_max": 1.0}) == "atr_ratio_max"
    assert agent.family_of({**base, "filter_slope_bars": 10}) == "filter_slope_bars"
    assert agent.family_of({**base, "filter_days": 30}) == "filter"
    assert agent.family_of({**base, "vol_period": 20, "vol_mult": 1.2}) == "vol_mult"
    assert agent.family_of({**base, "long_only": True}) == "long_only"
    assert agent.family_of({**base, "atr_period": 21}) == "atr_period"


def test_new_rules_need_evidence() -> None:
    from server import agent
    from server import agent_gate as gate

    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_atr_ratio,
        agent.rule_filter_slope,
        agent.rule_long_only_weak,
        agent.rule_volume_weak,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_new_rules_propose_fresh_ideas_from_the_full_memory() -> None:
    import json

    from server import agent
    from server import agent_gate as gate
    from tools import run_800_agent as r800

    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.7.0-report.json").read_text(encoding="utf-8")
    )
    attribution = report["attribution"]
    memory = r800.seed_memory()
    assert len(memory) >= 50
    assert all(item["status"] == "failed" for item in memory)
    signatures = [item["signature"] for item in memory]
    assert len(signatures) == len(set(signatures))
    assert {"round-0.3.9", "round-0.4.0", "round-0.5.0", "round-0.6.0"} == {
        item["result"]["source"] for item in memory
    }
    assert len(memory) == 56
    proposals = agent.propose(
        attribution, memory, max_proposals=4, baseline_params=gate.BASE_PARAMS
    )
    assert len(proposals) == 4
    assert [item["family"] for item in proposals] == [
        "atr_ratio_max",
        "filter_slope_bars",
        "vol_mult",
        "long_only",
    ]
    assert all(item["signature"] not in set(signatures) for item in proposals)
    names = [item["name"] for item in proposals]
    assert "ATR ratio cap 1" in names
    assert "Long only" in names
    for item in proposals:
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != gate.BASE_PARAMS
    assert agent.MAX_PROPOSALS == 4
    assert gate.PRIOR_TRIALS == 186


def test_round_800_report_is_honest() -> None:
    import hashlib
    import json

    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.8.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.8.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.8.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"]["cagr7_min"] == pytest.approx(40.45)
    assert report["bars"]["closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["marked_dd_max"] == pytest.approx(20.0)
    assert report["bars"]["robust_net_min"] == pytest.approx(188730.64)
    assert report["bars"]["fresh_net_min"] == pytest.approx(73631.16)
    assert report["bars"]["fresh_closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["fresh_marked_dd_max"] == pytest.approx(23.11)
    assert report["gate_baseline"]["cagr7"] == pytest.approx(40.45)
    assert report["memory"]["seeded"] == 56
    assert report["memory"]["prior_trials"] == 106
    assert report["memory"]["rounds"] == ["0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) == 4
    assert report["labels"]["proposals"] == "agent proposals"
    names = [item["name"] for item in report["proposals"]]
    assert names == [
        "ATR ratio cap 1",
        "Trend filter slope 10 bars",
        "Volume filter 1.2x",
        "Long only",
    ]
    for item in report["proposals"]:
        result = item["result"]
        assert result["passes"] is False
        assert result["failed"] == "base_28"
        assert result["base_28"]["cagr7"] < 40.45
        assert item["signature"]
        assert item["why"]
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["promoted_version"] is None
    assert report["chosen"]["name"] == "baseline"
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    note = (ROOT / "docs" / "research" / "round-0.8.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.8.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
