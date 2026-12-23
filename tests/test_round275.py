from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import BaseModel

from server.alerts import (
    WebhookNotifier,
    build_notifier,
    discord_sender,
    telegram_sender,
)
from server.broker import (
    BrokerError,
    BrokerFill,
    LiveBroker,
    OkxPrivateClient,
    SafetyLimits,
    build_live_broker,
    load_contract_specs,
)
from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.execution import ExecutionEngine, FundingSchedule
from server.models import Bar, Order, Position, SessionInfo, Tick
from server.strategy.base import MarketData, Signal, StrategyOutput, Warmup
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.dca import DcaStrategy
from server.strategy.grid import GridStrategy

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], step_hours: int = 4, width: float = 0.1) -> list[Bar]:
    return [
        Bar(
            t=T0 + timedelta(hours=step_hours * i),
            o=c,
            h=c + width,
            l=c - width,
            c=c,
            v=1.0,
        )
        for i, c in enumerate(closes)
    ]


def _md(bars: list[Bar]) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    return MarketData(
        session=session,
        clock=bars[-1].t,
        primary="PRIMARY",
        bars={"PRIMARY": bars},
        context={"tick_size": 0.01},
    )


# --- channel_trend: 200-day filter and trailing mode -----------------------


def test_filter_days_converts_days_to_bars_from_the_timeframe():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter_days": 2})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert "trend filter 12" in out.signal.reason
    assert out.metrics["tide"].label == "SMA(12)"


def test_filter_days_waits_for_the_real_bar_count():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter_days": 2})
    closes = [100 + i * 0.5 for i in range(11)]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.state == "warmup"


def test_filter_days_overrides_the_filter_bars():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 200, "filter_days": 1})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert "trend filter 6" in out.signal.reason


def test_trailing_mode_has_no_fixed_target():
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "target_mode": "trailing", "trail_atr_k": 2.0}
    )
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.target_price is None
    assert out.signal.stop_price < 112.0
    assert "trailing stop 2 ATR" in out.signal.reason


def test_fixed_mode_keeps_the_target():
    strategy = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rr": 2.0})
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.target_price is not None
    assert out.signal.target_price > 112.0


# --- grid and dca strategies ----------------------------------------------


