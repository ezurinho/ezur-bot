"""A repeated panel request must not read the lake again.

The dashboard polls every minute and the range buttons ask for the same
series again. These tests use a counting reader with a deliberate delay, so
the saved work is measured, not assumed.
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import pandas as pd

from pares.api.data import DashboardData
from pares.config.loaders import load_config


class CountingReader:
    def __init__(self, delay_s: float = 0.0) -> None:
        self.calls: list[dict] = []
        self.delay_s = delay_s

    def read_bars(self, **kwargs):
        self.calls.append(kwargs)
        if self.delay_s:
            time.sleep(self.delay_s)
        return pd.DataFrame(
            {
                "open_ts": [1_700_000_000_000, 1_700_003_600_000],
                "close": [100.0, 101.0],
            }
        )

    def read_funding(self, **kwargs):
        return pd.DataFrame()


def _data(tmp_path: Path) -> DashboardData:
    cfg = load_config("config")
    (tmp_path / "data" / "lake").mkdir(parents=True)
    return DashboardData(replace(cfg, root=tmp_path))


def test_the_same_series_request_reads_the_lake_once(tmp_path: Path) -> None:
    data = _data(tmp_path)
    reader = CountingReader(delay_s=0.08)
    data.reader = reader

    started = time.perf_counter()
    first = data.series("BTC", "spot", 90)
    after_first = time.perf_counter()
    second = data.series("BTC", "spot", 90)
    after_second = time.perf_counter()

    assert first == second
    assert len(reader.calls) == 1
    # The cached path does no I/O. Its cost stays far below the first read.
    assert after_first - started >= 0.07
    assert after_second - after_first < (after_first - started) / 2


def test_a_different_range_reads_the_lake_again(tmp_path: Path) -> None:
    data = _data(tmp_path)
    reader = CountingReader()
    data.reader = reader

    data.series("BTC", "spot", 90)
    data.series("BTC", "spot", 30)

    assert len(reader.calls) == 2
    assert reader.calls[0]["start_ms"] < reader.calls[1]["start_ms"]


def test_the_basis_request_is_cached_with_its_symbol(tmp_path: Path) -> None:
    data = _data(tmp_path)
    reader = CountingReader()
    data.reader = reader

    first = data.basis("BTC", 90)
    second = data.basis("BTC", 90)
    data.basis("ETH", 90)

    assert first == second
    assert len(reader.calls) == 4
