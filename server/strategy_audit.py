"""Look-ahead and recursive-indicator audits for the trading strategies.

Freqtrade ships two analyzers that this repo was missing:

* Look-ahead analyzer: runs the strategy on the full data and on data cut at
  several cutoffs. If the output at a bar before the cutoff changes when the
  future bars are removed, the strategy read data from the future.
* Recursive-indicator analyzer: runs the strategy and the indicator library on
  the full history and on shorter suffixes. If a value at the same bar changes
  with the start of the history, the indicator depends on old bars and a
  backtest value would differ from a live run with a shorter warmup.

The audit runs offline on a deterministic synthetic market in a few seconds.
It also runs two canary bugs (a strategy that reads the last macro point
regardless of the clock and a strategy seeded with the first bar of its
history) and fails when the analyzer does not catch them, so a green audit
means the check is alive.
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import random
import tempfile
import time
from bisect import bisect_right
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .models import Bar, SessionInfo
from .strategy import indicators as ind
from .strategy.base import MarketData, Signal, StrategyOutput, Warmup

ROOT = Path(__file__).resolve().parents[1]
RESULT_RELATIVE = Path("config") / "strategy-audit.json"
PROFILE_RELATIVE = Path("profiles") / "okx" / "config.json"
PRIMARY = "AUDIT"
PEERS = ("BTC", "PEER")
MACRO_KEY = "SPX"
STEP_HOURS = 4
DEFAULT_CUTOFFS = (0.6, 0.8, 0.95)
FAST_PARAMS: dict[str, Any] = {
    "vol_percentile_max": 0.0,
    "vol_percentile_min": 0.0,
    "filter": 50,
    "channel": 20,
    "atr_period": 14,
    "filter_slope_bars": 10,
    "ma_sep_fast": 20,
    "ma_sep_min": 0.0,
    "adx_period": 14,
    "squeeze_bars": 0,
    "momentum_days": 0,
    "vol_period": 0,
}
REQUIRED_PROBES = ("highest_30", "lowest_30", "atr_14", "sma_200", "sma_50", "adx_14")


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _result_path(root: Path | None = None) -> Path:
    return (Path(root) if root is not None else ROOT) / RESULT_RELATIVE


def synthetic_bars(
    count: int = 800,
    *,
    start: datetime | None = None,
    step_hours: int = STEP_HOURS,
    seed: int = 7,
    base: float = 100.0,
    vol: float = 0.012,
) -> list[Bar]:
    """A deterministic 4h market: trends, shocks and volume clusters, no network."""
    rng = random.Random(seed)
    stamp = start or datetime(2024, 1, 1, tzinfo=timezone.utc)
    price = float(base)
    trend = 0.0
    bars: list[Bar] = []
    for index in range(count):
        if index % 90 == 0:
            trend = rng.uniform(-0.0025, 0.003)
        shock = rng.gauss(trend, vol)
        o = round(price, 6)
        c = round(max(0.01, price * (1.0 + shock)), 6)
        wick = max(0.000001, abs(rng.gauss(0.0, vol * 0.5)) * price)
        high = round(max(o, c) + wick, 6)
        low = round(max(0.000001, min(o, c) - wick), 6)
        volume = round(max(1.0, rng.uniform(500.0, 2500.0) * (1.0 + abs(shock) * 25.0)), 2)
        bars.append(Bar(t=stamp, o=o, h=high, l=low, c=c, v=volume))
        price = c
        stamp += timedelta(hours=step_hours)
    return bars


def synthetic_macro(bars: list[Bar], *, seed: int = 11) -> list[tuple[datetime, float]]:
    """A daily macro series stamped at D + 1 day 00:00 UTC, like the real macro files."""
    if not bars:
        return []
    rng = random.Random(seed)
    stamp = bars[0].t.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=70)
    last = bars[-1].t + timedelta(days=2)
    series: list[tuple[datetime, float]] = []
    value = 4800.0
    while stamp <= last:
        value = max(1.0, value * (1.0 + rng.gauss(0.0003, 0.008)))
        series.append((stamp + timedelta(days=1), round(value, 4)))
        stamp += timedelta(days=1)
    return series


def synthetic_context(bars: list[Bar], *, seed: int = 11) -> dict[str, Any]:
    """The macro context the engine hands to the strategy, built from the same clock."""
    spx = synthetic_macro(bars, seed=seed)
    dxy = [(stamp, round(100.0 + 4.0 * math.sin(index / 9.0), 4)) for index, (stamp, _) in enumerate(spx)]
    return {"macro": {MACRO_KEY: spx, "DXY": dxy}, "tick_size": 0.01}


def synthetic_market(
    count: int,
    *,
    seed: int = 7,
) -> tuple[dict[str, list[Bar]], dict[str, Any]]:
    """Three coins on the same clock plus the macro context."""
    primary = synthetic_bars(count, seed=seed)
    btc = synthetic_bars(count, seed=seed + 101, base=64000.0, vol=0.011)
    peer = synthetic_bars(count, seed=seed + 202, base=25.0, vol=0.015)
    bars = {PRIMARY: primary, "BTC": btc, "PEER": peer}
    return bars, synthetic_context(primary, seed=seed + 303)


def _session() -> SessionInfo:
    return SessionInfo(id="audit", label="Audit", is_open=True, phase="open")


def output_fingerprint(output: StrategyOutput) -> dict[str, Any]:
    """The part of a strategy output a look-ahead bug would change."""
    signal = output.signal
    return {
        "state": output.state,
        "signal": None
        if signal is None
        else {
            "key": signal.key,
            "side": signal.side,
            "stop": round(float(signal.stop_price), 8),
            "strength": None if signal.strength is None else round(float(signal.strength), 8),
            "reason": signal.reason,
        },
        "rejection": dict(output.rejection or {}),
    }


def _truncate_bars(series: list[Bar], cutoff: datetime) -> list[Bar]:
    stamps = [bar.t for bar in series]
    return series[: bisect_right(stamps, cutoff)]


def _truncate_series(
    series: list[tuple[datetime, float]],
    cutoff: datetime,
) -> list[tuple[datetime, float]]:
    stamps = [item[0] for item in series]
    return series[: bisect_right(stamps, cutoff)]


def _truncate_context(context: dict[str, Any], cutoff: datetime) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in context.items():
        if key == "macro" and isinstance(value, dict):
            out[key] = {
                name: _truncate_series(series, cutoff) if isinstance(series, list) else series
                for name, series in value.items()
            }
        elif (
            isinstance(value, list)
            and value
            and isinstance(value[0], tuple)
            and isinstance(value[0][0], datetime)
        ):
            out[key] = _truncate_series(value, cutoff)
        else:
            out[key] = value
    return out


def replay_strategy(
    strategy: Any,
    bars_by_symbol: dict[str, list[Bar]],
    *,
    primary: str = PRIMARY,
    context: dict[str, Any] | None = None,
    upto: int | None = None,
) -> list[tuple[datetime, dict[str, Any]]]:
    """Evaluate the strategy once per closed primary bar, like the engine does.

    The primary sees only the bars closed at its clock. The peers and the macro
    context are passed whole, the shape the single-symbol backtest uses, so a
    strategy that reads them without slicing by time is caught by the audit.
    """
    series = bars_by_symbol.get(primary) or []
    total = len(series) if upto is None else min(int(upto), len(series))
    session = _session()
    records: list[tuple[datetime, dict[str, Any]]] = []
    for index in range(1, total + 1):
        now = series[index - 1].t
        bars = {symbol: list(values) for symbol, values in bars_by_symbol.items()}
        bars[primary] = list(series[:index])
        md = MarketData(
            session=session,
            clock=now,
            primary=primary,
            bars=bars,
            params=strategy.params,
            context=context or {},
        )
        records.append((now, output_fingerprint(strategy.evaluate(md))))
    return records


def lookahead_analysis(
    factory: Callable[[], Any],
    bars_by_symbol: dict[str, list[Bar]],
    *,
    primary: str = PRIMARY,
    context: dict[str, Any] | None = None,
    cutoffs: tuple[float, ...] = DEFAULT_CUTOFFS,
) -> dict[str, Any]:
    """Compare the strategy on full data with data cut at several cutoffs."""
    series = bars_by_symbol.get(primary) or []
    if len(series) < 10:
        return {"ok": False, "detail": "not enough bars for the look-ahead audit", "mismatches": [], "cutoffs": []}
    context = context or {}
    full = replay_strategy(factory(), bars_by_symbol, primary=primary, context=context)
    full_by_ts = {stamp: fp for stamp, fp in full}
    mismatches: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    checked = 0
    for fraction in cutoffs:
        index = max(2, min(len(series) - 1, int(round(len(series) * fraction))))
        cutoff_ts = series[index - 1].t
        truncated_bars = {
            symbol: _truncate_bars(values, cutoff_ts) for symbol, values in bars_by_symbol.items()
        }
        partial = replay_strategy(
            factory(),
            truncated_bars,
            primary=primary,
            context=_truncate_context(context, cutoff_ts),
        )
        changed = 0
        for stamp, fp in partial:
            expected = full_by_ts.get(stamp)
            checked += 1
            if expected != fp:
                changed += 1
                if len(mismatches) < 8:
                    mismatches.append(
                        {
                            "ts": stamp.isoformat(),
                            "cutoff": cutoff_ts.isoformat(),
                            "full": expected,
                            "truncated": fp,
                        }
                    )
        rows.append(
            {
                "fraction": fraction,
                "cutoff": cutoff_ts.isoformat(),
                "bars": len(partial),
                "changed": changed,
            }
        )
    ok = not mismatches
    detail = (
        f"{checked} bar outputs match on full and truncated data at {len(cutoffs)} cutoffs"
        if ok
        else (
            f"{len(mismatches)} look-ahead mismatch(es): the output at a bar changed when later bars "
            f"were removed (first at {mismatches[0]['ts']})"
        )
    )
    return {"ok": ok, "detail": detail, "checked": checked, "cutoffs": rows, "mismatches": mismatches}


def state_analysis(
    factory: Callable[[], Any],
    bars_by_symbol: dict[str, list[Bar]],
    *,
    primary: str = PRIMARY,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Replay twice with the same instance: the output must not depend on past calls."""
    context = context or {}
    strategy = factory()
    first = replay_strategy(strategy, bars_by_symbol, primary=primary, context=context)
    second = replay_strategy(strategy, bars_by_symbol, primary=primary, context=context)
    changed = [stamp.isoformat() for (stamp, a), (_, b) in zip(first, second, strict=True) if a != b]
    ok = not changed
    detail = (
        f"{len(first)} bar outputs repeat exactly on a second pass with the same instance"
        if ok
        else f"the strategy keeps state between calls: {len(changed)} bar outputs changed on a second pass (first at {changed[0]})"
    )
    return {"ok": ok, "detail": detail, "checked": len(first), "changed": changed[:8]}


