"""Round 0.4.0: the enriched journal, the attribution engine and the native research agent."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.config import load_settings
from server.models import Bar, TradeRecord


def _bars(
    start: datetime,
    count: int,
    *,
    step_hours: int = 4,
    base: float = 100.0,
    drift: float = 0.4,
) -> list[Bar]:
    out: list[Bar] = []
    price = base
    for index in range(count):
        t = start + timedelta(hours=step_hours * index)
        o = price
        c = price + drift
        out.append(Bar(t=t, o=o, h=max(o, c) + 0.4, l=min(o, c) - 0.4, c=c, v=1000.0 + index * 5))
        price = c
    return out


def _trade(**overrides):
    opened = datetime(2026, 3, 10, 0, 0, tzinfo=timezone.utc)
    closed = opened + timedelta(days=5)
    base = {
        "symbol": "BTC",
        "side": "long",
        "entry_price": 100.0,
        "exit_price": 118.0,
        "stop_price": 95.0,
        "target_price": None,
        "r_multiple": 3.6,
        "pnl_net": 360.0,
        "pnl_gross": 365.0,
        "exit_reason": "trailing",
        "opened_ts": opened,
        "closed_ts": closed,
        "mode": "paper",
        "signal_key": "k1",
    }
    base.update(overrides)
    return base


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


def _attribution() -> dict:
    return {
        "trades": 200,
        "overall": {"trades": 200, "capture_pct": 20.0, "left_on_table_r": 1.2},
        "groups": {
            "weekday": {"buckets": [_bucket("Saturday", 20, -0.3, -500.0)]},
            "rsi_bucket": {
                "buckets": [
                    _bucket("low", 80, 0.2, 900.0),
                    _bucket("mid", 40, -0.4, -600.0),
                    _bucket("high", 80, 0.5, 1500.0),
                ]
            },
            "adx_bucket": {"buckets": [_bucket("strong", 150, 0.3, 2000.0), _bucket("mid", 50, 0.2, 500.0)]},
        },
    }


@pytest.fixture
def profile():
    root = Path(__file__).resolve().parents[1]
    return load_settings(root / "profiles" / "okx" / "config.json")


# --------------------------------------------------------------------------- #
# the enriched journal
# --------------------------------------------------------------------------- #


def test_btc_regime_reads_the_trend_and_the_volatility() -> None:
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    up = _bars(start, 260, drift=0.4)
    when = up[-1].t
    regime = jf.btc_regime(up, when)
    assert regime["btc_trend"] == "above"
    assert regime["btc_vol_bucket"] == "low"
    assert regime["regime"] == "above_low"
    assert regime["btc_distance_pct"] > 0
    down = _bars(start, 260, base=200.0, drift=-0.4)
    below = jf.btc_regime(down, down[-1].t)
    assert below["btc_trend"] == "below"
    assert below["regime"].startswith("below_")
    assert jf.btc_regime([], when)["regime"] == "unknown"
    assert jf.btc_regime(up[:50], up[49].t)["regime"] == "unknown"


def test_indicator_snapshot_reads_the_entry_bar() -> None:
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    bars = _bars(start, 260, drift=0.4)
    last = bars[-1]
    bars[-1] = Bar(t=last.t, o=last.o, h=last.c + 3.0, l=last.l, c=last.c + 2.0, v=last.v * 2)
    snap = jf.indicator_snapshot(bars, bars[-1].t, gate.BASE_PARAMS)
    assert snap["atr_pct"] > 0
    assert snap["adx"] > 0
    assert snap["rsi"] > 50
    assert snap["channel_side"] == "above"
    assert snap["breakout_atr"] > 0
    assert snap["volume_ratio"] > 0
    assert 0.0 <= snap["body_position"] <= 1.0
    assert snap["tide_distance_pct"] > 0
    empty = jf.indicator_snapshot(bars, start - timedelta(days=1), gate.BASE_PARAMS)
    assert empty["atr_pct"] is None
    assert empty["channel_side"] == "unknown"


def test_trade_excursions_measure_mfe_mae_and_giveback() -> None:
    start = datetime(2026, 3, 10, 0, 0, tzinfo=timezone.utc)
    bars: list[Bar] = []
    for index in range(12):
        t = start + timedelta(hours=4 * index)
        close = 100.0 + index * 2.0 if index <= 10 else 112.0
        bars.append(Bar(t=t, o=close - 0.5, h=close + 1.0, l=close - 1.0, c=close, v=1000.0))
    bars[5] = Bar(t=bars[5].t, o=100.0, h=120.0, l=99.0, c=110.0, v=1000.0)
    trade = _trade(
        opened_ts=start,
        closed_ts=start + timedelta(hours=44),
        exit_price=112.0,
        r_multiple=2.4,
        pnl_gross=1200.0,
        pnl_net=1200.0,
    )
    out = jf.trade_excursions(trade, bars)
    assert out["mfe_r"] == pytest.approx(4.2, abs=0.01)
    assert out["mae_r"] == pytest.approx(0.2, abs=0.01)
    assert out["giveback_r"] == pytest.approx(1.8, abs=0.01)
    assert out["capture"] == pytest.approx(0.571, abs=0.01)
    assert out["hold_bars"] == 12
    assert out["mfe_covered"] is True
    assert jf.trade_excursions(_trade(), None)["mfe_r"] is None


def test_closed_and_skipped_features_save_the_row() -> None:
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    bars = _bars(start, 260, drift=0.4)
    when = bars[-1].t
    trade = _trade(opened_ts=when, closed_ts=when + timedelta(days=2), exit_price=118.0)
    closed = jf.closed_features(
        trade,
        bars=bars,
        btc_bars=bars,
        funding_bps=1.5,
        correlation=0.8,
        params=gate.BASE_PARAMS,
        tags=["plan"],
        note="clean break",
    )
    assert closed["schema"] == jf.FEATURE_SCHEMA
    assert closed["kind"] == "closed"
    assert closed["symbol"] == "BTC"
    assert closed["side"] == "long"
    assert closed["weekday"] == when.weekday()
    assert closed["month"] == when.month
    assert closed["hour"] == when.hour
    assert closed["funding_bps"] == 1.5
    assert closed["correlation"] == 0.8
    assert closed["regime"].startswith("above_")
    assert closed["atr_pct"] > 0
    assert closed["adx"] > 0
    assert closed["rsi"] > 50
    assert closed["tags"] == ["plan"]
    assert closed["note"] == "clean break"
    assert closed["mfe_r"] is not None

    skipped = jf.skipped_features(
        {"symbol": "ETH", "side": "short", "entry": 100.0, "ts": when, "reason": "edge_below_cost", "key": "sig-1"},
        bars=bars,
        btc_bars=bars,
        funding_bps=2.0,
        correlation=0.5,
        params=gate.BASE_PARAMS,
    )
    assert skipped["kind"] == "skipped"
    assert skipped["reason"] == "edge_below_cost"
    assert skipped["symbol"] == "ETH"
    assert skipped["side"] == "short"
    assert skipped["weekday"] == when.weekday()
    assert skipped["regime"].startswith("above_")
    assert skipped["signal_key"] == "sig-1"


def test_filter_code_names_the_strategy_refusal() -> None:
    assert jf.filter_code("ADX 18 below 25") == "strategy_filter_adx"
    assert jf.filter_code("RSI 80 above 70") == "strategy_filter_rsi"
    assert jf.filter_code("volume 0.4x below 1.0x") == "strategy_filter_volume"
    assert jf.filter_code("breakout 2.1 ATR above 1.5") == "strategy_filter_breakout"
    assert jf.filter_code("ATR 5.0% above 4.0%") == "strategy_filter_atr"
    assert jf.filter_code("momentum 2% below 5%") == "strategy_filter_momentum"
    assert jf.filter_code("slope negative") == "strategy_filter_slope"
    assert jf.filter_code("excluded weekday 6") == "strategy_filter_weekday"
    assert jf.filter_code("excluded month march") == "strategy_filter_month"
    assert jf.filter_code("something else") == "strategy_filter"


# --------------------------------------------------------------------------- #
# the deterministic attribution
# --------------------------------------------------------------------------- #


def test_attribution_groups_the_book_and_names_the_lessons() -> None:
    trades = []
    features = {}
    for index in range(10):
        winner = index < 5
        trades.append(
            {
                "id": index + 1,
                "symbol": "BTC" if winner else "ETH",
                "side": "long",
                "pnl_net": 150.0 if winner else -50.0,
                "r_multiple": 3.0 if winner else -1.0,
                "exit_reason": "trailing" if winner else "stop",
                "opened_ts": "2026-03-10T00:00:00+00:00",
                "closed_ts": "2026-03-12T00:00:00+00:00",
            }
        )
        features[index + 1] = {
            "symbol": "BTC" if winner else "ETH",
            "side": "long",
            "exit_reason": "trailing" if winner else "stop",
            "weekday": 1,
            "hour": 4,
            "month": 3,
            "regime": "above_normal",
            "btc_trend": "above",
            "btc_vol_bucket": "normal",
            "atr_pct": 2.0,
            "adx": 35.0,
            "rsi": 70.0 if winner else 50.0,
            "funding_bps": 0.5,
            "correlation": 0.9,
            "breakout_atr": 0.5,
            "tide_distance_pct": 2.0,
            "hold_hours": 48.0,
            "channel_side": "above",
            "volume_ratio": 1.2,
            "body_position": 0.8,
            "mfe_r": 4.0 if winner else 1.0,
            "mae_r": 0.3,
            "giveback_r": 1.0 if winner else 2.0,
            "capture": 0.75 if winner else -1.0,
            "tags": ["plan"],
            "note": "",
        }
    skipped = [
        {"reason": "edge_below_cost", "features": {"reason": "edge_below_cost", "symbol": "SOL", "side": "long", "weekday": 2, "hour": 8, "adx": 18.0, "rsi": 45.0, "atr_pct": 2.0, "btc_trend": "above", "funding_bps": 0.0, "regime": "above_normal"}},
        {"reason": "edge_below_cost", "features": {"reason": "edge_below_cost", "symbol": "SOL", "side": "long", "weekday": 2, "hour": 8, "adx": 18.0, "rsi": 45.0, "atr_pct": 2.0, "btc_trend": "above", "funding_bps": 0.0, "regime": "above_normal"}},
        {"reason": "strategy_filter_adx", "features": {"reason": "strategy_filter_adx", "symbol": "BTC", "side": "short", "weekday": 3, "hour": 12, "adx": 18.0, "rsi": 45.0, "atr_pct": 2.0, "btc_trend": "above", "funding_bps": 0.0, "regime": "above_normal"}},
    ]
    out = attribution.summarize_attribution(trades, features, {}, skipped, mode="paper")
    assert out["available"] is True
    assert out["trades"] == 10
    assert out["skipped"] == 3
    assert out["overall"]["trades"] == 10
    assert out["overall"]["wins"] == 5
    assert out["overall"]["losses"] == 5
    assert out["overall"]["win_rate"] == 0.5
    assert out["overall"]["expectancy_r"] == pytest.approx(1.0)
    assert out["overall"]["net"] == pytest.approx(500.0)
    assert out["overall"]["profit_factor"] == pytest.approx(3.0)
    assert out["overall"]["left_on_table_r"] == pytest.approx(1.5)
    assert out["overall"]["capture_pct"] == pytest.approx(40.0)
    rsi = {bucket["key"]: bucket for bucket in out["groups"]["rsi_bucket"]["buckets"]}
    assert rsi["high"]["trades"] == 5
    assert rsi["mid"]["trades"] == 5
    assert rsi["mid"]["expectancy_r"] == pytest.approx(-1.0)
    assert rsi["mid"]["net"] == pytest.approx(-250.0)
    assert out["top_wins"][0]["label"] == "RSI: high"
    assert out["top_mistakes"][0]["label"] == "RSI: mid"
    assert out["skipped_top"][0]["reason"] == "edge_below_cost"
    assert out["skipped_top"][0]["count"] == 2
    assert out["groups"]["tag"]["buckets"][0]["key"] == "plan"
    assert out["groups"]["tag"]["buckets"][0]["trades"] == 10
    assert out["note"] == attribution.NOTE


def test_attribution_works_without_features() -> None:
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": 10.0, "r_multiple": 1.0, "exit_reason": "target", "opened_ts": "2026-03-10T00:00:00+00:00", "closed_ts": "2026-03-10T04:00:00+00:00"},
    ]
    out = attribution.summarize_attribution(trades, {}, {}, [], mode="paper")
    assert out["trades"] == 1
    assert out["groups"]["weekday"]["buckets"][0]["key"] == "Tuesday"
    assert out["overall"]["capture_pct"] is None


# --------------------------------------------------------------------------- #
# the store and the migration
# --------------------------------------------------------------------------- #


def test_migration_v8_creates_the_agent_tables(store) -> None:
    from server.migrations import CURRENT_VERSION, MIGRATIONS

    assert CURRENT_VERSION == 8
    assert 8 in MIGRATIONS
    sql = " ".join(MIGRATIONS[8])
    for table in ("trade_features", "agent_rounds", "agent_proposals", "strategy_versions"):
        assert table in sql
    saved = store.save_trade_features(
        kind="closed",
        ref_key="closed:1",
        trade_id=1,
        signal_key="k1",
        symbol="BTC",
        side="long",
        ts="2026-03-10T00:00:00+00:00",
        reason="",
        features={"rsi": 70.0},
    )
    assert saved is True
    again = store.save_trade_features(
        kind="closed",
        ref_key="closed:1",
        trade_id=1,
        signal_key="k1",
        symbol="BTC",
        side="long",
        ts="2026-03-10T00:00:00+00:00",
        reason="",
        features={"rsi": 10.0},
    )
    assert again is False
    rows = store.list_trade_features("closed")
    assert len(rows) == 1
    assert rows[0]["features"] == {"rsi": 70.0}
    assert store.count_trade_features("closed") == 1
    assert store.count_trade_features("skipped") == 0

    store.save_agent_round(
        "r1",
        created_ts="2026-12-25T06:00:00+00:00",
        trigger="manual",
        status="done",
        summary={"decision": "no change"},
        report={"proposals": []},
    )
    assert store.get_agent_round("r1")["summary"] == {"decision": "no change"}
    assert store.list_agent_rounds()[0]["id"] == "r1"

    store.save_agent_proposal(
        {
            "id": "p1",
            "round_id": "r1",
            "created_ts": "2026-12-25T06:00:00+00:00",
            "name": "Trailing stop 3 ATR",
            "rule": "Trail 3 ATR.",
            "params": {"trail_atr_k": 3.0},
            "why": "left R on the table",
            "expected": {"statement": "higher CAGR"},
            "signature": "sig1",
            "status": "proposed",
            "result": {"family": "trail_atr_k"},
            "decided_ts": None,
        }
    )
    store.update_agent_proposal("p1", status="failed", result={"family": "trail_atr_k", "why": "CAGR low"}, decided_ts="2026-12-25T06:03:00+00:00")
    proposals = store.list_agent_proposals("r1")
    assert proposals[0]["status"] == "failed"
    assert proposals[0]["result"]["why"] == "CAGR low"
    assert proposals[0]["params"] == {"trail_atr_k": 3.0}

    store.save_strategy_version(
        version="baseline-0.3.9",
        created_ts="2026-12-25T05:00:00+00:00",
        status="active",
        source="baseline",
        proposal_id="",
        strategy_id="channel_trend",
        params={"channel": 30},
        note="baseline",
        metrics={},
    )
    active = store.active_strategy_version()
    assert active is not None and active["version"] == "baseline-0.3.9"
    store.update_strategy_version_status(int(active["id"]), "superseded")
    assert store.active_strategy_version() is None
    assert store.list_strategy_versions()[0]["status"] == "superseded"


# --------------------------------------------------------------------------- #
# the native agent
# --------------------------------------------------------------------------- #


def test_signature_and_family_read_the_knob() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.signature(base) == agent.signature(dict(reversed(list(base.items()))))
    assert agent.family_of(base) == "other"
    assert agent.family_of({**base, "trail_atr_k": 3.0}) == "trail_atr_k"
    assert agent.family_of({**base, "excluded_entry_weekdays": [5, 6]}) == "weekday_exclude"
    assert agent.family_of({**base, "excluded_entry_months": [3]}) == "month_exclude"
    assert agent.family_of({**base, "rsi_period": 14, "rsi_min": 60.0}) == "rsi_min"
    assert agent.family_of({**base, "rsi_period": 14, "rsi_min": 40.0, "rsi_max": 70.0}) == "rsi_band"
    assert agent.family_of({**base, "adx_min": 30.0}) == "adx_min"


def test_propose_reads_the_attribution_and_respects_the_memory() -> None:
    att = _attribution()
    candidates = agent.propose(att, [], max_proposals=3, baseline_params=gate.BASE_PARAMS)
    names = [item["name"] for item in candidates]
    assert names == ["Trailing stop 3 ATR", "Skip Saturday entries", "RSI floor 60"]
    assert candidates[0]["params"] == {"trail_atr_k": 3.0}
    assert candidates[1]["params"] == {"excluded_entry_weekdays": [5, 6]}
    assert candidates[2]["params"] == {"rsi_period": 14, "rsi_min": 60.0}
    assert all(item["expected"]["statement"] for item in candidates)
    assert all(item["why"] for item in candidates)
    assert len({item["signature"] for item in candidates}) == 3

    two = agent.propose(att, [], max_proposals=2, baseline_params=gate.BASE_PARAMS)
    assert [item["name"] for item in two] == ["Trailing stop 3 ATR", "Skip Saturday entries"]

    trail_sig = candidates[0]["signature"]
    memory = [{"status": "failed", "signature": trail_sig, "family": "trail_atr_k"}]
    after = agent.propose(att, memory, max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert "Trailing stop 3 ATR" not in [item["name"] for item in after]

    blocked = [
        {"status": "failed", "signature": "a", "family": "weekday_exclude"},
        {"status": "failed", "signature": "b", "family": "weekday_exclude"},
    ]
    after_block = agent.propose(att, blocked, max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert "Skip Saturday entries" not in [item["name"] for item in after_block]

    empty = agent.propose({"trades": 0, "overall": {}, "groups": {}}, [], max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert empty == []


def _seed_book(store) -> None:
    opened = datetime(2026, 1, 5, 0, 0, tzinfo=timezone.utc)
    for index in range(10):
        winner = index < 5
        trade = TradeRecord(
            symbol="BTC" if winner else "ETH",
            side="long",
            units=1,
            entry_price=100.0,
            exit_price=110.0 if winner else 95.0,
            stop_price=95.0,
            opened_ts=opened + timedelta(days=index),
            closed_ts=opened + timedelta(days=index, hours=12),
            pnl_gross=150.0 if winner else -50.0,
            fees=0.0,
            pnl_net=150.0 if winner else -50.0,
            r_multiple=3.0 if winner else -1.0,
            exit_reason="trailing" if winner else "stop",
            mode="paper",
            signal_key=f"k{index}",
        )
        trade_id = store.insert_trade(trade)
        store.save_trade_features(
            kind="closed",
            ref_key=f"closed:{trade_id}",
            trade_id=trade_id,
            signal_key=f"k{index}",
            symbol=trade.symbol,
            side="long",
            ts=trade.opened_ts.isoformat(),
            reason="",
            features={
                "symbol": trade.symbol,
                "side": "long",
                "exit_reason": trade.exit_reason,
                "weekday": 0,
                "hour": 0,
                "month": 1,
                "regime": "above_normal",
                "btc_trend": "above",
                "btc_vol_bucket": "normal",
                "atr_pct": 2.0,
                "adx": 35.0,
                "rsi": 70.0 if winner else 50.0,
                "funding_bps": 0.0,
                "correlation": 0.9,
                "breakout_atr": 0.5,
                "tide_distance_pct": 2.0,
                "hold_hours": 12.0,
                "channel_side": "above",
                "volume_ratio": 1.0,
                "body_position": 0.8,
                "mfe_r": 4.0 if winner else 1.0,
                "mae_r": 0.3,
                "giveback_r": 1.0 if winner else 2.0,
                "capture": 0.75 if winner else -1.0,
                "tags": [],
                "note": "",
            },
        )


def test_run_round_promotes_a_passing_proposal_and_rolls_back(store, profile) -> None:
    settings = profile
    _seed_book(store)
    calls: list[dict] = []

    def fake_gate(proposal, **kwargs):
        calls.append({"proposal": proposal, "kwargs": kwargs})
        return {
            "passes": True,
            "why": "7-year CAGR 55.00% with drawdowns 14.00% / 15.00%",
            "checks": {"active_8": {"passes": True, "detail": "ok"}},
            "stages": {
                "active_8": {
                    "cagr7": 55.0,
                    "net_without_best": 400000.0,
                    "summary": {
                        "trades": 900,
                        "pnl_net": 500000.0,
                        "profit_factor": 2.3,
                        "win_rate": 0.31,
                        "max_drawdown_peak_pct": 14.0,
                        "marked_max_drawdown_peak_pct": 15.0,
                        "losing_years": [],
                    },
                }
            },
            "daily_sharpe": 0.2,
            "elapsed_s": 0.1,
        }

    result = agent.run_round(
        store,
        settings=settings,
        trigger="manual",
        mode="paper",
        max_proposals=2,
        gate_runner=fake_gate,
        apply_promotion=True,
        baseline_params=gate.BASE_PARAMS,
    )
    round_id = result["summary"]["round_id"]
    assert len(calls) == 2
    assert result["summary"]["proposals"] == 2
    assert result["summary"]["passed"] == 2
    assert result["summary"]["promoted"] == f"agent-{round_id}"
    assert "passed every bar and is now the active strategy" in result["summary"]["decision"]
    assert result["summary"]["trades"] == 10

    active = store.active_strategy_version()
    assert active is not None
    assert active["version"] == f"agent-{round_id}"
    assert active["source"] == "agent"
    assert active["params"]["trail_atr_k"] == 3.0
    assert active["params"]["channel"] == gate.BASE_PARAMS["channel"]
    versions = store.list_strategy_versions()
    assert [item["status"] for item in versions] == ["active", "superseded"]
    assert versions[1]["version"] == "baseline-0.3.9"

    proposals = store.list_agent_proposals(round_id)
    assert [item["status"] for item in proposals] == ["passed", "passed"]
    assert proposals[0]["name"] == "Trailing stop 3 ATR"
    assert proposals[0]["result"]["family"] == "trail_atr_k"
    assert proposals[0]["result"]["changes"] == {"trail_atr_k": 3.0}
    assert proposals[0]["result"]["active_8"]["cagr7"] == 55.0

    rounds = store.list_agent_rounds()
    assert len(rounds) == 1
    assert rounds[0]["id"] == round_id
    assert rounds[0]["summary"]["decision"] == result["summary"]["decision"]

    baseline_id = int(versions[1]["id"])
    rolled = agent.rollback(
        store,
        version_id=baseline_id,
        configured_settings=settings,
    )
    assert rolled["version"] == "rollback-baseline-0.3.9"
    assert rolled["params"] == {**gate.BASE_PARAMS, **dict(settings.strategy.params)}
    assert rolled["params"]["trail_atr_k"] == gate.BASE_PARAMS["trail_atr_k"]
    assert store.active_strategy_version()["version"] == "rollback-baseline-0.3.9"
    statuses = {item["version"]: item["status"] for item in store.list_strategy_versions()}
    assert statuses[f"agent-{round_id}"] == "rolled_back"
    assert statuses["baseline-0.3.9"] == "superseded"
    with pytest.raises(ValueError):
        agent.rollback(store, version_id=99999, configured_settings=settings)


def test_run_round_learns_when_the_gate_says_no(store, profile) -> None:
    settings = profile
    _seed_book(store)

    def failing_gate(proposal, **kwargs):
        return {"passes": False, "why": "7-year CAGR 40.00% not above 53.79%", "checks": {}, "stages": {}, "daily_sharpe": 0.1, "elapsed_s": 0.1}

    result = agent.run_round(
        store,
        settings=settings,
        trigger="manual",
        mode="paper",
        max_proposals=2,
        gate_runner=failing_gate,
        apply_promotion=True,
        baseline_params=gate.BASE_PARAMS,
    )
    assert result["summary"]["passed"] == 0
    assert result["summary"]["promoted"] is None
    assert result["summary"]["decision"] == "no proposal passed every bar; 2 learned"
    assert store.active_strategy_version()["version"] == "baseline-0.3.9"
    proposals = store.list_agent_proposals(result["summary"]["round_id"])
    assert [item["status"] for item in proposals] == ["failed", "failed"]
    assert proposals[0]["result"]["why"] == "7-year CAGR 40.00% not above 53.79%"

    memory = store.list_agent_proposals(limit=1000)
    again = agent.propose(
        attribution.build_attribution(store, mode="paper"),
        memory,
        max_proposals=2,
        baseline_params=gate.BASE_PARAMS,
    )
    names = [item["name"] for item in again]
    assert "Trailing stop 3 ATR" not in names
    assert "RSI floor 60" not in names
    assert "Trailing stop 3.5 ATR" in names


def test_run_round_needs_closed_trades(store, profile) -> None:
    result = agent.run_round(
        store,
        settings=profile,
        trigger="manual",
        mode="paper",
        max_proposals=2,
        gate_runner=lambda *args, **kwargs: pytest.fail("the gate must not run without trades"),
        baseline_params=gate.BASE_PARAMS,
    )
    assert result["summary"]["decision"] == "not enough closed trades yet"
    assert result["summary"]["proposals"] == 0


def test_agent_payload_and_schedule(store, profile, monkeypatch) -> None:
    _seed_book(store)
    agent.ensure_baseline_version(store, profile)
    payload = agent.agent_payload(store, mode="paper")
    assert payload["available"] is True
    assert payload["round"] is None
    assert payload["attribution"]["trades"] == 10
    assert payload["attribution"]["top_mistakes"][0]["label"] == "RSI: mid"
    assert payload["memory"]["total"] == 0
    assert payload["memory"]["prior_trials"] == gate.PRIOR_TRIALS
    assert payload["active_version"]["version"] == "baseline-0.3.9"
    assert payload["running"] is False
    assert payload["schedule"]["mode"] == "weekly"
    assert payload["schedule"]["next_due"] is not None
    assert "never touches risk settings" in payload["note"]

    monkeypatch.setenv(agent.SCHEDULE_ENV, "off")
    assert agent.schedule_mode() == "off"
    assert agent.next_round_at(store) is None
    assert agent.round_due(store) is False
    monkeypatch.setenv(agent.SCHEDULE_ENV, "daily")
    assert agent.schedule_mode() == "daily"
    due = agent.next_round_at(store, now=datetime(2026, 12, 25, 5, 0, tzinfo=timezone.utc))
    assert due == datetime(2026, 12, 25, 6, 0, tzinfo=timezone.utc)
    store.save_agent_round("r-old", created_ts="2026-12-24T05:00:00+00:00", trigger="schedule", status="done", summary={}, report={})
    assert agent.next_round_at(store, now=datetime(2026, 12, 25, 7, 0, tzinfo=timezone.utc)) == datetime(2026, 12, 25, 5, 0, tzinfo=timezone.utc)
    assert agent.round_due(store, now=datetime(2026, 12, 25, 7, 0, tzinfo=timezone.utc)) is True


def test_seed_memory_from_the_0_3_9_report(store) -> None:
    root = Path(__file__).resolve().parents[1]
    added = agent.seed_memory_from_report(store, root / "docs" / "research" / "round-0.3.9-report.json")
    assert added == 12
    memory = store.list_agent_proposals(limit=1000)
    assert len(memory) == 12
    assert all(item["status"] == "failed" for item in memory)
    families = {item["result"]["family"] for item in memory}
    assert families == {"adx_max", "max_breakout_atr", "rsi_band", "month_exclude"}
    seeded = agent.propose(_attribution(), memory, max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert [item["name"] for item in seeded] == ["Trailing stop 3 ATR", "Skip Saturday entries", "RSI floor 60"]


def test_gate_bars_are_the_0_6_0_gate_baseline() -> None:
    bars = gate.GATE_BARS
    base = gate.GATE_BASELINE
    assert bars["cagr7_min"] == pytest.approx(42.21)
    assert bars["closed_dd_max"] == pytest.approx(14.86)
    assert bars["marked_dd_max"] == pytest.approx(18.95)
    assert bars["min_trades"] == 300
    assert bars["robust_net_min"] == pytest.approx(209119.74)
    assert bars["fresh_net_min"] == pytest.approx(84404.17)
    assert bars["fresh_closed_dd_max"] == pytest.approx(14.86)
    assert bars["fresh_marked_dd_max"] == pytest.approx(21.69)
    assert bars["engine_match_pct"] == pytest.approx(5.0)
    assert bars["mc_runs"] == 2000 and bars["mc_seed"] == 1
    assert bars["mc_chance_ruin_max"] == pytest.approx(0.05)
    assert bars["mc_chance_losing_year_max"] == pytest.approx(0.10)
    assert bars["mc_p95_dd_max"] == pytest.approx(20.0)
    assert bars["wf_folds"] == 5 and bars["wf_warmup"] == pytest.approx(0.30)
    assert bars["wf_min_positive_folds"] == 4 and bars["wf_min_pf"] == pytest.approx(1.3)
    assert bars["dsr_min"] == pytest.approx(0.95)
    assert bars["bonferroni_alpha"] == pytest.approx(0.05)
    assert base["trades"] == 706 and base["net"] == pytest.approx(269082.91)
    assert base["cagr7"] == pytest.approx(42.21)
    assert base["closed_dd"] == pytest.approx(14.86) and base["marked_dd"] == pytest.approx(18.95)
    assert base["net_without_best"] == pytest.approx(209119.74)
    assert base["fresh_trades"] == 425 and base["fresh_net"] == pytest.approx(84404.17)
    assert base["fresh_closed_dd"] == pytest.approx(14.86) and base["fresh_marked_dd"] == pytest.approx(21.69)
    assert base["daily_sharpe"] == pytest.approx(0.144497)
    assert gate.PRIOR_TRIALS == 234
    assert gate.BASELINE_DAILY_SHARPE == pytest.approx(0.144497, abs=1e-6)
    assert gate.BASE_PARAMS["channel"] == 30
    assert gate.BASE_PARAMS["trail_atr_k"] == 4.0
    assert gate.BASE_PARAMS["stop_atr"] == 3.0
    assert gate.BASE_PARAMS["excluded_entry_weekdays"] == [6]
    assert gate.BASE_PARAMS["chandelier_mode"] == "confirm"
    assert gate.BASE_PARAMS["kst_mode"] == "confirm"
    assert gate.BASE_PARAMS["vol_percentile_max"] == pytest.approx(90.0)
    assert gate.ACTIVE == ("BTC", "ETH", "SOL", "XRP", "AVAX", "ETC", "FIL", "NEAR")
    assert len(gate.BASE_SYMBOLS) == 28 and len(gate.SYMBOLS) == 40


# --------------------------------------------------------------------------- #
# the API
# --------------------------------------------------------------------------- #


def test_agent_and_attribution_endpoints(client: TestClient) -> None:
    response = client.get("/api/agent")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["available"] is True
    assert set(body) >= {"round", "rounds", "proposals", "attribution", "memory", "versions", "active_version", "running", "progress", "schedule", "note"}
    assert body["memory"]["prior_trials"] == gate.PRIOR_TRIALS
    assert body["attribution"]["trades"] == 0
    assert body["schedule"]["mode"] in ("off", "daily", "weekly")

    attribution_response = client.get("/api/attribution")
    assert attribution_response.status_code == 200, attribution_response.text
    summary = attribution_response.json()
    assert set(summary) >= {"available", "trades", "skipped", "overall", "groups", "top_wins", "top_mistakes", "skipped_top", "note"}
    assert summary["trades"] == 0


def test_agent_run_and_rollback_endpoints(client: TestClient) -> None:
    bad = client.post("/api/agent/run", json={"max_proposals": 9})
    assert bad.status_code == 422
    started = client.post("/api/agent/run", json={"max_proposals": 1})
    assert started.status_code == 200, started.text
    assert started.json()["started"] is True
    deadline = time.time() + 10
    while time.time() < deadline:
        payload = client.get("/api/agent").json()
        if not payload["running"]:
            break
        time.sleep(0.05)
    assert payload["running"] is False
    assert payload["round"]["decision"] == "not enough closed trades yet"

    missing = client.post("/api/agent/rollback", json={"version_id": 99999})
    assert missing.status_code == 422
    assert "unknown strategy version" in missing.json()["detail"]


# --------------------------------------------------------------------------- #
# the research report
# --------------------------------------------------------------------------- #


def test_round_0_4_0_report_is_honest() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path = root / "docs" / "research" / "round-0.4.0-report.json"
    prereg = root / "docs" / "research" / "round-0.4.0-preregistration.md"
    note = root / "docs" / "research" / "round-0.4.0.md"
    strategy = root / "docs" / "research" / "round-0.4.0-strategy.md"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.4.0-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    bars = report["bars"]
    assert bars["cagr7_min"] == pytest.approx(53.79)
    assert bars["closed_dd_max"] == pytest.approx(14.97)
    assert bars["marked_dd_max"] == pytest.approx(15.74)
    assert bars["robust_net_min"] == pytest.approx(373596.56)
    assert bars["fresh_net_min"] == pytest.approx(73235.50)
    assert bars["fresh_closed_dd_max"] == pytest.approx(14.97)
    assert bars["fresh_marked_dd_max"] == pytest.approx(26.21)
    assert bars["min_trades"] == 300 and bars["engine_match_pct"] == pytest.approx(5.0)
    assert bars["mc_runs"] == 2000 and bars["mc_seed"] == 1
    assert bars["wf_folds"] == 5 and bars["wf_min_positive_folds"] == 4
    assert bars["dsr_min"] == pytest.approx(0.95) and bars["bonferroni_alpha"] == pytest.approx(0.05)

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 922
    assert baseline["summary"]["pnl_net"] == pytest.approx(483584.25, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.79, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert baseline["summary"]["losing_years"] == []
    assert baseline["fresh"]["trades"] == 475
    assert baseline["fresh"]["pnl_net"] == pytest.approx(73235.50, abs=0.01)
    assert baseline["fresh"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["fresh"]["marked_max_drawdown_peak_pct"] == pytest.approx(26.21, abs=0.01)
    assert baseline["daily_sharpe"] == pytest.approx(0.130133, abs=1e-6)
    assert baseline["net_without_best"] == pytest.approx(391498.50, abs=0.01)
    assert baseline["robust"]["summary"]["pnl_net"] == pytest.approx(373596.56, abs=0.01)

    assert report["attribution"]["trades"] == 922
    assert report["attribution"]["overall"]["trades"] == 922
    assert report["attribution"]["overall"]["win_rate"] == pytest.approx(0.3015, abs=0.0001)
    assert report["attribution"]["overall"]["profit_factor"] == pytest.approx(2.225, abs=0.001)
    assert report["attribution"]["top_mistakes"][0]["label"] == "RSI: mid"
    assert report["attribution"]["top_wins"][0]["label"] == "month: November"
    assert report["memory"]["seeded"] == 12
    assert report["memory"]["prior_trials"] == 28

    proposals = report["proposals"]
    assert [item["name"] for item in proposals] == ["Trailing stop 3 ATR", "RSI floor 60", "Skip Saturday entries"]
    assert [item["family"] for item in proposals] == ["trail_atr_k", "rsi_min", "weekday_exclude"]
    assert all(item["result"]["passes"] is False for item in proposals)
    assert proposals[0]["result"]["why"] == "7-year CAGR 28.68% not above 53.79%"
    assert proposals[1]["result"]["why"] == "7-year CAGR 44.18% not above 53.79%"
    assert proposals[2]["result"]["why"] == "7-year CAGR 42.34% not above 53.79%"
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["reason"] == "no proposal passed every bar; the strategy stays as in round 0.3.9"
    assert report["decision"]["promoted_version"] is None

    assert "Round 0.4.0" in note.read_text(encoding="utf-8")
    assert "Trailing stop 3 ATR" in strategy.read_text(encoding="utf-8")
    assert "no proposal passed" in strategy.read_text(encoding="utf-8")

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.params["trail_atr_k"] == 4.0
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert "rsi_min" not in profile.strategy.params
    assert profile.risk.risk_per_trade_pct == 1.0


def test_round_0_4_0_docs_are_listed_and_the_changelog_names_the_round() -> None:
    root = Path(__file__).resolve().parents[1]
    index = (root / "docs" / "README.md").read_text(encoding="utf-8")
    for name in (
        "round-0.4.0-preregistration.md",
        "round-0.4.0-strategy.md",
        "round-0.4.0.md",
        "round-0.4.0-report.json",
    ):
        assert name in index
    changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8") + (root / "docs" / "changelog" / "CHANGELOG-0.1-0.9.md").read_text(encoding="utf-8")
    assert "## 0.4.0 - " in changelog
    readme = (root / "README.md").read_text(encoding="utf-8")
    assert "round-0.4.0.md" in readme
    spec = (root / "installer" / "ezur.spec").read_text(encoding="utf-8")
    assert "round-0.4.0-report.json" in spec
