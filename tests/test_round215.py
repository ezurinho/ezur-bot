"""0.2.15: the Brain explains what the Auto preset changed and why, with real numbers.

Covers:
* `live_preset` returns `base`, `basis` and `explained` from the real closed book;
* `explain_preset` keeps the sample-size and time-of-day rules honest;
* `GET /api/brain` serves the same evidence;
* an update swap keeps the paper data under the profile directory untouched.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from server import update
from server.auto_preset import MIN_SAMPLE, explain_preset
from server.brain import live_preset

NOON = datetime(2026, 12, 18, 16, 0, tzinfo=timezone.utc)
CLOSE = datetime(2026, 12, 18, 20, 30, tzinfo=timezone.utc)

WEAK = {
    "trades": 34,
    "win_rate": 0.38,
    "expectancy_r": 0.06,
    "max_drawdown": 600.0,
    "max_loss_streak": 3,
    "profit_factor": 1.08,
}
R_VALUES = [0.5, -1.0, 0.3, -1.0, 0.6, -0.9, 0.2, -1.0]


def test_live_preset_explains_the_move_from_base_with_real_numbers() -> None:
    preset = live_preset(WEAK, 25_000.0, R_VALUES, now=NOON)
    assert preset["risk_per_trade_pct"] == 0.5
    assert preset["max_trades_per_day"] == 2
    assert preset["base"] == {"risk_per_trade_pct": 1.0, "max_trades_per_day": 3, "max_daily_loss_pct": 3.0}
    basis = preset["basis"]
    assert basis["trades"] == 34
    assert basis["win_rate_pct"] == 38.0
    assert basis["expectancy_r"] == 0.06
    assert basis["profit_factor"] == 1.08
    assert basis["drawdown_pct"] == 2.4
    assert basis["loss_streak"] == 3
    assert basis["volatility"] is not None and 0.5 < basis["volatility"] < 1.0
    assert basis["bucket"] == "midday"
    rows = {row["label"]: row for row in preset["explained"]}
    assert set(rows) == {"edge", "risk history", "session"}
    assert "win rate 38.0%" in rows["edge"]["text"]
    assert "expectancy +0.06R" in rows["edge"]["text"]
    assert "over 34 closed trades" in rows["edge"]["text"]
    assert rows["edge"]["tone"] == "bad"
    assert "drawdown 2.4% of 25,000" in rows["risk history"]["text"]
    assert "worst losing streak 3" in rows["risk history"]["text"]
    assert "R dispersion" in rows["risk history"]["text"]
    assert rows["risk history"]["tone"] == "bad"
    assert rows["session"]["text"] == "midday hour: no time trim"


def test_steady_edge_is_good_and_close_hour_is_named() -> None:
    strong = {
        "trades": 30,
        "win_rate": 0.6,
        "expectancy_r": 0.2,
        "max_drawdown": 300.0,
        "max_loss_streak": 1,
        "profit_factor": 1.7,
    }
    preset = live_preset(strong, 25_000.0, [0.5, -0.4, 0.6, -0.3, 0.5], now=CLOSE)
    rows = {row["label"]: row for row in preset["explained"]}
    assert rows["edge"]["tone"] == "good"
    assert "win rate 60.0%" in rows["edge"]["text"]
    assert rows["session"]["text"].startswith("close hour")


def test_small_sample_keeps_the_base_preset_and_says_so() -> None:
    few = {"trades": 4, "win_rate": 0.0, "expectancy_r": -1.0, "max_drawdown": 100.0, "max_loss_streak": 4, "profit_factor": 0.0}
    preset = live_preset(few, 25_000.0, [-1.0, -1.0, -1.0, -1.0], now=NOON)
    assert preset["risk_per_trade_pct"] == 1.0
    assert preset["max_trades_per_day"] == 3
    rows = {row["label"]: row for row in preset["explained"]}
    assert set(rows) == {"sample", "session"}
    assert f"4 of {MIN_SAMPLE} closed trades" in rows["sample"]["text"]
    assert "sample too small" in rows["sample"]["text"]

    empty = explain_preset({}, 25_000.0, [], bucket="midday")
    assert empty[0]["label"] == "sample"
    assert "no closed trades yet" in empty[0]["text"]


def test_brain_endpoint_returns_the_preset_evidence(client: TestClient) -> None:
    body = client.get("/api/brain").json()
    preset = body["preset"]
    assert preset["base"] == {"risk_per_trade_pct": 1.0, "max_trades_per_day": 3, "max_daily_loss_pct": 3.0}
    assert preset["basis"]["trades"] == 0
    assert preset["explained"][0]["label"] == "sample"
    labels = [row["label"] for row in preset["explained"]]
    assert "session" in labels


def test_update_swap_keeps_the_paper_data_untouched(tmp_path: Path) -> None:
    """Old installed exe -> new release: only the exe moves, the profile data stays."""
    installed = tmp_path / "Programs" / "ezur" / "ezur.exe"
    installed.parent.mkdir(parents=True)
    installed.write_bytes(b"ezur 0.2.14")
    data = tmp_path / "ezur" / "profiles" / "okx"
    data.mkdir(parents=True)
    db = data / "terminal.db"
    db.write_bytes(b"paper history 0.2.14")
    config = data / "config.json"
    config.write_text('{"risk": {"risk_per_trade_pct": 0.5}}', encoding="utf-8")
    new_bytes = b"ezur 0.2.15 build"
    launched: list[tuple[Path, int | None]] = []

    result = update.install(
        {
            "available": True,
            "latest": "0.2.15",
            "asset_url": "https://example.test/ezur.exe",
            "digest": "sha256:" + hashlib.sha256(new_bytes).hexdigest(),
            "signature_ok": True,
            "installable": True,
        },
        installed,
        download=lambda url, path: path.write_bytes(new_bytes),
        launch=lambda path, port=None: launched.append((path, port)),
        frozen=True,
        port=8765,
        installed=installed,
    )
    assert result["installed"] is True
    assert installed.read_bytes() == new_bytes
    assert launched == [(installed, 8765)]
    assert db.read_bytes() == b"paper history 0.2.14", "the paper book must survive the swap"
    assert config.read_text(encoding="utf-8") == '{"risk": {"risk_per_trade_pct": 0.5}}'
