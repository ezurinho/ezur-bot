"""Dashboard watchdog.

Checks ``/health`` every few seconds. If the process stops responding,
kill only the PID that occupies port 8765 and relaunch ``run.py`` with the profile
``okx``. Watchdog never calls ``/api/bot/start``: paper resumes or not
based on the profile's ``auto_start``, which in ``okx`` is in ``true``.

You can also send the dead-man heartbeat configured in ``alerts.deadman_url``.
That heartbeat goes here, not in the engine: if the equipment, the network or the watchdog goes down,
The pings stop arriving and the external service alerts."""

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

from server.paths import adopt_shared_profile, shared_profile_dir  # noqa: E402

# The one account folder shared with the exe and start_paper.vbs (0.2.02).
_SHARED = shared_profile_dir("okx")
PROFILE = _SHARED / "config.json"
DATABASE = _SHARED / "terminal.db"
LOG_PATH = ROOT / "data" / "watchdog.log"
SERVER_LOG = ROOT / "data" / "paper-15m-server.log"
HOST = "127.0.0.1"
PORT = 8765
READY_URL = f"http://{HOST}:{PORT}/api/ready"
LOCK_PATH = ROOT / "data" / "watchdog.lock"
CHECK_INTERVAL = 5.0
FAILURES_BEFORE_RESTART = 3
RESTART_COOLDOWN = 30.0
# The start is not healthy until the first live candle arrives. It is expected
# full grace plus a margin for the process and the first poll to close.
START_TIMEOUT = STARTUP_GRACE_S + 30.0


def instance_lock(path: str | Path | None = None) -> InstanceLock:
    """Single instance lock: The second watchdog exits without restarting anything."""
    return InstanceLock(path or LOCK_PATH).acquire()


def build_alerts() -> WebhookNotifier | None:
    """The same local channel that the engine uses, with the path relative to the project.

    If the profile is invalid, you cannot read which channel the operator chose.
    In that case the local file is used by default: the configuration notice
    invalid cannot depend on the configuration that is broken."""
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
            on_failure=lambda reason: logging.error("alert not delivered: %s", reason),
        )
        if notifier is None:
            logging.warning(
                "alerts activated, but the configured channel does not work"
            )
        return notifier
    except Exception:  # noqa: BLE001 - the watchdog must keep watching
        logging.exception("I couldn't build the watchdog alert channel")
        return None


def build_deadman() -> DeadmanHeartbeat | None:
    """Builds the external heartbeat if the profile or environment gives a URL.

    It is in the watchdog, not in the engine: a crash of the equipment, the network or the
    watchdog itself stops the pings. The downed server is already covered by
    watchdog with its readiness; This channel covers total silence."""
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
                    "invalid EZUR_DEADMAN_INTERVAL_S; I use the profile interval"
                )
        heartbeat = DeadmanHeartbeat(
            url,
            interval_s=interval,
            timeout_s=float(getattr(alerts, "timeout_s", 5.0)),
        )
        logging.info("dead-man active; interval %.0f s", heartbeat.interval_s)
        return heartbeat
    except Exception:  # noqa: BLE001 - a broken monitor must not bring the watchdog down
        logging.exception("I could not build the dead-man; I keep watching")
        return None


def notify(
    notifier: WebhookNotifier | None,
    level: str,
    message: str,
    meta: dict | None = None,
) -> bool:
    """System warning, without depending on the minimum configured level."""
    if notifier is None:
        return False
    try:
        return bool(notifier.enqueue(level, "system", message, meta or {}, force=True))
    except Exception:  # noqa: BLE001 - a broken alert must not bring the watchdog down
        logging.exception("I couldn't queue the watchdog alert")
        return False


def startup_in_progress(payload: dict) -> bool:
    """Boot grace is not a failure, but it is not readiness either."""
    startup = payload.get("startup") or {}
    reasons = {str(reason) for reason in (payload.get("reasons") or [])}
    return bool(startup.get("in_grace")) and reasons == {"waiting_first_bar"}


def readiness_detail(payload: dict, fallback: str) -> str:
    """Readable message for the log and alert, without losing the codes."""
    message = payload.get("message")
    if message:
        return str(message)
    reasons = payload.get("reasons") or [fallback]
    return ",".join(str(reason) for reason in reasons)


def payload_startup_block(payload: dict) -> dict | None:
    """Explicit boot lock; a deliberate stop, not a fall."""
    block = payload.get("startup_block")
    return block if isinstance(block, dict) else None


def startup_block_detail(block: dict) -> str:
    return str(block.get("message") or block.get("code") or "arranque bloqueado")


def readiness_state() -> tuple[str, str]:
    """Classifies the process: ready, starting, idle, blocked or fault.

    `blocked` is a stop by setup, equity, promotion or failure of
    autostart: warns once, but does not restart. `idle` remains
    a manual stop or `auto_start: false`: no warning or restart.

    `fault` does authorize the reset: the motor says `running` and is not ready,
    or the process does not respond. The boot grace is returned as
    `starting` so as not to confuse it with either of the two."""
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
    """Compatibility: Only `fault` authorizes reset."""
    state, detail = readiness_state()
    return state == "fault", detail


