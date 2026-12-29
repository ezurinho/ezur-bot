"""Engine chargers fail with a message, not a pandas error.

A machine without a network jumps every month: the previous code gave it a list
empties pd.concat and throws ValueError('No objects to concatenate') without saying
What happened? The funding charger had the same hole."""

from __future__ import annotations

import urllib.request

import pandas as pd
import pytest

import funding_study
import load_data
import load_multi
import study_costs


def _bars(month: str, periods: int = 3) -> pd.DataFrame:
    start = pd.Timestamp(month + "-01T00:00:00Z")
    return pd.DataFrame({
        "ts": pd.date_range(start, periods=periods, freq="5min"),
        "open": 1.0,
        "high": 2.0,
        "low": 0.5,
        "close": 1.5,
        "volume": 10.0,
        "quote_volume": 10.0,
        "count": 5,
        "taker_buy_volume": 5.0,
    })


def test_the_funding_loader_names_the_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(funding_study, "CACHE", tmp_path)

    def offline(*args, **kwargs):
        raise OSError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", offline)
    with pytest.raises(RuntimeError, match="no funding data"):
        funding_study.load_funding()


def test_the_klines_loader_names_the_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(load_data, "CACHE", tmp_path)
    monkeypatch.setattr(load_data, "download", lambda month: None)
    with pytest.raises(SystemExit, match="no data"):
        load_data.main()


def test_the_pbo_needs_enough_observations():
    # With 4 rows and 10 blocks there are empty blocks: idxmax returns NaN and the
    # index raised KeyError: nan instead of saying the sample is missing.
    import numpy as np

    perf = pd.DataFrame(np.random.default_rng(0).random((4, 3)), columns=list("abc"))
    with pytest.raises(ValueError, match="at least 10 observations"):
        study_costs.cscv_pbo(perf)


def test_an_empty_month_does_not_poison_the_concat(monkeypatch, tmp_path):
    # Without the filter, pd.concat([empty, bars]) emits the FutureWarning that the
    # suite becomes error; The test passes only if the empty month is discarded.
    empty, bars = load_multi.months("2026-01", "2026-02")
    monkeypatch.setattr(load_multi, "CACHE", tmp_path)
    monkeypatch.setattr(
        load_multi,
        "fetch_klines",
        lambda symbol, month: pd.DataFrame() if month == empty else _bars(bars),
    )
    monkeypatch.setattr(load_multi, "fetch_funding", lambda symbol, month: pd.DataFrame())
    monkeypatch.setattr(load_multi, "fill_gaps", lambda df, symbol: (df, []))
    entry = load_multi.build_symbol("BTCUSDT", "2026-01", "2026-02")
    assert entry is not None
    assert entry["klines"]["bars"] == 3
    assert entry["funding_events"] == 0
