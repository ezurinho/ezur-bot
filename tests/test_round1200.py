"""Round 0.12.0 tests: taker flow, top trader ratio, DVOL, yield curve, credit, copper/gold, S&P 500 trend, alt season, dispersion, VWAP."""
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
from server.strategy.indicators import vwap_distance_pct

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


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _ending(values: list[float], when: datetime) -> list[tuple[datetime, float]]:
    """A daily series whose last value lands on ``when``."""
    start = when - timedelta(days=len(values) - 1)
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def _long_bars(n: int = 2200) -> list[Bar]:
    closes = [100.0 + index * 0.01 for index in range(n - 1)] + [100.0 + (n - 1) * 0.01 + 5.0]
    return _bars(closes)


# --- indicator helpers ------------------------------------------------------


def test_vwap_distance_pct_reads_the_average() -> None:
    flat = _bars([100.0, 100.0, 100.0], width=0.0, volume=1.0)
    assert vwap_distance_pct(flat, 3) == pytest.approx(0.0)
    up = _bars([100.0, 100.0, 110.0], width=0.0, volume=1.0)
    assert vwap_distance_pct(up, 3) == pytest.approx((110.0 / (310.0 / 3.0) - 1.0) * 100.0)
    down = _bars([100.0, 100.0, 90.0], width=0.0, volume=1.0)
    assert vwap_distance_pct(down, 3) < 0.0
    assert vwap_distance_pct(flat, 4) is None
    assert vwap_distance_pct(_bars([100.0, 100.0], width=0.0, volume=0.0), 2) is None
    assert vwap_distance_pct(flat, 1) is None


# --- strategy filters -------------------------------------------------------


def test_taker_filter_blocks_weak_flow() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    confirm = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "taker_mode": "confirm", "taker_min": 1.0}
    )
    weak = _ending([1.0] * 300 + [0.6], bars[-1].t)
    out = confirm.evaluate(_md(market, macro={"TAKER_RATIO": weak}))
    assert out.signal is None
    assert "taker buy/sell ratio 0.60 below 1 against the long" in _blocked(out)
    strong = _ending([1.0] * 300 + [1.5], bars[-1].t)
    assert confirm.evaluate(_md(market, macro={"TAKER_RATIO": strong})).signal is not None
    assert confirm.evaluate(_md(market)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short = confirm.evaluate(_md({"PRIMARY": short_bars}, macro={"TAKER_RATIO": strong}))
    assert short.signal is None
    assert "taker buy/sell ratio 1.50 above 1 against the short" in _blocked(short)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "taker_mode": "above", "taker_min": 1.0}
    )
    out = above.evaluate(_md(market, macro={"TAKER_RATIO": weak}))
    assert out.signal is None
    assert "taker buy/sell ratio 0.60 below 1" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "taker_mode": "below", "taker_min": 1.0}
    )
    out = below.evaluate(_md(market, macro={"TAKER_RATIO": strong}))
    assert out.signal is None
    assert "taker buy/sell ratio 1.50 above 1" in _blocked(out)


def test_top_trader_filter_blocks_crowded_longs() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "top_trader_mode": "longs_below", "top_trader_level": 2.0}
    )
    crowded = _ending([1.5] * 300 + [2.5], bars[-1].t)
    out = cap.evaluate(_md(market, macro={"TOP_TRADER": crowded}))
    assert out.signal is None
    assert "top trader long/short ratio 2.50 above 2" in _blocked(out)
    calm = _ending([1.5] * 300 + [1.5], bars[-1].t)
    assert cap.evaluate(_md(market, macro={"TOP_TRADER": calm})).signal is not None
    assert cap.evaluate(_md(market)).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "top_trader_mode": "longs_above", "top_trader_level": 1.2}
    )
    low = _ending([1.5] * 300 + [1.0], bars[-1].t)
    out = above.evaluate(_md(market, macro={"TOP_TRADER": low}))
    assert out.signal is None
    assert "top trader long/short ratio 1.00 below 1.2" in _blocked(out)
    assert above.evaluate(_md(market, macro={"TOP_TRADER": calm})).signal is not None


def test_dvol_filter_blocks_high_implied_vol() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "dvol_max": 70.0})
    high = _ending([50.0] * 300 + [85.0], bars[-1].t)
    out = cap.evaluate(_md(market, macro={"DVOL": high}))
    assert out.signal is None
    assert "DVOL 85.0 above 70" in _blocked(out)
    calm = _ending([50.0] * 300 + [55.0], bars[-1].t)
    assert cap.evaluate(_md(market, macro={"DVOL": calm})).signal is not None
    assert cap.evaluate(_md(market)).signal is not None