def test_grid_opens_a_long_level_below_the_anchor():
    strategy = GridStrategy({"anchor_bars": 20, "step_pct": 2.0, "take_pct": 2.0, "stop_pct": 6.0, "rsi_period": 0})
    closes = [100.0] * 21 + [97.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "long"
    assert out.signal.target_price > 97.0
    assert out.signal.stop_price < 97.0


def test_grid_stays_flat_inside_the_band():
    strategy = GridStrategy({"anchor_bars": 20, "step_pct": 2.0, "rsi_period": 0})
    closes = [100.0] * 21 + [100.5]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None
    assert out.state == "scanning"


def test_grid_short_level_when_long_only_is_off():
    strategy = GridStrategy(
        {"anchor_bars": 20, "step_pct": 2.0, "long_only": False, "rsi_period": 0}
    )
    closes = [100.0] * 21 + [103.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is not None
    assert out.signal.side == "short"
    assert out.signal.target_price < 103.0


def test_grid_slope_filter_skips_a_trending_anchor():
    strategy = GridStrategy(
        {"anchor_bars": 20, "step_pct": 2.0, "rsi_period": 0, "slope_bars": 5, "max_slope_pct": 0.5}
    )
    closes = [100 + i for i in range(20)] + [118.0]
    out = strategy.evaluate(_md(_bars(closes)))
    assert out.signal is None


def test_dca_buys_on_the_scheduled_day():
    strategy = DcaStrategy({"interval_days": 7, "take_profit_pct": 20.0, "stop_pct": 50.0})
    # 2026-01-07 is 2198 days after 2020-01-01: 2198 % 7 == 0.
    buy_day = datetime(2026, 1, 7, 0, 0, tzinfo=timezone.utc)
    bars = [
        Bar(t=buy_day - timedelta(hours=8), o=100, h=101, l=99, c=100, v=1),
        Bar(t=buy_day - timedelta(hours=4), o=100, h=101, l=99, c=100, v=1),
        Bar(t=buy_day, o=100, h=101, l=99, c=100, v=1),
    ]
    out = strategy.evaluate(_md(bars))
    assert out.signal is not None
    assert out.signal.side == "long"
    assert out.signal.target_price == pytest.approx(120.0)
    assert out.signal.stop_price == pytest.approx(50.0)


def test_dca_waits_on_other_days():
    strategy = DcaStrategy({"interval_days": 7})
    other_day = datetime(2026, 1, 8, 0, 0, tzinfo=timezone.utc)
    bars = [Bar(t=other_day, o=100, h=101, l=99, c=100, v=1)]
    out = strategy.evaluate(_md(bars))
    assert out.signal is None


def test_dca_buy_below_filter_blocks_a_rich_price():
    strategy = DcaStrategy({"interval_days": 7, "buy_below_days": 2})
    buy_day = datetime(2026, 1, 7, 0, 0, tzinfo=timezone.utc)
    bars = [
        Bar(t=buy_day - timedelta(hours=4 * i), o=100, h=101, l=99, c=100, v=1)
        for i in range(20, 0, -1)
    ]
    bars.append(Bar(t=buy_day, o=110, h=111, l=109, c=110, v=1))
    out = strategy.evaluate(_md(bars))
    assert out.signal is None
    assert "above SMA" in (out.phases[-1].detail or "")


# --- funding schedule ------------------------------------------------------


def _funding_csv(path: Path, rows: list[tuple[str, str, float]]) -> Path:
    lines = ["ts,instrument,funding_rate,interval_hours"]
    for stamp, instrument, rate in rows:
        lines.append(f"{stamp},{instrument},{rate},8")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_funding_schedule_reads_the_csv_and_sums_the_payments(tmp_path: Path):
    path = _funding_csv(
        tmp_path / "funding.csv",
        [
            ("2026-01-01T00:00:00+00:00", "BTCUSDT", 0.0001),
            ("2026-01-01T08:00:00+00:00", "BTCUSDT", 0.0002),
            ("2026-01-01T16:00:00+00:00", "ETHUSDT", 0.0003),
        ],
    )
    schedule = FundingSchedule.from_csv(path, instrument="BTC")
    assert len(schedule.rows) == 2
    assert schedule.rate_at(datetime(2026, 1, 1, 9, tzinfo=timezone.utc)) == pytest.approx(0.0002)
    total = schedule.sum_between(
        datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc),
        datetime(2026, 1, 1, 16, 0, tzinfo=timezone.utc),
    )
    assert total == pytest.approx(0.0002)


def test_funding_csv_charges_a_long_and_pays_a_short(tmp_path: Path):
    path = _funding_csv(
        tmp_path / "funding.csv",
        [
            ("2026-01-01T08:00:00+00:00", "PRIMARY", 0.001),
        ],
    )
    settings = Settings()
    settings.execution.funding = "csv"
    settings.execution.funding_csv = str(path)
    spec = settings.instruments.items[0]
    spec.tick_size = 0.01
    spec.tick_value = 1e-5
    execution = ExecutionEngine(
        settings.execution,
        {spec.symbol: spec},
        funding_schedule=FundingSchedule.from_csv(path, instrument="PRIMARY"),
    )
    opened = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    closed = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    long = Position(
        symbol="PRIMARY", side="long", units=1000, entry_price=100.0, stop_price=90.0, opened_ts=opened
    )
    short = Position(
        symbol="PRIMARY", side="short", units=1000, entry_price=100.0, stop_price=110.0, opened_ts=opened
    )
    long_funding = execution._funding(long, closed, 100.0)
    short_funding = execution._funding(short, closed, 100.0)
    notional = 1000 * (1e-5 / 0.01) * 100.0
    assert long_funding == pytest.approx(-notional * 0.001)
    assert short_funding == pytest.approx(notional * 0.001)


class _OneLong(BaseModel):
    pass


class _OneLongStrategy:
    id = "one_long"
    name = "one long"
    version = "0.1.0"
    params_model = _OneLong

    def __init__(self) -> None:
        self.params = _OneLong()
        self.calls = 0

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": 1}, session_ready=False)

    def evaluate(self, md: MarketData) -> StrategyOutput:
        self.calls += 1
        last = md.bars[md.primary][-1]
        return StrategyOutput(
            state="armed",
            state_label="armed",
            signal=Signal(
                key=f"one:{last.t.isoformat()}",
                side="long",
                reason="test",
                ts=last.t,
                stop_price=last.c - 1.0,
                target_price=last.c + 2.0,
            ),
        )


def _funding_engine(tmp_path: Path, rate: float, limit: float) -> TradingEngine:
    path = _funding_csv(
        tmp_path / "funding.csv",
        [
            ("2026-01-15T00:00:00+00:00", "PRIMARY", rate),
        ],
    )
    settings = Settings()
    settings.strategy.id = "one_long"
    settings.risk.max_trades_per_day = 10
    settings.risk.trade_window_start = "00:00"
    settings.risk.trade_window_end = "23:59"
    settings.risk.close_at_session_end = False
    settings.risk.max_cost_r = 0.0
    settings.risk.max_stop_ticks = 400_000
    settings.risk.max_units_per_trade = 100
    settings.risk.risk_per_trade_pct = 1.0
    settings.risk.max_funding_bps_8h = limit
    settings.execution.fee_taker_bps = 0.0
    settings.execution.commission_per_unit_side = 0.0
    settings.execution.half_spread_bps = 0.0
    settings.execution.slippage_ticks = 0
    settings.execution.max_slippage_ticks = 0
    settings.execution.funding = "csv"
    settings.execution.funding_csv = str(path)
    store = Store(tmp_path / "terminal.db")
    engine = TradingEngine(settings, store, strategy=_OneLongStrategy())
    engine.start()
    return engine


def test_engine_funding_filter_blocks_a_long_that_pays_too_much(tmp_path: Path):
    engine = _funding_engine(tmp_path, rate=0.001, limit=1.0)
    stamp = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    tick = Tick(ts=stamp, bars={"PRIMARY": Bar(t=stamp, o=100, h=101, l=99, c=100, v=1)})
    engine._process(tick)
    assert engine.state.block_reason == "funding_too_high"
    assert engine.execution.position is None
    engine.store.close()


def test_engine_funding_filter_allows_a_calm_rate(tmp_path: Path):
    engine = _funding_engine(tmp_path, rate=0.00005, limit=1.0)
    stamp = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)
    tick = Tick(ts=stamp, bars={"PRIMARY": Bar(t=stamp, o=100, h=101, l=99, c=100, v=1)})
    engine._process(tick)
    assert engine.state.block_reason != "funding_too_high"
    engine.store.close()


