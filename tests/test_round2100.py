"""Round 0.21.0 tests: Hull moving average, Arnaud Legoux moving average, Chande momentum, Yang-Zhang volatility ratio, variance ratio, McGinley dynamic, the XLY/XLP, XLE/XLV and TIP/TLT ratios, GDX, EWG and the turn of the month."""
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
    alma_slope,
    cmo,
    hma_slope,
    mcginley_slope,
    variance_ratio,
    yang_zhang_ratio,
    yang_zhang_volatility,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], opens: list[float] | None = None, width: float = 0.1) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        open_ = opens[index] if opens is not None else close
        out.append(
            Bar(
                t=T0 + timedelta(hours=4 * index),
                o=open_,
                h=max(open_, close) + width,
                l=min(open_, close) - width,
                c=close,
                v=1.0,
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


def test_hma_slope_reads_the_direction() -> None:
    up = hma_slope(_trend(), 20)
    down = hma_slope(_mirror(_trend()), 20)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert hma_slope(_trend()[:10], 20) is None


def test_alma_slope_reads_the_direction() -> None:
    up = alma_slope(_trend(), 21, 0.85, 6.0)
    down = alma_slope(_mirror(_trend()), 21, 0.85, 6.0)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert alma_slope(_trend()[:10], 21, 0.85, 6.0) is None


def test_cmo_reads_the_trend() -> None:
    up = cmo(_trend(), 14)
    down = cmo(_mirror(_trend()), 14)
    assert up is not None and up > 50
    assert down is not None and down < -50
    assert cmo(_trend()[:5], 14) is None


def test_yang_zhang_reads_the_volatility() -> None:
    calm = _bars([100 + i * 0.5 for i in range(120)], width=0.1)
    wild = _bars([100 + i * 0.5 for i in range(120)], width=4.0)
    calm_vol = yang_zhang_volatility(calm, 10)
    wild_vol = yang_zhang_volatility(wild, 10)
    assert calm_vol is not None and wild_vol is not None
    assert wild_vol > calm_vol
    ratio = yang_zhang_ratio(calm, 10, 50)
    assert ratio is not None and ratio > 0
    assert yang_zhang_ratio(calm[:20], 10, 50) is None


def test_variance_ratio_reads_the_trend() -> None:
    trend = _bars([100 + i * 0.5 for i in range(140)])
    choppy = _bars([100 + (2.0 if i % 2 else -2.0) for i in range(140)])
    trend_ratio = variance_ratio(trend, 100, 5)
    choppy_ratio = variance_ratio(choppy, 100, 5)
    assert trend_ratio is not None and trend_ratio > 1.0
    assert choppy_ratio is not None and choppy_ratio < 1.0
    assert variance_ratio(trend[:50], 100, 5) is None


def test_mcginley_slope_reads_the_direction() -> None:
    up = mcginley_slope(_trend(), 14)
    down = mcginley_slope(_mirror(_trend()), 14)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert mcginley_slope(_trend()[:10], 14) is None


def test_hma_and_alma_filters_block_the_wrong_side() -> None:
    trend = _trend()
    hma = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "hma_mode": "above", "hma_min": 100.0}
    )
    out = hma.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "HMA slope" in _blocked(out)
    alma = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "alma_mode": "above", "alma_min": 100.0}
    )
    out = alma.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "ALMA slope" in _blocked(out)
    ok = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "hma_mode": "above", "hma_min": 0.0}
    )
    assert ok.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_cmo_and_mcginley_filters_block_extremes() -> None:
    trend = _trend()
    cmo_filter = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cmo_mode": "below", "cmo_min": 0.0}
    )
    out = cmo_filter.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "CMO" in _blocked(out)
    mcginley = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mcginley_mode": "above", "mcginley_min": 100.0}
    )
    out = mcginley.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "McGinley slope" in _blocked(out)


def test_yz_and_variance_ratio_filters_block_extremes() -> None:
    trend = _trend()
    yz = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "yz_mode": "above",
            "yz_short": 10,
            "yz_long": 50,
            "yz_ratio": 10.0,
        }
    )
    out = yz.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Yang-Zhang vol ratio" in _blocked(out)
    vr = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "variance_ratio_mode": "below",
            "variance_ratio_bars": 100,
            "variance_ratio_step": 5,
            "variance_ratio_min": 0.0,
        }
    )
    out = vr.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Variance ratio" in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    pairs = (
        ("cyclicals", "XLY", "XLP", "Cyclicals"),
        ("energy_health", "XLE", "XLV", "Energy/health"),
        ("breakeven", "TIP", "TLT", "Breakeven"),
    )
    for key, first, second, label in pairs:
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={first: falling, second: rising}))
        assert out.signal is None
        assert f"{label} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={first: rising, second: falling})).signal is not None
    for name, key in (("GDX", "gdx"), ("EWG", "ewg")):
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={name: falling}))
        assert out.signal is None
        assert f"{name} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={name: rising})).signal is not None


