"""The feed health record: counters, atomic replace and a failed write."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from server.health import HealthLog, read_health

NOW = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)


def test_a_record_exists_before_the_first_poll(tmp_path):
    HealthLog(tmp_path / "health.json", clock=lambda: NOW.timestamp())

    payload = read_health(tmp_path / "health.json")
    assert payload["status"] == "starting"
    assert payload["polls"] == 0
    assert payload["last_bar"] is None
    assert payload["mode"] == "paper"


def test_an_unaligned_round_is_counted_apart_from_an_empty_one(tmp_path):
    log = HealthLog(tmp_path / "health.json", clock=lambda: NOW.timestamp())
    log.poll_ok(last_bar=NOW, latency_s=0.1, now=NOW.timestamp())
    log.poll_unaligned()

    payload = read_health(tmp_path / "health.json")
    assert payload["unaligned_polls"] == 1
    assert payload["empty_polls"] == 0


def test_a_short_warmup_keeps_the_largest_shortfall(tmp_path):
    log = HealthLog(tmp_path / "health.json")

    log.history_short(12)
    log.history_short(4)

    payload = read_health(tmp_path / "health.json")
    assert payload["history_short_bars"] == 12


def test_a_lagging_symbol_is_named_and_cleared(tmp_path):
    log = HealthLog(tmp_path / "health.json")

    log.lagging(["ALT"], 15)
    payload = read_health(tmp_path / "health.json")
    assert payload["lagging_symbols"] == ["ALT"]
    assert payload["lagging_s"] == 15

    log.lagging([])
    assert read_health(tmp_path / "health.json")["lagging_symbols"] == []


def test_a_good_poll_records_the_candle_and_the_latency(tmp_path):
    log = HealthLog(tmp_path / "health.json")

    log.poll_ok(last_bar=NOW, latency_s=0.25, now=NOW.timestamp())

    payload = read_health(tmp_path / "health.json")
    assert payload["status"] == "ok"
    assert payload["mode"] == "paper"
    assert payload["last_bar"] == NOW.isoformat()
    assert payload["last_bar_age_s"] == 0
    assert payload["latency_ms"] == 250.0
    assert payload["consecutive_errors"] == 0


def test_errors_in_a_row_reset_after_a_good_poll(tmp_path):
    log = HealthLog(tmp_path / "health.json")
    log.poll_failed(OSError("venue down"), now=NOW.timestamp())
    log.poll_failed(OSError("venue down"), now=NOW.timestamp())

    assert log.snapshot()["consecutive_errors"] == 2
    assert log.snapshot()["total_errors"] == 2

    log.poll_ok(last_bar=NOW, latency_s=0.1, now=NOW.timestamp())
    payload = log.snapshot()
    assert payload["consecutive_errors"] == 0
    assert payload["total_errors"] == 2
    assert payload["last_error"] is None


def test_quote_errors_have_their_own_counter(tmp_path):
    log = HealthLog(tmp_path / "health.json")
    log.poll_ok(last_bar=NOW, latency_s=0.1, now=NOW.timestamp())

    log.quote_failed(OSError("ticker down"))

    payload = log.snapshot()
    assert payload["status"] == "ok"
    assert payload["quote_failures"] == 1
    assert payload["last_quote_error"] == "ticker down"
    log.quote_ok()
    assert log.snapshot()["last_quote_error"] is None
    assert log.snapshot()["quote_polls"] == 1


def test_an_empty_poll_is_counted_apart_from_an_error(tmp_path):
    log = HealthLog(tmp_path / "health.json")
    log.poll_ok(last_bar=NOW, latency_s=0.1)
    log.poll_empty()

    payload = log.snapshot()
    assert payload["empty_polls"] == 1
    assert payload["status"] == "ok"
    assert payload["consecutive_errors"] == 0


def test_a_feed_restart_is_counted_with_its_wait(tmp_path):
    log = HealthLog(tmp_path / "health.json")
    log.poll_ok(last_bar=NOW, latency_s=0.1, now=NOW.timestamp())

    log.feed_restarted(4.2, error=OSError("venue down"))

    payload = read_health(tmp_path / "health.json")
    assert payload["feed_restarts"] == 1
    assert payload["last_retry_s"] == 4.2
    assert payload["last_error"] == "venue down"


def test_the_file_is_replaced_and_no_temporary_stays(tmp_path):
    log = HealthLog(tmp_path / "health.json")

    log.poll_ok(last_bar=NOW, latency_s=0.1)

    assert [path.name for path in tmp_path.iterdir()] == ["health.json"]
    payload = json.loads((tmp_path / "health.json").read_text(encoding="utf-8"))
    assert payload["status"] == "ok"


def test_a_failed_write_keeps_the_last_good_record(tmp_path, monkeypatch):
    path = tmp_path / "health.json"
    log = HealthLog(path)
    log.poll_ok(last_bar=NOW, latency_s=0.1, now=NOW.timestamp())
    before = path.read_text(encoding="utf-8")

    def full_disk(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("server.health.os.replace", full_disk)
    log.poll_failed("boom", now=NOW.timestamp())

    assert path.read_text(encoding="utf-8") == before
    assert not (tmp_path / "health.json.tmp").exists()


def test_read_health_ignores_a_missing_or_broken_file(tmp_path):
    assert read_health(tmp_path / "missing.json") is None
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert read_health(broken) is None
