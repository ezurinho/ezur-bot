"""The asset download survives drops, honours Range resume and rejects short bodies."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from server import update

BODY = b"0123456789" * 4000  # 40 kB


class _Server:
    """A tiny file server whose behaviour is scripted per request."""

    def __init__(self, plan: list[str]) -> None:
        # plan items: "ok" (200 full), "half" (200, half then close),
        # "range" (206 of what is missing), "500", "short" (promise more than sent)
        self.plan = list(plan)
        self.requests: list[dict[str, object]] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args: object) -> None:  # noqa: D401 - silence
                return

            def do_GET(self) -> None:  # noqa: N802 - stdlib naming
                mode = outer.plan.pop(0) if outer.plan else "ok"
                range_header = self.headers.get("Range")
                start = 0
                if range_header and range_header.startswith("bytes="):
                    start = int(range_header[6:].split("-")[0])
                outer.requests.append({"mode": mode, "range": range_header, "start": start})
                if mode == "500":
                    self.send_response(500)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                remaining = BODY[start:]
                if mode == "range":
                    if range_header:
                        self.send_response(206)
                        self.send_header("Content-Range", f"bytes {start}-{len(BODY) - 1}/{len(BODY)}")
                    else:
                        self.send_response(200)
                    self.send_header("Content-Length", str(len(remaining)))
                    self.end_headers()
                    self.wfile.write(remaining)
                    return
                # "ok", "half", "short": always answer 200 with the full length.
                self.send_response(200)
                self.send_header("Content-Length", str(len(BODY)))
                self.end_headers()
                if mode == "half":
                    self.wfile.write(BODY[: len(BODY) // 2])
                    self.wfile.flush()
                    self.close_connection = True
                    try:
                        self.connection.shutdown(2)
                    except OSError:
                        pass
                    return
                if mode == "short":
                    self.wfile.write(BODY[:100])
                    return
                self.wfile.write(BODY)

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/ezur.exe"

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def _serve(plan: list[str]):
    server = _Server(plan)
    return server


def test_a_dropped_connection_resumes_with_range_and_keeps_the_bytes(tmp_path: Path) -> None:
    server = _serve(["half", "range"])
    try:
        target = tmp_path / "ezur.exe.new"
        update.download(server.url, target, timeout=5.0, retry_delay=0.01)
    finally:
        server.close()
    assert target.read_bytes() == BODY
    assert server.requests[0]["range"] is None
    assert server.requests[1]["range"] == f"bytes={len(BODY) // 2}-"


def test_a_server_that_ignores_range_rewrites_from_zero(tmp_path: Path) -> None:
    server = _serve(["half", "ok"])
    try:
        target = tmp_path / "ezur.exe.new"
        update.download(server.url, target, timeout=5.0, retry_delay=0.01)
    finally:
        server.close()
    assert target.read_bytes() == BODY
    assert server.requests[1]["range"] == f"bytes={len(BODY) // 2}-"


def test_an_http_500_is_retried(tmp_path: Path) -> None:
    server = _serve(["500", "500", "ok"])
    try:
        target = tmp_path / "ezur.exe.new"
        update.download(server.url, target, timeout=5.0, retry_delay=0.01)
    finally:
        server.close()
    assert target.read_bytes() == BODY
    assert [item["mode"] for item in server.requests] == ["500", "500", "ok"]


def test_a_short_body_is_an_error_not_a_truncated_file(tmp_path: Path) -> None:
    server = _serve(["short", "short", "short"])
    try:
        target = tmp_path / "ezur.exe.new"
        with pytest.raises(OSError):
            update.download(server.url, target, timeout=5.0, attempts=3, retry_delay=0.01)
    finally:
        server.close()
    assert target.stat().st_size != len(BODY)
