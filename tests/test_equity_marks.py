"""The audited curve does not have intraday marks; drift is detected."""

import sqlite3
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from server import equity
from server.config import Settings
from server.db import EQUITY_MARKS_RETENTION, Store
from server.engine import TradingEngine
from server.models import TradeRecord

STAMP = datetime(2026, 11, 26, 17, 30, tzinfo=timezone.utc)


def test_la_marca_intradia_va_a_su_tabla_y_no_a_la_curva(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        engine.execution.position = SimpleNamespace(symbol="BTC")
        engine.state.equity = 24_987.5
        engine.state.unrealized = -12.5

        engine._record_equity_point(STAMP)

        assert store.equity_curve() == []
        assert store.equity_marks() == [
            {"ts": STAMP.isoformat(), "equity": 24_975.0}
        ]
    finally:
        store.close()


def test_stats_api_separa_la_curva_auditada_de_las_marcas(client):
    engine = client.app.state.engine
    store = engine.store
    store.insert_trade(
        TradeRecord(
            symbol=engine.settings.instruments.primary,
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=110.0,
            opened_ts=STAMP - timedelta(minutes=30),
            closed_ts=STAMP,
            pnl_net=10.0,
            mode=engine.mode,
            signal_key="separacion",
        )
    )
    store.append_equity_mark(24_990.0, STAMP - timedelta(minutes=10))
    # This test writes the row straight to the store, not through a close.
    # In the app a close clears the cache; here the test must clear it.
    engine.invalidate_stats()

    payload = client.get("/api/stats").json()

    assert [point["equity"] for point in payload["equity"]] == [25_010.0]
    assert [point["equity"] for point in payload["equity_marks"]] == [24_990.0]
    assert payload["equity"][0]["ts"] != payload["equity_marks"][0]["ts"]


def test_append_equity_mark_reemplaza_el_mismo_minuto(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        store.append_equity_mark(24_990.0, STAMP)
        store.append_equity_mark(24_995.0, STAMP)

        assert store.equity_marks() == [
            {"ts": STAMP.isoformat(), "equity": 24_995.0}
        ]
    finally:
        store.close()


def test_la_migracion_6_deduplica_marcas_y_protege_el_minuto(tmp_path):
    from server.migrations import MIGRATIONS, apply_migrations

    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    try:
        conn.execute(
            """
            CREATE TABLE schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_ts TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        for version in range(1, 6):
            for statement in MIGRATIONS[version]:
                conn.execute(statement)
            conn.execute(
                "INSERT INTO schema_migrations (version) VALUES (?)", (version,)
            )
        conn.executemany(
            "INSERT INTO equity_marks (ts, equity) VALUES (?, ?)",
            [
                (STAMP.isoformat(), 1.0),
                (STAMP.isoformat(), 2.0),
                ((STAMP + timedelta(minutes=1)).isoformat(), 3.0),
            ],
        )
        conn.commit()

        apply_migrations(conn)

        rows = conn.execute(
            "SELECT ts, equity FROM equity_marks ORDER BY id"
        ).fetchall()
        assert rows == [
            (STAMP.isoformat(), 2.0),
            ((STAMP + timedelta(minutes=1)).isoformat(), 3.0),
        ]
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO equity_marks (ts, equity) VALUES (?, ?)",
                (STAMP.isoformat(), 4.0),
            )
    finally:
        conn.close()


def test_las_marcas_salen_ordenadas_por_hora(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        store.append_equity_mark(1.0, STAMP + timedelta(minutes=2))
        store.append_equity_mark(2.0, STAMP)
        store.append_equity_mark(3.0, STAMP + timedelta(minutes=1))
        marks = store.equity_marks()
        assert [point["equity"] for point in marks] == [2.0, 3.0, 1.0]
        assert [point["ts"] for point in marks] == sorted(point["ts"] for point in marks)
    finally:
        store.close()


def test_la_retencion_conserva_solo_las_ultimas_marcas(tmp_path):
    store = Store(tmp_path / "terminal.db")
    try:
        total = EQUITY_MARKS_RETENTION + 3
        for value in range(total):
            store.append_equity_mark(float(value), STAMP + timedelta(minutes=value))

        marks = store.equity_marks(limit=EQUITY_MARKS_RETENTION + 10)

        assert len(marks) == EQUITY_MARKS_RETENTION
        assert [point["equity"] for point in marks] == [
            float(value) for value in range(total - EQUITY_MARKS_RETENTION, total)
        ]
    finally:
        store.close()


def test_la_auditoria_ignora_marcas_y_sigue_viendo_deriva(tmp_path):
    db = tmp_path / "terminal.db"
    store = Store(db)
    try:
        store.append_equity_mark(24_900.0, STAMP)
        assert equity.audit(db, 25_000.0)["ok"] is True

        # An extra row in `equity` is not a mark: it is the deviated curve that
        # It blocked the boot, and the audit has to keep hunting it.
        store.append_equity(25_100.0, STAMP)
        result = equity.audit(db, 25_000.0)
        assert result["ok"] is False
        assert "curve_rows" in result["issues"]
    finally:
        store.close()
