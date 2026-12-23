"""Bundled swap history: the datasets the annual backtest reads."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

import fetch_binance_funding as binance_funding  # noqa: E402
import fetch_okx_funding as okx_funding  # noqa: E402
import fetch_okx_history as okx_history  # noqa: E402

OKX = ROOT / "data" / "okx"
FUNDING = ROOT / "data" / "funding"


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_the_swap_4h_dataset_covers_more_than_two_years():
    path = OKX / "BTC-USDT-SWAP_4h.csv"
    assert path.is_file()
    assert okx_history.verify_dataset(path) == []
    rows = _rows(path)
    assert len(rows) >= 2 * 365 * 6
    assert rows[0]["ts"].startswith("2020-01-01")
    assert rows[-1]["ts"] >= "2026-12-01"
    assert {row["symbol"] for row in rows} == {"BTC"}


def test_the_swap_1h_and_1d_datasets_match_their_manifests():
    for name in ("BTC-USDT-SWAP_1h.csv", "BTC-USDT-SWAP_1d.csv"):
        path = OKX / name
        assert path.is_file(), name
        assert okx_history.verify_dataset(path) == [], name


def test_the_funding_series_cover_the_same_years():
    okx_path = FUNDING / "BTC-USDT-SWAP_funding.csv"
    assert okx_path.is_file()
    assert okx_funding.verify_dataset(okx_path) == []
    okx_rows = _rows(okx_path)
    assert okx_rows
    assert {row["instrument"] for row in okx_rows} == {"BTC-USDT-SWAP"}

    binance_path = FUNDING / "BTCUSDT_funding_binance.csv"
    assert binance_path.is_file()
    assert binance_funding.verify_dataset(binance_path) == []
    rows = _rows(binance_path)
    assert len(rows) > 7_000
    assert rows[0]["ts"].startswith("2020-01")
    assert rows[-1]["ts"] >= "2026-10"
    assert {row["instrument"] for row in rows} == {"BTCUSDT"}