def test_yield_curve_filter_blocks_inverted_curve() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "curve_mode": "all_above", "curve_min": 0.0}
    )
    inverted = _ending([0.5] * 300 + [-0.8], bars[-1].t)
    out = above.evaluate(_md(market, macro={"YIELD_CURVE": inverted}))
    assert out.signal is None
    assert "10-year minus 3-month yield -0.80 below 0" in _blocked(out)
    steep = _ending([0.5] * 300 + [1.2], bars[-1].t)
    assert above.evaluate(_md(market, macro={"YIELD_CURVE": steep})).signal is not None
    assert above.evaluate(_md(market)).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "curve_mode": "all_below", "curve_min": 0.0}
    )
    out = below.evaluate(_md(market, macro={"YIELD_CURVE": steep}))
    assert out.signal is None
    assert "10-year minus 3-month yield 1.20 above 0" in _blocked(out)


def test_credit_filter_blocks_weak_credit() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "credit_mode": "all_above", "credit_days": 50}
    )
    falling = _ending([0.75 - index * 0.0005 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"CREDIT": falling}))
    assert out.signal is None
    assert "credit ratio below its SMA(50)" in _blocked(out)
    rising = _ending([0.65 + index * 0.0005 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"CREDIT": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None


def test_copper_gold_filter_blocks_weak_growth() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "copper_mode": "all_above", "copper_days": 50}
    )
    falling = _ending([0.0025 - index * 0.000002 for index in range(120)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"COPPER_GOLD": falling}))
    assert out.signal is None
    assert "copper/gold below its SMA(50)" in _blocked(out)
    rising = _ending([0.0015 + index * 0.000002 for index in range(120)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"COPPER_GOLD": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None


def test_spx_trend_filter_blocks_below_sma() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "spx_mode": "all_above", "spx_days": 200}
    )
    falling = _ending([5000.0 - index * 5.0 for index in range(260)], bars[-1].t)
    out = above.evaluate(_md(market, macro={"SPX": falling}))
    assert out.signal is None
    assert "S&P 500 below its SMA(200)" in _blocked(out)
    rising = _ending([3000.0 + index * 5.0 for index in range(260)], bars[-1].t)
    assert above.evaluate(_md(market, macro={"SPX": rising})).signal is not None
    assert above.evaluate(_md(market)).signal is not None


def test_alt_season_filter_blocks_btc_season() -> None:
    n = 320
    btc = _breakout(n=n)
    slow = {f"ALT{i}": _bars([100.0 + index * 0.1 for index in range(n)]) for i in range(5)}
    market = {"PRIMARY": _breakout(n=n), "BTC": btc, **slow}
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "alt_mode": "above", "alt_min": 0.0, "alt_days": 50}
    )
    out = above.evaluate(_md(market))
    assert out.signal is None
    assert "alt/BTC 50-day relative return" in _blocked(out)
    assert "below 0%" in _blocked(out)
    fast = {f"ALT{i}": _bars([100.0 + index * 1.0 for index in range(n)]) for i in range(5)}
    assert above.evaluate(_md({"PRIMARY": _breakout(n=n), "BTC": btc, **fast})).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "alt_mode": "below", "alt_min": 0.0, "alt_days": 50}
    )
    out = below.evaluate(_md({"PRIMARY": _breakout(n=n), "BTC": btc, **fast}))
    assert out.signal is None
    assert "above 0%" in _blocked(out)
    assert above.evaluate(_md({"PRIMARY": _breakout(n=n)})).signal is not None


def test_dispersion_filter_blocks_low_dispersion() -> None:
    n = 320
    same = {f"COIN{i}": _bars([100.0 + index * 0.5 for index in range(n)]) for i in range(6)}
    above = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "dispersion_mode": "above",
            "dispersion_min": 15.0,
            "dispersion_days": 30,
        }
    )
    out = above.evaluate(_md({"PRIMARY": _breakout(n=n), **same}))
    assert out.signal is None
    assert "30-day dispersion" in _blocked(out)
    assert "below 15%" in _blocked(out)
    spread = {f"COIN{i}": _bars([100.0 + index * (0.1 + i * 0.4) for index in range(n)]) for i in range(6)}
    assert above.evaluate(_md({"PRIMARY": _breakout(n=n), **spread})).signal is not None
    assert above.evaluate(_md({"PRIMARY": _breakout(n=n)})).signal is not None