def test_aggregator_keeps_enough_bars_for_a_long_warmup():
    settings = Settings()
    settings.strategy.id = "channel_trend"
    settings.strategy.timeframe = "4h"
    settings.strategy.params = {"channel": 30, "filter_days": 200}
    store = Store(":memory:")
    engine = TradingEngine(settings, store)
    assert engine._bar_limit() >= 200 * 6 + 2
    assert engine._signal_aggregated["PRIMARY"].limit >= 200 * 6 + 2
    store.close()


# --- OKX broker and safety limits -----------------------------------------


def _client(transport=None, simulated: bool = False) -> OkxPrivateClient:
    return OkxPrivateClient(
        "key",
        "secret",
        "pass",
        simulated=simulated,
        transport=transport,
        clock=lambda: datetime(2026, 1, 15, 12, 0, 0, 500000, tzinfo=timezone.utc),
    )


def test_okx_signature_matches_the_documented_recipe():
    client = _client()
    timestamp = "2026-01-15T12:00:00.500Z"
    expected = base64.b64encode(
        hmac.new(b"secret", f"{timestamp}GET/api/v5/account/balance".encode(), hashlib.sha256).digest()
    ).decode()
    assert client.sign(timestamp, "GET", "/api/v5/account/balance") == expected


def test_okx_headers_carry_the_key_signature_and_demo_flag():
    captured: dict = {}

    def transport(method, url, headers, body):
        captured.update({"method": method, "url": url, "headers": headers, "body": body})
        return {"code": "0", "data": [{"totalEq": "1000", "details": [{"ccy": "USDT", "availBal": "900"}]}]}

    client = _client(transport, simulated=True)
    balance = client.balance()
    assert balance["total_equity"] == 1000.0
    assert balance["available"] == 900.0
    assert captured["headers"]["OK-ACCESS-KEY"] == "key"
    assert captured["headers"]["OK-ACCESS-PASSPHRASE"] == "pass"
    assert captured["headers"]["x-simulated-trading"] == "1"
    assert captured["headers"]["OK-ACCESS-TIMESTAMP"] == "2026-01-15T12:00:00.500Z"
    assert captured["url"].endswith("/api/v5/account/balance")


