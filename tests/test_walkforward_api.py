"""Walk-forward lab route: deterministic table, validation and bounds."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.main import create_app
from server.walkforward import parse_grid


@pytest.fixture
def client(tmp_path):
    settings = Settings()
    payload = settings.model_dump()
    payload["auto_start"] = False
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(payload), encoding="utf-8")
    app = create_app(
        config_path=config_path,
        db_path=tmp_path / "walkforward.db",
        experiment_ledger=tmp_path / "ledger.jsonl",
    )
    with TestClient(app) as test_client:
        yield test_client


def test_parse_grid_reports_bad_input_as_value_error():
    assert parse_grid("fast=5,9; slow=21") == {"fast": [5, 9], "slow": [21]}
    with pytest.raises(ValueError):
        parse_grid("fast")
    with pytest.raises(ValueError):
        parse_grid("fast=5; fast=9")
    with pytest.raises(ValueError):
        parse_grid("fast=" + ",".join(str(value) for value in range(1, 10)))


def test_walk_forward_endpoint_returns_a_deterministic_table(client):
    query = "windows=2&days=1&bars=60&strategy=reference&grid=fast=5,9"
    first = client.get(f"/api/stats/walk-forward?{query}")
    assert first.status_code == 200
    payload = first.json()
    assert payload["schema"] == "ezur-bot.walk-forward.v1"
    assert payload["strategy"] == "reference"
    assert len(payload["windows"]) == 2
    assert payload["request"] == {
        "strategy": "reference",
        "windows": 2,
        "days_per_window": 1,
        "bars": 60,
        "grid": {"fast": [5, 9]},
    }
    assert len(payload["combinations"]) == 2
    assert len(payload["ranking"]) == 2
    assert all(set(item["params"]) == {"fast"} for item in payload["combinations"])
    assert "does not choose a winner" in payload["note"]
    assert payload["experiments"] == []
    again = client.get(f"/api/stats/walk-forward?{query}")
    assert again.json()["combinations"] == payload["combinations"]


def test_walk_forward_endpoint_rejects_bad_grid_and_strategy(client):
    bad_grid = client.get("/api/stats/walk-forward?grid=fast")
    assert bad_grid.status_code == 422
    unknown = client.get("/api/stats/walk-forward?strategy=ghost&windows=2&days=1&bars=30")
    assert unknown.status_code == 422
    too_many = client.get(
        "/api/stats/walk-forward",
        params={
            "windows": 2,
            "days": 1,
            "bars": 30,
            "grid": "fast=2,3,4,5;slow=21,22",
        },
    )
    # 4 fast values x 2 slow values = 8 combinations, accepted; 6 x 3 is over.
    assert too_many.status_code == 200
    over = client.get(
        "/api/stats/walk-forward",
        params={
            "windows": 2,
            "days": 1,
            "bars": 30,
            "grid": "fast=2,3,4,5,6,7;slow=21,22,23",
        },
    )
    assert over.status_code == 422
    assert "more than 12 combinations" in over.json()["detail"]


@pytest.mark.parametrize(
    "params",
    [
        {"windows": 1},
        {"windows": 7},
        {"days": 0},
        {"days": 21},
        {"bars": 29},
        {"bars": 391},
    ],
)
def test_walk_forward_endpoint_bounds_the_cost(client, params):
    response = client.get("/api/stats/walk-forward", params=params)
    assert response.status_code == 422


def test_walk_forward_endpoint_reports_grid_axes_and_deflated_leader(client):
    response = client.get(
        "/api/stats/walk-forward",
        params={"windows": 2, "days": 1, "bars": 60, "grid": "fast=5,9"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["grid"] == {
        "axes": [{"key": "fast", "values": [5, 9], "count": 2}],
        "trials": 2,
        "summary": "2 sets over fast ×2",
    }
    deflated = payload["deflated"]
    assert deflated["trials"] == 2
    assert deflated["windows"] == 2
    assert deflated["spread_known"] is True
    assert deflated["penalty_r"] >= 0
    assert deflated["deflated_r"] <= deflated["mean_r"]
    leaders = {item["mean_expectancy_r"] for item in payload["combinations"]}
    assert deflated["mean_r"] in leaders


def test_walk_forward_endpoint_single_default_set_has_no_grid_axes(client):
    response = client.get(
        "/api/stats/walk-forward", params={"windows": 2, "days": 1, "bars": 60}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["grid"] == {"axes": [], "trials": 1, "summary": "single default set"}
    # One set: the selection drift is zero, so the penalty is the plain
    # two-sided 95% band around its own mean.  The corrected mean can never
    # look better than the raw one.
    deflated = payload["deflated"]
    assert deflated["trials"] == 1
    assert deflated["spread_known"] is True
    assert deflated["deflated_r"] <= deflated["mean_r"]


def test_walk_forward_keys_lists_numeric_parameters_with_bounds(client):
    response = client.get("/api/stats/walk-forward/keys", params={"strategy": "donchian"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["schema"] == "ezur-bot.walk-forward-keys.v1"
    assert payload["strategy"] == "donchian"
    keys = {item["key"]: item for item in payload["keys"]}
    assert "channel" in keys and "rr" in keys
    assert keys["channel"]["type"] == "integer"
    assert keys["channel"]["minimum"] == 5 and keys["channel"]["maximum"] == 300
    assert keys["channel"]["default"] == 20
    assert keys["rr"]["type"] == "number"
    assert keys["rr"]["exclusive_minimum"] == 0 and keys["rr"]["maximum"] == 10
    unknown = client.get("/api/stats/walk-forward/keys", params={"strategy": "ghost"})
    assert unknown.status_code == 422
    switches = client.get("/api/stats/walk-forward/keys", params={"strategy": "null"})
    assert switches.json()["keys"] == []


def test_walk_forward_export_is_canonical_and_matches_the_lab(client):
    params = {"windows": 2, "days": 1, "bars": 60, "grid": "fast=5,9"}
    lab = client.get("/api/stats/walk-forward", params=params)
    first = client.get("/api/stats/walk-forward/export", params=params)
    again = client.get("/api/stats/walk-forward/export", params=params)
    assert first.status_code == 200
    assert first.headers["content-type"].startswith("application/json")
    assert 'filename="ezur-bot-walk-forward-' in first.headers["content-disposition"]
    assert first.text == again.text
    assert first.text.endswith("\n") and "\r" not in first.text
    body = first.text.rstrip("\n")
    assert ": " not in body.replace(": ", "", 0) or '","' in body
    parsed = json.loads(first.text)
    assert parsed == lab.json()
    text = json.dumps(parsed, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    assert first.text == text
    bad = client.get("/api/stats/walk-forward/export", params={"grid": "fast"})
    assert bad.status_code == 422
    over = client.get(
        "/api/stats/walk-forward/export",
        params={"windows": 2, "days": 1, "bars": 30, "grid": "fast=2,3,4,5,6,7;slow=21,22,23"},
    )
    assert over.status_code == 422
