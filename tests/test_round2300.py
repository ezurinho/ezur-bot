"""Round 0.23.0 tests: classic pivot points, opening range, NVI and PVI slopes, monthly anchored VWAP, Darvas box, XLC/SPX, XLI/SPX, XLB/SPX, IBIT, VNQ/SPX and the moon phase."""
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
    anchored_vwap,
    darvas_box,
    moon_phase,
    moon_window,
    nvi_slope,
    first_bar_range,
    pivot_levels,
    pvi_slope,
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


def test_pivot_levels_read_the_previous_day() -> None:
    bars = _trend()
    levels = pivot_levels(bars)
    assert levels is not None
    pivot, r1, s1 = levels
    last_day = bars[-1].t.date()
    day_bars = [bar for bar in bars if bar.t.date() < last_day]
    prev_day = day_bars[-1].t.date()
    prev = [bar for bar in day_bars if bar.t.date() == prev_day]
    high = max(bar.h for bar in prev)
    low = min(bar.l for bar in prev)
    close = prev[-1].c
    assert pivot == (high + low + close) / 3
    assert r1 == 2 * pivot - low
    assert s1 == 2 * pivot - high
    assert r1 > pivot > s1
    assert pivot_levels(bars[:1]) is None


def test_first_bar_range_reads_the_first_bar_of_the_day() -> None:
    bars = _trend()
    opening = first_bar_range(bars)
    assert opening is not None
    high, low = opening
    assert high > low
    last_day = bars[-1].t.date()
    first = next(bar for bar in bars if bar.t.date() == last_day)
    assert high == first.h and low == first.l
    assert first_bar_range([]) is None


def test_nvi_and_pvi_read_the_volume() -> None:
    closes = [100 + i * 0.5 for i in range(40)]
    rising = _bars(closes, volumes=[1.0 + i * 0.1 for i in range(40)])
    falling = _bars(closes, volumes=[5.0 - i * 0.1 for i in range(40)])
    assert pvi_slope(rising, 20) is not None and pvi_slope(rising, 20) > 0
    assert nvi_slope(rising, 20) == 0.0
    assert nvi_slope(falling, 20) is not None and nvi_slope(falling, 20) > 0
    assert pvi_slope(falling, 20) == 0.0
    assert nvi_slope(rising[:5], 20) is None
    assert pvi_slope(rising[:5], 20) is None


def test_anchored_vwap_reads_the_month() -> None:
    bars = _trend()
    value = anchored_vwap(bars)
    assert value is not None
    month_bars = [bar for bar in bars if (bar.t.year, bar.t.month) == (bars[-1].t.year, bars[-1].t.month)]
    assert min(bar.l for bar in month_bars) <= value <= max(bar.h for bar in month_bars)
    assert anchored_vwap([]) is None


def test_darvas_box_reads_the_range() -> None:
    bars = _trend()
    box = darvas_box(bars, 20)
    assert box is not None
    high, low = box
    window = bars[-21:-1]
    assert high == max(bar.h for bar in window)
    assert low == min(bar.l for bar in window)
    assert darvas_box(bars[:5], 20) is None


def test_moon_phase_counts_the_cycle() -> None:
    reference = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    assert abs(moon_phase(reference)) < 1e-6
    half = reference + timedelta(days=29.530588853 / 2)
    assert abs(moon_phase(half) - 0.5) < 1e-3
    assert moon_window(reference, "new", 2) is True
    assert moon_window(reference, "full", 2) is False
    assert moon_window(half, "full", 2) is True
    assert moon_window(reference + timedelta(days=7.4), "new", 2) is False


def test_pivot_and_orb_filters_block_the_wrong_side() -> None:
    trend = _trend()
    base = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert base.evaluate(_md({"PRIMARY": trend})).signal is not None
    pivot = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "pivot_mode": "below", "pivot_level": "p"}
    )
    out = pivot.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above the pivot pivot" in _blocked(out)
    ok_pivot = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "pivot_mode": "above", "pivot_level": "p"}
    )
    assert ok_pivot.evaluate(_md({"PRIMARY": trend})).signal is not None
    orb = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "orb_mode": "below"})
    out = orb.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above the opening range low" in _blocked(out)
    ok_orb = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "orb_mode": "above"})
    assert ok_orb.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_nvi_and_pvi_filters_block_extremes() -> None:
    trend = _trend()
    nvi = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "nvi_mode": "above", "nvi_bars": 20, "nvi_min": 100.0}
    )
    out = nvi.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "NVI slope" in _blocked(out)
    pvi = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "pvi_mode": "above", "pvi_bars": 20, "pvi_min": 100.0}
    )
    out = pvi.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "PVI slope" in _blocked(out)