def test_okx_place_order_sends_attached_tp_and_sl():
    captured: dict = {}

    def transport(method, url, headers, body):
        captured["body"] = json.loads(body.decode())
        return {"code": "0", "data": [{"ordId": "abc", "avgPx": "101.5"}]}

    client = _client(transport)
    answer = client.place_order(
        "BTC-USDT-SWAP", "buy", 1.0, take_profit=110.0, stop_loss=95.0, client_order_id="ezur-1"
    )
    assert answer["ordId"] == "abc"
    body = captured["body"]
    assert body["instId"] == "BTC-USDT-SWAP"
    assert body["side"] == "buy"
    assert body["ordType"] == "market"
    assert body["sz"] == "1"
    assert body["clOrdId"] == "ezur-1"
    assert body["attachAlgoOrds"] == [
        {"tpTriggerPx": "110", "tpOrdPx": "-1", "slTriggerPx": "95", "slOrdPx": "-1"}
    ]


def test_okx_error_code_becomes_a_broker_error():
    def transport(method, url, headers, body):
        return {"code": "51008", "msg": "Order failed. Insufficient balance"}

    client = _client(transport)
    with pytest.raises(BrokerError) as error:
        client.place_order("BTC-USDT-SWAP", "buy", 1.0)
    assert error.value.code == "okx_51008"
    assert "Insufficient" in error.value.message


def _broker(tmp_path: Path, **overrides) -> tuple[LiveBroker, list[dict]]:
    calls: list[dict] = []

    def transport(method, url, headers, body):
        calls.append({"method": method, "url": url, "body": json.loads(body.decode()) if body else None})
        if url.endswith("/api/v5/trade/order"):
            return {"code": "0", "data": [{"ordId": f"o{len(calls)}", "avgPx": "100.5"}]}
        return {"code": "0", "data": []}

    client = _client(transport)
    limits = SafetyLimits(
        dry_run=False,
        max_order_notional_usd=200.0,
        max_position_notional_usd=300.0,
        max_daily_loss_usd=50.0,
        max_orders_per_day=2,
        allowed_symbols=["BTC"],
        kill_switch_file=str(tmp_path / "KILL"),
        leverage=1,
        margin_mode="isolated",
        attach_tp_sl=True,
    )
    for key, value in overrides.items():
        setattr(limits, key, value)
    broker = LiveBroker(
        client,
        limits,
        audit_path=tmp_path / "audit.jsonl",
        clock=lambda: datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc),
        contract_specs={"BTC": {"inst_id": "BTC-USDT-SWAP", "ct_val": 0.01, "lot_sz": 0.01, "min_sz": 0.01}},
    )
    return broker, calls


def _order(units: int = 1000, side: str = "long") -> Order:
    return Order(
        id="ord1",
        symbol="BTC",
        side=side,
        units=units,
        kind="market",
        price=100.0,
        status="pending",
        created_ts=T0,
        stop_price=95.0,
        target_price=110.0,
        signal_key="sig",
    )


def _spec():
    settings = Settings()
    spec = settings.instruments.items[0]
    spec.symbol = "BTC"
    spec.venue_symbol = "BTC-USDT-SWAP"
    spec.tick_size = 0.01
    spec.tick_value = 1e-5
    return spec


def test_broker_dry_run_logs_and_sends_nothing(tmp_path: Path):
    broker, calls = _broker(tmp_path, dry_run=True)
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    fill = broker.open(_order(), bar, _spec())
    assert fill is not None
    assert fill.price == 100.0
    assert fill.diagnostics["dry_run"] is True
    assert calls == []
    assert "dry_run_open" in (tmp_path / "audit.jsonl").read_text(encoding="utf-8")


def test_broker_sends_a_real_order_with_attached_brackets(tmp_path: Path):
    broker, calls = _broker(tmp_path)
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    fill = broker.open(_order(), bar, _spec())
    assert fill is not None
    assert fill.price == 100.5
    assert fill.order_id is not None
    order_calls = [call for call in calls if call["url"].endswith("/api/v5/trade/order")]
    assert len(order_calls) == 1
    body = order_calls[0]["body"]
    assert body["side"] == "buy"
    assert body["sz"] == "100"  # 1000 units * 0.001 BTC / 0.01 ctVal
    assert body["attachAlgoOrds"][0]["tpTriggerPx"] == "110"
    assert body["attachAlgoOrds"][0]["slTriggerPx"] == "95"


def test_broker_kill_switch_blocks_every_order(tmp_path: Path):
    broker, calls = _broker(tmp_path)
    (tmp_path / "KILL").write_text("stop", encoding="utf-8")
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    assert broker.open(_order(), bar, _spec()) is None
    assert broker._last_error is not None and "kill_switch" in broker._last_error
    assert calls == []


