"""Real OKX broker adapter with safety limits.

Paper is the default and stays the default. Live mode needs every switch on:
``live.live_enabled``, ``live.adapter_implemented``, ``live.live_confirmation``
and a broker name. On top of that the adapter refuses to send an order when:

* the kill switch file exists;
* the symbol is not in ``allowed_symbols`` (when the list is not empty);
* the order notional is above ``max_order_notional_usd``;
* the position notional after the order is above ``max_position_notional_usd``;
* the orders sent today reached ``max_orders_per_day``;
* the realised loss today reached ``max_daily_loss_usd``;
* ``dry_run`` is on: the order is written to the audit log and not sent.

Every order carries a deterministic client order id (``clOrdId``): a retry
after a timeout is rejected by OKX as a duplicate and the adapter adopts the
order that already exists instead of opening a second position. On startup
the adapter reads the exchange positions and pending orders (``reconcile``)
and rebuilds today's order count and realised PnL from the audit log, so a
restart keeps the exposure and daily caps honest.

API keys come from the environment (``OKX_API_KEY``, ``OKX_SECRET_KEY``,
``OKX_PASSPHRASE`` by default), never from config.json. Every request is signed
with HMAC-SHA256. Demo trading sends the ``x-simulated-trading: 1`` header.

The transport is injectable so tests never open a socket.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .config import InstrumentConfig, LiveConfig, Settings
from .models import Bar, Order, Position

OKX_BASE_URL = "https://www.okx.com"
DEFAULT_KEY_ENV = "OKX_API_KEY"
DEFAULT_SECRET_ENV = "OKX_SECRET_KEY"
DEFAULT_PASSPHRASE_ENV = "OKX_PASSPHRASE"
DEFAULT_AUDIT_PATH = "data/live_orders.jsonl"


class BrokerError(Exception):
    """The broker refused or the venue rejected an order."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


@dataclass(slots=True)
class BrokerFill:
    """What the venue answered for one order."""

    price: float
    units: int
    order_id: str | None = None
    diagnostics: dict[str, Any] = field(default_factory=dict)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _iso_ms(stamp: datetime) -> str:
    return stamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + f"{stamp.microsecond // 1000:03d}Z"


