"""Rebuilding equity: curve, state and backup."""
from __future__ import annotations

import json
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server import equity
from server.migrations import apply_migrations


def _db(tmp_path: Path) -> Path:
    path = tmp_path / "terminal.db"
    conn = sqlite3.connect(path)
    try:
        apply_migrations(conn)
        conn.executemany(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, signal_key, pnl_net) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            [
                ("BTC", "long", 1, 100.0, 99.0, "2026-11-23T01:00:00+00:00", "2026-11-23T01:03:00+00:00", "a", -133.09),
                ("BTC", "long", 1, 100.0, 101.0, "2026-11-23T03:00:00+00:00", "2026-11-23T01:57:00+00:00", "b", 105.18),
                ("BTC", "long", 1, 100.0, 99.0, "2026-11-23T04:00:00+00:00", "2026-11-23T02:27:00+00:00", "c", -146.32),
            ],
        )
        conn.executemany(
            "INSERT INTO equity (ts, equity) VALUES (?,?)",
            [
                ("2026-11-23T01:03:00+00:00", 24866.91),
                ("2026-11-23T02:27:00+00:00", 24720.59),
                ("2026-11-23T09:00:00+00:00", 24574.27),  # punto fantasma
            ],
        )
        conn.execute("INSERT INTO kv (key, value) VALUES ('equity', ?)", (json.dumps(24574.27),))
        conn.commit()
    finally:
        conn.close()
    return path


def test_la_curva_acumula_en_orden_de_cierre(tmp_path):
    planned = equity.plan(_db(tmp_path), 25000.0)

    assert [p["equity"] for p in planned["curve"]] == pytest.approx(
        [24866.91, 24972.09, 24825.77]
    )
    assert planned["last_equity"] == pytest.approx(24825.77)


def test_el_dia_se_recalcula_con_las_operaciones_reales(tmp_path):
    stats = equity.day_stats(
        [
            {"closed_ts": "2026-11-22T20:00:00+00:00", "pnl_net": -10.0},
            {"closed_ts": "2026-11-23T01:03:00+00:00", "pnl_net": -133.09},
            {"closed_ts": "2026-11-23T01:57:00+00:00", "pnl_net": 105.18},
            {"closed_ts": "2026-11-23T02:27:00+00:00", "pnl_net": -146.32},
        ]
    )

    assert stats == {
        "trades": 3,
        "wins": 1,
        "losses": 2,
        "pnl": pytest.approx(-174.23),
        "consecutive_losses": 1,
    }


def test_a_flat_close_is_not_a_loss_in_the_restored_streak():
    """A flat close neither breaks nor extends the streak, as in the engine.

    Counting it as a loss rebuilt a streak of 3 after a restart where the live
    engine had 2, and that streak can trigger the loss-streak brake alone.
    """
    stats = equity.day_stats(
        [
            {"closed_ts": "2026-11-22T18:00:00+00:00", "pnl_net": -10.0},
            {"closed_ts": "2026-11-22T19:00:00+00:00", "pnl_net": 0.0},
            {"closed_ts": "2026-11-22T20:00:00+00:00", "pnl_net": -5.0},
        ]
    )

    assert stats["trades"] == 3
    assert stats["wins"] == 0
    assert stats["losses"] == 2
    assert stats["consecutive_losses"] == 2


def test_the_day_is_utc_even_when_a_row_carries_an_offset():
    # 23:30 at -05:00 is 04:30 the next day in UTC, the day the engine uses.
    stats = equity.day_stats(
        [
            {"closed_ts": "2026-11-24T01:00:00+00:00", "pnl_net": 10.0},
            {"closed_ts": "2026-11-23T23:30:00-05:00", "pnl_net": -5.0},
        ]
    )

    assert stats["trades"] == 2
    assert stats["wins"] == 1
    assert stats["losses"] == 1


