"""Watchdog del dashboard.

Comprueba ``/health`` cada pocos segundos. Si el proceso deja de responder,
mata solo el PID que ocupa el puerto 8765 y relanza ``run.py`` con el perfil
``okx``. El watchdog nunca llama a ``/api/bot/start``: el paper se reanuda o no
según el ``auto_start`` del perfil, que en ``okx`` está en ``true``.

También puede enviar el latido dead-man configurado en ``alerts.deadman_url``.
Ese latido va aquí, no en el motor: si el equipo, la red o el watchdog se caen,
los pings dejan de llegar y el servicio externo alerta.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from server.alerts import WebhookNotifier, build_notifier  # noqa: E402
from server.config import AlertsConfig, load_settings  # noqa: E402
from server.deadman import DeadmanHeartbeat  # noqa: E402
from server.env import env  # noqa: E402
from server.instance_lock import InstanceAlreadyRunning, InstanceLock  # noqa: E402
from server.readiness import STARTUP_GRACE_S  # noqa: E402

PROFILE = ROOT / "profiles" / "okx" / "config.json"
DATABASE = ROOT / "profiles" / "okx" / "terminal.db"
LOG_PATH = ROOT / "data" / "watchdog.log"
SERVER_LOG = ROOT / "data" / "paper-15m-server.log"
HOST = "127.0.0.1"
PORT = 8765
READY_URL = f"http://{HOST}:{PORT}/api/ready"
LOCK_PATH = ROOT / "data" / "watchdog.lock"
CHECK_INTERVAL = 5.0
FAILURES_BEFORE_RESTART = 3
RESTART_COOLDOWN = 30.0
# El arranque no está sano hasta que llega la primera vela viva. Se espera la
# gracia completa más un margen para que el proceso y el primer sondeo cierren.
START_TIMEOUT = STARTUP_GRACE_S + 30.0


def instance_lock(path: str | Path | None = None) -> InstanceLock:
    """Lock de instancia única: el segundo watchdog sale sin reiniciar nada."""
    return InstanceLock(path or LOCK_PATH).acquire()


def build_alerts() -> WebhookNotifier | None:
    """El mismo canal local que usa el motor, con la ruta relativa al proyecto.

    Si el perfil es inválido, no se puede leer qué canal eligió el operador.
    En ese caso se usa el archivo local por defecto: el aviso de configuración
    inválida no puede depender de la configuración que está rota.
    """
    try:
        invalid = False

        def _invalid(_message: str) -> None:
            nonlocal invalid
            invalid = True

        settings = load_settings(PROFILE, on_error=_invalid)
        alerts = settings.alerts
        if invalid:
            alerts = AlertsConfig(
                enabled=True,
                channel="file",
                file_path="data/alerts.jsonl",
                desktop_toast=True,
            )
        if not getattr(alerts, "enabled", False):
            return None
        path = Path(getattr(alerts, "file_path", "data/alerts.jsonl"))
        if not path.is_absolute():
            path = ROOT / path
        config = alerts.model_copy(update={"file_path": str(path)})
        notifier = build_notifier(
            config,
            on_failure=lambda reason: logging.error("alerta no entregada: %s", reason),
        )
        if notifier is None:
            logging.warning("alertas activadas, pero el canal configurado no sirve")
        return notifier
    except Exception:  # noqa: BLE001 - el watchdog debe seguir vigilando
        logging.exception("no pude construir el canal de alertas del watchdog")
        return None


def build_deadman() -> DeadmanHeartbeat | None:
    """Construye el latido externo si el perfil o el entorno dan una URL.

    Va en el watchdog, no en el motor: una caída del equipo, de la red o del
    propio vigilante detiene los pings. El servidor caído ya lo cubre el
    watchdog con su readiness; este canal cubre el silencio total.
    """
    try:
        alerts = load_settings(PROFILE).alerts
        url = env("DEADMAN_URL") or getattr(alerts, "deadman_url", None)
        if not url:
            return None
        configured_interval = float(getattr(alerts, "deadman_interval_s", 60.0))
        raw_interval = env("DEADMAN_INTERVAL_S")
        interval = configured_interval
        if raw_interval:
            try:
                interval = float(raw_interval)
            except ValueError:
                logging.warning(
                    "EZUR_DEADMAN_INTERVAL_S inválido; uso el intervalo del perfil"
                )
        heartbeat = DeadmanHeartbeat(
            url,
            interval_s=interval,
            timeout_s=float(getattr(alerts, "timeout_s", 5.0)),
        )
        logging.info("dead-man activo; intervalo %.0f s", heartbeat.interval_s)
        return heartbeat
    except Exception:  # noqa: BLE001 - un monitor roto no puede tumbar el watchdog
        logging.exception("no pude construir el dead-man; sigo vigilando")
        return None


def notify(
    notifier: WebhookNotifier | None,
    level: str,
    message: str,
    meta: dict | None = None,
) -> bool:
    """Aviso de sistema, sin depender del nivel mínimo configurado."""
    if notifier is None:
        return False
    try:
        return bool(
            notifier.enqueue(level, "system", message, meta or {}, force=True)
        )
    except Exception:  # noqa: BLE001 - una alerta rota no puede tumbar el watchdog
        logging.exception("no pude encolar la alerta del watchdog")
        return False


def startup_in_progress(payload: dict) -> bool:
    """La gracia de arranque no es un fallo, pero tampoco es readiness."""
    startup = payload.get("startup") or {}
    reasons = {str(reason) for reason in (payload.get("reasons") or [])}
    return bool(startup.get("in_grace")) and reasons == {"waiting_first_bar"}


def readiness_detail(payload: dict, fallback: str) -> str:
    """Mensaje legible para el log y la alerta, sin perder los códigos."""
    message = payload.get("message")
    if message:
        return str(message)
    reasons = payload.get("reasons") or [fallback]
    return ",".join(str(reason) for reason in reasons)


def payload_startup_block(payload: dict) -> dict | None:
    """Bloqueo de arranque explícito; una parada deliberada, no una caída."""
    block = payload.get("startup_block")
    return block if isinstance(block, dict) else None


def startup_block_detail(block: dict) -> str:
    return str(block.get("message") or block.get("code") or "arranque bloqueado")


def readiness_state() -> tuple[str, str]:
    """Clasifica el proceso: ready, starting, idle, blocked o fault.

    `blocked` es una parada por configuración, equity, promoción o fallo de
    autoarranque: se avisa una vez, pero no se reinicia. `idle` sigue siendo
    una parada manual o `auto_start: false`: no se avisa ni se reinicia.

    `fault` sí autoriza el reinicio: el motor dice `running` y no está listo,
    o el proceso no responde. La gracia de arranque se devuelve como
    `starting` para no confundirla con ninguno de los dos.
    """
    try:
        with urllib.request.urlopen(READY_URL, timeout=2) as response:
            payload = json.loads(response.read().decode("utf-8"))
            block = payload_startup_block(payload)
            if block is not None:
                return "blocked", startup_block_detail(block)
            if response.status == 200 and payload.get("ready"):
                return "ready", "ready"
            status = (payload.get("engine") or {}).get("status")
            if status in {"stopped", "paused", "idle"}:
                return "idle", f"engine_{status}"
            if startup_in_progress(payload):
                return "starting", "starting"
            return "fault", readiness_detail(payload, "not_ready")
    except urllib.error.HTTPError as error:
        try:
            payload = json.loads(error.read().decode("utf-8"))
        except (OSError, ValueError):
            payload = {}
        block = payload_startup_block(payload)
        if block is not None:
            return "blocked", startup_block_detail(block)
        status = (payload.get("engine") or {}).get("status")
        if status in {"stopped", "paused", "idle"}:
            return "idle", f"engine_{status}"
        if startup_in_progress(payload):
            return "starting", "starting"
        return "fault", readiness_detail(payload, f"http_{error.code}")
    except (OSError, ValueError, urllib.error.URLError):
        return "fault", "sin respuesta"


def readiness_fault() -> tuple[bool, str]:
    """Compatibilidad: solo `fault` autoriza el reinicio."""
    state, detail = readiness_state()
    return state == "fault", detail


def listening_pid() -> int | None:
    """PID que escucha en el puerto, solo si es el listener TCP."""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    for line in result.stdout.splitlines():
        parts = line.split()
        if (
            len(parts) >= 5
            and parts[0].upper() == "TCP"
            and f":{PORT}" in parts[1]
            and parts[3].upper() == "LISTENING"
        ):
            try:
                return int(parts[-1])
            except ValueError:
                continue
    return None


def stop_listener(pid: int) -> None:
    logging.warning("matando el proceso %s que ocupa el puerto %s", pid, PORT)
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
            check=False,
        )
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            logging.exception("no se pudo terminar el proceso %s", pid)


def start_server() -> subprocess.Popen[bytes]:
    env = os.environ.copy()
    env["EZUR_CONFIG_PATH"] = str(PROFILE)
    env["EZUR_DB_PATH"] = str(DATABASE)
    env["EZUR_HOST"] = HOST
    env["EZUR_PORT"] = str(PORT)
    env.pop("EZUR_OPEN", None)
    log = open(SERVER_LOG, "ab", buffering=0)
    try:
        return subprocess.Popen(
            [sys.executable, str(ROOT / "run.py")],
            cwd=str(ROOT),
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    finally:
        log.close()


def wait_ready(timeout: float) -> tuple[str, str]:
    """Espera el arranque y devuelve el estado final, no solo un booleano.

    Un `blocked` no es un timeout: el proceso hizo lo correcto al negarse a
    operar, así que el watchdog debe alertar y dejarlo vivo.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state, detail = readiness_state()
        if state in {"ready", "idle", "blocked"}:
            return state, detail
        if state == "starting":
            # El proceso responde, pero todavía no llegó la primera vela.
            time.sleep(1)
            continue
        time.sleep(1)
    return "timeout", ""


