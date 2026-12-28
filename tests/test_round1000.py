"""Round 0.10.0 tests: wick, RSI divergence, correlations, relative volume, liquidity, funding and open interest, session."""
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
from server.strategy.indicators import dollar_volume_millions, rsi_divergence, volume_rank
from server.strategy.regime import daily_correlation

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1, start: datetime = T0) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * index), o=c, h=c + width, l=c - width, c=c, v=1.0)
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


def _rich(bars: list[Bar], count: int = 25, volume: float = 10000.0) -> list[Bar]:
    return bars[:-count] + [
        Bar(t=bar.t, o=bar.o, h=bar.h, l=bar.l, c=bar.c, v=volume) for bar in bars[-count:]
    ]


def _inverse(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=bar.t, o=10000.0 / bar.o, h=10000.0 / bar.l, l=10000.0 / bar.h, c=10000.0 / bar.c, v=bar.v)
        for bar in bars
    ]


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _divergence_bars() -> list[Bar]:
    """A long rise, a pullback and a lower-RSI new high on the last bar."""
    closes = [100.0 + index * 0.2 for index in range(240)]
    peak = closes[-1]
    closes += [peak - 1.0 * step for step in range(1, 11)]
    low = closes[-1]
    closes += [low + 2.0, low + 4.0, low + 6.0, low + 8.0, low + 11.0]
    return _bars(closes)


# --- indicator helpers ------------------------------------------------------


def test_rsi_divergence_reads_the_gap_at_a_new_extreme() -> None:
    bars = _divergence_bars()
    div = rsi_divergence(bars, 14, 20)
    assert div is not None
    kind, gap = div
    assert kind == "high"
    assert gap < -10.0
    assert rsi_divergence(bars, 14, 5) is not None
    assert rsi_divergence(bars[:20], 14, 20) is None
    assert rsi_divergence(bars, 14, 0) is None
    calm = _bars([100.0] * 60)
    assert rsi_divergence(calm, 14, 20) is None


def test_volume_rank_and_dollar_volume_read_the_window() -> None:
    bars = _bars([100.0] * 60)
    assert volume_rank(bars, 50) == pytest.approx(100.0)
    quiet = _replace_last(bars, v=0.5)
    assert volume_rank(quiet, 50) == pytest.approx(2.0)
    assert volume_rank(bars[:10], 50) is None
    rich = _rich(bars)
    assert dollar_volume_millions(rich, 50) > 0.5
    assert dollar_volume_millions(bars, 50) == pytest.approx(0.0001)
    assert dollar_volume_millions(bars[:10], 50) is None


def test_daily_correlation_matches_the_daily_returns() -> None:
    up = _bars([100.0 + index * 0.5 for index in range(260)])
    down = _inverse(up)
    when = up[-1].t
    assert daily_correlation(up, up, when, 30) == pytest.approx(1.0, abs=0.05)
    assert daily_correlation(up, down, when, 30) == pytest.approx(-1.0, abs=0.05)
    assert daily_correlation(up, None, when, 30) is None
    assert daily_correlation(up[:10], up[:10], up[9].t, 30) is None


# --- strategy filters -------------------------------------------------------


def test_wick_filter_blocks_a_long_rejection_wick() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    plain = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert plain.evaluate(_md(market)).signal is not None
    clean = _replace_last(bars, o=230.0, h=240.0, l=229.5, c=239.0)
    cap = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "wick_max": 50.0})
    assert cap.evaluate(_md({"PRIMARY": clean})).signal is not None
    rejected = _replace_last(bars, o=230.0, h=245.0, l=229.0, c=236.0)
    out = cap.evaluate(_md({"PRIMARY": rejected}))
    assert out.signal is None
    assert "wick against the trade" in _blocked(out)
    loose = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "wick_max": 70.0})
    assert loose.evaluate(_md({"PRIMARY": rejected})).signal is not None


def test_rsi_divergence_filter_blocks_a_bearish_divergence() -> None:
    bars = _divergence_bars()
    market = {"PRIMARY": bars}
    plain = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert plain.evaluate(_md(market)).signal is not None
    div = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "rsi_div_bars": 20})
    out = div.evaluate(_md(market))
    assert out.signal is None
    assert "bearish RSI divergence" in _blocked(out)
    strict = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "rsi_div_bars": 20, "rsi_div_min": 80.0}
    )
    assert strict.evaluate(_md(market)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short = div.evaluate(_md({"PRIMARY": short_bars}))
    assert short.signal is None
    assert "bullish RSI divergence" in _blocked(short)


def test_btc_correlation_filter_blocks_a_copy_of_btc() -> None:
    bars = _breakout()
    btc = _bars([bar.c for bar in bars])
    market = {"PRIMARY": bars, "BTC": btc}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "btc_corr_days": 30, "btc_corr_max": 0.8}
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "BTC correlation" in _blocked(out)
    falling = _inverse(btc)
    assert cap.evaluate(_md({"PRIMARY": bars, "BTC": falling})).signal is not None
    assert cap.evaluate(_md({"PRIMARY": bars})).signal is not None
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "btc_corr_days": 30, "btc_corr_min": 0.8}
    )
    out = floor.evaluate(_md({"PRIMARY": bars, "BTC": falling}))
    assert out.signal is None
    assert "BTC correlation" in _blocked(out)