def test_float_residue_does_not_turn_a_flat_close_into_a_win():
    # 1.1 - 1.0 - 0.1 leaves 9.7e-18 in binary floating point, not zero.
    stats = equity.day_stats(
        [
            {
                "closed_ts": "2026-11-23T01:00:00+00:00",
                "pnl_gross": 1.1,
                "fees": 1.0,
                "funding": -0.1,
            }
        ]
    )

    assert stats["wins"] == 0
    assert stats["losses"] == 0
    assert stats["consecutive_losses"] == 0


def test_apply_deja_curva_y_estado_en_la_misma_cifra(tmp_path):
    db = _db(tmp_path)

    backup = equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")

    assert backup.is_file()
    after = equity.current(db)
    assert after["rows"] == 3
    assert after["last_equity"] == pytest.approx(24825.77)
    assert after["kv_equity"] == pytest.approx(24825.77)
    assert after["kv_day_stats"]["trades"] == 3


def test_the_repair_copy_keeps_committed_rows_still_in_the_wal(tmp_path):
    # An engine that stopped without a clean close leaves committed rows in
    # terminal.db-wal. A plain file copy passed integrity_check and lost them.
    db = _db(tmp_path)
    writer = sqlite3.connect(db)
    try:
        writer.execute("PRAGMA journal_mode=WAL")
        writer.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, signal_key, pnl_net) "
            "VALUES ('ETH','short',1,100.0,99.0,"
            "'2026-11-23T03:00:00+00:00','2026-11-23T03:10:00+00:00','d',1.0)"
        )
        writer.commit()
        naive = tmp_path / "naive.db"
        shutil.copy2(db, naive)
        with sqlite3.connect(naive) as copy:
            naive_rows = copy.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
        assert naive_rows == 3, "the file copy is missing the row that lives in the WAL"

        backup = equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")
        with sqlite3.connect(backup) as copy:
            kept = copy.execute("SELECT COUNT(*) FROM trades").fetchone()[0]
        assert kept == 4
    finally:
        writer.close()


def test_the_plan_averages_only_the_holds_that_close_after_they_open(tmp_path):
    planned = equity.plan(_db(tmp_path), 25_000.0)

    # One row holds three minutes; the other two open after they close, as a
    # hand-edited or clock-shifted row does, and are not a negative hold.
    assert planned["avg_hold_minutes"] == pytest.approx(3.0)


def test_apply_es_idempotente(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")
    first = equity.current(db)
    equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")
    second = equity.current(db)

    assert first == second


def test_strict_fails_when_the_stored_curve_does_not_match(tmp_path):
    """A cron check needs a nonzero exit, not a paragraph to read."""
    db = _db(tmp_path)

    assert equity.main(["--db", str(db), "--strict"]) == 2


def test_el_modo_seco_no_escribe(tmp_path):
    db = _db(tmp_path)
    before = equity.current(db)

    assert equity.main(["--db", str(db), "--capital", "25000"]) == 0

    assert equity.current(db) == before


def _latido(db: Path, cuando: datetime) -> None:
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('heartbeat', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(cuando.isoformat()),),
        )
        conn.commit()
    finally:
        conn.close()


def test_no_reescribe_con_el_motor_vivo(tmp_path, capsys):
    from datetime import datetime, timezone

    db = _db(tmp_path)
    _latido(db, datetime.now(timezone.utc))

    code = equity.main(["--db", str(db), "--apply"])

    assert code == 2
    assert "engine is alive" in capsys.readouterr().out


def test_force_reescribe_aunque_el_motor_este_vivo(tmp_path):
    from datetime import datetime, timezone

    db = _db(tmp_path)
    _latido(db, datetime.now(timezone.utc))

    code = equity.main(["--db", str(db), "--apply", "--force"])

    assert code == 0


def test_un_latido_viejo_no_bloquea(tmp_path):
    from datetime import datetime, timedelta, timezone

    db = _db(tmp_path)
    _latido(db, datetime.now(timezone.utc) - timedelta(hours=1))

    assert equity.engine_alive(db) is False


