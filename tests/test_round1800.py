"""Round 0.18.0 tests: Elder Ray, True Strength Index, Schaff Trend Cycle, Connors RSI, Ultimate Oscillator, KAMA slope, DBC, XLE, FXI, AUDJPY, JNK and XLU."""
from __future__ import annotations

import hashlib
import json

from datetime import datetime, timedelta, timezone
from pathlib import Path


from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.models import Bar, SessionInfo
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.indicators import (
    connors_rsi,
    elder_ray,
    kama_slope,
    schaff_trend_cycle,
    true_strength_index,
    ultimate_oscillator,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1, opens: list[float] | None = None) -> list[Bar]:
    out: list[Bar] = []
    for index, c in enumerate(closes):
        o = opens[index] if opens is not None else c
        out.append(
            Bar(
                t=T0 + timedelta(hours=4 * index),
                o=o,
                h=max(o, c) + width,
                l=min(o, c) - width,
                c=c,
                v=1.0,
            )
        )
    return out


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


def _trend(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    opens = [closes[0] - 0.2] + [closes[i - 1] for i in range(1, len(closes))]
    return _bars(closes, opens=opens)


def _mirror(bars: list[Bar]) -> list[Bar]:
    return [
        Bar(t=bar.t, o=500.0 - bar.o, h=500.0 - bar.l, l=500.0 - bar.h, c=500.0 - bar.c, v=bar.v)
        for bar in bars
    ]


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


def _ending(values: list[float], when: datetime) -> list[tuple[datetime, float]]:
    start = when - timedelta(days=len(values) - 1)
    return [(start + timedelta(days=index), value) for index, value in enumerate(values)]


def _long_bars(n: int = 2200) -> list[Bar]:
    closes = [100.0 + index * 0.01 for index in range(n - 1)] + [100.0 + (n - 1) * 0.01 + 5.0]
    return _bars(closes)


# --- indicator helpers ------------------------------------------------------


def test_elder_ray_reads_both_powers() -> None:
    trend = elder_ray(_trend(), 13)
    mirror = elder_ray(_mirror(_trend()), 13)
    assert trend is not None and trend[0] > 0 and trend[1] > 0
    assert mirror is not None and mirror[0] < 0 and mirror[1] < 0
    assert elder_ray(_trend()[:5], 13) is None


def test_true_strength_index_reads_the_trend() -> None:
    up = true_strength_index(_trend(), 25, 13, 13)
    down = true_strength_index(_mirror(_trend()), 25, 13, 13)
    assert up is not None and up[0] > 0
    assert down is not None and down[0] < 0
    assert true_strength_index(_trend()[:20], 25, 13, 13) is None


def test_schaff_trend_cycle_stays_in_range() -> None:
    up = schaff_trend_cycle(_trend(), 23, 50, 10)
    down = schaff_trend_cycle(_mirror(_trend()), 23, 50, 10)
    assert up is not None and 0.0 <= up <= 100.0
    assert down is not None and 0.0 <= down <= 100.0
    assert up > down
    assert schaff_trend_cycle(_trend()[:40], 23, 50, 10) is None


def test_connors_rsi_reads_the_bars() -> None:
    up = connors_rsi(_trend(), 3, 2, 100)
    down = connors_rsi(_mirror(_trend()), 3, 2, 100)
    assert up is not None and up > 50
    assert down is not None and down < 50
    assert connors_rsi(_trend()[:50], 3, 2, 100) is None


def test_ultimate_oscillator_reads_the_trend() -> None:
    up = ultimate_oscillator(_trend(), 7, 14, 28)
    down = ultimate_oscillator(_mirror(_trend()), 7, 14, 28)
    assert up is not None and up > 50
    assert down is not None and down < 50
    assert ultimate_oscillator(_trend()[:10], 7, 14, 28) is None


def test_kama_slope_reads_the_direction() -> None:
    up = kama_slope(_trend(), 10, 2, 30)
    down = kama_slope(_mirror(_trend()), 10, 2, 30)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert kama_slope(_trend()[:20], 10, 2, 30) is None


# --- strategy filters -------------------------------------------------------


def test_elder_ray_filter_blocks_the_wrong_side() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "elder_ray_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "elder_ray_mode": "above", "elder_ray_min": 1e9}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Elder Ray bull power" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "elder_ray_mode": "below", "elder_ray_min": -1e9}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above" in _blocked(out)


def test_tsi_filter_blocks_extremes() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "tsi_mode": "above", "tsi_min": 50.0}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "True Strength Index" in _blocked(out)
    assert "below 50" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "tsi_mode": "below", "tsi_min": 0.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "tsi_mode": "confirm"})
    out = confirm.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "True Strength Index" in _blocked(out)


