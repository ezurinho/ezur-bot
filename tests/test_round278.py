"""Round 0.2.78: more profit with the honest method, correlation cap, open risk fix."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server.backtest import run_portfolio_backtest
from server.config import SessionTemplate, Settings, load_settings
from server.db import Store
from server.engine import TradingEngine
from server.market.feed import MultiCSVFeed
from server.market.synthetic import generate_session
from server.models import PortfolioState, Position
from server.portfolio_engine import PortfolioEngine
from server.risk import RiskManager
from server.strategy.base import Signal
from tests.conftest import NOW

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.78-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.78-preregistration.md"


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


def _twin_dir(tmp_path: Path, bars: int = 480) -> Path:
    """Two coins that move together: ETH is BTC one candle late."""
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    rows = generate_session(
        "2026-01-01",
        "TWIN",
        start=start,
        bars=bars,
        interval_minutes=240,
        tick_size=0.1,
        reference_price=100.0,
        volatility_pct=0.004,
    )
    lagged = [rows[0]] + [
        rows[index - 1].model_copy(update={"t": rows[index].t})
        for index in range(1, len(rows))
    ]
    for symbol, series in (("BTC", rows), ("ETH", lagged)):
        with (tmp_path / f"{symbol}_4h.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
            for bar in series:
                writer.writerow([bar.t.isoformat(), symbol, bar.o, bar.h, bar.l, bar.c, bar.v])
    return tmp_path


# --- correlation gate -----------------------------------------------------


def test_correlation_gate_rejects_with_plain_words() -> None:
    settings = _settings(("BTC", "ETH"))
    signal = Signal(
        key="BTC:test",
        side="long",
        ts=NOW,
        stop_price=95.0,
        target_price=130.0,
    )
    portfolio = PortfolioState(
        equity=25000.0,
        peak_equity=25000.0,
        last_price=100.0,
        correlation_block=True,
    )
    manager = RiskManager(settings.risk)
    instrument = settings.instruments.by_symbol("BTC")
    decision = manager.evaluate(
        signal,
        portfolio,
        instrument,
        clock=NOW,
        timezone_name="UTC",
    )
    assert decision.approved is False
    assert decision.code == "correlation"
    assert decision.gate == "correlation"
    assert "moves with this coin" in decision.message


def test_correlation_gate_is_off_by_default() -> None:
    settings = _settings(("BTC", "ETH"))
    signal = Signal(
        key="BTC:test",
        side="long",
        ts=NOW,
        stop_price=95.0,
        target_price=130.0,
    )
    portfolio = PortfolioState(
        equity=25000.0,
        peak_equity=25000.0,
        last_price=100.0,
    )
    manager = RiskManager(settings.risk)
    instrument = settings.instruments.by_symbol("BTC")
    decision = manager.evaluate(
        signal,
        portfolio,
        instrument,
        clock=NOW,
        timezone_name="UTC",
    )
    assert decision.approved is True


def test_portfolio_engine_correlation_cap_blocks_twin_coins(tmp_path: Path) -> None:
    data = _twin_dir(tmp_path)
    loose = _settings(("BTC", "ETH"), max_correlation=0.0)
    capped = _settings(("BTC", "ETH"), max_correlation=0.8)
    many = run_portfolio_backtest(loose, data, ["BTC", "ETH"])
    few = run_portfolio_backtest(capped, data, ["BTC", "ETH"])
    assert len(many.trades) > 0
    assert len(few.trades) > 0
    assert len(few.trades) < len(many.trades)


def test_portfolio_engine_correlation_between_twin_coins_is_one(tmp_path: Path) -> None:
    data = _twin_dir(tmp_path)
    settings = _settings(("BTC", "ETH"), max_correlation=0.8)
    store = Store(":memory:")
    try:
        engine = PortfolioEngine(settings, store, mode="backtest")
        engine.start()
        when = None
        for tick in MultiCSVFeed(
            {"BTC": data / "BTC_4h.csv", "ETH": data / "ETH_4h.csv"}
        ).iter_ticks():
            engine._process(tick)
            when = tick.ts
            if tick.ts >= datetime(2026, 2, 20, tzinfo=timezone.utc):
                break
        assert when is not None
        corr = engine._correlation_between("BTC", "ETH", when)
        assert corr is not None
        assert corr > 0.85
        engine.members["BTC"].execution.position = _position("long", 100.0, 95.0)
        assert engine._correlation_block("ETH", "long", when) is True
        assert engine._correlation_block("ETH", "short", when) is False
    finally:
        store.close()


# --- open risk counts only the money at risk ------------------------------


def _position(side: str, entry: float, stop: float, units: int = 10) -> Position:
    return Position(
        symbol="BTC",
        side=side,
        units=units,
        entry_price=entry,
        stop_price=stop,
        initial_stop_price=stop,
        opened_ts=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def test_open_risk_does_not_count_locked_profit() -> None:
    settings = _settings(("BTC",))
    store = Store(":memory:")
    try:
        engine = TradingEngine(settings, store, mode="backtest")
        engine.execution.position = _position("long", 100.0, 110.0)
        engine._update_open_risk()
        assert engine.state.open_risk == 0.0
        engine.execution.position = _position("short", 100.0, 90.0)
        engine._update_open_risk()
        assert engine.state.open_risk == 0.0
    finally:
        store.close()


def test_open_risk_counts_the_distance_to_the_stop() -> None:
    settings = _settings(("BTC",))
    store = Store(":memory:")
    try:
        engine = TradingEngine(settings, store, mode="backtest")
        engine.execution.position = _position("long", 100.0, 95.0, units=10)
        engine._update_open_risk()
        # 5.0 / 0.1 ticks * 0.001 tick value * 10 units = 0.5
        assert engine.state.open_risk == pytest.approx(0.5)
        engine.execution.position = _position("short", 100.0, 105.0, units=10)
        engine._update_open_risk()
        assert engine.state.open_risk == pytest.approx(0.5)
    finally:
        store.close()


# --- research report and default profile ---------------------------------


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    honest = report["honest_rule"]
    summary = honest["summary"]
    assert honest["name"] == "year_pf16_n75"
    assert report["decision"]["honest_rule"] == "year_pf16_n75"
    assert honest["list_2026"] == ["BTC", "ETH", "FIL", "XRP"]
    assert summary["trades"] == 509
    assert summary["pnl_net"] == pytest.approx(31701.84, abs=0.01)
    assert summary["max_drawdown_peak_pct"] == pytest.approx(18.97, abs=0.01)
    assert summary["marked_max_drawdown_peak_pct"] == pytest.approx(39.03, abs=0.01)
    assert summary["losing_years"] == [2025]
    assert report["chosen"]["construction"] == "vol_035+corr_09"
    assert report["chosen"]["stage"] == "combo"
    assert report["chosen"]["params"]["vol_target"] == 0.35
    assert report["chosen"]["params"]["max_correlation"] == 0.9
    assert report["chosen"]["summary"]["pnl_net"] == pytest.approx(40262.28, abs=0.01)
    assert report["chosen"]["summary"]["max_drawdown_peak_pct"] == pytest.approx(10.10, abs=0.01)
    assert report["chosen"]["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(
        34.83, abs=0.01
    )
    assert report["chosen"]["summary"]["losing_years"] == []
    assert report["capital_for_24k"] == pytest.approx(44707.0, abs=1.0)
    assert report["engine"]["2026_only"]["match"]["accepted"] is True
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["ship"] is True
    assert report["monte_carlo"]["honest"]["runs"] == 2000
    assert report["monte_carlo"]["honest"]["chance_ruin"] == 0.0
    assert report["window"]["end"].startswith("2026-12-01")

    profile = load_settings(ROOT / "profiles" / "okx" / "config.json")
    assert profile.portfolio.enabled is True
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.core_symbols == ["BTC", "ETH", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.48
    assert profile.portfolio.max_correlation == 0.0
    assert profile.portfolio.short_weight == 0.85
    assert profile.portfolio.min_trades == 75
    assert profile.portfolio.min_pf == 1.6
    assert profile.portfolio.risk_pct == 1.0
    assert profile.portfolio.max_concurrent == 4
    assert profile.portfolio.max_open_risk_pct == 6.0
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.live.live_enabled is False
    assert profile.live.broker == "none"

    validation = json.loads((ROOT / "config" / "okx-validation.json").read_text(encoding="utf-8"))
    assert validation["portfolio"] == profile.portfolio.model_dump()