def test_eth_btc_correlation_filter_blocks_a_market_moving_as_one() -> None:
    bars = _breakout()
    btc = _bars([bar.c for bar in bars])
    eth = _bars([bar.c * 0.5 for bar in bars])
    market = {"PRIMARY": bars, "BTC": btc, "ETH": eth}
    cap = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "eth_btc_corr_days": 30,
            "eth_btc_corr_max": 0.8,
        }
    )
    out = cap.evaluate(_md(market))
    assert out.signal is None
    assert "BTC/ETH correlation" in _blocked(out)
    apart = _inverse(eth)
    assert cap.evaluate(_md({"PRIMARY": bars, "BTC": btc, "ETH": apart})).signal is not None
    assert cap.evaluate(_md({"PRIMARY": bars, "BTC": btc})).signal is not None
    floor = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "eth_btc_corr_days": 30,
            "eth_btc_corr_min": 0.8,
        }
    )
    out = floor.evaluate(_md({"PRIMARY": bars, "BTC": btc, "ETH": apart}))
    assert out.signal is None
    assert "BTC/ETH correlation" in _blocked(out)


def test_relative_volume_filter_blocks_quiet_and_spike_bars() -> None:
    bars = _breakout()
    quiet = _replace_last(bars, v=0.5)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vol_rank_bars": 200, "vol_rank_min": 50.0}
    )
    out = floor.evaluate(_md({"PRIMARY": quiet}))
    assert out.signal is None
    assert "volume percentile" in _blocked(out)
    assert floor.evaluate(_md({"PRIMARY": bars})).signal is not None
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vol_rank_bars": 200, "vol_rank_max": 50.0}
    )
    out = cap.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "volume percentile" in _blocked(out)
    assert cap.evaluate(_md({"PRIMARY": quiet})).signal is not None


def test_liquidity_filter_blocks_thin_markets() -> None:
    bars = _breakout()
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "dollar_vol_bars": 50, "dollar_vol_min": 1.0}
    )
    out = floor.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "median dollar volume" in _blocked(out)
    deep = _rich(bars)
    assert floor.evaluate(_md({"PRIMARY": deep})).signal is not None


def test_funding_and_open_interest_filter_blocks_the_crowded_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    oi = [(T0 + timedelta(days=index), 100.0 * (1.05**index)) for index in range(400)]
    combo = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "funding_oi_bps": 3.0,
            "funding_oi_change": 2.0,
        }
    )
    out = combo.evaluate(_md(market, macro={"BTC_OI": oi}, funding_bps=5.0))
    assert out.signal is None
    assert "crowded the long side" in _blocked(out)
    assert combo.evaluate(_md(market, macro={"BTC_OI": oi}, funding_bps=1.0)).signal is not None
    assert combo.evaluate(_md(market, funding_bps=5.0)).signal is not None
    flat = [(T0 + timedelta(days=index), 100.0) for index in range(400)]
    assert combo.evaluate(_md(market, macro={"BTC_OI": flat}, funding_bps=5.0)).signal is not None
    short_bars = _bars([500.0 - bar.c for bar in bars])
    short = combo.evaluate(_md({"PRIMARY": short_bars}, macro={"BTC_OI": oi}, funding_bps=-5.0))
    assert short.signal is None
    assert "crowded the short side" in _blocked(short)


