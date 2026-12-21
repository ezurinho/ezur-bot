"""Round 0.2.26: the feed freshness chip on the Auto Trading page.

`feed_status()` in `server/brain.py` turns the age of the last candle the
engine received into one short line (`feed ok · last candle 42s ago`,
`feed delayed · last candle 4 min ago`, `feed stale · last candle 21 min ago`,
`feed unknown · waiting for the first candle`) and serves it through `feed` in
`GET /api/brain`. Junk never invents an age.

Paper book only: these tests never touch real money or the network.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from server.brain import feed_status

NOW = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[1]


def _at(seconds: float) -> datetime:
    return NOW - timedelta(seconds=seconds)


def test_feed_status_is_ok_up_to_three_minutes():
    row = feed_status(_at(42), now=NOW)
    assert row["state"] == "ok"
    assert row["text"] == "feed ok · last candle 42s ago"
    assert row["age_s"] == 42.0
    assert row["ts"] == _at(42).isoformat()
    assert feed_status(_at(180), now=NOW)["state"] == "ok"
    # naive stamps and ISO strings are read as UTC
    naive = feed_status(_at(5).replace(tzinfo=None), now=NOW)
    assert naive["state"] == "ok"
    assert feed_status(_at(10).isoformat().replace("+00:00", "Z"), now=NOW)["state"] == "ok"


def test_feed_status_is_delayed_then_stale():
    delayed = feed_status(_at(181), now=NOW)
    assert delayed["state"] == "delayed"
    assert delayed["text"] == "feed delayed · last candle 3 min ago"
    assert feed_status(_at(900), now=NOW)["state"] == "delayed"
    stale = feed_status(_at(901), now=NOW)
    assert stale["state"] == "stale"
    assert stale["text"] == "feed stale · last candle 15 min ago"
    hour = feed_status(_at(2 * 3600 + 600), now=NOW)
    assert hour["state"] == "stale"
    assert hour["text"] == "feed stale · last candle 2h 10m ago"
    # the engine's own verdict wins when it is sharper
    assert feed_status(_at(10), quality="degraded", now=NOW)["state"] == "delayed"
    assert feed_status(_at(10), quality="stale", now=NOW)["state"] == "stale"


def test_feed_status_never_invents_an_age():
    unknown = feed_status(None, now=NOW)
    assert unknown == {
        "ts": None,
        "age_s": None,
        "state": "unknown",
        "text": "feed unknown · waiting for the first candle",
    }
    assert feed_status("not a date", now=NOW)["state"] == "unknown"
    assert feed_status("", now=NOW)["age_s"] is None
    assert feed_status(12345, now=NOW)["state"] == "unknown"
    assert feed_status(None, quality="stale", now=NOW)["state"] == "stale"
    # future stamps clamp to zero, never negative
    assert feed_status(NOW + timedelta(seconds=30), now=NOW)["age_s"] == 0.0


def test_brain_endpoint_serves_the_feed_chip(client: TestClient):
    engine = client.app.state.engine
    engine.state.last_bar_ts = datetime.now(timezone.utc) - timedelta(seconds=20)
    engine.state.quality = "ok"
    body = client.get("/api/brain").json()
    feed = body["feed"]
    assert set(feed) == {"ts", "age_s", "state", "text"}
    assert feed["state"] == "ok"
    assert feed["text"].startswith("feed ok · last candle ")
    assert feed["age_s"] >= 20.0

    engine.state.last_bar_ts = datetime.now(timezone.utc) - timedelta(minutes=40)
    engine.state.quality = "stale"
    stale = client.get("/api/brain").json()["feed"]
    assert stale["state"] == "stale"
    assert stale["text"].startswith("feed stale · last candle ")


def test_api_wires_feed_status_into_brain():
    api = (ROOT / "server" / "api.py").read_text(encoding="utf-8")
    assert "feed_status," in api
    assert 'getattr(engine.state, "last_bar_ts", None)' in api
    assert '"feed": feed_health,' in api
