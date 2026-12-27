"""Round 0.11.0 tests: VIX, 10-year yield, gold, BTC basis, day of month, close streak, 365-day high distance, OBV."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import close_streak, high_distance_pct, low_distance_pct, obv_trend

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1, start: datetime = T0, volume: float = 1.0) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * index), o=c, h=c + width, l=c - width, c=c, v=volume)
        for index, c in enumerate(closes)
    ]


def _md(
    bars: dict[str, list[Bar]],
    primary: str = "PRIMARY",
    *,
    macro: dict | None = None,
    funding_bps: float | None = None,
) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    context: dict = {"tick_size": 0.01}
    if macro is not None:
        context["macro"] = macro
    if funding_bps is not None:
        context["funding_bps"] = funding_bps
    return MarketData(
        session=session,
        clock=bars[primary][-1].t,
        primary=primary,
        bars=bars,
        context=context,
    )


def _breakout(n: int = 260, width: float = 0.1) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    return _bars(closes, width=width)


def _replace_last(bars: list[Bar], **over) -> list[Bar]:
    last = bars[-1]
    data = {"t": last.t, "o": last.o, "h": last.h, "l": last.l, "c": last.c, "v": last.v}
    data.update(over)
    return bars[:-1] + [Bar(**data)]


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _series(values: list[float], start: datetime = T0, step_days: int = 1) -> list[tuple[datetime, float]]:
    return [(start + timedelta(days=index * step_days), value) for index, value in enumerate(values)]


def _ending(values: list[float], when: datetime) -> list[tuple[datetime, float]]:
    """A daily series whose last value lands on ``when``."""
    start = when - timedelta(days=len(values) - 1)
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def _long_bars(n: int = 2200) -> list[Bar]:
    """Enough 4h bars for the 365-day lookback: a spike high early, then a slow climb and a breakout."""
    closes = [100.0 + index * 0.01 for index in range(n - 1)] + [100.0 + (n - 1) * 0.01 + 5.0]
    bars = _bars(closes)
    spike = bars[10]
    bars[10] = Bar(t=spike.t, o=spike.o, h=200.0, l=spike.l, c=spike.c, v=spike.v)
    return bars


# --- indicator helpers ------------------------------------------------------


def test_close_streak_counts_the_run() -> None:
    up = _bars([100.0, 101.0, 102.0, 103.0, 104.0])
    assert close_streak(up) == 4
    down = _bars([104.0, 103.0, 102.0, 101.0])
    assert close_streak(down) == -3
    flat = _bars([100.0, 100.0, 100.0])
    assert close_streak(flat) == 0
    mixed = _bars([100.0, 101.0, 102.0, 101.0])
    assert close_streak(mixed) == -1
    assert close_streak(up[:1]) == 0


def test_high_and_low_distance_read_the_365_day_extreme() -> None:
    bars = _bars([100.0, 110.0, 120.0, 90.0], width=0.0)
    assert high_distance_pct(bars, 4) == pytest.approx((120.0 - 90.0) / 120.0 * 100.0)
    assert low_distance_pct(bars, 4) == pytest.approx((90.0 - 90.0) / 90.0 * 100.0)
    rising = _bars([100.0, 110.0, 120.0, 130.0], width=0.0)
    assert high_distance_pct(rising, 4) == pytest.approx(0.0)
    assert low_distance_pct(rising, 4) == pytest.approx((130.0 - 100.0) / 100.0 * 100.0)
    assert high_distance_pct(bars[:2], 4) is None
    assert low_distance_pct(bars, 0) is None


def test_obv_trend_reads_the_volume_flow() -> None:
    rising = _bars([100.0 + index for index in range(30)], volume=10.0)
    assert obv_trend(rising, 20) == "above"
    falling = _bars([130.0 - index for index in range(30)], volume=10.0)
    assert obv_trend(falling, 20) == "below"
    assert obv_trend(rising[:10], 20) is None
    assert obv_trend(rising, 1) is None


# --- strategy filters -------------------------------------------------------


def test_vix_filter_blocks_high_vix() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "vix_max": 25.0})
    high = _ending([15.0] * 300 + [30.0], bars[-1].t)
    out = cap.evaluate(_md(market, macro={"VIX": high}))
    assert out.signal is None
    assert "VIX 30.0 above 25" in _blocked(out)
    calm = _ending([15.0] * 300 + [18.0], bars[-1].t)
    assert cap.evaluate(_md(market, macro={"VIX": calm})).signal is not None
    assert cap.evaluate(_md(market)).signal is not None


def test_yield_regime_filter_blocks_above_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    rising = _ending([1.0 + index * 0.02 for index in range(120)], bars[-1].t)
    falling = _ending([5.0 - index * 0.02 for index in range(120)], bars[-1].t)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "yield_mode": "all_below", "yield_days": 50}
    )
    out = below.evaluate(_md(market, macro={"TNX": rising}))
    assert out.signal is None
    assert "10-year yield above its SMA(50)" in _blocked(out)
    assert below.evaluate(_md(market, macro={"TNX": falling})).signal is not None
    assert below.evaluate(_md(market)).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "yield_mode": "all_above", "yield_days": 50}
    )
    out = above.evaluate(_md(market, macro={"TNX": falling}))
    assert out.signal is None
    assert "10-year yield below its SMA(50)" in _blocked(out)
    assert above.evaluate(_md(market, macro={"TNX": rising})).signal is not None


def test_gold_regime_filter_blocks_above_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    rising = _ending([1000.0 + index * 5.0 for index in range(260)], bars[-1].t)
    falling = _ending([3000.0 - index * 5.0 for index in range(260)], bars[-1].t)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "gold_mode": "all_below", "gold_days": 200}
    )
    out = below.evaluate(_md(market, macro={"GOLD": rising}))
    assert out.signal is None
    assert "gold above its SMA(200)" in _blocked(out)
    assert below.evaluate(_md(market, macro={"GOLD": falling})).signal is not None
    assert below.evaluate(_md(market)).signal is not None


def test_basis_filter_blocks_crowded_sides() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "basis_bps_max": 5.0})
    rich = _ending([0.0] * 300 + [8.0], bars[-1].t)
    out = cap.evaluate(_md(market, macro={"BTC_BASIS": rich}))
    assert out.signal is None
    assert "BTC basis 8.0 bps above 5 bps" in _blocked(out)
    cheap = _ending([0.0] * 300 + [1.0], bars[-1].t)
    assert cap.evaluate(_md(market, macro={"BTC_BASIS": cheap})).signal is not None
    assert cap.evaluate(_md(market)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    deep = _ending([0.0] * 300 + [-8.0], short_bars[-1].t)
    short = cap.evaluate(_md({"PRIMARY": short_bars}, macro={"BTC_BASIS": deep}))
    assert short.signal is None
    assert "BTC basis -8.0 bps below -5 bps" in _blocked(short)


def test_day_of_month_filter_blocks_excluded_days() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    fill_day = (bars[-1].t + timedelta(hours=4)).day
    assert fill_day == 13
    blocked = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_days": [fill_day]}
    )
    out = blocked.evaluate(_md(market))
    assert out.signal is None
    assert f"day {fill_day} of the month entry excluded" in _blocked(out)
    other = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "excluded_entry_days": [15, 16]}
    )
    assert other.evaluate(_md(market)).signal is not None


def test_streak_filter_blocks_long_runs() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "streak_max": 3})
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "up closes in a row" in _blocked(out)
    choppy = _bars([100 + index * 0.5 + (0.4 if index % 2 else -0.4) for index in range(259)] + [234.5])
    assert close_streak(choppy) == 1
    assert cap.evaluate(_md({"PRIMARY": choppy})).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short = cap.evaluate(_md({"PRIMARY": short_bars}))
    assert short.signal is None
    assert "down closes in a row" in _blocked(short)


def test_high_distance_filter_blocks_far_from_the_high() -> None:
    bars = _long_bars()
    market = {"PRIMARY": bars}
    plain = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert plain.evaluate(_md(market)).signal is not None
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "high_dist_max": 20.0})
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "below the 365-day high" in _blocked(out)
    loose = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "high_dist_max": 80.0})
    assert loose.evaluate(_md(market)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short_bars[10] = Bar(
        t=short_bars[10].t,
        o=short_bars[10].o,
        h=short_bars[10].h,
        l=300.0,
        c=short_bars[10].c,
        v=short_bars[10].v,
    )
    short = cap.evaluate(_md({"PRIMARY": short_bars}))
    assert short.signal is None
    assert "above the 365-day low" in _blocked(short)


def test_obv_filter_blocks_against_the_flow() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    confirm = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "obv_mode": "confirm", "obv_bars": 20}
    )
    assert confirm.evaluate(_md(market)).signal is not None
    closes = [100.0 + index * 0.5 for index in range(240)]
    peak = closes[-1]
    closes += [peak - 1.0 * step for step in range(1, 11)]
    closes += [closes[-1] + 12.0]
    heavy_down = _bars(closes)
    heavy_down = [
        Bar(t=bar.t, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=1000.0 if 240 <= index < 250 else 1.0)
        for index, bar in enumerate(heavy_down)
    ]
    out = confirm.evaluate(_md({"PRIMARY": heavy_down}))
    assert out.signal is None
    assert "OBV below its SMA(20) against the long" in _blocked(out)
    only_above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "obv_mode": "above", "obv_bars": 20}
    )
    out = only_above.evaluate(_md({"PRIMARY": heavy_down}))
    assert out.signal is None
    assert "OBV below its SMA(20)" in _blocked(out)
    only_below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "obv_mode": "below", "obv_bars": 20}
    )
    out = only_below.evaluate(_md(market))
    assert out.signal is None
    assert "OBV above its SMA(20)" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    high_dist = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "high_dist_max": 30.0}
    )
    assert high_dist.warmup_requirements().bars["*"] >= 2192
    obv = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "obv_mode": "confirm", "obv_bars": 20}
    )
    assert obv.warmup_requirements().bars["*"] >= 22
    streak = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "streak_max": 3})
    assert streak.warmup_requirements().bars["*"] >= 4
    vix = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "vix_max": 25.0})
    assert vix.warmup_requirements().bars["*"] == 202


# --- journal features and attribution ---------------------------------------


def test_journal_features_carry_the_new_families() -> None:
    bars = _long_bars()
    when = bars[-1].t
    trade = {
        "symbol": "PRIMARY",
        "side": "long",
        "opened_ts": when,
        "closed_ts": when + timedelta(hours=8),
        "entry_price": bars[-1].c,
        "exit_price": bars[-1].c + 5.0,
        "stop_price": bars[-1].c - 5.0,
        "r_multiple": 1.0,
        "pnl_net": 10.0,
        "exit_reason": "target",
    }
    macro = {
        "VIX": _ending([15.0] * 300 + [22.0], when),
        "TNX": _ending([1.0 + index * 0.02 for index in range(120)], when),
        "GOLD": _ending([3000.0 - index * 5.0 for index in range(260)], when),
        "BTC_BASIS": _ending([0.0] * 300 + [3.5], when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    assert row["vix"] == pytest.approx(22.0)
    assert row["yield_10y"] is not None and row["yield_10y"] > 3.0
    assert row["yield_trend"] == "above"
    assert row["gold_trend"] == "below"
    assert row["basis_bps"] == pytest.approx(3.5)
    assert row["day_of_month"] == when.day
    assert row["streak"] is not None and row["streak"] >= 3
    assert row["high_dist_pct"] is not None and row["high_dist_pct"] > 0.0
    assert row["obv_trend"] == "above"
    plain = jf.closed_features(trade, bars=bars)
    assert plain["vix"] is None
    assert plain["yield_trend"] is None
    assert plain["gold_trend"] is None
    assert plain["basis_bps"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("VIX 30.0 above 25") == "strategy_filter_vix"
    assert jf.filter_code("10-year yield above its SMA(50)") == "strategy_filter_yield"
    assert jf.filter_code("gold above its SMA(200)") == "strategy_filter_gold"
    assert jf.filter_code("BTC basis 8.0 bps above 5 bps") == "strategy_filter_basis"
    assert jf.filter_code("day 3 of the month entry excluded") == "strategy_filter_day_of_month"
    assert jf.filter_code("4 up closes in a row at or above 3") == "strategy_filter_streak"
    assert jf.filter_code("close 35% below the 365-day high above 30%") == "strategy_filter_high_distance"
    assert jf.filter_code("OBV below its SMA(20) against the long") == "strategy_filter_obv"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "vix": 30.0,
            "yield_trend": "above",
            "gold_trend": "above",
            "basis_bps": 9.0,
            "day_of_month": 2,
            "streak": 4,
            "high_dist_pct": 35.0,
            "obv_trend": "above",
        },
        2: {
            "side": "short",
            "vix": 12.0,
            "yield_trend": "below",
            "gold_trend": "below",
            "basis_bps": -6.0,
            "day_of_month": 15,
            "streak": -1,
            "high_dist_pct": 5.0,
            "obv_trend": "below",
        },
        3: {
            "side": "long",
            "vix": 18.0,
            "yield_trend": "below",
            "gold_trend": "above",
            "basis_bps": 4.0,
            "day_of_month": 25,
            "streak": 0,
            "high_dist_pct": 20.0,
            "obv_trend": "above",
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["vix_bucket"]["buckets"]} == {"calm", "mid", "high"}
    assert {bucket["key"] for bucket in groups["yield_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["gold_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["basis_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["day_bucket"]["buckets"]} == {"start", "mid", "end"}
    assert {bucket["key"] for bucket in groups["streak_bucket"]["buckets"]} == {"none", "short", "long"}
    assert {bucket["key"] for bucket in groups["high_dist_bucket"]["buckets"]} == {"near", "mid", "far"}
    assert {bucket["key"] for bucket in groups["obv_bucket"]["buckets"]} == {"above", "below"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "vix_max": 25.0}) == "vix"
    assert agent.family_of({**base, "yield_mode": "all_below", "yield_days": 50}) == "yields"
    assert agent.family_of({**base, "gold_mode": "all_below", "gold_days": 200}) == "gold"
    assert agent.family_of({**base, "basis_bps_max": 5.0}) == "basis"
    assert agent.family_of({**base, "excluded_entry_days": [1, 2, 3]}) == "day_of_month"
    assert agent.family_of({**base, "streak_max": 3}) == "streak"
    assert agent.family_of({**base, "high_dist_max": 30.0}) == "high_distance"
    assert agent.family_of({**base, "obv_mode": "confirm", "obv_bars": 20}) == "obv"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_vix,
        agent.rule_yield,
        agent.rule_gold,
        agent.rule_basis,
        agent.rule_day_of_month,
        agent.rule_streak,
        agent.rule_high_distance,
        agent.rule_obv,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def _bucket(key: str, trades: int = 20, expectancy: float = -0.4, net: float = -500.0) -> dict:
    return {
        "key": key,
        "label": key,
        "trades": trades,
        "wins": 5,
        "losses": trades - 5,
        "win_rate": 0.25,
        "expectancy_r": expectancy,
        "profit_factor": 0.6,
        "net": net,
    }


def test_new_rules_propose_ideas_from_negative_buckets() -> None:
    attribution = {
        "trades": 100,
        "overall": {"trades": 100, "expectancy_r": 0.1, "net": 1000.0},
        "groups": {
            "vix_bucket": {"label": "VIX", "buckets": [_bucket("high")]},
            "yield_bucket": {"label": "10-year yield vs SMA50", "buckets": [_bucket("above")]},
            "gold_bucket": {"label": "gold vs SMA200", "buckets": [_bucket("above")]},
            "basis_bucket": {"label": "BTC basis", "buckets": [_bucket("high")]},
            "day_bucket": {"label": "day of month", "buckets": [_bucket("start")]},
            "streak_bucket": {"label": "close streak", "buckets": [_bucket("long")]},
            "high_dist_bucket": {"label": "distance from 365-day high", "buckets": [_bucket("far")]},
            "obv_bucket": {"label": "OBV vs SMA20", "buckets": [_bucket("above")]},
        },
    }
    memory: list[dict] = []
    proposals = agent.propose(
        attribution, memory, max_proposals=4, baseline_params=gate.BASE_PARAMS
    )
    assert len(proposals) == 4
    families = [item["family"] for item in proposals]
    assert len(set(families)) == 4
    assert set(families) <= {
        "vix",
        "yields",
        "gold",
        "basis",
        "day_of_month",
        "streak",
        "high_distance",
        "obv",
    }
    for item in proposals:
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != gate.BASE_PARAMS
        assert item["signature"]
    again = agent.propose(
        attribution,
        [
            {"id": "x", "status": "failed", "family": item["family"], "signature": item["signature"], "result": {}}
            for item in proposals
        ],
        max_proposals=4,
        baseline_params=gate.BASE_PARAMS,
    )
    assert not {item["signature"] for item in again} & {item["signature"] for item in proposals}


def test_prior_trials_counts_the_0_10_0_round() -> None:
    assert gate.PRIOR_TRIALS == 246
    assert agent.MAX_PROPOSALS == 4


# --- round 0.11.0 report ----------------------------------------------------


def test_round_1100_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.11.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.11.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.11.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"]["cagr7_min"] == pytest.approx(40.45)
    assert report["bars"]["closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["marked_dd_max"] == pytest.approx(20.0)
    assert report["bars"]["robust_net_min"] == pytest.approx(188730.64)
    assert report["bars"]["fresh_net_min"] == pytest.approx(73631.16)
    assert report["bars"]["fresh_closed_dd_max"] == pytest.approx(15.93)
    assert report["bars"]["fresh_marked_dd_max"] == pytest.approx(23.11)
    assert report["gate_baseline"]["cagr7"] == pytest.approx(40.45)
    assert report["gate_baseline"]["trades"] == 736
    assert report["memory"]["seeded"] == 79
    assert report["memory"]["prior_trials"] == 129
    assert report["memory"]["rounds"] == [
        "0.3.9",
        "0.4.0",
        "0.5.0",
        "0.6.0",
        "0.7.0",
        "0.8.0",
        "0.9.0",
        "0.10.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/VIX_1d.csv" in report["data_sha256"]
    assert "macro/TNX_1d.csv" in report["data_sha256"]
    assert "macro/GOLD_1d.csv" in report["data_sha256"]
    assert "macro/BTC_BASIS_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 8
    families = {item["family"] for item in report["proposals"]}
    assert {
        "vix",
        "yields",
        "gold",
        "basis",
        "day_of_month",
        "streak",
        "high_distance",
        "obv",
    } <= families
    sources = {item["source"] for item in report["proposals"]}
    assert sources <= {"agent", "probe"}
    assert "probe" in sources
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        result = item["result"]
        assert result["passes"] is False
        assert result["failed"]
    assert any(item["result"]["failed"] == "base_28" for item in report["proposals"])
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["promoted_version"] is None
    assert report["chosen"]["name"] == "baseline"
    note = (ROOT / "docs" / "research" / "round-0.11.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.11.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
