from __future__ import annotations

from types import SimpleNamespace

from server.db import Store
from server.doctor import MIN_FREE_BYTES, run_checks


def _app_tree(tmp_path):
    root = tmp_path / "app"
    (root / "frontend" / "dist").mkdir(parents=True)
    (root / "frontend" / "dist" / "index.html").write_text("<div id=\"root\"></div>", encoding="utf-8")
    (root / "config").mkdir()
    (root / "config" / "gates.json").write_text('{"gates": []}', encoding="utf-8")
    profile = tmp_path / "profile" / "config.json"
    profile.parent.mkdir()
    profile.write_text('{"auto_start": false}', encoding="utf-8")
    return root, profile


def test_four_saved_file_checks_pass_on_a_healthy_profile(tmp_path):
    root, profile = _app_tree(tmp_path)
    store = Store(tmp_path / "data" / "terminal.db")
    try:
        checks = run_checks(root, profile, store)
    finally:
        store.close()

    assert [check["label"] for check in checks] == [
        "App files",
        "Profile file",
        "Paper database",
        "Data folder",
    ]
    assert all(check["ok"] for check in checks)
    assert "0 closed paper trades" in checks[2]["value"]
    assert "GB free" in checks[3]["value"]


def test_a_missing_database_is_a_clear_failure_and_is_not_created(tmp_path):
    root, profile = _app_tree(tmp_path)
    missing = tmp_path / "data" / "terminal.db"
    store = SimpleNamespace(path=missing, conn=None, count_trades=lambda: 0)

    checks = run_checks(root, profile, store)

    assert checks[2]["ok"] is False
    assert "Restart ezur.exe" in checks[2]["value"]
    assert not missing.exists()


def test_a_broken_profile_is_a_failure_not_a_crash(tmp_path):
    root, profile = _app_tree(tmp_path)
    profile.write_text("{not json", encoding="utf-8")
    store = Store(tmp_path / "data" / "terminal.db")
    try:
        checks = run_checks(root, profile, store)
    finally:
        store.close()

    assert checks[1]["ok"] is False
    assert "Cannot read the profile" in checks[1]["value"]


def test_missing_app_files_name_the_path(tmp_path):
    root, profile = _app_tree(tmp_path)
    (root / "frontend" / "dist" / "index.html").unlink()
    store = Store(tmp_path / "data" / "terminal.db")
    try:
        checks = run_checks(root, profile, store)
    finally:
        store.close()

    assert checks[0]["ok"] is False
    assert "frontend/dist/index.html" in checks[0]["value"]


def test_the_api_serves_four_doctor_lines(client):
    response = client.get("/api/doctor")

    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is bool(all(check["ok"] for check in payload["checks"]))
    assert len(payload["checks"]) == 4
    for check in payload["checks"]:
        assert set(check) == {"label", "ok", "value"}
        assert isinstance(check["ok"], bool)
        assert check["value"]


def test_the_doctor_accepts_a_real_store_with_a_low_free_space_guard(tmp_path):
    root, profile = _app_tree(tmp_path)
    store = Store(tmp_path / "data" / "terminal.db")
    try:
        folder = tmp_path / "data"
        free = __import__("shutil").disk_usage(folder).free
        checks = run_checks(root, profile, store)
    finally:
        store.close()

    # The threshold is a constant, not a hidden default: a machine with less
    # than 50 MB free must fail the data-folder line.
    assert MIN_FREE_BYTES == 50 * 1024 * 1024
    assert checks[3]["ok"] is (free >= MIN_FREE_BYTES)