def test_session_allow_lists_block_entries_outside_the_hours_and_days() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    fill_hour = (bars[-1].t + timedelta(hours=4)).hour
    fill_day = (bars[-1].t + timedelta(hours=4)).weekday()
    assert fill_hour == 8
    assert fill_day == 4
    hours = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "entry_hours": [fill_hour]}
    )
    assert hours.evaluate(_md(market)).signal is not None
    other = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "entry_hours": [16, 20]})
    out = other.evaluate(_md(market))
    assert out.signal is None
    assert "outside the allowed hours" in _blocked(out)
    days = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "entry_weekdays": [fill_day]}
    )
    assert days.evaluate(_md(market)).signal is not None
    weekend = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "entry_weekdays": [5, 6]}
    )
    out = weekend.evaluate(_md(market))
    assert out.signal is None
    assert "outside the allowed days" in _blocked(out)


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    rsi_div = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "rsi_div_bars": 20}
    )
    assert rsi_div.warmup_requirements().bars["*"] >= 38
    btc = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "btc_corr_days": 30, "btc_corr_max": 0.8}
    )
    assert btc.warmup_requirements().bars["*"] >= 194
    eth_btc = ChannelTrendStrategy(
        {
            "channel": 30,
            "atr_period": 14,
            "filter": 10,
            "eth_btc_corr_days": 30,
            "eth_btc_corr_max": 0.8,
        }
    )
    assert eth_btc.warmup_requirements().bars["*"] >= 194
    vol_rank = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "vol_rank_bars": 200, "vol_rank_min": 50}
    )
    assert vol_rank.warmup_requirements().bars["*"] >= 202
    liquidity = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "dollar_vol_bars": 50, "dollar_vol_min": 1.0}
    )
    assert liquidity.warmup_requirements().bars["*"] >= 52
    wick = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200, "wick_max": 50})
    assert wick.warmup_requirements().bars["*"] == 202


# --- journal features and attribution ---------------------------------------