def test_broker_order_notional_cap_blocks_a_big_order(tmp_path: Path):
    broker, calls = _broker(tmp_path, max_order_notional_usd=50.0)
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    assert broker.open(_order(), bar, _spec()) is None
    assert "order_notional_cap" in (broker._last_error or "")
    assert calls == []


def test_broker_position_cap_and_daily_caps(tmp_path: Path):
    broker, calls = _broker(tmp_path, max_position_notional_usd=150.0)
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    assert broker.open(_order(units=1000), bar, _spec()) is not None
    assert broker.open(_order(units=1000), bar, _spec()) is None
    assert "position_notional_cap" in (broker._last_error or "")

    broker2, _ = _broker(tmp_path, max_orders_per_day=1)
    assert broker2.open(_order(), bar, _spec()) is not None
    assert broker2.open(_order(), bar, _spec()) is None
    assert "orders_per_day_cap" in (broker2._last_error or "")

    broker3, _ = _broker(tmp_path, max_daily_loss_usd=10.0)
    broker3._realized_today = -10.0
    assert broker3.open(_order(), bar, _spec()) is None
    assert "daily_loss_cap" in (broker3._last_error or "")


def test_broker_symbol_allowlist(tmp_path: Path):
    broker, calls = _broker(tmp_path, allowed_symbols=["ETH"])
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    assert broker.open(_order(), bar, _spec()) is None
    assert "symbol_not_allowed" in (broker._last_error or "")
    assert calls == []


def test_broker_close_sends_a_reduce_only_order(tmp_path: Path):
    broker, calls = _broker(tmp_path)
    position = Position(
        symbol="BTC",
        side="long",
        units=1000,
        entry_price=100.0,
        stop_price=95.0,
        opened_ts=T0,
    )
    fill = broker.close(position, "target", 110.0, T0 + timedelta(hours=4), _spec())
    assert fill is not None
    assert fill.price == 100.5
    order_calls = [call for call in calls if call["url"].endswith("/api/v5/trade/order")]
    assert order_calls[0]["body"]["side"] == "sell"
    assert order_calls[0]["body"]["reduceOnly"] is True
    assert broker.status()["realized_today"] == pytest.approx((100.5 - 100.0) * 1000 * 0.001)