def test_vwap_filter_blocks_stretched_close() -> None:
    bars = _breakout(n=320)
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vwap_max": 10.0, "vwap_bars": 120}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "above the 120-bar VWAP above 10%" in _blocked(out)
    loose = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vwap_max": 100.0, "vwap_bars": 120}
    )
    assert loose.evaluate(_md(market)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short = cap.evaluate(_md({"PRIMARY": short_bars}))
    assert short.signal is None
    assert "below the 120-bar VWAP above 10%" in _blocked(short)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    alt = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "alt_mode": "above", "alt_days": 50}
    )
    assert alt.warmup_requirements().bars["*"] >= 302
    disp = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "dispersion_mode": "above", "dispersion_days": 30}
    )
    assert disp.warmup_requirements().bars["*"] >= 182
    vwap = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "vwap_max": 10.0, "vwap_bars": 120}
    )
    assert vwap.warmup_requirements().bars["*"] >= 121
    dvol = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "dvol_max": 70.0})
    assert dvol.warmup_requirements().bars["*"] == 202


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
        "TAKER_RATIO": _ending([1.0] * 300 + [1.4], when),
        "TOP_TRADER": _ending([1.5] * 300 + [2.2], when),
        "DVOL": _ending([50.0] * 300 + [65.0], when),
        "YIELD_CURVE": _ending([0.5] * 300 + [-0.4], when),
        "CREDIT": _ending([0.70 + index * 0.0005 for index in range(120)], when),
        "COPPER_GOLD": _ending([0.0025 - index * 0.000002 for index in range(120)], when),
        "SPX": _ending([3000.0 + index * 5.0 for index in range(260)], when),
    }
    xs = {name: _long_bars() for name in ("BTC", "ETH", "SOL", "XRP", "FIL", "ADA")}
    row = jf.closed_features(trade, bars=bars, xs_bars=xs, macro=macro)
    assert row["taker_ratio"] == pytest.approx(1.4)
    assert row["top_trader_ratio"] == pytest.approx(2.2)
    assert row["dvol"] == pytest.approx(65.0)
    assert row["yield_curve"] == pytest.approx(-0.4)
    assert row["credit_trend"] == "above"
    assert row["copper_trend"] == "below"
    assert row["spx_trend"] == "above"
    assert row["alt_season"] is not None
    assert row["dispersion"] is not None
    assert row["vwap_dist_pct"] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["taker_ratio"] is None
    assert plain["top_trader_ratio"] is None
    assert plain["dvol"] is None
    assert plain["yield_curve"] is None
    assert plain["credit_trend"] is None
    assert plain["copper_trend"] is None
    assert plain["spx_trend"] is None
    assert plain["alt_season"] is None
    assert plain["dispersion"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("taker buy/sell ratio 0.60 below 1 against the long") == "strategy_filter_taker"
    assert jf.filter_code("top trader long/short ratio 2.50 above 2") == "strategy_filter_top_trader"
    assert jf.filter_code("DVOL 85.0 above 70") == "strategy_filter_dvol"
    assert jf.filter_code("10-year minus 3-month yield -0.80 below 0") == "strategy_filter_yield_curve"
    assert jf.filter_code("credit ratio below its SMA(50)") == "strategy_filter_credit"
    assert jf.filter_code("copper/gold below its SMA(50)") == "strategy_filter_copper_gold"
    assert jf.filter_code("S&P 500 below its SMA(200)") == "strategy_filter_spx_trend"
    assert jf.filter_code("alt/BTC 50-day relative return -12.3% below 0%") == "strategy_filter_alt_season"
    assert jf.filter_code("30-day dispersion 8.0% below 15%") == "strategy_filter_dispersion"
    assert jf.filter_code("close 14.8% above the 120-bar VWAP above 10%") == "strategy_filter_vwap"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "taker_ratio": 0.6,
            "top_trader_ratio": 2.5,
            "dvol": 85.0,
            "yield_curve": -0.5,
            "credit_trend": "above",
            "copper_trend": "below",
            "spx_trend": "above",
            "alt_season": -15.0,
            "dispersion": 8.0,
            "vwap_dist_pct": 12.0,
        },
        2: {
            "side": "short",
            "taker_ratio": 1.5,
            "top_trader_ratio": 1.1,
            "dvol": 40.0,
            "yield_curve": 1.5,
            "credit_trend": "below",
            "copper_trend": "above",
            "spx_trend": "below",
            "alt_season": 15.0,
            "dispersion": 25.0,
            "vwap_dist_pct": -12.0,
        },
        3: {
            "side": "long",
            "taker_ratio": 1.0,
            "top_trader_ratio": 1.5,
            "dvol": 55.0,
            "yield_curve": 0.5,
            "credit_trend": "above",
            "copper_trend": "above",
            "spx_trend": "above",
            "alt_season": 0.0,
            "dispersion": 15.0,
            "vwap_dist_pct": 0.0,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["taker_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["top_trader_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["dvol_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["curve_bucket"]["buckets"]} == {"inverted", "flat", "steep"}
    assert {bucket["key"] for bucket in groups["credit_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["copper_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["spx_trend_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["alt_season_bucket"]["buckets"]} == {"btc season", "flat", "alt season"}
    assert {bucket["key"] for bucket in groups["dispersion_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["vwap_bucket"]["buckets"]} == {"below", "near", "above"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "taker_mode": "confirm", "taker_min": 1.0}) == "taker_flow"
    assert agent.family_of({**base, "top_trader_mode": "longs_below", "top_trader_level": 2.0}) == "top_trader"
    assert agent.family_of({**base, "dvol_max": 70.0}) == "dvol"
    assert agent.family_of({**base, "curve_mode": "all_above", "curve_min": 0.0}) == "yield_curve"
    assert agent.family_of({**base, "credit_mode": "all_above", "credit_days": 50}) == "credit"
    assert agent.family_of({**base, "copper_mode": "all_above", "copper_days": 50}) == "copper_gold"
    assert agent.family_of({**base, "spx_mode": "all_above", "spx_days": 200}) == "spx_trend"
    assert agent.family_of({**base, "alt_mode": "above", "alt_min": 0.0, "alt_days": 50}) == "alt_season"
    assert agent.family_of({**base, "dispersion_mode": "above", "dispersion_min": 15.0, "dispersion_days": 30}) == "dispersion"
    assert agent.family_of({**base, "vwap_max": 10.0, "vwap_bars": 120}) == "vwap"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_taker,
        agent.rule_top_trader,
        agent.rule_dvol,
        agent.rule_yield_curve,
        agent.rule_credit,
        agent.rule_copper_gold,
        agent.rule_spx_trend,
        agent.rule_alt_season,
        agent.rule_dispersion,
        agent.rule_vwap,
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
            "taker_bucket": {"label": "taker buy/sell ratio", "buckets": [_bucket("low")]},
            "top_trader_bucket": {"label": "top trader long/short ratio", "buckets": [_bucket("high")]},
            "dvol_bucket": {"label": "BTC implied volatility", "buckets": [_bucket("high")]},
            "curve_bucket": {"label": "10-year minus 3-month yield", "buckets": [_bucket("inverted")]},
            "credit_bucket": {"label": "credit HYG/LQD vs SMA50", "buckets": [_bucket("below")]},
            "copper_bucket": {"label": "copper/gold vs SMA50", "buckets": [_bucket("below")]},
            "spx_trend_bucket": {"label": "S&P 500 vs SMA200", "buckets": [_bucket("below")]},
            "alt_season_bucket": {"label": "alt/BTC 50-day", "buckets": [_bucket("btc season")]},
            "dispersion_bucket": {"label": "30-day dispersion", "buckets": [_bucket("low")]},
            "vwap_bucket": {"label": "close vs 20-day VWAP", "buckets": [_bucket("above")]},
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
        "taker_flow",
        "top_trader",
        "dvol",
        "yield_curve",
        "credit",
        "copper_gold",
        "spx_trend",
        "alt_season",
        "dispersion",
        "vwap",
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


def test_prior_trials_counts_the_0_11_0_round() -> None:
    assert gate.PRIOR_TRIALS == 198
    assert agent.MAX_PROPOSALS == 4


# --- round 0.12.0 report ----------------------------------------------------


def test_round_1200_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.12.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.12.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.12.0-report"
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
    assert report["memory"]["seeded"] == 87
    assert report["memory"]["prior_trials"] == 137
    assert report["memory"]["rounds"] == [
        "0.3.9",
        "0.4.0",
        "0.5.0",
        "0.6.0",
        "0.7.0",
        "0.8.0",
        "0.9.0",
        "0.10.0",
        "0.11.0",
    ]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/TAKER_RATIO_1d.csv" in report["data_sha256"]
    assert "macro/TOP_TRADER_1d.csv" in report["data_sha256"]
    assert "macro/DVOL_1d.csv" in report["data_sha256"]
    assert "macro/YIELD_CURVE_1d.csv" in report["data_sha256"]
    assert "macro/CREDIT_1d.csv" in report["data_sha256"]
    assert "macro/COPPER_GOLD_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 10
    families = {item["family"] for item in report["proposals"]}
    assert {
        "taker_flow",
        "top_trader",
        "dvol",
        "yield_curve",
        "credit",
        "copper_gold",
        "spx_trend",
        "alt_season",
        "dispersion",
        "vwap",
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
    note = (ROOT / "docs" / "research" / "round-0.12.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.12.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