def listening_pid() -> int | None:
    """PID that listens on the port, only if it is the TCP listener."""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=5,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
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
    logging.warning("killing process %s that occupies port %s", pid, PORT)
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(pid), "/F"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    else:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            logging.exception("could not stop process %s", pid)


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
    """Waits for boot and returns the final state, not just a boolean.

    A `blocked` is not a timeout: the process did the right thing by refusing to
    operate, so the watchdog must alert and leave it alive."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state, detail = readiness_state()
        if state in {"ready", "idle", "blocked"}:
            return state, detail
        if state == "starting":
            # The process responds, but the first candle has not yet arrived.
            time.sleep(1)
            continue
        time.sleep(1)
    return "timeout", ""


def main() -> int:
    adopt_shared_profile([ROOT / "profiles" / "okx"])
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
        logging.warning("watchdog already active; I don't start another one: %s", error)
        return 0
    notifier = build_alerts()
    heartbeat = build_deadman()
    if heartbeat is not None:
        try:
            heartbeat.start()
        except Exception:  # noqa: BLE001 - the watchdog must start anyway
            logging.exception("I could not start the dead-man; I keep watching")
            heartbeat = None
    logging.info("watchdog started; ready=%s", READY_URL)
    failures = 0
    failed_restarts = 0
    last_restart = 0.0
    last_blocked: str | None = None
    try:
        while True:
            state, detail = readiness_state()
            if state == "ready":
                if failures:
                    logging.info("server recovered (%s)", detail)
                    notify(
                        notifier,
                        "info",
                        "watchdog: the server responded again",
                        {"detail": detail},
                    )
                failures = 0
                failed_restarts = 0
                last_blocked = None
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "starting":
                # It's not a fall, but it's not a recovery either: the feed
                # It has not yet demonstrated that it delivers its first live candle.
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "blocked":
                # The engine refused to operate for an actionable cause. Reboot
                # It does not fix it and would only hide the reason: it is notified once.
                failures = 0
                failed_restarts = 0
                if detail != last_blocked:
                    logging.error("engine stopped without restart: %s", detail)
                    notify(
                        notifier,
                        "warn",
                        f"watchdog: engine stopped without restart ({detail})",
                        {"detail": detail, "restart": False},
                    )
                last_blocked = detail
                time.sleep(CHECK_INTERVAL)
                continue
            if state == "idle":
                # Manual stop or `auto_start: false`: not a fault.
                failures = 0
                failed_restarts = 0
                last_blocked = None
                time.sleep(CHECK_INTERVAL)
                continue
            last_blocked = None
            failures += 1
            logging.warning(
                "readiness failed (%s/%s): %s",
                failures,
                FAILURES_BEFORE_RESTART,
                detail,
            )
            if failures == 1:
                notify(
                    notifier,
                    "warn",
                    f"watchdog: server is not ready ({detail})",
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
                "watchdog: restarting the server",
                {"detail": detail, "pid": pid},
            )
            if pid is not None:
                stop_listener(pid)
                time.sleep(1)
            process = start_server()
            logging.info("server relaunched (wrapper pid=%s)", process.pid)
            outcome, outcome_detail = wait_ready(START_TIMEOUT)
            if outcome == "ready":
                failed_restarts = 0
                logging.info("server healthy again")
                notify(
                    notifier,
                    "info",
                    "watchdog: server healthy again",
                    {"pid": process.pid},
                )
            elif outcome == "idle":
                failed_restarts = 0
                logging.info("server up; engine stopped on purpose")
            elif outcome == "blocked":
                failed_restarts = 0
                last_blocked = outcome_detail
                logging.error(
                    "server started stopped without reboot: %s", outcome_detail
                )
                notify(
                    notifier,
                    "warn",
                    f"watchdog: engine stopped without restart ({outcome_detail})",
                    {"detail": outcome_detail, "pid": process.pid, "restart": False},
                )
            else:
                failed_restarts += 1
                logging.error("the server did not respond after %ss", START_TIMEOUT)
                notify(
                    notifier,
                    "error",
                    f"watchdog: the server did not start after{START_TIMEOUT:.0f} s",
                    {"pid": process.pid, "failed_restarts": failed_restarts},
                )
                if failed_restarts >= 2:
                    notify(
                        notifier,
                        "error",
                        "watchdog: possible crash loop; check the server log",
                        {"failed_restarts": failed_restarts},
                    )
                if process.poll() is None:
                    process.terminate()
            time.sleep(CHECK_INTERVAL)
    except KeyboardInterrupt:
        logging.info("watchdog stopped")
        return 0
    finally:
        if heartbeat is not None:
            heartbeat.stop()
        if notifier is not None:
            notifier.close()
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
