from __future__ import annotations

import csv
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.config import Settings
from server.db import Store
from server.engine import TradingEngine
from server.main import create_app
from server.models import Bar, PortfolioState, SessionInfo
from server.strategy.base import MarketData, Signal
from pydantic import BaseModel

NOW = datetime(2026, 1, 15, 15, 0, tzinfo=timezone.utc)

# The tests create real seals, but they cannot depend on the clock: after the
# 2026-12-01 a new seal no longer authorizes holdout. The suite signs them before
# from that date and the cut test rewrites them on purpose.
_SEAL_TEST_TIME = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


class _SealTestDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return _SEAL_TEST_TIME if tz is not None else _SEAL_TEST_TIME.replace(tzinfo=None)


class EmptyParams(BaseModel):
    pass


def make_bar(**overrides) -> Bar:
    payload = dict(t=NOW, o=100.0, h=101.0, l=99.8, c=100.5, v=100.0)
    payload.update(overrides)
    return Bar(**payload)


@pytest.fixture(autouse=True)
def _restore_working_directory():
    """A test that enters the app root must not move the next test with it."""
    before = os.getcwd()
    yield
    os.chdir(before)


@pytest.fixture(autouse=True)
def _seal_test_clock(monkeypatch):
    """Set only the `seal_holdout` clock; the rest of the app uses the real one."""
    monkeypatch.setattr("server.confirmatory.datetime", _SealTestDatetime)


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def store(tmp_path: Path):
    database = Store(tmp_path / "terminal.db")
    yield database
    database.close()


@pytest.fixture
def engine(settings: Settings, store: Store) -> TradingEngine:
    return TradingEngine(settings, store, feed=None)


@pytest.fixture
def client(tmp_path: Path):
    # The tests decide when the engine starts: automatic starting has its
    # own file (test_auto_start.py) and here it would only mess up the initial state.
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def session_info() -> SessionInfo:
    return SessionInfo(
        id="2026-01-15:RTH",
        label="RTH",
        is_open=True,
        open_ts=NOW - timedelta(hours=5),
        close_ts=NOW + timedelta(hours=1),
        phase="open",
    )


@pytest.fixture
def md_fixture(settings: Settings, session_info: SessionInfo) -> MarketData:
    primary = settings.instruments.primary
    bars = [
        make_bar(t=NOW - timedelta(minutes=index), o=100 + index * 0.1,
                 c=100 + index * 0.1, h=100.5 + index * 0.1, l=99.5 + index * 0.1)
        for index in range(5, 0, -1)
    ]
    return MarketData(
        session=session_info,
        clock=NOW,
        primary=primary,
        bars={primary: bars},
        params=EmptyParams(),
    )


@pytest.fixture
def signal_long() -> Signal:
    return Signal(
        key="2026-01-15:long:1500",
        side="long",
        reason="test",
        ts=NOW,
        stop_price=99.5,
        target_price=102.25,
    )


@pytest.fixture
def portfolio() -> PortfolioState:
    return PortfolioState(equity=25000.0, last_price=100.0)


@pytest.fixture
def synthetic_csv(settings: Settings):
    """Factory of a synthetic session with which the backtest does operate."""

    def build(path: Path, day: str = "2026-01-15", bars: int = 390) -> Path:
        from datetime import date

        from server.market import synthetic
        from server.simulation import session_start_utc

        series = synthetic.generate_session(
            day,
            settings.instruments.primary,
            start=session_start_utc(settings, date.fromisoformat(day)),
            bars=bars,
        )
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
            for bar in series:
                writer.writerow(
                    [
                        bar.t.isoformat(),
                        settings.instruments.primary,
                        bar.o,
                        bar.h,
                        bar.l,
                        bar.c,
                        bar.v,
                    ]
                )
        return path

    return build


@pytest.fixture
def dataset_path(tmp_path: Path, settings: Settings) -> Path:
    """Two aligned series, deterministic, valid for the validator."""
    path = tmp_path / "bars.csv"
    symbols = settings.instruments.symbols
    start = datetime(2026, 1, 15, 14, 30, tzinfo=timezone.utc)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for index in range(60):
            stamp = (start + timedelta(minutes=index)).isoformat()
            for offset, symbol in enumerate(symbols):
                base = 100.0 + offset * 50 + index * 0.25
                writer.writerow([stamp, symbol, base, base + 0.5, base - 0.5, base + 0.25, 100])
    return path
