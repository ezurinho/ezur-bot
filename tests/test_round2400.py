"""Round 0.24.0 tests: FRAMA slope, PPO histogram, SMI, PFE, Renko brick, Chande forecast oscillator, options expiration week, SOXX/SPX, ITB/SPX, XRT/SPX, EWZ/SPX and MARA."""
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
    forecast_oscillator,
    frama_slope,
    opex_week,
    pfe,
    ppo_histogram,
    renko_trend,
    smi,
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


def _bars_ending(closes: list[float], end: datetime, width: float = 0.1) -> list[Bar]:
    start = end - timedelta(hours=4 * (len(closes) - 1))
    out: list[Bar] = []
    for index, close in enumerate(closes):
        open_ = closes[index - 1] if index else close
        out.append(
            Bar(
                t=start + timedelta(hours=4 * index),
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


def _linear(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n)]
    return _bars_ending(closes, datetime(2026, 2, 13, 4, tzinfo=timezone.utc))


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


def test_frama_slope_reads_the_trend() -> None:
    up = _trend()
    down = _mirror(up)
    assert frama_slope(up, 16) is not None and frama_slope(up, 16) > 0
    assert frama_slope(down, 16) is not None and frama_slope(down, 16) < 0
    assert frama_slope(up[:10], 16) is None
    assert frama_slope(up, 15) is not None


def test_ppo_histogram_reads_the_trend() -> None:
    up = _trend()
    down = _mirror(up)
    assert ppo_histogram(up, 12, 26, 9) is not None and ppo_histogram(up, 12, 26, 9) > 0
    assert ppo_histogram(down, 12, 26, 9) is not None and ppo_histogram(down, 12, 26, 9) < 0
    assert ppo_histogram(up[:20], 12, 26, 9) is None
    assert ppo_histogram(up, 26, 12, 9) is None


def test_smi_and_pfe_read_the_trend() -> None:
    up = _trend()
    down = _mirror(up)
    assert smi(up, 14, 3) is not None and smi(up, 14, 3) > 0
    assert smi(down, 14, 3) is not None and smi(down, 14, 3) < 0
    assert -100.0 <= smi(up, 14, 3) <= 100.0
    assert smi(up[:10], 14, 3) is None
    assert pfe(up, 10) is not None and pfe(up, 10) > 0
    assert pfe(down, 10) is not None and pfe(down, 10) < 0
    assert pfe(up[:5], 10) is None


def test_renko_and_cfo_read_the_trend() -> None:
    up = _trend()
    down = _mirror(up)
    assert renko_trend(up, 1.0) == 1
    assert renko_trend(down, 1.0) == -1
    assert renko_trend(up[:5], 1.0) is None
    assert forecast_oscillator(_linear(), 14) is not None and forecast_oscillator(_linear(), 14) > 0
    assert forecast_oscillator(up, 14) is not None and forecast_oscillator(up, 14) < 0
    assert forecast_oscillator(up[:5], 14) is None


def test_opex_week_reads_the_third_friday() -> None:
    assert opex_week(datetime(2026, 1, 12, tzinfo=timezone.utc)) is True
    assert opex_week(datetime(2026, 1, 14, tzinfo=timezone.utc)) is True
    assert opex_week(datetime(2026, 1, 16, tzinfo=timezone.utc)) is True
    assert opex_week(datetime(2026, 1, 19, tzinfo=timezone.utc)) is False
    assert opex_week(datetime(2026, 1, 21, tzinfo=timezone.utc)) is False
    assert opex_week(datetime(2026, 5, 13, tzinfo=timezone.utc)) is True
    assert opex_week(datetime(2026, 5, 8, tzinfo=timezone.utc)) is False
    assert opex_week(datetime(2026, 8, 19, tzinfo=timezone.utc)) is True
    assert opex_week(datetime(2026, 8, 14, tzinfo=timezone.utc)) is False


def test_frama_ppo_smi_pfe_filters_block_the_wrong_side() -> None:
    up = _trend()
    down = _mirror(up)
    base = {"channel": 5, "atr_period": 3, "filter": 10}
    assert ChannelTrendStrategy(base).evaluate(_md({"PRIMARY": up})).signal is not None
    frama = ChannelTrendStrategy({**base, "frama_mode": "below", "frama_bars": 16})
    out = frama.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "FRAMA slope" in _blocked(out) and "above 0" in _blocked(out)
    ok_frama = ChannelTrendStrategy({**base, "frama_mode": "above", "frama_bars": 16})
    assert ok_frama.evaluate(_md({"PRIMARY": up})).signal is not None
    assert ok_frama.evaluate(_md({"PRIMARY": down})).signal is None
    ppo = ChannelTrendStrategy({**base, "ppo_mode": "below"})
    out = ppo.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "PPO histogram" in _blocked(out) and "above 0" in _blocked(out)
    ok_ppo = ChannelTrendStrategy({**base, "ppo_mode": "above"})
    assert ok_ppo.evaluate(_md({"PRIMARY": up})).signal is not None
    smi_below = ChannelTrendStrategy({**base, "smi_mode": "below", "smi_min": 0.0})
    out = smi_below.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "SMI" in _blocked(out) and "above 0" in _blocked(out)
    smi_above = ChannelTrendStrategy({**base, "smi_mode": "above", "smi_min": 0.0})
    assert smi_above.evaluate(_md({"PRIMARY": up})).signal is not None
    out = smi_above.evaluate(_md({"PRIMARY": down}))
    assert out.signal is None
    assert "SMI" in _blocked(out) and "below 0" in _blocked(out)
    pfe_below = ChannelTrendStrategy({**base, "pfe_mode": "below"})
    out = pfe_below.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "PFE" in _blocked(out) and "above 0" in _blocked(out)
    ok_pfe = ChannelTrendStrategy({**base, "pfe_mode": "above"})
    assert ok_pfe.evaluate(_md({"PRIMARY": up})).signal is not None


def test_renko_cfo_opex_filters_block_the_wrong_side() -> None:
    up = _trend()
    base = {"channel": 5, "atr_period": 3, "filter": 10}
    renko = ChannelTrendStrategy({**base, "renko_mode": "down"})
    out = renko.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "Renko brick is not down" in _blocked(out)
    ok_renko = ChannelTrendStrategy({**base, "renko_mode": "up"})
    assert ok_renko.evaluate(_md({"PRIMARY": up})).signal is not None
    cfo = ChannelTrendStrategy({**base, "cfo_mode": "above", "cfo_bars": 14, "cfo_min": 0.0})
    out = cfo.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "CFO" in _blocked(out) and "below 0%" in _blocked(out)
    assert cfo.evaluate(_md({"PRIMARY": _linear()})).signal is not None
    opex_week_bars = _bars_ending([100 + i * 0.5 for i in range(260)], datetime(2026, 1, 14, 12, tzinfo=timezone.utc))
    skip = ChannelTrendStrategy({**base, "opex_mode": "skip"})
    out = skip.evaluate(_md({"PRIMARY": opex_week_bars}))
    assert out.signal is None
    assert "options expiration week skipped" in _blocked(out)
    assert skip.evaluate(_md({"PRIMARY": up})).signal is not None
    only = ChannelTrendStrategy({**base, "opex_mode": "only"})
    out = only.evaluate(_md({"PRIMARY": up}))
    assert out.signal is None
    assert "outside the options expiration week" in _blocked(out)
    assert only.evaluate(_md({"PRIMARY": opex_week_bars})).signal is not None


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    pairs = (
        ("soxx", "SOXX", "SOXX/SPX"),
        ("itb", "ITB", "ITB/SPX"),
        ("xrt", "XRT", "XRT/SPX"),
        ("ewz", "EWZ", "EWZ/SPX"),
    )
    for key, first, label in pairs:
        strategy = ChannelTrendStrategy(
            {"channel": 5, "atr_period": 3, "filter": 10, f"{key}_mode": "all_above", f"{key}_days": 50}
        )
        out = strategy.evaluate(_md(market, macro={first: falling, "SPX": rising}))
        assert out.signal is None
        assert f"{label} below its SMA(50)" in _blocked(out)
        assert strategy.evaluate(_md(market, macro={first: rising, "SPX": falling})).signal is not None
    mara = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "mara_mode": "all_above", "mara_days": 50}
    )
    out = mara.evaluate(_md(market, macro={"MARA": falling}))
    assert out.signal is None
    assert "MARA below its SMA(50)" in _blocked(out)
    assert mara.evaluate(_md(market, macro={"MARA": rising})).signal is not None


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
        for name in ("SOXX", "ITB", "XRT", "EWZ", "MARA", "SPX")
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("soxx_trend", "itb_trend", "xrt_trend", "ewz_trend", "mara_trend"):
        assert row[key] == "above"
    assert isinstance(row["opex_week"], bool)
    snapshot = jf.indicator_snapshot(bars, when)
    for key in ("frama_slope", "ppo_hist", "smi", "pfe", "renko_state", "cfo"):
        assert key in snapshot


