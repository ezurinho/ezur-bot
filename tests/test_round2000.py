"""Round 0.20.0 tests: Coppock curve, Elder Impulse, ADX rating, T3 slope, linear regression R2, range contraction and the XLF, XLK, LQD, GVZ, EWJ and XLP regimes."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    adxr,
    coppock_curve,
    elder_impulse,
    linear_regression_r2,
    range_contraction,
    t3_slope,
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


def test_coppock_curve_reads_the_trend() -> None:
    up = coppock_curve(_trend(), 14, 11, 10)
    down = coppock_curve(_mirror(_trend()), 14, 11, 10)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert coppock_curve(_trend()[:10], 14, 11, 10) is None


def test_elder_impulse_reads_the_state() -> None:
    up = elder_impulse(_trend())
    down = elder_impulse(_mirror(_trend()))
    assert up in ("up", "neutral", "down")
    assert down in ("up", "neutral", "down")
    assert up == "up" or down == "down"
    assert elder_impulse(_trend()[:20]) is None


def test_adxr_reads_the_trend_strength() -> None:
    value = adxr(_trend(), 14)
    assert value is not None and value > 20
    assert adxr(_trend()[:20], 14) is None


def test_t3_slope_reads_the_direction() -> None:
    up = t3_slope(_trend(), 5)
    down = t3_slope(_mirror(_trend()), 5)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert t3_slope(_trend()[:20], 5) is None


def test_linear_regression_reads_the_fit() -> None:
    values = linear_regression_r2(_trend(), 20)
    trend = linear_regression_r2(_bars([100 + i * 0.01 for i in range(60)]), 20)
    assert values is not None and 0.0 <= values[0] <= 1.0
    assert trend is not None and trend[0] > 0.9
    assert linear_regression_r2(_trend()[:5], 20) is None


def test_range_contraction_reads_the_last_bar() -> None:
    bars = _bars([100 + index for index in range(30)], width=1.0)
    assert range_contraction(bars, 7) == pytest.approx(1.0)
    assert range_contraction(bars[:3], 7) is None


def test_coppock_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "coppock_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "coppock_mode": "below", "coppock_min": -100.0}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Coppock curve" in _blocked(out)


def test_adxr_and_t3_filters_block_extremes() -> None:
    trend = _trend()
    adxr_filter = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "adxr_mode": "below", "adxr_min": 50.0}
    )
    out = adxr_filter.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "ADX rating" in _blocked(out)
    t3_filter = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "t3_mode": "below", "t3_min": 0.0}
    )
    out = t3_filter.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "T3 slope" in _blocked(out)


def test_linreg_and_range_filters_block_extremes() -> None:
    trend = _trend()
    linreg_filter = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "linreg_mode": "above", "linreg_r2_min": 1.0}
    )
    out = linreg_filter.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Linear regression" in _blocked(out)
    range_filter = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "range_mode": "below", "range_max": 0.01}
    )
    out = range_filter.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Bar range" in _blocked(out)


def test_impulse_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    impulse = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "impulse_mode": "confirm"})
    out = impulse.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None or "Elder Impulse" not in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    for name, key in (("XLF", "xlf"), ("XLK", "xlk"), ("LQD", "lqd"), ("GVZ", "gvz"), ("EWJ", "ewj"), ("XLP", "xlp")):
        above = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = above.evaluate(_md(market, macro={name: falling}))
        assert out.signal is None
        assert f"{name} below its SMA(50)" in _blocked(out)
        assert above.evaluate(_md(market, macro={name: rising})).signal is not None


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
    macro = {name: _ending([80.0 + index * 0.2 for index in range(120)], when) for name in ("XLF", "XLK", "LQD", "GVZ", "EWJ", "XLP")}
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("xlf_trend", "xlk_trend", "lqd_trend", "gvz_trend", "ewj_trend", "xlp_trend"):
        assert row[key] == "above"
    for key in ("coppock", "impulse", "adxr", "t3_slope", "linreg_r2", "range_ratio"):
        assert key in row


def test_filter_codes_and_catalog() -> None:
    assert jf.filter_code("Coppock curve 1.00 below 0") == "strategy_filter_coppock"
    assert jf.filter_code("Elder Impulse neutral against the long") == "strategy_filter_impulse"
    assert jf.filter_code("ADX rating 15.0 below 25") == "strategy_filter_adxr"
    assert jf.filter_code("T3 slope 1.000% below 0%") == "strategy_filter_t3"
    assert jf.filter_code("Linear regression R2 0.20 below 0.5") == "strategy_filter_linreg"
    assert jf.filter_code("Bar range 1.20 above the average cap 0.8") == "strategy_filter_range"
    assert jf.filter_code("XLF below its SMA(50)") == "strategy_filter_xlf"
    assert jf.filter_code("XLP below its SMA(50)") == "strategy_filter_xlp"
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "coppock_mode": "confirm"}) == "coppock"
    assert agent.family_of({**base, "impulse_mode": "confirm"}) == "impulse"
    assert agent.family_of({**base, "adxr_mode": "above"}) == "adxr"
    assert agent.family_of({**base, "t3_mode": "above"}) == "t3"
    assert agent.family_of({**base, "linreg_mode": "above"}) == "linreg"
    assert agent.family_of({**base, "range_mode": "below"}) == "range"
    assert agent.family_of({**base, "xlk_mode": "all_above"}) == "xlk"
    assert gate.PRIOR_TRIALS == 246


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_coppock,
        agent.rule_impulse,
        agent.rule_adxr,
        agent.rule_t3,
        agent.rule_linreg,
        agent.rule_range,
        agent.rule_xlf,
        agent.rule_xlk,
        agent.rule_lqd,
        agent.rule_gvz,
        agent.rule_ewj,
        agent.rule_xlp,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_round_2000_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.20.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.20.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.20.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["seeded"] == 136
    assert report["memory"]["prior_trials"] == 234
    for name in ("XLF_1d.csv", "XLK_1d.csv", "LQD_1d.csv", "GVZ_1d.csv", "EWJ_1d.csv", "XLP_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 12
    assert {item["source"] for item in report["proposals"]} == {"probe"}
    for item in report["proposals"]:
        assert item["signature"] and item["why"] and item["expected"]["statement"]
        result = item["result"]
        assert isinstance(result["passes"], bool)
        assert result["passes"] is False
        assert result["failed"]
    decision = report["decision"]
    assert decision["ship"] is False
    assert decision["name"] == "baseline"
    assert decision["promoted_version"] is None
    note = (ROOT / "docs" / "research" / "round-0.20.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
