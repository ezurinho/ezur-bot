"""El watchdog no puede correr dos veces sobre el mismo perfil."""

import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

from server.config import AlertsConfig, Settings
from server.instance_lock import InstanceAlreadyRunning

ROOT = Path(__file__).resolve().parents[1]


def _watchdog():
    spec = importlib.util.spec_from_file_location(
        "ezur_watchdog", ROOT / "scripts" / "watchdog.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_el_lock_del_watchdog_rechaza_una_segunda_instancia(tmp_path):
    watchdog = _watchdog()
    path = tmp_path / "watchdog.lock"

    first = watchdog.instance_lock(path)
    try:
        with pytest.raises(InstanceAlreadyRunning):
            watchdog.instance_lock(path)
    finally:
        first.release()


def test_el_watchdog_usa_el_canal_local_con_ruta_del_proyecto(monkeypatch):
    watchdog = _watchdog()
    settings = Settings(
        alerts=AlertsConfig(
            enabled=True,
            file_path="data/alerts.jsonl",
            desktop_toast=False,
        )
    )
    monkeypatch.setattr(watchdog, "load_settings", lambda *args, **kwargs: settings)

    notifier = watchdog.build_alerts()

    assert notifier is not None
    assert notifier.channel == "file"
    assert Path(notifier.local_path) == (watchdog.ROOT / "data" / "alerts.jsonl").resolve()
    notifier.close()


def test_el_watchdog_no_crea_canal_si_las_alertas_estan_apagadas(monkeypatch):
    watchdog = _watchdog()
    monkeypatch.setattr(
        watchdog, "load_settings", lambda *args, **kwargs: Settings()
    )

    assert watchdog.build_alerts() is None


def test_el_watchdog_usa_el_archivo_local_si_el_perfil_es_invalido(monkeypatch, tmp_path):
    watchdog = _watchdog()
    bad = tmp_path / "config.json"
    bad.write_text("{esto no es json", encoding="utf-8")
    monkeypatch.setattr(watchdog, "PROFILE", bad)

    notifier = watchdog.build_alerts()

    assert notifier is not None
    assert notifier.channel == "file"
    assert Path(notifier.local_path) == (watchdog.ROOT / "data" / "alerts.jsonl").resolve()
    notifier.close()


def test_el_watchdog_construye_el_deadman_desde_el_perfil(monkeypatch):
    watchdog = _watchdog()
    settings = Settings(
        alerts=AlertsConfig(
            deadman_url="https://hc-ping.test/token",
            deadman_interval_s=300,
            timeout_s=2,
        )
    )
    monkeypatch.setattr(watchdog, "load_settings", lambda *args, **kwargs: settings)
    monkeypatch.delenv("EZUR_DEADMAN_URL", raising=False)
    monkeypatch.delenv("TERMINAL_DEADMAN_URL", raising=False)

    heartbeat = watchdog.build_deadman()

    assert heartbeat is not None
    assert heartbeat.url == "https://hc-ping.test/token"
    assert heartbeat.interval_s == 300
    heartbeat.stop()


def test_el_deadman_del_watchdog_admite_override_por_entorno(monkeypatch):
    watchdog = _watchdog()
    settings = Settings(
        alerts=AlertsConfig(
            deadman_url="https://hc-ping.test/config",
            deadman_interval_s=60,
        )
    )
    monkeypatch.setattr(watchdog, "load_settings", lambda *args, **kwargs: settings)
    monkeypatch.setenv("EZUR_DEADMAN_URL", "https://hc-ping.test/entorno")
    monkeypatch.setenv("EZUR_DEADMAN_INTERVAL_S", "120")

    heartbeat = watchdog.build_deadman()

    assert heartbeat is not None
    assert heartbeat.url == "https://hc-ping.test/entorno"
    assert heartbeat.interval_s == 120
    heartbeat.stop()


def test_sin_url_el_deadman_queda_apagado(monkeypatch):
    watchdog = _watchdog()
    monkeypatch.setattr(
        watchdog, "load_settings", lambda *args, **kwargs: Settings()
    )
    monkeypatch.delenv("EZUR_DEADMAN_URL", raising=False)
    monkeypatch.delenv("TERMINAL_DEADMAN_URL", raising=False)

    assert watchdog.build_deadman() is None


class _FakeNotifier:
    def __init__(self):
        self.calls = []

    def enqueue(self, level, category, message, meta, *, force=False):
        self.calls.append((level, category, message, meta, force))
        return True

    def close(self):
        pass


def test_los_avisos_del_watchdog_son_de_sistema_y_no_los_filtra_el_nivel():
    watchdog = _watchdog()
    notifier = _FakeNotifier()

    assert watchdog.notify(notifier, "warn", "falló el servidor", {"detail": "x"}) is True
    assert notifier.calls == [
        ("warn", "system", "falló el servidor", {"detail": "x"}, True)
    ]
    assert watchdog.notify(None, "warn", "sin canal") is False


def _http_error(payload: dict) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(
        "http://127.0.0.1:8765/api/ready",
        503,
        "Not Ready",
        {},
        io.BytesIO(json.dumps(payload).encode("utf-8")),
    )


def test_la_gracia_de_arranque_no_cuenta_como_caida(monkeypatch):
    watchdog = _watchdog()
    payload = {
        "ready": False,
        "engine": {"status": "running"},
        "reasons": ["waiting_first_bar"],
        "message": "esperando la primera vela viva",
        "startup": {"in_grace": True},
    }
    monkeypatch.setattr(
        watchdog.urllib.request,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(_http_error(payload)),
    )

    assert watchdog.readiness_fault() == (False, "starting")


def test_sin_primera_vela_tras_la_gracia_si_es_un_fallo(monkeypatch):
    watchdog = _watchdog()
    payload = {
        "ready": False,
        "engine": {"status": "running"},
        "reasons": ["feed_no_data"],
        "message": "el feed no entregó la primera vela viva",
        "startup": {"in_grace": False},
    }
    monkeypatch.setattr(
        watchdog.urllib.request,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(_http_error(payload)),
    )

    assert watchdog.readiness_fault() == (
        True,
        "el feed no entregó la primera vela viva",
    )


def test_wait_ready_espera_a_que_termine_la_gracia(monkeypatch):
    watchdog = _watchdog()
    answers = iter([("starting", "starting"), ("ready", "ready")])
    calls = {"n": 0}

    def fake_readiness():
        calls["n"] += 1
        return next(answers)

    monkeypatch.setattr(watchdog, "readiness_state", fake_readiness)
    monkeypatch.setattr(watchdog.time, "sleep", lambda _: None)

    assert watchdog.wait_ready(5) == ("ready", "ready")
    assert calls["n"] == 2


@pytest.mark.parametrize(
    "code",
    [
        "config_invalid",
        "equity_mismatch",
        "promotion_blocked",
        "auto_start_failed",
    ],
)
def test_los_bloqueos_de_arranque_alertan_sin_reiniciar(monkeypatch, code):
    watchdog = _watchdog()
    message = f"motivo {code}"
    payload = {
        "ready": False,
        "engine": {"status": "stopped"},
        "reasons": ["engine_stopped", "startup_blocked"],
        "startup_block": {"code": code, "message": message},
    }
    monkeypatch.setattr(
        watchdog.urllib.request,
        "urlopen",
        lambda *args, **kwargs: (_ for _ in ()).throw(_http_error(payload)),
    )

    assert watchdog.readiness_state() == ("blocked", message)
    assert watchdog.readiness_fault() == (False, message)


def test_wait_ready_deja_vivo_un_arranque_bloqueado(monkeypatch):
    watchdog = _watchdog()
    monkeypatch.setattr(
        watchdog,
        "readiness_state",
        lambda: ("blocked", "la equity no cuadra con el libro"),
    )
    monkeypatch.setattr(watchdog.time, "sleep", lambda _: None)

    assert watchdog.wait_ready(5) == ("blocked", "la equity no cuadra con el libro")


def test_el_watchdog_avisa_un_bloqueo_sin_reiniciar(monkeypatch, tmp_path):
    watchdog = _watchdog()
    notifier = _FakeNotifier()
    monkeypatch.setattr(watchdog, "LOG_PATH", tmp_path / "watchdog.log")

    class _Lock:
        def release(self):
            pass

    monkeypatch.setattr(watchdog, "instance_lock", lambda: _Lock())
    monkeypatch.setattr(watchdog, "build_alerts", lambda: notifier)
    monkeypatch.setattr(watchdog, "build_deadman", lambda: None)
    monkeypatch.setattr(
        watchdog,
        "readiness_state",
        lambda: ("blocked", "configuración inválida en config.json"),
    )
    monkeypatch.setattr(
        watchdog,
        "start_server",
        lambda: (_ for _ in ()).throw(AssertionError("no debe reiniciar")),
    )

    def stop(_seconds):
        raise KeyboardInterrupt

    monkeypatch.setattr(watchdog.time, "sleep", stop)

    assert watchdog.main() == 0
    assert notifier.calls == [
        (
            "warn",
            "system",
            "watchdog: motor parado sin reiniciar (configuración inválida en config.json)",
            {"detail": "configuración inválida en config.json", "restart": False},
            True,
        )
    ]