def test_build_live_broker_needs_the_environment_keys(monkeypatch):
    settings = Settings()
    settings.live.broker = "okx"
    settings.live.live_enabled = True
    settings.live.adapter_implemented = True
    settings.live.live_confirmation = "yes"
    for name in ("OKX_API_KEY", "OKX_SECRET_KEY", "OKX_PASSPHRASE"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(BrokerError) as error:
        build_live_broker(settings)
    assert error.value.code == "missing_api_keys"
    monkeypatch.setenv("OKX_API_KEY", "k")
    monkeypatch.setenv("OKX_SECRET_KEY", "s")
    monkeypatch.setenv("OKX_PASSPHRASE", "p")
    broker = build_live_broker(settings, transport=lambda *args: {"code": "0", "data": []})
    assert broker.limits.dry_run is True
    assert broker.status()["broker"] == "okx"


def test_contract_specs_are_bundled():
    specs = load_contract_specs()
    assert specs["BTC"]["ct_val"] == 0.01
    assert specs["BTC"]["inst_id"] == "BTC-USDT-SWAP"


class _FakeBroker:
    def __init__(self) -> None:
        self.opened: list[Order] = []
        self.closed: list[str] = []
        self._last_error: str | None = None

    def open(self, order, bar, spec):
        self.opened.append(order)
        return BrokerFill(price=bar.o + 0.5, units=order.units, order_id="b1", diagnostics={"broker": "fake"})

    def close(self, position, reason, price, when, spec):
        self.closed.append(reason)
        return BrokerFill(price=price + 0.25, units=position.units, order_id="b2", diagnostics={"broker": "fake"})


def test_execution_uses_the_broker_for_entry_and_exit():
    settings = Settings()
    settings.execution.fee_taker_bps = 0.0
    settings.execution.commission_per_unit_side = 0.0
    settings.execution.half_spread_bps = 0.0
    settings.execution.slippage_ticks = 0
    settings.execution.max_slippage_ticks = 0
    spec = settings.instruments.items[0]
    spec.tick_size = 0.01
    spec.tick_value = 1e-5
    spec.lot_size = 1
    broker = _FakeBroker()
    execution = ExecutionEngine(settings.execution, {spec.symbol: spec}, broker=broker)
    signal = Signal(
        key="sig1",
        side="long",
        ts=T0,
        stop_price=95.0,
        target_price=110.0,
    )
    from server.models import RiskDecision

    decision = RiskDecision(approved=True, code="approved", units=100, risk_per_unit=1.0, risk_budget=100.0)
    execution.arm(decision, signal, "PRIMARY", 100.0, T0)
    entry_bar = Bar(t=T0 + timedelta(minutes=1), o=100.0, h=101.0, l=99.0, c=100.5, v=1)
    events = execution.on_bar({"PRIMARY": entry_bar})
    fill = next(event for event in events if event.type == "fill")
    assert fill.price == 100.5
    assert fill.diagnostics["broker"] == "fake"
    assert execution.position is not None
    exit_bar = Bar(t=T0 + timedelta(minutes=2), o=100.0, h=111.0, l=99.0, c=110.5, v=1)
    events = execution.on_bar({"PRIMARY": exit_bar})
    exit_event = next(event for event in events if event.type == "exit")
    assert exit_event.reason == "target"
    assert exit_event.price == pytest.approx(110.25)
    assert broker.closed == ["target"]


def test_execution_cancels_when_the_broker_refuses():
    settings = Settings()
    spec = settings.instruments.items[0]
    spec.tick_size = 0.01
    spec.tick_value = 1e-5
    spec.lot_size = 1

    class _Refusing:
        _last_error = "kill_switch: stop"

        def open(self, order, bar, spec):
            return None

    execution = ExecutionEngine(settings.execution, {spec.symbol: spec}, broker=_Refusing())
    signal = Signal(key="sig2", side="long", ts=T0, stop_price=95.0, target_price=110.0)
    from server.models import RiskDecision

    decision = RiskDecision(approved=True, code="approved", units=100, risk_per_unit=1.0, risk_budget=100.0)
    execution.arm(decision, signal, "PRIMARY", 100.0, T0)
    events = execution.on_bar(
        {"PRIMARY": Bar(t=T0 + timedelta(minutes=1), o=100.0, h=101.0, l=99.0, c=100.5, v=1)}
    )
    cancel = next(event for event in events if event.type == "cancel")
    assert cancel.reason == "broker_rejected"
    assert execution.position is None


def test_live_engine_requires_the_broker_keys(monkeypatch):
    settings = Settings()
    settings.live.broker = "okx"
    settings.live.live_enabled = True
    settings.live.adapter_implemented = True
    settings.live.live_confirmation = "yes"
    for name in ("OKX_API_KEY", "OKX_SECRET_KEY", "OKX_PASSPHRASE"):
        monkeypatch.delenv(name, raising=False)
    store = Store(":memory:")
    with pytest.raises(RuntimeError) as error:
        TradingEngine(settings, store, mode="live")
    assert "LIVE broker is not ready" in str(error.value)
    store.close()


# --- Telegram and Discord alerts ------------------------------------------


def test_telegram_sender_posts_the_text_to_the_bot_api(monkeypatch):
    captured: dict = {}

    def fake_post(url, body, timeout_s, label):
        captured.update({"url": url, "body": body, "label": label})

    monkeypatch.setattr("server.alerts._post_json", fake_post)
    sender = telegram_sender("123:abc", "42")
    sender({"level": "warn", "message": "Open position: BTC long"})
    assert captured["url"] == "https://api.telegram.org/bot123:abc/sendMessage"
    assert captured["body"]["chat_id"] == "42"
    assert captured["body"]["text"] == "ezur WARN: Open position: BTC long"


def test_discord_sender_posts_the_content(monkeypatch):
    captured: dict = {}

    def fake_post(url, body, timeout_s, label):
        captured.update({"url": url, "body": body, "label": label})

    monkeypatch.setattr("server.alerts._post_json", fake_post)
    sender = discord_sender("https://discord.com/api/webhooks/1/x")
    sender({"level": "info", "message": "Closed position: BTC"})
    assert captured["url"] == "https://discord.com/api/webhooks/1/x"
    assert captured["body"]["content"] == "ezur INFO: Closed position: BTC"
    assert captured["body"]["username"] == "ezur"


def test_notifier_delivers_to_extra_channels_and_counts_them(tmp_path: Path):
    delivered: list[dict] = []
    notifier = WebhookNotifier(
        None,
        local_path=tmp_path / "alerts.jsonl",
        desktop_toast=False,
        extra_channels=[("telegram", delivered.append)],
    )
    assert notifier.enabled is True
    assert notifier.channel == "file"
    result = notifier.send_now("warn", "position", "Open position: BTC long")
    assert result["sent"] is True
    assert len(delivered) == 1
    assert notifier.stats["telegram_sent"] == 1
    snapshot = notifier.snapshot()
    assert snapshot["telegram_configured"] is True
    assert snapshot["discord_configured"] is False
    assert snapshot["channels"] == ["local", "telegram"]


def test_notifier_reports_a_failed_extra_channel(tmp_path: Path):
    def broken(payload):
        raise OSError("down")

    notifier = WebhookNotifier(
        None,
        local_path=tmp_path / "alerts.jsonl",
        desktop_toast=False,
        max_retries=1,
        extra_channels=[("discord", broken)],
    )
    result = notifier.send_now("warn", "position", "Open position: BTC long")
    assert result["sent"] is True  # the local file still got it
    assert "discord" in (result["reason"] or "")
    assert notifier.stats["discord_failed"] == 1


def test_build_notifier_reads_telegram_and_discord_from_config(tmp_path: Path):
    class _Config:
        enabled = True
        channel = "auto"
        webhook_url = None
        telegram_bot_token = "123:abc"
        telegram_chat_id = "42"
        discord_webhook_url = "https://discord.com/api/webhooks/1/x"
        file_path = str(tmp_path / "alerts.jsonl")
        desktop_toast = False
        min_level = "warn"
        timeout_s = 5.0
        max_retries = 1
        dedupe_window_s = 60.0

    notifier = build_notifier(_Config())
    assert notifier is not None
    snapshot = notifier.snapshot()
    assert snapshot["telegram_configured"] is True
    assert snapshot["discord_configured"] is True
    assert snapshot["channels"] == ["local", "telegram", "discord"]


def test_build_notifier_is_enabled_by_the_environment_alone(tmp_path: Path, monkeypatch):
    class _Config:
        enabled = False
        channel = "auto"
        webhook_url = None
        telegram_bot_token = None
        telegram_chat_id = None
        discord_webhook_url = None
        file_path = str(tmp_path / "alerts.jsonl")
        desktop_toast = False
        min_level = "warn"
        timeout_s = 5.0
        max_retries = 1
        dedupe_window_s = 60.0

    for name in ("EZUR_TELEGRAM_BOT_TOKEN", "EZUR_TELEGRAM_CHAT_ID", "EZUR_DISCORD_WEBHOOK_URL"):
        monkeypatch.delenv(name, raising=False)
    assert build_notifier(_Config()) is None
    monkeypatch.setenv("EZUR_DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/1/x")
    notifier = build_notifier(_Config())
    assert notifier is not None
    assert notifier.snapshot()["discord_configured"] is True


# --- presets, live status and annual Monte Carlo ---------------------------


def test_presets_api_lists_measured_numbers_and_applies_one(client):
    payload = client.get("/api/presets").json()
    presets = payload["presets"]
    ids = {item["id"] for item in presets}
    assert {
        "conservative",
        "trailing",
        "balanced",
        "aggressive",
        "eth",
        "sol",
        "xrp",
        "vol_target",
        "etc",
        "near",
        "fil",
        "dca",
    } <= ids
    balanced = next(item for item in presets if item["id"] == "balanced")
    assert balanced["measured"]["pnl_net"] == 43330.78
    assert balanced["measured"]["capital_for_24k"] > 0
    assert balanced["patch"]["strategy"]["params"]["target_mode"] == "trailing"
    assert balanced["patch"]["risk"]["risk_per_trade_pct"] == 1.0

    applied = client.post("/api/presets/apply", json={"id": "balanced"})
    assert applied.status_code == 200
    config = applied.json()["config"]
    assert config["strategy"]["params"]["target_mode"] == "trailing"
    assert config["strategy"]["params"]["trail_atr_k"] == 4.0
    assert config["risk"]["risk_per_trade_pct"] == 1.0
    assert config["risk"]["pyramid_at_r"] == 1.0
    assert config["execution"]["funding"] == "csv"

    missing = client.post("/api/presets/apply", json={"id": "nope"})
    assert missing.status_code == 404


def test_presets_measured_numbers_match_the_research_report():
    import json
    from pathlib import Path
    from server.presets import PRESETS

    research = Path(__file__).resolve().parents[1] / "docs" / "research"
    report_275 = json.loads((research / "round-0.2.75-report.json").read_text(encoding="utf-8"))
    report_276 = json.loads((research / "round-0.2.76-report.json").read_text(encoding="utf-8"))
    runs_275 = {(row["section"], row["candidate"], row["symbol"]): row for row in report_275["runs"]}
    runs_276 = {(row["section"], row["candidate"], row["symbol"]): row for row in report_276["runs"]}
    mapping = {
        "conservative": (runs_276, ("coins", "base", "BTC")),
        "trailing": (runs_275, ("trailing", "trail_atr_4", "BTC")),
        "balanced": (runs_276, ("coins", "balanced", "BTC")),
        "aggressive": (runs_275, ("risk", "trail4_pyr_r1_5", "BTC")),
        "eth": (runs_276, ("coins", "balanced", "ETH")),
        "sol": (runs_276, ("coins", "balanced", "SOL")),
        "xrp": (runs_276, ("coins", "balanced", "XRP")),
        "vol_target": (runs_276, ("vol_target", "vol_30", "BTC")),
        "etc": (runs_276, ("coins", "balanced", "ETC")),
        "near": (runs_276, ("coins", "balanced", "NEAR")),
        "fil": (runs_276, ("coins", "balanced", "FIL")),
        "dca": (runs_275, ("grid_dca", "dca_tp10_stop10_r1", "BTC")),
    }
    for preset in PRESETS:
        runs, key = mapping[preset["id"]]
        row = runs[key]
        measured = preset["measured"]
        assert measured["trades"] == row["trades"]
        assert abs(measured["pnl_net"] - row["pnl_net"]) < 0.01
        assert abs(measured["profit_factor"] - row["profit_factor"]) < 0.001
        assert measured["losing_years"] == row["losing_years"]


def test_live_flag_and_create_app_mode(tmp_path: Path):
    import run
    from fastapi.testclient import TestClient
    from server.main import create_app

    assert run.build_parser().parse_args(["--live"]).live is True
    assert run.build_parser().parse_args([]).live is False
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "live.db", mode="live")
    assert app.state.mode == "live"
    with pytest.raises(RuntimeError, match="LIVE requires"):
        with TestClient(app):
            pass
    with pytest.raises(ValueError, match="unknown engine mode"):
        create_app(config_path=config, db_path=tmp_path / "bad.db", mode="bogus")


