"""The brain: what the bot is doing right now, in one short sentence.

The dashboard user asked for a visible "brain" panel: the decision of the bot
shown plainly, a one-sentence summary, a panic mode and a daily summary. All of
it is derived from real data already in the snapshot and the closed history —
nothing here invents a number:

* `decide(snapshot, stats, now)` → a dict with `sentence` (one short line),
  `tone` (`ok|watch|bad|off`), `reasons` (short bullet chips), `action`
  (`trade|wait|brake|off`), and the numbers the sentence is built from.
* `panic_state(snapshot)` → whether the panic mode is on and why it fired
  (drawdown over the limit, daily loss limit reached, losing streak at the
  brake, stale feed). Panic mode blocks entries and closes nothing by itself.
* `daily_summary(store, initial_capital, day, timezone_name)` → today's trades,
  wins, losses and pnl in words, read from the closed trade book.
* `live_preset(summary, initial_capital, r_values)` → the auto preset recomputed
  on every call from the real closed history (winrate, streak, drawdown,
  volatility) plus time of day: the adaptive rule the engine can follow.

All pure functions over plain dicts so the rules are tested without a store.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any

from .auto_preset import (
    BASE_RISK,
    BASE_TRADES,
    MIN_SAMPLE,
    _daily_loss,
    choose_auto_preset,
    dispersion,
    explain_preset,
)
from .timeutil import now_utc

# A panic needs at least one of these signals. Thresholds are conservative on
# purpose: a false panic keeps the bot flat for a day, a missed one costs money.
# Pre-registered bar for any strategy or risk change: 40 new closed trades with
# profit factor above 1.335 on real and on double costs. Until the forward book
# clears it, the base preset stays.
FORWARD_MIN_TRADES = 40
FORWARD_MIN_PF = 1.335
PANIC_DRAWDOWN_PCT = 12.0
PANIC_DAILY_LOSS_PCT = 2.0
PANIC_LOSS_STREAK = 4
PANIC_STALE_MINUTES = 15.0


def _num(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if math.isfinite(number) else default


def closed_summary(stats: dict[str, Any] | None) -> dict[str, Any]:
    """Closed-trade summary from either `aggregate()` or a flat stats dict.

    `engine.stats()` returns `{"closed": {...}, ...}` while `compute_stats`
    returns the flat dict. Callers that hand the aggregate straight to the auto
    preset or to the forward note used to read `trades = 0` (the flat keys are
    nested), so the Brain preview said "no closed trades on this book yet"
    even when the paper book had closed trades. One rule here: unwrap once.
    """
    if not isinstance(stats, dict):
        return {}
    nested = stats.get("closed")
    if isinstance(nested, dict):
        return nested
    return stats


def _streak_now(stats: dict[str, Any] | None, trades: list[Any] | None) -> int:
    """Consecutive losses at the tail of the closed book (0 when the last one won)."""
    if trades:
        streak = 0
        ordered = sorted(trades, key=lambda item: getattr(item, "closed_ts", item.get("closed_ts") if isinstance(item, dict) else 0))
        for trade in reversed(ordered):
            pnl = _num(getattr(trade, "pnl_net", trade.get("pnl_net") if isinstance(trade, dict) else 0.0))
            if pnl < 0:
                streak += 1
            elif pnl > 0:
                break
        return streak
    return int((stats or {}).get("loss_streak", 0) or 0)


def volatility(r_values: list[float] | tuple[float, ...] | None) -> float | None:
    """Dispersion of the R multiples: the bot's own volatility measure."""
    return dispersion(r_values)


