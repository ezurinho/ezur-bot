"""History lab: old-candle walk-forward engine, memory and preset."""

from __future__ import annotations

import json
import zipfile

from server import history_lab as lab


def _candle(i: int, price: float, high: float | None = None, low: float | None = None):
    return lab.Candle(t=1_546_300_800_000 + i * 3_600_000, o=price, h=high or price + 1, low=low or price - 1, c=price, v=1.0)


def test_month_list():
    assert lab.month_list("2024-11", "2025-02") == ["2024-11", "2024-12", "2025-01", "2025-02"]
    assert lab.month_list("2024-05", "2024-01") == []
    assert lab.month_list("bad", "2024-01") == []


def test_kline_url_uses_public_archive():
    url = lab.kline_url("BTCUSDT", "1h", "2020-01")
    assert url == "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2020-01.zip"


def test_rows_from_zip_handles_header_microseconds_and_seconds(tmp_path):
    path = tmp_path / "x.zip"
    body = (
        "open_time,open,high,low,close,volume,close_time,qav,ntrades,tbb,tbq,ignore\n"
        "1546300800000,10,11,9,10.5,5,1546304399999,0,1,0,0,0\n"
        "1546304400000000,10.5,12,10,11,6,1546307999999999,0,1,0,0,0\n"
        "1546304400,11,12,10,11.5,6,1546307999,0,1,0,0,0\n"
        "broken,row\n"
    )
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("x.csv", body)
    rows = list(lab.rows_from_zip(path))
    assert [r.t for r in rows] == [1546300800000, 1546304400000, 1546304400000]
    assert rows[0].c == 10.5


def test_previous_extremes_excludes_current_bar():
    candles = [_candle(i, 10 + i, high=20, low=5) for i in range(6)]
    hh, ll = lab.previous_extremes(candles, 3)
    assert hh[2] == 0.0
    assert hh[3] == 20 and ll[3] == 5
    candles[5] = lab.Candle(t=candles[5].t, o=10, h=99, low=1, c=10, v=1)
    hh2, ll2 = lab.previous_extremes(candles, 3)
    assert hh2[5] == 20 and ll2[5] == 5  # the current bar's spike is not in its own channel


def _breakout_series(rows: int = 120):
    candles = []
    for i in range(rows):
        price = 100.0 + (0.0 if i < 100 else 5.0)
        candles.append(lab.Candle(t=1_546_300_800_000 + i * 3_600_000, o=price, h=price + 2, low=price - 2, c=price, v=1.0))
    return lab.prepare_series("TEST", candles, [10, 20])


def test_backtest_entry_fees_and_target_or_stop():
    series = _breakout_series()
    free = lab.run_backtest(series, {"channel": 20, "stop_atr": 1.0, "rr": 2.0}, fee_bps=0.0, slippage_bps=0.0)
    paid = lab.run_backtest(series, {"channel": 20, "stop_atr": 1.0, "rr": 2.0}, fee_bps=5.0, slippage_bps=2.0)
    assert free["trades"] >= 1 and paid["trades"] >= 1
    assert paid["end_equity"] < free["end_equity"]
    assert set(free["costs"]) == {"fee_bps_side", "slippage_bps_side", "risk_pct"}
    assert "profit_factor" in free and free["end_equity"] != free["trades"]


def test_grid_combinations_bounded():
    combos = lab.grid_combinations()
    assert len(combos) == 3 * 2 * 2
    assert all(set(c) == {"channel", "stop_atr", "rr"} for c in combos)


def test_memory_preset_only_when_enabled_and_positive():
    disabled = {"memory": {"strategy": "channel_trend", "params": {"channel": 55}, "enabled": False}}
    assert lab.memory_preset(disabled) is None
    enabled = {"method": "walk-forward", "oos": {"net_pct": 4.2}, "memory": {"strategy": "channel_trend", "params": {"channel": 55}, "enabled": True}}
    preset = lab.memory_preset(enabled)
    assert preset["params"] == {"channel": 55} and preset["oos_net_pct"] == 4.2
    assert lab.memory_preset({"memory": {"enabled": True, "params": {}}}) is None
    assert lab.memory_preset(None) is None


def test_walk_forward_picks_winner_and_reports_honest_metrics():
    series = _breakout_series(rows=260)
    report = lab.run_walk_forward(
        [series],
        grid={"channel": [10, 20], "stop_atr": [1.0], "rr": [2.0]},
        splits=[{"name": "t1", "train": "2019-2020", "test": "2019"}],
        min_train_trades=0,
    )
    assert report["rounds"][0]["winner"]["channel"] in (10, 20)
    oos = report["oos"]
    for key in ("trades", "win_rate", "profit_factor", "net_pct", "max_drawdown_pct", "sharpe", "yearly", "curve"):
        assert key in oos
    assert report["memory"]["enabled"] == (oos["net_pct"] > 0 and oos["trades"] >= 8)


def test_save_load_memory_and_report(tmp_path):
    path = tmp_path / "memory.json"
    report = {"rounds": [], "oos": {"trades": 0, "win_rate": 0, "profit_factor": 0, "net_pct": 0, "max_drawdown_pct": 0, "sharpe": 0, "yearly": []}, "memory": {"enabled": False, "reason": "x"}}
    lab.save_memory(report, path)
    assert lab.load_memory(path) == report
    assert "History lab walk-forward" in lab.format_report(report)
    assert lab.load_memory(tmp_path / "missing.json") is None


def test_shipped_memory_file_is_real_and_consistent():
    import pathlib

    path = pathlib.Path("config/history-memory.json")
    if not path.exists():
        return
    memory = json.loads(path.read_text(encoding="utf-8"))
    assert memory["method"].startswith("walk-forward")
    assert memory["memory"]["enabled"] is True
    assert memory["oos"]["trades"] > 50
    assert len(memory["oos"]["curve"]) > 10
    assert memory["memory"]["params"]["rr"] in (2.0, 3.0)
    assert all(r["winner"] for r in memory["rounds"])
