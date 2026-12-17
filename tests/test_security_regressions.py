from __future__ import annotations


import os

import pytest
from fastapi.testclient import TestClient

import run
from server.main import create_app


@pytest.fixture
def data_api(tmp_path, monkeypatch):
    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setattr("server.datasets.data_dir", lambda: root)
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    with TestClient(app) as client:
        yield client, root, tmp_path


def test_validate_rejects_parent_traversal(data_api):
    client, root, tmp_path = data_api
    outside = tmp_path / "outside.csv"
    outside.write_text("ts,symbol,o,h,l,c,v\n", encoding="utf-8")

    response = client.post("/api/data/validate", json={"path": "../outside.csv"})

    assert response.status_code == 422
    assert response.json()["detail"] == "the dataset must stay inside the data directory"


def test_validate_rejects_a_symlink_inside_the_data_directory(data_api):
    client, root, tmp_path = data_api
    outside = tmp_path / "outside.csv"
    outside.write_text("ts,symbol,o,h,l,c,v\n", encoding="utf-8")
    link = root / "link.csv"
    link.symlink_to(outside)

    response = client.post("/api/data/validate", json={"path": str(link)})

    assert response.status_code == 422
    assert response.json()["detail"] == "the dataset must stay inside the data directory"
    assert link.is_symlink()


def test_non_loopback_host_is_refused_without_allow_remote(monkeypatch, capsys):
    def unexpected_server(*args, **kwargs):
        raise AssertionError("uvicorn must not start for a non-loopback host")

    monkeypatch.setattr(run.uvicorn, "run", unexpected_server)

    with pytest.raises(SystemExit) as stopped:
        run.main(["--host", "0.0.0.0"])

    assert stopped.value.code == 2
    error = capsys.readouterr().err
    assert "--host outside loopback requires --allow-remote" in error
    assert "no authentication" in error


def test_allow_remote_accepts_only_the_configured_host(monkeypatch):
    called = {}
    monkeypatch.setenv("EZUR_ALLOWED_HOST", "")
    monkeypatch.setenv("EZUR_RESTART_SUPERVISOR", "0")
    monkeypatch.setattr(run.uvicorn, "run", lambda target, **kwargs: called.update(kwargs))

    run.main(["--host", "192.168.1.10", "--allow-remote", "--port", "8765"])

    assert os.environ["EZUR_ALLOWED_HOST"] == "192.168.1.10"
    assert called["host"] == "192.168.1.10"


def test_allow_remote_hands_the_host_to_the_supervisor(monkeypatch):
    called = {}
    monkeypatch.setenv("EZUR_ALLOWED_HOST", "")
    monkeypatch.setenv("EZUR_RESTART_SUPERVISOR", "1")
    monkeypatch.setattr("server.main.serve", lambda **kwargs: called.update(kwargs))

    run.main(["--host", "192.168.1.10", "--allow-remote", "--port", "8765"])

    assert os.environ["EZUR_ALLOWED_HOST"] == "192.168.1.10"
    assert called == {"host": "192.168.1.10", "port": 8765}


def test_configured_remote_host_reaches_health(tmp_path, monkeypatch):
    monkeypatch.setenv("EZUR_ALLOWED_HOST", "192.168.1.10")
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "remote.db")

    with TestClient(app, base_url="http://192.168.1.10:8765") as client:
        assert client.get("/health").status_code == 200

    monkeypatch.setenv("EZUR_ALLOWED_HOST", "")
    with TestClient(app) as client:
        assert client.get("/health", headers={"Host": "192.168.1.10:8765"}).status_code == 403
        assert client.get("/health", headers={"Host": "[bad"}).status_code == 403

    monkeypatch.setenv("EZUR_ALLOWED_HOST", "0.0.0.0")
    with TestClient(app, base_url="http://192.168.1.10:8765") as client:
        assert client.get("/health").status_code == 200
        assert client.get("/health", headers={"Host": "evil.example"}).status_code == 403
        assert client.get("/health", headers={"Host": "[bad"}).status_code == 403


def test_chunked_body_is_rejected_before_the_route_runs(data_api, monkeypatch):
    client, _, _ = data_api

    def unexpected_validation(*args, **kwargs):
        raise AssertionError("a chunked body must not reach the validation route")

    monkeypatch.setattr("server.api.validate_dataset", unexpected_validation)

    response = client.post(
        "/api/data/validate",
        content=iter([b'{"path": "anything.csv"}']),
    )

    assert response.status_code == 403
    assert response.text == "origin not allowed"
    assert response.request.headers["transfer-encoding"] == "chunked"
