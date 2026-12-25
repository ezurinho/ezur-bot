"""Round 0.6.0: market regime filters, new data sources and the paper pace line."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from server import agent, agent_gate as gate, attribution, journal_features as jf
from server.config import SessionTemplate, Settings, load_settings
from server.db import Store
from server.models import Bar, SessionInfo, Tick
from server.portfolio_engine import PortfolioEngine
from server.research_lab import summarize
from server.strategy.base import MarketData
from server.strategy.channel_trend import ChannelTrendStrategy
from server.strategy.regime import btc_vol_percentile, ethbtc_regime, market_breadth_pct

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _bars(closes: list[float], width: float = 0.1, start: datetime = T0) -> list[Bar]:
    return [
        Bar(t=start + timedelta(hours=4 * index), o=c, h=c + width, l=c - width, c=c, v=1.0)
        for index, c in enumerate(closes)
    ]


def _daily_bars(returns: list[float], start_price: float = 100.0) -> list[Bar]:
    """Six 4h bars per day: the last one closes at the day's close."""
    out: list[Bar] = []
    price = start_price
    stamp = T0
    for change in returns:
        opened = price
        price = price * (1.0 + change)
        for index in range(6):
            close = price if index == 5 else opened
            out.append(
                Bar(
                    t=stamp + timedelta(hours=4 * index),
                    o=opened,
                    h=max(opened, close) + 0.01,
                    l=min(opened, close) - 0.01,
                    c=close,
                    v=1.0,
                )
            )
        stamp += timedelta(days=1)
    return out


def _md(bars: dict[str, list[Bar]], primary: str = "PRIMARY") -> MarketData:
    session = SessionInfo(id="s1", label="RTH", is_open=True, phase="open")
    return MarketData(
        session=session,
        clock=bars[primary][-1].t,
        primary=primary,
        bars=bars,
        context={"tick_size": 0.01},
    )


def _breakout_bars() -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(15)] + [112.0]
    return _bars(closes)


def _long_breakout_bars() -> list[Bar]:
    closes = [100 + i * 0.5 for i in range(219)] + [214.0]
    return _bars(closes)


# --- regime helpers ---------------------------------------------------------


def test_market_breadth_counts_symbols_above_their_sma200() -> None:
    up = _bars([100 + i * 0.5 for i in range(220)])
    down = _bars([200 - i * 0.5 for i in range(220)])
    when = up[-1].t
    assert market_breadth_pct({"BTC": up, "ETH": up, "SOL": down}, when) == pytest.approx(66.7)
    assert market_breadth_pct({"BTC": up, "ETH": down}, when) == pytest.approx(50.0)
    assert market_breadth_pct({"BTC": up}, when) is None
    assert market_breadth_pct({"BTC": up[:100], "ETH": up[:100]}, when) is None
    assert market_breadth_pct(None, when) is None


def test_ethbtc_regime_reads_the_ratio_against_its_sma200() -> None:
    btc = _bars([100.0] * 220)
    eth_up = _bars([10 + i * 0.05 for i in range(220)])
    eth_down = _bars([30 - i * 0.05 for i in range(220)])
    when = btc[-1].t
    assert ethbtc_regime({"BTC": btc, "ETH": eth_up}, when) == "above"
    assert ethbtc_regime({"BTC": btc, "ETH": eth_down}, when) == "below"
    assert ethbtc_regime({"BTC": btc}, when) is None
    assert ethbtc_regime({"BTC": btc[:100], "ETH": eth_up[:100]}, when) is None


def test_btc_vol_percentile_ranks_the_last_30_days() -> None:
    long_calm = [0.002 if index % 2 == 0 else -0.002 for index in range(400)]
    long_loud = [0.05 if index % 2 == 0 else -0.05 for index in range(400)]
    short_loud = [0.05 if index % 2 == 0 else -0.05 for index in range(30)]
    short_calm = [0.002 if index % 2 == 0 else -0.002 for index in range(30)]
    hot = _daily_bars(long_calm + short_loud)
    when = hot[-1].t
    assert btc_vol_percentile(hot, when) == pytest.approx(100.0, abs=0.1)

    quiet = _daily_bars(long_loud + short_calm)
    assert btc_vol_percentile(quiet, quiet[-1].t) == pytest.approx(0.0, abs=0.5)

    assert btc_vol_percentile(hot[:200], hot[199].t) is None
    assert btc_vol_percentile(None, when) is None


