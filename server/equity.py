"""Reconstruct the equity curve from the book, which is the only truth.

The curve was written when closing each operation with the equity that was in
memory. An old tick could close the same operation twice: the book
was left with a single row—`insert_trade_once` rejects the repeated one—but the
memory added the P&L twice, and that deviation was stored in the curve and in
the state of the engine. Result: the panel showed 24,210.09 and the book said
24,356.41.

Rebuilding from operations returns all three things to the same figure:

    python -m server.equity --profile profiles/okx # teach, don't touch
    python -m server.equity --profile profiles/okx --apply # rewrite with copy

`--apply` makes a copy of the base before touching anything and is idempotent: two
consecutive passes leave exactly the same table."""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median
from typing import Any

from .migrations import apply_migrations

EQUITY_TOLERANCE = 0.01
# Below this a net result is flat: 1.1 - 1.0 - 0.1 leaves 9.7e-18 in binary
# floating point, and that residue used to count as a win.
FLAT_EPSILON = 1e-9


class BookError(ValueError):
    """A book row the repair tool cannot read; the message names the row."""


def _instant(value: Any) -> datetime:
    """Instant ISO Text: Sorting by text lies if there are different offsets."""
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        stamp = datetime.fromisoformat(text)
    except ValueError:
        raise BookError(f"{value!r} is not a timestamp") from None
    return stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)


def load_trades(db_path: Path, mode: str | None = "paper") -> list[dict[str, Any]]:
    try:
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as error:
        raise BookError(f"the database cannot be opened: {error}") from None
    conn.row_factory = sqlite3.Row
    try:
        try:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(trades)")}
            funding = "funding" if "funding" in columns else "0.0 AS funding"
            where = "WHERE mode = ?" if mode else ""
            params: tuple[Any, ...] = (mode,) if mode else ()
            rows = conn.execute(
                "SELECT id, opened_ts, closed_ts, pnl_gross, fees, "
                f"{funding}, pnl_net FROM trades {where}",
                params,
            ).fetchall()
        except sqlite3.Error as error:
            # A file that is not a book (a copy interrupted, another format)
            # is damage to name, not a traceback before the tool can say so.
            raise BookError(f"the database cannot be read: {error}") from None
    finally:
        conn.close()
    trades = [dict(row) for row in rows]
    for trade in trades:
        try:
            _instant(trade["closed_ts"])
        except BookError:
            raise BookError(
                f"trade {trade['id']}: closed_ts {trade['closed_ts']!r} is not a timestamp"
            ) from None
    trades.sort(key=lambda trade: (_instant(trade["closed_ts"]), trade["id"]))
    return trades


def _number(trade: dict[str, Any], field: str) -> float:
    """One money cell; text and non-finite values name the row instead of crashing.

    An empty cell is damage, not a free trade: SQLite keeps '' as TEXT in a
    REAL column, and `float('' or 0.0)` turned that into zero fees.
    """
    raw = trade.get(field)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        # A unit caller may pass only `closed_ts` and `pnl_net`; a loaded row
        # always has every selected column, so a present empty cell is damage.
        if field in trade:
            raise BookError(f"trade {trade.get('id')}: {field} is missing")
        return 0.0
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise BookError(f"trade {trade.get('id')}: {field} is not a number") from None
    if not math.isfinite(value):
        raise BookError(f"trade {trade.get('id')}: {field} is not finite")
    return value


def _net(trade: dict[str, Any]) -> float:
    """Net P&L from its components, not from the copy that may have been
    left behind. Rows before column `funding` do not have
    components and keep your `pnl_net` saved; nothing is invented."""
    gross = _number(trade, "pnl_gross")
    fees = _number(trade, "fees")
    funding = _number(trade, "funding")
    stored = _number(trade, "pnl_net")
    if gross == 0.0 and fees == 0.0 and funding == 0.0 and stored != 0.0:
        return stored
    return gross - fees + funding


def _trade_view(trade: dict[str, Any] | None) -> dict[str, Any] | None:
    """The row a summary names: id, close and net, not the whole record."""
    if trade is None:
        return None
    return {"id": trade["id"], "closed_ts": trade["closed_ts"], "net": round(_net(trade), 8)}


def curve(trades: list[dict[str, Any]], initial: float) -> list[dict[str, Any]]:
    """One point per closed transaction, in closing order, accumulating the net P&L."""
    running = float(initial)
    points: list[dict[str, Any]] = []
    for trade in trades:
        running += _net(trade)
        points.append({"ts": trade["closed_ts"], "equity": round(running, 8)})
    return points


