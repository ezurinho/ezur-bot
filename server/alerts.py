"""External alerts: the events that matter when nobody is looking at the screen.

A stop that only appears on the screen you are not watching is not a stop. The
engine keeps working without it (the notifier is optional and disabled by
default) and a broken channel never blocks a tick: deliveries are queued and a
daemon thread does the work.

The local JSONL file is always part of the delivery when alerts are enabled. A
configured webhook is an additional destination, so a webhook outage cannot
erase the durable local record. On Windows the local file also shows a balloon.

Design rules:

* ``enqueue`` never raises and never blocks. A full queue drops and counts.
* Failures are counted (``failed``, ``dropped``) instead of logged per attempt:
  a webhook down for an hour must not fill the console with the same line.
* Identical messages inside ``dedupe_window_s`` are sent once. A blocked engine
  emits the same rejection hundreds of times per minute. ``system`` and ``feed``
  transitions are exempt: a repeated message after a recovery is a new event.
* The payload is JSON with a stable shape: ``level``, ``category``, ``message``,
  ``meta``, ``ts`` and ``source``. Whoever receives it can filter without
  knowing this codebase.
"""

from __future__ import annotations

import base64
import json
import queue
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LEVELS: dict[str, int] = {"debug": 10, "info": 20, "warn": 30, "error": 40}
SOURCE = "ezur"
DEFAULT_ALERTS_PATH = "data/alerts.jsonl"
DEDUPE_EXEMPT_CATEGORIES = frozenset({"system", "feed"})

_CATEGORY_TITLES = {
    "position": "position",
    "daily": "daily summary",
    "risk": "risk",
    "execution": "execution",
    "alerts": "alerts",
    "system": "system",
    "feed": "data",
}


def _one_line(value: str, limit: int) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _ps_string(value: str) -> str:
    """PowerShell literal: single quotes, with inner quotes doubled."""
    return "'" + str(value).replace("'", "''") + "'"


def _toast_script(title: str, message: str) -> str:
    return (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "Add-Type -AssemblyName System.Drawing;"
        "$n = New-Object System.Windows.Forms.NotifyIcon;"
        "$n.Icon = [System.Drawing.SystemIcons]::Information;"
        f"$n.BalloonTipTitle = {_ps_string(title)};"
        f"$n.BalloonTipText = {_ps_string(message)};"
        "$n.Visible = $true;"
        "$n.ShowBalloonTip(8000);"
        "Start-Sleep -Milliseconds 8000;"
        "$n.Dispose()"
    )