# --- strategy filters -------------------------------------------------------


def test_breadth_filter_blocks_entries_when_the_market_is_below_the_floor() -> None:
    primary = _long_breakout_bars()
    others = _bars([200 - i * 0.5 for i in range(len(primary))])
    market = {"PRIMARY": primary, "ETH": others, "SOL": others}
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "breadth_min": 50.0}
    )
    out = strategy.evaluate(_md(market))
    assert out.signal is None
    assert any("breadth" in (phase.detail or "") for phase in out.phases)

    off = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert off.evaluate(_md(market)).signal is not None


def test_breadth_cap_blocks_entries_when_every_coin_is_above_its_sma() -> None:
    primary = _long_breakout_bars()
    others = _bars([100 + i * 0.5 for i in range(len(primary))])
    market = {"PRIMARY": primary, "ETH": others, "SOL": others}
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "breadth_max": 70.0}
    )
    assert strategy.evaluate(_md(market)).signal is None


def test_ethbtc_filter_blocks_longs_when_eth_is_below_its_sma() -> None:
    primary = _long_breakout_bars()
    btc = _bars([100.0] * len(primary))
    eth_down = _bars([30 - i * 0.05 for i in range(len(primary))])
    market = {"PRIMARY": primary, "BTC": btc, "ETH": eth_down}
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "ethbtc_mode": "longs_above"}
    )
    out = strategy.evaluate(_md(market))
    assert out.signal is None
    assert any("ETH/BTC" in (phase.detail or "") for phase in out.phases)

    eth_up = _bars([10 + i * 0.05 for i in range(len(primary))])
    market_up = {"PRIMARY": primary, "BTC": btc, "ETH": eth_up}
    assert strategy.evaluate(_md(market_up)).signal is not None


def test_vol_percentile_filter_blocks_entries_in_a_volatility_spike() -> None:
    calm = [0.002 if index % 2 == 0 else -0.002 for index in range(370)]
    loud = [0.05 if index % 2 == 0 else -0.05 for index in range(30)]
    btc = _daily_bars(calm + loud)
    primary = _bars([100 + i * 0.5 for i in range(len(btc))])
    primary[-1] = Bar(
        t=primary[-1].t, o=primary[-1].o, h=primary[-1].c + 0.1, l=primary[-1].l, c=primary[-1].c + 5.0, v=1.0
    )
    market = {"PRIMARY": primary, "BTC": btc}
    strategy = ChannelTrendStrategy(
        {"channel": 5, "atr_period": 3, "filter": 10, "vol_percentile_max": 90.0}
    )
    out = strategy.evaluate(_md(market))
    assert out.signal is None
    assert any("volatility percentile" in (phase.detail or "") for phase in out.phases)

    off = ChannelTrendStrategy({"channel": 5, "atr_period": 3, "filter": 10})
    assert off.evaluate(_md(market)).signal is not None


def test_vol_percentile_filter_raises_the_warmup_to_a_full_year() -> None:
    plain = ChannelTrendStrategy({"channel": 30, "atr_period": 14, "filter": 200})
    assert plain.warmup_requirements().bars["*"] == 202
    filtered = ChannelTrendStrategy(
        {"channel": 30, "atr_period": 14, "filter": 200, "vol_percentile_max": 90.0}
    )
    assert filtered.warmup_requirements().bars["*"] >= 2400


# --- journal features and attribution ---------------------------------------