def test_turn_of_month_filter_blocks_outside_the_window() -> None:
    bars = _trend()
    fill = bars[-1].t + timedelta(hours=4)
    assert fill.day > 3 and fill.month == (fill + timedelta(hours=4)).month
    only = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "turn_of_month_mode": "only", "turn_of_month_days": 3}
    )
    out = only.evaluate(_md({"PRIMARY": bars}))
    assert out.signal is None
    assert "turn of month" in _blocked(out)
    skip = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "turn_of_month_mode": "skip", "turn_of_month_days": 3}
    )
    assert skip.evaluate(_md({"PRIMARY": bars})).signal is not None
    early = _bars([100 + i * 0.5 for i in range(260)])
    shift = datetime(2026, 2, 2, tzinfo=timezone.utc) - early[-1].t
    early = [Bar(t=b.t + shift, o=b.o, h=b.h, l=b.l, c=b.c, v=b.v) for b in early]
    assert only.evaluate(_md({"PRIMARY": early})).signal is not None
    out = skip.evaluate(_md({"PRIMARY": early}))
    assert out.signal is None
    assert "turn of month" in _blocked(out)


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
        for name in ("XLY", "XLP", "XLE", "XLV", "TIP", "TLT", "GDX", "EWG")
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("cyclicals_trend", "energy_health_trend", "breakeven_trend", "gdx_trend", "ewg_trend"):
        assert row[key] == "above"
    assert row["turn_of_month"] in (0, 1)
    snapshot = jf.indicator_snapshot(bars, when)
    for key in ("hma_slope", "alma_slope", "cmo", "yz_ratio", "variance_ratio", "mcginley_slope"):
        assert key in snapshot


def test_filter_codes_and_catalog() -> None:
    assert jf.filter_code("HMA slope 1.000% below 0%") == "strategy_filter_hma"
    assert jf.filter_code("ALMA slope 1.000% below 0%") == "strategy_filter_alma"
    assert jf.filter_code("CMO 55.0 below 0") == "strategy_filter_cmo"
    assert jf.filter_code("Yang-Zhang vol ratio 1.20 above 1") == "strategy_filter_yz"
    assert jf.filter_code("Variance ratio 0.80 below 1") == "strategy_filter_variance_ratio"
    assert jf.filter_code("McGinley slope 1.000% below 0%") == "strategy_filter_mcginley"
    assert jf.filter_code("Cyclicals below its SMA(50)") == "strategy_filter_cyclicals"
    assert jf.filter_code("Energy/health below its SMA(50)") == "strategy_filter_energy_health"
    assert jf.filter_code("Breakeven below its SMA(50)") == "strategy_filter_breakeven"
    assert jf.filter_code("GDX below its SMA(50)") == "strategy_filter_gdx"
    assert jf.filter_code("EWG below its SMA(50)") == "strategy_filter_ewg"
    assert jf.filter_code("turn of month day 13 outside the window") == "strategy_filter_turn_of_month"
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "hma_mode": "above"}) == "hma"
    assert agent.family_of({**base, "alma_mode": "above"}) == "alma"
    assert agent.family_of({**base, "cmo_mode": "above"}) == "cmo"
    assert agent.family_of({**base, "yz_mode": "below"}) == "yz_ratio"
    assert agent.family_of({**base, "variance_ratio_mode": "above"}) == "variance_ratio"
    assert agent.family_of({**base, "mcginley_mode": "above"}) == "mcginley"
    assert agent.family_of({**base, "cyclicals_mode": "all_above"}) == "cyclicals"
    assert agent.family_of({**base, "energy_health_mode": "all_above"}) == "energy_health"
    assert agent.family_of({**base, "breakeven_mode": "all_above"}) == "breakeven"
    assert agent.family_of({**base, "gdx_mode": "all_above"}) == "gdx"
    assert agent.family_of({**base, "ewg_mode": "all_above"}) == "ewg"
    assert agent.family_of({**base, "turn_of_month_mode": "only"}) == "turn_of_month"
    assert gate.PRIOR_TRIALS == 258


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_hma,
        agent.rule_alma,
        agent.rule_cmo,
        agent.rule_yz,
        agent.rule_variance_ratio,
        agent.rule_mcginley,
        agent.rule_cyclicals,
        agent.rule_energy_health,
        agent.rule_breakeven,
        agent.rule_gdx,
        agent.rule_ewg,
        agent.rule_turn_of_month,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_round_2100_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.21.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.21.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.21.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["prior_trials"] == 246
    assert report["memory"]["seeded"] >= 136
    for name in ("XLY_1d.csv", "XLV_1d.csv", "TIP_1d.csv", "GDX_1d.csv", "EWG_1d.csv"):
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
    note = (ROOT / "docs" / "research" / "round-0.21.0.md").read_text(encoding="utf-8")
    assert f"Ship: {decision['ship']}" in note
    assert report["preregistration_sha256"] in note