def drawdown(points: list[dict[str, Any]], initial: float) -> dict[str, float]:
    """The deepest fall from a previous peak, in money and as a share of it."""
    peak = float(initial)
    worst_share = 0.0
    worst_money = 0.0
    for point in points:
        equity_value = float(point["equity"])
        peak = max(peak, equity_value)
        if peak <= 0:
            continue
        share = (peak - equity_value) / peak
        if share > worst_share:
            worst_share = share
            worst_money = peak - equity_value
    return {"money": round(worst_money, 8), "pct": round(worst_share * 100, 4)}


def max_loss_streak(trades: list[dict[str, Any]]) -> int:
    """Longest run of losing closes in the book; a flat close keeps it going."""
    longest = 0
    current = 0
    for trade in trades:
        net = _net(trade)
        if net < -FLAT_EPSILON:
            current += 1
            longest = max(longest, current)
        elif net > FLAT_EPSILON:
            current = 0
    return longest


def max_win_streak(trades: list[dict[str, Any]]) -> int:
    """Longest run of winning closes in the book; a flat close keeps it going,
    the same rule as `max_loss_streak`."""
    longest = 0
    current = 0
    for trade in trades:
        net = _net(trade)
        if net > FLAT_EPSILON:
            current += 1
            longest = max(longest, current)
        elif net < -FLAT_EPSILON:
            current = 0
    return longest


def _day(value: Any) -> date:
    """The UTC date of a close, whatever offset its text carries."""
    # `.date()` on an aware datetime keeps its own offset; convert first.
    return _instant(value).astimezone(timezone.utc).date()


