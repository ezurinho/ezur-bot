"""Round 0.22.0 tests: Heikin-Ashi trend, Chande Kroll stop, zero-lag EMA slope, Laguerre RSI, volume oscillator, A/D line slope, the VTV/VUG, QQQ/SPX and HYG/LQD ratios, XBI, KRE and the presidential cycle."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from server import agent, agent_gate as gate, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    ad_line_slope,
    chande_kroll_stop,
    heikin_ashi_trend,
    laguerre_rsi,
    presidential_cycle_year,
    volume_oscillator,
    zlema_slope,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], opens: list[float] | None = None, width: float = 0.1, volumes: list[float] | None = None) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        open_ = opens[index] if opens is not None else (closes[index - 1] if index else close)
        out.append(
            Bar(
                t=T0 + timedelta(hours=4 * index),
                o=open_,
                h=max(open_, close) + width,
                l=min(open_, close) - width,
                c=close,
                v=volumes[index] if volumes is not None else 1.0,
            )
        )
    return out


def _trend(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    opens = [closes[0] - 0.2] + [closes[i - 1] for i in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _mirror(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=b.t, o=500.0 - b.o, h=500.0 - b.l, l=500.0 - b.h, c=500.0 - b.c, v=b.v) for b in bars
    ]


def _md(bars: dict[str, list[Bar]], primary: str = "PRIMARY", *, macro: dict | None = None) -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    context: dict = {"tick_size": 0.01}
    if macro is not None:
        context["macro"] = macro
    return MarketData(
        session=session,
        clock=bars[primary][-1].t,
        primary=primary,
        bars=bars,
        context=context,
    )


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _ending(values: list[float], when: datetime) -> list[tuple[datetime, float]]:
    start = when - timedelta(days=len(values) - 1)
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def test_heikin_ashi_trend_reads_the_colour() -> None:
    up = heikin_ashi_trend(_trend())
    down = heikin_ashi_trend(_mirror(_trend()))
    assert up == "up"
    assert down == "down"
    assert heikin_ashi_trend(_trend()[:1]) is None


def test_chande_kroll_stop_reads_the_trend() -> None:
    trend = _trend()
    stops = chande_kroll_stop(trend, 10, 10, 1.0)
    assert stops is not None
    long_stop, short_stop = stops
    assert long_stop < trend[-1].c
    assert short_stop < long_stop
    mirror = _mirror(trend)
    stops_down = chande_kroll_stop(mirror, 10, 10, 1.0)
    assert stops_down is not None
    assert stops_down[1] > mirror[-1].c
    assert chande_kroll_stop(trend[:10], 10, 10, 1.0) is None


def test_zlema_slope_reads_the_direction() -> None:
    up = zlema_slope(_trend(), 20)
    down = zlema_slope(_mirror(_trend()), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert zlema_slope(_trend()[:10], 20) is None


def test_laguerre_rsi_reads_the_trend() -> None:
    up = laguerre_rsi(_trend(), 0.5)
    down = laguerre_rsi(_mirror(_trend()), 0.5)
    assert up is not None and up > 0.9
    assert down is not None and down < 0.1
    assert laguerre_rsi(_trend()[:10], 0.5) is None


def test_volume_oscillator_reads_volume() -> None:
    rising = _bars([100.0] * 40, volumes=[1.0 + i * 0.2 for i in range(40)])
    falling = _bars([100.0] * 40, volumes=[9.0 - i * 0.2 for i in range(40)])
    up = volume_oscillator(rising, 5, 20)
    down = volume_oscillator(falling, 5, 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert volume_oscillator(rising[:5], 5, 20) is None


def test_ad_line_slope_reads_the_direction() -> None:
    up = ad_line_slope(_trend(), 20)
    down = ad_line_slope(_mirror(_trend()), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert ad_line_slope(_trend()[:5], 20) is None


def test_presidential_cycle_year_counts_the_term() -> None:
    assert presidential_cycle_year(datetime(2025, 6, 1, tzinfo=timezone.utc)) == 1
    assert presidential_cycle_year(datetime(2026, 6, 1, tzinfo=timezone.utc)) == 2
    assert presidential_cycle_year(datetime(2027, 6, 1, tzinfo=timezone.utc)) == 3
    assert presidential_cycle_year(datetime(2028, 6, 1, tzinfo=timezone.utc)) == 4
    assert presidential_cycle_year(datetime(2029, 6, 1, tzinfo=timezone.utc)) == 1


def test_ha_and_cks_filters_block_the_wrong_side() -> None:
    bounce = _bars([100.0] * 250 + [95.0, 100.2])
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 0})
    out = base.evaluate(_md({"PRIMARY": bounce}))
    assert out.signal is not None and out.signal.side == "long"
    assert heikin_ashi_trend(bounce) == "down"
    ha = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 0, "ha_mode": "confirm"})
    out = ha.evaluate(_md({"PRIMARY": bounce}))
    assert out.signal is None
    assert "Heikin-Ashi candle down against the long" in _blocked(out)
    trend = _trend()
    assert ha.evaluate(_md({"PRIMARY": trend})).signal is not None
    wick = _bars([100 + i * 0.5 for i in range(259)] + [100 + 258 * 0.5 + 0.6])
    last = wick[-1]
    wick[-1] = Bar(t=last.t, o=last.o, h=last.c + 1.0, l=last.c - 0.1, c=last.c, v=1.0)
    assert base.evaluate(_md({"PRIMARY": wick})).signal is not None
    cks = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 0, "cks_mode": "confirm", "cks_bars": 10, "cks_atr": 10, "cks_mult": 1.0}
    )
    out = cks.evaluate(_md({"PRIMARY": wick}))
    assert out.signal is None
    assert "Chande Kroll long stop" in _blocked(out)
    assert cks.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_zlema_and_laguerre_filters_block_extremes() -> None:
    trend = _trend()
    zlema = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "zlema_mode": "above", "zlema_bars": 20, "zlema_min": 100.0}
    )
    out = zlema.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "ZLEMA slope" in _blocked(out)
    ok = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "zlema_mode": "above", "zlema_bars": 20, "zlema_min": 0.0}
    )
    assert ok.evaluate(_md({"PRIMARY": trend})).signal is not None
    laguerre = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "laguerre_mode": "below", "laguerre_gamma": 0.5, "laguerre_min": 0.0}
    )
    out = laguerre.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Laguerre RSI" in _blocked(out)


def test_vol_osc_and_ad_filters_block_extremes() -> None:
    trend = _trend()
    vol = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "vol_osc_mode": "above",
            "vol_osc_short": 5,
            "vol_osc_long": 20,
            "vol_osc_min": 100.0,
        }
    )
    out = vol.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Volume oscillator" in _blocked(out)
    ad = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "ad_mode": "above", "ad_bars": 20, "ad_min": 100.0}
    )
    out = ad.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "A/D line slope" in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    pairs = (
        ("value_growth", "VTV", "VUG", "Value/growth"),
        ("nasdaq", "QQQ", "SPX", "Nasdaq/SPX"),
        ("credit_ratio", "HYG", "LQD", "Credit risk ratio"),
    )
    for key, first, second, label in pairs:
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={first: falling, second: rising}))
        assert out.signal is None
        assert f"{label} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={first: rising, second: falling})).signal is not None
    for name, key in (("XBI", "xbi"), ("KRE", "kre")):
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={name: falling}))
        assert out.signal is None
        assert f"{name} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={name: rising})).signal is not None


def test_presidential_filter_blocks_the_year() -> None:
    bars = _trend()
    year = presidential_cycle_year(bars[-1].t)
    assert year == 2
    only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "presidential_mode": "only", "presidential_year": 1}
    )
    out = only.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "presidential year 2 outside the window" in _blocked(out)
    skip = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "presidential_mode": "skip", "presidential_year": 2}
    )
    out = skip.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "presidential year 2 skipped" in _blocked(out)
    ok_skip = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "presidential_mode": "skip", "presidential_year": 1}
    )
    assert ok_skip.evaluate(_md({"PRIMARY": bars})).signal is not None
    ok_only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "presidential_mode": "only", "presidential_year": 2}
    )
    assert ok_only.evaluate(_md({"PRIMARY": bars})).signal is not None


def test_journal_features_carry_the_new_families() -> None:
    bars = [Bar(t=T0 + timedelta(hours=4 * i), o=100.0, h=100.5, l=99.5, c=100.0 + i * 0.01, v=1.0) for i in range(2200)]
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
        name: _ending([80.0 + index * 0.2 for index in range(120)], when)
        for name in ("VTV", "VUG", "QQQ", "SPX", "HYG", "LQD", "XBI", "KRE")
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("value_growth_trend", "nasdaq_trend", "credit_ratio_trend", "xbi_trend", "kre_trend"):
        assert row[key] == "above"
    assert row["presidential_year"] == 3
    snapshot = jf.indicator_snapshot(bars, when)
    for key in ("ha_trend", "cks_state", "zlema_slope", "laguerre_rsi", "vol_osc", "ad_slope"):
        assert key in snapshot


def test_filter_codes_and_catalog() -> None:
    assert jf.filter_code("Heikin-Ashi candle down against the long") == "strategy_filter_ha"
    assert jf.filter_code("Close 229.60 below the Chande Kroll long stop 229.81") == "strategy_filter_cks"
    assert jf.filter_code("ZLEMA slope 1.000% below 0%") == "strategy_filter_zlema"
    assert jf.filter_code("Laguerre RSI 1.00 above 0") == "strategy_filter_laguerre"
    assert jf.filter_code("Volume oscillator 0.0% below 100%") == "strategy_filter_vol_osc"
    assert jf.filter_code("A/D line slope 33.3% below 100%") == "strategy_filter_ad"
    assert jf.filter_code("Value/growth below its SMA(50)") == "strategy_filter_value_growth"
    assert jf.filter_code("Nasdaq/SPX below its SMA(50)") == "strategy_filter_nasdaq"
    assert jf.filter_code("Credit risk ratio below its SMA(50)") == "strategy_filter_credit_ratio"
    assert jf.filter_code("XBI below its SMA(50)") == "strategy_filter_xbi"
    assert jf.filter_code("KRE below its SMA(50)") == "strategy_filter_kre"
    assert jf.filter_code("presidential year 2 skipped") == "strategy_filter_presidential"
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "ha_mode": "confirm"}) == "ha"
    assert agent.family_of({**base, "cks_mode": "confirm"}) == "cks"
    assert agent.family_of({**base, "zlema_mode": "above"}) == "zlema"
    assert agent.family_of({**base, "laguerre_mode": "above"}) == "laguerre"
    assert agent.family_of({**base, "vol_osc_mode": "above"}) == "vol_osc"
    assert agent.family_of({**base, "ad_mode": "above"}) == "ad"
    assert agent.family_of({**base, "value_growth_mode": "all_above"}) == "value_growth"
    assert agent.family_of({**base, "nasdaq_mode": "all_above"}) == "nasdaq"
    assert agent.family_of({**base, "credit_ratio_mode": "all_above"}) == "credit_ratio"
    assert agent.family_of({**base, "xbi_mode": "all_above"}) == "xbi"
    assert agent.family_of({**base, "kre_mode": "all_above"}) == "kre"
    assert agent.family_of({**base, "presidential_mode": "skip"}) == "presidential"
    assert gate.PRIOR_TRIALS == 282


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_ha,
        agent.rule_cks,
        agent.rule_zlema,
        agent.rule_laguerre,
        agent.rule_vol_osc,
        agent.rule_ad,
        agent.rule_value_growth,
        agent.rule_nasdaq,
        agent.rule_credit_ratio,
        agent.rule_xbi,
        agent.rule_kre,
        agent.rule_presidential,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_research_history_lists_the_rounds() -> None:
    from server.research_lab import research_history

    history = research_history()
    assert history["available"] is True
    assert history["count"] == len(history["rounds"])
    assert history["count"] >= 15
    rounds = {item["round"]: item for item in history["rounds"]}
    assert "0.20.0" in rounds
    latest = rounds["0.20.0"]
    assert latest["tested"] == 12
    assert latest["passed"] == 0
    assert latest["ship"] is False
    assert latest["best"]["family"] == "impulse"
    assert latest["best"]["cagr7"] > 0
    assert latest["baseline_cagr7"] > 0
    assert history["best_family"] is not None
    assert history["tested"] == sum(item["tested"] for item in history["rounds"])
    assert history["passed"] == sum(item["passed"] for item in history["rounds"])


def test_round_2200_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.22.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.22.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.22.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["prior_trials"] == 258
    assert report["memory"]["seeded"] >= 136
    for name in ("VTV_1d.csv", "VUG_1d.csv", "QQQ_1d.csv", "XBI_1d.csv", "KRE_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 13
    assert {item["source"] for item in report["proposals"]} == {"agent", "probe"}
    assert sum(1 for item in report["proposals"] if item["source"] == "agent") == 1
    assert sum(1 for item in report["proposals"] if item["source"] == "probe") == 12
    for item in report["proposals"]:
        assert item["signature"] and item["why"] and item["expected"]["statement"]
        result = item["result"]
        assert isinstance(result["passes"], bool)
        if not result["passes"]:
            assert result["failed"]
    decision = report["decision"]
    assert isinstance(decision["ship"], bool)
    if not decision["ship"]:
        assert decision["name"] == "baseline"
        assert decision["promoted_version"] is None
    note = (ROOT / "docs" / "research" / "round-0.22.0.md").read_text(encoding="utf-8")
    assert f"Ship: {decision['ship']}" in note
    assert report["preregistration_sha256"] in note
