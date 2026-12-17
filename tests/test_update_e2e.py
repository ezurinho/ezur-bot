"""The update cycle end to end: detect -> digest from SHA256SUMS.txt -> download ->
verify -> install (source and packaged) -> restart is requested.

Regression for "install and restart does nothing":
  * the release asset had no `digest` in the API payload, so install refused;
  * the endpoint answered 409 unless the process was a frozen exe;
  * after install the old process exited with nothing keeping the app alive.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from server import update
from server.autostart import RestartSupervisor


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        return False


def _sums_for(payload: bytes, name: str = "ezur.exe") -> bytes:
    return f"{hashlib.sha256(payload).hexdigest()}  {name}\n".encode()


def test_check_reads_the_digest_from_sha256sums_when_the_asset_has_none(monkeypatch) -> None:
    payload = {
        "tag_name": "v0.1.90",
        "html_url": "https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.90",
        "body": "- fix: the update button works",
        "assets": [
            {"name": "ezur.exe", "size": 3, "browser_download_url": "https://example.test/ezur.exe"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.test/SHA256SUMS.txt"},
        ],
    }
    sums = _sums_for(b"new build")

    def fake_urlopen(request, timeout=0):
        assert str(request.full_url) == "https://example.test/SHA256SUMS.txt"
        return _FakeResponse(sums)

    monkeypatch.setattr(update.urllib.request, "urlopen", fake_urlopen)
    result = update.check("u", "0.1.88", fetch=lambda url, timeout: payload)
    assert result["available"] is True
    assert result["digest"] == "sha256:" + hashlib.sha256(b"new build").hexdigest()
    assert result["asset_url"] == "https://example.test/ezur.exe"


def test_source_install_keeps_the_verified_exe_staged_and_asks_no_child(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old build")
    launched: list[Path] = []

    def fake_download(url: str, path: Path) -> None:
        path.write_bytes(b"new build")

    result = update.install(
        {
            "available": True,
            "latest": "0.1.90",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + hashlib.sha256(b"new build").hexdigest(),
        },
        target,
        download=fake_download,
        launch=launched.append,
        frozen=False,
    )
    assert result["installed"] is True
    assert (tmp_path / "ezur.exe.staged").read_bytes() == b"new build"
    assert target.read_bytes() == b"old build", "a source run keeps its own exe"
    assert launched == [target]
    assert not (tmp_path / "ezur.exe.new").exists()


def test_install_endpoint_works_without_being_a_packaged_exe(client: TestClient, monkeypatch) -> None:
    app_state = client.app.state
    supervisor = RestartSupervisor(lambda: None)
    supervisor.note_heartbeat()
    app_state.supervisor = supervisor

    def fake_check(url: str, current: str, **kwargs):
        return {
            "current": current,
            "latest": "9.9.9",
            "available": True,
            "url": "https://example.test/release",
            "notes": "- short note",
            "local_notes": None,
            "asset_name": "ezur.exe",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + "a" * 64,
            "size": 1,
            "checked_at": None,
            "error": None,
        }

    monkeypatch.setattr(update, "check", fake_check)
    calls: list[dict] = []

    def fake_install(status, target, **kwargs):
        calls.append({"status": status, "target": Path(target)})
        return {"installed": True, "version": "9.9.9", "target": str(target), "staged": None}

    monkeypatch.setattr(update, "install", fake_install)
    response = client.post("/api/update/install")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["installed"] is True and body["version"] == "9.9.9"
    assert calls and calls[0]["target"].name == "ezur.exe"
    # not frozen + supervisor without a server: nothing to stop, no crash
    assert body["restart"] is False


def test_install_endpoint_arms_the_supervisor_restart(client: TestClient, monkeypatch) -> None:
    class _Server:
        should_exit = False

        def run(self) -> None:  # pragma: no cover - stopped before it starts
            while not self.should_exit:
                pass

    supervisor = RestartSupervisor(lambda: _Server())
    client.app.state.supervisor = supervisor
    # simulate a live server generation without threads
    server = _Server()
    supervisor._server = server  # type: ignore[attr-defined]

    monkeypatch.setattr(
        update,
        "check",
        lambda url, current, **kw: {
            "current": current,
            "latest": "9.9.9",
            "available": True,
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + "a" * 64,
            "notes": None,
            "local_notes": None,
            "error": None,
        },
    )
    monkeypatch.setattr(update, "install", lambda status, target, **kw: {"installed": True, "version": "9.9.9", "target": str(target), "staged": None})
    response = client.post("/api/update/install")
    assert response.status_code == 200
    assert response.json()["restart"] is True
    assert server.should_exit is True, "the supervisor was told to stop the current server"


def test_autostart_and_restart_endpoints(client: TestClient) -> None:
    status = client.get("/api/autostart")
    assert status.status_code == 200
    payload = status.json()
    assert set(payload) >= {"supported", "enabled", "command", "expected"}
    assert "run.py" in payload["expected"] or payload["expected"].endswith("--no-window")
    restart = client.get("/api/restart").json()
    assert set(restart) == {"running", "restarts", "crashes", "last_error"}


def test_health_notes_a_heartbeat(client: TestClient) -> None:
    supervisor = RestartSupervisor(lambda: None)
    client.app.state.supervisor = supervisor
    assert supervisor.last_heartbeat == 0.0
    client.get("/api/health")
    assert supervisor.last_heartbeat > 0.0
