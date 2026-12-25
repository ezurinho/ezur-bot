"""SQLite store in WAL mode.

The interface is intentionally narrow so a PostgreSQL implementation can replace
this module without touching callers.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .journal_insights import rename_tag_in_tags
from .migrations import CURRENT_VERSION, apply_migrations
from .models import TradeRecord

EVENTS_RETENTION = 5000
SCHEMA_VERSION = CURRENT_VERSION


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class _LockedCursor:
    """A cursor whose reads hold the connection lock.

    `execute` alone is not enough: the statement is stepped on `fetchone`,
    `fetchall` or iteration, and a commit from another thread on the same
    connection in between can hand back a half-built row.
    """

    def __init__(self, cursor: sqlite3.Cursor, lock: threading.RLock) -> None:
        self._cursor = cursor
        self._lock = lock

    def fetchone(self):
        with self._lock:
            return self._cursor.fetchone()

    def fetchall(self):
        with self._lock:
            return self._cursor.fetchall()

    def fetchmany(self, size: int | None = None):
        with self._lock:
            if size is None:
                return self._cursor.fetchmany()
            return self._cursor.fetchmany(size)

    def __iter__(self):
        with self._lock:
            yield from self._cursor

    def close(self) -> None:
        with self._lock:
            self._cursor.close()

    @property
    def lastrowid(self):
        return self._cursor.lastrowid

    @property
    def rowcount(self):
        return self._cursor.rowcount

    @property
    def description(self):
        return self._cursor.description

    def __getattr__(self, item: str) -> Any:
        return getattr(self._cursor, item)


class _LockedConnection:
    """One SQLite connection, serialised across threads.

    `sqlite3` with `check_same_thread=False` lets any thread call `commit`, and
    the engine (event loop) and a request handler can both be inside
    `with self.conn:` at the same time — which surfaces as
    «cannot commit - no transaction is active». A re-entrant lock is the least
    invasive truthful fix: writes and the reads that step a statement are
    serialised.
    """

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn
        self._lock = threading.RLock()

    def execute(self, *args: Any, **kwargs: Any):
        with self._lock:
            return _LockedCursor(self._conn.execute(*args, **kwargs), self._lock)

    def executemany(self, *args: Any, **kwargs: Any):
        with self._lock:
            return _LockedCursor(self._conn.executemany(*args, **kwargs), self._lock)

    def commit(self) -> None:
        with self._lock:
            self._conn.commit()

    def rollback(self) -> None:
        with self._lock:
            self._conn.rollback()

    def __enter__(self):
        self._lock.acquire()
        self._conn.__enter__()
        return self._conn

    def __exit__(self, *exc: Any):
        try:
            return self._conn.__exit__(*exc)
        finally:
            self._lock.release()

    def __getattr__(self, item: str) -> Any:
        return getattr(self._conn, item)

    def __setattr__(self, item: str, value: Any) -> None:
        # `row_factory` and `text_factory` are attributes of the real connection;
        # setting them on the proxy would silently keep returning tuples.
        if item in {"_conn", "_lock"}:
            object.__setattr__(self, item, value)
        else:
            setattr(self._conn, item, value)


# Intraday marks feeding the chart; They are not the audited curve.
EQUITY_MARKS_RETENTION = 5000


class Store:
    def __init__(self, db_path: str | Path = "data/terminal.db") -> None:
        path = Path(db_path)
        if path.parent and str(path.parent) not in ("", "."):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.conn = _LockedConnection(
            sqlite3.connect(str(path), check_same_thread=False, timeout=10.0)
        )
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        apply_migrations(self.conn)

    def close(self) -> None:
        self.conn.close()

    def backup(self, target: str | Path) -> Path:
        """Copy consistent with SQLite online backup, including the WAL."""
        path = Path(target)
        if path.resolve() == self.path.resolve():
            raise ValueError("backup target must differ from the live database")
        path.parent.mkdir(parents=True, exist_ok=True)
        destination = sqlite3.connect(str(path))
        try:
            self.conn.backup(destination)
        finally:
            destination.close()
        # A backup that doesn't open is not a backup. It is checked now, when
        # Failure only costs one file, and not the day it needs to be restored.
        check = sqlite3.connect(str(path))
        try:
            verdict = check.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check.close()
        if verdict != "ok":
            path.unlink(missing_ok=True)
            raise RuntimeError(f"backup fails integrity_check:{verdict}")
        return path

    # --- schema -----------------------------------------------------------
    def schema_version(self) -> int:
        row = self.conn.execute(
            "SELECT MAX(version) AS v FROM schema_migrations"
        ).fetchone()
        return int(row["v"] or 0)

    def tables(self) -> set[str]:
        rows = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        return {row["name"] for row in rows}

    # --- trades -----------------------------------------------------------
    def insert_trade(self, trade: TradeRecord) -> int:
        return self.insert_trade_once(trade)[0]

    def insert_trade_once(self, trade: TradeRecord) -> tuple[int, bool]:
        """Insert the operation and say if it was new.

        A closed operation is unique: same way, same instrument, same
        hours and same prices. A restart with backfill re-inserted a
        identical row and the day's P&L was counted twice. The second value
        matters: whoever has the equity in memory needs to know if it is
        operation was already posted before adding it back.

        An exit prior to the entry is not an operation: it is the trace of
        an old bar running over a live position. It is rejected out loud
        instead of saving a number that no screen can explain."""
        with self.conn:
            cur = self._insert_trade_row(trade)
        if cur.rowcount > 0:
            return int(cur.lastrowid or 0), True
        existing = self._find_trade(trade)
        return (int(existing["id"]) if existing else 0), False

    def insert_trade_with_equity(
        self, trade: TradeRecord, equity: float
    ) -> tuple[int, bool]:
        """Insert the closed trade and its equity point in one transaction.

        A crash between the two used to leave a trade with no point on the
        curve, and the next start refused to run until the audit repaired it.
        """
        with self.conn:
            cur = self._insert_trade_row(trade)
            if cur.rowcount > 0:
                self.conn.execute(
                    "INSERT INTO equity (ts, equity) VALUES (?, ?)",
                    (_iso(trade.closed_ts), equity),
                )
        if cur.rowcount > 0:
            return int(cur.lastrowid or 0), True
        existing = self._find_trade(trade)
        return (int(existing["id"]) if existing else 0), False

    def _insert_trade_row(self, trade: TradeRecord) -> sqlite3.Cursor:
        if trade.closed_ts < trade.opened_ts:
            raise ValueError(
                "impossible operation: close"
                f"{_iso(trade.closed_ts)}before opening{_iso(trade.opened_ts)}"
            )
        return self.conn.execute(
            """
            INSERT INTO trades (
                symbol, side, units, entry_price, exit_price, stop_price,
                target_price, opened_ts, closed_ts, pnl_gross, fees,
                funding, pnl_net, r_multiple, exit_reason, mode, signal_key,
                diagnostics
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT DO NOTHING
            """,
            (
                trade.symbol,
                trade.side,
                trade.units,
                trade.entry_price,
                trade.exit_price,
                trade.stop_price,
                trade.target_price,
                _iso(trade.opened_ts),
                _iso(trade.closed_ts),
                trade.pnl_gross,
                trade.fees,
                trade.funding,
                trade.pnl_net,
                trade.r_multiple,
                trade.exit_reason,
                trade.mode,
                trade.signal_key,
                json.dumps(trade.diagnostics),
            ),
        )

    def _find_trade(self, trade: TradeRecord) -> sqlite3.Row | None:
        row = self.conn.execute(
            """
            SELECT id FROM trades
             WHERE mode=? AND symbol=? AND side=? AND opened_ts=? AND closed_ts=?
               AND entry_price=? AND exit_price=? AND units=?
            """,
            (
                trade.mode,
                trade.symbol,
                trade.side,
                _iso(trade.opened_ts),
                _iso(trade.closed_ts),
                trade.entry_price,
                trade.exit_price,
                trade.units,
            ),
        ).fetchone()
        if row is not None or not trade.signal_key:
            return row
        # The same signal can be closed again with another bar (position
        # restored). It is not the same row, but it is the same operation:
        # returns the one that is already there so that the caller does not add it again.
        return self.conn.execute(
            "SELECT id FROM trades WHERE mode=? AND signal_key=? LIMIT 1",
            (trade.mode, trade.signal_key),
        ).fetchone()

    def list_trades(
        self,
        limit: int = 100,
        offset: int = 0,
        mode: str | None = None,
        side: str | None = None,
        start: str | datetime | None = None,
        end: str | datetime | None = None,
    ) -> list[dict[str, Any]]:
        """Most recent first, with optional filters on mode, side and date range."""
        clauses: list[str] = []
        params: list[Any] = []
        if mode:
            clauses.append("mode = ?")
            params.append(mode)
        if side:
            clauses.append("side = ?")
            params.append(side)
        if start is not None:
            clauses.append("closed_ts >= ?")
            params.append(_iso(start) if isinstance(start, datetime) else start)
        if end is not None:
            clauses.append("closed_ts <= ?")
            params.append(_iso(end) if isinstance(end, datetime) else end)
        query = "SELECT * FROM trades"
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY closed_ts DESC, id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        return [dict(row) for row in self.conn.execute(query, params)]

    def all_trades(
        self, limit: int = 1_000_000, mode: str | None = None
    ) -> list[TradeRecord]:
        return [
            TradeRecord.model_validate(row_to_trade(row))
            for row in reversed(self.list_trades(limit=limit, mode=mode))
        ]

    def realized_pnl(self, mode: str | None = None) -> float:
        query = "SELECT COALESCE(SUM(pnl_net), 0) AS total FROM trades"
        params: tuple[Any, ...] = ()
        if mode is not None:
            query += " WHERE mode = ?"
            params = (mode,)
        row = self.conn.execute(query, params).fetchone()
        return float(row["total"] or 0.0)

    def count_trades(self, mode: str | None = None) -> int:
        query = "SELECT COUNT(*) AS c FROM trades"
        params: tuple[Any, ...] = ()
        if mode is not None:
            query += " WHERE mode = ?"
            params = (mode,)
        return int(self.conn.execute(query, params).fetchone()["c"])

    def get_trade(self, trade_id: int) -> dict[str, Any] | None:
        """One stored trade by id, or None when it does not exist."""
        row = self.conn.execute(
            "SELECT * FROM trades WHERE id = ?", (int(trade_id),)
        ).fetchone()
        return dict(row) if row is not None else None

    # --- trade journal ----------------------------------------------------
    def trade_exists(self, trade_id: int) -> bool:
        row = self.conn.execute("SELECT 1 FROM trades WHERE id = ?", (trade_id,)).fetchone()
        return row is not None

    def _journal_row(self, row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
        try:
            parsed = json.loads(row["tags"])
        except (TypeError, ValueError):
            parsed = []
        tags = [str(tag) for tag in parsed] if isinstance(parsed, list) else []
        return {
            "trade_id": int(row["trade_id"]),
            "note": str(row["note"] or ""),
            "tags": tags,
            "updated_ts": str(row["updated_ts"] or ""),
        }

    def list_journal(self) -> dict[str, dict[str, Any]]:
        """Every saved journal entry keyed by the trade id as text (JSON object)."""
        rows = self.conn.execute(
            "SELECT trade_id, note, tags, updated_ts FROM trade_journal "
            "ORDER BY updated_ts DESC, trade_id DESC"
        ).fetchall()
        return {str(int(row["trade_id"])): self._journal_row(row) for row in rows}

    def get_journal_entry(self, trade_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT trade_id, note, tags, updated_ts FROM trade_journal WHERE trade_id = ?",
            (int(trade_id),),
        ).fetchone()
        return self._journal_row(row) if row is not None else None

    def save_journal_entry(
        self, trade_id: int, note: str, tags: list[str], ts: datetime | None = None
    ) -> dict[str, Any]:
        """Upsert a note; an empty note with no tags deletes the row."""
        stamp = _iso(ts or datetime.now(timezone.utc)) or ""
        with self.conn:
            if not note and not tags:
                self.conn.execute("DELETE FROM trade_journal WHERE trade_id = ?", (int(trade_id),))
                return {
                    "trade_id": int(trade_id),
                    "note": "",
                    "tags": [],
                    "updated_ts": stamp,
                    "cleared": True,
                }
            self.conn.execute(
                """
                INSERT INTO trade_journal (trade_id, note, tags, updated_ts)
                VALUES (?,?,?,?)
                ON CONFLICT(trade_id) DO UPDATE SET
                    note = excluded.note,
                    tags = excluded.tags,
                    updated_ts = excluded.updated_ts
                """,
                (int(trade_id), note, json.dumps(tags, ensure_ascii=False), stamp),
            )
        return {
            "trade_id": int(trade_id),
            "note": note,
            "tags": list(tags),
            "updated_ts": stamp,
            "cleared": False,
        }

    def rename_journal_tag(
        self, old: str, new: str, ts: datetime | None = None
    ) -> dict[str, Any]:
        """Replace one tag with another across every saved entry.

        The whole rewrite runs in one transaction so a failure leaves every
        entry with the old tag, never half the journal renamed. Entries that
        do not carry `old` are left untouched, including their timestamp.
        """
        stamp = _iso(ts or datetime.now(timezone.utc)) or ""
        rows = self.conn.execute("SELECT trade_id, tags FROM trade_journal").fetchall()
        updated = 0
        with self.conn:
            for row in rows:
                try:
                    parsed = json.loads(row["tags"])
                except (TypeError, ValueError):
                    parsed = []
                tags = [str(tag) for tag in parsed] if isinstance(parsed, list) else []
                renamed = rename_tag_in_tags(tags, old, new)
                if renamed == tags:
                    continue
                self.conn.execute(
                    "UPDATE trade_journal SET tags = ?, updated_ts = ? WHERE trade_id = ?",
                    (json.dumps(renamed, ensure_ascii=False), stamp, int(row["trade_id"])),
                )
                updated += 1
        return {"from": old, "to": new, "updated": updated}

    # --- events -----------------------------------------------------------
    def insert_event(
        self,
        level: str,
        category: str,
        message: str,
        meta: dict[str, Any] | None = None,
        ts: datetime | None = None,
    ) -> int:
        stamp = _iso(ts or datetime.now(timezone.utc))
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO events (ts, level, category, message, meta) VALUES (?,?,?,?,?)",
                (stamp, level, category, message, json.dumps(meta or {})),
            )
            # The retention is cut by id, not with a NOT IN on the entire
            # table: that subquery scans the whole table on every event, and a
            # backtest has thousands of events (16 s of 35 s of a run).
            cutoff = self.conn.execute(
                "SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET ?",
                (EVENTS_RETENTION - 1,),
            ).fetchone()
            if cutoff is not None:
                self.conn.execute("DELETE FROM events WHERE id < ?", (cutoff[0],))
        return int(cur.lastrowid or 0)

    def list_events(self, limit: int = 200, level: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM events"
        params: list[Any] = []
        if level:
            query += " WHERE level = ?"
            params.append(level)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        return [dict(row) for row in self.conn.execute(query, params)]

    def count_events(self) -> int:
        return int(self.conn.execute("SELECT COUNT(*) AS c FROM events").fetchone()["c"])

    # --- equity -----------------------------------------------------------
    def append_equity(self, equity: float, ts: datetime | None = None) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO equity (ts, equity) VALUES (?, ?)",
                (_iso(ts or datetime.now(timezone.utc)), equity),
            )

    def append_equity_mark(self, equity: float, ts: datetime | None = None) -> None:
        """Intraday mark to market, outside the audited curve.

        The `equity` curve has one row per closed operation and is the one that
        compare `server.equity`. These marks feed the graph without
        become rows that the audit has to explain."""
        with self.conn:
            cursor = self.conn.execute(
                # Backfill recalculates already marked minutes: replace with ts
                # avoid duplicates and refresh the id so that the graph continues
                # ordered by recency.
                "INSERT OR REPLACE INTO equity_marks (ts, equity) VALUES (?, ?)",
                (_iso(ts or datetime.now(timezone.utc)), equity),
            )
            # `id` is AUTOINCREMENT and only grows: the cut by the last id
            # inserted retains the same last N rows as NOT IN
            # above, but in O(1). The NOT IN materialized 5000 ids in each
            # candle and converted each backtest into O(candles x 5000).
            cutoff = int(cursor.lastrowid or 0) - EQUITY_MARKS_RETENTION
            if cutoff > 0:
                self.conn.execute("DELETE FROM equity_marks WHERE id <= ?", (cutoff,))

    def equity_marks(self, limit: int = 1000) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT ts, equity FROM equity_marks ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in reversed(rows)]

    def equity_curve(self, limit: int = 1000) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT ts, equity FROM equity ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in reversed(rows)]

    # --- key/value --------------------------------------------------------
    def kv_get(self, key: str) -> Any:
        row = self.conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        return json.loads(row["value"]) if row else None

    def kv_set(self, key: str, value: Any) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO kv (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value, default=str)),
            )

    def kv_set_many(
        self, values: dict[str, Any], *, delete: Iterable[str] = ()
    ) -> None:
        """Write or remove several keys in one transaction.

        The engine used one commit per key, so a process that died in the
        middle left the equity of one cycle beside the position of the last.
        """
        with self.conn:
            for key, value in values.items():
                self.conn.execute(
                    "INSERT INTO kv (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value, default=str)),
                )
            for key in delete:
                self.conn.execute("DELETE FROM kv WHERE key = ?", (key,))

    def kv_delete(self, key: str) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM kv WHERE key = ?", (key,))

    # --- backtests --------------------------------------------------------
    def save_backtest(self, run_id: str, payload: dict[str, Any]) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO backtests (run_id, ts, payload) VALUES (?,?,?) "
                "ON CONFLICT(run_id) DO UPDATE SET payload = excluded.payload",
                (run_id, _iso(datetime.now(timezone.utc)), json.dumps(payload, default=str)),
            )

    def get_backtest(self, run_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT payload FROM backtests WHERE run_id = ?", (run_id,)
        ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list_backtest_runs(self, cursor: str | None = None, limit: int = 25) -> dict[str, Any]:
        # `run_id` is random because it identifies the execution, so the
        # chronological order goes by `rowid` (the row is inserted at the end of the
        # run). The cursor is still the run_id, which the client treats as
        # opaque: it is translated to its rowid so random ids are not compared,
        # which could repeat or skip runs between pages.
        query = "SELECT rowid AS seq, run_id, ts, payload FROM backtests"
        params: list[Any] = []
        if cursor:
            anchor = self.conn.execute(
                "SELECT rowid FROM backtests WHERE run_id = ?", (cursor,)
            ).fetchone()
            if anchor is None:
                return {"runs": [], "has_more": False, "next_cursor": None}
            query += " WHERE rowid < ?"
            params.append(anchor["rowid"])
        query += " ORDER BY rowid DESC LIMIT ?"
        params.append(limit + 1)
        raw = [dict(row) for row in self.conn.execute(query, params)]
        has_more = len(raw) > limit
        raw = raw[:limit]
        runs: list[dict[str, Any]] = []
        for row in raw:
            try:
                payload = json.loads(row["payload"])
            except (TypeError, ValueError):
                payload = {}
            runs.append(
                {
                    "run_id": row["run_id"],
                    "ts": row["ts"],
                    "strategy_id": payload.get("strategy_id"),
                    "strategy_version": payload.get("strategy_version"),
                    "dataset_id": payload.get("dataset_id"),
                    "run_group": payload.get("run_group"),
                    "trades": len(payload.get("trades", [])),
                }
            )
        return {
            "runs": runs,
            "has_more": has_more,
            "next_cursor": runs[-1]["run_id"] if has_more and runs else None,
        }

    # --- trade features ---------------------------------------------------
    def save_trade_features(
        self,
        *,
        kind: str,
        ref_key: str,
        trade_id: int | None,
        signal_key: str,
        symbol: str,
        side: str,
        ts: str,
        reason: str,
        features: dict[str, Any],
    ) -> bool:
        """Save one feature row once. A repeated key is ignored, not rewritten."""
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO trade_features (
                    kind, ref_key, trade_id, signal_key, symbol, side, ts,
                    reason, features, created_ts
                ) VALUES (?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(ref_key) DO NOTHING
                """,
                (
                    kind,
                    ref_key,
                    trade_id,
                    signal_key,
                    symbol,
                    side,
                    ts,
                    reason,
                    json.dumps(features, default=str),
                    _iso(datetime.now(timezone.utc)),
                ),
            )
        return cur.rowcount > 0

    def _feature_row(self, row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
        try:
            features = json.loads(row["features"] or "{}")
        except (TypeError, ValueError):
            features = {}
        return {
            "id": int(row["id"]),
            "kind": row["kind"],
            "ref_key": row["ref_key"],
            "trade_id": row["trade_id"],
            "signal_key": row["signal_key"],
            "symbol": row["symbol"],
            "side": row["side"],
            "ts": row["ts"],
            "reason": row["reason"],
            "features": features if isinstance(features, dict) else {},
            "created_ts": row["created_ts"],
        }

    def list_trade_features(
        self, kind: str | None = None, limit: int = 5000
    ) -> list[dict[str, Any]]:
        if kind is None:
            rows = self.conn.execute(
                "SELECT * FROM trade_features ORDER BY ts ASC, id ASC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM trade_features WHERE kind = ? ORDER BY ts ASC, id ASC LIMIT ?",
                (kind, limit),
            ).fetchall()
        return [self._feature_row(row) for row in rows]

    def count_trade_features(self, kind: str | None = None) -> int:
        if kind is None:
            row = self.conn.execute("SELECT COUNT(*) c FROM trade_features").fetchone()
        else:
            row = self.conn.execute(
                "SELECT COUNT(*) c FROM trade_features WHERE kind = ?", (kind,)
            ).fetchone()
        return int(row["c"] or 0)

    # --- agent memory -----------------------------------------------------
    def save_agent_round(
        self,
        round_id: str,
        *,
        created_ts: str,
        trigger: str,
        status: str,
        summary: dict[str, Any],
        report: dict[str, Any],
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO agent_rounds (id, created_ts, trigger, status, summary, report)
                VALUES (?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    summary = excluded.summary,
                    report = excluded.report
                """,
                (
                    round_id,
                    created_ts,
                    trigger,
                    status,
                    json.dumps(summary, default=str),
                    json.dumps(report, default=str),
                ),
            )

    def _round_row(self, row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
        try:
            summary = json.loads(row["summary"] or "{}")
        except (TypeError, ValueError):
            summary = {}
        try:
            report = json.loads(row["report"] or "{}")
        except (TypeError, ValueError):
            report = {}
        return {
            "id": row["id"],
            "created_ts": row["created_ts"],
            "trigger": row["trigger"],
            "status": row["status"],
            "summary": summary if isinstance(summary, dict) else {},
            "report": report if isinstance(report, dict) else {},
        }

    def list_agent_rounds(self, limit: int = 20) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM agent_rounds ORDER BY created_ts DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._round_row(row) for row in rows]

    def get_agent_round(self, round_id: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM agent_rounds WHERE id = ?", (round_id,)
        ).fetchone()
        return self._round_row(row) if row else None

    def save_agent_proposal(self, proposal: dict[str, Any]) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO agent_proposals (
                    id, round_id, created_ts, name, rule, params, why, expected,
                    signature, status, result, decided_ts
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    status = excluded.status,
                    result = excluded.result,
                    decided_ts = excluded.decided_ts
                """,
                (
                    str(proposal["id"]),
                    str(proposal.get("round_id") or ""),
                    str(proposal.get("created_ts") or ""),
                    str(proposal.get("name") or ""),
                    str(proposal.get("rule") or ""),
                    json.dumps(proposal.get("params") or {}, default=str),
                    str(proposal.get("why") or ""),
                    json.dumps(proposal.get("expected") or {}, default=str),
                    str(proposal.get("signature") or ""),
                    str(proposal.get("status") or "proposed"),
                    json.dumps(proposal.get("result") or {}, default=str),
                    proposal.get("decided_ts"),
                ),
            )

    def update_agent_proposal(
        self,
        proposal_id: str,
        *,
        status: str,
        result: dict[str, Any],
        decided_ts: str | None,
    ) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE agent_proposals SET status = ?, result = ?, decided_ts = ? WHERE id = ?",
                (status, json.dumps(result, default=str), decided_ts, proposal_id),
            )

    def _proposal_row(self, row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
        def parsed(name: str) -> dict[str, Any]:
            try:
                value = json.loads(row[name] or "{}")
            except (TypeError, ValueError):
                value = {}
            return value if isinstance(value, dict) else {}

        return {
            "id": row["id"],
            "round_id": row["round_id"],
            "created_ts": row["created_ts"],
            "name": row["name"],
            "rule": row["rule"],
            "params": parsed("params"),
            "why": row["why"],
            "expected": parsed("expected"),
            "signature": row["signature"],
            "status": row["status"],
            "result": parsed("result"),
            "decided_ts": row["decided_ts"],
        }

    def list_agent_proposals(
        self, round_id: str | None = None, limit: int = 500
    ) -> list[dict[str, Any]]:
        if round_id is None:
            rows = self.conn.execute(
                "SELECT * FROM agent_proposals ORDER BY created_ts DESC, rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM agent_proposals WHERE round_id = ? "
                "ORDER BY created_ts ASC, rowid ASC LIMIT ?",
                (round_id, limit),
            ).fetchall()
        return [self._proposal_row(row) for row in rows]

    # --- strategy versions ------------------------------------------------
    def save_strategy_version(
        self,
        *,
        version: str,
        created_ts: str,
        status: str,
        source: str,
        proposal_id: str,
        strategy_id: str,
        params: dict[str, Any],
        note: str,
        metrics: dict[str, Any],
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO strategy_versions (
                    version, created_ts, status, source, proposal_id,
                    strategy_id, params, note, metrics
                ) VALUES (?,?,?,?,?,?,?,?,?)
                """,
                (
                    version,
                    created_ts,
                    status,
                    source,
                    proposal_id,
                    strategy_id,
                    json.dumps(params, default=str),
                    note,
                    json.dumps(metrics, default=str),
                ),
            )
        return int(cur.lastrowid or 0)

    def _version_row(self, row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
        def parsed(name: str) -> dict[str, Any]:
            try:
                value = json.loads(row[name] or "{}")
            except (TypeError, ValueError):
                value = {}
            return value if isinstance(value, dict) else {}

        return {
            "id": int(row["id"]),
            "version": row["version"],
            "created_ts": row["created_ts"],
            "status": row["status"],
            "source": row["source"],
            "proposal_id": row["proposal_id"],
            "strategy_id": row["strategy_id"],
            "params": parsed("params"),
            "note": row["note"],
            "metrics": parsed("metrics"),
        }

    def list_strategy_versions(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM strategy_versions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [self._version_row(row) for row in rows]

    def update_strategy_version_status(self, version_id: int, status: str) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE strategy_versions SET status = ? WHERE id = ?", (status, version_id)
            )

    def active_strategy_version(self) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM strategy_versions WHERE status = 'active' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return self._version_row(row) if row else None

    # --- maintenance ------------------------------------------------------
    def stats_counts(self) -> dict[str, int]:
        return {
            "trades": int(self.conn.execute("SELECT COUNT(*) c FROM trades").fetchone()["c"]),
            "equity": int(self.conn.execute("SELECT COUNT(*) c FROM equity").fetchone()["c"]),
            "events": int(self.conn.execute("SELECT COUNT(*) c FROM events").fetchone()["c"]),
            "backtests": int(self.conn.execute("SELECT COUNT(*) c FROM backtests").fetchone()["c"]),
        }

    def reset_stats(self, *, include_backtests: bool = False, mode: str | None = None) -> dict[str, int]:
        """Delete operational history. Backtests are preserved by default.

        `kv`'s operational status is also cleared: if it survives, the next
        boot restores a position that is no longer in the book or measures the
        drawdown against a spike from an account that no longer exists. `emergency` is
        preserves: it is a manual switch, not history."""
        before = self.stats_counts()
        with self.conn:
            if include_backtests:
                self.conn.execute("DELETE FROM trade_journal")
                self.conn.execute("DELETE FROM trade_features WHERE kind = 'closed'")
                self.conn.execute("DELETE FROM trades")
            elif mode is not None:
                self.conn.execute(
                    "DELETE FROM trade_journal WHERE trade_id IN (SELECT id FROM trades WHERE mode = ?)",
                    (mode,),
                )
                self.conn.execute(
                    "DELETE FROM trade_features WHERE kind = 'closed' AND trade_id IN "
                    "(SELECT id FROM trades WHERE mode = ?)",
                    (mode,),
                )
                self.conn.execute("DELETE FROM trades WHERE mode = ?", (mode,))
            else:
                self.conn.execute("DELETE FROM trade_journal")
                self.conn.execute("DELETE FROM trade_features WHERE kind = 'closed'")
                self.conn.execute("DELETE FROM trades")
            self.conn.execute("DELETE FROM equity")
            self.conn.execute("DELETE FROM events")
            self.conn.execute(
                "DELETE FROM kv WHERE key IN ('equity', 'peak_equity', 'day_stats', "
                "'session_id', 'last_exit_ts', 'position', 'heartbeat', "
                "'rejection_ledger')"
            )
            if include_backtests:
                self.conn.execute("DELETE FROM backtest_results")
                self.conn.execute("DELETE FROM backtest_runs")
                self.conn.execute("DELETE FROM backtests")
        after = self.stats_counts()
        return {key: before[key] - after[key] for key in before}

    def executemany(self, sql: str, rows: Iterable[tuple[Any, ...]]) -> None:
        with self.conn:
            self.conn.executemany(sql, rows)


def row_to_trade(row: dict[str, Any]) -> dict[str, Any]:
    """Map a stored row back to the TradeRecord shape."""
    return {
        "symbol": row["symbol"],
        "side": row["side"],
        "units": row["units"],
        "entry_price": row["entry_price"],
        "exit_price": row["exit_price"],
        "stop_price": row["stop_price"],
        "target_price": row["target_price"],
        "opened_ts": row["opened_ts"],
        "closed_ts": row["closed_ts"],
        "pnl_gross": row["pnl_gross"],
        "fees": row["fees"],
        "funding": row.get("funding", 0.0),
        "pnl_net": row["pnl_net"],
        "r_multiple": row["r_multiple"],
        "exit_reason": row["exit_reason"],
        "mode": row["mode"],
        "signal_key": row["signal_key"],
        "diagnostics": json.loads(row["diagnostics"] or "{}"),
    }