def convergence_analysis(
    factory: Callable[[], Any],
    bars_by_symbol: dict[str, list[Bar]],
    *,
    primary: str = PRIMARY,
    context: dict[str, Any] | None = None,
    starts: tuple[int, ...] = (0, 120, 240, 360),
    tail: int = 60,
) -> dict[str, Any]:
    """Evaluate the strategy on the full history and on shorter suffixes.

    The outputs at the last `tail` bars must not change with the start of the
    history; when they do, an indicator is recursive or badly seeded.
    """
    series = bars_by_symbol.get(primary) or []
    context = context or {}
    strategy = factory()
    try:
        warmup = int((strategy.warmup_requirements().bars or {}).get("*", 0) or 0)
    except Exception:  # noqa: BLE001 - a strategy without warmup still audits
        warmup = 0
    full = replay_strategy(factory(), bars_by_symbol, primary=primary, context=context)
    full_by_ts = {stamp: fp for stamp, fp in full}
    mismatches: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    checked = 0
    for start in starts:
        if start <= 0:
            rows.append({"start": 0, "bars": len(series), "checked": 0, "mismatches": 0, "skipped": False})
            continue
        if start >= len(series):
            continue
        cutoff_ts = series[start].t
        suffix = {
            symbol: [bar for bar in values if bar.t >= cutoff_ts]
            for symbol, values in bars_by_symbol.items()
        }
        length = len(suffix.get(primary) or [])
        if length < warmup + tail:
            rows.append({"start": start, "bars": length, "checked": 0, "mismatches": 0, "skipped": True})
            continue
        partial = replay_strategy(factory(), suffix, primary=primary, context=context)
        window = partial[-tail:]
        changed = 0
        for stamp, fp in window:
            expected = full_by_ts.get(stamp)
            checked += 1
            if expected != fp:
                changed += 1
                if len(mismatches) < 8:
                    mismatches.append(
                        {
                            "ts": stamp.isoformat(),
                            "start": start,
                            "full": expected,
                            "suffix": fp,
                        }
                    )
        rows.append(
            {
                "start": start,
                "bars": length,
                "checked": len(window),
                "mismatches": changed,
                "skipped": False,
            }
        )
    ok = not mismatches and checked > 0
    detail = (
        f"{checked} bar outputs match on the full history and on {len(starts) - 1} shorter suffixes"
        if ok
        else (
            f"{len(mismatches)} recursive mismatch(es): the output at a bar changed when the first bars "
            f"of the history were dropped (first at {mismatches[0]['ts']})"
        )
        if mismatches
        else "not enough bars to test the history start (need warmup + tail on every suffix)"
    )
    return {"ok": ok, "detail": detail, "checked": checked, "warmup": warmup, "suffixes": rows, "mismatches": mismatches}