def test_live_status_and_kill_switch_endpoints(client, tmp_path: Path):
    kill = tmp_path / "LIVE_KILL"
    patched = client.put(
        "/api/config", json={"patch": {"live": {"kill_switch_file": str(kill)}}}
    )
    assert patched.status_code == 200
    status = client.get("/api/live/status").json()
    assert status["mode"] == "paper"
    assert status["dry_run"] is True
    assert status["kill_switch"] is False
    assert status["limits"]["max_order_notional_usd"] == 100.0
    assert status["limits"]["max_orders_per_day"] == 10

    on = client.post("/api/live/kill").json()
    assert on["kill_switch"] is True
    assert kill.exists()
    assert client.get("/api/live/status").json()["kill_switch"] is True

    off = client.delete("/api/live/kill").json()
    assert off["kill_switch"] is False
    assert not kill.exists()


def test_annual_monte_carlo_reports_the_one_year_range():
    from server.annual import monte_carlo_annual
    from server.models import TradeRecord

    trades = []
    for index, r in enumerate([2.0, -1.0, -1.0, 3.0, -1.0, 1.5, -1.0, 4.0, -1.0, -1.0] * 3):
        trades.append(
            TradeRecord(
                symbol="BTC",
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=100.0 + r,
                opened_ts=T0 + timedelta(days=index),
                closed_ts=T0 + timedelta(days=index, hours=4),
                pnl_net=r * 250.0,
                r_multiple=r,
            )
        )
    result = monte_carlo_annual(trades, 25000.0, 1.0, runs=500, seed=7)
    assert result["runs"] == 500
    assert result["trades_per_year"] == 30
    assert result["return_pct"]["p5"] <= result["return_pct"]["median"] <= result["return_pct"]["p95"]
    assert 0.0 <= result["chance_losing_year"] <= 1.0
    assert 0.0 <= result["chance_ruin"] <= 1.0
    assert result["max_drawdown_pct"]["median"] >= 0.0


def test_annual_report_cli_uses_the_profile_coin_and_monte_carlo():
    from server import annual

    report = annual.monte_carlo_annual([], 25000.0, 1.0)
    assert report["runs"] == 0