def test_journal_features_carry_the_new_families() -> None:
    bars = _rich(_replace_last(_breakout(), o=230.0, h=240.0, l=229.5, c=239.0))
    btc = _bars([bar.c for bar in bars])
    eth = _bars([bar.c * 0.5 for bar in bars])
    when = bars[-1].t
    trade = {
        "symbol": "PRIMARY",
        "side": "long",
        "opened_ts": when,
        "closed_ts": when + timedelta(hours=8),
        "entry_price": 239.0,
        "exit_price": 245.0,
        "stop_price": 230.0,
        "r_multiple": 1.0,
        "pnl_net": 10.0,
        "exit_reason": "target",
    }
    row = jf.closed_features(
        trade,
        bars=bars,
        btc_bars=btc,
        market_bars={"BTC": btc, "ETH": eth},
    )
    assert row["upper_wick_pct"] == pytest.approx(9.5, abs=0.2)
    assert row["lower_wick_pct"] == pytest.approx(4.8, abs=0.2)
    assert row["volume_rank"] == pytest.approx(100.0)
    assert row["dollar_volume_m"] > 1.0
    assert row["btc_corr_30d"] == pytest.approx(1.0, abs=0.05)
    assert row["eth_btc_corr_30d"] == pytest.approx(1.0, abs=0.05)
    div_bars = _divergence_bars()
    div_trade = {**trade, "opened_ts": div_bars[-1].t, "closed_ts": div_bars[-1].t + timedelta(hours=8)}
    div_row = jf.closed_features(div_trade, bars=div_bars)
    assert div_row["rsi_div_kind"] == "high"
    assert div_row["rsi_div_gap"] is not None and div_row["rsi_div_gap"] < -10.0
    plain = jf.closed_features(trade, bars=bars)
    assert plain["btc_corr_30d"] is None
    assert plain["eth_btc_corr_30d"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("wick against the trade 60% of the bar range above 50%") == "strategy_filter_wick"
    assert jf.filter_code("bearish RSI divergence -20.0 points at the new high") == "strategy_filter_rsi_divergence"
    assert jf.filter_code("BTC correlation 0.90 above 0.8") == "strategy_filter_btc_corr"
    assert jf.filter_code("BTC/ETH correlation 0.90 above 0.8") == "strategy_filter_eth_btc_corr"
    assert jf.filter_code("volume percentile 20 below 50") == "strategy_filter_volume_rank"
    assert jf.filter_code("median dollar volume 0.4M below 1M") == "strategy_filter_liquidity"
    assert jf.filter_code("funding 5.0 bps and open interest +3.0% crowded the long side") == "strategy_filter_funding"
    assert jf.filter_code("08:00 UTC entry outside the allowed hours") == "strategy_filter_hour_allow"
    assert jf.filter_code("Friday entry outside the allowed days") == "strategy_filter_weekday_allow"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "upper_wick_pct": 60.0,
            "lower_wick_pct": 5.0,
            "rsi_div_kind": "high",
            "rsi_div_gap": -20.0,
            "btc_corr_30d": 0.9,
            "eth_btc_corr_30d": 0.9,
            "volume_rank": 10.0,
            "dollar_volume_m": 0.4,
            "funding_bps": 5.0,
            "oi_change_24h": 3.0,
        },
        2: {
            "side": "short",
            "upper_wick_pct": 5.0,
            "lower_wick_pct": 10.0,
            "rsi_div_kind": "low",
            "rsi_div_gap": 15.0,
            "btc_corr_30d": 0.2,
            "eth_btc_corr_30d": 0.2,
            "volume_rank": 90.0,
            "dollar_volume_m": 5.0,
            "funding_bps": -5.0,
            "oi_change_24h": 3.0,
        },
        3: {
            "side": "long",
            "upper_wick_pct": 35.0,
            "lower_wick_pct": 10.0,
            "rsi_div_kind": None,
            "rsi_div_gap": None,
            "btc_corr_30d": 0.6,
            "eth_btc_corr_30d": 0.6,
            "volume_rank": 50.0,
            "dollar_volume_m": 50.0,
            "funding_bps": 0.5,
            "oi_change_24h": 0.5,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["wick_bucket"]["buckets"]} == {"small", "mid", "big"}
    assert {bucket["key"] for bucket in groups["rsi_div_bucket"]["buckets"]} == {"bearish", "bullish", "none"}
    assert {bucket["key"] for bucket in groups["btc_corr_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["eth_btc_corr_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["vol_rank_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {bucket["key"] for bucket in groups["dollar_vol_bucket"]["buckets"]} == {"thin", "mid", "deep"}
    assert {bucket["key"] for bucket in groups["funding_oi_bucket"]["buckets"]} == {
        "calm",
        "crowded long",
        "crowded short",
    }


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "wick_max": 50.0}) == "wick"
    assert agent.family_of({**base, "rsi_div_bars": 20}) == "rsi_divergence"
    assert agent.family_of({**base, "btc_corr_days": 30, "btc_corr_max": 0.8}) == "btc_corr"
    assert agent.family_of({**base, "eth_btc_corr_days": 30, "eth_btc_corr_max": 0.8}) == "eth_btc_corr"
    assert agent.family_of({**base, "vol_rank_bars": 200, "vol_rank_min": 50.0}) == "vol_rank"
    assert agent.family_of({**base, "dollar_vol_bars": 50, "dollar_vol_min": 1.0}) == "liquidity"
    assert agent.family_of({**base, "funding_oi_bps": 3.0, "funding_oi_change": 2.0}) == "funding_oi"
    assert agent.family_of({**base, "entry_hours": [16, 20]}) == "hour_allow"
    assert agent.family_of({**base, "entry_weekdays": [0, 1, 2, 3, 4]}) == "weekday_allow"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_wick,
        agent.rule_rsi_divergence,
        agent.rule_btc_corr,
        agent.rule_eth_btc_corr,
        agent.rule_vol_rank,
        agent.rule_liquidity,
        agent.rule_funding_oi,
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
            "wick_bucket": {"label": "wick against the trade", "buckets": [_bucket("big")]},
            "rsi_div_bucket": {"label": "RSI divergence", "buckets": [_bucket("bearish")]},
            "btc_corr_bucket": {"label": "BTC correlation 30d", "buckets": [_bucket("high")]},
            "eth_btc_corr_bucket": {"label": "BTC/ETH correlation 30d", "buckets": [_bucket("high")]},
            "vol_rank_bucket": {"label": "relative volume", "buckets": [_bucket("low")]},
            "dollar_vol_bucket": {"label": "dollar volume", "buckets": [_bucket("thin")]},
            "funding_oi_bucket": {"label": "funding and open interest", "buckets": [_bucket("crowded long")]},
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
        "wick",
        "rsi_divergence",
        "btc_corr",
        "eth_btc_corr",
        "vol_rank",
        "liquidity",
        "funding_oi",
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


def test_prior_trials_counts_the_0_9_0_round() -> None:
    assert gate.PRIOR_TRIALS == 282
    assert agent.MAX_PROPOSALS == 4


# --- round 0.10.0 report ----------------------------------------------------


def test_round_1000_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.10.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.10.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.10.0-report"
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
    assert report["memory"]["seeded"] == 71
    assert report["memory"]["prior_trials"] == 121
    assert report["memory"]["rounds"] == ["0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/SPX_1d.csv" in report["data_sha256"]
    assert "macro/BTC_OI_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 8
    families = {item["family"] for item in report["proposals"]}
    assert {
        "wick",
        "rsi_divergence",
        "btc_corr",
        "eth_btc_corr",
        "vol_rank",
        "liquidity",
        "funding_oi",
        "session",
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
    note = (ROOT / "docs" / "research" / "round-0.10.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.10.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
