"""Round 0.7.0 tests: paper trade log, paper events in the snapshot, agent on 0.6.0."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server import agent
from server import agent_gate as gate
from server import research_lab
from server.config import SessionTemplate, Settings
from server.db import Store
from server.models import Bar, Position, TradeRecord
from server.paper_log import paper_events
from server.portfolio_engine import PortfolioEngine
from server.strategy import regime

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)


def _trade(**over) -> TradeRecord:
    base = {
        "symbol": "BTC",
        "side": "long",
        "units": 8,
        "entry_price": 47000.0,
        "exit_price": 47500.0,
        "stop_price": 46000.0,
        "target_price": 49000.0,
        "opened_ts": T0,
        "closed_ts": T0 + timedelta(hours=8),
        "pnl_gross": 40.0,
        "fees": 1.0,
        "funding": 0.0,
        "pnl_net": 39.0,
        "r_multiple": 1.2,
        "exit_reason": "target",
        "mode": "paper",
    }
    base.update(over)
    return TradeRecord(**base)


def _position(**over) -> Position:
    base = {
        "symbol": "ETH",
        "side": "short",
        "units": 14,
        "entry_price": 3000.0,
        "stop_price": 3100.0,
        "target_price": 2800.0,
        "opened_ts": T0 + timedelta(hours=12),
    }
    base.update(over)
    return Position(**base)


def test_paper_events_from_trades_and_positions() -> None:
    events = paper_events([_trade()], [_position()], limit=10)
    assert [item["kind"] for item in events] == ["opened", "closed", "opened"]
    newest = events[0]
    assert newest["symbol"] == "ETH" and newest["side"] == "short" and newest["units"] == 14
    assert newest["price"] == 3000.0 and newest["stop_price"] == 3100.0 and newest["target_price"] == 2800.0
    closed = events[1]
    assert closed["symbol"] == "BTC" and closed["price"] == 47500.0
    assert closed["pnl_net"] == 39.0 and closed["r_multiple"] == 1.2 and closed["exit_reason"] == "target"
    opened = events[2]
    assert opened["symbol"] == "BTC" and opened["price"] == 47000.0 and opened["pnl_net"] is None
    assert opened["ts"] == T0.isoformat()


def test_paper_events_skip_other_modes_and_cap_the_list() -> None:
    live = _trade(mode="live")
    assert paper_events([live], [], mode="paper") == []
    events = paper_events([live, _trade()], [], limit=1)
    assert len(events) == 1 and events[0]["kind"] == "closed"
    assert paper_events([], []) == []


def _portfolio_settings() -> Settings:
    base = Settings()
    template = SessionTemplate(
        name="CRYPTO24", timezone="UTC", open="00:00", close="23:59", weekdays=[0, 1, 2, 3, 4, 5, 6]
    )
    items = []
    for index, symbol in enumerate(("BTC", "ETH")):
        item = base.instruments.items[0].model_copy(
            update={
                "symbol": symbol,
                "role": "primary" if index == 0 else "context",
                "tick_size": 0.1,
                "tick_value": 0.001,
                "contract_size": 0.01,
                "venue_symbol": f"{symbol}-USDT-SWAP",
                "session_template": "CRYPTO24",
            }
        )
        items.append(item)
    base.instruments = base.instruments.model_copy(
        update={"items": items, "primary": "BTC", "templates": [template]}
    )
    base.strategy.id = "channel_trend"
    base.strategy.params = {"channel": 30, "atr_period": 14, "filter": 200}
    base.portfolio = base.portfolio.model_copy(
        update={"enabled": True, "symbols": ["BTC", "ETH"], "selection": "fixed"}
    )
    return base


def test_snapshot_carries_paper_events() -> None:
    store = Store(":memory:")
    engine = PortfolioEngine(_portfolio_settings(), store, feed=None, strategy=None)
    store.insert_trade(_trade())
    data = engine.snapshot()["data"]
    assert [item["kind"] for item in data["paper_events"]] == ["closed", "opened"]
    assert data["paper_events"][0]["symbol"] == "BTC"
    assert data["paper_events"][0]["pnl_net"] == 39.0


def test_research_lab_summarizes_an_agent_report() -> None:
    report = {
        "schema": "ezur-bot-round-0.7.0-report",
        "baseline": {
            "cagr7": 58.13,
            "summary": {
                "trades": 868,
                "profit_factor": 2.29,
                "win_rate": 0.32,
                "pnl_net": 593086.23,
                "max_drawdown_peak_pct": 13.38,
                "marked_max_drawdown_peak_pct": 14.0,
                "losing_years": [],
            },
        },
        "chosen": {
            "name": "baseline",
            "stage": "baseline",
            "cagr7": 58.13,
            "summary": {
                "trades": 868,
                "profit_factor": 2.29,
                "win_rate": 0.32,
                "pnl_net": 593086.23,
                "max_drawdown_peak_pct": 13.38,
                "marked_max_drawdown_peak_pct": 14.0,
                "losing_years": [],
            },
        },
        "decision": {
            "ship": False,
            "reason": "no proposal passed every bar; the strategy stays as in round 0.6.0",
            "name": "baseline",
            "stage": "baseline",
            "engine_match": True,
        },
        "proposals": [
            {
                "name": "Trailing stop 3.5 ATR",
                "result": {"passes": False, "why": "7-year CAGR 55.00% not above 58.13%", "base_28": {"cagr7": 55.0}},
            },
            {
                "name": "Skip Monday entries",
                "result": {"passes": True, "why": "passed every bar", "base_28": {"cagr7": 59.0}},
            },
        ],
        "hypotheses": {"proposals": 2},
        "labels": {"proposals": "agent proposals"},
        "tested_line": "What was tested: 2 agent proposals on the 0.6.0 baseline.",
        "engine": {"2026_only": {"match": {"accepted": True}}},
    }
    summary = research_lab.summarize(report, "round-0.7.0-report.json")
    assert summary["round"] == "0.7.0"
    assert summary["tested"] == 2 and summary["passed"] == 1
    assert summary["hypotheses"]["proposals"] == 2
    assert summary["labels"]["proposals"] == "agent proposals"
    assert [item["name"] for item in summary["proposals"]] == ["Trailing stop 3.5 ATR", "Skip Monday entries"]
    assert summary["proposals"][0]["cagr7"] == 55.0 and summary["proposals"][1]["passes"] is True
    assert summary["engine_match"] is True
    assert summary["baseline"]["cagr7"] == 58.13
    assert summary["decision"]["ship"] is False


def test_seed_060_ideas_map_filters_to_params() -> None:
    report = json.loads((ROOT / "docs" / "research" / "round-0.6.0-report.json").read_text(encoding="utf-8"))
    ideas = agent._seed_060_ideas(report)
    names = {item["name"]: item for item in ideas}
    assert len(ideas) == 7
    assert "skip_all_vol_pct_gt_90" not in names
    assert "skip_all_vol_pct_gt_80" not in names
    assert names["skip_all_vol_pct_lt_10"]["params"]["vol_percentile_min"] == 10.0
    assert names["skip_all_vol_pct_lt_20"]["params"]["vol_percentile_min"] == 20.0
    assert names["skip_all_breadth_gt_90"]["params"]["breadth_max"] == 90.0
    assert names["skip_all_breadth_lt_30"]["params"]["breadth_min"] == 30.0
    assert names["skip_all_breadth_lt_50"]["params"]["breadth_min"] == 50.0
    assert names["skip_all_ethbtc_above"]["params"]["ethbtc_mode"] == "all_below"
    assert names["skip_all_ethbtc_below"]["params"]["ethbtc_mode"] == "all_above"
    assert all(item["params"]["vol_percentile_max"] == 90.0 for item in ideas)
    assert {item["family"] for item in ideas} == {"vol_percentile", "breadth", "ethbtc"}


def _bucket(key: str, *, trades: int = 20, expectancy: float = -0.4, net: float = -400.0) -> dict:
    return {
        "key": key,
        "label": key,
        "trades": trades,
        "win_rate": 0.25,
        "profit_factor": 0.6,
        "expectancy_r": expectancy,
        "net": net,
        "capture": -0.1,
    }


def test_agent_propose_on_the_0_6_0_baseline_skips_memory() -> None:
    attribution = {
        "trades": 100,
        "overall": {},
        "groups": {
            "weekday": {"label": "weekday", "buckets": [_bucket("Monday")]},
            "breadth_bucket": {"label": "market breadth", "buckets": [_bucket("low")]},
        },
    }
    proposals = agent.propose(attribution, [], max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert proposals
    assert all(item["full_params"]["vol_percentile_max"] == 90.0 for item in proposals)
    assert all(6 in item["full_params"]["excluded_entry_weekdays"] for item in proposals)
    weekday = [item for item in proposals if item["family"] == "weekday_exclude"]
    assert weekday and weekday[0]["full_params"]["excluded_entry_weekdays"] == [0, 6]
    memory = [
        {"status": "failed", "family": "weekday_exclude", "signature": "a"},
        {"status": "failed", "family": "weekday_exclude", "signature": "b"},
    ]
    blocked = agent.propose(attribution, memory, max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert all(item["family"] != "weekday_exclude" for item in blocked)


def _daily_bars(days: int, start: datetime = datetime(2024, 1, 1, tzinfo=timezone.utc)) -> list[Bar]:
    bars: list[Bar] = []
    price = 100.0
    for index in range(days):
        moment = start + timedelta(days=index)
        step = 1.0 + 0.01 * ((index % 7) - 3) + 0.002 * (index % 5)
        price = round(price * step, 4)
        bars.append(Bar(t=moment, o=price, h=price * 1.01, l=price * 0.99, c=price, v=10.0))
    return bars


def test_regime_caches_match_fresh_computation() -> None:
    regime._STAMP_CACHE.clear()
    regime._VOL_CACHE.clear()
    bars = _daily_bars(120)
    when = bars[-1].t
    first = regime.btc_vol_percentile(bars, when)
    assert first is not None
    fresh = regime.btc_vol_percentile(list(bars), when)
    assert fresh == first
    bars.append(_daily_bars(1, start=bars[-1].t + timedelta(days=1))[0])
    grown = regime.btc_vol_percentile(bars, bars[-1].t)
    assert grown == regime.btc_vol_percentile(list(bars), bars[-1].t)
    bars.pop(0)
    bars.append(_daily_bars(1, start=bars[-1].t + timedelta(days=1))[0])
    slid = regime.btc_vol_percentile(bars, bars[-1].t)
    assert slid == regime.btc_vol_percentile(list(bars), bars[-1].t)
    assert regime._vol_series(bars) == regime._vol_series(list(bars))
    assert regime._stamps(bars) == [bar.t for bar in bars]


def test_gate_baseline_is_the_0_6_0_strategy() -> None:
    assert gate.BASE_PARAMS["vol_percentile_max"] == 90.0
    assert gate.BASE_PARAMS["excluded_entry_weekdays"] == [6]
    assert gate.BASE_PARAMS["chandelier_mode"] == "confirm"
    assert gate.BASE_PARAMS["kst_mode"] == "confirm"
    assert gate.GATE_BARS["cagr7_min"] == 42.21
    assert gate.GATE_BARS["closed_dd_max"] == 14.86
    assert gate.GATE_BARS["marked_dd_max"] == 18.95
    assert gate.GATE_BARS["robust_net_min"] == 209119.74
    assert gate.GATE_BARS["fresh_net_min"] == 84404.17
    assert gate.GATE_BARS["fresh_closed_dd_max"] == 14.86
    assert gate.GATE_BARS["fresh_marked_dd_max"] == 21.69
    assert gate.GATE_BASELINE["trades"] == 706
    assert gate.GATE_BASELINE["net"] == 269082.91
    assert gate.PRIOR_TRIALS == 222
    assert gate.BASELINE_DAILY_SHARPE == 0.144497
    assert gate.MARKET_COINS == ("BTC", "ETH", "FIL", "SOL", "XRP")


def test_round_700_report_is_honest() -> None:
    report_path = ROOT / "docs" / "research" / "round-0.7.0-report.json"
    prereg_path = ROOT / "docs" / "research" / "round-0.7.0-preregistration.md"
    assert report_path.is_file() and prereg_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["schema"] == "ezur-bot-round-0.7.0-report"
    digest = hashlib.sha256(prereg_path.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["baseline"]["summary"]["trades"] == 868
    assert abs(report["baseline"]["cagr7"] - 58.13) < 0.01
    assert report["decision"]["ship"] == any(item["result"]["passes"] for item in report["proposals"])
    if report["decision"]["ship"]:
        assert report["chosen"]["stage"] == "agent"
        assert report["decision"]["promoted_version"] == "agent-round-0.7.0"
    else:
        assert report["chosen"]["name"] == "baseline"
        assert report["decision"]["promoted_version"] is None
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["memory"]["prior_trials"] == 104
    summary = research_lab.summarize(report, report_path.name)
    assert summary["round"] == "0.7.0"
    assert summary["tested"] == len(report["proposals"])