class OkxPrivateClient:
    """Signed REST client for the OKX private endpoints used by the bot."""

    def __init__(
        self,
        api_key: str,
        secret_key: str,
        passphrase: str,
        *,
        base_url: str = OKX_BASE_URL,
        simulated: bool = False,
        transport: Callable[[str, str, dict[str, str], bytes | None], dict[str, Any]] | None = None,
        timeout_s: float = 10.0,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        if not api_key or not secret_key or not passphrase:
            raise BrokerError("missing_api_keys", "OKX API key, secret key and passphrase are required")
        self.api_key = api_key
        self.secret_key = secret_key
        self.passphrase = passphrase
        self.base_url = base_url.rstrip("/")
        self.simulated = simulated
        self._transport = transport
        self.timeout_s = timeout_s
        self._clock = clock

    def sign(self, timestamp: str, method: str, path: str, body: str = "") -> str:
        payload = f"{timestamp}{method.upper()}{path}{body}".encode("utf-8")
        digest = hmac.new(self.secret_key.encode("utf-8"), payload, hashlib.sha256).digest()
        return base64.b64encode(digest).decode("ascii")

    def _headers(self, method: str, path: str, body: str) -> dict[str, str]:
        timestamp = _iso_ms(self._clock())
        headers = {
            "OK-ACCESS-KEY": self.api_key,
            "OK-ACCESS-SIGN": self.sign(timestamp, method, path, body),
            "OK-ACCESS-TIMESTAMP": timestamp,
            "OK-ACCESS-PASSPHRASE": self.passphrase,
            "Content-Type": "application/json",
            "User-Agent": "ezur",
        }
        if self.simulated:
            headers["x-simulated-trading"] = "1"
        return headers

    def request(
        self,
        method: str,
        path: str,
        body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        query = f"?{urllib.parse.urlencode(params)}" if params else ""
        full_path = f"{path}{query}"
        raw_body = json.dumps(body, separators=(",", ":")) if body is not None else ""
        headers = self._headers(method, full_path, raw_body)
        url = f"{self.base_url}{full_path}"
        data = raw_body.encode("utf-8") if raw_body else None
        if self._transport is not None:
            answer = self._transport(method.upper(), url, headers, data)
        else:
            request = urllib.request.Request(url, data=data, headers=headers, method=method.upper())
            try:
                with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                    answer = json.loads(response.read().decode("utf-8"))
            except urllib.error.HTTPError as error:
                try:
                    answer = json.loads(error.read().decode("utf-8"))
                except (ValueError, OSError):
                    raise BrokerError("http_error", f"OKX answered {error.code}") from None
            except (urllib.error.URLError, OSError, ValueError) as error:
                raise BrokerError("network_error", f"OKX request failed: {error}") from None
        if not isinstance(answer, dict):
            raise BrokerError("bad_response", "OKX answered a non-object payload")
        code = str(answer.get("code", "0"))
        if code != "0":
            message = str(answer.get("msg") or "order rejected")
            raise BrokerError(f"okx_{code}", message)
        return answer

    def balance(self) -> dict[str, Any]:
        answer = self.request("GET", "/api/v5/account/balance")
        rows = answer.get("data") or []
        if not rows:
            return {"total_equity": 0.0, "available": 0.0}
        row = rows[0]
        available = 0.0
        for detail in row.get("details") or []:
            if str(detail.get("ccy", "")).upper() == "USDT":
                available = float(detail.get("availBal") or detail.get("cashBal") or 0.0)
                break
        return {
            "total_equity": float(row.get("totalEq") or 0.0),
            "available": available,
            "raw": row,
        }

    def positions(self, inst_id: str | None = None) -> list[dict[str, Any]]:
        params = {"instType": "SWAP"}
        if inst_id:
            params["instId"] = inst_id
        answer = self.request("GET", "/api/v5/account/positions", params=params)
        return list(answer.get("data") or [])

    def set_leverage(self, inst_id: str, leverage: int, margin_mode: str = "isolated") -> dict[str, Any]:
        return self.request(
            "POST",
            "/api/v5/account/set-leverage",
            {"instId": inst_id, "lever": str(int(leverage)), "mgnMode": margin_mode},
        )

    def place_order(
        self,
        inst_id: str,
        side: str,
        size: float,
        *,
        td_mode: str = "isolated",
        reduce_only: bool = False,
        take_profit: float | None = None,
        stop_loss: float | None = None,
        client_order_id: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "instId": inst_id,
            "tdMode": td_mode,
            "side": side,
            "ordType": "market",
            "sz": _number(size),
        }
        if reduce_only:
            body["reduceOnly"] = True
        if client_order_id:
            body["clOrdId"] = client_order_id[:32]
        if take_profit is not None or stop_loss is not None:
            algo: dict[str, Any] = {}
            if take_profit is not None:
                algo["tpTriggerPx"] = _number(take_profit)
                algo["tpOrdPx"] = "-1"
            if stop_loss is not None:
                algo["slTriggerPx"] = _number(stop_loss)
                algo["slOrdPx"] = "-1"
            body["attachAlgoOrds"] = [algo]
        answer = self.request("POST", "/api/v5/trade/order", body)
        rows = answer.get("data") or []
        return rows[0] if rows else {}

    def cancel_order(self, inst_id: str, order_id: str) -> dict[str, Any]:
        return self.request("POST", "/api/v5/trade/cancel-order", {"instId": inst_id, "ordId": order_id})

    def order_by_client_id(self, inst_id: str, client_order_id: str) -> dict[str, Any] | None:
        answer = self.request(
            "GET", "/api/v5/trade/order", params={"instId": inst_id, "clOrdId": client_order_id}
        )
        rows = answer.get("data") or []
        return rows[0] if rows else None

    def pending_orders(self, inst_id: str | None = None) -> list[dict[str, Any]]:
        params = {"instType": "SWAP"}
        if inst_id:
            params["instId"] = inst_id
        answer = self.request("GET", "/api/v5/trade/orders-pending", params=params)
        return list(answer.get("data") or [])


def _number(value: float) -> str:
    text = f"{float(value):.10f}".rstrip("0").rstrip(".")
    return text or "0"


def load_contract_specs() -> dict[str, dict[str, Any]]:
    """OKX contract specs bundled with the app (ct_val, lot_sz, tick_sz)."""
    from .paths import app_dir

    for base in (app_dir(), Path(__file__).resolve().parents[1]):
        path = base / "data" / "okx" / "contract_specs.json"
        if path.is_file():
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                instruments = payload.get("instruments")
                if isinstance(instruments, dict):
                    return instruments
            except (OSError, json.JSONDecodeError):
                continue
    return {}


@dataclass(slots=True)
class SafetyLimits:
    dry_run: bool = True
    max_order_notional_usd: float = 100.0
    max_position_notional_usd: float = 250.0
    max_daily_loss_usd: float = 50.0
    max_orders_per_day: int = 10
    allowed_symbols: list[str] = field(default_factory=list)
    kill_switch_file: str | None = "data/LIVE_KILL"
    leverage: int = 1
    margin_mode: str = "isolated"
    attach_tp_sl: bool = True

    @classmethod
    def from_config(cls, config: LiveConfig) -> "SafetyLimits":
        return cls(
            dry_run=bool(config.dry_run),
            max_order_notional_usd=float(config.max_order_notional_usd),
            max_position_notional_usd=float(config.max_position_notional_usd),
            max_daily_loss_usd=float(config.max_daily_loss_usd),
            max_orders_per_day=int(config.max_orders_per_day),
            allowed_symbols=list(config.allowed_symbols or []),
            kill_switch_file=config.kill_switch_file,
            leverage=int(config.leverage),
            margin_mode=str(config.margin_mode),
            attach_tp_sl=bool(config.attach_tp_sl),
        )


class LiveBroker:
    """Safety gate plus OKX order placement for the live engine."""

    def __init__(
        self,
        client: OkxPrivateClient,
        limits: SafetyLimits,
        *,
        audit_path: str | Path | None = None,
        clock: Callable[[], datetime] = _utc_now,
        contract_specs: dict[str, dict[str, Any]] | None = None,
    ) -> None:
        self.client = client
        self.limits = limits
        self.audit_path = Path(audit_path) if audit_path else None
        self._clock = clock
        self.specs = contract_specs if contract_specs is not None else load_contract_specs()
        self._day = self._clock().date()
        self._orders_today = 0
        self._realized_today = 0.0
        self._position_notional = 0.0
        self._last_error: str | None = None
        self._pending_orders: list[dict[str, Any]] = []
        self._reconciled_at: str | None = None
        self._reconciled = False

    # --- helpers ----------------------------------------------------------
    def _roll_day(self) -> None:
        today = self._clock().date()
        if today != self._day:
            self._day = today
            self._orders_today = 0
            self._realized_today = 0.0

    def _order_id(self, prefix: str, key: str) -> str:
        """Deterministic client order id: the same intent always gets the same id."""
        digest = hashlib.sha1(key.encode("utf-8")).hexdigest()
        return (prefix + digest)[:32]

    def restore_day_counters(self) -> dict[str, Any]:
        """Rebuild today's order count and realised PnL from the audit log.

        The counters live in memory, so a restart used to reset the daily caps.
        The audit log is the durable record: every sent or dry-run order is
        written there with its timestamp.
        """
        self._roll_day()
        if self.audit_path is None or not self.audit_path.is_file():
            return {"orders_today": self._orders_today, "realized_today": round(self._realized_today, 2)}
        try:
            lines = self.audit_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        orders = 0
        realized = 0.0
        for line in lines:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            stamp = row.get("ts")
            if not isinstance(stamp, str):
                continue
            try:
                when = datetime.fromisoformat(stamp)
            except ValueError:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            if when.astimezone(timezone.utc).date() != self._day:
                continue
            event = row.get("event")
            if event in ("open", "close", "dry_run_open", "dry_run_close"):
                orders += 1
            if event == "close":
                try:
                    realized += float(row.get("realized") or 0.0)
                except (TypeError, ValueError):
                    pass
        self._orders_today = orders
        self._realized_today = realized
        return {"orders_today": orders, "realized_today": round(realized, 2)}

    def _position_row_notional(self, row: dict[str, Any]) -> float:
        try:
            value = abs(float(row.get("notionalUsd") or 0.0))
        except (TypeError, ValueError):
            value = 0.0
        if value > 0:
            return value
        inst_id = str(row.get("instId") or "")
        spec = next(
            (item for item in self.specs.values() if str(item.get("inst_id")) == inst_id),
            None,
        )
        ct_val = float((spec or {}).get("ct_val") or 1.0)
        try:
            size = abs(float(row.get("pos") or 0.0))
            mark = float(row.get("markPx") or row.get("avgPx") or 0.0)
        except (TypeError, ValueError):
            return 0.0
        return size * ct_val * mark

    def reconcile(self) -> dict[str, Any]:
        """Read the exchange positions and pending orders and sync the exposure.

        The position cap used to trust only the orders sent by this process, so
        a restart forgot every open position. The exchange is the source of
        truth: the cap is checked against the notional it reports.
        """
        self._roll_day()
        if self.limits.dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "position_notional": round(self._position_notional, 2),
                "positions": [],
                "pending_orders": [],
            }
        try:
            positions = self.client.positions()
            pending = self.client.pending_orders()
        except BrokerError as error:
            self._last_error = str(error)
            self._audit("reconcile_error", code=error.code, message=error.message)
            return {
                "ok": False,
                "error": str(error),
                "position_notional": round(self._position_notional, 2),
            }
        total = sum(self._position_row_notional(row) for row in positions)
        self._position_notional = total
        self._pending_orders = list(pending)
        self._reconciled_at = self._clock().isoformat()
        self._reconciled = True
        self._audit(
            "reconcile",
            position_notional=round(total, 2),
            positions=len(positions),
            pending_orders=len(pending),
        )
        return {
            "ok": True,
            "dry_run": False,
            "position_notional": round(total, 2),
            "positions": positions,
            "pending_orders": pending,
        }

    def _audit(self, event: str, **data: Any) -> None:
        if self.audit_path is None:
            return
        row = {"ts": self._clock().isoformat(), "event": event, **data}
        try:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, default=str) + "\n")
        except OSError:
            pass

    def _kill_switch_on(self) -> bool:
        path = self.limits.kill_switch_file
        if not path:
            return False
        from .paths import app_dir

        raw = Path(path)
        return (raw if raw.is_absolute() else app_dir() / raw).exists()

    def _spec_for(self, symbol: str, spec: InstrumentConfig) -> dict[str, Any]:
        row = self.specs.get(symbol)
        if row:
            return row
        return {
            "inst_id": spec.venue_symbol or f"{symbol}-USDT-SWAP",
            "ct_val": float(spec.contract_size or 1.0),
            "lot_sz": 1.0,
            "min_sz": 1.0,
            "tick_sz": spec.tick_size,
        }

    def _base_per_unit(self, spec: InstrumentConfig) -> float:
        if spec.tick_size and spec.tick_value:
            return spec.tick_value / spec.tick_size
        return 1.0

    def notional(self, symbol: str, units: int, price: float, spec: InstrumentConfig) -> float:
        return abs(units) * self._base_per_unit(spec) * price

    def contracts(self, symbol: str, units: int, spec: InstrumentConfig) -> float:
        row = self._spec_for(symbol, spec)
        ct_val = float(row.get("ct_val") or 1.0)
        lot = float(row.get("lot_sz") or 1.0)
        raw = abs(units) * self._base_per_unit(spec) / ct_val
        if lot > 0:
            raw = int(raw / lot) * lot
        return round(raw, 8)

    def _check(self, symbol: str, notional: float, spec: InstrumentConfig) -> None:
        self._roll_day()
        if self._kill_switch_on():
            raise BrokerError("kill_switch", "the kill switch file exists: no orders are sent")
        allowed = [item.upper() for item in self.limits.allowed_symbols]
        if allowed and symbol.upper() not in allowed:
            raise BrokerError("symbol_not_allowed", f"{symbol} is not in the allowed symbols")
        if notional > self.limits.max_order_notional_usd:
            raise BrokerError(
                "order_notional_cap",
                f"order notional {notional:.2f} is above the cap {self.limits.max_order_notional_usd:.2f}",
            )
        if self._position_notional + notional > self.limits.max_position_notional_usd:
            raise BrokerError(
                "position_notional_cap",
                f"position notional {self._position_notional + notional:.2f} is above the cap "
                f"{self.limits.max_position_notional_usd:.2f}",
            )
        if self._orders_today >= self.limits.max_orders_per_day:
            raise BrokerError(
                "orders_per_day_cap",
                f"orders today {self._orders_today} reached the cap {self.limits.max_orders_per_day}",
            )
        if self._realized_today <= -abs(self.limits.max_daily_loss_usd):
            raise BrokerError(
                "daily_loss_cap",
                f"realised loss today {self._realized_today:.2f} reached the cap "
                f"-{self.limits.max_daily_loss_usd:.2f}",
            )

    def _fail(self, code: str, message: str, **data: Any) -> BrokerError:
        self._last_error = f"{code}: {message}"
        self._audit("rejected", code=code, message=message, **data)
        return BrokerError(code, message)

    # --- broker interface -------------------------------------------------
    def open(self, order: Order, bar: Bar, spec: InstrumentConfig) -> BrokerFill | None:
        symbol = order.symbol
        price = bar.o
        notional = self.notional(symbol, order.units, price, spec)
        try:
            self._check(symbol, notional, spec)
        except BrokerError as error:
            self._last_error = str(error)
            self._audit("rejected", code=error.code, message=error.message, symbol=symbol, units=order.units)
            return None
        row = self._spec_for(symbol, spec)
        inst_id = str(row.get("inst_id") or spec.venue_symbol or f"{symbol}-USDT-SWAP")
        size = self.contracts(symbol, order.units, spec)
        if size <= 0:
            self._last_error = "size_below_contract"
            self._audit("rejected", code="size_below_contract", symbol=symbol, units=order.units)
            return None
        side = "buy" if order.side == "long" else "sell"
        take_profit = order.target_price if self.limits.attach_tp_sl else None
        stop_loss = order.stop_price if self.limits.attach_tp_sl else None
        client_order_id = self._order_id(
            "ezur", f"open|{order.signal_key or order.id}|{order.side}|{symbol}"
        )
        intent = {
            "symbol": symbol,
            "inst_id": inst_id,
            "side": side,
            "size": size,
            "units": order.units,
            "notional": round(notional, 2),
            "take_profit": take_profit,
            "stop_loss": stop_loss,
            "client_order_id": client_order_id,
            "dry_run": self.limits.dry_run,
        }
        if self.limits.dry_run:
            self._orders_today += 1
            self._audit("dry_run_open", **intent)
            return BrokerFill(
                price=price,
                units=order.units,
                order_id=None,
                diagnostics={"broker": "okx", "dry_run": True, "inst_id": inst_id, "size": size},
            )
        try:
            if self.limits.leverage > 0:
                self.client.set_leverage(inst_id, self.limits.leverage, self.limits.margin_mode)
            answer = self.client.place_order(
                inst_id,
                side,
                size,
                td_mode=self.limits.margin_mode,
                take_profit=take_profit,
                stop_loss=stop_loss,
                client_order_id=client_order_id,
            )
        except BrokerError as error:
            if error.code == "okx_51016":
                adopted = self._adopt_existing(inst_id, client_order_id, price, intent)
                if adopted is not None:
                    fill_price, order_id, state = adopted
                    self._orders_today += 1
                    self._position_notional += notional
                    self._audit(
                        "duplicate_adopted",
                        order_id=order_id,
                        state=state,
                        fill_price=fill_price,
                        **intent,
                    )
                    return BrokerFill(
                        price=fill_price,
                        units=order.units,
                        order_id=order_id,
                        diagnostics={
                            "broker": "okx",
                            "dry_run": False,
                            "inst_id": inst_id,
                            "size": size,
                            "duplicate_adopted": True,
                            "order_state": state,
                        },
                    )
                return None
            self._last_error = str(error)
            self._audit("error", code=error.code, message=error.message, **intent)
            return None
        fill_price = _float_or(answer.get("avgPx") or answer.get("fillPx"), price)
        self._orders_today += 1
        self._position_notional += notional
        self._audit("open", order_id=answer.get("ordId"), fill_price=fill_price, **intent)
        return BrokerFill(
            price=fill_price,
            units=order.units,
            order_id=str(answer.get("ordId") or "") or None,
            diagnostics={"broker": "okx", "dry_run": False, "inst_id": inst_id, "size": size},
        )

    def close(
        self,
        position: Position,
        reason: str,
        price: float,
        when: datetime,
        spec: InstrumentConfig,
    ) -> BrokerFill | None:
        symbol = position.symbol
        row = self._spec_for(symbol, spec)
        inst_id = str(row.get("inst_id") or spec.venue_symbol or f"{symbol}-USDT-SWAP")
        size = self.contracts(symbol, position.units, spec)
        side = "sell" if position.side == "long" else "buy"
        notional = self.notional(symbol, position.units, price, spec)
        client_order_id = self._order_id(
            "ezurx",
            f"close|{position.signal_key or position.symbol}|{position.opened_ts.isoformat()}|{position.side}",
        )
        intent = {
            "symbol": symbol,
            "inst_id": inst_id,
            "side": side,
            "size": size,
            "units": position.units,
            "reason": reason,
            "notional": round(notional, 2),
            "client_order_id": client_order_id,
            "dry_run": self.limits.dry_run,
        }
        if self.limits.dry_run:
            self._orders_today += 1
            self._position_notional = max(0.0, self._position_notional - notional)
            self._audit("dry_run_close", **intent)
            return BrokerFill(
                price=price,
                units=position.units,
                order_id=None,
                diagnostics={"broker": "okx", "dry_run": True, "inst_id": inst_id, "size": size},
            )
        try:
            answer = self.client.place_order(
                inst_id,
                side,
                size,
                td_mode=self.limits.margin_mode,
                reduce_only=True,
                client_order_id=client_order_id,
            )
        except BrokerError as error:
            if error.code == "okx_51016":
                adopted = self._adopt_existing(inst_id, client_order_id, price, intent)
                if adopted is not None:
                    fill_price, order_id, state = adopted
                    self._orders_today += 1
                    self._position_notional = max(0.0, self._position_notional - notional)
                    realized = (fill_price - position.entry_price) * position.units * self._base_per_unit(spec)
                    if position.side == "short":
                        realized = -realized
                    self._realized_today += realized
                    self._audit(
                        "duplicate_adopted",
                        order_id=order_id,
                        state=state,
                        fill_price=fill_price,
                        realized=round(realized, 2),
                        **intent,
                    )
                    return BrokerFill(
                        price=fill_price,
                        units=position.units,
                        order_id=order_id,
                        diagnostics={
                            "broker": "okx",
                            "dry_run": False,
                            "inst_id": inst_id,
                            "size": size,
                            "duplicate_adopted": True,
                            "order_state": state,
                        },
                    )
                return None
            self._last_error = str(error)
            self._audit("error", code=error.code, message=error.message, **intent)
            return None
        fill_price = _float_or(answer.get("avgPx") or answer.get("fillPx"), price)
        self._orders_today += 1
        self._position_notional = max(0.0, self._position_notional - notional)
        realized = (fill_price - position.entry_price) * position.units * self._base_per_unit(spec)
        if position.side == "short":
            realized = -realized
        self._realized_today += realized
        self._audit("close", order_id=answer.get("ordId"), fill_price=fill_price, realized=round(realized, 2), **intent)
        return BrokerFill(
            price=fill_price,
            units=position.units,
            order_id=str(answer.get("ordId") or "") or None,
            diagnostics={"broker": "okx", "dry_run": False, "inst_id": inst_id, "size": size},
        )

    def _adopt_existing(
        self,
        inst_id: str,
        client_order_id: str,
        fallback_price: float,
        intent: dict[str, Any],
    ) -> tuple[float, str | None, str] | None:
        """A duplicate client order id means the venue already has this order.

        The first send may have timed out after OKX accepted it. Reading the
        order by its client id tells us whether it is live or filled, so the
        retry never opens a second position.
        """
        try:
            row = self.client.order_by_client_id(inst_id, client_order_id)
        except BrokerError as error:
            self._last_error = str(error)
            self._audit(
                "duplicate_lookup_failed",
                code=error.code,
                message=error.message,
                **intent,
            )
            return None
        if not row:
            self._last_error = "duplicate_order_not_found"
            self._audit("duplicate_not_found", **intent)
            return None
        state = str(row.get("state") or "")
        if state in ("canceled", "mmp_canceled"):
            self._last_error = f"duplicate_order_{state}"
            self._audit("duplicate_not_filled", state=state, **intent)
            return None
        fill_price = _float_or(row.get("avgPx") or row.get("fillPx"), fallback_price)
        order_id = str(row.get("ordId") or "") or None
        return fill_price, order_id, state

    def status(self) -> dict[str, Any]:
        self._roll_day()
        return {
            "broker": "okx",
            "dry_run": self.limits.dry_run,
            "kill_switch": self._kill_switch_on(),
            "orders_today": self._orders_today,
            "realized_today": round(self._realized_today, 2),
            "position_notional": round(self._position_notional, 2),
            "pending_orders": len(self._pending_orders),
            "reconciled": self._reconciled,
            "reconciled_at": self._reconciled_at,
            "last_error": self._last_error,
            "limits": {
                "max_order_notional_usd": self.limits.max_order_notional_usd,
                "max_position_notional_usd": self.limits.max_position_notional_usd,
                "max_daily_loss_usd": self.limits.max_daily_loss_usd,
                "max_orders_per_day": self.limits.max_orders_per_day,
                "allowed_symbols": list(self.limits.allowed_symbols),
                "leverage": self.limits.leverage,
                "margin_mode": self.limits.margin_mode,
            },
        }


