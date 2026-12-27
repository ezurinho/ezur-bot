"""Round 0.9.0 tests: new research families, buy and hold, CSV export."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.config import SessionTemplate, Settings
from server.main import create_app
from server.market import macro as mc
from server.models import Bar, SessionInfo, TradeRecord
from server.paper_goal import PAPER_GOAL_START
from server.paper_hold import NOTE as HOLD_NOTE
from server.paper_hold import buy_hold
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy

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


def _daily_series(bars: list[Bar], start_value: float = 100.0, step: float = 1.0) -> list[tuple[datetime, float]]:
    """One value per UTC day, stamped at the next day 00:00 UTC."""
    days: dict[str, float] = {}
    for bar in bars:
        days[bar.t.date().isoformat()] = bar.c
    out: list[tuple[datetime, float]] = []
    for index, day in enumerate(sorted(days)):
        stamp = datetime.fromisoformat(day).replace(tzinfo=timezone.utc) + timedelta(days=1)
        out.append((stamp, start_value + step * index))
    return out


def _blocked(out) -> str:
    for phase in out.phases:
        if phase.key == "confirm" and phase.detail and phase.detail != "passed":
            return phase.detail
    return ""


# --- macro helpers ----------------------------------------------------------


def test_macro_series_helpers_read_the_last_known_value() -> None:
    series = [(T0 + timedelta(days=index), 100.0 + index) for index in range(60)]
    when = T0 + timedelta(days=59, hours=12)
    assert mc.value_at(series, when) == 159.0
    assert mc.value_at(series, T0 - timedelta(days=1)) is None
    assert mc.sma_at(series, when, 50) == pytest.approx(sum(110.0 + i for i in range(50)) / 50)
    assert mc.sma_at(series, when, 100) is None
    assert mc.change_pct_at(series, when, 30) == pytest.approx((159.0 / 129.0 - 1.0) * 100.0)
    assert mc.change_pct_at(series, when, 100) is None
    assert mc.sum_at(series, when, 5) == pytest.approx(157.0 + 158.0 + 159.0 + 156.0 + 155.0)
    assert mc.percentile_at(series, when, 365) == pytest.approx(100.0)
    assert mc.dxy_regime(series, when, 50) == "above"
    falling = [(stamp, 200.0 - index) for index, (stamp, _) in enumerate(series)]
    assert mc.dxy_regime(falling, when, 50) == "below"
    assert mc.flow_regime(series, when, 30) == "above"
    assert mc.flow_regime(falling, when, 30) == "below"
    assert mc.etf_regime([(stamp, 50.0) for stamp, _ in series], when, 5) == "above"
    assert mc.etf_regime([(stamp, -50.0) for stamp, _ in series], when, 5) == "below"
    assert mc.dxy_regime(None, when, 50) is None


def test_macro_load_series_reads_the_csv_and_stamps_the_next_day(tmp_path: Path) -> None:
    (tmp_path / "SPX_1d.csv").write_text("date,close\n2026-01-02,100\n2026-01-05,101\n", encoding="utf-8")
    series = mc.load_series("SPX", tmp_path)
    assert series[0] == (datetime(2026, 1, 3, tzinfo=timezone.utc), 100.0)
    assert series[1] == (datetime(2026, 1, 6, tzinfo=timezone.utc), 101.0)
    assert mc.load_series("NOPE", tmp_path) == []
    assert mc.load_series("SPX", tmp_path / "missing") == []


def test_squeeze_percentile_ranks_the_last_window() -> None:
    calm = _bars([100.0] * 230, width=0.1)
    assert mc.squeeze_percentile(calm, 20, 200) == pytest.approx(100.0)
    wide = _bars([100.0] * 229 + [100.0], width=0.1)
    wide[-1] = Bar(t=wide[-1].t, o=100.0, h=120.0, l=80.0, c=100.0, v=1.0)
    assert mc.squeeze_percentile(wide, 20, 200) == pytest.approx(100.0)
    assert mc.squeeze_percentile(calm[:100], 20, 200) is None
    # Before the signal bar: the wide bar at the end is not read yet.
    before = mc.squeeze_percentile_before(wide, wide[-1].t, 20, 200)
    assert before == pytest.approx(100.0)
    assert mc.squeeze_percentile_before(wide, wide[0].t, 20, 200) is None


def test_xs_momentum_percentile_ranks_the_coins() -> None:
    coins = {}
    for index, name in enumerate(("A", "B", "C", "D", "E", "F")):
        closes = [100.0 + index * 10.0 * step for step in range(200)]
        coins[name] = _bars(closes)
    when = coins["A"][-1].t
    assert mc.xs_momentum_percentile(coins, "F", when, 30) == pytest.approx(100.0)
    assert mc.xs_momentum_percentile(coins, "A", when, 30) == pytest.approx(100.0 / 6.0)
    assert mc.xs_momentum_percentile(coins, "ZZ", when, 30) is None
    assert mc.xs_momentum_percentile({"A": coins["A"], "B": coins["B"]}, "A", when, 30) is None
    assert mc.xs_momentum_percentile(None, "A", when, 30) is None


def test_spx_correlation_matches_the_daily_returns() -> None:
    bars = _bars([100.0 + index * 0.5 for index in range(260)])
    series = _daily_series(bars)
    corr = mc.spx_correlation(bars, series, bars[-1].t, 30)
    assert corr is not None
    assert corr == pytest.approx(1.0, abs=0.05)
    falling = [(stamp, 10000.0 / value) for stamp, value in series]
    assert mc.spx_correlation(bars, falling, bars[-1].t, 30) == pytest.approx(-1.0, abs=0.05)
    assert mc.spx_correlation(bars, None, bars[-1].t, 30) is None
    assert mc.spx_correlation(bars[:10], series, bars[9].t, 30) is None


# --- strategy filters -------------------------------------------------------


def test_squeeze_filter_blocks_compressed_and_expanded_breakouts() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    plain = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert plain.evaluate(_md(market)).signal is not None
    compressed = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "squeeze_bars": 20, "squeeze_min": 50}
    )
    out = compressed.evaluate(_md(market))
    assert out.signal is None
    assert "squeeze percentile" in _blocked(out)
    allowed = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "squeeze_bars": 20, "squeeze_max": 30}
    )
    assert allowed.evaluate(_md(market)).signal is not None
    wide = _bars([100 + i * 0.5 for i in range(239)] + [100 + i * 0.5 for i in range(239, 260)], width=0.1)
    for index in range(240, 260):
        close = wide[index].c
        wide[index] = Bar(t=wide[index].t, o=close, h=close + 6.0, l=close - 6.0, c=close, v=1.0)
    wide[-1] = Bar(t=wide[-1].t, o=wide[-1].c, h=wide[-1].c + 26.0, l=wide[-1].c + 14.0, c=wide[-1].c + 20.0, v=1.0)
    expanded = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "squeeze_bars": 20, "squeeze_max": 30}
    )
    out = expanded.evaluate(_md({"PRIMARY": wide}))
    assert out.signal is None
    assert "squeeze percentile" in _blocked(out)


def test_xs_momentum_filter_blocks_the_weak_side() -> None:
    primary = _breakout()
    strong = {"PRIMARY": primary}
    for index, name in enumerate(("A", "B", "C", "D", "E")):
        strong[name] = _bars([100.0 + index * 0.1 * step for step in range(len(primary))])
    with_mode = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "xs_momentum_days": 30,
            "xs_momentum_min": 50,
            "xs_mode": "with",
        }
    )
    assert with_mode.evaluate(_md(strong)).signal is not None
    against = ChannelTrendStrategy(
        {
            "channel": 5,
            "atr_period": 3,
            "filter": 10,
            "xs_momentum_days": 30,
            "xs_momentum_min": 50,
            "xs_mode": "against",
        }
    )
    out = against.evaluate(_md(strong))
    assert out.signal is None
    assert "cross-sectional momentum percentile" in _blocked(out)
    weak = {"PRIMARY": primary}
    for index, name in enumerate(("A", "B", "C", "D", "E")):
        weak[name] = _bars([100.0 + (index + 5) * 0.5 * step for step in range(len(primary))])
    out = with_mode.evaluate(_md(weak))
    assert out.signal is None
    assert "cross-sectional momentum percentile" in _blocked(out)


def test_spx_correlation_filter_blocks_high_correlation() -> None:
    bars = _breakout()
    series = _daily_series(bars)
    market = {"PRIMARY": bars}
    cap = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "spx_corr_days": 30, "spx_corr_max": 0.5}
    )
    out = cap.evaluate(_md(market, macro={"SPX": series}))
    assert out.signal is None
    assert "SPX correlation" in _blocked(out)
    floor = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "spx_corr_days": 30, "spx_corr_min": 0.5}
    )
    assert floor.evaluate(_md(market, macro={"SPX": series})).signal is not None
    assert cap.evaluate(_md(market)).signal is not None


def test_dxy_stables_and_etf_filters_block_the_wrong_regime() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    base = T0 - timedelta(days=60)
    rising = [(base + timedelta(days=index), 100.0 + index) for index in range(140)]
    falling = [(base + timedelta(days=index), 200.0 - index) for index in range(140)]
    dxy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "dxy_days": 50, "dxy_mode": "longs_below"}
    )
    out = dxy.evaluate(_md(market, macro={"DXY": rising}))
    assert out.signal is None
    assert "DXY above its SMA(50)" in _blocked(out)
    assert dxy.evaluate(_md(market, macro={"DXY": falling})).signal is not None
    stables = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "stables_days": 30, "stables_mode": "longs_below"}
    )
    out = stables.evaluate(_md(market, macro={"STABLES": rising}))
    assert out.signal is None
    assert "stablecoin supply above over 30 days" in _blocked(out)
    assert stables.evaluate(_md(market, macro={"STABLES": falling})).signal is not None
    etf = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "etf_days": 5, "etf_mode": "longs_below"}
    )
    out = etf.evaluate(_md(market, macro={"ETF_FLOW": [(stamp, 50.0) for stamp, _ in rising]}))
    assert out.signal is None
    assert "ETF net flow above over 5 days" in _blocked(out)
    assert etf.evaluate(_md(market, macro={"ETF_FLOW": [(stamp, -50.0) for stamp, _ in rising]})).signal is not None


def test_open_interest_and_funding_filters_block_the_crowded_side() -> None:
    bars = _breakout()
    market = {"PRIMARY": bars}
    oi = [(T0 + timedelta(days=index), 100.0 * (1.05**index)) for index in range(400)]
    change = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "oi_change_max": 3.0}
    )
    out = change.evaluate(_md(market, macro={"BTC_OI": oi}))
    assert out.signal is None
    assert "BTC open interest 24h change" in _blocked(out)
    rank = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "oi_percentile_max": 50}
    )
    out = rank.evaluate(_md(market, macro={"BTC_OI": oi}))
    assert out.signal is None
    assert "BTC open interest percentile" in _blocked(out)
    low = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "oi_percentile_min": 50}
    )
    assert low.evaluate(_md(market, macro={"BTC_OI": oi})).signal is not None
    funding = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "funding_max_bps": 3.0}
    )
    out = funding.evaluate(_md(market, funding_bps=5.0))
    assert out.signal is None
    assert "funding 5.0 bps above 3 bps" in _blocked(out)
    assert funding.evaluate(_md(market, funding_bps=1.0)).signal is not None
    assert funding.evaluate(_md(market)).signal is not None


def test_new_filters_raise_the_warmup() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    squeeze = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 200, "squeeze_bars": 20, "squeeze_max": 30}
    )
    assert squeeze.warmup_requirements().bars["*"] >= 221
    xs = ChannelTrendStrategy(
        {
            "channel": 30,
            "atr_period": 14,
            "filter": 200,
            "xs_momentum_days": 30,
            "xs_momentum_min": 50,
        }
    )
    assert xs.warmup_requirements().bars["*"] >= 182
    spx = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 200, "spx_corr_days": 30, "spx_corr_max": 0.5}
    )
    assert spx.warmup_requirements().bars["*"] >= 192


# --- journal features and attribution ---------------------------------------


def test_journal_features_carry_the_new_families() -> None:
    bars = _bars([100.0 + index * 0.5 for index in range(260)])
    xs = {"PRIMARY": bars}
    for index, name in enumerate(("A", "B", "C", "D", "E")):
        xs[name] = _bars([100.0 + index * 0.1 * step for step in range(len(bars))])
    base = T0 - timedelta(days=60)
    macro = {
        "SPX": _daily_series(bars),
        "DXY": [(base + timedelta(days=index), 100.0 + index) for index in range(140)],
        "STABLES": [(base + timedelta(days=index), 100.0 + index) for index in range(140)],
        "ETF_FLOW": [(base + timedelta(days=index), 50.0) for index in range(140)],
        "BTC_OI": [(base + timedelta(days=index), 100.0 * (1.05**index)) for index in range(400)],
    }
    when = bars[-1].t
    trade = {
        "symbol": "PRIMARY",
        "side": "long",
        "opened_ts": when,
        "closed_ts": when + timedelta(hours=8),
        "entry_price": 100.0,
        "exit_price": 105.0,
        "stop_price": 98.0,
        "r_multiple": 1.0,
        "pnl_net": 10.0,
        "exit_reason": "target",
    }
    row = jf.closed_features(trade, bars=bars, xs_bars=xs, macro=macro, funding_bps=4.0)
    assert row["squeeze_pct"] is not None
    assert row["xs_momentum_pct"] == pytest.approx(100.0)
    assert row["spx_corr"] is not None
    assert row["dxy_trend"] == "above"
    assert row["stables_flow_30d"] is not None and row["stables_flow_30d"] > 0
    assert row["etf_flow_5d"] == pytest.approx(250.0)
    assert row["oi_change_24h"] is not None and row["oi_change_24h"] > 3.0
    assert row["oi_percentile"] == pytest.approx(100.0)
    plain = jf.closed_features(trade, bars=bars)
    assert plain["squeeze_pct"] is not None
    assert plain["xs_momentum_pct"] is None
    assert plain["spx_corr"] is None
    assert plain["dxy_trend"] is None
    assert plain["etf_flow_5d"] is None
    assert plain["oi_change_24h"] is None


def test_attribution_groups_the_new_features() -> None:
    features = {
        1: {
            "squeeze_pct": 10.0,
            "xs_momentum_pct": 90.0,
            "spx_corr": 0.8,
            "dxy_trend": "above",
            "stables_flow_30d": 2.0,
            "etf_flow_5d": 500.0,
            "oi_change_24h": 5.0,
            "oi_percentile": 80.0,
        },
        2: {
            "squeeze_pct": 80.0,
            "xs_momentum_pct": 10.0,
            "spx_corr": 0.1,
            "dxy_trend": "below",
            "stables_flow_30d": -2.0,
            "etf_flow_5d": -500.0,
            "oi_change_24h": -5.0,
            "oi_percentile": 20.0,
        },
    }
    trades = [
        {"id": 1, "symbol": "BTC", "side": "long", "pnl_net": -10.0, "r_multiple": -1.0, "exit_reason": "stop"},
        {"id": 2, "symbol": "ETH", "side": "long", "pnl_net": 20.0, "r_multiple": 1.0, "exit_reason": "target"},
    ]
    summary = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    groups = summary["groups"]
    assert {bucket["key"] for bucket in groups["squeeze_bucket"]["buckets"]} == {"low", "high"}
    assert {bucket["key"] for bucket in groups["xs_bucket"]["buckets"]} == {"low", "high"}
    assert {bucket["key"] for bucket in groups["spx_corr_bucket"]["buckets"]} == {"low", "high"}
    assert {bucket["key"] for bucket in groups["dxy_bucket"]["buckets"]} == {"above", "below"}
    assert {bucket["key"] for bucket in groups["stables_bucket"]["buckets"]} == {"down", "up"}
    assert {bucket["key"] for bucket in groups["etf_bucket"]["buckets"]} == {"outflow", "inflow"}
    assert {bucket["key"] for bucket in groups["oi_bucket"]["buckets"]} == {"down", "up"}
    assert {bucket["key"] for bucket in groups["oi_pct_bucket"]["buckets"]} == {"low", "high"}


# --- agent catalog ----------------------------------------------------------


def test_family_of_new_knobs() -> None:
    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "squeeze_bars": 20, "squeeze_max": 30}) == "squeeze"
    assert agent.family_of({**base, "xs_momentum_days": 30, "xs_momentum_min": 50}) == "xs_momentum"
    assert agent.family_of({**base, "spx_corr_max": 0.5}) == "spx_corr"
    assert agent.family_of({**base, "dxy_mode": "longs_below"}) == "dxy"
    assert agent.family_of({**base, "stables_mode": "all_above"}) == "stables"
    assert agent.family_of({**base, "etf_mode": "longs_above"}) == "etf_flow"
    assert agent.family_of({**base, "oi_change_max": 3.0}) == "oi"
    assert agent.family_of({**base, "funding_max_bps": 3.0}) == "funding_extreme"


def test_new_rules_need_evidence() -> None:
    empty = {"trades": 0, "overall": {}, "groups": {}}
    for rule in (
        agent.rule_squeeze,
        agent.rule_xs_momentum,
        agent.rule_spx_corr,
        agent.rule_dxy,
        agent.rule_stables,
        agent.rule_etf,
        agent.rule_oi,
        agent.rule_funding_extreme,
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
            "squeeze_bucket": {"label": "squeeze percentile", "buckets": [_bucket("high")]},
            "xs_bucket": {"label": "cross-sectional momentum", "buckets": [_bucket("low")]},
            "spx_corr_bucket": {"label": "SPX correlation", "buckets": [_bucket("high")]},
            "dxy_bucket": {"label": "DXY vs SMA50", "buckets": [_bucket("above")]},
            "stables_bucket": {"label": "stablecoin supply", "buckets": [_bucket("down")]},
            "etf_bucket": {"label": "ETF flow", "buckets": [_bucket("outflow")]},
            "oi_bucket": {"label": "BTC open interest 24h", "buckets": [_bucket("up")]},
            "oi_pct_bucket": {"label": "BTC open interest percentile", "buckets": [_bucket("high")]},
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
        "squeeze",
        "xs_momentum",
        "spx_corr",
        "dxy",
        "stables",
        "etf_flow",
        "oi",
        "funding_extreme",
    }
    for item in proposals:
        assert item["why"]
        assert item["expected"]["statement"]
        assert item["params"]
        assert item["full_params"] != gate.BASE_PARAMS
        assert item["signature"]
    # The same evidence never proposes the same signature twice.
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


def test_prior_trials_counts_the_0_8_0_round() -> None:
    assert gate.PRIOR_TRIALS == 198
    assert agent.MAX_PROPOSALS == 4


# --- buy and hold and CSV export --------------------------------------------


def _settings(coins: tuple[str, ...] = ("BTC", "ETH")) -> Settings:
    base = Settings()
    template = SessionTemplate(
        name="CRYPTO24",
        timezone="UTC",
        open="00:00",
        close="23:59",
        weekdays=[0, 1, 2, 3, 4, 5, 6],
    )
    items = []
    for index, symbol in enumerate(coins):
        item = base.instruments.items[0].model_copy(
            update={
                "symbol": symbol,
                "role": "primary" if index == 0 else "context",
                "tick_size": 0.1,
                "tick_value": 0.001,
                "contract_size": 0.01,
                "venue_symbol": f"{symbol}-USDT-SWAP",
                "session_template": "CRYPTO24",
            }
        )
        items.append(item)
    base.instruments = base.instruments.model_copy(
        update={"items": items, "primary": coins[0], "templates": [template]}
    )
    base.risk = base.risk.model_copy(
        update={
            "max_stop_ticks": 400000,
            "max_units_per_trade": 300,
            "max_trades_per_day": 6,
            "close_at_session_end": False,
            "trade_window_start": "00:00",
            "trade_window_end": "23:59",
            "max_daily_loss_pct": 2.0,
            "max_drawdown_pct": 20.0,
            "soft_brakes": True,
        }
    )
    base.strategy.id = "reference"
    base.strategy.params = {}
    base.portfolio = base.portfolio.model_copy(
        update={"enabled": True, "symbols": list(coins)}
    )
    return base


def _write_coin(path: Path, symbol: str, closes: list[float], start: datetime) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
        for index, close in enumerate(closes):
            stamp = start + timedelta(hours=4 * index)
            writer.writerow([stamp.isoformat(), symbol, close, close + 0.1, close - 0.1, close, 1.0])


def _hold_dir(tmp_path: Path) -> Path:
    start = datetime(2026, 12, 23, tzinfo=timezone.utc)
    _write_coin(tmp_path / "BTC_4h.csv", "BTC", [100.0 + index for index in range(13)], start)
    _write_coin(tmp_path / "ETH_4h.csv", "ETH", [50.0 + 2.0 * index for index in range(13)], start)
    return tmp_path


def test_buy_hold_splits_the_capital_equally_across_the_coins(tmp_path: Path) -> None:
    data_dir = _hold_dir(tmp_path)
    settings = _settings()
    payload = buy_hold(settings, data_dir=data_dir)
    assert payload["available"] is True
    assert payload["start"] == PAPER_GOAL_START
    assert payload["end"] == "2026-12-25T00:00:00+00:00"
    assert payload["symbols"] == ["BTC", "ETH"]
    assert payload["initial"] == 25000.0
    coins = {coin["symbol"]: coin for coin in payload["coins"]}
    assert coins["BTC"]["start_price"] == 100.0
    assert coins["BTC"]["end_price"] == 112.0
    assert coins["BTC"]["return_pct"] == pytest.approx(12.0)
    assert coins["ETH"]["return_pct"] == pytest.approx(48.0)
    assert payload["equal_weight_pct"] == pytest.approx(30.0)
    assert payload["equal_weight_net"] == pytest.approx(7500.0)
    assert payload["btc_pct"] == pytest.approx(12.0)
    assert payload["equity"][0] == {"ts": PAPER_GOAL_START, "net": 0.0}
    assert payload["equity"][-1]["net"] == pytest.approx(7500.0)
    assert len(payload["equity"]) == 13
    assert payload["note"] == HOLD_NOTE
    assert "yardstick, not a trade" in payload["note"]


def test_buy_hold_reports_not_ready_without_a_window(tmp_path: Path) -> None:
    settings = _settings()
    empty = buy_hold(settings, data_dir=tmp_path)
    assert empty["available"] is False
    assert "no closed candles" in empty["reason"]
    assert empty["note"] == HOLD_NOTE
    start = datetime(2026, 12, 23, tzinfo=timezone.utc)
    _write_coin(tmp_path / "BTC_4h.csv", "BTC", [100.0], start)
    _write_coin(tmp_path / "ETH_4h.csv", "ETH", [50.0], start)
    single = buy_hold(settings, data_dir=tmp_path)
    assert single["available"] is False
    assert "no closed candles" in single["reason"]


def _trade(closed: datetime, pnl: float, r: float, **over) -> TradeRecord:
    base = {
        "symbol": "BTC",
        "side": "long",
        "units": 8,
        "entry_price": 47000.0,
        "exit_price": 47500.0,
        "stop_price": 46000.0,
        "target_price": 49000.0,
        "opened_ts": closed - timedelta(hours=8),
        "closed_ts": closed,
        "pnl_gross": pnl + 1.0,
        "fees": 1.0,
        "funding": 0.0,
        "pnl_net": pnl,
        "r_multiple": r,
        "exit_reason": "target" if pnl > 0 else "stop",
        "mode": "paper",
    }
    base.update(over)
    return TradeRecord(**base)


def _api_client(tmp_path: Path, settings: Settings):
    config = tmp_path / "config.json"
    config.write_text('{"auto_start": false}', encoding="utf-8")
    app = create_app(config_path=config, db_path=tmp_path / "api.db")
    client = TestClient(app)
    client.__enter__()
    client.app.state.configured_settings = settings
    return client


def test_paper_test_endpoint_returns_buy_hold_and_csv_exports(tmp_path: Path, monkeypatch) -> None:
    data_dir = _hold_dir(tmp_path)
    monkeypatch.setattr("server.paper_shadow.shadow_data_dir", lambda: data_dir)
    settings = _settings()
    client = _api_client(tmp_path, settings)
    try:
        store = client.app.state.store
        store.insert_trade(_trade(datetime(2026, 12, 24, 12, tzinfo=timezone.utc), 50.0, 1.0))
        store.insert_trade(
            _trade(datetime(2026, 12, 25, 4, tzinfo=timezone.utc), -20.0, -0.5, symbol="ETH", side="short")
        )
        body = client.get("/api/paper-test").json()
        hold = body["buy_hold"]
        assert hold["available"] is True
        assert hold["symbols"] == ["BTC", "ETH"]
        assert hold["equal_weight_pct"] == pytest.approx(30.0)
        assert hold["equity"][-1]["net"] == pytest.approx(7500.0)
        response = client.get("/api/paper-test/trades.csv")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert "ezur-paper-test-trades.csv" in response.headers["content-disposition"]
        rows = list(csv.DictReader(response.text.splitlines()))
        assert [row["symbol"] for row in rows] == ["BTC", "ETH"]
        assert rows[0]["status"] == "closed"
        assert rows[0]["pnl_net"] == "50.0"
        assert rows[0]["r_multiple"] == "1.0"
        assert rows[0]["exit_reason"] == "target"
        assert rows[0]["opened_ts"] == "2026-12-24T04:00:00Z"
        assert rows[0]["closed_ts"] == "2026-12-24T12:00:00Z"
        assert list(rows[0].keys()) == [
            "status",
            "symbol",
            "side",
            "units",
            "entry_price",
            "exit_price",
            "stop_price",
            "target_price",
            "opened_ts",
            "closed_ts",
            "pnl_net",
            "r_multiple",
            "exit_reason",
            "unrealized",
            "r_open",
        ]
        shadow_csv = client.get("/api/paper-shadow/trades.csv")
        assert shadow_csv.status_code == 200
        assert shadow_csv.headers["content-type"].startswith("text/csv")
        assert "ezur-paper-shadow-trades.csv" in shadow_csv.headers["content-disposition"]
        shadow_rows = list(csv.DictReader(shadow_csv.text.splitlines()))
        assert shadow_rows is not None
    finally:
        client.__exit__(None, None, None)


# --- round 0.9.0 report -----------------------------------------------------


def test_round_900_report_is_honest() -> None:
    report = json.loads(
        (ROOT / "docs" / "research" / "round-0.9.0-report.json").read_text(encoding="utf-8")
    )
    prereg = ROOT / "docs" / "research" / "round-0.9.0-preregistration.md"
    assert report["schema"] == "ezur-bot-round-0.9.0-report"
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
    assert report["memory"]["seeded"] == 60
    assert report["memory"]["prior_trials"] == 110
    assert report["memory"]["rounds"] == ["0.3.9", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"])
    assert report["baseline"]["summary"]["trades"] == 868
    assert report["baseline"]["cagr7"] == 58.13
    assert report["engine"]
    assert "macro/SPX_1d.csv" in report["data_sha256"]
    assert "macro/BTC_OI_1d.csv" in report["data_sha256"]
    assert report["hypotheses"]["proposals"] == len(report["proposals"]) >= 8
    families = {item["family"] for item in report["proposals"]}
    assert {
        "squeeze",
        "xs_momentum",
        "spx_corr",
        "dxy",
        "stables",
        "etf_flow",
        "oi",
        "funding_extreme",
    } <= families
    assert {item["source"] for item in report["proposals"]} == {"agent", "probe"}
    assert report["labels"]["proposals"] == "agent proposals and new family probes"
    for item in report["proposals"]:
        assert item["signature"]
        assert item["why"]
        assert item["expected"]["statement"]
        result = item["result"]
        assert result["passes"] is False
        assert result["failed"] == "base_28"
    assert report["decision"]["ship"] is False
    assert report["decision"]["name"] == "baseline"
    assert report["decision"]["stage"] == "baseline"
    assert report["decision"]["promoted_version"] is None
    assert report["chosen"]["name"] == "baseline"
    note = (ROOT / "docs" / "research" / "round-0.9.0.md").read_text(encoding="utf-8")
    assert "Ship: False" in note
    assert report["preregistration_sha256"] in note
    strategy = (ROOT / "docs" / "research" / "round-0.9.0-strategy.md").read_text(encoding="utf-8")
    assert "Ship: False" in strategy