def test_journal_features_carry_breadth_and_ethbtc_regime() -> None:
    primary = _bars([100 + i * 0.5 for i in range(220)])
    eth = _bars([10 + i * 0.05 for i in range(220)])
    btc = _bars([100.0] * 220)
    market = {"PRIMARY": primary, "ETH": eth, "BTC": btc}
    when = primary[-1].t
    regime = jf.market_regime(market, when)
    assert regime["breadth_pct"] == pytest.approx(66.7)
    assert regime["ethbtc_regime"] == "above"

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
    row = jf.closed_features(trade, bars=primary, btc_bars=btc, market_bars=market)
    assert row["breadth_pct"] == pytest.approx(66.7)
    assert row["ethbtc_regime"] == "above"

    skipped = jf.skipped_features(
        {"ts": when, "side": "long", "entry": 100.0, "reason": "test"},
        bars=primary,
        btc_bars=btc,
        market_bars=market,
    )
    assert skipped["breadth_pct"] == pytest.approx(66.7)
    assert skipped["ethbtc_regime"] == "above"


def test_attribution_groups_breadth_and_ethbtc() -> None:
    trades = []
    features = {}
    for index in range(6):
        trades.append(
            {
                "id": index + 1,
                "symbol": "BTC",
                "side": "long",
                "pnl_net": 100.0 if index < 2 else -40.0,
                "r_multiple": 2.0 if index < 2 else -1.0,
                "exit_reason": "trailing" if index < 2 else "stop",
                "opened_ts": "2026-03-10T00:00:00+00:00",
                "closed_ts": "2026-03-12T00:00:00+00:00",
            }
        )
        features[index + 1] = {
            "symbol": "BTC",
            "side": "long",
            "exit_reason": "trailing" if index < 2 else "stop",
            "weekday": 1,
            "hour": 4,
            "month": 3,
            "regime": "above_normal",
            "btc_trend": "above",
            "btc_vol_bucket": "normal",
            "atr_pct": 2.0,
            "adx": 35.0,
            "rsi": 55.0,
            "funding_bps": 0.5,
            "correlation": 0.9,
            "breakout_atr": 0.5,
            "tide_distance_pct": 2.0,
            "hold_hours": 48.0,
            "channel_side": "above",
            "volume_ratio": 1.2,
            "body_position": 0.8,
            "momentum_30d_pct": 0.0,
            "breadth_pct": 20.0 if index < 2 else 50.0 if index < 4 else 90.0,
            "ethbtc_regime": "below" if index < 3 else "above",
            "mfe_r": 3.0,
            "mae_r": 0.3,
            "giveback_r": 1.0,
            "capture": 0.7,
            "tags": [],
            "note": "",
        }
    out = attribution.summarize_attribution(trades, features, {}, [], mode="paper")
    breadth = {bucket["key"]: bucket for bucket in out["groups"]["breadth_bucket"]["buckets"]}
    assert breadth["low"]["trades"] == 2
    assert breadth["mid"]["trades"] == 2
    assert breadth["high"]["trades"] == 2
    ethbtc = {bucket["key"]: bucket for bucket in out["groups"]["ethbtc_bucket"]["buckets"]}
    assert ethbtc["below"]["trades"] == 3
    assert ethbtc["above"]["trades"] == 3


# --- agent ------------------------------------------------------------------


def _bucket(key: str, trades: int, expectancy: float, net: float) -> dict:
    return {
        "key": key,
        "label": key,
        "trades": trades,
        "win_rate": 0.2,
        "expectancy_r": expectancy,
        "profit_factor": 0.4,
        "net": net,
    }