def _float_or(value: Any, fallback: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return fallback
    return number if number > 0 else fallback


def build_live_broker(
    settings: Settings,
    *,
    transport: Callable[[str, str, dict[str, str], bytes | None], dict[str, Any]] | None = None,
    audit_path: str | Path | None = None,
    clock: Callable[[], datetime] = _utc_now,
) -> LiveBroker:
    """Build the OKX broker from the live config and the environment keys."""
    import os

    from .env import env
    from .paths import app_dir

    def _secret(name: str) -> str | None:
        return os.getenv(name) or env(name)

    live = settings.live
    api_key = _secret(live.api_key_env or DEFAULT_KEY_ENV)
    secret_key = _secret(live.secret_key_env or DEFAULT_SECRET_ENV)
    passphrase = _secret(live.passphrase_env or DEFAULT_PASSPHRASE_ENV)
    if not api_key or not secret_key or not passphrase:
        raise BrokerError(
            "missing_api_keys",
            "set OKX_API_KEY, OKX_SECRET_KEY and OKX_PASSPHRASE in the environment",
        )
    client = OkxPrivateClient(
        api_key,
        secret_key,
        passphrase,
        base_url=live.base_url or OKX_BASE_URL,
        simulated=live.environment == "demo",
        transport=transport,
        timeout_s=live.timeout_s,
        clock=clock,
    )
    limits = SafetyLimits.from_config(live)
    path = audit_path
    if path is None:
        raw = Path(live.audit_path or DEFAULT_AUDIT_PATH)
        path = raw if raw.is_absolute() else app_dir() / raw
    broker = LiveBroker(client, limits, audit_path=path, clock=clock)
    broker.restore_day_counters()
    if not limits.dry_run:
        report = broker.reconcile()
        if not report.get("ok"):
            raise BrokerError(
                "reconcile_failed",
                f"the exchange did not answer the startup reconcile: {report.get('error')}",
            )
    return broker
