"""The in-app updater swaps the exe only after the digest matches."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from server import update


def status_for(payload: bytes, *, digest: str | None = None) -> dict[str, object]:
    sha = hashlib.sha256(payload).hexdigest()
    return {
        "available": True,
        "latest": "0.1.37",
        "asset_url": "https://example.test/ezur.exe",
        "digest": digest if digest is not None else f"sha256:{sha}",
    }


def test_install_swaps_the_exe_and_keeps_the_old_file(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old build")
    new_bytes = b"new build"
    launched: list[Path] = []

    def fake_download(url: str, path: Path) -> None:
        assert url == "https://example.test/ezur.exe"
        path.write_bytes(new_bytes)

    result = update.install(
        status_for(new_bytes),
        target,
        download=fake_download,
        launch=launched.append,
        frozen=True,
    )

    assert result["installed"] is True
    assert target.read_bytes() == new_bytes
    assert (tmp_path / "ezur.exe.old").read_bytes() == b"old build"
    assert not (tmp_path / "ezur.exe.new").exists()
    assert launched == [target]


def test_install_refuses_a_bad_digest_and_leaves_the_old_exe(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old build")

    def fake_download(url: str, path: Path) -> None:
        path.write_bytes(b"tampered")

    with pytest.raises(ValueError, match="sha256 mismatch"):
        update.install(
            status_for(b"expected", digest="sha256:" + "0" * 64),
            target,
            download=fake_download,
            launch=lambda path: None,
        )

    assert target.read_bytes() == b"old build"
    assert not (tmp_path / "ezur.exe.old").exists()


def test_install_refuses_a_release_without_a_digest(tmp_path: Path) -> None:
    target = tmp_path / "ezur.exe"
    target.write_bytes(b"old build")

    with pytest.raises(ValueError, match="no sha256 digest"):
        update.install(
            {"available": True, "latest": "0.1.37", "asset_url": "https://x/ezur.exe"},
            target,
            download=lambda url, path: None,
            launch=lambda path: None,
        )


def test_check_reads_the_github_asset_and_digest() -> None:
    payload = {
        "tag_name": "v0.1.37",
        "html_url": "https://github.com/ezurinho/ezur-bot/releases/tag/v0.1.37",
        "assets": [
            {
                "name": "ezur.exe",
                "size": 3,
                "digest": "sha256:" + "a" * 64,
                "browser_download_url": "https://github.com/x/ezur.exe",
            }
        ],
    }
    result = update.check("u", "0.1.36", fetch=lambda url, timeout: payload)
    assert result["available"] is True
    assert result["asset_name"] == "ezur.exe"
    assert result["asset_url"] == "https://github.com/x/ezur.exe"
    assert result["digest"] == "sha256:" + "a" * 64