def test_agent_proposes_breadth_and_ethbtc_rules() -> None:
    att = {
        "trades": 100,
        "overall": {"trades": 100, "capture_pct": 50.0, "left_on_table_r": 0.0},
        "groups": {
            "breadth_bucket": {
                "buckets": [
                    _bucket("low", 30, -0.4, -900.0),
                    _bucket("mid", 40, 0.2, 800.0),
                    _bucket("high", 30, 0.3, 1200.0),
                ]
            },
            "ethbtc_bucket": {
                "buckets": [
                    _bucket("below", 40, -0.35, -800.0),
                    _bucket("above", 60, 0.3, 1500.0),
                ]
            },
        },
    }
    breadth_rules = agent.rule_breadth(att, dict(gate.BASE_PARAMS))
    breadth_names = [item["name"] for item in breadth_rules]
    assert breadth_names == ["Market breadth floor 30%", "Market breadth floor 50%"]
    assert breadth_rules[0]["params"] == {"breadth_min": 30.0}
    assert breadth_rules[0]["family"] == "breadth"
    ethbtc_rules = agent.rule_ethbtc(att, dict(gate.BASE_PARAMS))
    ethbtc_names = [item["name"] for item in ethbtc_rules]
    assert ethbtc_names == [
        "Longs only when ETH/BTC is above its SMA(200)",
        "All entries only when ETH/BTC is above its SMA(200)",
    ]
    assert ethbtc_rules[0]["params"] == {"ethbtc_mode": "longs_above"}
    assert ethbtc_rules[0]["family"] == "ethbtc"
    candidates = agent.propose(att, [], max_proposals=3, baseline_params=gate.BASE_PARAMS)
    assert any(item["family"] in {"breadth", "ethbtc"} for item in candidates)

    base = dict(gate.BASE_PARAMS)
    assert agent.family_of({**base, "breadth_min": 30.0}) == "breadth"
    assert agent.family_of({**base, "ethbtc_mode": "longs_above"}) == "ethbtc"
    assert agent.family_of({**base, "vol_percentile_max": 80.0}) == "vol_percentile"
    assert agent.family_of({**base, "vol_percentile_min": 20.0}) == "vol_percentile"


# --- research lab -----------------------------------------------------------


def test_research_lab_summarize_reads_the_new_families() -> None:
    report = {
        "schema": "ezur-bot-round-0.6.0-report",
        "tested_line": "39 ideas tested",
        "hypotheses": {"breadth": 8, "ethbtc": 6, "crowd": 6, "sentiment": 6, "onchain": 6, "vol": 6, "timeframe": 1},
        "labels": {
            "breadth": "market breadth filters",
            "ethbtc": "ETH/BTC regime filters",
            "crowd": "aggregate funding regime filters",
            "sentiment": "Fear & Greed filters",
            "onchain": "on-chain active address filters",
            "vol": "volatility percentile filters",
            "timeframe": "one-day timeframe variants",
        },
        "baseline": {"summary": {"pnl_net": 483584.25, "trades": 922}, "cagr7": 53.79},
        "breadth": {"skip_longs_breadth_lt_20": {"passes": False, "removed": 147, "cagr7": 51.57, "summary": {"pnl_net": 434500.31}}},
        "ethbtc": {"skip_longs_ethbtc_below": {"passes": False, "removed": 1195, "cagr7": 36.74, "summary": {"pnl_net": 198510.06}}},
        "crowd": {"skip_longs_funding_p90": {"passes": False, "removed": 586, "cagr7": 43.72, "summary": {"pnl_net": 291602.54}}},
        "sentiment": {"skip_all_fng_le_10": {"passes": False, "removed": 68, "cagr7": 54.80, "summary": {"pnl_net": 507505.57}}},
        "onchain": {"skip_shorts_onchain_above": {"passes": False, "removed": 1277, "cagr7": 53.87, "summary": {"pnl_net": 485569.13}}},
        "vol": {"skip_all_vol_pct_gt_90": {"passes": True, "removed": 369, "cagr7": 58.13, "summary": {"pnl_net": 593086.23}}},
        "timeframe": {"timeframe_1d": {"passes": False, "removed": 0, "cagr7": 12.65, "summary": {"pnl_net": 32546.97}}},
        "chosen": {"name": "skip_all_vol_pct_gt_90", "stage": "vol", "cagr7": 58.13, "summary": {"pnl_net": 593086.23}},
        "decision": {"ship": True, "reason": "skip_all_vol_pct_gt_90 passed every bar with the highest 7-year CAGR"},
        "engine": {"2026_only": {"match": {"accepted": True}}},
    }
    out = summarize(report, "round-0.6.0-report.json")
    assert out["tested"] == 7
    assert out["passed"] == 1
    assert list(out["hypotheses"]) == [
        "rules",
        "strategy",
        "crowd",
        "breadth",
        "ethbtc",
        "vol",
        "sentiment",
        "onchain",
        "timeframe",
    ]
    assert out["hypotheses"]["breadth"] == 8
    assert out["hypotheses"]["timeframe"] == 1
    assert out["labels"]["onchain"] == "on-chain active address filters"
    assert len(out["breadth"]) == 1
    assert out["vol"][0]["passes"] is True
    assert out["engine_match"] is True
    assert out["decision"]["ship"] is True


