"""Round 0.2.61: resumable OKX backfill and the 4h paper default.

The backfill tool pages through OKX public candles, checkpoints after every
page and writes the same CSV the backtester reads. These tests run offline
with fake page fetchers: pagination, resume after a network drop, junk
handling and the CSV format. The last checks pin the shipped default: a fresh
paper profile now runs the 4h channel-trend preset with the real taker fee,
no promotion gate and no live money.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from server.config import load_settings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fetch_okx_history as okx  # noqa: E402

HOUR_MS = 3_600_000


def _row(hour: int, price: float = 100.0) -> tuple[int, float, float, float, float, float]:
    return (hour * HOUR_MS, price, price + 1.0, price - 1.0, price + 0.5, 10.0)


def test_parse_candles_rejects_an_okx_error_and_drops_junk():
    payload = {
        "code": "0",
        "data": [
            ["1700000000000", "1", "2", "0.5", "1.5", "10", "0", "0", "1"],
            ["bad", "1", "2", "3", "4", "5"],
            ["1700000400000", "0", "2", "0.5", "1.5", "10"],
            ["1700000800000", "1", "2", "0.5", "1.5", "10", "0", "0", "0"],
            ["1700001200000", "1", "2", "0.5", "NaN", "10"],
        ],
    }
    rows = okx.parse_candles(payload)
    assert [row[0] for row in rows] == [1700000000000, 1700000800000]
    assert rows[0] == (1700000000000, 1.0, 2.0, 0.5, 1.5, 10.0)
    for broken in (
        {"code": "51001", "msg": "instrument does not exist", "data": []},
        {"data": []},
        [],
    ):
        try:
            okx.parse_candles(broken)
        except ValueError:
            pass
        else:  # pragma: no cover - the assertion is the test
            raise AssertionError(f"junk payload accepted: {broken!r}")


def test_pagination_walks_back_to_start_and_writes_the_backtest_csv(tmp_path: Path):
    start, end = 40, 100  # hours
    seen: list[int] = []

    def fetch(cursor: int) -> list[tuple[int, float, float, float, float, float]]:
        seen.append(cursor)
        newest = cursor - HOUR_MS
        return [_row(h) for h in range(newest // HOUR_MS, newest // HOUR_MS - 10, -1)]

    state = okx.backfill(
        fetch,
        start_ms=start * HOUR_MS,
        end_ms=end * HOUR_MS,
        state_path=tmp_path / "btc.state.json",
        parts_path=tmp_path / "btc.parts.jsonl",
        limit=10,
        pause=0,
    )
    assert seen[0] == end * HOUR_MS
    assert state["done"] is True
    rows = list(okx._read_parts(tmp_path / "btc.parts.jsonl").values())
    assert all(start * HOUR_MS <= row[0] < end * HOUR_MS for row in rows)
    assert len(rows) == len({row[0] for row in rows})

    out = tmp_path / "btc.csv"
    count = okx.write_csv(rows, out, "BTC")
    with out.open(encoding="utf-8", newline="") as handle:
        data = list(csv.DictReader(handle))
    assert count == len(data) == (end - start)
    assert list(data[0].keys()) == okx.HEADER
    assert data[0]["symbol"] == "BTC"
    assert data[0]["ts"].startswith("1970-01-02T16:00:00")
    stamps = [row["ts"] for row in data]
    assert stamps == sorted(stamps) and len(set(stamps)) == len(stamps)


def test_resume_after_a_network_drop_continues_from_the_saved_cursor(tmp_path: Path):
    start, end = 40, 100
    rows_by_hour = {hour: _row(hour) for hour in range(start, end)}

    def page_for(cursor: int) -> list[tuple[int, float, float, float, float, float]]:
        older = sorted((h for h in rows_by_hour if h * HOUR_MS < cursor), reverse=True)[:10]
        return [rows_by_hour[h] for h in older]

    calls = {"n": 0}

    def flaky(cursor: int):
        calls["n"] += 1
        if calls["n"] > 2:
            raise RuntimeError("network drop")
        return page_for(cursor)

    state_path = tmp_path / "eth.state.json"
    parts_path = tmp_path / "eth.parts.jsonl"
    try:
        okx.backfill(
            flaky,
            start_ms=start * HOUR_MS,
            end_ms=end * HOUR_MS,
            state_path=state_path,
            parts_path=parts_path,
            limit=10,
            pause=0,
        )
    except RuntimeError as error:
        assert "network drop" in str(error)
    else:  # pragma: no cover - the assertion is the test
        raise AssertionError("the fake drop did not stop the run")
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["done"] is False
    assert start * HOUR_MS < saved["cursor"] < end * HOUR_MS
    assert saved["pages"] == 2

    resumed: list[int] = []

    def good(cursor: int):
        resumed.append(cursor)
        return page_for(cursor)

    state = okx.backfill(
        good,
        start_ms=start * HOUR_MS,
        end_ms=end * HOUR_MS,
        state_path=state_path,
        parts_path=parts_path,
        limit=10,
        pause=0,
    )
    assert resumed[0] == saved["cursor"], "the resume fetched from the start again"
    assert state["done"] is True
    rows = sorted(okx._read_parts(parts_path).values())
    assert [row[0] for row in rows] == [hour * HOUR_MS for hour in range(start, end)]

    # A finished checkpoint is a no-op: no new page is requested.
    okx.backfill(
        lambda _cursor: (_ for _ in ()).throw(AssertionError("finished run fetched again")),
        start_ms=start * HOUR_MS,
        end_ms=end * HOUR_MS,
        state_path=state_path,
        parts_path=parts_path,
        limit=10,
        pause=0,
    )


def test_fresh_paper_profile_defaults_to_the_4h_channel_trend_preset():
    live = load_settings(ROOT / "profiles/okx/config.json")
    shipped = load_settings(ROOT / "config/okx-4h-trend.json")

    assert live.strategy.id == "channel_trend"
    assert live.strategy.timeframe == "4h"
    assert live.strategy == shipped.strategy
    assert live.strategy.params["channel"] == 30
    assert live.strategy.params["adx_min"] == 25.0
    assert live.risk.max_hold_bars == 1000
    assert live.risk.max_drawdown_pct == 20.0
    assert live.risk.max_trades_per_day == 6
    assert live.risk.risk_per_trade_pct == 0.5
    # Real taker fee (5 bps per side), not a per-unit commission that blocked every trade.
    assert live.execution.fee_taker_bps == 5.0
    assert live.execution.commission_per_unit_side == 0.0
    # The 15m promotion gate would cut the risk of a 4h profile to 25% for no reason.
    assert live.promotion.required is False
    # Paper only: nothing in the default profile can reach real money.
    assert live.live.live_enabled is False
    assert live.live.adapter_implemented is False
    assert live.live.broker == "none"


def test_validation_config_tracks_the_new_default_but_keeps_its_brakes_off():
    live = load_settings(ROOT / "profiles/okx/config.json")
    valid = load_settings(ROOT / "config/okx-validation.json")
    assert valid.strategy == live.strategy
    assert valid.execution == live.execution
    changed = {
        key
        for key, value in live.risk.model_dump().items()
        if valid.risk.model_dump().get(key) != value
    }
    assert changed == {"max_drawdown_pct", "soft_brakes"}
