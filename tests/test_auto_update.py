"""Automatic update: signature, fail-closed checks, rollback and the loop.

Everything runs offline with fake releases, fake downloads and fake clocks.
"""

from __future__ import annotations

import hashlib
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import update
from server.auto_update import AutoUpdater, build_auto_updater
from server.update_sig import public_key, sign, verify
from server.update_state import UpdateState
from server.update_watch import run_watch

SEED = b"\x07" * 32
KEY_HEX = public_key(SEED).hex()


def _sums(payload: bytes, name: str = "ezur.exe") -> bytes:
    return f"{hashlib.sha256(payload).hexdigest()}  {name}\n".encode()


def _release(version: str, payload: bytes, *, seed: bytes = SEED, api_digest: str | None = None) -> dict:
    sums = _sums(payload)
    assets = [
        {
            "name": "ezur.exe",
            "size": len(payload),
            "browser_download_url": "https://example.test/ezur.exe",
        },
        {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.test/SHA256SUMS.txt"},
        {
            "name": "SHA256SUMS.txt.sig",
            "browser_download_url": "https://example.test/SHA256SUMS.txt.sig",
        },
    ]
    if api_digest is not None:
        assets[0]["digest"] = api_digest
    return {
        "tag_name": f"v{version}",
        "html_url": f"https://github.com/ezurinho/ezur-bot/releases/tag/v{version}",
        "body": "- auto update",
        "assets": assets,
        "_files": {
            "https://example.test/SHA256SUMS.txt": sums,
            "https://example.test/SHA256SUMS.txt.sig": ("ed25519:" + sign(seed, sums).hex()).encode(),
        },
    }


def _check(release: dict, current: str = "0.2.64", **kwargs) -> dict:
    files = release["_files"]
    return update.check(
        "u",
        current,
        fetch=lambda url, timeout: release,
        fetch_bytes=lambda url: files[url],
        public_key=KEY_HEX,
        **kwargs,
    )


def _status(payload: bytes, version: str = "0.2.65", **extra) -> dict:
    status = {
        "available": True,
        "installable": True,
        "latest": version,
        "asset_url": "https://example.test/ezur.exe",
        "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        "size": len(payload),
        "signature_ok": True,
    }
    status.update(extra)
    return status


# -- Ed25519 ---------------------------------------------------------------


def test_ed25519_matches_rfc8032_vector_and_rejects_changes() -> None:
    seed = bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
    pub = public_key(seed)
    assert pub.hex() == "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
    signature = sign(seed, b"")
    assert signature.hex() == (
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    )
    assert verify(pub, b"", signature) is True
    assert verify(pub, b"x", signature) is False
    assert verify(public_key(b"\x02" * 32), b"", signature) is False
    assert verify(pub, b"", signature[:-1] + b"\x00") is False


# -- check: signature, digest, size, rollback ------------------------------


def test_check_accepts_a_signed_release_and_reads_the_digest() -> None:
    payload = b"new build"
    result = _check(_release("0.2.65", payload))
    assert result["available"] is True
    assert result["signature_ok"] is True
    assert result["installable"] is True
    assert result["blocked_reason"] is None
    assert result["digest"] == "sha256:" + hashlib.sha256(payload).hexdigest()
    assert result["size"] == len(payload)


def test_check_blocks_a_tampered_checksum_file() -> None:
    release = _release("0.2.65", b"new build")
    release["_files"]["https://example.test/SHA256SUMS.txt"] = _sums(b"other build")
    result = _check(release)
    assert result["available"] is True
    assert result["signature_ok"] is False
    assert result["installable"] is False
    assert result["blocked_reason"] == "bad release signature"


def test_check_blocks_a_release_without_a_signature() -> None:
    release = _release("0.2.65", b"new build")
    release["assets"] = [asset for asset in release["assets"] if asset["name"] != "SHA256SUMS.txt.sig"]
    result = _check(release)
    assert result["available"] is True
    assert result["installable"] is False
    assert result["blocked_reason"] == "release has no signed SHA256SUMS.txt"


def test_check_blocks_when_the_github_digest_differs_from_the_signed_sums() -> None:
    release = _release("0.2.65", b"new build", api_digest="sha256:" + "0" * 64)
    result = _check(release)
    assert result["signature_ok"] is False
    assert result["installable"] is False
    assert "differ" in result["blocked_reason"]


def test_check_blocks_a_signature_from_another_key() -> None:
    release = _release("0.2.65", b"new build", seed=b"\x09" * 32)
    result = _check(release)
    assert result["signature_ok"] is False
    assert result["installable"] is False


def test_check_accepts_a_signed_private_manifest() -> None:
    payload = b"new build"
    sums = _sums(payload).decode()
    manifest = {
        "version": "0.2.65",
        "url": "https://example.test/ezur.exe",
        "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
        "sha256sums": sums,
        "signature": "ed25519:" + sign(SEED, sums.encode()).hex(),
    }
    result = update.check(
        "u", "0.2.64", fetch=lambda url, timeout: manifest, public_key=KEY_HEX
    )
    assert result["signature_ok"] is True
    assert result["installable"] is True


def test_check_blocks_an_unsigned_private_manifest() -> None:
    manifest = {
        "version": "0.2.65",
        "url": "https://example.test/ezur.exe",
        "digest": "sha256:" + "a" * 64,
    }
    result = update.check(
        "u", "0.2.64", fetch=lambda url, timeout: manifest, public_key=KEY_HEX
    )
    assert result["available"] is True
    assert result["installable"] is False
    assert result["blocked_reason"] == "manifest has no signature"


def test_check_blocks_a_rollback_to_an_older_release(tmp_path: Path) -> None:
    state = UpdateState(tmp_path / "state.json")
    state.mark_installed("0.3.0")
    result = _check(_release("0.2.65", b"new build"), state=state)
    assert result["available"] is False
    assert result["installable"] is False
    assert "rollback blocked" in result["blocked_reason"]


def test_check_blocks_a_version_that_failed_before(tmp_path: Path) -> None:
    state = UpdateState(tmp_path / "state.json")
    state.mark_bad("0.2.65")
    result = _check(_release("0.2.65", b"new build"), state=state)
    assert result["available"] is True
    assert result["installable"] is False
    assert "failed to start" in result["blocked_reason"]


# -- install: fail closed, pending marker, watchdog ------------------------


def test_install_refuses_an_unsigned_release_before_downloading(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    called = []
    with pytest.raises(ValueError, match="bad release signature"):
        update.install(
            _status(b"new", signature_ok=False, signature_error="bad release signature"),
            target,
            download=lambda url, path: called.append(url),
            launch=lambda path, port=None: None,
            frozen=True,
        )
    assert called == []
    assert target.read_bytes() == b"old"


def test_install_refuses_a_size_mismatch(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    with pytest.raises(ValueError, match="size mismatch"):
        update.install(
            _status(b"new", size=999),
            target,
            download=lambda url, path: path.write_bytes(b"new"),
            launch=lambda path, port=None: None,
            frozen=True,
        )
    assert target.read_bytes() == b"old"


def test_install_refuses_a_bad_version_and_a_rollback(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    state.mark_bad("0.2.65")
    with pytest.raises(ValueError, match="failed to start"):
        update.install(
            _status(b"new"),
            target,
            download=lambda url, path: path.write_bytes(b"new"),
            launch=lambda path, port=None: None,
            frozen=True,
            state=state,
        )
    state = UpdateState(tmp_path / "state2.json")
    state.mark_installed("0.9.0")
    with pytest.raises(ValueError, match="rollback blocked"):
        update.install(
            _status(b"new"),
            target,
            download=lambda url, path: path.write_bytes(b"new"),
            launch=lambda path, port=None: None,
            frozen=True,
            state=state,
        )
    assert target.read_bytes() == b"old"


def test_install_writes_pending_state_and_starts_the_watchdog(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    launched: list[Path] = []
    watchdogs: list[list[str]] = []
    new_bytes = b"new build"

    result = update.install(
        _status(new_bytes),
        target,
        download=lambda url, path: path.write_bytes(new_bytes),
        launch=lambda path, port=None: launched.append(path),
        launch_watchdog=lambda command: watchdogs.append(command),
        frozen=True,
        port=8765,
        state=state,
    )
    assert result["installed"] is True
    assert result["watchdog"] is True
    assert target.read_bytes() == new_bytes
    assert (tmp_path / "ezur.exe.old").read_bytes() == b"old"
    assert launched == [target]
    assert len(watchdogs) == 1
    command = watchdogs[0]
    assert command[0] == str(target)
    assert "--update-watch" in command
    assert "--watch-version" in command and "0.2.65" in command
    assert "--watch-port" in command and "8765" in command
    assert "--watch-old" in command and str(tmp_path / "ezur.exe.old") in command
    pending = state.pending()
    assert pending is not None and pending["version"] == "0.2.65"
    assert state.highest_version() == "0.2.65"


def test_install_restores_the_old_exe_when_the_launch_fails(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")

    def boom(path: Path, port: int | None = None) -> None:
        raise OSError("cannot start")

    with pytest.raises(OSError):
        update.install(
            _status(b"new"),
            target,
            download=lambda url, path: path.write_bytes(b"new"),
            launch=boom,
            frozen=True,
            state=state,
        )
    assert target.read_bytes() == b"old"
    assert state.pending() is None


# -- watchdog rollback -----------------------------------------------------


def test_watchdog_confirms_a_healthy_new_build(tmp_path: Path) -> None:
    dest = tmp_path / "ezur.exe"
    old = tmp_path / "ezur.exe.old"
    dest.write_bytes(b"new")
    old.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    state.set_pending({"version": "0.2.65", "dest": str(dest), "old": str(old)})
    logs: list[str] = []

    code = run_watch(
        dest,
        old,
        8765,
        "0.2.65",
        timeout=5,
        probe=lambda port: {"status": "ok", "version": "0.2.65"},
        launch=lambda path, port: None,
        state=state,
        clock=lambda: 0.0,
        sleep=lambda seconds: None,
        log=logs.append,
    )
    assert code == 0
    assert dest.read_bytes() == b"new"
    assert not old.exists()
    assert state.pending() is None
    assert state.highest_version() == "0.2.65"
    assert any("confirmed" in line for line in logs)


def test_watchdog_rolls_back_when_the_new_build_never_answers(tmp_path: Path) -> None:
    dest = tmp_path / "ezur.exe"
    old = tmp_path / "ezur.exe.old"
    dest.write_bytes(b"new")
    old.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    state.set_pending({"version": "0.2.65", "dest": str(dest), "old": str(old)})
    launched: list[tuple[Path, int | None]] = []
    now = {"t": 0.0}

    def sleep(seconds: float) -> None:
        now["t"] += seconds

    code = run_watch(
        dest,
        old,
        8765,
        "0.2.65",
        timeout=3,
        probe=lambda port: None,
        launch=lambda path, port: launched.append((path, port)),
        state=state,
        clock=lambda: now["t"],
        sleep=sleep,
        log=lambda message: None,
    )
    assert code == 1
    assert dest.read_bytes() == b"old"
    assert (tmp_path / "ezur.exe.failed").read_bytes() == b"new"
    assert launched == [(dest, 8765)]
    assert state.is_bad("0.2.65") is True
    assert state.pending() is None


def test_watchdog_waits_while_the_old_version_still_answers(tmp_path: Path) -> None:
    dest = tmp_path / "ezur.exe"
    old = tmp_path / "ezur.exe.old"
    dest.write_bytes(b"new")
    old.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    answers = iter(
        [
            {"status": "ok", "version": "0.2.64"},
            None,
            {"status": "ok", "version": "0.2.65"},
        ]
    )
    now = {"t": 0.0}

    def sleep(seconds: float) -> None:
        now["t"] += seconds

    code = run_watch(
        dest,
        old,
        8765,
        "0.2.65",
        timeout=10,
        probe=lambda port: next(answers),
        launch=lambda path, port: None,
        state=state,
        clock=lambda: now["t"],
        sleep=sleep,
        log=lambda message: None,
    )
    assert code == 0
    assert dest.read_bytes() == b"new"
    assert not old.exists()


def test_cleanup_stale_keeps_the_old_exe_while_an_update_is_pending(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"new")
    old = tmp_path / "ezur.exe.old"
    old.write_bytes(b"old")
    state = UpdateState(tmp_path / "state.json")
    state.set_pending({"version": "0.2.65", "dest": str(target), "old": str(old), "started_at": time.time()})

    update.cleanup_stale(target, state=state, current_version="0.2.65")
    assert old.exists(), "the watchdog still needs the old exe"

    update.cleanup_stale(target, state=state, current_version="0.2.64")
    assert not old.exists()
    assert state.pending() is None


def test_cleanup_stale_removes_old_files_without_a_pending_update(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"new")
    for suffix in (".old", ".new", ".failed"):
        target.with_name(target.name + suffix).write_bytes(b"x")
    update.cleanup_stale(target, state=UpdateState(tmp_path / "state.json"), current_version="0.2.65")
    for suffix in (".old", ".new", ".failed"):
        assert not target.with_name(target.name + suffix).exists()


# -- automatic loop --------------------------------------------------------


def _updater(tmp_path: Path, **kwargs) -> AutoUpdater:
    defaults = dict(
        current_version="0.2.64",
        url="u",
        state=UpdateState(tmp_path / "state.json"),
        target=tmp_path / "ezur.exe",
        port=8765,
        frozen=True,
        first_delay=0.0,
        interval=0.01,
    )
    defaults.update(kwargs)
    return AutoUpdater(**defaults)


def test_auto_updater_installs_a_signed_release_and_stops(tmp_path: Path) -> None:
    installed: list[dict] = []
    stopped: list[bool] = []
    status = _status(b"new build")

    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: status,
        install_fn=lambda s, target, **kw: installed.append({"status": s, "target": target, **kw}),
        stop_fn=lambda: stopped.append(True),
    )
    result = updater.run_once()
    assert result["state"] == "done"
    assert result["version"] == "0.2.65"
    assert len(installed) == 1
    assert installed[0]["target"] == tmp_path / "ezur.exe"
    assert installed[0]["port"] == 8765
    assert stopped == [True]
    # A second cycle does nothing: the new exe is already starting.
    updater.run_once()
    assert len(installed) == 1


def test_auto_updater_never_installs_a_blocked_release(tmp_path: Path) -> None:
    installed: list[dict] = []
    status = _status(b"new build", installable=False, signature_ok=False, blocked_reason="bad release signature")
    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: status,
        install_fn=lambda *a, **kw: installed.append(kw),
    )
    result = updater.run_once()
    assert result["state"] == "blocked"
    assert result["last_error"] == "bad release signature"
    assert installed == []


def test_auto_updater_keeps_running_on_errors(tmp_path: Path) -> None:
    def broken(url, current, state=None):
        raise OSError("no route to host")

    updater = _updater(tmp_path, check_fn=broken)
    result = updater.run_once()
    assert result["state"] == "error"
    assert "no route to host" in result["last_error"]

    def install_boom(status, target, **kw):
        raise ValueError("sha256 mismatch")

    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: _status(b"new build"),
        install_fn=install_boom,
    )
    result = updater.run_once()
    assert result["state"] == "error"
    assert "sha256 mismatch" in result["last_error"]


def test_auto_updater_is_idle_when_there_is_no_new_release(tmp_path: Path) -> None:
    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: {"available": False, "error": None},
    )
    result = updater.run_once()
    assert result["state"] == "idle"
    assert result["last_error"] is None


def test_auto_updater_defers_while_a_backtest_is_running(tmp_path: Path) -> None:
    calls: list[str] = []
    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: calls.append("check") or {"available": False},
        busy_fn=lambda: True,
    )
    result = updater.run_once()
    assert result["state"] == "deferred"
    assert calls == []


def test_auto_updater_off_does_nothing(tmp_path: Path) -> None:
    calls: list[str] = []
    updater = _updater(
        tmp_path,
        enabled=False,
        check_fn=lambda url, current, state=None: calls.append("check") or {},
    )
    result = updater.run_once()
    assert result["state"] == "off"
    assert calls == []


def test_auto_updater_thread_runs_once_and_stops(tmp_path: Path) -> None:
    done = threading.Event()
    installed: list[str] = []

    def install_ok(status, target, **kw):
        installed.append(status["latest"])
        done.set()
        return {"installed": True}

    updater = _updater(
        tmp_path,
        check_fn=lambda url, current, state=None: _status(b"new build"),
        install_fn=install_ok,
        stop_fn=lambda: None,
        first_delay=0.0,
        interval=0.01,
    )
    updater.start()
    assert done.wait(5.0), "the automatic updater did not run"
    deadline = time.time() + 5.0
    while updater.status()["state"] != "done" and time.time() < deadline:
        time.sleep(0.01)
    updater.stop()
    assert installed == ["0.2.65"]
    assert updater.status()["state"] == "done"


def test_build_auto_updater_reads_the_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("EZUR_AUTO_UPDATE", "0")
    updater = build_auto_updater(state=UpdateState(tmp_path / "state.json"), target=tmp_path / "ezur.exe")
    assert updater.enabled is False

    monkeypatch.setenv("EZUR_AUTO_UPDATE", "1")
    monkeypatch.setenv("EZUR_UPDATE_CHECK", "0")
    updater = build_auto_updater(state=UpdateState(tmp_path / "state.json"), target=tmp_path / "ezur.exe")
    assert updater.enabled is False

    monkeypatch.setenv("EZUR_UPDATE_CHECK", "1")
    monkeypatch.setenv("EZUR_UPDATE_INTERVAL_S", "120")
    monkeypatch.setenv("EZUR_UPDATE_FIRST_DELAY_S", "5")
    updater = build_auto_updater(state=UpdateState(tmp_path / "state.json"), target=tmp_path / "ezur.exe")
    assert updater.enabled is True
    assert updater.interval == 120.0
    assert updater.first_delay == 5.0


# -- API and release pipeline ----------------------------------------------


def test_update_endpoint_reports_the_auto_state_and_blocks_unsigned(client: TestClient, monkeypatch) -> None:
    status = _status(b"new build", installable=False, signature_ok=False, blocked_reason="bad release signature")
    monkeypatch.setattr(update, "check", lambda url, current, **kw: status)
    monkeypatch.setattr(update, "current_status", lambda url, current, **kw: status)
    update.reset_cache()
    body = client.get("/api/update").json()
    assert body["installable"] is False
    assert body["blocked_reason"] == "bad release signature"
    assert "auto_update" in body and "auto_state" in body
    response = client.post("/api/update/install")
    assert response.status_code == 409
    assert "bad release signature" in response.json()["detail"]


def test_release_workflow_signs_and_creates_the_release() -> None:
    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "windows-release.yml").read_text(encoding="utf-8")
    assert 'tags: ["v*"]' in workflow
    assert "EZUR_UPDATE_SIGNING_KEY" in workflow
    assert "tools/sign_update.py" in workflow
    assert "SHA256SUMS.txt.sig" in workflow
    assert "gh release create" in workflow
    assert "gh release upload" in workflow


