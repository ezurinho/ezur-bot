"""El watchdog no puede correr dos veces sobre el mismo perfil."""

import importlib.util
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


def test_los_avisos_del_watchdog_son_de_sistema_y_no_los_filtra_el_nivel():
    watchdog = _watchdog()
    notifier = _FakeNotifier()

    assert watchdog.notify(notifier, "warn", "falló el servidor", {"detail": "x"}) is True
    assert notifier.calls == [
        ("warn", "system", "falló el servidor", {"detail": "x"}, True)
    ]
    assert watchdog.notify(None, "warn", "sin canal") is False
