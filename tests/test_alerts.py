"""Out-of-band alerts: queue does not block, drops are counted."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import equity
from server.alerts import Alert, WebhookNotifier, build_notifier
from server.config import AlertsConfig, Settings
from server.db import Store
from server.engine import TradingEngine
from server.main import create_app
from server.market.feed import SimulatedFeed
from server.models import Position, SessionInfo, TradeRecord
from server.strategy.null_strategy import NullStrategy


class Capture:
    def __init__(self, fail_times: int = 0) -> None:
        self.sent: list[dict] = []
        self.fail_times = fail_times
        self.attempts = 0

    def __call__(self, payload: dict) -> None:
        self.attempts += 1
        if self.attempts <= self.fail_times:
            raise OSError("webhook down")
        self.sent.append(payload)


def _notifier(transport, **kwargs) -> WebhookNotifier:
    options = {
        "min_level": "warn",
        "dedupe_window_s": 0.0,
        "retry_backoff_s": 0.0,
        "max_retries": 1,
        "transport": transport,
    }
    options.update(kwargs)
    return WebhookNotifier("http://example.test/hook", **options)


def _drain(notifier: WebhookNotifier, timeout: float = 2.0) -> None:
    deadline = time.monotonic() + timeout
    while notifier.stats["queued"] > notifier.stats["sent"] + notifier.stats["failed"]:
        if time.monotonic() > deadline:
            break
        time.sleep(0.01)


def test_disabled_notifier_never_starts_a_thread():
    notifier = WebhookNotifier(None)
    assert notifier.enabled is False
    assert notifier.enqueue("error", "risk", "parada") is False
    assert notifier._thread is None


def test_only_levels_at_or_above_the_threshold_are_queued():
    capture = Capture()
    notifier = _notifier(capture)
    try:
        assert notifier.enqueue("info", "engine", "engine started") is False
        assert notifier.stats["filtered"] == 1
        assert notifier.enqueue("warn", "risk", "emergency stop on") is True
        _drain(notifier)
        assert [item["message"] for item in capture.sent] == [
            "emergency stop on"
        ]
    finally:
        notifier.close()


def test_forced_info_alerts_bypass_min_level_but_not_the_switch():
    capture = Capture()
    notifier = _notifier(capture)
    try:
        assert notifier.enqueue("info", "position", "Open position", force=True) is True
        _drain(notifier)
        assert capture.sent[0]["category"] == "position"
        assert notifier.stats["filtered"] == 0
    finally:
        notifier.close()

    disabled = WebhookNotifier(None, transport=capture, dedupe_window_s=0.0)
    assert disabled.enqueue("info", "position", "sin webhook", force=True) is False


def test_payload_has_a_stable_shape():
    alert = Alert("warn", "risk", "limit reached", {"daily_trades": 3})
    payload = alert.payload()
    assert set(payload) == {"source", "level", "category", "message", "meta", "ts"}
    assert payload["source"] == "ezur"
    assert payload["meta"]["daily_trades"] == 3


def test_identical_messages_are_sent_once_inside_the_window():
    capture = Capture()
    notifier = _notifier(capture, dedupe_window_s=60.0)
    try:
        for _ in range(5):
            notifier.enqueue("warn", "risk", "bloqueado: max_trades_reached")
        _drain(notifier)
        assert len(capture.sent) == 1
        assert notifier.stats["deduped"] == 4
    finally:
        notifier.close()


def test_dedupe_window_expires():
    capture = Capture()
    now = [0.0]
    notifier = _notifier(capture, dedupe_window_s=10.0, clock=lambda: now[0])
    try:
        notifier.enqueue("warn", "risk", "repetido")
        now[0] = 11.0
        notifier.enqueue("warn", "risk", "repetido")
        _drain(notifier)
        assert len(capture.sent) == 2
    finally:
        notifier.close()


def test_failures_are_counted_not_raised():
    capture = Capture(fail_times=10)
    failures: list[str] = []
    notifier = _notifier(capture, on_failure=failures.append, max_retries=2)
    try:
        notifier.enqueue("error", "execution", "rejected order")
        _drain(notifier)
        assert notifier.stats["failed"] == 1
        assert notifier.stats["sent"] == 0
        assert failures and "not delivered" in failures[-1]
        assert capture.attempts == 2
    finally:
        notifier.close()


def test_retry_succeeds_on_the_second_attempt():
    capture = Capture(fail_times=1)
    notifier = _notifier(capture, max_retries=3)
    try:
        notifier.enqueue("error", "execution", "reintento")
        _drain(notifier)
        assert notifier.stats["sent"] == 1
        assert notifier.stats["failed"] == 0
    finally:
        notifier.close()


def test_full_queue_drops_and_counts():
    capture = Capture()
    notifier = _notifier(capture, queue_size=1)
    # No worker: the queue is a plain buffer, so the second alert has nowhere to go.
    notifier._start = lambda: None  # type: ignore[method-assign]
    notifier._queue.put_nowait(Alert("warn", "x", "ocupa la cola"))
    assert notifier.enqueue("warn", "y", "no cabe") is False
    assert notifier.stats["dropped"] == 1


def test_close_counts_pending_alerts_as_dropped():
    notifier = _notifier(Capture())
    notifier._queue.put_nowait(Alert("warn", "x", "pendiente"))
    notifier.close()
    assert notifier.stats["dropped"] == 1


def test_snapshot_reports_the_configuration_and_counters():
    notifier = _notifier(Capture())
    info = notifier.snapshot()
    assert info["enabled"] is True
    assert info["url_configured"] is True
    assert info["min_level"] == "warn"
    assert info["queued"] == 0


def test_invalid_min_level_is_rejected():
    with pytest.raises(ValueError):
        WebhookNotifier("http://example.test", min_level="loud")


# --- wiring ---------------------------------------------------------------
def test_build_notifier_honours_the_config_and_the_env_override():
    assert build_notifier(AlertsConfig()) is None
    from_config = build_notifier(AlertsConfig(enabled=True, webhook_url="http://a.test"))
    assert from_config is not None and from_config.url == "http://a.test"
    assert from_config.channel == "dual"
    assert from_config.local_path == Path("data/alerts.jsonl")
    from_env = build_notifier(AlertsConfig(), url_override="http://b.test")
    assert from_env is not None and from_env.url == "http://b.test"
    assert from_env.channel == "dual"


def test_enabled_without_url_falls_back_to_the_local_file(tmp_path: Path):
    path = tmp_path / "alerts.jsonl"
    notifier = build_notifier(
        AlertsConfig(enabled=True, file_path=str(path), desktop_toast=False)
    )
    assert notifier is not None
    assert notifier.enabled is True
    assert notifier.channel == "file"
    assert notifier.url is None
    try:
        assert notifier.enqueue(
            "info", "position", "Open position: long BTC", force=True
        ) is True
        _drain(notifier)
        records = [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]
        assert records[0]["message"] == "Open position: long BTC"
        assert records[0]["source"] == "ezur"
        assert records[0]["ts_iso"].endswith("+00:00")
    finally:
        notifier.close()


def test_forced_webhook_without_url_keeps_the_local_file(tmp_path: Path):
    notifier = build_notifier(
        AlertsConfig(
            enabled=True,
            channel="webhook",
            file_path=str(tmp_path / "alerts.jsonl"),
            desktop_toast=False,
        )
    )
    assert notifier is not None
    assert notifier.channel == "file"
    assert notifier.url is None
    notifier.close()


def test_channel_file_suppresses_a_configured_webhook(tmp_path: Path):
    notifier = build_notifier(
        AlertsConfig(
            enabled=True,
            channel="file",
            webhook_url="http://example.test/hook",
            file_path=str(tmp_path / "alerts.jsonl"),
            desktop_toast=False,
        )
    )
    assert notifier is not None
    assert notifier.channel == "file"
    assert notifier.url is None
    notifier.close()


def test_dual_delivery_writes_the_file_and_posts_the_webhook(tmp_path: Path):
    capture = Capture()
    path = tmp_path / "alerts.jsonl"
    notifier = WebhookNotifier(
        "http://example.test/hook",
        local_path=path,
        transport=capture,
        desktop_toast=False,
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
        max_retries=1,
    )
    try:
        assert notifier.channel == "dual"
        assert notifier.enqueue("error", "risk", "emergency stop") is True
        _drain(notifier)
        records = [
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]
        assert records[0]["message"] == "emergency stop"
        assert [item["message"] for item in capture.sent] == ["emergency stop"]
        assert notifier.stats["sent"] == 1
        assert notifier.stats["local_sent"] == 1
        assert notifier.stats["webhook_sent"] == 1
    finally:
        notifier.close()


def test_a_webhook_failure_does_not_lose_the_local_record(tmp_path: Path):
    capture = Capture(fail_times=10)
    path = tmp_path / "alerts.jsonl"
    notifier = WebhookNotifier(
        "http://example.test/hook",
        local_path=path,
        transport=capture,
        desktop_toast=False,
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
        max_retries=1,
    )
    try:
        assert notifier.enqueue("error", "risk", "emergency stop") is True
        _drain(notifier)
        assert "emergency stop" in path.read_text(encoding="utf-8")
        assert notifier.stats["sent"] == 1
        # The alert was saved, but the webhook failed: it is a partial delivery.
        assert notifier.stats["failed"] == 1
        assert notifier.stats["webhook_failed"] == 1
    finally:
        notifier.close()


def test_a_local_failure_does_not_prevent_the_webhook(tmp_path: Path):
    # A file where the parent directory should go: creating the JSONL fails
    # really, without depending on special machine permissions.
    blocked_parent = tmp_path / "not-a-directory"
    blocked_parent.write_text("ocupado", encoding="utf-8")
    capture = Capture()
    notifier = WebhookNotifier(
        "http://example.test/hook",
        local_path=blocked_parent / "alerts.jsonl",
        transport=capture,
        desktop_toast=False,
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
        max_retries=1,
    )
    try:
        assert notifier.channel == "dual"
        assert notifier.enqueue("error", "risk", "emergency stop") is True
        _drain(notifier)
        assert [item["message"] for item in capture.sent] == ["emergency stop"]
        assert notifier.stats["sent"] == 1
        assert notifier.stats["failed"] == 1
        assert notifier.stats["local_sent"] == 0
        assert notifier.stats["local_failed"] == 1
        assert notifier.stats["webhook_sent"] == 1
    finally:
        notifier.close()


def test_system_and_feed_transitions_bypass_dedupe():
    capture = Capture()
    notifier = _notifier(capture, dedupe_window_s=60.0)
    try:
        for category in ("system", "feed"):
            for _ in range(2):
                assert notifier.enqueue("warn", category, "same transition") is True
        assert notifier.enqueue("warn", "risk", "repetido") is True
        assert notifier.enqueue("warn", "risk", "repetido") is False
        _drain(notifier)
        assert len(capture.sent) == 5
        assert notifier.stats["deduped"] == 1
    finally:
        notifier.close()


def test_a_broken_desktop_toast_does_not_lose_the_file(tmp_path: Path):
    path = tmp_path / "alerts.jsonl"

    def boom(title: str, message: str) -> None:
        raise OSError("no interactive session")

    notifier = WebhookNotifier(
        None,
        local_path=path,
        desktop_toast=True,
        toast_fn=boom,
        dedupe_window_s=0.0,
        retry_backoff_s=0.0,
    )
    try:
        assert notifier.enqueue("error", "risk", "emergency stop", force=True)
        _drain(notifier)
        assert notifier.stats["sent"] == 1
        assert "emergency stop" in path.read_text(encoding="utf-8")
    finally:
        notifier.close()


def test_engine_forwarded_events_reach_the_notifier(tmp_path: Path):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "alerts.db")
    engine = TradingEngine(
        Settings(),
        store,
        feed=SimulatedFeed("2026-01-05", ["AAA"]),
        strategy=NullStrategy(),
        notifier=notifier,
    )
    try:
        engine._event("debug", "engine", "noise")
        engine.emergency_on()
        _drain(notifier)
        assert [item["category"] for item in capture.sent] == ["risk"]
        assert "emergency stop" in capture.sent[0]["message"]
    finally:
        notifier.close()
        store.close()


def test_alerts_endpoint_says_off_and_explains_why(tmp_path: Path):
    app = create_app(config_path=tmp_path / "config.json", db_path=tmp_path / "t.db")
    with TestClient(app) as client:
        body = client.get("/api/alerts").json()
    assert body["enabled"] is False
    assert body["config_enabled"] is False
    assert "webhook" in body["reason"]


def test_alerts_test_endpoint_delivers_to_the_local_file(tmp_path: Path):
    path = tmp_path / "alerts.jsonl"
    config = tmp_path / "config.json"
    config.write_text(
        Settings(
            auto_start=False,
            alerts=AlertsConfig(
                enabled=True, file_path=str(path), desktop_toast=False
            ),
        ).model_dump_json(),
        encoding="utf-8",
    )
    app = create_app(config_path=config, db_path=tmp_path / "local.db")

    with TestClient(app) as client:
        body = client.post("/api/alerts/test").json()
        status = client.get("/api/alerts").json()

    assert body["sent"] is True
    assert status["enabled"] is True
    assert status["channel"] == "file"
    assert status["file_path"] == str(path)
    records = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
    ]
    assert records[0]["category"] == "test"


def test_alerts_endpoint_reports_counters_when_configured(tmp_path: Path):
    config = tmp_path / "config.json"
    settings = Settings()
    settings.alerts = AlertsConfig(
        enabled=True, webhook_url="http://example.test/hook", min_level="error"
    )
    config.write_text(settings.model_dump_json(), encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "t.db")
    app.state.notifier = _notifier(Capture())
    with TestClient(app) as client:
        body = client.get("/api/alerts").json()
    assert body["enabled"] is True
    assert body["url_configured"] is True


def test_webhook_posts_json_over_a_real_socket():
    """One loopback round trip: the payload really is JSON on the wire."""
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    received: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802 - nombre impuesto por http.server
            length = int(self.headers["Content-Length"])
            received.append(json.loads(self.rfile.read(length).decode("utf-8")))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    notifier = WebhookNotifier(
        f"http://127.0.0.1:{server.server_address[1]}/hook", dedupe_window_s=0.0
    )
    try:
        notifier.enqueue("error", "risk", "emergency stop on", {"mode": "paper"})
        _drain(notifier)
        assert notifier.stats["sent"] == 1
        assert received[0]["message"] == "emergency stop on"
        assert received[0]["meta"]["mode"] == "paper"
    finally:
        notifier.close()
        server.shutdown()
        server.server_close()


def test_send_now_delivers_on_the_calling_thread():
    capture = Capture()
    notifier = _notifier(capture)

    result = notifier.send_now("warn", "test", "test from UI")

    assert result["sent"] is True
    assert result["reason"] is None
    assert capture.sent[0]["category"] == "test"
    assert result["stats"]["sent"] == 1
    notifier.close()


def test_send_now_reports_failure_instead_of_lying():
    capture = Capture(fail_times=5)
    notifier = _notifier(capture, max_retries=1)

    result = notifier.send_now("warn", "test", "prueba")

    assert result["sent"] is False
    assert "webhook" in result["reason"]
    assert result["stats"]["failed"] == 1
    notifier.close()


def test_send_now_bypasses_min_level_but_not_the_switch():
    capture = Capture()
    notifier = _notifier(capture, min_level="warn")
    assert notifier.send_now("info", "test", "explicit info")["sent"] is True

    disabled = WebhookNotifier(None, transport=capture, dedupe_window_s=0.0)
    result = disabled.send_now("warn", "test", "sin webhook")
    assert result["sent"] is False
    assert "disabled" in result["reason"]
    notifier.close()


def test_alerts_test_endpoint_without_webhook_is_explicit(tmp_path: Path):
    app = create_app(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "alerts.db",
    )
    with TestClient(app) as client:
        body = client.post("/api/alerts/test").json()

    assert body["sent"] is False
    assert "disabled" in body["reason"]
    assert body["config_enabled"] is False


def test_alert_reasons_are_english(tmp_path: Path):
    app = create_app(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "alerts.db",
    )
    with TestClient(app) as client:
        body = client.post("/api/alerts/test").json()

    reason = body["reason"].lower()
    assert "disabled" in reason
    assert "alertas" not in reason


def test_alerts_test_endpoint_delivers_when_configured(tmp_path: Path, monkeypatch):
    capture = Capture()
    config = tmp_path / "config.json"
    config.write_text(
        Settings(
            auto_start=False,
            alerts=AlertsConfig(enabled=True, webhook_url="http://example.test/hook"),
        ).model_dump_json(),
        encoding="utf-8",
    )
    fake = _notifier(capture)
    monkeypatch.setattr("server.main.build_notifier", lambda *args, **kwargs: fake)
    app = create_app(config_path=config, db_path=tmp_path / "alerts.db")

    with TestClient(app) as client:
        body = client.post("/api/alerts/test").json()

    assert body["sent"] is True
    assert capture.sent[0]["source"] == "ezur"


def test_enabling_alerts_via_config_rebuilds_the_notifier(tmp_path: Path, monkeypatch):
    capture = Capture()
    fake = _notifier(capture)
    calls: list[object] = []

    def builder(config, **kwargs):
        calls.append(config)
        return fake

    monkeypatch.setattr("server.alerts.build_notifier", builder)
    app = create_app(
        config_path=tmp_path / "config.json",
        db_path=tmp_path / "config-alerts.db",
    )
    with TestClient(app) as client:
        before = client.get("/api/alerts").json()
        assert before["enabled"] is False

        client.put(
            "/api/config",
            json={
                "patch": {
                    "alerts": {
                        "enabled": True,
                        "webhook_url": "http://example.test/hook",
                        "min_level": "warn",
                    }
                }
            },
        )
        after = client.get("/api/alerts").json()
        assert after["enabled"] is True

        sent = client.post("/api/alerts/test").json()
        assert sent["sent"] is True

    assert calls  # change rebuilt notifier
    assert capture.sent[0]["category"] == "test"


# --- lifecycle alerts ------------------------------------------------------
def test_position_open_and_close_alert_even_with_warn_threshold(tmp_path: Path):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "positions.db")
    settings = Settings()
    engine = TradingEngine(settings, store, feed=None, strategy=NullStrategy(), notifier=notifier)
    opened = datetime(2026, 1, 14, 10, 0, tzinfo=timezone.utc)
    position = Position(
        symbol=settings.instruments.primary,
        side="long",
        units=5,
        entry_price=100.0,
        stop_price=99.0,
        target_price=102.0,
        opened_ts=opened,
    )
    trade = TradeRecord(
        symbol=settings.instruments.primary,
        side="long",
        units=5,
        entry_price=100.0,
        exit_price=102.0,
        stop_price=99.0,
        target_price=102.0,
        opened_ts=opened,
        closed_ts=opened + timedelta(minutes=15),
        pnl_gross=10.0,
        pnl_net=10.0,
        r_multiple=1.0,
        exit_reason="target",
    )
    try:
        engine.execution.position = position
        engine._notify_position_open()
        engine._on_trade_closed(trade)
        _drain(notifier)

        assert [item["category"] for item in capture.sent] == ["position", "position"]
        assert "Open position" in capture.sent[0]["message"]
        assert "Stop 99.00" in capture.sent[0]["message"]
        assert "Closed position" in capture.sent[1]["message"]
        assert "P&L neto +10.00" in capture.sent[1]["message"]
    finally:
        notifier.close()
        store.close()


def test_backfill_going_back_a_session_does_not_send_a_summary(tmp_path: Path):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "backfill.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    current = SessionInfo(
        id="2026-01-15:CRYPTO24",
        is_open=True,
        open_ts=datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 16, 0, 0, tzinfo=timezone.utc),
        phase="open",
    )
    older = SessionInfo(
        id="2026-01-14:CRYPTO24",
        open_ts=datetime(2026, 1, 14, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc),
        phase="closed",
    )
    engine.state.session = current
    try:
        engine._on_new_session(older)
        _drain(notifier)

        assert capture.sent == []
        assert store.kv_get("daily_summary:2026-01-15:CRYPTO24") is None
    finally:
        notifier.close()
        store.close()


def test_daily_summary_is_sent_once_per_session(tmp_path: Path):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "daily.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    start = datetime(2026, 1, 14, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 1, 14, 23, 59, tzinfo=timezone.utc)
    previous = SessionInfo(
        id="2026-01-14:CRYPTO24",
        open_ts=start,
        close_ts=end,
        phase="closed",
    )
    current = SessionInfo(
        id="2026-01-15:CRYPTO24",
        is_open=True,
        open_ts=end,
        close_ts=end + timedelta(days=1),
        phase="open",
    )
    for signal_key, pnl in (("a", 10.0), ("b", -4.5)):
        store.insert_trade(
            TradeRecord(
                symbol=engine.settings.instruments.primary,
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=100.0 + pnl,
                opened_ts=start + timedelta(hours=10),
                closed_ts=start + timedelta(hours=11),
                pnl_gross=pnl,
                pnl_net=pnl,
                signal_key=signal_key,
            )
        )
    engine.state.session = previous
    engine.state.equity = 25_005.5
    try:
        engine._on_new_session(current)
        _drain(notifier)

        assert len(capture.sent) == 1
        payload = capture.sent[0]
        assert payload["category"] == "daily"
        assert "Daily summary 2026-01-14:CRYPTO24" in payload["message"]
        assert "2 cerradas (1 ganadoras, 1 perdedoras)" in payload["message"]
        assert "P&L +5.50" in payload["message"]
        assert "equity 25005.50" in payload["message"]
        assert store.kv_get("daily_summary:2026-01-14:CRYPTO24") is True

        # A reboot that rebuilds the same session change does not repeat the warning.
        engine._send_daily_summary(previous)
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


def test_daily_summary_names_the_best_and_worst_trade(tmp_path: Path):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "daily-extremes.db")
    engine = TradingEngine(Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier)
    start = datetime(2026, 2, 3, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 2, 3, 23, 59, tzinfo=timezone.utc)
    previous = SessionInfo(
        id="2026-02-03:CRYPTO24",
        open_ts=start,
        close_ts=end,
        phase="closed",
    )
    current = SessionInfo(
        id="2026-02-04:CRYPTO24",
        is_open=True,
        open_ts=end,
        close_ts=end + timedelta(days=1),
        phase="open",
    )
    for signal_key, pnl in (("a", 10.0), ("b", -4.5), ("c", 2.5)):
        store.insert_trade(
            TradeRecord(
                symbol=engine.settings.instruments.primary,
                side="long",
                units=1,
                entry_price=100.0,
                exit_price=100.0 + pnl,
                opened_ts=start + timedelta(hours=10),
                closed_ts=start + timedelta(hours=11),
                pnl_gross=pnl,
                pnl_net=pnl,
                signal_key=signal_key,
            )
        )
    engine.state.session = previous
    try:
        engine._on_new_session(current)
        _drain(notifier)

        assert len(capture.sent) == 1
        payload = capture.sent[0]
        assert "3 cerradas (2 ganadoras, 1 perdedoras)" in payload["message"]
        assert "P&L +8.00, mejor +10.00, peor -4.50" in payload["message"]
        assert payload["meta"]["best"] == pytest.approx(10.0)
        assert payload["meta"]["worst"] == pytest.approx(-4.5)
    finally:
        notifier.close()
        store.close()


def test_start_sends_the_previous_session_summary_once(tmp_path: Path, monkeypatch):
    """If the process was turned off at the time of the change, the summary appears at startup."""
    now = datetime(2026, 1, 14, 15, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("server.engine.now_utc", lambda: now)
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "rollover.db")
    previous = SessionInfo(
        id="2026-01-13:RTH",
        open_ts=datetime(2026, 1, 13, 14, 30, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 13, 21, 0, tzinfo=timezone.utc),
        phase="closed",
    )
    store.kv_set("last_session", previous.model_dump(mode="json"))
    store.insert_trade(
        TradeRecord(
            symbol="PRIMARY",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=110.0,
            opened_ts=datetime(2026, 1, 13, 15, 0, tzinfo=timezone.utc),
            closed_ts=datetime(2026, 1, 13, 16, 0, tzinfo=timezone.utc),
            pnl_gross=10.0,
            pnl_net=10.0,
            signal_key="ayer",
        )
    )
    # A book with no curve or state is not a new base: rebuild it first, as the
    # operator would, so the startup audit has something to compare against.
    equity.apply(
        store.path,
        Settings().risk.initial_capital,
        backup_dir=tmp_path / "copias",
    )
    engine = TradingEngine(
        Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
    )
    try:
        engine.start()
        _drain(notifier)

        assert [item["category"] for item in capture.sent] == ["daily"]
        assert "Daily summary 2026-01-13:RTH" in capture.sent[0]["message"]
        assert "1 cerradas (1 ganadoras, 0 perdedoras)" in capture.sent[0]["message"]
        assert store.kv_get("daily_summary:2026-01-13:RTH") is True
        assert store.kv_get("last_session")["id"] == "2026-01-14:RTH"

        # Repeating the boot in the same process does not send it again.
        engine._catch_up_daily_summary()
        _drain(notifier)
        assert len(capture.sent) == 1

        # Neither is a new process: the flag and the saved session prevent it.
        restarted = TradingEngine(
            Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
        )
        restarted._catch_up_daily_summary()
        _drain(notifier)
        assert len(capture.sent) == 1
    finally:
        notifier.close()
        store.close()


def test_start_rebuilds_the_previous_session_from_the_stored_id(
    tmp_path: Path, monkeypatch
):
    """Bases before ``last_session`` do not lose the pending summary."""
    now = datetime(2026, 1, 14, 15, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("server.engine.now_utc", lambda: now)
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "rollover-id.db")
    store.kv_set("session_id", "2026-01-13:RTH")
    engine = TradingEngine(
        Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
    )
    try:
        engine.start()
        _drain(notifier)

        assert [item["category"] for item in capture.sent] == ["daily"]
        assert "Daily summary 2026-01-13:RTH" in capture.sent[0]["message"]
        assert store.kv_get("last_session")["id"] == "2026-01-14:RTH"
    finally:
        notifier.close()
        store.close()


def test_backfill_does_not_summarize_sessions_before_the_start(tmp_path: Path):
    """Backfill can cross old sessions; Only what closes later is notified."""
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "backfill-start.db")
    engine = TradingEngine(
        Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
    )
    engine._summaries_from = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    engine.state.session = SessionInfo(
        id="2026-01-14:CRYPTO24",
        open_ts=datetime(2026, 1, 14, 0, 0, tzinfo=timezone.utc),
        close_ts=datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc),
        phase="closed",
    )
    try:
        engine._on_new_session(
            SessionInfo(
                id="2026-01-15:CRYPTO24",
                is_open=True,
                open_ts=datetime(2026, 1, 15, 0, 0, tzinfo=timezone.utc),
                close_ts=datetime(2026, 1, 16, 0, 0, tzinfo=timezone.utc),
                phase="open",
            )
        )
        _drain(notifier)

        assert capture.sent == []
    finally:
        notifier.close()
        store.close()


def test_las_transiciones_del_feed_avisan_una_sola_vez(tmp_path: Path, monkeypatch):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "feed.db")
    engine = TradingEngine(
        Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
    )
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("server.engine.now_utc", lambda: now)
    engine.state.provider = "okx"
    engine.state.last_bar_ts = now
    try:
        engine._check_live_freshness()  # baseline: ok
        engine.state.last_bar_ts = now - timedelta(minutes=5)
        engine._check_live_freshness()  # degradado
        engine._check_live_freshness()  # no repite
        _drain(notifier)
        assert len(capture.sent) == 1

        engine.state.last_bar_ts = now - timedelta(minutes=20)
        engine._check_live_freshness()  # obsoleto
        engine.state.last_bar_ts = now
        engine._check_live_freshness()  # recuperado
        engine._check_live_freshness()  # no repite
        _drain(notifier)

        assert [item["category"] for item in capture.sent] == ["feed", "feed", "feed"]
        assert [item["level"] for item in capture.sent] == ["warn", "error", "info"]
        assert "delayed" in capture.sent[0]["message"]
        assert "outdated" in capture.sent[1]["message"]
        assert "recovered" in capture.sent[2]["message"]
        assert capture.sent[2]["meta"]["previous"] == "stale"
    finally:
        notifier.close()
        store.close()


def test_una_linea_base_degradada_no_genera_un_falso_aviso_de_recuperacion(
    tmp_path: Path, monkeypatch
):
    capture = Capture()
    notifier = _notifier(capture)
    store = Store(tmp_path / "feed-baseline.db")
    engine = TradingEngine(
        Settings(), store, feed=None, strategy=NullStrategy(), notifier=notifier
    )
    now = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr("server.engine.now_utc", lambda: now)
    engine.state.provider = "okx"
    engine.state.last_bar_ts = now - timedelta(minutes=5)
    try:
        engine._check_live_freshness()  # degraded baseline: no warning
        engine.state.last_bar_ts = now
        engine._check_live_freshness()  # unannounced recovery: no warning
        _drain(notifier)
        assert capture.sent == []
    finally:
        notifier.close()
        store.close()