def _values_close(
    first: Any,
    second: Any,
    *,
    rel_tol: float,
    abs_tol: float,
) -> tuple[bool, float]:
    """Compare two indicator values; returns (close, worst relative difference)."""
    if first is None and second is None:
        return True, 0.0
    if isinstance(first, bool) or isinstance(second, bool):
        if isinstance(first, bool) and isinstance(second, bool):
            return first == second, 0.0 if first == second else 1.0
        return False, 1.0
    if isinstance(first, (int, float)) and isinstance(second, (int, float)):
        a, b = float(first), float(second)
        if not (math.isfinite(a) and math.isfinite(b)):
            return a == b, 0.0 if a == b else 1.0
        diff = abs(a - b)
        scale = max(abs(a), abs(b))
        relative = diff / scale if scale > 0 else diff
        return diff <= max(abs_tol, rel_tol * scale), relative
    if isinstance(first, (tuple, list)) and isinstance(second, (tuple, list)):
        if len(first) != len(second):
            return False, 1.0
        worst = 0.0
        ok = True
        for a, b in zip(first, second, strict=True):
            close, relative = _values_close(a, b, rel_tol=rel_tol, abs_tol=abs_tol)
            ok = ok and close
            worst = max(worst, relative)
        return ok, worst
    if isinstance(first, dict) and isinstance(second, dict):
        if set(first) != set(second):
            return False, 1.0
        worst = 0.0
        ok = True
        for key in first:
            close, relative = _values_close(first[key], second[key], rel_tol=rel_tol, abs_tol=abs_tol)
            ok = ok and close
            worst = max(worst, relative)
        return ok, worst
    return first == second, 0.0 if first == second else 1.0