def desktop_toast_message(title: str, message: str) -> None:
    """Show a Windows balloon without blocking and without any dependency.

    It runs in a detached PowerShell: a closed laptop, focus assist or a
    non-interactive session may swallow the balloon, and that is fine because
    the JSONL file is the durable record. Outside Windows this is a no-op.
    """
    if sys.platform != "win32":
        return
    script = _toast_script(title, message)
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    subprocess.Popen(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-EncodedCommand",
            encoded,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


class LocalFileSink:
    """Append alerts as JSONL and, optionally, show a Windows balloon.

    The file is written first and its failure counts as «not delivered». The
    balloon is best effort: a broken toast never turns a saved alert into a
    failed one.
    """

    def __init__(
        self,
        path: str | Path,
        *,
        desktop_toast: bool = True,
        toast_fn: Callable[[str, str], None] | None = None,
        max_bytes: int = 2_000_000,
    ) -> None:
        self.path = Path(path)
        self.desktop_toast = desktop_toast
        self._toast = toast_fn or desktop_toast_message
        self.max_bytes = max(0, int(max_bytes))
        self._lock = threading.Lock()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            # The write below will fail and be counted; startup must survive.
            pass

    def __call__(self, payload: dict[str, Any]) -> None:
        record = dict(payload)
        try:
            stamp = float(record.get("ts", time.time()))
            record["ts_iso"] = datetime.fromtimestamp(stamp, timezone.utc).isoformat()
        except (TypeError, ValueError, OSError):
            record["ts_iso"] = None
        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            self._rotate_if_needed()
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        if self.desktop_toast:
            title = "EZUR · " + _CATEGORY_TITLES.get(
                str(payload.get("category", "")), "alerta"
            )
            try:
                self._toast(title, _one_line(str(payload.get("message", "")), 240))
            except Exception:  # noqa: BLE001 - a failed balloon must not fail the file
                pass

    def _rotate_if_needed(self) -> None:
        if not self.max_bytes:
            return
        try:
            if self.path.exists() and self.path.stat().st_size >= self.max_bytes:
                self.path.replace(self.path.with_suffix(self.path.suffix + ".1"))
        except OSError:
            # A locked previous file must not stop the new alert.
            pass


@dataclass(slots=True)
class Alert:
    """One event worth waking a human for."""

    level: str
    category: str
    message: str
    meta: dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    def payload(self) -> dict[str, Any]:
        return {
            "source": SOURCE,
            "level": self.level,
            "category": self.category,
            "message": self.message,
            "meta": self.meta,
            "ts": round(self.ts, 3),
        }


class WebhookNotifier:
    """Queue plus worker thread that writes the file and/or POSTs JSON.

    ``transport`` exists so tests can capture deliveries without a socket. When
    it is ``None`` the worker uses ``urllib`` for the webhook; that is the only
    place in the codebase that speaks HTTP as a client. The local file is
    independent and uses the same payload.
    """

    def __init__(
        self,
        url: str | None,
        *,
        local_path: str | Path | None = None,
        desktop_toast: bool = False,
        toast_fn: Callable[[str, str], None] | None = None,
        min_level: str = "warn",
        timeout_s: float = 5.0,
        max_retries: int = 3,
        retry_backoff_s: float = 0.5,
        dedupe_window_s: float = 60.0,
        queue_size: int = 256,
        transport: Callable[[dict[str, Any]], None] | None = None,
        extra_channels: list[tuple[str, Callable[[dict[str, Any]], None]]] | None = None,
        on_failure: Callable[[str], None] | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if min_level not in LEVELS:
            raise ValueError(f"invalid min_level:{min_level!r}")
        self.url = url
        self.local_path = Path(local_path) if local_path else None
        self._local_sink = (
            LocalFileSink(
                self.local_path,
                desktop_toast=desktop_toast,
                toast_fn=toast_fn,
            )
            if self.local_path is not None
            else None
        )
        if transport is not None and url:
            self._webhook_transport = transport
        elif url:
            self._webhook_transport = self._post
        else:
            self._webhook_transport = None
        self._extra_channels: list[tuple[str, Callable[[dict[str, Any]], None]]] = [
            (name, sender) for name, sender in (extra_channels or []) if sender is not None
        ]
        if self._local_sink is not None and self._webhook_transport is not None:
            self.channel = "dual"
        elif self._local_sink is not None:
            self.channel = "file"
        elif self._webhook_transport is not None:
            self.channel = "webhook"
        elif self._extra_channels:
            self.channel = self._extra_channels[0][0]
        else:
            self.channel = "none"
        self.min_level = min_level
        self.timeout_s = timeout_s
        self.max_retries = max(1, int(max_retries))
        self.retry_backoff_s = max(0.0, retry_backoff_s)
        self.dedupe_window_s = max(0.0, dedupe_window_s)
        self.desktop_toast = bool(desktop_toast and self.local_path is not None)
        self._on_failure = on_failure
        self._clock = clock
        self._queue: queue.Queue[Alert] = queue.Queue(maxsize=max(1, queue_size))
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.enabled = bool(
            self._local_sink or self._webhook_transport or self._extra_channels
        )
        self.stats: dict[str, int] = {
            "queued": 0,
            "sent": 0,
            "failed": 0,
            "dropped": 0,
            "deduped": 0,
            "filtered": 0,
            "local_sent": 0,
            "local_failed": 0,
            "webhook_sent": 0,
            "webhook_failed": 0,
        }
        for name, _ in self._extra_channels:
            self.stats.setdefault(f"{name}_sent", 0)
            self.stats.setdefault(f"{name}_failed", 0)

    # --- public API -------------------------------------------------------
    def enqueue(
        self,
        level: str,
        category: str,
        message: str,
        meta: dict[str, Any] | None = None,
        *,
        force: bool = False,
    ) -> bool:
        """Queue an alert. Returns True when it was accepted.

        ``force`` skips ``min_level`` for explicitly requested lifecycle and
        daily-summary alerts. It never bypasses the on/off switch or the queue.
        """
        if not self.enabled:
            return False
        if not force and LEVELS.get(level, 0) < LEVELS[self.min_level]:
            self.stats["filtered"] += 1
            return False
        key = f"{level}|{category}|{message}"
        # A system or feed transition can repeat the same text after
        # a recovery. It is a new event, not the noise of a blocked engine.
        if category not in DEDUPE_EXEMPT_CATEGORIES and self._is_duplicate(key):
            self.stats["deduped"] += 1
            return False
        self._start()
        try:
            self._queue.put_nowait(Alert(level, category, message, dict(meta or {})))
        except queue.Full:
            self.stats["dropped"] += 1
            self._fail("the alert queue is full")
            return False
        self.stats["queued"] += 1
        return True

    def send_now(
        self,
        level: str,
        category: str,
        message: str,
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Deliver one alert on the calling thread and say whether it arrived.

        `enqueue` is right for the engine (never block a tick). A test button is
        the opposite case: the operator is waiting for an answer, so the answer
        must be «delivered» or the reason it was not. `min_level` does not filter
        an explicit test.
        """
        if not self.enabled:
            return {"sent": False, "reason": "alerts are disabled", "stats": self.snapshot()}
        delivered, local_ok, webhook_ok, extra_failed = self._deliver(
            Alert(level, category, message, dict(meta or {}))
        )
        reason = self._failure_reason(local_ok, webhook_ok, extra_failed)
        return {"sent": delivered, "reason": reason, "stats": self.snapshot()}

    def close(self, timeout_s: float = 2.0) -> None:
        """Stop the worker. Pending alerts are dropped, and the count says so."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout_s)
            self._thread = None
        self.stats["dropped"] += self._queue.qsize()

    def snapshot(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "channel": self.channel,
            "min_level": self.min_level,
            "local_configured": self._local_sink is not None,
            "url_configured": self._webhook_transport is not None,
            "telegram_configured": any(name == "telegram" for name, _ in self._extra_channels),
            "discord_configured": any(name == "discord" for name, _ in self._extra_channels),
            "channels": self._channel_names(),
            "file_path": str(self.local_path) if self.local_path else None,
            "desktop_toast": self.desktop_toast,
            "dedupe_window_s": self.dedupe_window_s,
            **self.stats,
        }

    # --- internals --------------------------------------------------------
    def _is_duplicate(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            last = self._seen.get(key)
            if last is not None and now - last < self.dedupe_window_s:
                return True
            self._seen[key] = now
            if len(self._seen) > 512:
                horizon = now - self.dedupe_window_s
                self._seen = {k: v for k, v in self._seen.items() if v >= horizon}
            return False

    def _fail(self, reason: str) -> None:
        if self._on_failure is not None:
            try:
                self._on_failure(reason)
            except Exception:  # noqa: BLE001 - a broken callback must not kill the worker
                pass

    def _start(self) -> None:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._thread = threading.Thread(
                target=self._worker, name="alerts", daemon=True
            )
            self._thread.start()

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                alert = self._queue.get(timeout=0.2)
            except queue.Empty:
                continue
            self._deliver(alert)

    def _channel_names(self) -> list[str]:
        names: list[str] = []
        if self._local_sink is not None:
            names.append("local")
        if self._webhook_transport is not None:
            names.append("webhook")
        names.extend(name for name, _ in self._extra_channels)
        return names

    def _failure_reason(
        self,
        local_ok: bool | None,
        webhook_ok: bool | None,
        extra_failed: list[str] | None = None,
    ) -> str | None:
        failed: list[str] = []
        if local_ok is False:
            failed.append("local channel could not write alert")
        if webhook_ok is False:
            failed.append("webhook did not respond correctly")
        for name in extra_failed or []:
            failed.append(f"{name} did not respond correctly")
        if not failed:
            return None
        any_ok = bool(local_ok or webhook_ok) or any(
            self.stats.get(f"{name}_sent", 0) > 0 for name, _ in self._extra_channels
        )
        prefix = "partial delivery: " if any_ok else ""
        return prefix + "; ".join(failed)

    def _deliver_channel(
        self,
        channel: str,
        transport: Callable[[dict[str, Any]], None],
        payload: dict[str, Any],
    ) -> bool:
        label = {
            "local": "local file",
            "webhook": "webhook",
            "telegram": "Telegram",
            "discord": "Discord",
        }.get(channel, channel)
        for attempt in range(1, self.max_retries + 1):
            try:
                transport(payload)
            except Exception:  # noqa: BLE001 - any transport error means "not delivered"
                if attempt < self.max_retries:
                    time.sleep(self.retry_backoff_s * attempt)
                    continue
                self.stats[f"{channel}_failed"] += 1
                self._fail(f"{label}: alert not delivered after {attempt} attempts")
                return False
            self.stats[f"{channel}_sent"] += 1
            return True
        return False

    def _deliver(
        self, alert: Alert
    ) -> tuple[bool, bool | None, bool | None, list[str]]:
        """Try each destination; one fallen does not cancel the other.

        ``sent`` counts the alert if at least one channel received it and ``failed``
        if at least one failed; both can go up in a partial delivery. The
        counters per channel tell which one failed."""
        payload = alert.payload()
        local_ok = (
            self._deliver_channel("local", self._local_sink, payload)
            if self._local_sink is not None
            else None
        )
        webhook_ok = (
            self._deliver_channel("webhook", self._webhook_transport, payload)
            if self._webhook_transport is not None
            else None
        )
        extra_failed: list[str] = []
        extra_ok = False
        for name, sender in self._extra_channels:
            if self._deliver_channel(name, sender, payload):
                extra_ok = True
            else:
                extra_failed.append(name)
        if local_ok is None and webhook_ok is None and not self._extra_channels:
            return False, local_ok, webhook_ok, extra_failed
        delivered = bool(local_ok) or bool(webhook_ok) or extra_ok
        if delivered:
            self.stats["sent"] += 1
        if local_ok is False or webhook_ok is False or extra_failed:
            self.stats["failed"] += 1
        return delivered, local_ok, webhook_ok, extra_failed

    def _post(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.url or "",
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": SOURCE},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            status = getattr(response, "status", 200)
            if status >= 400:
                raise urllib.error.HTTPError(
                    self.url or "", status, "webhook rejected the alert", None, None
                )


def _message_text(payload: dict[str, Any]) -> str:
    """Plain text for chat channels: level and message."""
    level = str(payload.get("level", "info")).upper()
    message = str(payload.get("message", ""))
    return f"ezur {level}: {message}"


def _post_json(url: str, body: dict[str, Any], timeout_s: float, label: str) -> None:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "User-Agent": SOURCE},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout_s) as response:
        status = getattr(response, "status", 200)
        if status >= 400:
            raise urllib.error.HTTPError(url, status, f"{label} rejected the alert", None, None)


def telegram_sender(
    token: str, chat_id: str, timeout_s: float = 5.0
) -> Callable[[dict[str, Any]], None]:
    """Send the alert text to one Telegram chat through the Bot API."""

    def send(payload: dict[str, Any]) -> None:
        _post_json(
            f"https://api.telegram.org/bot{token}/sendMessage",
            {
                "chat_id": chat_id,
                "text": _message_text(payload),
                "disable_web_page_preview": True,
            },
            timeout_s,
            "telegram",
        )

    return send


def discord_sender(url: str, timeout_s: float = 5.0) -> Callable[[dict[str, Any]], None]:
    """Post the alert text to a Discord webhook."""

    def send(payload: dict[str, Any]) -> None:
        _post_json(
            url,
            {"content": _message_text(payload), "username": "ezur"},
            timeout_s,
            "discord",
        )

    return send


def build_notifier(
    config: Any,
    *,
    url_override: str | None = None,
    on_failure: Callable[[str], None] | None = None,
    toast_fn: Callable[[str, str], None] | None = None,
    telegram_token: str | None = None,
    telegram_chat_id: str | None = None,
    discord_url: str | None = None,
) -> WebhookNotifier | None:
    """Return a notifier, or ``None`` when alerts are off.

    ``None`` is the honest answer for "disabled": the engine then does not even
    pay the cost of a dictionary lookup per event. With alerts enabled the local
    JSONL file is always configured. ``channel="auto"`` (and ``webhook``) adds
    the webhook when a URL exists; ``channel="file"`` keeps the webhook out even
    if one is configured. A forced webhook without URL still writes locally.
    Telegram and Discord are extra destinations: they are added when a token and
    chat id (Telegram) or a webhook URL (Discord) are configured, and the
    environment overrides ``EZUR_TELEGRAM_BOT_TOKEN``, ``EZUR_TELEGRAM_CHAT_ID``
    and ``EZUR_DISCORD_WEBHOOK_URL`` enable alerts on their own so a secret never
    needs to be written into config.json.
    """
    import os

    from .env import env

    def _secret(name: str) -> str | None:
        return os.getenv(name) or env(name)

    url = url_override or getattr(config, "webhook_url", None)
    token = telegram_token or getattr(config, "telegram_bot_token", None) or _secret("TELEGRAM_BOT_TOKEN")
    chat_id = telegram_chat_id or getattr(config, "telegram_chat_id", None) or _secret("TELEGRAM_CHAT_ID")
    discord = discord_url or getattr(config, "discord_webhook_url", None) or _secret("DISCORD_WEBHOOK_URL")
    env_enabled = bool(
        (telegram_token and telegram_chat_id)
        or (_secret("TELEGRAM_BOT_TOKEN") and _secret("TELEGRAM_CHAT_ID"))
        or _secret("DISCORD_WEBHOOK_URL")
    )
    # An explicit URL in the environment is an operator decision: it enables
    # alerts even when the file says otherwise, so a secret never needs to be
    # written into config.json just to turn the feature on.
    if not (getattr(config, "enabled", False) or url_override or env_enabled):
        return None
    channel = getattr(config, "channel", "auto")
    use_webhook = bool(url) and channel != "file"
    timeout_s = float(getattr(config, "timeout_s", 5.0))
    extras: list[tuple[str, Callable[[dict[str, Any]], None]]] = []
    if token and chat_id:
        extras.append(("telegram", telegram_sender(str(token), str(chat_id), timeout_s)))
    if discord:
        extras.append(("discord", discord_sender(str(discord), timeout_s)))
    options = {
        "min_level": getattr(config, "min_level", "warn"),
        "timeout_s": timeout_s,
        "max_retries": getattr(config, "max_retries", 3),
        "dedupe_window_s": getattr(config, "dedupe_window_s", 60.0),
        "on_failure": on_failure,
        "extra_channels": extras,
    }
    return WebhookNotifier(
        url if use_webhook else None,
        local_path=getattr(config, "file_path", DEFAULT_ALERTS_PATH),
        desktop_toast=getattr(config, "desktop_toast", True),
        toast_fn=toast_fn,
        **options,
    )
