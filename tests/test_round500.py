"""Round 0.5.0: hour-of-day entry filter, 30-day momentum feature, agent memory."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.api import AgentRunRequest
from server.config import load_settings
from server.models import Bar, EngineState, SessionInfo
from server.snapshot import SnapshotBuilder


@pytest.fixture
def profile():
    root = Path(__file__).resolve().parents[1]
    return load_settings(root / "profiles" / "okx" / "config.json")


def _bucket(key: str, trades: int, expectancy: float, net: float) -> dict:
    return {
        "key": key,
        "label": key,
        "trades": trades,
        "win_rate": 0.2,
        "expectancy_r": expectancy,
        "profit_factor": 0.4,
        "net": net,
    }


def _bars(start: datetime, count: int, step_hours: int = 4, base: float = 100.0, drift: float = 0.5) -> list[Bar]:
    out: list[Bar] = []
    price = base
    for index in range(count):
        t = start + timedelta(hours=step_hours * index)
        o = price
        c = price + drift
        out.append(Bar(t=t, o=o, h=max(o, c) + 0.4, l=min(o, c) - 0.4, c=c, v=1000.0 + index * 5))
        price = c
    return out


def test_indicator_snapshot_reads_the_30_day_momentum() -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    bars = _bars(start, 200)
    when = bars[-1].t
    snap = jf.indicator_snapshot(bars, when, {"channel": 30, "filter": 200})
    back = 180
    expected = (bars[-1].c / bars[-1 - back].c - 1.0) * 100.0
    assert snap["momentum_30d_pct"] == pytest.approx(expected, abs=0.01)
    assert snap["momentum_pct"] is None
    short = jf.indicator_snapshot(bars[:50], bars[49].t, {"channel": 30, "filter": 200})
    assert short["momentum_30d_pct"] is None


def test_attribution_groups_the_30_day_momentum() -> None:
    trades = []
    features = {}
    for index in range(9):
        trades.append(
            {
                "id": index + 1,
                "symbol": "BTC",
                "side": "long",
                "pnl_net": 100.0 if index < 3 else -40.0,
                "r_multiple": 2.0 if index < 3 else -1.0,
                "exit_reason": "trailing" if index < 3 else "stop",
                "opened_ts": "2026-03-10T00:00:00+00:00",
                "closed_ts": "2026-03-12T00:00:00+00:00",
            }
        )
        momentum = -12.0 if index < 3 else 0.0 if index < 6 else 12.0
        features[index + 1] = {
            "symbol": "BTC",
            "side": "long",
            "exit_reason": "trailing" if index < 3 else "stop",
            "weekday": 1,
            "hour": 4,
            "month": 3,
            "regime": "above_normal",
            "btc_trend": "above",
            "btc_vol_bucket": "normal",
            "atr_pct": 2.0,
            "adx": 35.0,
            "rsi": 55.0,
            "funding_bps": 0.5,
            "correlation": 0.9,
            "breakout_atr": 0.5,
            "tide_distance_pct": 2.0,
            "hold_hours": 48.0,
            "channel_side": "above",
            "volume_ratio": 1.2,
            "body_position": 0.8,
            "momentum_30d_pct": momentum,
            "mfe_r": 3.0,
            "mae_r": 0.3,
            "giveback_r": 1.0,
            "capture": 0.7,
            "tags": [],
            "note": "",
        }
    out = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    buckets = {bucket["key"]: bucket for bucket in out["groups"]["momentum_bucket"]["buckets"]}
    assert buckets["down"]["trades"] == 3
    assert buckets["flat"]["trades"] == 3
    assert buckets["up"]["trades"] == 3
    assert buckets["down"]["expectancy_r"] == pytest.approx(2.0)
    assert buckets["flat"]["expectancy_r"] == pytest.approx(-1.0)


def test_agent_proposes_hour_and_momentum_from_the_attribution() -> None:
    att = {
        "trades": 100,
        "overall": {"trades": 100, "capture_pct": 50.0, "left_on_table_r": 0.0},
        "groups": {
            "hour": {
                "buckets": [
                    _bucket("12-18 UTC", 30, -0.4, -900.0),
                    _bucket("00-06 UTC", 70, 0.2, 1200.0),
                ]
            },
            "momentum_bucket": {
                "buckets": [
                    _bucket("down", 40, -0.35, -800.0),
                    _bucket("up", 60, 0.3, 1500.0),
                ]
            },
        },
    }
    candidates = agent.propose(att, [], max_proposals=3, baseline_params=gate.BASE_PARAMS)
    names = [item["name"] for item in candidates]
    assert names == ["Skip 12-18 UTC entries", "30-day momentum filter 10%"]
    assert candidates[0]["params"] == {"excluded_entry_hours": [12, 13, 14, 15, 16, 17]}
    assert candidates[0]["family"] == "hour_exclude"
    assert candidates[1]["params"] == {"momentum_days": 30, "momentum_min": 10.0}
    assert candidates[1]["family"] == "momentum_min"
    assert "12-18 UTC" in candidates[0]["why"]
    assert "30-day drop" in candidates[1]["why"]

    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "excluded_entry_hours": [12]}) == "hour_exclude"
    assert agent.family_of({**base, "momentum_days": 30, "momentum_min": 10.0}) == "momentum_min"

    memory = [{"status": "failed", "signature": candidates[0]["signature"], "family": "hour_exclude"}]
    after = agent.propose(att, memory, max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert "Skip 12-18 UTC entries" not in [item["name"] for item in after]


def test_agent_payload_memory_blocked_and_closest(store, profile) -> None:
    agent.ensure_baseline_version(store, profile)
    for index in range(2):
        store.save_agent_proposal(
            {
                "id": f"p{index}",
                "round_id": "r1",
                "created_ts": "2026-12-25T00:00:00+00:00",
                "name": f"Skip Tuesday entries {index}",
                "rule": "rule",
                "params": {},
                "why": "why",
                "expected": {},
                "signature": f"sig{index}",
                "status": "failed",
                "result": {"family": "weekday_exclude", "why": "7-year CAGR 40.00% not above 53.79%", "score": 12.5},
                "decided_ts": "2026-12-25T00:01:00+00:00",
            }
        )
    store.save_agent_proposal(
        {
            "id": "p2",
            "round_id": "r1",
            "created_ts": "2026-12-25T00:00:00+00:00",
            "name": "Trailing stop 3 ATR",
            "rule": "rule",
            "params": {},
            "why": "why",
            "expected": {},
            "signature": "sig2",
            "status": "failed",
            "result": {"family": "trail_atr_k", "why": "7-year CAGR 28.68% not above 53.79%", "score": 30.0},
            "decided_ts": "2026-12-25T00:01:00+00:00",
        }
    )
    payload = agent.agent_payload(store, mode="paper")
    memory = payload["memory"]
    assert memory["total"] == 3
    assert memory["blocked_families"] == ["weekday_exclude"]
    assert memory["closest"]["name"] == "Trailing stop 3 ATR"
    assert memory["closest"]["why"] == "7-year CAGR 28.68% not above 53.79%"
    assert memory["closest"]["family"] == "trail_atr_k"


def test_agent_default_is_three_proposals() -> None:
    assert agent.DEFAULT_PROPOSALS == 3
    assert agent.MAX_PROPOSALS == 3
    assert AgentRunRequest().max_proposals == 3
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        AgentRunRequest(max_proposals=4)


def test_snapshot_strategy_block_carries_excluded_entry_hours(settings) -> None:
    state = EngineState(
        status="stopped",
        mode="paper",
        session=SessionInfo(id="2026-01-15:RTH", label="RTH", is_open=True),
        provider="simulated",
        quality="ok",
        equity=25000.0,
    )
    default = SnapshotBuilder(settings).build(state, None)["data"]["strategy"]
    assert default["excluded_entry_hours"] == []

    settings.strategy.id = "channel_trend"
    settings.strategy.params = {"excluded_entry_hours": [12, 16]}
    snapshot = SnapshotBuilder(settings).build(state, None)["data"]["strategy"]
    assert snapshot["excluded_entry_hours"] == [12, 16]


def test_round_0_5_0_report_is_honest() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path = root / "docs" / "research" / "round-0.5.0-report.json"
    prereg = root / "docs" / "research" / "round-0.5.0-preregistration.md"
    note = root / "docs" / "research" / "round-0.5.0.md"
    strategy = root / "docs" / "research" / "round-0.5.0-strategy.md"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.5.0-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 922
    assert baseline["summary"]["pnl_net"] == pytest.approx(483584.25, abs=0.01)
    assert baseline["summary"]["profit_factor"] == pytest.approx(2.225, abs=0.001)
    assert baseline["cagr7"] == pytest.approx(53.79, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert baseline["summary"]["losing_years"] == []
    assert baseline["fresh"]["trades"] == 475
    assert baseline["fresh"]["pnl_net"] == pytest.approx(73235.50, abs=0.01)
    assert baseline["fresh"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["fresh"]["marked_max_drawdown_peak_pct"] == pytest.approx(26.21, abs=0.01)
    assert baseline["fresh"]["losing_years"] == []
    assert report["robustness"]["cagr7"] == pytest.approx(48.52, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(373596.56, abs=0.01)

    assert len(report["hour"]) == 12
    assert len(report["strategy"]) == 16
    assert len(report["combo"]) == 6
    for group in ("hour", "strategy", "combo"):
        assert all(item["passes"] is False for item in report[group].values())
    assert report["hour"]["skip_12"]["cagr7"] == pytest.approx(52.98, abs=0.01)
    assert report["hour"]["skip_12"]["removed"] == 705
    assert report["strategy"]["filter_250"]["cagr7"] == pytest.approx(48.99, abs=0.01)
    assert report["combo"]["skip_12_channel_26"]["cagr7"] == pytest.approx(49.70, abs=0.01)
    assert "12 hour-of-day entry filters" in report["tested_line"]
    assert "16 strategy variants" in report["tested_line"]
    assert "6 pre-registered combinations" in report["tested_line"]

    assert report["engine"]["2026_only"]["match"]["accepted"] is True
    assert report["engine"]["2024_2026"]["match"]["accepted"] is True
    assert report["monte_carlo"]["runs"] == 2000
    assert report["monte_carlo"]["seed"] == 1
    assert report["walk_forward"]["positive_folds"] == 5
    assert report["walk_forward"]["oos_pf"] == pytest.approx(2.199, abs=0.001)
    assert report["multiple_testing"]["dsr"] == pytest.approx(1.0, abs=0.001)
    assert report["multiple_testing"]["trials"] == 64

    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["reason"] == "no variant passed the pre-registered bars; the strategy stays as in round 0.3.9"

    note_text = note.read_text(encoding="utf-8")
    assert "No idea passed every bar" in note_text
    assert "ship = false" in note_text
    strategy_text = strategy.read_text(encoding="utf-8")
    assert "Ship: no." in strategy_text
    assert "no variant passed the pre-registered bars" in strategy_text

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert "excluded_entry_hours" not in profile.strategy.params
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.strategy.params["stop_atr"] == 3.0
    assert profile.risk.risk_per_trade_pct == 1.0