def test_sign_update_roundtrip_and_fail_closed(monkeypatch, tmp_path: Path) -> None:
    import base64
    import importlib.util

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("sign_update", root / "tools" / "sign_update.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "RELEASE_PUBLIC_KEY", KEY_HEX)

    sums = tmp_path / "SHA256SUMS.txt"
    sums.write_bytes(_sums(b"new build"))
    sig = tmp_path / "SHA256SUMS.txt.sig"

    monkeypatch.delenv("EZUR_UPDATE_SIGNING_KEY", raising=False)
    assert module.main([str(sums), str(sig)]) == 2

    monkeypatch.setenv("EZUR_UPDATE_SIGNING_KEY", base64.b64encode(b"\x01" * 32).decode())
    assert module.main([str(sums), str(sig)]) == 2, "a key that does not match the pinned key is refused"

    monkeypatch.setenv("EZUR_UPDATE_SIGNING_KEY", base64.b64encode(SEED).decode())
    assert module.main([str(sums), str(sig)]) == 0
    assert module.main(["--verify", str(sums), str(sig)]) == 0

    sums.write_bytes(_sums(b"tampered"))
    assert module.main(["--verify", str(sums), str(sig)]) == 1


def test_desktop_accepts_the_hidden_watchdog_flags(monkeypatch, tmp_path: Path) -> None:
    import desktop
    import server.update_watch as watch

    seen: list[tuple] = []

    def fake_watch(dest, old, port, version, timeout, state=None):
        seen.append((dest, old, port, version, timeout))
        return 0

    monkeypatch.setattr(watch, "run_watch", fake_watch)
    code = desktop.main(
        [
            "--update-watch",
            "--watch-dest",
            str(tmp_path / "ezur.exe"),
            "--watch-old",
            str(tmp_path / "ezur.exe.old"),
            "--watch-port",
            "8765",
            "--watch-version",
            "0.2.65",
            "--watch-timeout",
            "30",
        ]
    )
    assert code == 0
    assert seen == [
        (tmp_path / "ezur.exe", tmp_path / "ezur.exe.old", 8765, "0.2.65", 30.0)
    ]
    help_text = desktop.build_parser().format_help()
    assert "--update-watch" not in help_text
