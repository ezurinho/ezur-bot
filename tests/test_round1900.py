"""Round 0.19.0 tests: Twiggs Money Flow, Bollinger BandWidth, Donchian width, Chaikin volatility, Market Facilitation Index and the Vertical Horizontal Filter."""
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
    bollinger_bandwidth,
    chaikin_volatility,
    donchian_width,
    market_facilitation_index,
    twiggs_money_flow,
    vertical_horizontal_filter,
)

ROOT = Path(__file__).resolve().parents[1]
T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(
    closes: list[float],
    widths: list[float] | None = None,
    volumes: list[float] | None = None,
) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        width = widths[index] if widths is not None else 0.1
        volume = volumes[index] if volumes is not None else 1.0
        out.append(
            Bar(
                t=T0 + timedelta(hours=4 * index),
                o=close,
                h=close + width,
                l=close - width,
                c=close,
                v=volume,
            )
        )
    return out


def test_twiggs_money_flow_reads_the_flow() -> None:
    up = twiggs_money_flow(_bars([100 + index for index in range(50)]), 21)
    down = twiggs_money_flow(_bars([200 - index for index in range(50)]), 21)
    assert up is not None and up > 50
    assert down is not None and down < 50
    assert twiggs_money_flow(_bars([100 + index for index in range(5)]), 21) is None


def test_bollinger_bandwidth_reads_the_squeeze() -> None:
    steady = bollinger_bandwidth([100 + 0.5 * index for index in range(60)], 20, 2.0)
    wide = bollinger_bandwidth([100 + (index % 2) * 10 for index in range(60)], 20, 2.0)
    assert steady is not None and wide is not None
    assert wide > steady
    assert bollinger_bandwidth([100.0] * 60, 20, 2.0) == pytest.approx(0.0)
    assert bollinger_bandwidth([100 + index for index in range(5)], 20, 2.0) is None


def test_donchian_width_reads_the_range() -> None:
    steady = donchian_width(_bars([100 + 0.5 * index for index in range(60)]), 20)
    wide = donchian_width(_bars([100 + (index % 2) * 10 for index in range(60)]), 20)
    assert steady is not None and wide is not None
    assert wide > steady
    assert donchian_width(_bars([100 + index for index in range(5)]), 20) is None


def test_chaikin_volatility_reads_the_expansion() -> None:
    closes = [100 + 0.5 * index for index in range(60)]
    expanding = [1.0 + 0.05 * index for index in range(60)]
    contracting = [4.0 - 0.05 * index for index in range(60)]
    up = chaikin_volatility(_bars(closes, widths=expanding), 10, 10)
    down = chaikin_volatility(_bars(closes, widths=contracting), 10, 10)
    assert up is not None and up > 0
    assert down is not None and down < 0
    assert chaikin_volatility(_bars(closes[:12]), 10, 10) is None


def test_market_facilitation_index_reads_the_volume() -> None:
    closes = [100 + 0.5 * index for index in range(30)]
    calm = market_facilitation_index(_bars(closes, widths=[0.5] * 30, volumes=[2.0] * 30), 20)
    assert calm == pytest.approx(0.5)
    assert market_facilitation_index(_bars(closes, volumes=[0.0] * 30), 20) is None
    assert market_facilitation_index(_bars(closes[:5]), 20) is None


def test_vertical_horizontal_filter_reads_the_trend() -> None:
    trend = vertical_horizontal_filter([100 + index for index in range(40)], 28)
    chop = vertical_horizontal_filter([100 + (0.5 if index % 2 else -0.5) for index in range(40)], 28)
    assert trend is not None and trend == pytest.approx(1.0)
    assert chop is not None and chop < 0.1
    assert vertical_horizontal_filter([100 + index for index in range(10)], 28) is None


def test_the_new_helpers_share_the_none_on_empty_bars() -> None:
    assert twiggs_money_flow([]) is None
    assert bollinger_bandwidth([]) is None
    assert donchian_width([]) is None
    assert chaikin_volatility([]) is None
    assert market_facilitation_index([]) is None
    assert vertical_horizontal_filter([]) is None


# --- filters, journal features and the agent catalog ------------------------


def _trend(n: int = 260) -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(n - 1)] + [100 + (n - 1) * 0.5 + 5.0]
    opens = [closes[0] - 0.2] + [closes[i - 1] for i in range(1, len(closes))]
    return _bars_with_opens(closes, opens)


def _bars_with_opens(closes: list[float], opens: list[float], width: float = 0.1) -> list[Bar]:
    out: list[Bar] = []
    for index, close in enumerate(closes):
        open_ = opens[index]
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


def test_twiggs_filter_blocks_extremes() -> None:
    trend = _trend()
    confirm = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10, "twiggs_mode": "confirm"})
    assert confirm.evaluate(_md({"PRIMARY": trend})).signal is not None
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "twiggs_mode": "above", "twiggs_min": 99.0}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Twiggs Money Flow" in _blocked(out)


def test_bbw_filter_blocks_extremes() -> None:
    trend = _trend()
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "bbw_mode": "below", "bbw_max": 0.01}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Bollinger bandwidth" in _blocked(out)
    loose = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "bbw_mode": "below", "bbw_max": 50.0}
    )
    assert loose.evaluate(_md({"PRIMARY": trend})).signal is not None


def test_donchian_filter_blocks_extremes() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "donch_mode": "above", "donch_min": 90.0}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Donchian width" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "donch_mode": "below", "donch_max": 1.0}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "above 1%" in _blocked(out)