def test_stc_filter_blocks_extremes() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "stc_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stc_mode": "below", "stc_high": 50.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Schaff Trend Cycle" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stc_mode": "above", "stc_low": 99.9}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 99.9" in _blocked(out)


def test_connors_filter_blocks_extremes() -> None:
    trend = _trend()
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "connors_mode": "below", "connors_max": 70.0}
    )
    assert below.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Connors RSI" in _blocked(out)
    assert "above 70" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "connors_mode": "above", "connors_min": 30.0}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 30" in _blocked(out)


def test_ultimate_oscillator_filter_blocks_extremes() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "uo_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    assert confirm.evaluate(_md({"PRIMARY": _mirror(trend)})).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "uo_mode": "below", "uo_min": 50.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Ultimate Oscillator" in _blocked(out)
    assert "above 50" in _blocked(out)
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "uo_mode": "above", "uo_min": 50.0}
    )
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "below 50" in _blocked(out)


def test_kama_filter_blocks_the_wrong_slope() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "kama_mode": "above", "kama_min": 0.0}
    )
    assert above.evaluate(_md({"PRIMARY": trend})).signal is not None
    out = above.evaluate(_md({"PRIMARY": _mirror(trend)}))
    assert out.signal is None
    assert "KAMA slope" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "kama_mode": "below", "kama_min": 0.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 0" in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    for name, key in (
        ("DBC", "dbc"),
        ("XLE", "xle"),
        ("FXI", "fxi"),
        ("AUDJPY", "audjpy"),
        ("JNK", "jnk"),
        ("XLU", "xlu"),
    ):
        above = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = above.evaluate(_md(market, macro={name: falling}))
        assert out.signal is None
        assert f"{name} below its SMA(50)" in _blocked(out)
        assert above.evaluate(_md(market, macro={name: rising})).signal is not None
        assert above.evaluate(_md(market)).signal is not None


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    ray = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "elder_ray_mode": "confirm"})
    assert ray.warmup_requirements().bars["*"] >= 15
    tsi = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "tsi_mode": "confirm"})
    assert tsi.warmup_requirements().bars["*"] >= 51
    stc = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "stc_mode": "confirm"})
    assert stc.warmup_requirements().bars["*"] >= 90
    connors = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 10, "connors_mode": "below"}
    )
    assert connors.warmup_requirements().bars["*"] >= 105
    uo = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "uo_mode": "confirm"})
    assert uo.warmup_requirements().bars["*"] >= 30
    kama = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 10, "kama_mode": "above"})
    assert kama.warmup_requirements().bars["*"] >= 64


