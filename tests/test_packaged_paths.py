"""The frozen app must read its assets from beside the executable."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

import server.main as main
from server.paths import app_dir


def test_app_dir_is_the_executable_folder_when_frozen(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "ezur.exe"))

    assert app_dir() == tmp_path


def test_app_dir_is_the_repo_root_from_source():
    assert (app_dir() / "server" / "main.py").is_file()


def test_a_shipped_default_seeds_only_a_missing_config(monkeypatch, tmp_path: Path):
    monkeypatch.chdir(tmp_path)
    data = tmp_path / "data"
    data.mkdir()
    (data / "config.default.json").write_text('{"from": "default"}', encoding="utf-8")

    main.seed_shipped_configs()
    assert (data / "config.json").read_text(encoding="utf-8") == '{"from": "default"}'

    (data / "config.json").write_text('{"from": "user"}', encoding="utf-8")
    main.seed_shipped_configs()
    assert (data / "config.json").read_text(encoding="utf-8") == '{"from": "user"}'


def test_the_app_serves_the_ui_next_to_the_executable(monkeypatch, tmp_path: Path):
    dist = tmp_path / "frontend" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text('<!doctype html><div id="root"></div>', encoding="utf-8")
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    monkeypatch.setattr(main, "app_dir", lambda: tmp_path)

    app = main.create_app(config_path=config, db_path=tmp_path / "terminal.db")
    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert 'id="root"' in response.text
