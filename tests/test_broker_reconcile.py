"""Order idempotency, exchange reconciliation and crash-safe daily caps.

The live adapter is off by default and paper stays the default. These tests
cover the safety seams that only matter when a real OKX account is wired:
a retry after a timeout must not open a second position, a restart must not
forget the exchange exposure or today's orders, and the position cap must be
checked against what the exchange reports.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server.broker import (
    BrokerError,
    LiveBroker,
    OkxPrivateClient,
    SafetyLimits,
    build_live_broker,
)
from server.config import Settings
from server.models import Bar, Order, Position

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
NOW = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)


def _client(transport) -> OkxPrivateClient:
    return OkxPrivateClient(
        "key",
        "secret",
        "pass",
        transport=transport,
        clock=lambda: NOW,
    )


def _spec():
    settings = Settings()
    spec = settings.instruments.items[0]
    spec.symbol = "BTC"
    spec.venue_symbol = "BTC-USDT-SWAP"
    spec.tick_size = 0.01
    spec.tick_value = 1e-5
    return spec


def _order(signal_key: str = "sig-1", units: int = 1000) -> Order:
    return Order(
        id="ord1",
        symbol="BTC",
        side="long",
        units=units,
        kind="market",
        price=100.0,
        status="pending",
        created_ts=T0,
        stop_price=95.0,
        target_price=110.0,
        signal_key=signal_key,
    )


def _position() -> Position:
    return Position(
        symbol="BTC",
        side="long",
        units=1000,
        entry_price=100.0,
        stop_price=95.0,
        opened_ts=T0,
        signal_key="sig-1",
    )


def _bar() -> Bar:
    return Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=1)


def _broker(tmp_path: Path, transport, **overrides) -> tuple[LiveBroker, list[dict]]:
    calls: list[dict] = []

    def record(method, url, headers, body):
        calls.append(
            {
                "method": method,
                "url": url,
                "body": json.loads(body.decode()) if body else None,
            }
        )
        return transport(method, url, body)

    limits = SafetyLimits(
        dry_run=False,
        max_order_notional_usd=200.0,
        max_position_notional_usd=300.0,
        max_daily_loss_usd=50.0,
        max_orders_per_day=10,
        allowed_symbols=["BTC"],
        kill_switch_file=str(tmp_path / "KILL"),
        leverage=1,
        margin_mode="isolated",
        attach_tp_sl=True,
    )
    for key, value in overrides.items():
        setattr(limits, key, value)
    broker = LiveBroker(
        _client(record),
        limits,
        audit_path=tmp_path / "audit.jsonl",
        clock=lambda: NOW,
        contract_specs={
            "BTC": {"inst_id": "BTC-USDT-SWAP", "ct_val": 0.01, "lot_sz": 0.01, "min_sz": 0.01}
        },
    )
    return broker, calls


def _ok_transport(positions=None, pending=None, order_error=None, existing=None):
    def transport(method, url, body):
        if "/api/v5/account/positions" in url:
            return {"code": "0", "data": list(positions or [])}
        if "/api/v5/trade/orders-pending" in url:
            return {"code": "0", "data": list(pending or [])}
        if "/api/v5/trade/order" in url and method == "GET":
            return {"code": "0", "data": [existing] if existing else []}
        if "/api/v5/trade/order" in url and method == "POST":
            if order_error is not None:
                return order_error
            return {"code": "0", "data": [{"ordId": "o1", "avgPx": "100.5"}]}
        return {"code": "0", "data": []}

    return transport


def _wire(inner):
    def transport(method, url, headers, data):
        return inner(method, url, json.loads(data.decode()) if data else None)

    return transport


def _audit_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def test_open_sends_a_deterministic_client_order_id(tmp_path: Path) -> None:
    broker, calls = _broker(tmp_path, _ok_transport())
    assert broker.open(_order("sig-1"), _bar(), _spec()) is not None
    first = [call for call in calls if call["url"].endswith("/api/v5/trade/order")][0]["body"]
    client_id = first["clOrdId"]
    assert client_id.startswith("ezur")
    assert len(client_id) <= 32
    assert client_id.isalnum()

    other, other_calls = _broker(tmp_path / "other", _ok_transport())
    other.open(_order("sig-1"), _bar(), _spec())
    again = [call for call in other_calls if call["url"].endswith("/api/v5/trade/order")][0]["body"]
    assert again["clOrdId"] == client_id

    third, third_calls = _broker(tmp_path / "third", _ok_transport())
    third.open(_order("sig-2"), _bar(), _spec())
    different = [call for call in third_calls if call["url"].endswith("/api/v5/trade/order")][0]["body"]
    assert different["clOrdId"] != client_id


def test_duplicate_client_order_id_adopts_the_existing_order(tmp_path: Path) -> None:
    transport = _ok_transport(
        order_error={"code": "51016", "msg": "Client order ID already exists."},
        existing={"ordId": "existing1", "state": "filled", "avgPx": "101.25"},
    )
    broker, calls = _broker(tmp_path, transport)
    fill = broker.open(_order("sig-1"), _bar(), _spec())
    assert fill is not None
    assert fill.price == 101.25
    assert fill.order_id == "existing1"
    assert fill.diagnostics["duplicate_adopted"] is True
    assert fill.diagnostics["order_state"] == "filled"
    assert broker.status()["orders_today"] == 1
    assert broker.status()["position_notional"] == pytest.approx(100.0)
    lookup = [call for call in calls if call["method"] == "GET" and "/api/v5/trade/order" in call["url"]]
    assert len(lookup) == 1
    assert "clOrdId=" in lookup[0]["url"]
    events = [row["event"] for row in _audit_rows(tmp_path / "audit.jsonl")]
    assert "duplicate_adopted" in events


def test_duplicate_client_order_id_that_was_canceled_is_not_adopted(tmp_path: Path) -> None:
    transport = _ok_transport(
        order_error={"code": "51016", "msg": "Client order ID already exists."},
        existing={"ordId": "existing1", "state": "canceled", "avgPx": ""},
    )
    broker, _ = _broker(tmp_path, transport)
    assert broker.open(_order("sig-1"), _bar(), _spec()) is None
    assert "duplicate_order_canceled" in (broker._last_error or "")
    assert broker.status()["orders_today"] == 0
    assert broker.status()["position_notional"] == 0.0


def test_close_sends_a_deterministic_client_order_id_and_adopts_duplicates(tmp_path: Path) -> None:
    transport = _ok_transport(
        order_error={"code": "51016", "msg": "Client order ID already exists."},
        existing={"ordId": "close1", "state": "filled", "avgPx": "110"},
    )
    broker, calls = _broker(tmp_path, transport)
    fill = broker.close(_position(), "target", 110.0, T0 + timedelta(hours=4), _spec())
    assert fill is not None
    assert fill.price == 110.0
    assert fill.order_id == "close1"
    assert fill.diagnostics["duplicate_adopted"] is True
    body = [call for call in calls if call["method"] == "POST" and "/api/v5/trade/order" in call["url"]][0]["body"]
    assert body["clOrdId"].startswith("ezurx")
    assert body["reduceOnly"] is True
    assert broker.status()["realized_today"] == pytest.approx(10.0)
    assert broker.status()["orders_today"] == 1


def test_reconcile_reads_exchange_positions_and_enforces_the_position_cap(tmp_path: Path) -> None:
    transport = _ok_transport(
        positions=[{"instId": "BTC-USDT-SWAP", "notionalUsd": "250", "pos": "10"}],
        pending=[{"ordId": "p1"}],
    )
    broker, _ = _broker(tmp_path, transport, max_position_notional_usd=300.0)
    report = broker.reconcile()
    assert report["ok"] is True
    assert report["position_notional"] == 250.0
    assert broker.status()["position_notional"] == 250.0
    assert broker.status()["pending_orders"] == 1
    assert broker.status()["reconciled"] is True
    assert broker.status()["reconciled_at"] == NOW.isoformat()
    assert broker.open(_order("sig-1"), _bar(), _spec()) is None
    assert "position_notional_cap" in (broker._last_error or "")


def test_reconcile_uses_contract_size_when_notional_is_missing(tmp_path: Path) -> None:
    transport = _ok_transport(positions=[{"instId": "BTC-USDT-SWAP", "pos": "10", "markPx": "100"}])
    broker, _ = _broker(tmp_path, transport)
    report = broker.reconcile()
    assert report["ok"] is True
    assert report["position_notional"] == pytest.approx(10.0)


def test_reconcile_in_dry_run_does_not_call_the_exchange(tmp_path: Path) -> None:
    broker, calls = _broker(tmp_path, _ok_transport(), dry_run=True)
    report = broker.reconcile()
    assert report["ok"] is True
    assert report["dry_run"] is True
    assert calls == []
    assert broker.status()["reconciled"] is False


def test_restore_day_counters_reads_today_from_the_audit_log(tmp_path: Path) -> None:
    audit = tmp_path / "audit.jsonl"
    rows = [
        {"ts": NOW.isoformat(), "event": "open", "symbol": "BTC"},
        {"ts": NOW.isoformat(), "event": "close", "symbol": "BTC", "realized": -20.0},
        {"ts": NOW.isoformat(), "event": "dry_run_open", "symbol": "BTC"},
        {"ts": (NOW - timedelta(days=1)).isoformat(), "event": "open", "symbol": "BTC"},
        {"ts": "not-a-date", "event": "open"},
        {"ts": NOW.isoformat(), "event": "reconcile", "position_notional": 0.0},
    ]
    audit.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")
    broker, _ = _broker(tmp_path, _ok_transport(), max_orders_per_day=3)
    restored = broker.restore_day_counters()
    assert restored == {"orders_today": 3, "realized_today": -20.0}
    assert broker.status()["orders_today"] == 3
    assert broker.status()["realized_today"] == -20.0
    assert broker.open(_order("sig-1"), _bar(), _spec()) is None
    assert "orders_per_day_cap" in (broker._last_error or "")


def test_build_live_broker_reconciles_at_startup(tmp_path: Path, monkeypatch) -> None:
    settings = Settings()
    settings.live.broker = "okx"
    settings.live.live_enabled = True
    settings.live.adapter_implemented = True
    settings.live.live_confirmation = "yes"
    settings.live.dry_run = False
    settings.live.kill_switch_file = str(tmp_path / "KILL")
    for name, value in (("OKX_API_KEY", "k"), ("OKX_SECRET_KEY", "s"), ("OKX_PASSPHRASE", "p")):
        monkeypatch.setenv(name, value)
    transport = _wire(_ok_transport(positions=[{"instId": "BTC-USDT-SWAP", "notionalUsd": "120"}]))
    broker = build_live_broker(
        settings,
        transport=transport,
        audit_path=tmp_path / "audit.jsonl",
        clock=lambda: NOW,
    )
    assert broker.status()["position_notional"] == 120.0
    assert broker.status()["reconciled"] is True


def test_build_live_broker_refuses_to_start_when_reconcile_fails(tmp_path: Path, monkeypatch) -> None:
    settings = Settings()
    settings.live.broker = "okx"
    settings.live.live_enabled = True
    settings.live.adapter_implemented = True
    settings.live.live_confirmation = "yes"
    settings.live.dry_run = False
    settings.live.kill_switch_file = str(tmp_path / "KILL")
    for name, value in (("OKX_API_KEY", "k"), ("OKX_SECRET_KEY", "s"), ("OKX_PASSPHRASE", "p")):
        monkeypatch.setenv(name, value)

    def broken(method, url, body):
        return {"code": "50011", "msg": "Rate limit reached"}

    with pytest.raises(BrokerError) as error:
        build_live_broker(
            settings,
            transport=_wire(broken),
            audit_path=tmp_path / "audit.jsonl",
            clock=lambda: NOW,
        )
    assert error.value.code == "reconcile_failed"


def test_build_live_broker_restores_today_counters(tmp_path: Path, monkeypatch) -> None:
    settings = Settings()
    settings.live.broker = "okx"
    settings.live.live_enabled = True
    settings.live.adapter_implemented = True
    settings.live.live_confirmation = "yes"
    settings.live.kill_switch_file = str(tmp_path / "KILL")
    for name, value in (("OKX_API_KEY", "k"), ("OKX_SECRET_KEY", "s"), ("OKX_PASSPHRASE", "p")):
        monkeypatch.setenv(name, value)
    audit = tmp_path / "audit.jsonl"
    audit.write_text(
        json.dumps({"ts": NOW.isoformat(), "event": "dry_run_open", "symbol": "BTC"}) + "\n",
        encoding="utf-8",
    )
    broker = build_live_broker(
        settings,
        transport=_wire(_ok_transport()),
        audit_path=audit,
        clock=lambda: NOW,
    )
    assert broker.limits.dry_run is True
    assert broker.status()["orders_today"] == 1