def indicator_probes() -> list[tuple[str, Callable[[list[Bar]], Any]]]:
    """The indicator library with fixed parameters: value at the last bar."""
    def closes(bars: list[Bar]) -> list[float]:
        return [bar.c for bar in bars]

    return [
        ("highest_30", lambda bars: ind.highest(bars[:-1], 30)),
        ("lowest_30", lambda bars: ind.lowest(bars[:-1], 30)),
        ("sma_20", lambda bars: ind.sma(closes(bars), 20)),
        ("sma_50", lambda bars: ind.sma(closes(bars), 50)),
        ("sma_200", lambda bars: ind.sma(closes(bars), 200)),
        ("ema_20", lambda bars: ind.ema(closes(bars), 20)),
        ("stdev_20", lambda bars: ind.stdev(closes(bars), 20)),
        ("atr_14", lambda bars: ind.atr(bars, 14)),
        ("rsi_14", lambda bars: ind.rsi(closes(bars), 14)),
        ("adx_14", lambda bars: ind.adx(bars, 14)),
        ("macd_histogram", lambda bars: ind.macd_histogram(bars)),
        ("stochastic_kd", lambda bars: ind.stochastic_kd(bars)),
        ("bollinger_percent_b", lambda bars: ind.bollinger_percent_b(bars)),
        ("mfi_14", lambda bars: ind.mfi(bars, 14)),
        ("cci_20", lambda bars: ind.cci(bars, 20)),
        ("supertrend", lambda bars: ind.supertrend_direction(bars)),
        ("ichimoku", lambda bars: ind.ichimoku_cloud_state(bars)),
        ("parabolic_sar", lambda bars: ind.parabolic_sar(bars)),
        ("keltner_percent", lambda bars: ind.keltner_percent(bars)),
        ("williams_r", lambda bars: ind.williams_r(bars)),
        ("rate_of_change", lambda bars: ind.rate_of_change(bars)),
        ("aroon", lambda bars: ind.aroon_oscillator(bars)),
        ("chaikin_money_flow", lambda bars: ind.chaikin_money_flow(bars)),
        ("awesome_oscillator", lambda bars: ind.awesome_oscillator(bars)),
        ("parkinson_volatility", lambda bars: ind.parkinson_volatility(bars)),
        ("vortex", lambda bars: ind.vortex(bars)),
        ("trix", lambda bars: ind.trix(bars)),
        ("klinger", lambda bars: ind.klinger_volume_oscillator(bars)),
        ("elder_force", lambda bars: ind.elder_force_index(bars)),
        ("ease_of_movement", lambda bars: ind.ease_of_movement(bars)),
        ("chandelier", lambda bars: ind.chandelier_direction(bars)),
        ("efficiency_ratio", lambda bars: ind.efficiency_ratio(bars)),
        ("ulcer_index", lambda bars: ind.ulcer_index(bars)),
        ("ttm_squeeze", lambda bars: ind.ttm_squeeze(bars)),
        ("chaikin_oscillator", lambda bars: ind.chaikin_oscillator(bars)),
        ("dpo", lambda bars: ind.dpo(bars)),
        ("kst", lambda bars: ind.kst(bars)),
        ("mass_index", lambda bars: ind.mass_index(bars)),
        ("balance_of_power", lambda bars: ind.balance_of_power(bars)),
        ("fisher_transform", lambda bars: ind.fisher_transform(bars)),
        ("price_volume_trend", lambda bars: ind.price_volume_trend(bars)),
        ("realized_skewness", lambda bars: ind.realized_skewness(bars)),
        ("return_autocorrelation", lambda bars: ind.return_autocorrelation(bars)),
        ("realized_volatility_pct", lambda bars: ind.realized_volatility_pct(bars)),
        ("hurst_exponent", lambda bars: ind.hurst_exponent(closes(bars))),
        ("shannon_entropy", lambda bars: ind.shannon_entropy(closes(bars))),
        ("garman_klass_volatility", lambda bars: ind.garman_klass_volatility(bars)),
        ("relative_vigor_index", lambda bars: ind.relative_vigor_index(bars)),
        ("center_of_gravity", lambda bars: ind.center_of_gravity(closes(bars))),
        ("stochastic_rsi", lambda bars: ind.stochastic_rsi(closes(bars))),
        ("zscore", lambda bars: ind.zscore(closes(bars))),
        ("elder_ray", lambda bars: ind.elder_ray(bars)),
        ("true_strength_index", lambda bars: ind.true_strength_index(bars)),
        ("schaff_trend_cycle", lambda bars: ind.schaff_trend_cycle(bars)),
        ("connors_rsi", lambda bars: ind.connors_rsi(bars)),
        ("ultimate_oscillator", lambda bars: ind.ultimate_oscillator(bars)),
        ("kama_slope", lambda bars: ind.kama_slope(bars)),
        ("twiggs_money_flow", lambda bars: ind.twiggs_money_flow(bars)),
        ("bollinger_bandwidth", lambda bars: ind.bollinger_bandwidth(closes(bars))),
        ("donchian_width", lambda bars: ind.donchian_width(bars)),
        ("chaikin_volatility", lambda bars: ind.chaikin_volatility(bars)),
        ("market_facilitation_index", lambda bars: ind.market_facilitation_index(bars)),
        ("vertical_horizontal_filter", lambda bars: ind.vertical_horizontal_filter(closes(bars))),
        ("coppock_curve", lambda bars: ind.coppock_curve(bars)),
        ("elder_impulse", lambda bars: ind.elder_impulse(bars)),
        ("adxr", lambda bars: ind.adxr(bars)),
        ("t3_slope", lambda bars: ind.t3_slope(bars)),
        ("linear_regression_r2", lambda bars: ind.linear_regression_r2(bars)),
        ("range_contraction", lambda bars: ind.range_contraction(bars)),
        ("hma_slope", lambda bars: ind.hma_slope(bars)),
        ("alma_slope", lambda bars: ind.alma_slope(bars)),
        ("cmo", lambda bars: ind.cmo(bars)),
        ("yang_zhang_volatility", lambda bars: ind.yang_zhang_volatility(bars)),
        ("yang_zhang_ratio", lambda bars: ind.yang_zhang_ratio(bars)),
        ("variance_ratio", lambda bars: ind.variance_ratio(bars)),
        ("mcginley_slope", lambda bars: ind.mcginley_slope(bars)),
        ("heikin_ashi_trend", lambda bars: ind.heikin_ashi_trend(bars)),
        ("zlema_slope", lambda bars: ind.zlema_slope(bars)),
        ("laguerre_rsi", lambda bars: ind.laguerre_rsi(bars)),
        ("volume_oscillator", lambda bars: ind.volume_oscillator(bars)),
        ("ad_line_slope", lambda bars: ind.ad_line_slope(bars)),
        ("obv_trend", lambda bars: ind.obv_trend(bars, 20)),
        ("vwap_distance_pct", lambda bars: ind.vwap_distance_pct(bars, 20)),
        ("volume_rank", lambda bars: ind.volume_rank(bars, 20)),
        ("dollar_volume_millions", lambda bars: ind.dollar_volume_millions(bars, 20)),
        ("close_streak", lambda bars: ind.close_streak(bars)),
        ("high_distance_pct", lambda bars: ind.high_distance_pct(bars, 20)),
        ("low_distance_pct", lambda bars: ind.low_distance_pct(bars, 20)),
        ("rsi_divergence", lambda bars: ind.rsi_divergence(bars, 14, 20)),
    ]