# --- feed: long backfill ----------------------------------------------------


def test_binance_backfill_paginates_to_the_requested_history(monkeypatch) -> None:
    from server.market import fresh

    now = datetime(2026, 12, 22, 12, 30, tzinfo=timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    step = 4 * 3600 * 1000
    calls: list[dict] = []

    def fake(url, params, timeout):
        calls.append(dict(params))
        limit = int(params["limit"])
        end = int(params["endTime"]) if "endTime" in params else now_ms
        rows = []
        if "endTime" not in params:
            # The newest page carries the candle still in progress: one less closed bar.
            opened = now_ms - step + 1000
            rows.append([opened, "1", "2", "0.5", "1.5", "10", opened + step - 1])
            end = opened
            limit -= 1
        for index in range(limit):
            opened = end - step * (index + 1)
            rows.append([opened, "1", "2", "0.5", "1.5", "10", opened + step - 1])
        rows.reverse()
        return rows

    monkeypatch.setattr(fresh, "_request_json", fake)
    bars = fresh.fetch_from_source("binance", "BTC", "4h", 2500, now=now)
    assert len(bars) == 2500
    assert len(calls) == 3
    assert "endTime" in calls[1] and "endTime" in calls[2]
    assert [bar.t for bar in bars] == sorted(bar.t for bar in bars)
    assert len({bar.t for bar in bars}) == 2500


def test_okx_backfill_paginates_with_after(monkeypatch) -> None:
    from server.market import fresh

    now = datetime(2026, 12, 22, 12, 30, tzinfo=timezone.utc)
    now_ms = int(now.timestamp() * 1000)
    step = 4 * 3600 * 1000
    calls: list[dict] = []

    def fake(url, params, timeout):
        calls.append(dict(params))
        limit = int(params["limit"])
        after = int(params["after"]) if "after" in params else now_ms
        rows = []
        if "after" not in params:
            # The newest page carries the candle still in progress: one less closed bar.
            opened = now_ms - step + 1000
            rows.append([str(opened), "1", "2", "0.5", "1.5", "10", "0", "0", "0"])
            after = opened
            limit -= 1
        for index in range(limit):
            opened = after - step * (index + 1)
            rows.append([str(opened), "1", "2", "0.5", "1.5", "10", "0", "0", "1"])
        return {"code": "0", "data": rows}

    monkeypatch.setattr(fresh, "_request_json", fake)
    bars = fresh.fetch_from_source("okx", "BTC", "4h", 700, now=now)
    assert len(bars) == 700
    assert len(calls) == 3
    assert "after" in calls[1] and "after" in calls[2]


def test_fallback_keeps_the_longest_history_for_a_long_backfill(monkeypatch) -> None:
    from server.market import fresh

    def fake(source, symbol, interval, limit, **kwargs):
        size = min(limit, {"okx": 300, "binance": 2432, "kraken": 720, "coinbase": 300}[source])
        return [_bars([100.0])[0].model_copy(update={"t": T0 + timedelta(hours=4 * index)}) for index in range(size)]

    monkeypatch.setattr(fresh, "fetch_from_source", fake)
    bars, source = fresh.fetch_with_fallback("BTC", "4h", 2432)
    assert source == "binance"
    assert len(bars) == 2432

    short, short_source = fresh.fetch_with_fallback("BTC", "4h", 240)
    assert short_source == "okx"
    assert len(short) == 240


def test_refresh_market_cache_keeps_the_cached_history(tmp_path: Path) -> None:
    from server.market import fresh

    now = datetime(2026, 12, 22, 12, 30, tzinfo=timezone.utc)
    cached = [_bars([100.0])[0].model_copy(update={"t": T0 + timedelta(hours=4 * index)}) for index in range(10)]
    fresh.write_market_cache("BTC", "4h", cached, source="binance", directory=tmp_path, now=now)
    newer = [_bars([100.0])[0].model_copy(update={"t": T0 + timedelta(hours=4 * index)}) for index in range(10, 13)]

    def fetcher(symbol, interval, limit):
        return list(newer), "okx"

    result = fresh.refresh_market_cache(["BTC"], "4h", 12, directory=tmp_path, fetcher=fetcher, now=now)
    assert len(result["bars"]["BTC"]) == 12
    assert result["bars"]["BTC"][-1].t == newer[-1].t
    assert result["bars"]["BTC"][0].t == cached[1].t


# --- portfolio engine: every member sees the whole market -------------------


def _portfolio_settings() -> Settings:
    base = Settings()
    template = SessionTemplate(
        name="CRYPTO24", timezone="UTC", open="00:00", close="23:59", weekdays=[0, 1, 2, 3, 4, 5, 6]
    )
    items = []
    for index, symbol in enumerate(("BTC", "ETH")):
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
        update={"items": items, "primary": "BTC", "templates": [template]}
    )
    base.strategy.id = "channel_trend"
    base.strategy.params = {"channel": 30, "atr_period": 14, "filter": 200}
    base.portfolio = base.portfolio.model_copy(
        update={"enabled": True, "symbols": ["BTC", "ETH"], "selection": "fixed"}
    )
    return base