def test_filter_codes_and_catalog() -> None:
    assert jf.filter_code("FRAMA slope -0.123% below 0") == "strategy_filter_frama"
    assert jf.filter_code("PPO histogram -0.123 below 0") == "strategy_filter_ppo"
    assert jf.filter_code("SMI -50.0 below 0") == "strategy_filter_smi"
    assert jf.filter_code("PFE -50.0 below 0") == "strategy_filter_pfe"
    assert jf.filter_code("Renko brick is not up") == "strategy_filter_renko"
    assert jf.filter_code("CFO -0.123% below 0%") == "strategy_filter_cfo"
    assert jf.filter_code("options expiration week skipped") == "strategy_filter_opex"
    assert jf.filter_code("SOXX/SPX below its SMA(50)") == "strategy_filter_soxx"
    assert jf.filter_code("ITB/SPX below its SMA(50)") == "strategy_filter_itb"
    assert jf.filter_code("XRT/SPX below its SMA(50)") == "strategy_filter_xrt"
    assert jf.filter_code("EWZ/SPX below its SMA(50)") == "strategy_filter_ewz"
    assert jf.filter_code("MARA below its SMA(50)") == "strategy_filter_mara"
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "frama_mode": "above"}) == "frama"
    assert agent.family_of({**base, "ppo_mode": "above"}) == "ppo"
    assert agent.family_of({**base, "smi_mode": "above"}) == "smi"
    assert agent.family_of({**base, "pfe_mode": "above"}) == "pfe"
    assert agent.family_of({**base, "renko_mode": "up"}) == "renko"
    assert agent.family_of({**base, "cfo_mode": "above"}) == "cfo"
    assert agent.family_of({**base, "opex_mode": "skip"}) == "opex"
    assert agent.family_of({**base, "soxx_mode": "all_above"}) == "soxx"
    assert agent.family_of({**base, "itb_mode": "all_above"}) == "itb"
    assert agent.family_of({**base, "xrt_mode": "all_above"}) == "xrt"
    assert agent.family_of({**base, "ewz_mode": "all_above"}) == "ewz"
    assert agent.family_of({**base, "mara_mode": "all_above"}) == "mara"
    assert gate.PRIOR_TRIALS == 282


