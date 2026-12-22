"""Round 0.2.62: proof for the resumable backfill and the unseen-year check.

These checks pin what 0.2.61 claimed and tighten the parts that could lie:

- every committed OKX dataset matches its manifest (SHA-256, bytes, rows,
  range) and the new ``--verify`` mode reports tampering;
- a crash in the middle of a page keeps the previous checkpoint, the resumed
  run starts at the saved cursor and never requests a completed page again;
- a checkpoint whose parts file was deleted or truncated restarts from the
  newest candle instead of silently writing an incomplete CSV;
- the default paper profile is 4h (not 15m) and the daily preset is a real,
  current-schema 1d profile with the 5 bps fee and no live money;
- the multi-year report keeps a chronological split and per-year fees, and the
  15m reference run on the unseen 2025 year stays in the report.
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


def _page_source(start: int, end: int):
    rows = {hour: _row(hour) for hour in range(start, end)}

    def page(cursor: int):
        older = sorted((h for h in rows if h * HOUR_MS < cursor), reverse=True)[:10]
        return [rows[h] for h in older]

    return page


def test_every_committed_okx_dataset_matches_its_manifest():
    manifests = sorted((ROOT / "data" / "okx").glob("*.manifest.json"))
    names = {path.name.replace(".manifest.json", "") for path in manifests}
    for symbol in ("BTC", "ETH", "SOL", "BNB", "XRP"):
        assert f"{symbol}_4h.csv" in names
        assert f"{symbol}_1d.csv" in names
    assert "BTC_15m.csv" in names

    for manifest_path in manifests:
        dataset = manifest_path.with_name(manifest_path.name.replace(".manifest.json", ""))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert okx.verify_dataset(dataset, manifest_path) == [], dataset.name
        assert manifest["sha256"] == okx.sha256_file(dataset)
        assert manifest["bytes"] == dataset.stat().st_size
        assert manifest["rows"] > 0
        assert manifest["schema"] == "ezur-bot.okx-history.v1"


def test_verify_cli_passes_real_data_and_rejects_a_tampered_copy(tmp_path: Path, capsys):
    real = ROOT / "data" / "okx" / "BNB_1d.csv"
    assert okx.main(["--verify", str(real)]) == 0
    assert "OK" in capsys.readouterr().out

    copy = tmp_path / "BNB_1d.csv"
    write = tmp_path / "BNB_1d.csv.manifest.json"
    copy.write_bytes(real.read_bytes())
    write.write_bytes(real.with_suffix(".csv.manifest.json").read_bytes())
    assert okx.verify_dataset(copy) == []
    with copy.open("a", encoding="utf-8", newline="") as handle:
        handle.write("2026-12-21T00:00:00+00:00,BNB,1,1,1,1,1\n")
    assert okx.main(["--verify", str(copy)]) == 1
    output = capsys.readouterr().out
    assert "FAIL" in output and "sha256 mismatch" in output


def test_crash_mid_fetch_resumes_from_the_checkpoint_without_refetching_done_pages(tmp_path: Path):
    start, end = 0, 100
    page = _page_source(start, end)
    first_calls: list[int] = []

    def crashing(cursor: int):
        first_calls.append(cursor)
        if len(first_calls) == 4:
            raise RuntimeError("connection reset mid-page")
        return page(cursor)

    state_path = tmp_path / "btc.state.json"
    parts_path = tmp_path / "btc.parts.jsonl"
    try:
        okx.backfill(
            crashing,
            start_ms=start * HOUR_MS,
            end_ms=end * HOUR_MS,
            state_path=state_path,
            parts_path=parts_path,
            limit=10,
            pause=0,
        )
    except RuntimeError as error:
        assert "mid-page" in str(error)
    else:  # pragma: no cover - the assertion is the test
        raise AssertionError("the crash did not stop the run")

    saved = json.loads(state_path.read_text(encoding="utf-8"))
    assert saved["done"] is False
    assert saved["pages"] == 3
    assert saved["rows"] == 30
    assert first_calls == [end * HOUR_MS, (end - 10) * HOUR_MS, (end - 20) * HOUR_MS, (end - 30) * HOUR_MS]

    resumed_calls: list[int] = []

    def resumed(cursor: int):
        resumed_calls.append(cursor)
        return page(cursor)

    state = okx.backfill(
        resumed,
        start_ms=start * HOUR_MS,
        end_ms=end * HOUR_MS,
        state_path=state_path,
        parts_path=parts_path,
        limit=10,
        pause=0,
    )
    assert resumed_calls[0] == saved["cursor"], "resume fetched from the start again"
    done_pages = set(first_calls[:3])
    assert done_pages.isdisjoint(resumed_calls), "a completed page was requested twice"
    assert len(resumed_calls) == len(set(resumed_calls))
    assert state["done"] is True and state["rows"] == 100

    lines = [line for line in parts_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    stamps = [json.loads(line)[0] for line in lines]
    assert len(stamps) == len(set(stamps)) == 100

    rows = sorted(okx._read_parts(parts_path).values())
    out_csv = tmp_path / "btc.csv"
    assert okx.write_csv(rows, out_csv, "BTC") == 100
    manifest_path = tmp_path / "btc.csv.manifest.json"
    manifest = okx.write_manifest(
        out_csv, manifest_path, inst_id="BTC-USDT", bar="15m",
        start_ms=start * HOUR_MS, end_ms=end * HOUR_MS,
    )
    assert manifest["rows"] == 100 and manifest["sha256"] == okx.sha256_file(out_csv)
    assert okx.verify_dataset(out_csv, manifest_path) == []
    with out_csv.open(encoding="utf-8", newline="") as handle:
        data = list(csv.DictReader(handle))
    assert [row["ts"] for row in data] == sorted(row["ts"] for row in data)


def test_lost_or_truncated_parts_file_restarts_from_the_newest_candle(tmp_path: Path):
    start, end = 0, 60
    page = _page_source(start, end)
    state_path = tmp_path / "eth.state.json"
    parts_path = tmp_path / "eth.parts.jsonl"
    calls = {"n": 0}

    def flaky(cursor: int):
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("stop after two pages")
        return page(cursor)

    try:
        okx.backfill(
            flaky, start_ms=start * HOUR_MS, end_ms=end * HOUR_MS,
            state_path=state_path, parts_path=parts_path, limit=10, pause=0,
        )
    except RuntimeError:
        pass
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert state["pages"] == 2 and state["rows"] == 20

    # The parts file disappears while the checkpoint remains: resuming from the
    # saved cursor would write a CSV without the 20 newest candles.
    parts_path.unlink()
    seen: list[int] = []

    def replay(cursor: int):
        seen.append(cursor)
        return page(cursor)

    done = okx.backfill(
        replay, start_ms=start * HOUR_MS, end_ms=end * HOUR_MS,
        state_path=state_path, parts_path=parts_path, limit=10, pause=0,
    )
    assert seen[0] == end * HOUR_MS
    assert done["done"] is True and done["rows"] == 60
    rows = sorted(okx._read_parts(parts_path).values())
    assert [row[0] for row in rows] == [hour * HOUR_MS for hour in range(start, end)]

    # Same story for a truncated parts file.
    parts_path.write_text(parts_path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    state_path.write_text(
        json.dumps({"cursor": 40 * HOUR_MS, "pages": 4, "rows": 60, "done": False}),
        encoding="utf-8",
    )
    seen.clear()
    done = okx.backfill(
        replay, start_ms=start * HOUR_MS, end_ms=end * HOUR_MS,
        state_path=state_path, parts_path=parts_path, limit=10, pause=0,
    )
    assert seen[0] == end * HOUR_MS
    assert done["done"] is True and done["rows"] == 60
    assert len(okx._read_parts(parts_path)) == 60


def test_default_profile_is_not_15m_and_the_daily_preset_is_a_real_1d_profile():
    live = load_settings(ROOT / "profiles/okx/config.json")
    assert live.strategy.id == "channel_trend"
    assert live.strategy.timeframe == "4h"
    assert live.strategy.timeframe != "15m"
    assert live.execution.fee_taker_bps == 5.0

    daily = load_settings(ROOT / "config/okx-daily.json")
    assert daily.strategy.id == "donchian"
    assert daily.strategy.timeframe == "1d"
    assert daily.strategy.params["channel"] == 40
    assert daily.strategy.params["stop_atr"] == 1.5
    assert daily.execution.fee_taker_bps == 5.0
    assert daily.execution.commission_per_unit_side == 0.0
    assert daily.risk.max_trades_per_day == 1
    assert daily.risk.max_hold_bars == 1000
    assert daily.risk.max_drawdown_pct == 20.0
    assert daily.risk.risk_per_trade_pct == 0.5
    assert daily.promotion.required is False
    assert daily.live.live_enabled is False
    assert daily.live.adapter_implemented is False

    daily_valid = load_settings(ROOT / "config/okx-daily-validation.json")
    assert daily_valid.strategy == daily.strategy
    assert daily_valid.execution == daily.execution


def test_research_report_keeps_a_real_split_unseen_years_and_fees():
    report = json.loads((ROOT / "docs" / "research" / "okx-round-report.json").read_text(encoding="utf-8"))
    assert report["schema"] == "ezur-bot.okx-round-report.v2"
    assert report["split_at"] == "2024-01-01"
    assert report["unseen_years"] == ["2024", "2025", "2026"]
    assert report["costs"] == {"commission_per_unit_side": 0.0, "fee_taker_bps": 5.0, "slippage_ticks": 1}
    runs = report["runs"]
    assert len(runs) == 10
    for run in runs:
        assert run["in_sample"]["trades"] > 0
        assert run["out_of_sample"]["trades"] > 0
        assert run["out_of_sample"]["first_ts"] >= "2024-01-01"
        assert set(run["out_of_sample_years"]) == {"2024", "2025", "2026"}
        for year in run["out_of_sample_years"].values():
            assert year["fees"] >= 0
            assert year["pnl_gross"] - year["fees"] == year["pnl_net"] or abs(
                (year["pnl_gross"] - year["fees"]) - year["pnl_net"]
            ) < 0.02
    btc_4h = next(r for r in runs if r["symbol"] == "BTC" and r["timeframe"] == "4h")
    assert btc_4h["out_of_sample"]["trades"] == 44
    assert round(btc_4h["out_of_sample"]["profit_factor"], 2) == 1.67
    assert all(year["pnl_net"] > 0 for year in btc_4h["years"].values())
    assert set(btc_4h["years"]) == {"2020", "2021", "2022", "2023", "2024", "2025", "2026"}

    check = report["timeframe_check"]
    slow = check["BTC_15m_2025"]
    fast = check["BTC_4h_2025"]
    assert slow["timeframe"] == "15m" and slow["strategy"] == "reference"
    assert slow["full"]["trades"] > fast["trades"] * 5
    assert slow["full"]["fees"] > 500
    assert fast["fees"] < slow["full"]["fees"] / 5
