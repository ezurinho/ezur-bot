"""Round 0.2.77: honest coin list, multi-symbol portfolio engine, real money switch."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.backtest import run_backtest, run_portfolio_backtest
from server.config import SessionTemplate, Settings, load_settings
from server.db import Store
from server.market.feed import MultiCSVFeed
from server.market.synthetic import generate_session
from server.portfolio_engine import (
    NamespacedStore,
    PortfolioEngine,
    portfolio_symbols,
    symbol_settings,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.77-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.77-preregistration.md"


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


def _write_coin_csv(path: Path, symbol: str, bars: int = 260, price: float = 100.0) -> Path:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = generate_session(
        "2026-01-01",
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


def _coin_dir(tmp_path: Path, symbols: tuple[str, ...] = ("BTC", "ETH")) -> Path:
    prices = {"BTC": 60000.0, "ETH": 3000.0, "SOL": 150.0}
    for symbol in symbols:
        _write_coin_csv(tmp_path / f"{symbol}_4h.csv", symbol, price=prices.get(symbol, 100.0))
    return tmp_path


# --- config helpers -------------------------------------------------------


def test_portfolio_symbols_primary_first_and_unknown_dropped() -> None:
    settings = _settings(("BTC", "ETH"), symbols=["ETH", "NOPE", "BTC"])
    assert portfolio_symbols(settings) == ["BTC", "ETH"]
    off = _settings(("BTC", "ETH"), enabled=False, symbols=["ETH"])
    assert portfolio_symbols(off) == ["BTC"]


def test_symbol_settings_is_one_coin_with_the_portfolio_risk() -> None:
    settings = _settings(
        ("BTC", "ETH"),
        risk_pct=1.5,
        short_weight=0.7,
        vol_target=0.30,
        max_concurrent=4,
        max_open_risk_pct=5.0,
    )
    settings.risk.funding_filter_bps = {"ETH": 0.0}
    settings.execution.funding_files = {"ETH": "data/funding/ETHUSDT_funding_binance.csv"}
    member = symbol_settings(settings, "ETH")
    assert member.instruments.symbols == ["ETH"]
    assert member.instruments.primary == "ETH"
    assert member.instruments.items[0].role == "primary"
    assert member.risk.risk_per_trade_pct == 1.5
    assert member.risk.short_risk_factor == 0.7
    assert member.risk.sizing == "vol_target"
    assert member.risk.target_vol_annual == 0.30
    assert member.risk.max_concurrent_positions == 4
    assert member.risk.max_open_risk_pct == 5.0
    assert member.risk.max_funding_bps_8h == 0.0
    assert member.execution.funding == "csv"
    assert member.execution.funding_csv == "data/funding/ETHUSDT_funding_binance.csv"
    assert member.execution.funding_instrument == "ETH"
    assert member.portfolio.enabled is True


def test_namespaced_store_keeps_each_member_state_apart(tmp_path: Path) -> None:
    store = Store(tmp_path / "kv.db")
    try:
        first = NamespacedStore(store, "pf:BTC:")
        second = NamespacedStore(store, "pf:ETH:")
        first.kv_set("position", {"symbol": "BTC"})
        second.kv_set("position", {"symbol": "ETH"})
        first.kv_set_many({"equity": 100.0}, delete=("old",))
        assert first.kv_get("position") == {"symbol": "BTC"}
        assert second.kv_get("position") == {"symbol": "ETH"}
        assert first.kv_get("equity") == 100.0
        assert second.kv_get("equity") is None
        assert store.kv_get("pf:BTC:position") == {"symbol": "BTC"}
    finally:
        store.close()


# --- feed -----------------------------------------------------------------


def test_multi_csv_feed_merges_symbols_by_time(tmp_path: Path) -> None:
    _write_coin_csv(tmp_path / "BTC_4h.csv", "BTC", bars=6, price=60000.0)
    _write_coin_csv(tmp_path / "ETH_4h.csv", "ETH", bars=6, price=3000.0)
    feed = MultiCSVFeed(
        {"BTC": tmp_path / "BTC_4h.csv", "ETH": tmp_path / "ETH_4h.csv"}
    )
    ticks = list(feed.iter_ticks())
    assert len(ticks) == 6
    assert all(set(tick.bars) == {"BTC", "ETH"} for tick in ticks)
    assert ticks[0].ts - ticks[0].bars["BTC"].t == timedelta(hours=4)
    assert ticks[0].ts < ticks[1].ts
    with pytest.raises(FileNotFoundError):
        list(MultiCSVFeed({"BTC": tmp_path / "missing.csv"}).iter_ticks())


def test_multi_csv_feed_window_and_late_symbol(tmp_path: Path) -> None:
    _write_coin_csv(tmp_path / "BTC_4h.csv", "BTC", bars=8, price=60000.0)
    _write_coin_csv(tmp_path / "ETH_4h.csv", "ETH", bars=4, price=3000.0)
    start = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
    end = datetime(2026, 1, 2, 0, tzinfo=timezone.utc)
    ticks = list(
        MultiCSVFeed(
            {"BTC": tmp_path / "BTC_4h.csv", "ETH": tmp_path / "ETH_4h.csv"},
            start=start,
            end=end,
        ).iter_ticks()
    )
    assert ticks
    assert all(tick.bars["BTC"].t >= start for tick in ticks)
    assert all(tick.bars["BTC"].t < end for tick in ticks)
    assert any("ETH" not in tick.bars for tick in ticks)


# --- engine ---------------------------------------------------------------


def test_portfolio_engine_shares_one_account(tmp_path: Path) -> None:
    data = _coin_dir(tmp_path)
    settings = _settings(("BTC", "ETH"))
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(settings, store, mode="backtest")
        engine.start()
        for tick in MultiCSVFeed(
            {"BTC": data / "BTC_4h.csv", "ETH": data / "ETH_4h.csv"}
        ).iter_ticks():
            engine._process(tick)
        trades = store.all_trades(mode="backtest")
        assert trades, "the reference strategy must trade on the synthetic data"
        assert {trade.symbol for trade in trades} == {"BTC", "ETH"}
        total = sum(trade.pnl_net for trade in trades)
        assert engine.state.equity == pytest.approx(settings.risk.initial_capital + total, abs=0.01)
        assert engine.state.equity == pytest.approx(engine.members["ETH"].state.equity, abs=0.01)
        assert engine.state.day_stats.trades == engine.members["ETH"].state.day_stats.trades
        snapshot = engine.snapshot()
        assert snapshot["data"]["portfolio"]["enabled"] is True
        assert snapshot["data"]["portfolio"]["symbols"] == ["BTC", "ETH"]
        assert "positions" in snapshot["data"]
        assert engine.all_orders() == [
            order for member in engine.members.values() for order in member.execution.orders
        ]
    finally:
        store.close()


def test_portfolio_engine_single_symbol_matches_run_backtest(tmp_path: Path) -> None:
    data = _coin_dir(tmp_path, ("BTC",))
    settings = _settings(("BTC",))
    single = run_backtest(settings, data / "BTC_4h.csv")
    portfolio = run_portfolio_backtest(settings, data, ["BTC"])
    left = [
        (t.symbol, t.opened_ts, t.closed_ts, t.side, t.units, round(t.pnl_net, 2))
        for t in single.trades
    ]
    right = [
        (t.symbol, t.opened_ts, t.closed_ts, t.side, t.units, round(t.pnl_net, 2))
        for t in portfolio.trades
    ]
    assert left == right
    assert portfolio.diagnostics["portfolio"]["symbols"] == ["BTC"]


def test_portfolio_engine_max_concurrent_keeps_one_slot(tmp_path: Path) -> None:
    data = _coin_dir(tmp_path)
    settings = _settings(("BTC", "ETH"), max_concurrent=1)
    result = run_portfolio_backtest(settings, data, ["BTC", "ETH"])
    spans = sorted((t.opened_ts, t.closed_ts) for t in result.trades)
    for (_, first_close), (second_open, _) in zip(spans, spans[1:], strict=False):
        assert second_open >= first_close


def test_portfolio_engine_open_risk_cap_blocks_new_trades(tmp_path: Path) -> None:
    data = _coin_dir(tmp_path)
    loose = _settings(("BTC", "ETH"), max_open_risk_pct=0.0)
    tight = _settings(("BTC", "ETH"), max_open_risk_pct=0.05)
    many = run_portfolio_backtest(loose, data, ["BTC", "ETH"])
    few = run_portfolio_backtest(tight, data, ["BTC", "ETH"])
    assert len(few.trades) < len(many.trades)


def test_portfolio_engine_close_and_cancel(tmp_path: Path) -> None:
    data = _coin_dir(tmp_path)
    settings = _settings(("BTC", "ETH"))
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(settings, store, mode="backtest")
        engine.start()
        for tick in MultiCSVFeed(
            {"BTC": data / "BTC_4h.csv", "ETH": data / "ETH_4h.csv"}
        ).iter_ticks():
            engine._process(tick)
            if engine.any_position():
                break
        assert engine.any_position()
        trades = engine.close_positions("manual")
        assert trades and trades[0].exit_reason == "manual"
        assert not engine.any_position()
        assert engine.cancel_orders() == 0
    finally:
        store.close()


def test_year_stats_block_counts_this_year() -> None:
    from server.engine import _year_stats
    from server.models import TradeRecord

    now = datetime.now(timezone.utc)
    year = now.year
    trades = [
        TradeRecord(
            symbol="BTC",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=110.0,
            stop_price=95.0,
            target_price=None,
            opened_ts=datetime(year - 1, 6, 1, tzinfo=timezone.utc),
            closed_ts=datetime(year - 1, 6, 2, tzinfo=timezone.utc),
            pnl_gross=500.0,
            fees=0.0,
            funding=0.0,
            pnl_net=500.0,
            r_multiple=1.0,
            exit_reason="target",
            mode="paper",
        ),
        TradeRecord(
            symbol="BTC",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=120.0,
            stop_price=95.0,
            target_price=None,
            opened_ts=datetime(year, 1, 2, tzinfo=timezone.utc),
            closed_ts=datetime(year, 1, 3, tzinfo=timezone.utc),
            pnl_gross=250.0,
            fees=0.0,
            funding=0.0,
            pnl_net=250.0,
            r_multiple=1.0,
            exit_reason="target",
            mode="paper",
        ),
    ]
    block = _year_stats(trades, 25_000.0)
    assert block["year"] == year
    assert block["trades"] == 1
    assert block["pnl_net"] == 250.0
    assert block["start_equity"] == 25_500.0
    assert block["return_pct"] == pytest.approx(250.0 / 25_500.0 * 100.0, abs=0.01)
    assert block["wins"] == 1 and block["losses"] == 0


# --- research report and default profile ---------------------------------


def test_research_report_is_honest_and_matches_the_profile() -> None:
    import hashlib

    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    honest = report["honest_rule"]
    summary = honest["summary"]
    assert summary["trades"] >= 100
    assert summary["max_drawdown_peak_pct"] <= 25.0
    assert honest["name"] == report["decision"]["honest_rule"]
    assert honest["list_2026"] == ["BTC", "ETH", "FIL", "XRP"]
    assert report["chosen"]["construction"] == "year_pf13_n50_vol30"
    assert report["chosen"]["params"]["vol_target"] == 0.30
    assert report["engine"]["2026_only"]["match"]["within_5pct"] is True
    assert report["decision"]["engine_match"] is True
    assert report["monte_carlo"]["honest"]["runs"] == 2000
    assert report["capital_for_24k"] > 0
    assert report["window"]["end"].startswith("2026-12-01")

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.portfolio.enabled is True
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.core_symbols == ["BTC", "ETH", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.48
    assert profile.portfolio.max_correlation == 0.0
    assert profile.portfolio.short_weight == 0.85
    assert profile.portfolio.risk_pct == 1.0
    assert profile.portfolio.max_concurrent == 4
    assert profile.portfolio.max_open_risk_pct == 6.0
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.strategy.params["target_mode"] == "trailing"
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.risk.pyramid_at_r == 1.0
    assert profile.risk.funding_filter_bps == {"BTC": 3.0, "ETH": 3.0, "SOL": 0.0, "XRP": 0.0}
    assert set(profile.execution.funding_files) == {"BTC", "ETH", "SOL", "XRP"}
    assert profile.live.live_enabled is False
    assert profile.live.broker == "none"


# --- real money switch ----------------------------------------------------


def _live_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    from fastapi.testclient import TestClient

    from server.main import create_app

    config = tmp_path / "config.json"
    config.write_text(
        json.dumps(
            {
                "auto_start": False,
                "feed": {"provider": "simulated"},
                "live": {
                    "broker": "none",
                    "live_enabled": False,
                    "adapter_implemented": False,
                    "dry_run": True,
                    "kill_switch_file": str(tmp_path / "LIVE_KILL"),
                },
            }
        ),
        encoding="utf-8",
    )
    app = create_app(
        config_path=config,
        db_path=tmp_path / "api.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    return TestClient(app), config


def test_live_arm_needs_confirm_and_keys(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EZUR_MODE", raising=False)
    monkeypatch.delenv("TERMINAL_MODE", raising=False)
    for name in (
        "EZUR_OKX_API_KEY",
        "EZUR_OKX_SECRET_KEY",
        "EZUR_OKX_PASSPHRASE",
        "TERMINAL_OKX_API_KEY",
        "TERMINAL_OKX_SECRET_KEY",
        "TERMINAL_OKX_PASSPHRASE",
    ):
        monkeypatch.delenv(name, raising=False)
    client, config = _live_client(tmp_path, monkeypatch)
    with client:
        no_confirm = client.post("/api/live/arm", json={}).json()
        assert no_confirm["armed"] is False
        assert "confirm" in no_confirm["missing"]
        no_keys = client.post("/api/live/arm", json={"confirm": True}).json()
        assert no_keys["armed"] is False
        assert "keys" in no_keys["missing"]
        saved = json.loads(config.read_text(encoding="utf-8"))
        assert saved["live"]["live_enabled"] is False
        assert saved["live"]["dry_run"] is True


def test_live_arm_writes_the_profile_and_sets_the_mode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("EZUR_MODE", raising=False)
    monkeypatch.delenv("TERMINAL_MODE", raising=False)
    monkeypatch.setenv("EZUR_OKX_API_KEY", "key")
    monkeypatch.setenv("EZUR_OKX_SECRET_KEY", "secret")
    monkeypatch.setenv("EZUR_OKX_PASSPHRASE", "pass")
    client, config = _live_client(tmp_path, monkeypatch)
    with client:
        armed = client.post("/api/live/arm", json={"confirm": True}).json()
        assert armed["armed"] is True
        assert armed["written"] is True
        saved = json.loads(config.read_text(encoding="utf-8"))
        assert saved["live"]["broker"] == "okx"
        assert saved["live"]["adapter_implemented"] is True
        assert saved["live"]["live_enabled"] is True
        assert saved["live"]["dry_run"] is False
        assert saved["live"]["live_confirmation"]
        assert saved["auto_start"] is True
        assert __import__("os").environ.get("EZUR_MODE") == "live"
        off = client.post("/api/live/disarm").json()
        assert off["armed"] is False
        saved = json.loads(config.read_text(encoding="utf-8"))
        assert saved["live"]["live_enabled"] is False
        assert saved["live"]["dry_run"] is True
        assert __import__("os").environ.get("EZUR_MODE") == "paper"


def test_position_close_and_orders_cancel_endpoints(tmp_path: Path) -> None:
    from fastapi.testclient import TestClient

    from server.main import create_app

    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(
        config_path=config,
        db_path=tmp_path / "api.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as client:
        closed = client.post("/api/position/close").json()
        assert closed == {"closed": False}
        cancelled = client.post("/api/orders/cancel").json()
        assert cancelled["cancelled"] is False
        assert cancelled["count"] == 0
        assert client.get("/api/orders").json() == []