def test_attribution_buckets_carry_the_new_families() -> None:
    groups = {key: fn for key, _label, fn in attribution.GROUPS}
    assert groups["opex_bucket"]({"opex_week": True}) == "opex"
    assert groups["opex_bucket"]({"opex_week": False}) == "normal"
    assert groups["frama_bucket"]({"frama_slope": 0.5}) == "above"
    assert groups["ppo_bucket"]({"ppo_hist": -0.5}) == "below"
    assert groups["smi_bucket"]({"smi": 50.0}) == "above"
    assert groups["pfe_bucket"]({"pfe": -10.0}) == "below"
    assert groups["renko_bucket"]({"renko_state": "up"}) == "up"
    assert groups["cfo_bucket"]({"cfo": 0.2}) == "above"
    for key in ("soxx_bucket", "itb_bucket", "xrt_bucket", "ewz_bucket", "mara_bucket"):
        assert groups[key]({"soxx_trend": "above", "itb_trend": "above", "xrt_trend": "above", "ewz_trend": "above", "mara_trend": "above"}) == "above"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_frama,
        agent.rule_ppo,
        agent.rule_smi,
        agent.rule_pfe,
        agent.rule_renko,
        agent.rule_cfo,
        agent.rule_opex,
        agent.rule_soxx,
        agent.rule_itb,
        agent.rule_xrt,
        agent.rule_ewz,
        agent.rule_mara,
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


def test_round_2400_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.24.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.24.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.24.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["prior_trials"] == 282
    assert report["memory"]["seeded"] >= 230
    for name in ("SOXX_1d.csv", "ITB_1d.csv", "XRT_1d.csv", "EWZ_1d.csv", "MARA_1d.csv"):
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
    assert decision["ship"] is False
    assert decision["name"] == "baseline"
    assert decision["promoted_version"] is None
    assert "research only" in decision["reason"]
    note = (ROOT / "docs" / "research" / "round-0.24.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