def time_bucket(now: datetime | None = None, timezone_name: str = "UTC") -> str:
    """The three trading energies: open, mid-day, close."""
    now = now or datetime.now(timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        local = now.astimezone(ZoneInfo(timezone_name))
    except Exception:  # noqa: BLE001 - an unknown zone falls back to UTC
        local = now.astimezone(timezone.utc)
    # The energy buckets follow the trading clock (US cash session, 09:30-16:00
    # New York) whatever the broker timezone says: open is the first hour,
    # midday the middle of the session and close the last hour before 16:00.
    try:
        from zoneinfo import ZoneInfo

        market = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # noqa: BLE001 - an unknown zone falls back to UTC
        market = local
    minutes = market.hour * 60 + market.minute
    if minutes < 10 * 60 + 30:
        return "open"
    if minutes < 15 * 60:
        return "midday"
    return "close"


def _limits(risk: dict[str, Any]) -> dict[str, Any]:
    limits = risk.get("limits")
    return limits if isinstance(limits, dict) else {}


def _current_streak(snap: dict[str, Any]) -> int:
    """Consecutive losses at the tail of the book, from the real snapshot."""
    day = snap.get("day_stats")
    if isinstance(day, dict) and "consecutive_losses" in day:
        return int(_num(day.get("consecutive_losses"), 0.0))
    risk = snap.get("risk") or {}
    if isinstance(risk, dict) and "consecutive_losses" in risk:
        return int(_num(risk.get("consecutive_losses"), 0.0))
    stats = closed_summary(snap.get("stats"))
    return int(_num(stats.get("loss_streak", stats.get("max_loss_streak", 0)), 0.0))


def _timeframe_minutes(timeframe: Any) -> int | None:
    """Minutes in a timeframe label such as ``4h``, ``15m`` or ``1d``."""
    text = str(timeframe or "").strip().lower()
    if len(text) < 2 or text[-1] not in "mhd":
        return None
    try:
        value = int(text[:-1])
    except ValueError:
        return None
    if value <= 0:
        return None
    return value if text[-1] == "m" else value * 60 if text[-1] == "h" else value * 1440


def _age_text(seconds: float) -> str:
    """A short age for the panic reason: ``2 h 19 min`` or ``20 min``."""
    if seconds >= 3600:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    return f"{int(round(seconds / 60))} min"


def _bar_age_seconds(snap: dict[str, Any], data: dict[str, Any]) -> tuple[float, float]:
    """Age of the last bar and the stale limit for the strategy timeframe.

    The snapshot's ``staleness_ms`` is the gap between ticks: on a 4h public
    feed that gap is the bar interval itself, so it can never be the age of
    the candle. The real age comes from ``last_bar_ts`` and the wall clock,
    and the limit follows the engine: one timeframe plus 15 minutes.
    """
    limit_s = PANIC_STALE_MINUTES * 60.0
    last_bar = data.get("last_bar_ts")
    if last_bar:
        try:
            stamp = datetime.fromisoformat(str(last_bar).replace("Z", "+00:00"))
        except ValueError:
            stamp = None
        if stamp is not None:
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            age = max(0.0, (now_utc() - stamp).total_seconds())
            provider = str(data.get("provider") or "")
            strategy = snap.get("strategy") if isinstance(snap.get("strategy"), dict) else {}
            minutes = _timeframe_minutes(strategy.get("timeframe"))
            if provider == "public" and minutes:
                limit_s = minutes * 60.0 + 900.0
            return age, limit_s
    age = _num(data.get("staleness_ms"), 0.0) / 1000.0
    if not age:
        age = _num(data.get("freshness_s", data.get("last_bar_age_s", 0.0)), 0.0)
    return age, limit_s


def panic_state(snapshot: dict[str, Any] | None) -> dict[str, Any]:
    """Panic mode: on when the real numbers say the bot must stop trading now."""
    snap = snapshot or {}
    risk = snap.get("risk") or {}
    stats = snap.get("stats") or {}
    data = snap.get("data") or {}
    limits = _limits(risk)
    initial = _num(limits.get("initial_capital"), _num(risk.get("initial_capital"), 0.0))
    equity = _num(risk.get("equity"), 0.0)
    peak = _num(risk.get("peak_equity"), 0.0)
    curve = stats.get("equity") if isinstance(stats, dict) else None
    if isinstance(curve, list):
        for point in curve:
            if isinstance(point, dict):
                peak = max(peak, _num(point.get("equity"), 0.0))
    peak = max(peak, equity, initial)
    drawdown_pct = _num(risk.get("current_drawdown_pct"), 0.0)
    if not drawdown_pct and peak > 0 and equity > 0:
        drawdown_pct = max(0.0, (peak - equity) / peak * 100.0)
    daily_pnl = _num(risk.get("daily_pnl"), 0.0)
    daily_loss_pct = 0.0
    if initial > 0 and daily_pnl < 0:
        daily_loss_pct = -daily_pnl / initial * 100.0
    streak = _current_streak(snap)
    age, stale_limit_s = _bar_age_seconds(snap, data)
    reasons: list[str] = []
    if drawdown_pct >= PANIC_DRAWDOWN_PCT:
        reasons.append(f"drawdown {drawdown_pct:.1f}%")
    if daily_loss_pct >= PANIC_DAILY_LOSS_PCT:
        reasons.append(f"daily loss {daily_loss_pct:.1f}%")
    if streak >= PANIC_LOSS_STREAK:
        reasons.append(f"{streak} losses in a row")
    status = str(snap.get("status", ""))
    if data.get("quality") == "stale":
        reasons.append("stale data")
    elif age and age >= stale_limit_s:
        reasons.append(f"last candle {_age_text(age)} ago")
    return {
        "on": bool(reasons),
        "reasons": reasons,
        "drawdown_pct": round(drawdown_pct, 2),
        "daily_loss_pct": round(daily_loss_pct, 2),
        "loss_streak": streak,
        "status": status,
    }


def _phase_field(phase: Any, name: str, default: Any = None) -> Any:
    if isinstance(phase, dict):
        return phase.get(name, default)
    return getattr(phase, name, default)


def confirmation_phase(snapshot: dict[str, Any] | None) -> tuple[str | None, str | None]:
    """The strategy's second-filter verdict, if it publishes one.

    Returns ``(label, detail)`` from the phase whose key is ``confirm``:
    ``detail`` is ``passed`` or the reason the breakout was skipped (for
    example ``ADX 18 below 25``). ``(None, None)`` when the strategy has no
    confirmation filter.
    """
    snap = snapshot or {}
    strategy = snap.get("strategy") or {}
    phases = strategy.get("phases") if isinstance(strategy, dict) else getattr(strategy, "phases", None)
    for phase in phases or []:
        if _phase_field(phase, "key") == "confirm":
            return str(_phase_field(phase, "label") or "Confirmation"), str(_phase_field(phase, "detail") or "")
    return None, None


def decide(
    snapshot: dict[str, Any] | None,
    stats: dict[str, Any] | None = None,
    *,
    manual_panic: bool = False,
    timezone_name: str = "UTC",
    now: datetime | None = None,
) -> dict[str, Any]:
    """One short sentence that says what the bot is doing and why.

    Priority order: engine off → panic → brake after losses → data not fresh
    → trading. Each branch returns what a person would ask next: is it on,
    with how much, and what stops it.
    """
    snap = snapshot or {}
    status = str(snap.get("status", "stopped"))
    stats = closed_summary(stats if stats is not None else (snap.get("stats") or {}))
    risk = snap.get("risk") or {}
    limits = _limits(risk)
    data = snap.get("data") or {}
    mode = str(snap.get("mode", "paper"))
    risk_pct = _num(limits.get("risk_per_trade_pct"), _num(risk.get("risk_per_trade_pct"), 1.0))
    trades_today = int(risk.get("daily_trades", 0) or 0)
    max_trades = int(limits.get("max_trades_per_day", risk.get("max_trades_per_day", 0)) or 0)
    panic = panic_state(snap)
    if manual_panic:
        panic = {**panic, "on": True, "reasons": list(panic["reasons"]) + ["panic mode on"]}
    streak = _current_streak(snap)
    brake = int(
        limits.get(
            "no_trade_after_consecutive_losses",
            risk.get("no_trade_after_consecutive_losses", 0),
        )
        or 0
    )
    quality = str(data.get("quality", "unknown"))
    win_rate = _num(stats.get("win_rate"), 0.0) * 100.0 if _num(stats.get("win_rate"), 0.0) <= 1.0 else _num(stats.get("win_rate"))
    expectancy = _num(stats.get("expectancy_r"), 0.0)

    if status in {"stopped", "error", "idle"}:
        return {
            "sentence": "The bot is off." if status != "error" else "The bot hit an error and is off.",
            "tone": "off" if status != "error" else "bad",
            "action": "off",
            "reasons": [f"engine {status}"],
            "panic": panic["on"],
            "bucket": time_bucket(now, timezone_name),
        }
    if panic["on"]:
        why = ", ".join(panic["reasons"][:2]) or "risk guard"
        return {
            "sentence": f"Panic mode: not trading because {why}.",
            "tone": "bad",
            "action": "brake",
            "reasons": panic["reasons"][:3],
            "panic": True,
            "bucket": time_bucket(now, timezone_name),
        }
    if brake and streak >= brake:
        return {
            "sentence": f"Paused after {streak} losses in a row; waiting for the cooldown.",
            "tone": "watch",
            "action": "brake",
            "reasons": [f"streak {streak}/{brake}"],
            "panic": False,
            "bucket": time_bucket(now, timezone_name),
        }
    if status == "paused":
        return {
            "sentence": "Paused by hand; the open position stays managed.",
            "tone": "watch",
            "action": "wait",
            "reasons": ["paused"],
            "panic": False,
            "bucket": time_bucket(now, timezone_name),
        }
    if quality == "stale":
        return {
            "sentence": "Waiting: the market data is stale, so no new trades.",
            "tone": "watch",
            "action": "wait",
            "reasons": ["stale data"],
            "panic": False,
            "bucket": time_bucket(now, timezone_name),
        }
    if max_trades and trades_today >= max_trades:
        return {
            "sentence": f"Done for today: {trades_today} of {max_trades} trades used.",
            "tone": "ok",
            "action": "wait",
            "reasons": ["trade cap reached"],
            "panic": False,
            "bucket": time_bucket(now, timezone_name),
        }
    if snap.get("position") or risk.get("open_risk"):
        return {
            "sentence": f"In a trade with {risk_pct:g}% at risk; the stop and target are set.",
            "tone": "ok",
            "action": "trade",
            "reasons": ["position open"],
            "panic": False,
            "bucket": time_bucket(now, timezone_name),
        }
    edge = f"win rate {win_rate:.0f}%" if stats.get("trades") else "no closed trades yet"
    reasons = [f"{mode}", f"expectancy {expectancy:+.2f}R"]
    sentence = f"Scanning {mode}: {edge}, risk {risk_pct:g}% per trade."
    _, confirm = confirmation_phase(snap)
    if confirm:
        if confirm != "passed":
            reasons.append(f"confirm: {confirm}")
            sentence = f"Scanning {mode}: waiting for confirmation ({confirm}), risk {risk_pct:g}% per trade."
        else:
            reasons.append("confirm: passed")
    return {
        "sentence": sentence,
        "tone": "ok",
        "action": "trade",
        "reasons": reasons,
        "panic": False,
        "bucket": time_bucket(now, timezone_name),
    }


def daily_summary(
    trades: list[Any] | None,
    day_start: datetime | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Today's closed trades in plain words, or 'no trades yet'."""
    now = now or datetime.now(timezone.utc)
    start = day_start or now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = []
    for trade in trades or []:
        closed = getattr(trade, "closed_ts", None) if not isinstance(trade, dict) else trade.get("closed_ts")
        if not isinstance(closed, datetime):
            continue
        if closed.tzinfo is None and start.tzinfo is not None:
            closed = closed.replace(tzinfo=timezone.utc)
        if closed >= start:
            rows.append(trade)
    pnls = [_num(getattr(t, "pnl_net", t.get("pnl_net") if isinstance(t, dict) else 0.0)) for t in rows]
    wins = sum(1 for value in pnls if value > 0)
    losses = sum(1 for value in pnls if value < 0)
    pnl = sum(pnls)
    best = max(pnls) if pnls else 0.0
    worst = min(pnls) if pnls else 0.0
    count = f"{len(rows)} trade today" if len(rows) == 1 else f"{len(rows)} trades today"
    if not rows:
        sentence = "No trades closed yet today."
    elif pnl > 0:
        sentence = f"{count}: {wins} won, {losses} lost, up {pnl:,.0f}."
    elif pnl < 0:
        sentence = f"{count}: {wins} won, {losses} lost, down {abs(pnl):,.0f}."
    else:
        sentence = f"{count}: {wins} won, {losses} lost, flat."
    return {
        "trades": len(rows),
        "wins": wins,
        "losses": losses,
        "pnl": round(pnl, 2),
        "best": round(best, 2),
        "worst": round(worst, 2),
        "sentence": sentence,
        "day": start.date().isoformat(),
    }


def forward_vs_base(
    summary: dict[str, Any],
    r_values: list[float] | tuple[float, ...] | None = None,
) -> dict[str, Any]:
    """Forward record of the real closed book against the base preset.

    Honest note for the Brain: real closed trades (and their PF / expectancy)
    next to the pre-registered bar a change must clear: 40 closed trades with
    PF above 1.335 on real and double costs. Nothing is projected: with no
    forward trades the note says the base stays.
    """
    summary = closed_summary(summary)
    trades = int(summary.get("trades") or 0)
    pf = round(_num(summary.get("profit_factor"), 0.0), 2)
    win_rate = round(_num(summary.get("win_rate"), 0.0) * 100.0, 1)
    expectancy = round(_num(summary.get("expectancy_r"), 0.0), 3)
    if trades <= 0:
        text = (
            "forward: no closed trades on this book yet · base preset stays "
            f"(the bar: {FORWARD_MIN_TRADES} closed trades with PF above {FORWARD_MIN_PF:g} on real and double costs)"
        )
    elif trades >= FORWARD_MIN_TRADES and pf > FORWARD_MIN_PF:
        text = (
            f"forward: {trades} closed · PF {pf:.2f} · {win_rate:.1f}% win · {expectancy:+.2f}R · "
            f"clears the {FORWARD_MIN_TRADES}-trade bar (PF above {FORWARD_MIN_PF:g}); review before any change"
        )
    else:
        why = (
            f"{trades}/{FORWARD_MIN_TRADES} closed trades"
            if trades < FORWARD_MIN_TRADES
            else f"PF {pf:.2f} not above {FORWARD_MIN_PF:g}"
        )
        text = (
            f"forward: {trades} closed · PF {pf:.2f} · {win_rate:.1f}% win · {expectancy:+.2f}R · "
            f"base preset stays ({why}; the bar: {FORWARD_MIN_TRADES} closed trades with PF above {FORWARD_MIN_PF:g} on real and double costs)"
        )
    return {
        "trades": trades,
        "min_trades": FORWARD_MIN_TRADES,
        "profit_factor": pf,
        "win_rate_pct": win_rate,
        "expectancy_r": expectancy,
        "min_profit_factor": FORWARD_MIN_PF,
        "costs": "real and double",
        "clears": bool(trades >= FORWARD_MIN_TRADES and pf > FORWARD_MIN_PF),
        "text": text,
    }


def recent_forward_trades(
    trades: list[Any] | None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """The last closed forward trades, newest first, for the forward table.

    Reads only real closed records (``TradeRecord`` or plain dicts). Every row
    carries the R multiple net of costs the book already stores, the net pnl,
    the outcome in one word and the exit reason. No trade, no row; bad or
    missing values become 0 / empty text instead of breaking the panel.
    """
    try:
        cap = max(1, min(10, int(limit)))
    except (TypeError, ValueError):
        cap = 5

    def field(item: Any, name: str, default: Any = None) -> Any:
        if isinstance(item, dict):
            return item.get(name, default)
        return getattr(item, name, default)

    rows: list[tuple[datetime, int, dict[str, Any]]] = []
    for index, trade in enumerate(trades or []):
        closed = field(trade, "closed_ts")
        opened = field(trade, "opened_ts")
        stamp = closed if isinstance(closed, datetime) else (opened if isinstance(opened, datetime) else None)
        if stamp is None:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        r_value = round(_num(field(trade, "r_multiple"), 0.0), 3)
        pnl = round(_num(field(trade, "pnl_net"), 0.0), 2)
        if pnl > 0:
            outcome = "win"
        elif pnl < 0:
            outcome = "loss"
        else:
            outcome = "flat"
        rows.append(
            (
                stamp,
                index,
                {
                    "ts": stamp.isoformat(),
                    "symbol": str(field(trade, "symbol", "") or ""),
                    "side": str(field(trade, "side", "") or ""),
                    "r": r_value,
                    "pnl": pnl,
                    "outcome": outcome,
                    "exit_reason": str(field(trade, "exit_reason", "") or ""),
                },
            )
        )
    rows.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in rows[:cap]]


def forward_equity(trades: Any, limit: int = 20) -> dict[str, Any]:
    """Cumulative net pnl of the last closed paper trades, oldest first.

    One point per closed trade: the running sum of `pnl_net` starting at 0.
    Rows without a usable timestamp or a finite pnl are skipped, never turned
    into fake zeroes. The last `limit` closed trades are used (2..60, default
    20). An empty or junk book returns `points: []` and `trades: 0`; nothing
    is projected.
    """
    try:
        cap = max(2, min(60, int(limit)))
    except (TypeError, ValueError):
        cap = 20

    def field(item: Any, name: str, default: Any = None) -> Any:
        if isinstance(item, dict):
            return item.get(name, default)
        return getattr(item, name, default)

    rows: list[tuple[datetime, int, float]] = []
    for index, trade in enumerate(trades or []):
        closed = field(trade, "closed_ts")
        opened = field(trade, "opened_ts")
        stamp = closed if isinstance(closed, datetime) else (opened if isinstance(opened, datetime) else None)
        if stamp is None:
            continue
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        raw = field(trade, "pnl_net", None)
        if raw is None:
            continue
        pnl = _num(raw, float("nan"))
        if pnl != pnl or pnl in (float("inf"), float("-inf")):
            continue
        rows.append((stamp, index, round(pnl, 2)))
    rows.sort(key=lambda row: (row[0], row[1]))
    rows = rows[-cap:]
    points: list[dict[str, Any]] = []
    running = 0.0
    best = 0.0
    worst = 0.0
    for stamp, _index, pnl in rows:
        running = round(running + pnl, 2)
        best = max(best, running)
        worst = min(worst, running)
        points.append({"ts": stamp.isoformat(), "value": running})
    return {
        "points": points,
        "trades": len(points),
        "change": running,
        "best": best,
        "worst": worst,
    }


def live_preset(
    summary: dict[str, Any],
    initial_capital: float,
    r_values: list[float] | tuple[float, ...] | None = None,
    *,
    now: datetime | None = None,
    timezone_name: str = "UTC",
    current: dict[str, Any] | None = None,
    base_risk: float = BASE_RISK,
    base_trades: int = BASE_TRADES,
    base_daily_loss: float | None = None,
) -> dict[str, Any]:
    """Auto preset recomputed from the real closed history + the time of day.

    Builds on `choose_auto_preset` (winrate, expectancy, drawdown, streak,
    dispersion) and adds two rules of the adaptive overlay:

    * **close-hour trim**: in the last hour of the session the size is cut to
      half; late entries are the worst of a mean-reversion day;
    * **volatility brake**: an R dispersion above 1.5 halves the size before
      the preset does (already in the base rule), above 2.5 forces the minimum
      size (a quarter of the base risk);
    * **steady edge step up**: with at least `MIN_SAMPLE` closed trades, a profit
      factor at or above 1.5, a win rate at or above 55%, fewer than three
      losses in a row and a drawdown under 10%, the size steps up to 1.5x the
      base risk.
    """
    summary = closed_summary(summary)
    base_risk = float(base_risk)
    base_trades = int(base_trades)
    base_daily = _daily_loss(base_risk) if base_daily_loss is None else float(base_daily_loss)
    preset = dict(
        choose_auto_preset(
            summary,
            initial_capital,
            r_values,
            base_risk=base_risk,
            base_trades=base_trades,
            base_daily_loss=base_daily,
        )
    )
    bucket = time_bucket(now, timezone_name)
    trades = int(summary.get("trades") or 0)
    reasons = list(preset.get("reasons") or [])
    risk = _num(preset.get("risk_per_trade_pct"), base_risk)
    spread = dispersion(r_values)
    profit_factor = _num(summary.get("profit_factor"), 0.0)
    win_rate = _num(summary.get("win_rate"), 0.0)
    streak = int(summary.get("max_loss_streak", 0) or 0)
    drawdown_pct = (_num(summary.get("max_drawdown"), 0.0) / initial_capital * 100.0) if initial_capital > 0 else 0.0
    # The step up needs a real sample: three lucky trades with profit factor
    # 25 are not a steady edge, and the base rule already kept the base preset
    # for them. Without this gate the overlay contradicted it and tripled the
    # risk on three trades.
    steady = (
        trades >= MIN_SAMPLE
        and win_rate >= 0.55
        and profit_factor >= 1.5
        and streak < 3
        and bucket != "close"
    )
    if spread is not None and spread > 2.5:
        risk = min(risk, round(base_risk * 0.25, 2))
        reasons.append("volatility above 2.5R: minimum size")
    elif steady and drawdown_pct < 10.0:
        risk = round(base_risk * 1.5, 2)
        reasons.append("steady edge (PF above 1.5): one small step up")
    if bucket == "close" and risk > base_risk * 0.5:
        risk = round(risk / 2.0, 2)
        reasons.append("close hour: half size")
    preset["risk_per_trade_pct"] = round(risk, 2)
    preset["reasons"] = reasons
    preset["bucket"] = bucket
    preset["volatility"] = spread
    preset["base"] = {
        "risk_per_trade_pct": base_risk,
        "max_trades_per_day": base_trades,
        "max_daily_loss_pct": base_daily,
    }
    preset["basis"] = {
        "trades": trades,
        "min_sample": MIN_SAMPLE,
        "win_rate_pct": round(win_rate * 100.0, 1),
        "expectancy_r": round(_num(summary.get("expectancy_r"), 0.0), 3),
        "profit_factor": round(profit_factor, 2),
        "drawdown_pct": round(drawdown_pct, 1),
        "loss_streak": streak,
        "volatility": spread,
        "bucket": bucket,
        "initial_capital": initial_capital,
    }
    preset["explained"] = explain_preset(
        summary,
        initial_capital,
        r_values,
        bucket=bucket,
        base_risk=base_risk,
        base_trades=base_trades,
    )
    preset["forward"] = forward_vs_base(summary, r_values)
    if current is not None:
        preset["changed"] = {
            key: (current.get(key), preset.get(key))
            for key in ("risk_per_trade_pct", "max_trades_per_day", "max_daily_loss_pct")
            if current.get(key) != preset.get(key)
        }
        # A snapshot with no history keeps the configured base risk: the "no
        # history: half size" proposal is for a first trade, not a change the
        # running bot should apply to a profile that was just configured.
        if int(summary.get("trades") or 0) <= 0:
            preset["changed"] = {}
    return preset

def feed_status(
    last_bar_ts: Any,
    quality: str | None = None,
    now: datetime | None = None,
    *,
    ok_s: float = 180.0,
    stale_s: float = 900.0,
) -> dict[str, Any]:
    """Freshness of the market feed for the Auto Trading page.

    The engine already watches the age of the last candle for entries; the page
    had no way to show it. This turns `last_bar_ts` into one short chip:
    `feed ok · last candle 42s ago`, `feed delayed · last candle 4 min ago`,
    `feed stale · last candle 21 min ago` or `feed unknown · waiting for the
    first candle`. The state is `ok` up to 3 minutes, `delayed` up to 15
    minutes and `stale` beyond, or whatever sharper state the engine reported
    (`stale`/`degraded`). Junk never invents an age.
    """
    moment = now if isinstance(now, datetime) else datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    stamp: datetime | None = None
    if isinstance(last_bar_ts, datetime):
        stamp = last_bar_ts if last_bar_ts.tzinfo else last_bar_ts.replace(tzinfo=timezone.utc)
    elif isinstance(last_bar_ts, str) and last_bar_ts.strip():
        try:
            parsed = datetime.fromisoformat(last_bar_ts.strip().replace("Z", "+00:00"))
            stamp = parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            stamp = None
    reported = str(quality or "").strip().lower()
    if stamp is None:
        state = "stale" if reported == "stale" else "unknown"
        return {
            "ts": None,
            "age_s": None,
            "state": state,
            "text": "feed stale · no candle for too long" if state == "stale" else "feed unknown · waiting for the first candle",
        }
    age = max(0.0, (moment - stamp).total_seconds())
    if age <= ok_s and reported not in {"stale", "degraded"}:
        state = "ok"
    elif age <= stale_s and reported != "stale":
        state = "delayed"
    else:
        state = "stale"
    label = {"ok": "feed ok", "delayed": "feed delayed", "stale": "feed stale"}[state]
    if age < 90:
        span = f"{int(round(age))}s"
    elif age < 3600:
        span = f"{int(age // 60)} min"
    else:
        hours = int(age // 3600)
        minutes = int((age % 3600) // 60)
        span = f"{hours}h {minutes:02d}m"
    text = f"{label} · last candle {span} ago"
    return {"ts": stamp.isoformat(), "age_s": round(age, 1), "state": state, "text": text}