def test_el_reconstruir_arregla_tambien_el_pico(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(1.0),),
        )
        conn.commit()
    finally:
        conn.close()

    equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")

    assert equity.current(db)["kv_peak"] == pytest.approx(25000.0)


def test_el_pico_reconstruido_recoge_la_curva(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, signal_key, pnl_net) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "BTC",
                "long",
                1,
                100.0,
                103.0,
                "2026-11-23T09:00:00+00:00",
                "2026-11-23T09:30:00+00:00",
                "alta",
                300.0,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    equity.apply(db, 25000.0, backup_dir=tmp_path / "copias")

    # 25.000 - 133,09 + 105,18 - 146,32 + 300 = 25.125,77
    assert equity.current(db)["kv_peak"] == pytest.approx(25_125.77)

def test_reset_peak_pone_el_pico_en_la_equity_del_libro(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(30_000.0),),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.reset_peak(db, 25_000.0, backup_dir=tmp_path / "copias")

    assert result["before"] == pytest.approx(30_000.0)
    assert result["after"] == pytest.approx(24_825.77)
    assert Path(result["backup"]).is_file()
    assert equity.current(db)["kv_peak"] == pytest.approx(24_825.77)

    conn = sqlite3.connect(db)
    try:
        message = conn.execute(
            "SELECT message FROM events WHERE category = 'risk' ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    finally:
        conn.close()
    assert "peak reset" in message


def test_reset_peak_se_niega_con_el_motor_vivo(tmp_path, capsys):
    from datetime import datetime, timezone

    db = _db(tmp_path)
    _latido(db, datetime.now(timezone.utc))

    assert equity.main(["--db", str(db), "--reset-peak"]) == 2
    assert "engine is alive" in capsys.readouterr().out


def test_reset_peak_por_cli_deja_el_pico_y_la_copia(tmp_path, capsys):
    db = _db(tmp_path)

    assert equity.main(["--db", str(db), "--reset-peak", "--capital", "25000"]) == 0

    out = capsys.readouterr().out
    assert "peak reset" in out
    assert "copy:" in out
    assert equity.current(db)["kv_peak"] == pytest.approx(24_825.77)

def test_apply_no_baja_un_pico_mas_alto_que_la_curva(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(30_000.0),),
        )
        conn.commit()
    finally:
        conn.close()

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")

    assert equity.current(db)["kv_peak"] == pytest.approx(30_000.0)


def test_el_reporte_avisa_si_conserva_un_pico_mas_alto(tmp_path, capsys):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('peak_equity', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (json.dumps(30_000.0),),
        )
        conn.commit()
    finally:
        conn.close()

    assert equity.main(["--db", str(db)]) == 0

    out = capsys.readouterr().out
    assert "peak kept at 30000.0" in out
    assert "--reset-peak" in out

def test_load_trades_ordena_por_instante_no_por_texto(tmp_path):
    db = tmp_path / "desfases.db"
    conn = sqlite3.connect(db)
    try:
        apply_migrations(conn)
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, signal_key, pnl_net) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "BTC",
                "long",
                1,
                100.0,
                101.0,
                "2026-11-24T08:00:00-05:00",
                "2026-11-24T09:00:00-05:00",
                "tarde",
                100.0,
            ),
        )
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, signal_key, pnl_net) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "BTC",
                "long",
                1,
                100.0,
                100.5,
                "2026-11-24T12:00:00+00:00",
                "2026-11-24T13:00:00+00:00",
                "temprana",
                50.0,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    loaded = equity.load_trades(db)

    # 13:00Z occurs before 09:00-05:00 (14:00Z), although as text it comes later.
    assert [trade["pnl_net"] for trade in loaded] == [50.0, 100.0]