# --- journal features, codes and attribution --------------------------------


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
        "DBC": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "XLE": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "FXI": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "AUDJPY": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "JNK": _ending([80.0 + index * 0.2 for index in range(120)], when),
        "XLU": _ending([80.0 + index * 0.2 for index in range(120)], when),
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("dbc_trend", "xle_trend", "fxi_trend", "audjpy_trend", "jnk_trend", "xlu_trend"):
        assert row[key] == "above"
    for key in ("elder_bull", "elder_bear", "tsi", "tsi_signal", "stc", "connors", "uo", "kama"):
        assert row[key] is not None
    plain = jf.closed_features(trade, bars=bars)
    assert plain["dbc_trend"] is None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("Elder Ray bull power 1.00 below 0") == "strategy_filter_elder_ray"
    assert jf.filter_code("True Strength Index 10.0 below 50") == "strategy_filter_tsi"
    assert jf.filter_code("Schaff Trend Cycle 20.0 below 25") == "strategy_filter_stc"
    assert jf.filter_code("Connors RSI 80.0 above 70") == "strategy_filter_connors"
    assert jf.filter_code("Ultimate Oscillator 40.0 below 50") == "strategy_filter_uo"
    assert jf.filter_code("KAMA slope -0.100% below 0%") == "strategy_filter_kama"
    assert jf.filter_code("DBC below its SMA(50)") == "strategy_filter_dbc"
    assert jf.filter_code("XLE below its SMA(50)") == "strategy_filter_xle"
    assert jf.filter_code("FXI below its SMA(50)") == "strategy_filter_fxi"
    assert jf.filter_code("AUDJPY below its SMA(50)") == "strategy_filter_audjpy"
    assert jf.filter_code("JNK below its SMA(50)") == "strategy_filter_jnk"
    assert jf.filter_code("XLU below its SMA(50)") == "strategy_filter_xlu"


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "side": "long",
            "elder_bull": -1.0,
            "tsi": -5.0,
            "stc": 10.0,
            "connors": 20.0,
            "uo": 20.0,
            "kama": -0.2,
            "dbc_trend": "below",
            "xle_trend": "below",
            "fxi_trend": "below",
            "audjpy_trend": "below",
            "jnk_trend": "below",
            "xlu_trend": "below",
        },
        2: {
            "side": "short",
            "elder_bull": 1.0,
            "tsi": 5.0,
            "stc": 90.0,
            "connors": 80.0,
            "uo": 80.0,
            "kama": 0.2,
            "dbc_trend": "above",
            "xle_trend": "above",
            "fxi_trend": "above",
            "audjpy_trend": "above",
            "jnk_trend": "above",
            "xlu_trend": "above",
        },
        3: {
            "side": "long",
            "elder_bull": 0.0,
            "tsi": 0.0,
            "stc": 50.0,
            "connors": 50.0,
            "uo": 50.0,
            "kama": 0.0,
            "dbc_trend": "above",
            "xle_trend": "above",
            "fxi_trend": "above",
            "audjpy_trend": "above",
            "jnk_trend": "above",
            "xlu_trend": "above",
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "short", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
        {"id": 3, "symbol": "SOL", "side": "long", "pnl_net": 5.0, "r_multiple": 0.5, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {b["key"] for b in groups["elder_ray_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {b["key"] for b in groups["tsi_bucket"]["buckets"]} == {"above", "below", "flat"}
    assert {b["key"] for b in groups["stc_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {b["key"] for b in groups["connors_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {b["key"] for b in groups["uo_bucket"]["buckets"]} == {"low", "mid", "high"}
    assert {b["key"] for b in groups["kama_bucket"]["buckets"]} == {"above", "below", "flat"}
    for key in ("dbc_bucket", "xle_bucket", "fxi_bucket", "audjpy_bucket", "jnk_bucket", "xlu_bucket"):
        assert {b["key"] for b in groups[key]["buckets"]} == {"above", "below"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "elder_ray_mode": "confirm"}) == "elder_ray"
    assert agent.family_of({**base, "tsi_mode": "confirm"}) == "tsi"
    assert agent.family_of({**base, "stc_mode": "confirm"}) == "stc"
    assert agent.family_of({**base, "connors_mode": "below"}) == "connors_rsi"
    assert agent.family_of({**base, "uo_mode": "confirm"}) == "ultimate_oscillator"
    assert agent.family_of({**base, "kama_mode": "above"}) == "kama"
    assert agent.family_of({**base, "dbc_mode": "all_above"}) == "dbc"
    assert agent.family_of({**base, "xle_mode": "all_above"}) == "xle"
    assert agent.family_of({**base, "fxi_mode": "all_above"}) == "fxi"
    assert agent.family_of({**base, "audjpy_mode": "all_above"}) == "audjpy"
    assert agent.family_of({**base, "jnk_mode": "all_above"}) == "jnk"
    assert agent.family_of({**base, "xlu_mode": "all_below"}) == "xlu"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_elder_ray,
        agent.rule_tsi,
        agent.rule_stc,
        agent.rule_connors_rsi,
        agent.rule_ultimate_oscillator,
        agent.rule_kama,
        agent.rule_dbc,
        agent.rule_xle,
        agent.rule_fxi,
        agent.rule_audjpy,
        agent.rule_jnk,
        agent.rule_xlu,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_prior_trials_counts_the_0_17_0_round() -> None:
    assert gate.PRIOR_TRIALS == 234
    assert agent.MAX_PROPOSALS == 4


def test_round_1800_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.18.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.18.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.18.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["seeded"] == 136
    assert report["memory"]["prior_trials"] == 210
    assert report["memory"]["rounds"] == [
        "0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.10.0",
        "0.11.0", "0.12.0", "0.13.0", "0.14.0", "0.15.0", "0.16.0",
    ]
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    for name in ("DBC_1d.csv", "XLE_1d.csv", "FXI_1d.csv", "AUDJPY_1d.csv", "JNK_1d.csv", "XLU_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 12
    assert {item["source"] for item in report["proposals"]} == {"probe"}
    families = {item["family"] for item in report["proposals"]}
    assert {"elder_ray", "tsi", "stc", "connors_rsi", "ultimate_oscillator", "kama", "dbc", "xle", "fxi", "audjpy", "jnk", "xlu"} <= families
    for item in report["proposals"]:
        assert item["signature"] and item["why"] and item["expected"]["statement"]
        result = item["result"]
        assert isinstance(result["passes"], bool)
        assert result["passes"] is False
        assert result["failed"]
    decision = report["decision"]
    assert decision["ship"] is False
    assert decision["name"] == "baseline"
    assert decision["stage"] == "baseline"
    assert decision["promoted_version"] is None
    note = (ROOT / "docs" / "research" / "round-0.18.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
