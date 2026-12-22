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


def test_check_reads_the_digest_from_signed_sha256sums_when_the_asset_has_none() -> None:
    from server.update_sig import public_key, sign

    seed = b"" * 32
    key_hex = public_key(seed).hex()
    payload = {
        "tag_name": "v0.1.90",
        "html_url": "https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.90",
        "body": "- fix: the update button works",
        "assets": [
            {"name": "ezur.exe", "size": 3, "browser_download_url": "https://example.test/ezur.exe"},
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.test/SHA256SUMS.txt"},
            {"name": "SHA256SUMS.txt.sig", "browser_download_url": "https://example.test/SHA256SUMS.txt.sig"},
        ],
    }
    sums = _sums_for(b"new build")
    files = {
        "https://example.test/SHA256SUMS.txt": sums,
        "https://example.test/SHA256SUMS.txt.sig": ("ed25519:" + sign(seed, sums).hex()).encode(),
    }
    result = update.check(
        "u",
        "0.1.88",
        fetch=lambda url, timeout: payload,
        fetch_bytes=lambda url: files[url],
        public_key=key_hex,
    )
    assert result["available"] is True
    assert result["signature_ok"] is True
    assert result["installable"] is True
    assert result["digest"] == "sha256:" + hashlib.sha256(b"new build").hexdigest()
    assert result["asset_url"] == "https://example.test/ezur.exe"


def test_source_install_keeps_the_verified_exe_staged_and_starts_it(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old build")
    launched: list[tuple[Path, int | None]] = []

    def fake_download(url: str, path: Path) -> None:
        path.write_bytes(b"new build")

    result = update.install(
        {
            "available": True,
            "latest": "0.1.90",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + hashlib.sha256(b"new build").hexdigest(),
            "signature_ok": True,
            "installable": True,
        },
        target,
        download=fake_download,
        launch=lambda path, port=None: launched.append((path, port)),
        frozen=False,
    )
    assert result["installed"] is True
    staged = tmp_path / "ezur.exe.staged"
    assert staged.read_bytes() == b"new build"
    assert target.read_bytes() == b"old build", "a source run keeps its own exe"
    assert launched == [(staged, None)]
    assert result["takeover"] is True
    assert not (tmp_path / "ezur.exe.new").exists()


def test_source_install_swaps_the_installed_exe_and_takes_over_on_the_same_port(tmp_path: Path) -> None:
    """Regression for the exe showing 'v0.2.02 -> v0.2.05' and never applying:
    the UI came from the source engine (Brave), which only restarted its own code."""
    target = tmp_path / "repo" / "ezur.exe"
    target.parent.mkdir()
    target.write_bytes(b"old build")
    installed = tmp_path / "Programs" / "ezur" / "ezur.exe"
    installed.parent.mkdir(parents=True)
    installed.write_bytes(b"installed 0.2.02")
    launched: list[tuple[Path, int | None]] = []
    new_bytes = b"new build 0.2.06"

    result = update.install(
        {
            "available": True,
            "latest": "0.2.06",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + hashlib.sha256(new_bytes).hexdigest(),
            "signature_ok": True,
            "installable": True,
        },
        target,
        download=lambda url, path: path.write_bytes(new_bytes),
        launch=lambda path, port=None: launched.append((path, port)),
        frozen=False,
        port=8765,
        installed=installed,
    )
    assert installed.read_bytes() == new_bytes, "the exe the user starts is the new one"
    assert installed.with_name("ezur.exe.old").read_bytes() == b"installed 0.2.02"
    assert launched == [(installed, 8765)], "the new exe takes over as the engine on the same port"
    assert result["takeover"] is True and result["launched"] == str(installed)
    assert update.launch_args(installed, 8765) == [str(installed), "--updated", "--port", "8765"]


def test_frozen_install_passes_the_port_to_the_new_exe(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    launched: list[tuple[Path, int | None]] = []
    new_bytes = b"new"
    result = update.install(
        {
            "available": True,
            "latest": "0.2.06",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + hashlib.sha256(new_bytes).hexdigest(),
            "signature_ok": True,
            "installable": True,
        },
        target,
        download=lambda url, path: path.write_bytes(new_bytes),
        launch=lambda path, port=None: launched.append((path, port)),
        frozen=True,
        port=55780,
    )
    assert launched == [(target, 55780)] and result["takeover"] is True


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
            "signature_ok": True,
            "installable": True,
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
            "signature_ok": True,
            "installable": True,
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
