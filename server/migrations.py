"""Versioned schema migrations.

Each migration is a list of statements applied once and recorded in
``schema_migrations``. Adding a version means appending to ``MIGRATIONS``;
never editing an already-applied entry.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

CURRENT_VERSION = 8

MIGRATIONS: dict[int, list[str]] = {
    1: [
        """
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            side TEXT NOT NULL,
            units INTEGER NOT NULL,
            entry_price REAL NOT NULL,
            exit_price REAL NOT NULL,
            stop_price REAL,
            target_price REAL,
            opened_ts TEXT NOT NULL,
            closed_ts TEXT NOT NULL,
            pnl_gross REAL NOT NULL DEFAULT 0,
            fees REAL NOT NULL DEFAULT 0,
            pnl_net REAL NOT NULL DEFAULT 0,
            r_multiple REAL NOT NULL DEFAULT 0,
            exit_reason TEXT NOT NULL DEFAULT '',
            mode TEXT NOT NULL DEFAULT 'paper',
            signal_key TEXT NOT NULL DEFAULT '',
            diagnostics TEXT NOT NULL DEFAULT '{}'
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_trades_closed ON trades(closed_ts)",
        "CREATE INDEX IF NOT EXISTS idx_trades_mode ON trades(mode)",
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            level TEXT NOT NULL,
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            meta TEXT NOT NULL DEFAULT '{}'
        )
        """,
        "CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts)",
        """
        CREATE TABLE IF NOT EXISTS equity (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TEXT NOT NULL,
            equity REAL NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS kv (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS backtests (
            run_id TEXT PRIMARY KEY,
            ts TEXT NOT NULL,
            payload TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE IF NOT EXISTS backtest_runs (
            run_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            strategy_id TEXT NOT NULL,
            created_ts TEXT NOT NULL,
            label TEXT
        )
        """,
        """CREATE TABLE IF NOT EXISTS backtest_results (
            run_id TEXT PRIMARY KEY,
            payload TEXT NOT NULL,
            FOREIGN KEY(run_id) REFERENCES backtest_runs(run_id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS backtest_ledger_outbox (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            TEXT error
        )""",
    ],
}


# v2: The same closed operation cannot enter twice. A reboot with
# backfill inserted an identical row and the day's P&L was counted twice; he
# Unique index is what guarantees the "once". Deduplication comes first:
# index cannot be created on a table with repeated, and deleted without leaving
# Tracking how many rows were touched would be another way of lying.
MIGRATIONS[2] = [
    """
    CREATE TABLE IF NOT EXISTS trade_archive AS SELECT * FROM trades WHERE 0
    """,
    """
    INSERT INTO trade_archive
    SELECT * FROM trades
     WHERE id NOT IN (
        SELECT MIN(id) FROM trades
         GROUP BY mode, symbol, side, opened_ts, closed_ts,
                  entry_price, exit_price, units
     )
    """,
    """
    DELETE FROM trades
     WHERE id NOT IN (
        SELECT MIN(id) FROM trades
         GROUP BY mode, symbol, side, opened_ts, closed_ts,
                  entry_price, exit_price, units
     )
    """,
    """CREATE UNIQUE INDEX IF NOT EXISTS idx_trades_unique
         ON trades(mode, symbol, side, opened_ts, closed_ts,
                   entry_price, exit_price, units)""",
]

# v3: a signal is executed only once, even if the position is closed twice
# (reboot with position restored, backfill out of order). The index for
# prices and hours I didn't see it because the second closing changes time and price; he
# signal_key yes is the same. The old closures carry it empty and are left outside
# of the partial index.
MIGRATIONS[3] = [
    """
    INSERT INTO trade_archive
    SELECT * FROM trades
     WHERE signal_key <> ''
       AND id NOT IN (
        SELECT MIN(id) FROM trades
         WHERE signal_key <> ''
         GROUP BY mode, signal_key
     )
    """,
    """
    DELETE FROM trades
     WHERE signal_key <> ''
       AND id NOT IN (
        SELECT MIN(id) FROM trades
         WHERE signal_key <> ''
         GROUP BY mode, signal_key
     )
    """,
    """CREATE UNIQUE INDEX IF NOT EXISTS idx_trades_signal
         ON trades(mode, signal_key)
      WHERE signal_key <> ''""",
]

# v4: the net P&L must be reconstructable from its components. He
# funding is saved per operation (positive = collected, negative = paid); the
# old rows remain at 0, which is the correct value for the history that does not
# registered it. A charge is not invented that the paper engine has not measured.
MIGRATIONS[4] = [
    "ALTER TABLE trades ADD COLUMN funding REAL NOT NULL DEFAULT 0",
]

# v5: The audited curve is one row per closed operation. Intraday brands
# they go to their own table: mixing them caused the audit to count hundreds of
# rows against 14 operations and will block the engine from starting.
MIGRATIONS[5] = [
    """
    CREATE TABLE IF NOT EXISTS equity_marks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL,
        equity REAL NOT NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_equity_marks_ts ON equity_marks(ts)",
]

# v6: one mark per minute. Deep backfill recalculates the same minutes
# after each restart and inserted them again, so the graph accumulated
# repeated points and retention expelled history for duplicates. The index
# unique converts the insert into a replacement; deduplication comes first because
# Index cannot be created on a table with repeated timestamps.
MIGRATIONS[6] = [
    """
    DELETE FROM equity_marks
     WHERE id NOT IN (SELECT MAX(id) FROM equity_marks GROUP BY ts)
    """,
    "DROP INDEX IF EXISTS idx_equity_marks_ts",
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_equity_marks_ts ON equity_marks(ts)",
]

# v7: operator journal for closed trades. A note and a short tag list per trade
# id live in their own table so clearing the history can clear them too and a
# trade row keeps its exact shape for every reader that already parses it.
MIGRATIONS[7] = [
    """
    CREATE TABLE IF NOT EXISTS trade_journal (
        trade_id INTEGER PRIMARY KEY,
        note TEXT NOT NULL DEFAULT '',
        tags TEXT NOT NULL DEFAULT '[]',
        updated_ts TEXT NOT NULL DEFAULT ''
    )
    """,
]

# v8: the enriched journal and the agent memory. One row per closed trade and
# per skipped signal keeps the market features the attribution engine groups;
# the agent keeps its rounds, its pre-registered proposals and the strategy
# versions it may roll back to. Nothing here touches the trades table.
MIGRATIONS[8] = [
    """
    CREATE TABLE IF NOT EXISTS trade_features (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kind TEXT NOT NULL,
        ref_key TEXT NOT NULL,
        trade_id INTEGER,
        signal_key TEXT NOT NULL DEFAULT '',
        symbol TEXT NOT NULL,
        side TEXT NOT NULL DEFAULT '',
        ts TEXT NOT NULL,
        reason TEXT NOT NULL DEFAULT '',
        features TEXT NOT NULL DEFAULT '{}',
        created_ts TEXT NOT NULL DEFAULT ''
    )
    """,
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_trade_features_ref ON trade_features(ref_key)",
    "CREATE INDEX IF NOT EXISTS idx_trade_features_kind ON trade_features(kind, ts)",
    """
    CREATE TABLE IF NOT EXISTS agent_rounds (
        id TEXT PRIMARY KEY,
        created_ts TEXT NOT NULL,
        trigger TEXT NOT NULL DEFAULT 'manual',
        status TEXT NOT NULL DEFAULT 'done',
        summary TEXT NOT NULL DEFAULT '{}',
        report TEXT NOT NULL DEFAULT '{}'
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS agent_proposals (
        id TEXT PRIMARY KEY,
        round_id TEXT NOT NULL,
        created_ts TEXT NOT NULL,
        name TEXT NOT NULL,
        rule TEXT NOT NULL DEFAULT '',
        params TEXT NOT NULL DEFAULT '{}',
        why TEXT NOT NULL DEFAULT '',
        expected TEXT NOT NULL DEFAULT '{}',
        signature TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL DEFAULT 'proposed',
        result TEXT NOT NULL DEFAULT '{}',
        decided_ts TEXT
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_agent_proposals_round ON agent_proposals(round_id)",
    "CREATE INDEX IF NOT EXISTS idx_agent_proposals_signature ON agent_proposals(signature)",
    """
    CREATE TABLE IF NOT EXISTS strategy_versions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        version TEXT NOT NULL,
        created_ts TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'active',
        source TEXT NOT NULL DEFAULT 'baseline',
        proposal_id TEXT NOT NULL DEFAULT '',
        strategy_id TEXT NOT NULL DEFAULT '',
        params TEXT NOT NULL DEFAULT '{}',
        note TEXT NOT NULL DEFAULT '',
        metrics TEXT NOT NULL DEFAULT '{}'
    )
    """,
]

DUPLICATE_QUERY = """
    SELECT COUNT(*) FROM trades
     WHERE id NOT IN (
        SELECT MIN(id) FROM trades
         GROUP BY mode, symbol, side, opened_ts, closed_ts,
                  entry_price, exit_price, units
     )
"""

DUPLICATE_SIGNAL_QUERY = """
    SELECT COUNT(*) FROM trades
     WHERE signal_key <> ''
       AND id NOT IN (
        SELECT MIN(id) FROM trades
         WHERE signal_key <> ''
         GROUP BY mode, signal_key
     )
"""

DUPLICATE_MARK_QUERY = """
    SELECT COUNT(*) FROM equity_marks
     WHERE id NOT IN (SELECT MAX(id) FROM equity_marks GROUP BY ts)
"""


def _ensure_version_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_ts TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    _ensure_version_table(conn)
    rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
    return {int(row[0]) for row in rows}


def apply_migrations(conn: sqlite3.Connection) -> int:
    """Apply every pending migration. Idempotent."""
    _ensure_version_table(conn)
    done = applied_versions(conn)
    for version in sorted(MIGRATIONS):
        if version in done:
            continue
        removed = 0
        if version == 2:
            removed = int(conn.execute(DUPLICATE_QUERY).fetchone()[0] or 0)
        elif version == 3:
            removed = int(conn.execute(DUPLICATE_SIGNAL_QUERY).fetchone()[0] or 0)
        elif version == 6:
            removed = int(conn.execute(DUPLICATE_MARK_QUERY).fetchone()[0] or 0)
        # SAVEPOINT and not BEGIN: works the same if the caller already had a
        # open transaction, and in this driver the DDL only enters the transaction
        # when one is opened explicitly.
        savepoint = f"migration_{version}"
        conn.execute(f"SAVEPOINT {savepoint}")
        try:
            for statement in MIGRATIONS[version]:
                conn.execute(statement)
            if removed:
                conn.execute(
                    "INSERT INTO events (ts, level, category, message, meta) VALUES (?,?,?,?,?)",
                    (
                        datetime.now(timezone.utc).isoformat(),
                        "warn",
                        "maintenance",
                        (
                            f"{removed}Duplicate equity flag(s) removed when creating unique index"
                            if version == 6
                            else f"{removed} duplicate operation(s) removed when creating unique index"
                        ),
                        "{}",
                    ),
                )
            conn.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)", (version,)
            )
        except sqlite3.Error:
            # Half a migration is worse than none: deduplication without your index
            # would leave the table clean and unprotected, and the subsequent commit would
            # would consolidate the same.
            conn.execute(f"ROLLBACK TO {savepoint}")
            conn.execute(f"RELEASE {savepoint}")
            raise
        conn.execute(f"RELEASE {savepoint}")
        conn.commit()
    return max(done | set(MIGRATIONS)) if MIGRATIONS else 0