def _funded_db(tmp_path: Path, stored_net: float = 85.0) -> Path:
    db = tmp_path / "funded.db"
    conn = sqlite3.connect(db)
    try:
        apply_migrations(conn)
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, "
            " signal_key, pnl_gross, fees, funding, pnl_net) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                "BTC",
                "long",
                1,
                100.0,
                101.0,
                "2026-11-23T01:00:00+00:00",
                "2026-11-23T01:03:00+00:00",
                "funding",
                100.0,
                10.0,
                -5.0,
                stored_net,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return db


def test_la_equity_usa_gross_fees_y_funding(tmp_path):
    planned = equity.plan(_funded_db(tmp_path), 25_000.0)

    assert planned["gross"] == pytest.approx(100.0)
    assert planned["fees"] == pytest.approx(10.0)
    assert planned["funding"] == pytest.approx(-5.0)
    assert planned["net"] == pytest.approx(85.0)
    assert planned["last_equity"] == pytest.approx(25_085.0)


def test_apply_corrige_el_pnl_net_derivado(tmp_path):
    db = _funded_db(tmp_path, stored_net=999.0)

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")

    conn = sqlite3.connect(db)
    try:
        assert conn.execute("SELECT pnl_net FROM trades").fetchone()[0] == pytest.approx(85.0)
    finally:
        conn.close()
    assert equity.audit(db, 25_000.0)["ok"] is True
    assert equity.current(db)["last_equity"] == pytest.approx(25_085.0)


def test_audit_no_pasa_un_estado_vacio_con_un_libro_lleno(tmp_path):
    """No curve and no state is only fine when the book is empty too."""
    db = tmp_path / "sin_estado.db"
    conn = sqlite3.connect(db)
    try:
        apply_migrations(conn)
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, "
            " signal_key, pnl_net) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                "BTC",
                "long",
                1,
                100.0,
                101.0,
                "2026-11-23T01:00:00+00:00",
                "2026-11-23T01:03:00+00:00",
                "a",
                100.0,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert result["uninitialized"] is False
    assert "missing_state" in result["issues"]
    assert "missing_curve" in result["issues"]
    assert result["trades"] == 1
    assert result["expected_rows"] == 1


def test_el_plan_mide_la_peor_caida_desde_un_pico(tmp_path):
    planned = equity.plan(_db(tmp_path), 25_000.0)

    # 25.000 -> 24.825,77 is the deepest fall in this book.
    assert planned["drawdown"]["pct"] == pytest.approx(0.6969)
    assert planned["drawdown"]["money"] == pytest.approx(174.23)


