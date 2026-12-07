"""Dead-man heartbeat: a network failure does not block or knock down the guard."""

from __future__ import annotations

import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from server.deadman import DeadmanHeartbeat


def _heartbeat(transport, **kwargs) -> DeadmanHeartbeat:
    options = {"interval_s": 60.0, "timeout_s": 1.0, "transport": transport}
    options.update(kwargs)
    return DeadmanHeartbeat("https://hc-ping.test/token-secreto", **options)


def test_url_tiene_que_ser_http_o_https():
    for url in ("", "ftp://example.test/x", "https://", "sin-esquema"):
        with pytest.raises(ValueError):
            DeadmanHeartbeat(url)


def test_el_intervalo_no_puede_ser_cero():
    with pytest.raises(ValueError):
        DeadmanHeartbeat("https://hc-ping.test/token", interval_s=0)
    with pytest.raises(ValueError):
        DeadmanHeartbeat("https://hc-ping.test/token", interval_s=4.9)


def test_un_2xx_cuenta_como_entrega():
    calls: list[str] = []

    def transport(url: str) -> int:
        calls.append(url)
        return 204

    heartbeat = _heartbeat(transport)

    assert heartbeat.send_once() is True
    assert calls == ["https://hc-ping.test/token-secreto"]
    assert heartbeat.snapshot()["sent"] == 1
    assert heartbeat.snapshot()["failed"] == 0
    assert heartbeat.snapshot()["last_status"] == 204


def test_un_http_no_2xx_no_se_traga_y_no_filtra_la_url():
    heartbeat = _heartbeat(lambda _url: 503)

    assert heartbeat.send_once() is False
    snapshot = heartbeat.snapshot()
    assert snapshot["failed"] == 1
    assert snapshot["last_error"] == "HTTP 503"
    assert "token-secreto" not in str(snapshot)


def test_un_error_de_red_se_cuenta_sin_levantar():
    def transport(_url: str) -> int:
        raise TimeoutError("agotado")

    heartbeat = _heartbeat(transport)

    assert heartbeat.send_once() is False
    assert heartbeat.snapshot()["last_error"] == "timeout"
    assert heartbeat.snapshot()["attempts"] == 1


def test_el_hilo_envia_al_arrancar_y_se_detiene():
    called = threading.Event()

    def transport(_url: str) -> int:
        called.set()
        return 200

    heartbeat = _heartbeat(transport, interval_s=60.0)
    assert heartbeat.start() is True
    try:
        assert called.wait(timeout=2)
        assert heartbeat.running is True
        assert heartbeat.snapshot()["sent"] >= 1
    finally:
        heartbeat.stop()
    assert heartbeat.running is False


def test_los_fallos_se_registran_en_la_transicion_no_en_cada_intento(caplog):
    heartbeat = _heartbeat(lambda _url: 500)
    caplog.set_level(logging.WARNING, logger="server.deadman")

    assert heartbeat.send_once() is False
    assert heartbeat.send_once() is False
    assert heartbeat.send_once() is False

    warnings = [record for record in caplog.records if record.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert "HTTP 500" in warnings[0].getMessage()


def test_la_vuelta_a_2xx_registra_la_recuperacion(caplog):
    responses = iter([500, 200])

    def transport(_url: str) -> int:
        return next(responses)

    heartbeat = _heartbeat(transport)
    caplog.set_level(logging.INFO, logger="server.deadman")

    assert heartbeat.send_once() is False
    assert heartbeat.send_once() is True

    messages = [record.getMessage() for record in caplog.records]
    assert any("failed" in message for message in messages)
    assert any("recuperado" in message for message in messages)


def test_el_transporte_real_hace_un_get_al_endpoint():
    received: list[tuple[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - nombre impuesto por http.server
            received.append((self.command, self.path))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        heartbeat = DeadmanHeartbeat(
            f"http://127.0.0.1:{server.server_address[1]}/token-secreto",
            interval_s=60.0,
            timeout_s=1.0,
        )
        assert heartbeat.send_once() is True
        assert received == [("GET", "/token-secreto")]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_el_snapshot_no_expone_la_url():
    heartbeat = _heartbeat(lambda _url: 200)
    heartbeat.send_once()
    snapshot = heartbeat.snapshot()
    assert "https://hc-ping.test/token-secreto" not in str(snapshot)
