"""Engine readiness: heartbeat, first live candle and feed freshness.

`/health` is liveness of the process: it proves that FastAPI is responsive. `/ready` look
what really matters to operate: engine running, recent heartbeat and a
post-start live sail within limit.

A stopped engine is not ready, but the watchdog should **not** restart it: the
stop may be deliberate. That's why the payload says `engine.status` and the
watchdog only counts failure when the status is `running`.

The initial backfill does not count as a live candle. During a start grace the
feed may still be closing its first poll; after that period, the lack
first candle is an explicit fault (`feed_no_data`)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

# Two 15m bars: An older beat means the loop stopped running.
HEARTBEAT_MAX_S = 1800.0
FEED_MAX_S = 1800.0
# Two minutes cover the backfill and first close of a 1m candle; he
# watchdog waits for this same grace before counting the absence as a failure.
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
    """Market adapter status, without secrets and without touching the network.

    `OKXFeed` already counts polls and errors and saves the last error. Expose it in
    `/api/health` converts a feed that was recovered by itself into something watchable;
    Before, only the final freshness was visible and the reconnection history was lost."""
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
    """Returns readiness status without touching the engine."""
    moment = now or datetime.now(timezone.utc)
    status = getattr(getattr(engine, "state", None), "status", None)
    reasons: list[str] = []
    try:
        settings = getattr(engine, "settings", None)
        if settings is not None and getattr(settings.feed, "provider", None) == "public":
            from .resample import timeframe_minutes

            minutes = timeframe_minutes(
                settings.strategy.timeframe_signal or settings.strategy.timeframe
            )
            # A 4h bar closes every 4h: the last close is naturally hours old.
            feed_max_s = max(feed_max_s, minutes * 60 + 900.0)
    except Exception:  # noqa: BLE001 - readiness must still answer
        pass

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
            or "startup blocked"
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
            # The backfill may have left `last_bar_ts`, but it is not a live candle:
            # Without the first delivery of the poll the feed is not ready yet.
            reasons.append("waiting_first_bar" if in_grace else "feed_no_data")
        elif last_bar_age is None or last_bar_age > feed_max_s:
            reasons.append("feed_stale")

    if block_message is not None:
        message = block_message
    elif status != "running":
        message = f"engine {status or 'unknown'}"
    elif "heartbeat_missing" in reasons:
        message = "the engine has no heartbeat; the loop cannot be confirmed alive"
    elif "heartbeat_stale" in reasons:
        message = f"stale heartbeat: not updated for {heartbeat_age:.0f} s"
    elif "waiting_first_bar" in reasons:
        message = (
            "waiting for the first live bar; "
            f"{remaining:.0f} s of startup grace remain"
        )
    elif "feed_no_data" in reasons:
        message = (
            "the feed did not deliver the first live bar within "
            f"{startup_grace_s:.0f} s of startup"
        )
    elif "feed_stale" in reasons and last_bar_age is not None:
        message = f"the feed has not delivered a new bar for {last_bar_age:.0f} s"
    elif reasons:
        message = "readiness incomplete: " + ", ".join(reasons)
    else:
        message = "ready"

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
