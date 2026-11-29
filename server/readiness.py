"""Readiness del motor: latido, primera vela viva y frescura del feed.

`/health` es liveness del proceso: prueba que FastAPI responde. `/ready` mira
lo que de verdad importa para operar: motor en marcha, heartbeat reciente y una
vela viva posterior al arranque dentro del límite.

Un motor parado no está listo, pero el watchdog **no** debe reiniciarlo: la
parada puede ser deliberada. Por eso el payload dice `engine.status` y el
watchdog solo cuenta fallo cuando el estado es `running`.

El backfill inicial no cuenta como vela viva. Durante una gracia de arranque el
feed puede estar todavía cerrando su primer sondeo; pasado ese plazo, la falta
de primera vela es un fallo explícito (`feed_no_data`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# Dos barras de 15 m: un latido más viejo significa que el bucle dejó de correr.
HEARTBEAT_MAX_S = 1800.0
FEED_MAX_S = 1800.0
# Dos minutos cubren el backfill y el primer cierre de una vela de 1m; el
# watchdog espera esta misma gracia antes de contar la ausencia como fallo.
STARTUP_GRACE_S = 120.0


def _stamp(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _age(stamp: datetime | None, now: datetime) -> float | None:
    if stamp is None:
        return None
    aware = stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)
    return max(0.0, (now - aware).total_seconds())


def feed_health(feed: Any) -> dict[str, Any] | None:
    """Estado del adaptador de mercado, sin secretos y sin tocar la red.

    `OKXFeed` ya cuenta polls y fallos y guarda el último error. Exponerlo en
    `/api/health` convierte un feed que se recuperó solo en algo observable;
    antes solo se veía la frescura final y se perdía el historial de reconexión.
    """
    if feed is None:
        return None
    last_error = getattr(feed, "last_error", None)
    text = None if last_error in (None, "") else str(last_error)[:300]
    return {
        "name": getattr(feed, "name", None),
        "polls": getattr(feed, "polls", None),
        "failures": getattr(feed, "failures", None),
        "last_error": text,
        "recovering": bool(text),
    }


def assess(
    engine: Any,
    store: Any,
    *,
    now: datetime | None = None,
    heartbeat_max_s: float = HEARTBEAT_MAX_S,
    feed_max_s: float = FEED_MAX_S,
    startup_grace_s: float = STARTUP_GRACE_S,
) -> dict[str, Any]:
    """Devuelve el estado de readiness sin tocar el motor."""
    moment = now or datetime.now(timezone.utc)
    status = getattr(getattr(engine, "state", None), "status", None)
    reasons: list[str] = []

    heartbeat_age = _age(_stamp(store.kv_get("heartbeat")), moment)
    last_bar_age = _age(
        _stamp(getattr(getattr(engine, "state", None), "last_bar_ts", None)), moment
    )
    first_live = _stamp(getattr(engine, "_first_live_bar_ts", None))
    run_started = _stamp(getattr(engine, "_run_started_at", None))
    run_age = _age(run_started, moment)
    raw_block = getattr(engine, "startup_block", None)
    startup_block = raw_block if isinstance(raw_block, dict) else None
    block_message = None
    if startup_block is not None:
        block_message = str(
            startup_block.get("message")
            or startup_block.get("code")
            or "arranque bloqueado"
        )
    in_grace = (
        status == "running"
        and first_live is None
        and startup_block is None
        and run_age is not None
        and run_age <= startup_grace_s
    )
    remaining = (
        max(0.0, startup_grace_s - run_age)
        if in_grace and run_age is not None
        else 0.0
    )

    if status != "running":
        reasons.append(f"engine_{status or 'unknown'}")
    if startup_block is not None:
        reasons.append("startup_blocked")
    if heartbeat_age is None:
        reasons.append("heartbeat_missing")
    elif heartbeat_age > heartbeat_max_s:
        reasons.append("heartbeat_stale")
    if status == "running":
        if first_live is None:
            # El backfill pudo dejar `last_bar_ts`, pero no es una vela viva:
            # sin la primera entrega del sondeo el feed todavía no está listo.
            reasons.append("waiting_first_bar" if in_grace else "feed_no_data")
        elif last_bar_age is None or last_bar_age > feed_max_s:
            reasons.append("feed_stale")

    if block_message is not None:
        message = block_message
    elif status != "running":
        message = f"motor {status or 'desconocido'}"
    elif "heartbeat_missing" in reasons:
        message = "sin latido del motor; no se puede confirmar que el bucle esté vivo"
    elif "heartbeat_stale" in reasons:
        message = f"latido viejo: {heartbeat_age:.0f} s sin actualizar"
    elif "waiting_first_bar" in reasons:
        message = (
            "esperando la primera vela viva; quedan "
            f"{remaining:.0f} s de gracia de arranque"
        )
    elif "feed_no_data" in reasons:
        message = (
            "el feed no entregó la primera vela viva en "
            f"{startup_grace_s:.0f} s de arranque"
        )
    elif "feed_stale" in reasons and last_bar_age is not None:
        message = f"el feed no entrega una vela nueva desde hace {last_bar_age:.0f} s"
    elif reasons:
        message = "readiness incompleta: " + ", ".join(reasons)
    else:
        message = "listo"

    return {
        "ready": not reasons,
        "engine": {
            "status": status,
            "mode": getattr(engine, "mode", None),
        },
        "heartbeat_age_s": None if heartbeat_age is None else round(heartbeat_age, 1),
        "last_bar_age_s": None if last_bar_age is None else round(last_bar_age, 1),
        "reasons": reasons,
        "message": message,
        "startup_block": startup_block,
        "startup": {
            "grace_s": round(startup_grace_s, 1),
            "elapsed_s": None if run_age is None else round(run_age, 1),
            "remaining_s": round(remaining if in_grace else 0.0, 1),
            "in_grace": in_grace,
            "first_live_bar": first_live is not None,
        },
        "limits_s": {"heartbeat": heartbeat_max_s, "feed": feed_max_s},
    }