def main() -> int:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(LOG_PATH),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )
    try:
        lock = instance_lock()
    except InstanceAlreadyRunning as error:
        logging.warning("watchdog ya activo; no arranco otro: %s", error)
        return 0
    notifier = build_alerts()
    heartbeat = build_deadman()
    if heartbeat is not None:
        try:
            heartbeat.start()
        except Exception:  # noqa: BLE001 - el watchdog debe arrancar igual
            logging.exception("no pude arrancar el dead-man; sigo vigilando")
            heartbeat = None
    logging.info("watchdog iniciado; ready=%s", READY_URL)
    failures = 0
    failed_restarts = 0
    last_restart = 0.0
    last_blocked: str | None = None
    try:
        while True:
            state, detail = readiness_state()
            if state == "ready":
                if failures:
                    logging.info("servidor recuperado (%s)", detail)
                    notify(
                        notifier,
                        "info",
                        "watchdog: el servidor volvió a responder",
                        {"detail": detail},
                    )
                failures = 0
                failed_restarts = 0
                last_blocked = None
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "starting":
                # No es una caída, pero tampoco una recuperación: el feed
                # todavía no demostró que entrega su primera vela viva.
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "blocked":
                # El motor se negó a operar por una causa accionable. Reiniciar
                # no la arregla y solo ocultaría el motivo: se avisa una vez.
                failures = 0
                failed_restarts = 0
                if detail != last_blocked:
                    logging.error("motor parado sin reinicio: %s", detail)
                    notify(
                        notifier,
                        "warn",
                        f"watchdog: motor parado sin reiniciar ({detail})",
                        {"detail": detail, "restart": False},
                    )
                last_blocked = detail
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "idle":
                # Parada manual o `auto_start: false`: no es un fallo.
                failures = 0
                failed_restarts = 0
                last_blocked = None
                time.sleep(CHECK_INTERVAL)
                continue
            last_blocked = None
            failures += 1
            logging.warning(
                "readiness falló (%s/%s): %s",
                failures,
                FAILURES_BEFORE_RESTART,
                detail,
            )
            if failures == 1:
                notify(
                    notifier,
                    "warn",
                    f"watchdog: el servidor no está listo ({detail})",
                    {"detail": detail},
                )
            if failures < FAILURES_BEFORE_RESTART:
                time.sleep(CHECK_INTERVAL)
                continue
            now = time.monotonic()
            if now - last_restart < RESTART_COOLDOWN:
                time.sleep(CHECK_INTERVAL)
                continue
            last_restart = now
            failures = 0
            pid = listening_pid()
            notify(
                notifier,
                "warn",
                "watchdog: reiniciando el servidor",
                {"detail": detail, "pid": pid},
            )
            if pid is not None:
                stop_listener(pid)
                time.sleep(1)
            process = start_server()
            logging.info("servidor relanzado (pid wrapper=%s)", process.pid)
            outcome, outcome_detail = wait_ready(START_TIMEOUT)
            if outcome == "ready":
                failed_restarts = 0
                logging.info("servidor sano de nuevo")
                notify(
                    notifier,
                    "info",
                    "watchdog: servidor sano de nuevo",
                    {"pid": process.pid},
                )
            elif outcome == "idle":
                failed_restarts = 0
                logging.info("servidor arriba; motor detenido a propósito")
            elif outcome == "blocked":
                failed_restarts = 0
                last_blocked = outcome_detail
                logging.error("servidor arrancó parado sin reinicio: %s", outcome_detail)
                notify(
                    notifier,
                    "warn",
                    f"watchdog: motor parado sin reiniciar ({outcome_detail})",
                    {"detail": outcome_detail, "pid": process.pid, "restart": False},
                )
            else:
                failed_restarts += 1
                logging.error("el servidor no respondió tras %ss", START_TIMEOUT)
                notify(
                    notifier,
                    "error",
                    f"watchdog: el servidor no arrancó tras {START_TIMEOUT:.0f} s",
                    {"pid": process.pid, "failed_restarts": failed_restarts},
                )
                if failed_restarts >= 2:
                    notify(
                        notifier,
                        "error",
                        "watchdog: posible crash loop; revisa el log del servidor",
                        {"failed_restarts": failed_restarts},
                    )
                if process.poll() is None:
                    process.terminate()
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        logging.info("watchdog detenido")
        return 0
    finally:
        if heartbeat is not None:
            heartbeat.stop()
        if notifier is not None:
            notifier.close()
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