def test_portfolio_members_read_every_market_bar() -> None:
    settings = _portfolio_settings()
    engine = PortfolioEngine(settings, Store(":memory:"), feed=None, strategy=None)
    assert set(engine._shared_bars or {}) == {"BTC", "ETH"}
    assert engine._bar_source()["BTC"] is engine._bars["BTC"]
    member = engine._members["ETH"]
    assert set(member._bar_source()) == {"BTC", "ETH"}
    assert member._bar_source()["ETH"] is member._bars["ETH"]
    assert member._bar_source()["BTC"] is engine._bars["BTC"]
    bar = Bar(t=T0, o=100.0, h=101.0, l=99.0, c=100.5, v=10.0)
    tick = Tick(
        ts=T0 + timedelta(hours=4),
        bars={"BTC": bar, "ETH": bar.model_copy(update={"c": 10.5})},
        live=False,
    )
    engine._process(tick)
    assert len(engine._bars["BTC"]) == 1
    assert len(member._bars["ETH"]) == 1
    assert member._bar_source()["BTC"] == engine._bars["BTC"]
    assert member._market_bars()["BTC"] == engine._bars["BTC"]
    assert member._market_bars()["ETH"] == member._bars["ETH"]


# --- report -----------------------------------------------------------------


def test_round_0_6_0_report_is_honest() -> None:
    root = Path(__file__).resolve().parents[1]
    report_path = root / "docs" / "research" / "round-0.6.0-report.json"
    prereg = root / "docs" / "research" / "round-0.6.0-preregistration.md"
    note = root / "docs" / "research" / "round-0.6.0.md"
    strategy = root / "docs" / "research" / "round-0.6.0-strategy.md"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["preregistration_sha256"] == hashlib.sha256(prereg.read_bytes()).hexdigest()
    assert report["schema"] == "ezur-bot-round-0.6.0-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}

    baseline = report["baseline"]
    assert baseline["summary"]["trades"] == 922
    assert baseline["summary"]["pnl_net"] == pytest.approx(483584.25, abs=0.01)
    assert baseline["cagr7"] == pytest.approx(53.79, abs=0.01)
    assert baseline["summary"]["max_drawdown_peak_pct"] == pytest.approx(14.97, abs=0.01)
    assert baseline["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(15.74, abs=0.01)
    assert baseline["fresh"]["pnl_net"] == pytest.approx(73235.50, abs=0.01)
    assert baseline["fresh"]["marked_max_drawdown_peak_pct"] == pytest.approx(26.21, abs=0.01)

    assert len(report["breadth"]) == 8
    assert len(report["ethbtc"]) == 6
    assert len(report["crowd"]) == 6
    assert len(report["sentiment"]) == 6
    assert len(report["onchain"]) == 6
    assert len(report["vol"]) == 6
    assert len(report["timeframe"]) == 1
    assert report["hypotheses"] == {
        "breadth": 8,
        "ethbtc": 6,
        "crowd": 6,
        "sentiment": 6,
        "onchain": 6,
        "vol": 6,
        "timeframe": 1,
    }
    assert "8 market breadth filters" in report["tested_line"]
    assert "6 Fear & Greed filters" in report["tested_line"]
    assert "1 one-day timeframe variant" in report["tested_line"]
    assert all(item["passes"] is False for item in report["breadth"].values())
    assert all(item["passes"] is False for item in report["ethbtc"].values())
    assert all(item["passes"] is False for item in report["crowd"].values())
    assert all(item["passes"] is False for item in report["onchain"].values())
    assert all(item["passes"] is False for item in report["timeframe"].values())
    assert report["sentiment"]["skip_all_fng_le_10"]["passes"] is True
    assert report["sentiment"]["skip_all_fng_le_10"]["full_40"]["passes"] is False
    assert report["vol"]["skip_all_vol_pct_gt_90"]["passes"] is True
    assert report["vol"]["skip_all_vol_pct_gt_90"]["full_40"]["passes"] is True
    assert report["vol"]["skip_all_vol_pct_gt_80"]["passes"] is True
    assert report["vol"]["skip_all_vol_pct_gt_80"]["full_40"]["passes"] is True

    chosen = report["chosen"]
    assert chosen["name"] == "skip_all_vol_pct_gt_90"
    assert chosen["stage"] == "vol"
    assert chosen["strategy_params"]["vol_percentile_max"] == pytest.approx(90.0)
    assert chosen["summary"]["pnl_net"] == pytest.approx(593086.23, abs=0.01)
    assert chosen["summary"]["max_drawdown_peak_pct"] == pytest.approx(13.38, abs=0.01)
    assert chosen["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(14.00, abs=0.01)
    assert chosen["cagr7"] == pytest.approx(58.13, abs=0.01)
    assert report["robustness"]["summary"]["pnl_net"] == pytest.approx(459655.30, abs=0.01)
    assert report["fresh"]["chosen"]["pnl_net"] == pytest.approx(90104.48, abs=0.01)
    assert report["fresh"]["chosen"]["marked_max_drawdown_peak_pct"] == pytest.approx(24.69, abs=0.01)

    match_2026 = report["engine"]["2026_only"]["match"]
    assert match_2026["within_5pct"] is True
    assert match_2026["net_diff_pct"] <= 5.0
    assert match_2026["trades_diff_pct"] <= 5.0
    match_long = report["engine"]["2024_2026"]["match"]
    assert match_long["accepted"] is True
    assert match_long["trades_diff_pct"] <= 5.0
    assert match_long["net_diff_pct"] <= 10.0
    assert match_long["explained"] is True
    assert report["monte_carlo"]["runs"] == 2000
    assert report["monte_carlo"]["seed"] == 1
    assert report["walk_forward"]["positive_folds"] == 5
    assert report["multiple_testing"]["trials"] == 69

    assert report["decision"]["ship"] is True
    assert report["decision"]["name"] == "skip_all_vol_pct_gt_90"
    assert report["decision"]["stage"] == "vol"
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["monte_carlo_ok"] is True
    assert report["decision"]["walk_forward_ok"] is True
    assert report["decision"]["multiple_testing_ok"] is True

    note_text = note.read_text(encoding="utf-8")
    assert "skip_all_vol_pct_gt_90" in note_text
    strategy_text = strategy.read_text(encoding="utf-8")
    assert "Ship: yes." in strategy_text

    profile = load_settings(root / "profiles" / "okx" / "config.json")
    assert profile.strategy.params["vol_percentile_max"] == pytest.approx(90.0)
    assert profile.strategy.params["excluded_entry_weekdays"] == [6]
    assert profile.feed.backfill_bars >= 2400
    preset = load_settings(root / "config" / "okx-4h-trend.json")
    assert preset.strategy == profile.strategy
    validation = load_settings(root / "config" / "okx-validation.json")
    assert validation.strategy == profile.strategy