def test_el_plan_cuenta_la_racha_perdedora_mas_larga(tmp_path):
    db = tmp_path / "streak.db"
    conn = sqlite3.connect(db)
    try:
        apply_migrations(conn)
        conn.executemany(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, "
            "signal_key, pnl_net) VALUES (?,?,?,?,?,?,?,?,?)",
            [
                ("BTC", "long", 1, 100.0, 101.0, "2026-11-23T00:00:00+00:00",
                 "2026-11-23T00:01:00+00:00", "a", 7.0),
                ("BTC", "long", 1, 100.0, 99.0, "2026-11-23T00:02:00+00:00",
                 "2026-11-23T00:03:00+00:00", "b", -1.0),
                ("BTC", "long", 1, 100.0, 100.0, "2026-11-23T00:04:00+00:00",
                 "2026-11-23T00:05:00+00:00", "c", 0.0),
                ("BTC", "long", 1, 100.0, 99.0, "2026-11-23T00:06:00+00:00",
                 "2026-11-23T00:07:00+00:00", "d", -2.0),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    # The flat close keeps the run alive, as in the live engine.
    assert equity.plan(db, 25_000.0)["max_loss_streak"] == 2


def test_la_peor_caida_cuenta_desde_un_pico_nuevo():
    points = [
        {"ts": "a", "equity": 25_500.0},
        {"ts": "b", "equity": 25_100.0},
        {"ts": "c", "equity": 25_800.0},
        {"ts": "d", "equity": 25_400.0},
    ]

    result = equity.drawdown(points, 25_000.0)

    assert result["money"] == pytest.approx(400.0)
    assert result["pct"] == pytest.approx(1.5686)


def test_audit_detecta_una_curva_con_filas_de_mas(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO equity (ts, equity) VALUES (?, ?)",
            ("2026-11-23T09:00:00+00:00", 24_825.77),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "curve_rows" in result["issues"]
    assert result["differences"]["curve_rows"] == 1


def test_audit_exige_que_la_curva_empiece_en_la_primera_operacion(tmp_path):
    db = _db(tmp_path)

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "curve_timestamp" in result["issues"]
    assert any(key.startswith("curve_ts_") for key in result["differences"])


def test_el_arranque_se_bloquea_si_la_curva_no_cuadra(tmp_path):
    from server.config import Settings
    from server.db import Store
    from server.engine import TradingEngine

    db = _db(tmp_path)
    store = Store(db)
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        with pytest.raises(RuntimeError, match="equity does not fit the book"):
            engine.start()
        assert engine.state.block_reason == "equity_mismatch"
        assert engine.state.status == "error"
    finally:
        store.close()


def test_audit_repairs_a_corrupt_kv_value_instead_of_crashing(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute("UPDATE kv SET value = ? WHERE key = 'equity'", ("{broken",))
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "bad_state" in result["issues"]
    assert result["stored_state"] is None


def test_audit_repairs_a_corrupt_curve_row_instead_of_crashing(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE equity SET equity = 'broken' WHERE id = (SELECT MAX(id) FROM equity)"
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "bad_curve" in result["issues"]
    assert result["stored_last"] is None
    assert equity.current(db)["last_equity"] is None

    # The repair tool can still rebuild the curve it was called to fix.
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_two_repairs_in_the_same_second_keep_both_copies(tmp_path):
    db = tmp_path / "terminal.db"
    db.write_bytes(b"x")
    folder = tmp_path / "copias"
    folder.mkdir()
    now = datetime(2026, 12, 13, 5, 0, tzinfo=timezone.utc)

    first = equity._backup_path(db, folder, now)
    first.write_bytes(b"x")
    second = equity._backup_path(db, folder, now)

    assert first.name == "terminal-20261213-050000.db"
    assert second.name == "terminal-20261213-050000-2.db"


def test_el_plan_mide_aciertos_y_factor_de_beneficio(tmp_path):
    planned = equity.plan(_db(tmp_path), 25_000.0)

    # -133.09, +105.18, -146.32 by the flat rule.
    assert planned["win_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert planned["profit_factor"] == pytest.approx(105.18 / (133.09 + 146.32), abs=1e-3)
    assert planned["avg_win"] == pytest.approx(105.18, abs=1e-6)
    assert planned["avg_loss"] == pytest.approx(-(133.09 + 146.32) / 2, abs=1e-6)


def test_el_plan_cuenta_los_pnl_net_que_no_cuadran(tmp_path):
    db = _funded_db(tmp_path, stored_net=999.0)

    assert equity.plan(db, 25_000.0)["pnl_net_mismatches"] == 1

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.plan(db, 25_000.0)["pnl_net_mismatches"] == 0


def test_el_arranque_pasa_despues_de_reconstruir(tmp_path):
    from server.config import Settings
    from server.db import Store
    from server.engine import TradingEngine

    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    store = Store(db)
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        engine.start()
        assert engine.state.status == "running"
        assert engine.state.block_reason is None
    finally:
        store.close()


def test_una_fila_corrupta_se_nombra_en_vez_de_reventar(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE trades SET closed_ts = 'not a date' WHERE signal_key = 'b'")
    conn.commit()
    conn.close()

    with pytest.raises(equity.BookError, match="closed_ts"):
        equity.plan(db, 25_000.0)

    assert equity.main(["--db", str(db)]) == 2


def test_un_componente_de_texto_se_nombra_con_su_operacion(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE trades SET pnl_gross = 'oops' WHERE signal_key = 'a'")
    conn.commit()
    conn.close()

    with pytest.raises(equity.BookError, match="pnl_gross"):
        equity.plan(db, 25_000.0)


def test_el_mejor_y_peor_dia_usan_la_fecha_utc():
    trades = [
        {"closed_ts": "2026-11-22T23:30:00-05:00", "pnl_net": 60.0},  # 11-23 04:30 UTC
        {"closed_ts": "2026-11-23T10:00:00+00:00", "pnl_net": -10.0},  # day 23: +50
        {"closed_ts": "2026-11-24T10:00:00+00:00", "pnl_net": -20.0},  # day 24
    ]

    result = equity.best_and_worst_day(trades)

    assert result["best_day"] == "2026-11-23"
    assert result["best_day_pnl"] == 50.0
    assert result["worst_day"] == "2026-11-24"
    assert result["worst_day_pnl"] == -20.0
    assert equity.best_and_worst_day([])["best_day"] is None


def test_un_archivo_que_no_es_una_base_se_nombra(tmp_path):
    db = tmp_path / "roto.db"
    db.write_bytes(b"not a database at all")

    with pytest.raises(equity.BookError, match="cannot be read"):
        equity.plan(db, 25_000.0)

    # The CLI names the damage instead of showing a traceback.
    assert equity.main(["--db", str(db)]) == 2


def test_un_timestamp_corrupto_en_la_curva_no_aborta_la_auditoria(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE equity SET ts = 'sin fecha' WHERE id = (SELECT MAX(id) FROM equity)"
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "bad_curve" in result["issues"]

    # The repair tool can still rebuild the curve it was called to fix.
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_la_auditoria_nombra_el_pnl_net_derivado_que_no_cuadra(tmp_path):
    # A derived copy can drift from its inputs while every other check passes.
    # The dry run counted the rows apply would fix but the audit called the
    # book clean, so --strict exited 0 on a book the repair still changes.
    db = _funded_db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute("UPDATE trades SET pnl_net = 1.0")
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)
    assert result["ok"] is False
    assert "pnl_net" in result["issues"]
    assert result["differences"]["pnl_net_mismatches"] == 1
    assert equity.main(["--db", str(db), "--strict"]) == 2

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_el_plan_mide_el_lapso_del_libro(tmp_path, capsys):
    db = _funded_db(tmp_path)
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "INSERT INTO trades "
            "(symbol, side, units, entry_price, exit_price, opened_ts, closed_ts, "
            " signal_key, pnl_gross, fees, funding, pnl_net) "
            "VALUES ('ETH','long',1,100.0,100.5,'2026-11-24T01:00:00+00:00',"
            "'2026-11-24T02:00:00+00:00','next',10.0,0.0,0.0,10.0)"
        )
        conn.commit()
    finally:
        conn.close()

    planned = equity.plan(db, 25_000.0)
    assert planned["active_days"] == 2
    assert planned["trades_per_day"] == 1.0
    assert equity.main(["--db", str(db)]) == 0
    assert "span: 2 closes over 2 UTC days · 1.00 per day" in capsys.readouterr().out


def test_el_plan_mide_las_dos_rachas(tmp_path):
    planned = equity.plan(_db(tmp_path), 25_000.0)

    assert planned["max_win_streak"] == 1
    assert planned["max_loss_streak"] == 1


def test_una_plana_no_corta_la_racha_de_ganancias():
    trades = [
        {"pnl_net": 4.0},
        {"pnl_net": 2.0},
        {"pnl_net": -1.0},
        {"pnl_net": 0.0},
        {"pnl_net": 3.0},
    ]

    assert equity.max_win_streak(trades) == 2


def test_el_plan_nombra_la_mejor_y_la_peor_operacion(tmp_path, capsys):
    db = _db(tmp_path)
    planned = equity.plan(db, 25_000.0)

    assert planned["best_trade"]["net"] == pytest.approx(105.18)
    assert planned["worst_trade"]["net"] == pytest.approx(-146.32)
    assert planned["best_trade"]["id"] is not None
    assert planned["best_trade"]["closed_ts"] == "2026-11-23T01:57:00+00:00"

    assert equity.main(["--db", str(db), "--capital", "25000"]) == 0
    out = capsys.readouterr().out
    assert "trade extremes:" in out
    assert "best +105.18" in out
    assert "worst -146.32" in out


def test_la_auditoria_nombra_un_ultimo_cierre_desfasado(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True

    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE kv SET value = ? WHERE key = 'last_exit_ts'",
            (json.dumps("2027-01-01T00:00:00+00:00"),),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    # A future anchor keeps the cooldown and the loss-streak pause alive after
    # their real end; the audit used to call this book clean.
    assert result["ok"] is False
    assert "last_exit" in result["issues"]
    assert equity.main(["--db", str(db), "--strict"]) == 2

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True
    assert equity.current(db)["kv_last_exit"] == "2026-11-23T02:27:00+00:00"


def test_la_auditoria_nombra_un_ultimo_cierre_ilegible(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE kv SET value = ? WHERE key = 'last_exit_ts'",
            (json.dumps("not a date"),),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "bad_last_exit" in result["issues"]
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_la_auditoria_nombra_un_day_stats_ilegible(tmp_path):
    db = _db(tmp_path)
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    conn = sqlite3.connect(db)
    try:
        conn.execute(
            "UPDATE kv SET value = ? WHERE key = 'day_stats'",
            ("{not json",),
        )
        conn.commit()
    finally:
        conn.close()

    result = equity.audit(db, 25_000.0)

    assert result["ok"] is False
    assert "bad_day_stats" in result["issues"]
    assert equity.main(["--db", str(db), "--strict"]) == 2
    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_el_plan_da_la_ganancia_media_por_operacion_decidida(tmp_path, capsys):
    db = _db(tmp_path)
    planned = equity.plan(db, 25_000.0)

    # (105.18 - 133.09 - 146.32) / 3 decided closes
    assert planned["expectancy"] == pytest.approx(-58.07666667, abs=1e-6)
    assert equity.main(["--db", str(db), "--capital", "25000"]) == 0
    assert "expectancy: -58.08" in capsys.readouterr().out


def test_a_blank_money_cell_is_named_instead_of_counted_as_zero(tmp_path):
    # SQLite keeps '' as TEXT in a REAL column. `float('' or 0.0)` made that a
    # free trade; the repair tool has to name the cell, not rewrite its net.
    path = _db(tmp_path)
    conn = sqlite3.connect(path)
    try:
        conn.execute("UPDATE trades SET fees='' WHERE id=1")
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(equity.BookError, match="trade 1: fees is missing"):
        equity.plan(path, 25_000.0)
    assert equity.main(["--db", str(path), "--capital", "25000"]) == 2


def test_the_plan_reports_the_median_decided_close(tmp_path):
    # -133.09, 105.18 and -146.32: the mean (-58.08) is dragged down by the
    # worst close, the median says the typical decision lost 133.09.
    planned = equity.plan(_db(tmp_path), 25_000.0)

    assert planned["median_net"] == pytest.approx(-133.09)


def test_apply_borra_el_ultimo_cierre_de_un_libro_vacio(tmp_path):
    db = tmp_path / "vacia.db"
    conn = sqlite3.connect(db)
    try:
        apply_migrations(conn)
        conn.execute(
            "INSERT INTO kv (key, value) VALUES ('last_exit_ts', ?)",
            (json.dumps("2026-12-01T00:00:00+00:00"),),
        )
        conn.commit()
    finally:
        conn.close()

    equity.apply(db, 25_000.0, backup_dir=tmp_path / "copias")

    # No book means no last exit; a value left behind anchors a cooldown to a
    # trade that no longer exists.
    assert equity.current(db)["kv_last_exit"] is None
    assert equity.audit(db, 25_000.0)["ok"] is True


def test_repair_rebuilds_a_mismatched_account_and_keeps_a_copy(tmp_path):
    db = _db(tmp_path)
    copies = tmp_path / "copias"

    result = equity.repair(db, 25_000.0, backup_dir=copies)

    assert result["repaired"] is True
    assert result["ok"] is True
    assert result["before"]["ok"] is False
    assert result["after"]["ok"] is True
    assert Path(result["backup"]).exists()
    assert equity.audit(db, 25_000.0)["ok"] is True
    assert result["after"]["expected_equity"] == pytest.approx(24_825.77)


def test_repair_leaves_a_clean_account_untouched(tmp_path):
    db = _db(tmp_path)
    copies = tmp_path / "copias"
    equity.apply(db, 25_000.0, backup_dir=copies)
    before = sorted(p.name for p in copies.iterdir())

    result = equity.repair(db, 25_000.0, backup_dir=copies)

    assert result["repaired"] is False
    assert result["ok"] is True
    assert result["backup"] is None
    assert sorted(p.name for p in copies.iterdir()) == before


def test_repair_reports_an_unreadable_book_without_writing(tmp_path):
    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE trades SET closed_ts = 'not a date' WHERE signal_key = 'b'")
    conn.commit()
    conn.close()
    copies = tmp_path / "copias"

    result = equity.repair(db, 25_000.0, backup_dir=copies)

    assert result["repaired"] is False
    assert result["ok"] is False
    assert "closed_ts" in result["error"]
    assert result["backup"] is None
    assert not copies.exists()


def test_the_start_error_is_plain_english(tmp_path):
    from server.config import Settings
    from server.db import Store
    from server.engine import TradingEngine

    db = _db(tmp_path)
    store = Store(db)
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        with pytest.raises(RuntimeError) as caught:
            engine.start()
    finally:
        store.close()
    message = str(caught.value)
    assert "equity does not fit the book" in message
    assert "Rebuild the account and start again." in message
    assert "ejecuta" not in message


def test_rebuild_equity_clears_the_block_and_starts(tmp_path):
    from server.config import Settings
    from server.db import Store
    from server.engine import TradingEngine

    db = _db(tmp_path)
    store = Store(db)
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        with pytest.raises(RuntimeError):
            engine.start()
        assert engine.state.block_reason == "equity_mismatch"

        result = engine.rebuild_equity()

        assert result["ok"] is True
        assert result["repaired"] is True
        assert engine.state.block_reason is None
        assert engine.state.status == "stopped"
        assert engine.equity_audit["ok"] is True
        assert engine.state.equity == pytest.approx(24_825.77)
        engine.start()
        assert engine.state.status == "running"
        assert equity.audit(db, 25_000.0)["ok"] is True
    finally:
        store.close()


def test_an_unreadable_book_blocks_the_start_instead_of_crashing(tmp_path):
    from server.config import Settings
    from server.db import Store
    from server.engine import TradingEngine

    db = _db(tmp_path)
    conn = sqlite3.connect(db)
    conn.execute("UPDATE trades SET closed_ts = 'not a date' WHERE signal_key = 'b'")
    conn.commit()
    conn.close()
    store = Store(db)
    try:
        engine = TradingEngine(Settings(), store, feed=None)
        assert engine.equity_audit["ok"] is False
        assert "unreadable_book" in engine.equity_audit["issues"]
        assert engine.state.block_reason == "equity_mismatch"
        with pytest.raises(RuntimeError, match="unreadable_book"):
            engine.start()
        result = engine.rebuild_equity()
        assert result["ok"] is False
        assert "closed_ts" in result["error"]
        assert engine.state.block_reason == "equity_mismatch"
        snap = engine.snapshot()
        assert snap["data"]["risk"]["block_reason"] == "equity_mismatch"
    finally:
        store.close()
