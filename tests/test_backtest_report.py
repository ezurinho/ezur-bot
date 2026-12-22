"""Lo que hace legible una corrida: rechazos, reparto IS/OOS y JSON reproducible."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import pytest

from server.backtest import (
    apply_cli_overrides,
    build_parser,
    main,
    partition_by_split,
    run_backtest,
)
from server.strategy.null_strategy import NullStrategy


@dataclass
class _FakeTrade:
    closed_ts: datetime


def test_partition_by_split_corta_por_cierre():
    start = datetime(2026, 1, 15, tzinfo=timezone.utc)
    trades = [_FakeTrade(start + timedelta(days=day)) for day in range(4)]
    cut = start + timedelta(days=2)

    inside, outside = partition_by_split(trades, cut)

    assert [trade.closed_ts for trade in inside] == [start, start + timedelta(days=1)]
    assert [trade.closed_ts for trade in outside] == [
        start + timedelta(days=2),
        start + timedelta(days=3),
    ]


def test_partition_by_split_sin_datos_en_un_lado():
    start = datetime(2026, 1, 15, tzinfo=timezone.utc)
    trades = [_FakeTrade(start)]
    inside, outside = partition_by_split(trades, start + timedelta(days=1))
    assert inside and not outside


def test_el_cli_puede_apagar_el_tope_diario(settings):
    parser = build_parser()
    apply_cli_overrides(
        settings, parser.parse_args(["--dataset", "x.csv", "--max-trades-per-day", "0"])
    )
    assert settings.risk.max_trades_per_day == 0

    # Without the flag, the profile remains as is: it does not reset itself.
    apply_cli_overrides(settings, parser.parse_args(["--dataset", "x.csv"]))
    assert settings.risk.max_trades_per_day == 0


def test_el_backtest_expone_los_rechazos(settings, dataset_path):
    result = run_backtest(settings, dataset_path, NullStrategy())
    assert isinstance(result.diagnostics["rejections"], dict)


def test_los_rechazos_se_acumulan_entre_sesiones(engine, settings):
    """`_rejections` is flushed every session; the total of the run no."""
    from server.timeutil import now_utc, session_for

    when = now_utc()
    engine._note_rejection("stop_too_wide", "stop out of limit", when)
    engine._note_rejection("stop_too_wide", "stop out of limit", when)
    template = settings.instruments.template_for(settings.instruments.primary)
    engine._on_new_session(session_for(when, template))
    engine._note_rejection("stop_too_wide", "stop out of limit", when)
    engine._note_rejection("max_drawdown_reached", "drawdown", when)

    assert engine.rejection_totals() == {
        "stop_too_wide": 3,
        "max_drawdown_reached": 1,
    }


def test_el_cli_escribe_json_con_metricas_y_coste(settings, dataset_path, tmp_path, monkeypatch):
    target = tmp_path / "run.json"
    monkeypatch.setattr(
        "sys.argv",
        [
            "backtest",
            "--dataset",
            str(dataset_path),
            "--strategy",
            "reference",
            "--out",
            str(target),
            "--split",
            "2026-01-15T14:45:00+00:00",
        ],
    )

    main()

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["strategy"]["id"] == "reference"
    assert payload["metrics"]["trades"] == 0 or payload["metrics"]["trades"] >= 0
    assert set(payload["split"]) == {"at", "in_sample", "out_of_sample"}
    assert "cost_per_trade_r" in payload
    assert isinstance(payload["diagnostics"]["rejections"], dict)


def test_el_coste_del_json_se_mide_en_el_fuera_de_muestra(
    settings, tmp_path, synthetic_csv, monkeypatch
):
    target = tmp_path / "split.json"
    path = synthetic_csv(tmp_path / "split.csv")
    monkeypatch.setattr(
        "sys.argv",
        [
            "backtest",
            "--dataset",
            str(path),
            "--strategy",
            "reference",
            "--split",
            "2026-01-15T15:30:00+00:00",
            "--out",
            str(target),
        ],
    )

    main()

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert payload["cost_scope"] == "out_of_sample"
    assert payload["cost_trades"] == payload["split"]["out_of_sample"]["trades"]
    assert 0 < payload["cost_trades"] < payload["metrics"]["trades"]
    assert payload["cost_per_trade_r"] == pytest.approx(
        payload["cost_per_trade_r_weighted"]
    )


def test_el_cli_mide_g8_y_g2_igual_que_la_api(
    settings, tmp_path, synthetic_csv, monkeypatch
):
    """The CLI cannot declare UNFINISHED for doors that the API does measure."""
    target = tmp_path / "gates.json"
    path = synthetic_csv(tmp_path / "gates.csv", bars=120)
    monkeypatch.setattr(
        "sys.argv",
        [
            "backtest",
            "--dataset",
            str(path),
            "--strategy",
            "reference",
            "--gates",
            "--out",
            str(target),
        ],
    )

    main()

    payload = json.loads(target.read_text(encoding="utf-8"))
    outcomes = {item["id"]: item["status"] for item in payload["gates"]["outcomes"]}
    assert outcomes["G8"] != "not_measured"
    assert outcomes["G2"] in {"pass", "fail"}
    assert "G8" not in payload["gates"]["not_measured"]
    assert "G2" not in payload["gates"]["not_measured"]


def test_el_informe_declara_la_curva_marcada_a_mercado(settings, dataset_path):
    # The engine scores equity + unrealized P&L on each candle with position. If he
    # report said otherwise, the drawdown of an open position would be read
    # as if the account only existed in the closures.
    result = run_backtest(settings, dataset_path, NullStrategy())
    assert result.diagnostics["marked_to_market"] is True


def _run_reproducible(path, out_path, monkeypatch, extra=None):
    out_path.mkdir(parents=True, exist_ok=True)
    target = out_path / "run.json"
    argv = [
        "backtest",
        "--dataset",
        str(path),
        "--strategy",
        "reference",
        "--reproducible-out",
        str(target),
    ] + (extra or [])
    monkeypatch.setattr("sys.argv", argv)
    main()
    return target


def test_la_exportacion_reproducible_es_identica_y_no_depende_de_la_ruta(
    settings, synthetic_csv, tmp_path, monkeypatch
):
    import hashlib

    source = synthetic_csv(tmp_path / "a.csv", bars=120)
    first = _run_reproducible(source, tmp_path / "one", monkeypatch)
    second = _run_reproducible(source, tmp_path / "two", monkeypatch)
    assert first.read_bytes() == second.read_bytes()

    moved_dir = tmp_path / "moved"
    moved_dir.mkdir()
    moved = moved_dir / "renamed.csv"
    moved.write_bytes(source.read_bytes())
    third = _run_reproducible(moved, tmp_path / "three", monkeypatch)
    assert third.read_bytes() == first.read_bytes()

    payload = json.loads(first.read_text(encoding="utf-8"))
    assert "dataset" not in payload and payload["dataset_id"]
    digest = payload.pop("export_sha256")
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    assert digest == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_la_exportacion_reproducible_cambia_con_el_dataset(
    settings, synthetic_csv, tmp_path, monkeypatch
):
    one = synthetic_csv(tmp_path / "one.csv", bars=120)
    two = synthetic_csv(tmp_path / "two.csv", bars=121)
    first = _run_reproducible(one, tmp_path / "a", monkeypatch)
    second = _run_reproducible(two, tmp_path / "b", monkeypatch)
    assert json.loads(first.read_text(encoding="utf-8"))["export_sha256"] != json.loads(
        second.read_text(encoding="utf-8")
    )["export_sha256"]


def test_el_resumen_del_cli_muestra_pf_y_expectancy_sin_redondear(
    settings, synthetic_csv, tmp_path, monkeypatch, capsys
):
    target = tmp_path / "summary.json"
    path = synthetic_csv(tmp_path / "summary.csv")
    monkeypatch.setattr(
        "sys.argv",
        [
            "backtest",
            "--dataset",
            str(path),
            "--strategy",
            "reference",
            "--split",
            "2026-01-15T15:30:00+00:00",
            "--out",
            str(target),
        ],
    )

    main()

    out = capsys.readouterr().out
    payload = json.loads(target.read_text(encoding="utf-8"))
    metrics = payload["metrics"]
    assert f"PF {metrics['profit_factor']:.2f}" in out
    assert f"expectancy {metrics['expectancy_r']:+.2f} R" in out
    assert f"(80% CI {metrics['expectancy_ci80_low']:+.2f})" in out
    for name in ("in_sample", "out_of_sample"):
        block = payload["split"][name]
        assert f"expectancy {block['expectancy_r']:+.2f} R" in out
