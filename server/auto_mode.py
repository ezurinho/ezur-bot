"""Auto mode: the bot remembers whether risk is tuned by itself or by hand.

Small pure helpers over plain dicts so the rules are testable without a store:

* ``normalize_mode`` / ``mode_from`` — ``"auto"`` (default) or ``"manual"``;
* ``should_auto_start`` — the intended run state survives restarts and updates:
  a bot that was running comes back alone, a bot paused by hand resumes alone,
  only an explicit stop keeps it off;
* ``change_entry`` — one Auto re-tune written in a shape the Brain panel reads:
  what changed, from what value to what value, the numbers that caused it and
  when it happened.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

DEFAULT_MODE = "auto"
MODES = ("auto", "manual")
MAX_CHANGES = 40
KV_MODE = "auto_mode"
KV_CHANGES = "auto_changes"
KV_INTENDED = "intended_status"


def normalize_mode(value: Any) -> str:
    """Anything unknown falls back to Auto: the bot tunes itself by default."""
    text = str(value or "").strip().lower()
    return text if text in MODES else DEFAULT_MODE


def mode_from(store: Any) -> str:
    """The saved mode, or Auto when the store has no answer."""
    try:
        return normalize_mode(store.kv_get(KV_MODE))
    except Exception:  # noqa: BLE001 - a broken read must not stop the bot
        return DEFAULT_MODE


def save_mode(store: Any, mode: str) -> str:
    chosen = normalize_mode(mode)
    store.kv_set(KV_MODE, chosen)
    return chosen


def should_auto_start(settings: Any, intended: str | None, promoted: bool = True) -> bool:
    """Start alone at boot unless the operator stopped the bot on purpose.

    * intended ``running`` (a normal run, or a pause by hand): start alone;
    * intended ``stopped``: stay off;
    * nothing saved yet: follow ``settings.auto_start``.
    """
    if not promoted:
        return False
    if intended == "running":
        return True
    if intended == "stopped":
        return False
    return bool(getattr(settings, "auto_start", False))


def risk_snapshot(risk: Any) -> dict[str, Any]:
    """The four numbers Auto moves, in one plain dict."""
    return {
        "risk_per_trade_pct": float(getattr(risk, "risk_per_trade_pct", 0.0)),
        "max_trades_per_day": int(getattr(risk, "max_trades_per_day", 0)),
        "max_daily_loss_pct": float(getattr(risk, "max_daily_loss_pct", 0.0)),
        "no_trade_after_consecutive_losses": int(
            getattr(risk, "no_trade_after_consecutive_losses", 0)
        ),
        "cooldown_minutes": int(getattr(risk, "cooldown_minutes", 0)),
        "max_daily_loss_r": float(getattr(risk, "max_daily_loss_r", 0.0)),
        "max_concurrent_positions": int(getattr(risk, "max_concurrent_positions", 1)),
    }


def change_entry(
    before: dict[str, Any],
    after: dict[str, Any],
    preset: dict[str, Any],
    summary: dict[str, Any],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """One Auto change with its reason, its numbers and its effect."""
    stamp = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    changed = {
        key: [before.get(key), after.get(key)]
        for key in after
        if before.get(key) != after.get(key)
    }
    initial = float(summary.get("_initial_capital") or 0.0)
    drawdown = float(summary.get("max_drawdown") or 0.0)
    return {
        "ts": stamp.isoformat(timespec="seconds"),
        "changed": changed,
        "before": before,
        "after": after,
        "effect": effect_text(changed),
        "reasons": list(preset.get("reasons") or []),
        "numbers": {
            "trades": int(summary.get("trades") or 0),
            "win_rate": round(float(summary.get("win_rate") or 0.0) * 100.0, 1),
            "expectancy_r": round(float(summary.get("expectancy_r") or 0.0), 3),
            "profit_factor": round(float(summary.get("profit_factor") or 0.0), 2),
            "drawdown_pct": round((drawdown / initial * 100.0) if initial > 0 else 0.0, 1),
            "loss_streak": int(summary.get("max_loss_streak") or 0),
            "volatility": preset.get("volatility"),
            "bucket": preset.get("bucket"),
        },
    }


def append_change(changes: Any, entry: dict[str, Any], limit: int = MAX_CHANGES) -> list[dict[str, Any]]:
    rows = [row for row in changes if isinstance(row, dict)] if isinstance(changes, list) else []
    rows.append(entry)
    return rows[-limit:]


def load_changes(store: Any, limit: int | None = None) -> list[dict[str, Any]]:
    """Saved Auto changes, newest first."""
    try:
        rows = store.kv_get(KV_CHANGES)
    except Exception:  # noqa: BLE001
        rows = None
    if not isinstance(rows, list):
        return []
    clean = [row for row in rows if isinstance(row, dict)]
    clean.reverse()
    return clean[:limit] if limit is not None else clean


def save_changes(store: Any, changes: list[dict[str, Any]]) -> None:
    store.kv_set(KV_CHANGES, changes[-MAX_CHANGES:])


EFFECT_TEXT = {
    "risk_per_trade_pct": "each trade risks {b}% instead of {a}%",
    "max_trades_per_day": "up to {b} trades a day instead of {a}",
    "max_daily_loss_pct": "daily loss cap {b}% instead of {a}%",
    "no_trade_after_consecutive_losses": "brake after {b} losses instead of {a}",
    "cooldown_minutes": "{b} min cooldown after a loss instead of {a}",
    "max_daily_loss_r": "daily guard {b}R instead of {a}R",
    "max_concurrent_positions": "{b} open positions at most instead of {a}",
}


def effect_text(changed: dict[str, Any] | None) -> str:
    """What a change means for the next trades, in one line."""
    if not isinstance(changed, dict):
        return "no change"
    parts: list[str] = []
    for key, pair in changed.items():
        if not isinstance(pair, list) or len(pair) != 2:
            continue
        template = EFFECT_TEXT.get(key)
        parts.append(template.format(a=pair[0], b=pair[1]) if template else f"{key} {pair[0]} -> {pair[1]}")
    return " · ".join(parts) if parts else "no change"


def describe_change(entry: dict[str, Any]) -> str:
    """One line for the Brain panel: ``risk 1% -> 0.5% · win rate 38% ...``."""
    labels = {
        "risk_per_trade_pct": "risk",
        "max_trades_per_day": "trades/day",
        "max_daily_loss_pct": "daily loss",
        "no_trade_after_consecutive_losses": "brake after",
        "cooldown_minutes": "cooldown",
        "max_daily_loss_r": "daily guard",
        "max_concurrent_positions": "positions",
    }
    units = {"risk_per_trade_pct": "%", "max_daily_loss_pct": "%", "cooldown_minutes": " min", "max_daily_loss_r": "R"}
    parts: list[str] = []
    for key, pair in (entry.get("changed") or {}).items():
        if not isinstance(pair, list) or len(pair) != 2:
            continue
        label = labels.get(key, key)
        unit = units.get(key, "")
        parts.append(f"{label} {pair[0]}{unit} -> {pair[1]}{unit}")
    return " · ".join(parts) if parts else "no change"