def test_chaikin_volatility_filter_blocks_extremes() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cvol_mode": "below", "cvol_max": 50.0}
    )
    out = above.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Chaikin volatility" in _blocked(out)
    assert "above 50%" in _blocked(out)
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "cvol_mode": "below", "cvol_max": 90.0}
    )
    assert below.evaluate(_md({"PRIMARY": trend})).signal is None


def test_vhf_filter_blocks_the_flat_tape() -> None:
    trend = _trend()
    above = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vhf_mode": "above", "vhf_min": 0.3}
    )
    assert above.evaluate(_md({"PRIMARY": trend})).signal is not None
    below = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vhf_mode": "below", "vhf_min": 0.9}
    )
    out = below.evaluate(_md({"PRIMARY": trend}))
    assert out.signal is None
    assert "Vertical Horizontal Filter" in _blocked(out)


def test_macro_filters_block_below_sma() -> None:
    bars = _trend()
    market = {"PRIMARY": bars}
    falling = _ending([120.0 - index * 0.2 for index in range(120)], bars[-1].t)
    rising = _ending([80.0 + index * 0.2 for index in range(120)], bars[-1].t)
    for name, key in (
        ("MSTR", "mstr"),
        ("COIN", "coin"),
        ("IWM", "iwm"),
        ("VGK", "vgk"),
        ("UNG", "ung"),
        ("USDCAD", "usdcad"),
    ):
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
    macro = {
        name: _ending([80.0 + index * 0.2 for index in range(120)], when)
        for name in ("MSTR", "COIN", "IWM", "VGK", "UNG", "USDCAD")
    }
    row = jf.closed_features(trade, bars=bars, macro=macro)
    for key in ("mstr_trend", "coin_trend", "iwm_trend", "vgk_trend", "ung_trend", "usdcad_trend"):
        assert row[key] == "above"
    for key in ("twiggs", "bbw", "donch_width", "cvol", "bwmfi", "vhf"):
        assert row[key] is not None


def test_filter_codes_name_the_new_filters() -> None:
    assert jf.filter_code("Twiggs Money Flow 40.0 below 50") == "strategy_filter_twiggs"
    assert jf.filter_code("Bollinger bandwidth 12.00% above 10%") == "strategy_filter_bbw"
    assert jf.filter_code("Donchian width 3.00% below 4%") == "strategy_filter_donch"
    assert jf.filter_code("Chaikin volatility 60.0% above 50%") == "strategy_filter_cvol"
    assert jf.filter_code("Market Facilitation Index 0.0000 below 0") == "strategy_filter_bwmfi"
    assert jf.filter_code("Vertical Horizontal Filter 0.20 below 0.3") == "strategy_filter_vhf"
    assert jf.filter_code("MSTR below its SMA(50)") == "strategy_filter_mstr"
    assert jf.filter_code("COIN below its SMA(50)") == "strategy_filter_coin"
    assert jf.filter_code("IWM below its SMA(50)") == "strategy_filter_iwm"
    assert jf.filter_code("VGK below its SMA(50)") == "strategy_filter_vgk"
    assert jf.filter_code("UNG below its SMA(50)") == "strategy_filter_ung"
    assert jf.filter_code("USDCAD below its SMA(50)") == "strategy_filter_usdcad"


def test_family_of_new_knobs_and_prior_trials() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "twiggs_mode": "confirm"}) == "twiggs"
    assert agent.family_of({**base, "bbw_mode": "below"}) == "bbw"
    assert agent.family_of({**base, "donch_mode": "above"}) == "donch"
    assert agent.family_of({**base, "cvol_mode": "below"}) == "cvol"
    assert agent.family_of({**base, "bwmfi_mode": "above"}) == "bwmfi"
    assert agent.family_of({**base, "vhf_mode": "above"}) == "vhf"
    assert agent.family_of({**base, "mstr_mode": "all_above"}) == "mstr"
    assert agent.family_of({**base, "coin_mode": "all_above"}) == "coin"
    assert agent.family_of({**base, "iwm_mode": "all_above"}) == "iwm"
    assert agent.family_of({**base, "vgk_mode": "all_above"}) == "vgk"
    assert agent.family_of({**base, "ung_mode": "all_above"}) == "ung"
    assert agent.family_of({**base, "usdcad_mode": "all_below"}) == "usdcad"
    assert gate.PRIOR_TRIALS == 222


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_twiggs,
        agent.rule_bbw,
        agent.rule_donch,
        agent.rule_cvol,
        agent.rule_bwmfi,
        agent.rule_vhf,
        agent.rule_mstr,
        agent.rule_coin,
        agent.rule_iwm,
        agent.rule_vgk,
        agent.rule_ung,
        agent.rule_usdcad,
    ):
        assert rule(empty, dict(gate.BASE_PARAMS)) == []


def test_round_1900_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.19.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.19.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.19.0-report"
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["bars"] == gate.GATE_BARS
    assert report["memory"]["seeded"] == 135
    assert report["memory"]["prior_trials"] == 222
    for name in ("MSTR_1d.csv", "COIN_1d.csv", "IWM_1d.csv", "VGK_1d.csv", "UNG_1d.csv", "USDCAD_1d.csv"):
        assert f"macro/{name}" in report["data_sha256"]
    assert len(report["proposals"]) == 14
    assert {item["source"] for item in report["proposals"]} == {"agent", "probe"}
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
    note = (ROOT / "docs" / "research" / "round-0.19.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