def test_avwap_and_darvas_filters_block_extremes() -> None:
    trend = _trend()
    avwap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "avwap_mode": "above", "avwap_min": 100.0}
    )
    out = avwap.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "monthly anchored VWAP" in _blocked(out)
    ok_avwap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "avwap_mode": "above", "avwap_min": 0.0}
    )
    assert ok_avwap.evaluate(_md({"PRIMARY": trend})).signal is not None
    darvas = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "darvas_mode": "below", "darvas_bars": 20}
    )
    out = darvas.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above the Darvas box low" in _blocked(out)
    ok_darvas = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "darvas_mode": "above", "darvas_bars": 20}
    )
    assert ok_darvas.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_moon_filter_blocks_the_window() -> None:
    trend = _trend()
    when = trend[-1].t
    inside = moon_window(when, "new", 2)
    only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "moon_mode": "only", "moon_phase": "new", "moon_days": 2}
    )
    skip = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "moon_mode": "skip", "moon_phase": "new", "moon_days": 2}
    )
    if inside:
        out = skip.evaluate(_md({"PRIMARY": trend}))
        assert out.signal is None
        assert "new moon window skipped" in _blocked(out)
        assert only.evaluate(_md({"PRIMARY": trend})).signal is not None
    else:
        out = only.evaluate(_md({"PRIMARY": trend}))
        assert out.signal is None
        assert "outside the new moon window" in _blocked(out)
        assert skip.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    pairs = (
        ("xlc", "XLC", "XLC/SPX"),
        ("xli", "XLI", "XLI/SPX"),
        ("xlb", "XLB", "XLB/SPX"),
        ("vnq", "VNQ", "VNQ/SPX"),
    )
    for key, first, label in pairs:
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={first: falling, "SPX": rising}))
        assert out.signal is None
        assert f"{label} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={first: rising, "SPX": falling})).signal is not None
    ibit = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "ibit_mode": "all_above", "ibit_days": 50}
    )
    out = ibit.evaluate(_md(market, macro={"IBIT": falling}))
    assert out.signal is None
    assert "IBIT below its SMA(50)" in _blocked(out)
    assert ibit.evaluate(_md(market, macro={"IBIT": rising})).signal is not None


def test_journal_features_carry_the_new_families() -> None:
    bars = [Bar(t=T0 + timedelta(hours=4 * i), o=100.0, h=100.5, l=99.5, c=100.0 + i * 0.01, v=1.0 + (i % 7) * 0.1) for i in range(2200)]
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
        for name in ("XLC", "XLI", "XLB", "IBIT", "VNQ", "SPX")
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("xlc_trend", "xli_trend", "xlb_trend", "ibit_trend", "vnq_trend"):
        assert row[key] == "above"
    assert 0.0 <= row["moon_phase"] <= 1.0
    snapshot = jf.indicator_snapshot(bars, when)
    for key in ("pivot_state", "orb_state", "nvi_slope", "pvi_slope", "avwap_dist", "darvas_state"):
        assert key in snapshot


def test_filter_codes_and_catalog() -> None:
    assert jf.filter_code("Close 234.50 above the pivot pivot 227.50") == "strategy_filter_pivot"
    assert jf.filter_code("Close 234.50 above the opening range low 228.40") == "strategy_filter_orb"
    assert jf.filter_code("NVI slope 0.000% below 100%") == "strategy_filter_nvi"
    assert jf.filter_code("PVI slope 0.000% below 100%") == "strategy_filter_pvi"
    assert jf.filter_code("Close 10.00% below the monthly anchored VWAP") == "strategy_filter_avwap"
    assert jf.filter_code("Close 234.50 above the Darvas box low 225.40") == "strategy_filter_darvas"
    assert jf.filter_code("new moon window skipped") == "strategy_filter_moon"
    assert jf.filter_code("XLC/SPX below its SMA(50)") == "strategy_filter_xlc"
    assert jf.filter_code("XLI/SPX below its SMA(50)") == "strategy_filter_xli"
    assert jf.filter_code("XLB/SPX below its SMA(50)") == "strategy_filter_xlb"
    assert jf.filter_code("IBIT below its SMA(50)") == "strategy_filter_ibit"
    assert jf.filter_code("VNQ/SPX below its SMA(50)") == "strategy_filter_vnq"
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "pivot_mode": "above"}) == "pivot"
    assert agent.family_of({**base, "orb_mode": "above"}) == "orb"
    assert agent.family_of({**base, "nvi_mode": "above"}) == "nvi"
    assert agent.family_of({**base, "pvi_mode": "above"}) == "pvi"
    assert agent.family_of({**base, "avwap_mode": "above"}) == "avwap"
    assert agent.family_of({**base, "darvas_mode": "above"}) == "darvas"
    assert agent.family_of({**base, "moon_mode": "skip"}) == "moon"
    assert agent.family_of({**base, "xlc_mode": "all_above"}) == "xlc"
    assert agent.family_of({**base, "xli_mode": "all_above"}) == "xli"
    assert agent.family_of({**base, "xlb_mode": "all_above"}) == "xlb"
    assert agent.family_of({**base, "ibit_mode": "all_above"}) == "ibit"
    assert agent.family_of({**base, "vnq_mode": "all_above"}) == "vnq"
    assert gate.PRIOR_TRIALS == 270


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_pivot,
        agent.rule_orb,
        agent.rule_nvi,
        agent.rule_pvi,
        agent.rule_avwap,
        agent.rule_darvas,
        agent.rule_moon,
        agent.rule_xlc,
        agent.rule_xli,
        agent.rule_xlb,
        agent.rule_ibit,
        agent.rule_vnq,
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
    assert rounds["0.20.0"]["best"]["family"] == "impulse"
    assert history["tested"] == sum(item["tested"] for item in history["rounds"])


def test_round_2300_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.23.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.23.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.23.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["prior_trials"] == 270
    assert report["memory"]["seeded"] >= 136
    for name in ("XLC_1d.csv", "XLI_1d.csv", "XLB_1d.csv", "IBIT_1d.csv", "VNQ_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 12
    assert {item["source"] for item in report["proposals"]} == {"probe"}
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
    note = (ROOT / "docs" / "research" / "round-0.23.0.md").read_text(encoding="utf-8")
    assert f"Ship: {decision['ship']}" in note
    assert report["preregistration_sha256"] in note