def indicator_convergence(
    bars: list[Bar],
    *,
    probes: list[tuple[str, Callable[[list[Bar]], Any]]] | None = None,
    starts: tuple[int, ...] = (300, 600),
    rel_tol: float = 1e-3,
    abs_tol: float = 1e-6,
) -> dict[str, Any]:
    """Check every indicator probe at the last bar with different history starts."""
    probe_list = list(probes if probes is not None else indicator_probes())
    rows: list[dict[str, Any]] = []
    for name, probe in probe_list:
        try:
            full = probe(bars)
        except Exception as error:  # noqa: BLE001 - a broken probe is reported, not raised
            rows.append({"name": name, "ok": False, "worst_diff": 1.0, "detail": f"{type(error).__name__}: {error}"[:140]})
            continue
        ok = True
        worst = 0.0
        detail = "converged"
        for start in starts:
            if start <= 0 or start >= len(bars):
                continue
            try:
                value = probe(bars[start:])
            except Exception as error:  # noqa: BLE001
                ok = False
                worst = 1.0
                detail = f"suffix error: {type(error).__name__}: {error}"[:140]
                break
            close, relative = _values_close(full, value, rel_tol=rel_tol, abs_tol=abs_tol)
            worst = max(worst, relative)
            if not close:
                ok = False
                detail = f"differs by {relative:.3g} when the first {start} bars are dropped"
                break
        rows.append({"name": name, "ok": ok, "worst_diff": round(worst, 8), "detail": detail})
    recursive = [row["name"] for row in rows if not row["ok"]]
    required_bad = [name for name in recursive if name in REQUIRED_PROBES]
    return {
        "probes": len(rows),
        "converged": len(rows) - len(recursive),
        "recursive": recursive,
        "required": list(REQUIRED_PROBES),
        "required_ok": not required_bad,
        "rows": rows,
    }


class LookaheadCanary:
    """Reads the last macro point instead of the point known at the clock."""

    id = "lookahead_canary"
    name = "Look-ahead canary"
    version = "0.1.0"
    params_model = ind.__class__  # replaced below

    def __init__(self) -> None:
        from .strategy.channel_trend import ChannelTrendParams

        self.params_model = ChannelTrendParams
        self.params = ChannelTrendParams.model_validate({})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": 20})

    def evaluate(self, md: MarketData) -> StrategyOutput:
        bars = md.bars.get(md.primary, [])
        if len(bars) < 20:
            return StrategyOutput(state="warmup")
        macro = (md.context or {}).get("macro") if isinstance(md.context, dict) else None
        series = (macro or {}).get(MACRO_KEY) or []
        future = float(series[-1][1]) if series else 0.0
        last = bars[-1]
        side = "long" if last.c >= last.o else "short"
        stop = last.c * 0.99 if side == "long" else last.c * 1.01
        return StrategyOutput(
            state="ready",
            signal=Signal(
                key=f"canary:{last.t.isoformat()}",
                side=side,
                ts=last.t,
                stop_price=round(stop, 6),
                strength=round(future, 4),
            ),
        )


class RecursiveCanary:
    """Seeds its trend from the first bar of the history it receives."""

    id = "recursive_canary"
    name = "Recursive canary"
    version = "0.1.0"
    params_model = None

    def __init__(self) -> None:
        from .strategy.channel_trend import ChannelTrendParams

        self.params_model = ChannelTrendParams
        self.params = ChannelTrendParams.model_validate({})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": 20})

    def evaluate(self, md: MarketData) -> StrategyOutput:
        bars = md.bars.get(md.primary, [])
        if len(bars) < 20:
            return StrategyOutput(state="warmup")
        last = bars[-1]
        seed = bars[0].c
        trend = (last.c - seed) / seed if seed > 0 else 0.0
        side = "long" if trend >= 0 else "short"
        stop = last.c * 0.99 if side == "long" else last.c * 1.01
        return StrategyOutput(
            state="ready",
            signal=Signal(
                key=f"canary:{last.t.isoformat()}",
                side=side,
                ts=last.t,
                stop_price=round(stop, 6),
                strength=round(trend, 6),
            ),
        )


def load_shipped_params(root: Path | None = None) -> dict[str, Any]:
    path = (Path(root) if root is not None else ROOT) / PROFILE_RELATIVE
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    strategy = raw.get("strategy") if isinstance(raw, dict) else None
    params = strategy.get("params") if isinstance(strategy, dict) else None
    return dict(params) if isinstance(params, dict) else {}


def _strategy_factory(params: dict[str, Any]) -> Callable[[], Any]:
    from .strategy.channel_trend import ChannelTrendStrategy

    def factory() -> Any:
        return ChannelTrendStrategy(dict(params))

    return factory


ENGINE_COINS = (PRIMARY, *PEERS)
ENGINE_FUNDING_RATE = 0.0001
ENGINE_LEAK_STRATEGY = "audit_leak_canary"


def _iso(stamp: datetime) -> str:
    value = stamp if stamp.tzinfo is not None else stamp.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def _write_engine_csvs(
    folder: Path,
    bars_by_symbol: dict[str, list[Bar]],
    cutoff: datetime | None = None,
) -> None:
    """Write one ``<SYMBOL>_4h.csv`` per audit coin, cut at ``cutoff`` when given."""
    folder.mkdir(parents=True, exist_ok=True)
    for symbol in ENGINE_COINS:
        series = bars_by_symbol.get(symbol) or []
        if cutoff is not None:
            series = [bar for bar in series if bar.t <= cutoff]
        path = folder / f"{symbol}_4h.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["ts", "symbol", "o", "h", "l", "c", "v"])
            for bar in series:
                writer.writerow(
                    [
                        bar.t.isoformat(),
                        symbol,
                        f"{bar.o:.10g}",
                        f"{bar.h:.10g}",
                        f"{bar.l:.10g}",
                        f"{bar.c:.10g}",
                        f"{bar.v:.10g}",
                    ]
                )


