"""Annual backtest report: one row per calendar year."""

from __future__ import annotations

import csv
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.annual import annual_report, format_annual
from server.config import Settings
from server.main import create_app
from server.market import synthetic
from server.models import TradeRecord
from server.simulation import session_start_utc


def _trade(closed: datetime, pnl: float, r: float = 1.0) -> TradeRecord:
    opened = closed.replace(hour=0, minute=0, second=0, microsecond=0)
    return TradeRecord(
        symbol="BTC",
        side="long",
        units=1,
        entry_price=100.0,
        exit_price=100.0 + pnl,
        opened_ts=opened,
        closed_ts=closed,
        pnl_gross=pnl,
        pnl_net=pnl,
        r_multiple=r,
        exit_reason="target" if pnl > 0 else "stop",
    )


def test_annual_report_splits_by_year_and_compounds_the_start_equity():
    trades = [
        _trade(datetime(2024, 3, 1, tzinfo=timezone.utc), 1000.0, 2.0),
        _trade(datetime(2024, 6, 1, tzinfo=timezone.utc), -500.0, -1.0),
        _trade(datetime(2025, 2, 1, tzinfo=timezone.utc), 1500.0, 3.0),
        _trade(datetime(2025, 8, 1, tzinfo=timezone.utc), -300.0, -1.0),
        _trade(datetime(2026, 1, 15, tzinfo=timezone.utc), -200.0, -1.0),
    ]

    report = annual_report(trades, 10_000.0)

    rows = {row["year"]: row for row in report["years"]}
    assert rows[2024]["trades"] == 2
    assert rows[2024]["pnl_net"] == pytest.approx(500.0)
    assert rows[2024]["return_pct"] == pytest.approx(5.0)
    assert rows[2024]["win_rate"] == pytest.approx(0.5)
    assert rows[2024]["profit_factor"] == pytest.approx(2.0)
    assert rows[2024]["max_drawdown"] == pytest.approx(500.0)
    assert rows[2024]["end_equity"] == pytest.approx(10_500.0)
    # 2025 starts with the 10,500 the previous year left.
    assert rows[2025]["start_equity"] == pytest.approx(10_500.0)
    assert rows[2025]["pnl_net"] == pytest.approx(1_200.0)
    assert rows[2025]["return_pct"] == pytest.approx(1_200.0 / 10_500.0 * 100.0, abs=0.01)
    assert rows[2026]["pnl_net"] == pytest.approx(-200.0)
    assert report["losing_years"] == [2026]
    assert report["best_year"] == 2025
    assert report["worst_year"] == 2026
    assert report["total"]["trades"] == 5
    assert report["total"]["pnl_net"] == pytest.approx(1_500.0)
    assert report["total"]["return_pct"] == pytest.approx(15.0)
    assert report["average"]["years"] == 3
    assert report["average"]["pnl_net"] == pytest.approx(500.0)
    assert report["average"]["cagr_pct"] == pytest.approx(
        ((11_500.0 / 10_000.0) ** (1 / 3) - 1) * 100.0, abs=0.01
    )


def test_format_annual_prints_each_year_and_the_average():
    report = annual_report(
        [
            _trade(datetime(2024, 3, 1, tzinfo=timezone.utc), 1000.0, 2.0),
            _trade(datetime(2025, 3, 1, tzinfo=timezone.utc), -200.0, -1.0),
        ],
        10_000.0,
    )
    text = format_annual(report)
    assert "2024" in text and "2025" in text
    assert "average per year" in text
    assert "losing years: 2025" in text


def _dataset(path: Path, settings: Settings, symbols: list[str], bars: int = 120) -> Path:
    day = date(2026, 11, 20)
    series = {
        symbol: synthetic.generate_session(
            day.isoformat(), symbol, start=session_start_utc(settings, day), bars=bars
        )
        for symbol in symbols
    }
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for index in range(bars):
            for symbol in symbols:
                bar = series[symbol][index]
                writer.writerow([bar.t.isoformat(), symbol, bar.o, bar.h, bar.l, bar.c, bar.v])
    return path


def _app(tmp_path: Path, settings: Settings):
    config_path = tmp_path / "config.json"
    config_path.write_text(settings.model_dump_json(), encoding="utf-8")
    return create_app(
        config_path=config_path,
        db_path=tmp_path / "annual.db",
        experiment_ledger=tmp_path / "experiments.jsonl",
    )


def test_annual_endpoint_runs_and_caches_the_report(tmp_path):
    settings = Settings()
    settings.strategy.id = "reference"
    settings.instruments.items = [
        type(settings.instruments.items[0])(symbol="PRIMARY", role="primary"),
        type(settings.instruments.items[0])(symbol="CTX_A", role="context"),
    ]
    dataset = _dataset(tmp_path / "annual.csv", settings, ["PRIMARY", "CTX_A"])
    app = _app(tmp_path, settings)
    with TestClient(app) as client:
        empty = client.get("/api/backtest/annual").json()
        assert empty["available"] is False

        response = client.post("/api/backtest/annual", json={"dataset_path": str(dataset)})
        assert response.status_code == 200
        data = response.json()
        assert data["available"] is True
        assert data["dataset"]["name"] == "annual.csv"
        assert data["window"]["end"] == "2026-12-01"
        assert data["initial_capital"] == 25_000.0
        assert data["total"]["trades"] == data["metrics"]["trades"]
        assert data["years"]
        assert sum(row["trades"] for row in data["years"]) == data["total"]["trades"]
        assert (tmp_path / "annual-backtest.json").is_file()

        cached = client.get("/api/backtest/annual").json()
        assert cached["available"] is True
        assert cached["generated_at"] == data["generated_at"]


def test_annual_endpoint_reports_a_missing_dataset(tmp_path):
    settings = Settings()
    app = _app(tmp_path, settings)
    with TestClient(app) as client:
        response = client.post(
            "/api/backtest/annual", json={"dataset_path": str(tmp_path / "nope.csv")}
        )
        assert response.status_code == 404
        assert "dataset not found" in response.json()["detail"]
