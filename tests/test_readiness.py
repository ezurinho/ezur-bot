"""Readiness: motor en marcha, latido y feed frescos, sin reiniciar paradas."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from server.readiness import assess, feed_health

NOW = datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)


class FakeStore:
    def __init__(self, heartbeat: datetime | None) -> None:
        self.heartbeat = heartbeat

    def kv_get(self, key: str) -> datetime | None:
        return self.heartbeat if key == "heartbeat" else None


def fake_engine(
    status: str = "running",
    last_bar: datetime | None = None,
    first_live: datetime | None = None,
    run_started: datetime | None = None,
    startup_block: dict | None = None,
):
    return SimpleNamespace(
        state=SimpleNamespace(status=status, last_bar_ts=last_bar),
        mode="paper",
        _first_live_bar_ts=first_live,
        _run_started_at=run_started,
        startup_block=startup_block,
    )


def test_running_con_latido_y_vela_viva_frescos_esta_listo():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(minutes=2),
            first_live=NOW - timedelta(minutes=2),
            run_started=NOW - timedelta(minutes=10),
        ),
        FakeStore(NOW - timedelta(seconds=20)),
        now=NOW,
    )

    assert result["ready"] is True
    assert result["reasons"] == []
    assert result["heartbeat_age_s"] == 20.0
    assert result["last_bar_age_s"] == 120.0
    assert result["startup"]["first_live_bar"] is True
    assert result["startup"]["in_grace"] is False


def test_un_latido_viejo_no_esta_listo():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(minutes=2),
            first_live=NOW - timedelta(minutes=2),
            run_started=NOW - timedelta(minutes=10),
        ),
        FakeStore(NOW - timedelta(hours=2)),
        now=NOW,
    )

    assert result["ready"] is False
    assert "heartbeat_stale" in result["reasons"]


def test_un_feed_viejo_no_esta_listo():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(hours=2),
            first_live=NOW - timedelta(hours=2),
            run_started=NOW - timedelta(hours=3),
        ),
        FakeStore(NOW - timedelta(seconds=5)),
        now=NOW,
    )

    assert result["ready"] is False
    assert "feed_stale" in result["reasons"]


def test_un_motor_parado_no_esta_listo_pero_se_distingue():
    result = assess(fake_engine(status="stopped"), FakeStore(NOW), now=NOW)

    assert result["ready"] is False
    assert result["reasons"] == ["engine_stopped"]
    assert result["engine"]["status"] == "stopped"
    assert result["startup_block"] is None


def test_un_arranque_bloqueado_no_esta_listo_y_expone_el_motivo():
    block = {
        "code": "config_invalid",
        "message": "configuración inválida en config.json",
    }
    result = assess(
        fake_engine(status="stopped", startup_block=block),
        FakeStore(NOW),
        now=NOW,
    )

    assert result["ready"] is False
    assert "startup_blocked" in result["reasons"]
    assert result["startup_block"] == block
    assert result["message"] == block["message"]
    assert result["startup"]["in_grace"] is False


def test_arranque_con_backfill_pero_sin_vela_viva_no_esta_listo():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(minutes=5),
            first_live=None,
            run_started=NOW - timedelta(seconds=30),
        ),
        FakeStore(NOW - timedelta(seconds=10)),
        now=NOW,
    )

    assert result["ready"] is False
    assert result["reasons"] == ["waiting_first_bar"]
    assert result["startup"]["in_grace"] is True
    assert result["startup"]["first_live_bar"] is False
    assert result["startup"]["remaining_s"] == 90.0
    assert "first live bar" in result["message"]


def test_sin_primera_vela_tras_la_gracia_es_un_fallo_de_feed():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(minutes=5),
            run_started=NOW - timedelta(seconds=121),
        ),
        FakeStore(NOW - timedelta(seconds=10)),
        now=NOW,
    )

    assert result["ready"] is False
    assert result["reasons"] == ["feed_no_data"]
    assert result["startup"]["in_grace"] is False
    assert "did not deliver the first live bar" in result["message"]


def test_sin_heartbeat_guardado_no_esta_listo():
    result = assess(
        fake_engine(
            last_bar=NOW - timedelta(minutes=2),
            first_live=NOW - timedelta(minutes=2),
            run_started=NOW - timedelta(minutes=10),
        ),
        FakeStore(None),
        now=NOW,
    )

    assert result["ready"] is False
    assert "heartbeat_missing" in result["reasons"]


def test_feed_health_expone_fallos_y_recuperacion():
    feed = SimpleNamespace(
        name="okx",
        polls=120,
        failures=2,
        last_error="timeout de OKX",
    )

    result = feed_health(feed)

    assert result == {
        "name": "okx",
        "polls": 120,
        "failures": 2,
        "last_error": "timeout de OKX",
        "recovering": True,
    }


def test_feed_health_sin_adaptaador_y_sin_contadores():
    assert feed_health(None) is None
    assert feed_health(SimpleNamespace(name="csv")) == {
        "name": "csv",
        "polls": None,
        "failures": None,
        "last_error": None,
        "recovering": False,
    }