def _write_engine_funding(
    folder: Path,
    bars: list[Bar],
    cutoff: datetime | None = None,
) -> dict[str, str]:
    """One 8h funding CSV per audit coin; a fixed positive rate the long pays."""
    folder.mkdir(parents=True, exist_ok=True)
    base = bars[0].t.replace(minute=0, second=0, microsecond=0)
    stamp = base + timedelta(hours=(8 - base.hour % 8) % 8)
    last = bars[-1].t + timedelta(hours=STEP_HOURS)
    stamps: list[datetime] = []
    while stamp <= last:
        if cutoff is None or stamp <= cutoff:
            stamps.append(stamp)
        stamp += timedelta(hours=8)
    files: dict[str, str] = {}
    for symbol in ENGINE_COINS:
        path = folder / f"{symbol}_funding.csv"
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["ts", "instrument", "funding_rate", "interval_hours"])
            for moment in stamps:
                writer.writerow([moment.isoformat(), symbol, f"{ENGINE_FUNDING_RATE:.6g}", "8"])
        files[symbol] = str(path)
    return files


def _engine_settings(
    params: dict[str, Any],
    funding: dict[str, str],
    *,
    strategy_id: str = "channel_trend",
    root: Path | None = None,
) -> Any:
    """The shipped profile on the audit coins with real funding CSVs in a temp folder."""
    from . import oos
    from .config import Settings

    path = (Path(root) if root is not None else ROOT) / PROFILE_RELATIVE
    if not path.is_file():
        path = ROOT / PROFILE_RELATIVE
    raw = json.loads(path.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(raw)
    cfg["strategy"]["id"] = strategy_id
    cfg["strategy"]["params"] = {**(cfg.get("strategy", {}).get("params") or {}), **params}
    cfg["portfolio"] = {
        **(cfg.get("portfolio") or {}),
        "enabled": True,
        "symbols": list(ENGINE_COINS),
        "selection": "fixed",
        "core_symbols": [],
    }
    cfg["instruments"] = {
        **(cfg.get("instruments") or {}),
        "primary": ENGINE_COINS[0],
        "items": [
            oos.coin_item(symbol, primary=(symbol == ENGINE_COINS[0])) for symbol in ENGINE_COINS
        ],
    }
    execution = dict(cfg.get("execution") or {})
    execution.update(
        {
            "funding": "csv",
            "funding_files": dict(funding),
            "funding_csv": funding[ENGINE_COINS[0]],
            "funding_instrument": ENGINE_COINS[0],
        }
    )
    cfg["execution"] = execution
    return Settings.model_validate(cfg)


def _run_engine(settings: Any, data_dir: Path, *, macro_cutoff: datetime | None = None) -> Any:
    """Run the real portfolio backtest; cut the macro series at ``macro_cutoff`` when given."""
    from . import market as market_package
    from .backtest import run_portfolio_backtest

    macro_module = market_package.macro
    original = macro_module.macro_series
    if macro_cutoff is not None:
        def truncated_macro(folder: Path | None = None) -> dict[str, list[tuple[datetime, float]]]:
            series = original(folder)
            return {
                name: [point for point in values if point[0] <= macro_cutoff]
                for name, values in series.items()
            }

        macro_module.macro_series = truncated_macro
    try:
        return run_portfolio_backtest(settings, data_dir, list(ENGINE_COINS))
    finally:
        macro_module.macro_series = original


def _trade_fingerprint(trade: Any) -> dict[str, Any]:
    return {
        "symbol": str(trade.symbol),
        "side": str(trade.side),
        "units": int(trade.units),
        "opened_ts": _iso(trade.opened_ts),
        "closed_ts": _iso(trade.closed_ts),
        "entry_price": round(float(trade.entry_price), 8),
        "exit_price": round(float(trade.exit_price), 8),
        "pnl_net": round(float(trade.pnl_net or 0.0), 6),
        "fees": round(float(trade.fees or 0.0), 6),
        "funding": round(float(trade.funding or 0.0), 6),
    }


class EngineLeakCanary:
    """Bends its stop with the last macro point of the whole file, not the clock."""

    id = ENGINE_LEAK_STRATEGY
    name = "Engine look-ahead canary"
    version = "0.1.0"

    def __init__(self, params: dict[str, Any] | None = None) -> None:
        from .strategy.channel_trend import ChannelTrendParams, ChannelTrendStrategy

        self.params_model = ChannelTrendParams
        self.params = ChannelTrendParams.model_validate(params or {})
        self._inner = ChannelTrendStrategy(dict(params or {}))

    def warmup_requirements(self) -> Warmup:
        return self._inner.warmup_requirements()

    def evaluate(self, md: MarketData) -> StrategyOutput:
        output = self._inner.evaluate(md)
        signal = output.signal
        if signal is None:
            return output
        macro = (md.context or {}).get("macro") if isinstance(md.context, dict) else None
        series = (macro or {}).get(MACRO_KEY) or []
        future = float(series[-1][1]) if series else 0.0
        previous = float(series[-2][1]) if len(series) > 1 else future
        bend = 1.0 + (future - previous) / max(abs(future), 1.0) * 0.5
        stop = round(float(signal.stop_price) * bend, 6)
        return output.model_copy(update={"signal": signal.model_copy(update={"stop_price": stop})})


def engine_lookahead_analysis(
    params: dict[str, Any],
    *,
    root: Path | None = None,
    bars_count: int = 420,
    cutoffs: tuple[float, ...] = (0.7,),
    strategy_id: str = "channel_trend",
    seed: int = 7,
) -> dict[str, Any]:
    """Run the real portfolio engine on full data and on data cut at cutoffs.

    Every trade closed at or before a cutoff, and the equity curve up to that
    point, must be identical when the later bars, funding payments and macro
    points are removed. This audits the whole order path (strategy -> risk ->
    execution -> fills -> funding -> trades), not only the strategy outputs.
    """
    started = time.time()
    bars_by_symbol, _ = synthetic_market(bars_count, seed=seed)
    primary = bars_by_symbol[PRIMARY]
    mismatches: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    checked = 0
    with tempfile.TemporaryDirectory(prefix="ezur-engine-audit-") as raw_tmp:
        tmp = Path(raw_tmp)
        full_dir = tmp / "full"
        _write_engine_csvs(full_dir, bars_by_symbol)
        full_funding = _write_engine_funding(full_dir, primary)
        full_settings = _engine_settings(params, full_funding, strategy_id=strategy_id, root=root)
        full_result = _run_engine(full_settings, full_dir)
        full_trades = [_trade_fingerprint(trade) for trade in full_result.trades]
        full_equity = [float(value) for value in full_result.equity]
        for fraction in cutoffs:
            index = max(2, min(len(primary) - 1, int(round(len(primary) * fraction))))
            cutoff_ts = primary[index - 1].t
            cutoff_end = cutoff_ts + timedelta(hours=STEP_HOURS)
            cut_dir = tmp / f"cut_{int(round(fraction * 100))}"
            _write_engine_csvs(cut_dir, bars_by_symbol, cutoff=cutoff_ts)
            cut_funding = _write_engine_funding(cut_dir, primary, cutoff=cutoff_end)
            cut_settings = _engine_settings(params, cut_funding, strategy_id=strategy_id, root=root)
            cut_result = _run_engine(cut_settings, cut_dir, macro_cutoff=cutoff_end)
            cut_trades = [_trade_fingerprint(trade) for trade in cut_result.trades]
            expected = [
                trade
                for trade in full_trades
                if datetime.fromisoformat(trade["closed_ts"]) <= cutoff_end
            ]
            changed = 0
            for position in range(max(len(expected), len(cut_trades))):
                left = expected[position] if position < len(expected) else None
                right = cut_trades[position] if position < len(cut_trades) else None
                if left != right:
                    changed += 1
                    if len(mismatches) < 8:
                        mismatches.append(
                            {
                                "cutoff": cutoff_ts.isoformat(),
                                "trade": position,
                                "full": left,
                                "truncated": right,
                            }
                        )
            checked += len(cut_trades)
            cut_equity = [float(value) for value in cut_result.equity]
            prefix = full_equity[: len(cut_equity)]
            equity_ok = len(prefix) == len(cut_equity) and all(
                abs(a - b) <= 1e-6 for a, b in zip(prefix, cut_equity, strict=True)
            )
            if not equity_ok:
                changed += 1
                if len(mismatches) < 8:
                    mismatches.append(
                        {
                            "cutoff": cutoff_ts.isoformat(),
                            "equity": True,
                            "full": prefix[-3:],
                            "truncated": cut_equity[-3:],
                        }
                    )
            rows.append(
                {
                    "fraction": fraction,
                    "cutoff": cutoff_ts.isoformat(),
                    "bars": index,
                    "full_trades": len(expected),
                    "truncated_trades": len(cut_trades),
                    "changed": changed,
                    "equity_ok": equity_ok,
                }
            )
    ok = not mismatches and checked > 0
    if ok:
        detail = (
            f"{checked} closed trades and the equity curve match on full and truncated data "
            f"at {len(cutoffs)} cutoff(s) through the real portfolio engine"
        )
    elif mismatches:
        first = mismatches[0]
        detail = (
            f"{len(mismatches)} engine look-ahead mismatch(es): the order path changed before the "
            f"cutoff {first.get('cutoff')} when later bars were removed"
        )
    else:
        detail = "the engine closed no trade before the cutoff, so the order path was not audited"
    return {
        "ok": ok,
        "detail": detail,
        "bars": bars_count,
        "coins": list(ENGINE_COINS),
        "checked": checked,
        "cutoffs": rows,
        "mismatches": mismatches,
        "elapsed_s": round(time.time() - started, 2),
    }


def engine_canary_caught(params: dict[str, Any], *, root: Path | None = None) -> dict[str, Any]:
    """Run the engine audit with a strategy that peeks at future macro data."""
    from .strategy import registry

    previous = registry._PLUGIN_BUILDERS.get(ENGINE_LEAK_STRATEGY)
    registry._PLUGIN_BUILDERS[ENGINE_LEAK_STRATEGY] = lambda values: EngineLeakCanary(values)
    try:
        report = engine_lookahead_analysis(
            params,
            root=root,
            bars_count=300,
            cutoffs=(0.7,),
            strategy_id=ENGINE_LEAK_STRATEGY,
        )
    finally:
        if previous is None:
            registry._PLUGIN_BUILDERS.pop(ENGINE_LEAK_STRATEGY, None)
        else:
            registry._PLUGIN_BUILDERS[ENGINE_LEAK_STRATEGY] = previous
    caught = not report["ok"]
    return {
        "caught": caught,
        "detail": report["detail"],
        "trades": report["checked"],
    }


def run_audit(*, mode: str = "fast", root: Path | None = None, write: bool = False) -> dict[str, Any]:
    """Run the look-ahead, state and recursive audits on the shipped strategy."""
    from .strategy.channel_trend import ChannelTrendStrategy

    started = datetime.now(timezone.utc)
    base_params = load_shipped_params(root)
    params = dict(base_params)
    if mode == "fast":
        params.update(FAST_PARAMS)
    probe_strategy = ChannelTrendStrategy(params)
    warmup = int((probe_strategy.warmup_requirements().bars or {}).get("*", 0) or 0)
    tail = 40 if mode == "fast" else 60
    extra = 300 if mode == "fast" else 500
    starts = (0, 60, 120, 180) if mode == "fast" else (0, 120, 240, 360)
    count = warmup + extra + tail
    bars_by_symbol, context = synthetic_market(count)
    primary_bars = bars_by_symbol[PRIMARY]
    factory = _strategy_factory(params)
    lookahead = lookahead_analysis(factory, bars_by_symbol, primary=PRIMARY, context=context)
    state = state_analysis(factory, bars_by_symbol, primary=PRIMARY, context=context)
    convergence = convergence_analysis(
        factory,
        bars_by_symbol,
        primary=PRIMARY,
        context=context,
        starts=starts,
        tail=tail,
    )
    indicator_report = indicator_convergence(
        primary_bars,
        starts=(300, 600) if len(primary_bars) > 700 else (100, 200),
    )
    canary_lookahead = lookahead_analysis(
        LookaheadCanary, bars_by_symbol, primary=PRIMARY, context=context
    )
    canary_recursive = convergence_analysis(
        RecursiveCanary,
        bars_by_symbol,
        primary=PRIMARY,
        context=context,
        starts=starts,
        tail=tail,
    )
    canaries = {
        "lookahead_caught": not canary_lookahead["ok"],
        "recursive_caught": not canary_recursive["ok"],
        "lookahead_detail": canary_lookahead["detail"],
        "recursive_detail": canary_recursive["detail"],
    }
    engine_params = dict(base_params)
    engine_params.update(FAST_PARAMS)
    engine = engine_lookahead_analysis(
        engine_params,
        root=root,
        bars_count=420 if mode == "fast" else 760,
        cutoffs=(0.75,) if mode == "fast" else (0.5, 0.7, 0.85),
    )
    engine_canary = engine_canary_caught(engine_params, root=root)
    canaries["engine_caught"] = bool(engine_canary["caught"])
    canaries["engine_detail"] = engine_canary["detail"]
    ok = (
        bool(lookahead["ok"])
        and bool(state["ok"])
        and bool(convergence["ok"])
        and bool(indicator_report["required_ok"])
        and bool(engine["ok"])
        and bool(canaries["lookahead_caught"])
        and bool(canaries["recursive_caught"])
        and bool(canaries["engine_caught"])
    )
    parts = [
        f"look-ahead: {lookahead['detail']}",
        f"state: {state['detail']}",
        f"recursive: {convergence['detail']}",
        f"indicators: {indicator_report['converged']}/{indicator_report['probes']} converge"
        + (f" (recursive: {', '.join(indicator_report['recursive'])})" if indicator_report["recursive"] else ""),
        f"engine: {engine['detail']}",
        "canaries caught"
        if canaries["lookahead_caught"] and canaries["recursive_caught"] and canaries["engine_caught"]
        else "a canary was missed",
    ]
    detail = ("; ".join(parts))[:600]
    report: dict[str, Any] = {
        "version": __version__,
        "generated_utc": _now_iso(),
        "mode": mode,
        "bars": count,
        "symbols": [PRIMARY, *PEERS],
        "warmup": warmup,
        "ok": ok,
        "detail": detail,
        "lookahead": lookahead,
        "state": state,
        "convergence": convergence,
        "indicators": indicator_report,
        "engine": engine,
        "canaries": canaries,
        "elapsed_s": round((datetime.now(timezone.utc) - started).total_seconds(), 2),
    }
    if write:
        path = _result_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    return report


def load_report(root: Path | None = None) -> dict[str, Any] | None:
    path = _result_path(root)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return raw if isinstance(raw, dict) else None


def _print_report(report: dict[str, Any]) -> None:
    print(f"strategy audit {report.get('version')} · {report.get('mode')} mode · {report.get('bars')} bars · ok={report.get('ok')}")
    print(f"  look-ahead: {report['lookahead']['detail']}")
    print(f"  state:      {report['state']['detail']}")
    print(f"  recursive:  {report['convergence']['detail']}")
    indicators = report["indicators"]
    print(
        f"  indicators: {indicators['converged']}/{indicators['probes']} converge; "
        f"required ok: {indicators['required_ok']}"
        + (f"; recursive: {', '.join(indicators['recursive'])}" if indicators["recursive"] else "")
    )
    canaries = report["canaries"]
    engine = report.get("engine") or {}
    if engine:
        print(f"  engine:     {engine.get('detail')}")
    print(
        f"  canaries: look-ahead caught={canaries['lookahead_caught']} · "
        f"recursive caught={canaries['recursive_caught']} · "
        f"engine caught={canaries.get('engine_caught')}"
    )
    print(f"  elapsed: {report.get('elapsed_s')}s")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m server.strategy_audit",
        description="Look-ahead and recursive-indicator audits for the trading strategies.",
    )
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser("run", help="Run the audit and print the report.")
    run.add_argument("--full", action="store_true", help="Use the shipped warmup and a longer market (slower).")
    run.add_argument("--json", action="store_true", help="Print the report as JSON.")
    run.add_argument("--no-write", action="store_true", help="Do not write config/strategy-audit.json.")
    run.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    show = sub.add_parser("show", help="Print the saved audit report.")
    show.add_argument("--json", action="store_true", help="Print the saved report as JSON.")
    show.add_argument("--root", default=None, help="Repository root (default: this checkout).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root) if getattr(args, "root", None) else None
    if args.command == "run":
        report = run_audit(mode="full" if args.full else "fast", root=root, write=not args.no_write)
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            _print_report(report)
        return 0 if report["ok"] else 1
    if args.command == "show":
        report = load_report(root)
        if report is None:
            print("strategy audit: no saved report; run `python -m server.strategy_audit run`")
            return 1
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            _print_report(report)
        return 0 if report.get("ok") else 1
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