def day_stats(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """The summary of the last day with operations, as carried out by the engine."""
    if not trades:
        return {"trades": 0, "wins": 0, "losses": 0, "pnl": 0.0, "consecutive_losses": 0}
    # The engine closes in UTC; a row written as `23:30-05:00` belongs to the
    # next UTC day, and slicing the text put it in the day before.
    session = _day(trades[-1]["closed_ts"])
    same_day = [t for t in trades if _day(t["closed_ts"]) == session]
    wins = sum(1 for t in same_day if _net(t) > FLAT_EPSILON)
    losses = sum(1 for t in same_day if _net(t) < -FLAT_EPSILON)
    # The same rule the live engine applies when it closes a trade: a flat
    # close is neither a win nor a loss. Counting it as a loss here rebuilt
    # a streak the engine never had after a restart, and that streak can
    # trigger the loss-streak brake by itself.
    streak = 0
    for trade in reversed(same_day):
        net = _net(trade)
        if net > FLAT_EPSILON:
            break
        if net < -FLAT_EPSILON:
            streak += 1
    return {
        "trades": len(same_day),
        "wins": wins,
        "losses": losses,
        "pnl": round(sum(_net(t) for t in same_day), 8),
        "consecutive_losses": streak,
    }


def daily_pnl(trades: list[dict[str, Any]]) -> dict[str, float]:
    """Net P&L per UTC close date, the same day rule as `day_stats`."""
    totals: dict[str, float] = {}
    for trade in trades:
        day = _day(trade["closed_ts"]).isoformat()
        totals[day] = totals.get(day, 0.0) + _net(trade)
    return totals


def best_and_worst_day(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """The best and worst UTC days in the book.

    Ties go to the latest day for the best and the earliest for the worst, so
    the same book always names the same days.
    """
    totals = daily_pnl(trades)
    if not totals:
        return {"best_day": None, "best_day_pnl": None,
                "worst_day": None, "worst_day_pnl": None}
    best_day, best_pnl = max(totals.items(), key=lambda item: (item[1], item[0]))
    worst_day, worst_pnl = min(totals.items(), key=lambda item: (item[1], item[0]))
    return {
        "best_day": best_day,
        "best_day_pnl": round(best_pnl, 8),
        "worst_day": worst_day,
        "worst_day_pnl": round(worst_pnl, 8),
    }


def engine_alive(db_path: Path, *, window_s: float = 120.0) -> bool:
    """Is there a writing engine on this base right now?

    It relies on the beat that `_persist` leaves in each candle. Rewrite the curve
    with the engine alive it is a lost race: the next sail returns
    Write from your memory and undo the work."""
    try:
        conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT value FROM kv WHERE key = 'heartbeat'").fetchone()
        finally:
            conn.close()
    except sqlite3.DatabaseError:
        return False
    if not row:
        return False
    try:
        stamp = datetime.fromisoformat(json.loads(row[0]))
    except (TypeError, ValueError):
        return False
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - stamp).total_seconds() < window_s


def _kv_value(raw: Any) -> tuple[Any, bool]:
    """Read a stored JSON value; the flag says the text was not valid JSON."""
    if raw is None:
        return None, False
    try:
        return json.loads(raw), False
    except (TypeError, ValueError):
        return None, True


def _curve_number(raw: Any) -> float | None:
    """A finite equity figure, or None for NULL, text, NaN and infinity."""
    try:
        number = float(raw)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _kv_number(raw: Any) -> tuple[float | None, bool]:
    """Read a stored number; a broken or non-finite value is not a figure."""
    value, bad = _kv_value(raw)
    if bad or value is None:
        return None, bad
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None, True
    if not math.isfinite(number):
        return None, True
    return number, False


def current(db_path: Path) -> dict[str, Any]:
    """What's in store now: last row of the curve and state equity.

    A repair tool must survive the damage it is called to repair. A hand-edited
    `kv` value (or a half-written one) is reported as bad instead of crashing
    the audit before it can name the problem.
    """
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = int(conn.execute("SELECT COUNT(*) AS c FROM equity").fetchone()["c"])
        last = conn.execute("SELECT ts, equity FROM equity ORDER BY id DESC LIMIT 1").fetchone()
        kv = conn.execute("SELECT value FROM kv WHERE key = 'equity'").fetchone()
        stats = conn.execute("SELECT value FROM kv WHERE key = 'day_stats'").fetchone()
        peak = conn.execute("SELECT value FROM kv WHERE key = 'peak_equity'").fetchone()
        exit = conn.execute("SELECT value FROM kv WHERE key = 'last_exit_ts'").fetchone()
    finally:
        conn.close()
    equity_value, equity_bad = _kv_number(kv["value"] if kv else None)
    peak_value, peak_bad = _kv_number(peak["value"] if peak else None)
    stats_value, stats_bad = _kv_value(stats["value"] if stats else None)
    last_value = _curve_number(last["equity"]) if last else None
    # A stale or unreadable `last_exit_ts` moves the cooldown and the loss-streak
    # expiry: it is a derived copy the audit must compare with the book.
    exit_value: str | None = None
    exit_bad = False
    if exit is not None:
        raw_exit, exit_bad = _kv_value(exit["value"])
        if not exit_bad:
            try:
                exit_value = _instant(raw_exit).isoformat()
            except BookError:
                exit_bad = True
    bad = [
        name
        for name, broken in (
            ("equity", equity_bad),
            ("peak_equity", peak_bad),
            ("day_stats", stats_bad),
            # A hand-edited curve row is damage the repair tool must name, not
            # a value to crash on before it can rebuild the curve.
            ("curve", last is not None and last_value is None),
            ("last_exit", exit_bad),
        )
        if broken
    ]
    return {
        "rows": rows,
        "last_ts": last["ts"] if last else None,
        "last_equity": last_value,
        "kv_equity": equity_value,
        "kv_peak": peak_value,
        "kv_day_stats": stats_value,
        "kv_last_exit": exit_value,
        "kv_bad": bad,
    }


def stored_curve(db_path: Path) -> list[dict[str, Any]]:
    """The entire saved curve, in the order it was written."""
    conn = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT ts, equity FROM equity ORDER BY id").fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def audit(db_path: Path, initial: float, mode: str | None = "paper") -> dict[str, Any]:
    """Do saved book, curve and state match?

    Not just the last figure: a shifted curve can end in the number
    correct and still count operations that are no longer in the book. If
    They compare all points, the number of rows and the status of `kv`."""
    planned = plan(db_path, initial, mode)
    stored = current(db_path)
    points = stored_curve(db_path)
    issues: list[str] = []
    differences: dict[str, Any] = {}
    expected = float(planned["last_equity"])
    state = stored["kv_equity"]
    last = stored["last_equity"]

    # A newly created database has no saved copies and no book: there is no
    # contradiction to block. A full book without a curve is not new, it is
    # lost state, and the audit must say so.
    if state is None and not points and not planned["trades"] and not stored["kv_bad"]:
        return {
            "ok": True,
            "uninitialized": True,
            "trades": planned["trades"],
            "expected_equity": expected,
            "stored_state": None,
            "stored_last": None,
            "stored_peak": stored["kv_peak"],
            "curve_rows": 0,
            "expected_rows": 0,
            "issues": [],
            "differences": {},
        }

    if "equity" in stored["kv_bad"]:
        issues.append("bad_state")
    elif state is None:
        issues.append("missing_state")
    if not points and planned["trades"]:
        issues.append("missing_curve")
    if "curve" in stored["kv_bad"]:
        issues.append("bad_curve")
    if len(points) != len(planned["curve"]):
        differences["curve_rows"] = len(points) - len(planned["curve"])
        issues.append("curve_rows")
    for index, (got, want) in enumerate(zip(points, planned["curve"], strict=False)):
        try:
            got_ts = _instant(got["ts"])
        except BookError:
            # The book is fine; the stored copy is the damaged one. The audit
            # must name that row and keep going, not abort as if the book
            # could not be read at all.
            differences[f"curve_ts_{index}"] = {
                "stored": str(got["ts"]),
                "ledger": str(want["ts"]),
            }
            if "bad_curve" not in issues:
                issues.append("bad_curve")
            break
        if got_ts != _instant(want["ts"]):
            differences[f"curve_ts_{index}"] = {
                "stored": str(got["ts"]),
                "ledger": str(want["ts"]),
            }
            issues.append("curve_timestamp")
            break
        got_value = _curve_number(got["equity"])
        if got_value is None:
            if "bad_curve" not in issues:
                issues.append("bad_curve")
            break
        delta = got_value - float(want["equity"])
        if abs(delta) > EQUITY_TOLERANCE:
            differences[f"curve_equity_{index}"] = round(delta, 8)
            issues.append("curve_equity")
            break
    if "last_exit" in stored["kv_bad"]:
        issues.append("bad_last_exit")
    # A stored exit later or earlier than the last close extends or cuts the
    # cooldown and the loss-streak pause. A missing value is not an issue: the
    # engine falls back to the latest trade at boot.
    stored_exit = stored["kv_last_exit"]
    if (planned["last_exit_ts"] is not None and stored_exit is not None
            and _instant(stored_exit) != _instant(planned["last_exit_ts"])):
        differences["last_exit_vs_ledger"] = {
            "stored": stored_exit,
            "ledger": str(planned["last_exit_ts"]),
        }
        issues.append("last_exit")
    # `day_stats` is a derived copy `apply` rewrites; the engine restores it at
    # boot for the current session, so the audit cannot compare its counts with
    # the book's last day. It can still name a copy that is not readable: that
    # used to pass `--strict` while `current()` reported it as damage.
    stats = stored["kv_day_stats"]
    if "day_stats" in stored["kv_bad"] or (stats is not None and not isinstance(stats, dict)):
        issues.append("bad_day_stats")
    # `pnl_net` is a stored copy of gross - fees + funding, the same kind of
    # derived value as a STORED generated column: it can disagree with its
    # inputs while an integrity check still says ok. `apply` rewrites it, so a
    # dry run that calls the book clean while the repair would change it lies.
    mismatched_net = int(planned["pnl_net_mismatches"])
    if mismatched_net:
        differences["pnl_net_mismatches"] = mismatched_net
        issues.append("pnl_net")
    if state is not None and abs(float(state) - expected) > EQUITY_TOLERANCE:
        differences["state_vs_ledger"] = round(float(state) - expected, 8)
        issues.append("state")
    if last is not None and abs(float(last) - expected) > EQUITY_TOLERANCE:
        differences["curve_vs_ledger"] = round(float(last) - expected, 8)
        issues.append("curve")
    peak = stored["kv_peak"]
    if "peak_equity" in stored["kv_bad"]:
        issues.append("bad_peak")
    elif peak is not None:
        required = max(float(initial), float(planned["peak_equity"]), expected)
        if float(peak) < required - EQUITY_TOLERANCE:
            differences["peak_below_equity"] = round(float(peak) - required, 8)
            issues.append("peak")

    return {
        "ok": not issues,
        "uninitialized": False,
        "trades": planned["trades"],
        "expected_equity": expected,
        "stored_state": state,
        "stored_last": last,
        "stored_peak": peak,
        "curve_rows": len(points),
        "expected_rows": len(planned["curve"]),
        "issues": issues,
        "differences": differences,
    }


def plan(db_path: Path, initial: float, mode: str | None = "paper") -> dict[str, Any]:
    trades = load_trades(db_path, mode)
    days = daily_pnl(trades)
    points = curve(trades, initial)
    wins = [trade for trade in trades if _net(trade) > FLAT_EPSILON]
    losses = [trade for trade in trades if _net(trade) < -FLAT_EPSILON]
    gross_profit = sum(_net(trade) for trade in wins)
    gross_loss = -sum(_net(trade) for trade in losses)
    return {
        "mode": mode,
        "trades": len(trades),
        # The span the summary covers: twelve closes in one afternoon and
        # twelve over three weeks are not the same sample.
        "active_days": len(days),
        "trades_per_day": round(len(trades) / len(days), 2) if days else None,
        "curve": points,
        "last_equity": points[-1]["equity"] if points else float(initial),
        # The peak is what measures the drawdown: it is also reconstructed.
        "peak_equity": max([float(initial)] + [p["equity"] for p in points]),
        "drawdown": drawdown(points, initial),
        "max_loss_streak": max_loss_streak(trades),
        "max_win_streak": max_win_streak(trades),
        # The single best and worst decided closes, with the row that carries
        # them: the averages say how the book behaves, these say what happened.
        "best_trade": _trade_view(max(wins, key=_net) if wins else None),
        "worst_trade": _trade_view(min(losses, key=_net) if losses else None),
        **best_and_worst_day(trades),
        # Wins and losses by the same flat rule the engine uses; a book with no
        # decided close has no rate and a book with no losing close has no PF.
        "win_rate": round(len(wins) / (len(wins) + len(losses)), 4) if wins or losses else None,
        "profit_factor": round(gross_profit / gross_loss, 3) if gross_loss > 0 else None,
        # A profit factor of 1.4 means little without the size of the average
        # win and loss that produced it. The loss keeps its sign.
        "avg_win": round(gross_profit / len(wins), 8) if wins else None,
        "avg_loss": round(-gross_loss / len(losses), 8) if losses else None,
        # What one decided close is worth on average: the win rate says how
        # often it wins, this says how much each decision returns.
        "expectancy": (
            round((gross_profit - gross_loss) / (len(wins) + len(losses)), 8)
            if wins or losses else None
        ),
        # The mean hides one huge winner. The median decided close says what a
        # typical decision returned, so a single outlier cannot carry the book.
        "median_net": (
            round(median([_net(trade) for trade in wins + losses]), 8)
            if wins or losses else None
        ),
        # How long the book holds a position, in minutes: with funding and
        # fees it says whether the edge comes from quick exits or from waiting.
        # A row whose open is missing or later than its close is not a hold.
        "avg_hold_minutes": (
            round(sum(holds) / len(holds), 1) if (holds := _hold_minutes(trades)) else None
        ),
        "gross": round(sum(float(t.get("pnl_gross") or 0.0) for t in trades), 8),
        "fees": round(sum(float(t.get("fees") or 0.0) for t in trades), 8),
        "funding": round(sum(float(t.get("funding") or 0.0) for t in trades), 8),
        "net": round(sum(_net(t) for t in trades), 8),
        "day_stats": day_stats(trades),
        "last_exit_ts": trades[-1]["closed_ts"] if trades else None,
        # The stored `pnl_net` is a copy. Count the rows `--apply` would fix
        # before writing anything, so the dry run says what the repair touches.
        "pnl_net_mismatches": sum(
            1
            for trade in trades
            if abs(_net(trade) - float(trade.get("pnl_net") or 0.0)) > 1e-9
        ),
    }


def _hold_minutes(trades: list[dict[str, Any]]) -> list[float]:
    holds: list[float] = []
    for trade in trades:
        try:
            opened = _instant(trade.get("opened_ts"))
            closed = _instant(trade["closed_ts"])
        except BookError:
            continue
        minutes = (closed - opened).total_seconds() / 60
        if minutes >= 0:
            holds.append(minutes)
    return holds


def ensure_schema(db_path: Path) -> None:
    """Run migrations before writing; `load_trades` tolerates old databases."""
    conn = sqlite3.connect(db_path)
    try:
        apply_migrations(conn)
    finally:
        conn.close()


def apply(
    db_path: Path,
    initial: float,
    backup_dir: Path | None = None,
    mode: str | None = "paper",
) -> Path:
    """Rewrites `equity`, `kv` and the `pnl_net` derived from the book.

    It is idempotent: two passes leave exactly the same curve, the same
    state and the same peak. The copy is made before touching anything."""
    ensure_schema(db_path)
    planned = plan(db_path, initial, mode)
    trades = load_trades(db_path, mode)
    stored_peak = current(db_path)["kv_peak"]
    # The saved peak may be higher than the curve (it is written per candle):
    # Simply lowering it would weaken the hard brake. To lower it there is --reset-peak.
    peak = max(planned["peak_equity"], float(stored_peak or 0.0))
    backup_dir = backup_dir or Path(".build") / "books-backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = _backup_path(db_path, backup_dir)
    _copy_book(db_path, backup)

    conn = sqlite3.connect(db_path)
    repaired = 0
    try:
        with conn:
            conn.execute("DELETE FROM equity")
            conn.executemany(
                "INSERT INTO equity (ts, equity) VALUES (?, ?)",
                [(p["ts"], p["equity"]) for p in planned["curve"]],
            )
            conn.execute(
                "INSERT INTO kv (key, value) VALUES ('equity', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps(planned["last_equity"]),),
            )
            conn.execute(
                "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps(peak),),
            )
            conn.execute(
                "INSERT INTO kv (key, value) VALUES ('day_stats', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps(planned["day_stats"]),),
            )
            if planned["last_exit_ts"] is not None:
                conn.execute(
                    "INSERT INTO kv (key, value) VALUES ('last_exit_ts', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (json.dumps(planned["last_exit_ts"]),),
                )
            else:
                # No book, no last exit: a value left from a deleted trade
                # would anchor the cooldown to an operation that no longer exists.
                conn.execute("DELETE FROM kv WHERE key = 'last_exit_ts'")
            # `pnl_net` is a derived copy: if it does not match its
            # components, is corrected in the same transaction. It is not touched
            # `r_multiple` because it cannot be reconstructed without the original risk.
            for trade in trades:
                net = _net(trade)
                if abs(net - float(trade.get("pnl_net") or 0.0)) > 1e-9:
                    conn.execute(
                        "UPDATE trades SET pnl_net=? WHERE id=?", (net, trade["id"])
                    )
                    repaired += 1
            if repaired:
                conn.execute(
                    "INSERT INTO events (ts, level, category, message, meta) "
                    "VALUES (?,?,?,?,?)",
                    (
                        datetime.now(timezone.utc).isoformat(),
                        "warn",
                        "maintenance",
                        f"{repaired} operation(s): pnl_net corrected from gross - fees + funding",
                        json.dumps({"repaired": repaired}),
                    ),
                )
    finally:
        conn.close()
    return backup


def repair(
    db_path: Path,
    initial: float,
    backup_dir: Path | None = None,
    mode: str | None = "paper",
) -> dict[str, Any]:
    """Rebuild the saved account from the trade book when it does not match.

    The book is the only truth. When the audit fails, the curve, the saved
    state and the derived ``pnl_net`` are rewritten from it, with a copy of
    the database kept first. A clean account is left untouched. A book that
    cannot be read is reported and nothing is written.
    """
    try:
        before = audit(db_path, initial, mode)
    except (BookError, OSError, sqlite3.Error) as error:
        return {
            "repaired": False,
            "ok": False,
            "before": {},
            "after": {},
            "backup": None,
            "error": str(error),
        }
    if before["ok"]:
        return {
            "repaired": False,
            "ok": True,
            "before": before,
            "after": before,
            "backup": None,
        }
    try:
        backup = apply(db_path, initial, backup_dir=backup_dir, mode=mode)
        after = audit(db_path, initial, mode)
    except (BookError, OSError, sqlite3.Error) as error:
        return {
            "repaired": False,
            "ok": False,
            "before": before,
            "after": before,
            "backup": None,
            "error": str(error),
        }
    return {
        "repaired": True,
        "ok": bool(after["ok"]),
        "before": before,
        "after": after,
        "backup": str(backup),
    }


def _copy_book(db_path: Path, backup: Path) -> None:
    """A consistent copy, WAL included.

    A stopped engine can leave committed rows in `terminal.db-wal`; copying
    the `.db` alone dropped them exactly when this tool runs after a crash.
    """
    source = sqlite3.connect(f"file:{db_path.resolve().as_posix()}?mode=ro", uri=True)
    target = sqlite3.connect(backup)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()


def _backup_path(db_path: Path, backup_dir: Path, now: datetime | None = None) -> Path:
    """A free backup name; two repairs in the same second must both keep a copy."""
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%d-%H%M%S")
    candidate = backup_dir / f"{db_path.stem}-{stamp}.db"
    index = 2
    while candidate.exists():
        candidate = backup_dir / f"{db_path.stem}-{stamp}-{index}.db"
        index += 1
    return candidate


def reset_peak(
    db_path: Path,
    initial: float,
    backup_dir: Path | None = None,
    mode: str | None = "paper",
) -> dict[str, Any]:
    """It puts the peak in the equity of the book: the exit of a hard stop.

    The hard brake blocks forever because, without operating, equity cannot
    return to the peak. This does not change the risk: it leaves a record—event and copy—
    that someone accepted the loss and remeasures the drawdown from here."""
    planned = plan(db_path, initial, mode)
    before = current(db_path)
    backup_dir = backup_dir or Path(".build") / "books-backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = _backup_path(db_path, backup_dir)
    _copy_book(db_path, backup)
    now = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        with conn:
            conn.execute(
                "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (json.dumps(planned["last_equity"]),),
            )
            conn.execute(
                "INSERT INTO events (ts, level, category, message, meta) VALUES (?,?,?,?,?)",
                (
                    now,
                    "warn",
                    "risk",
                    "peak reset to book equity:"
                    f"{before['kv_peak']} -> {planned['last_equity']}",
                    json.dumps(
                        {
                            "before": before["kv_peak"],
                            "after": planned["last_equity"],
                            "reason": "manual",
                        }
                    ),
                ),
            )
    finally:
        conn.close()
    return {"backup": str(backup), "before": before["kv_peak"], "after": planned["last_equity"]}


def _resolve(args: argparse.Namespace) -> Path:
    if args.db:
        return Path(args.db)
    return Path(args.profile) / "terminal.db"


def main(argv: list[str] | None = None) -> int:
    try:
        return _main(argv)
    except BookError as error:
        print(f"cannot read the book: {error}", flush=True)
        return 2


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Rebuild equity from the book")
    parser.add_argument("--db", default=None, help="database (default data/terminal.db)")
    parser.add_argument("--profile", default=None, help="profile folder, for example profiles/okx")
    parser.add_argument("--capital", type=float, default=25000.0, help="initial capital")
    parser.add_argument(
        "--mode",
        default="paper",
        help="mode of the book to rebuild (paper by default; 'all' for all)",
    )
    parser.add_argument("--apply", action="store_true", help="rewrite the base (with copy)")
    parser.add_argument(
        "--force",
        action="store_true",
        help="rewrites even if the engine is still alive (it falls apart on the next candle)",
    )
    parser.add_argument(
        "--reset-peak",
        action="store_true",
        help="puts the peak in book equity (explicit exit from a hard stop)",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="exit 2 when the stored curve, state and book do not match",
    )
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    db_path = _resolve(args) if (args.db or args.profile) else Path("data/terminal.db")
    if not db_path.is_file():
        print(f"does not exist {db_path}", flush=True)
        return 1

    if (args.apply or args.reset_peak) and not args.force and engine_alive(db_path):
        print(
            "the engine is alive in this base: stop it or use --force"
            "(the next candle would undo the change)",
            flush=True,
        )
        return 2

    mode = None if args.mode == "all" else args.mode
    if args.reset_peak:
        result = reset_peak(db_path, args.capital, mode=mode)
        print(f"peak reset: {result['before']} -> {result['after']}", flush=True)
        print(f"copy: {result['backup']}", flush=True)
        return 0

    planned = plan(db_path, args.capital, mode)
    before = current(db_path)
    audit_before = audit(db_path, args.capital, mode)
    effective_peak = max(planned["peak_equity"], float(before["kv_peak"] or 0.0))
    report = {
        "db": str(db_path),
        "mode": args.mode,
        "trades": planned["trades"],
        "components": {
            "gross": planned["gross"],
            "fees": planned["fees"],
            "funding": planned["funding"],
            "net": planned["net"],
        },
        "before": before,
        "audit_before": audit_before,
        "after": {
            "rows": len(planned["curve"]),
            "last_equity": planned["last_equity"],
            "peak_equity": effective_peak,
            "peak_kept": effective_peak > planned["peak_equity"],
            "drawdown": planned["drawdown"],
            "day_stats": planned["day_stats"],
        },
        "apply": bool(args.apply),
    }

    if args.apply:
        report["backup"] = str(apply(db_path, args.capital, mode=mode))
        report["audit_after"] = audit(db_path, args.capital, mode)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"base: {db_path} · mode: {args.mode}")
        print(f"operations in the book: {planned['trades']}")
        print(
            f"components: gross {planned['gross']}, fees {planned['fees']}, "
            f"funding {planned['funding']}, net {planned['net']}"
        )
        if planned["pnl_net_mismatches"]:
            print(f"pnl_net to correct: {planned['pnl_net_mismatches']}")
        print(
            f"before: curve {before['rows']} rows, last {before['last_equity']}, "
            f"state {before['kv_equity']}, day {before['kv_day_stats']}"
        )
        print(
            "audit before: "
            + ("matches" if audit_before["ok"] else "does not match")
            + (f" · {', '.join(audit_before['issues'])}" if audit_before["issues"] else "")
        )
        print(
            f"after: curve {len(planned['curve'])} rows, last {planned['last_equity']}, "
            f"state {planned['last_equity']}, peak {effective_peak}, "
            f"day {planned['day_stats']}"
        )
        print(
            "worst drop from peak: "
            f"{planned['drawdown']['pct']:.2f}% ({planned['drawdown']['money']})"
        )
        wins_in_a_row = planned["max_win_streak"]
        losses_in_a_row = planned["max_loss_streak"]
        print(
            "longest run: "
            + ("1 win" if wins_in_a_row == 1 else f"{wins_in_a_row} wins")
            + " · "
            + ("1 loss" if losses_in_a_row == 1 else f"{losses_in_a_row} losses")
        )
        if planned["active_days"]:
            print(
                f"span: {planned['trades']} closes over {planned['active_days']} UTC "
                + ("day" if planned["active_days"] == 1 else "days")
                + f" · {planned['trades_per_day']:.2f} per day"
            )
        if planned["best_day"] is not None:
            print(
                f"best day: {planned['best_day']} {planned['best_day_pnl']:+.2f} · "
                f"worst: {planned['worst_day']} {planned['worst_day_pnl']:+.2f}"
            )
        best_trade = planned["best_trade"]
        worst_trade = planned["worst_trade"]
        if best_trade is not None or worst_trade is not None:
            shown = []
            if best_trade is not None:
                shown.append(
                    f"best {best_trade['net']:+.2f} "
                    f"({best_trade['id']}, {best_trade['closed_ts']})"
                )
            if worst_trade is not None:
                shown.append(
                    f"worst {worst_trade['net']:+.2f} "
                    f"({worst_trade['id']}, {worst_trade['closed_ts']})"
                )
            print("trade extremes: " + " · ".join(shown))
        rate = planned["win_rate"]
        factor = planned["profit_factor"]
        print(
            "win rate: " + ("-" if rate is None else f"{rate:.1%}")
            + " · profit factor: " + ("-" if factor is None else f"{factor:.2f}")
            + " · avg win/loss: "
            + ("-" if planned["avg_win"] is None else f"{planned['avg_win']:+.2f}")
            + "/"
            + ("-" if planned["avg_loss"] is None else f"{planned['avg_loss']:+.2f}")
            + " · expectancy: "
            + ("-" if planned["expectancy"] is None else f"{planned['expectancy']:+.2f}")
            + " · median: "
            + ("-" if planned["median_net"] is None else f"{planned['median_net']:+.2f}")
            + " · hold: "
            + ("-" if planned["avg_hold_minutes"] is None
               else f"{planned['avg_hold_minutes']:.0f} min avg")
        )
        if report["after"]["peak_kept"]:
            print(
                f"peak kept at {effective_peak}: the curve does not exceed it "
                "(to lower it, --reset-peak)"
            )
        if args.apply:
            print(f"copy: {report['backup']}")
            after_audit = report["audit_after"]
            print(
                "audit after: "
                + ("matches" if after_audit["ok"] else "does not match")
                + (f" · {', '.join(after_audit['issues'])}" if after_audit["issues"] else "")
            )
        else:
            print("dry run: nothing written (use --apply)")
    final_audit = report.get("audit_after", audit_before)
    if args.strict and not final_audit["ok"]:
        print(
            "audit does not match: " + ", ".join(final_audit["issues"]),
            flush=True,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
