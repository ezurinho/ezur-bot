"""Macro and flow series for the strategy filters: SPX, DXY, VIX, the 3-month VIX, the MOVE and SKEW indices, the Russell 2000, ARKK, yields, gold, WTI oil, the AUD/JPY carry pair, stablecoins, ETF flows, BTC open interest, the BTC perp basis, taker flow, top trader ratio, BTC implied volatility, the yield curve, credit and copper/gold.

The files live in ``data/macro`` (repo), the app data dir or the bundle dir:
``SPX_1d.csv``, ``DXY_1d.csv``, ``VIX_1d.csv``, ``VIX3M_1d.csv``, ``TNX_1d.csv``,
``GOLD_1d.csv``, ``OIL_1d.csv``, ``CARRY_1d.csv``, ``STABLES_1d.csv``,
``ETF_FLOW_1d.csv``, ``BTC_OI_1d.csv``, ``BTC_BASIS_1d.csv``,
``TAKER_RATIO_1d.csv``, ``TOP_TRADER_1d.csv``, ``DVOL_1d.csv``,
``YIELD_CURVE_1d.csv``, ``CREDIT_1d.csv``, ``COPPER_GOLD_1d.csv``, ``MOVE_1d.csv``,
``SKEW_1d.csv``, ``RUT_1d.csv`` and ``ARKK_1d.csv``. Each file
is a daily CSV with a ``date`` column and one value column. A daily value for
day D is stamped at D + 1 day 00:00 UTC, so a signal on day D never reads a
close that was not known yet.

The strategy reads the series through ``MarketData.context["macro"]``; the
journal features read the same helpers at the entry time.
"""
from __future__ import annotations

import csv
from bisect import bisect_left, bisect_right
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MACRO_NAMES = (
    "SPX",
    "DXY",
    "VIX",
    "TNX",
    "GOLD",
    "STABLES",
    "ETF_FLOW",
    "BTC_OI",
    "BTC_BASIS",
    "TAKER_RATIO",
    "TOP_TRADER",
    "DVOL",
    "YIELD_CURVE",
    "CREDIT",
    "COPPER_GOLD",
    "OIL",
    "CARRY",
    "VIX3M",
    "MOVE",
    "SKEW",
    "RUT",
    "ARKK",
    "EEM",
    "WGMI",
    "VIX9D",
    "VVIX",
    "TLT",
    "HYG",
    "SLV",
    "SMH",
    "USDJPY",
    "VXN",
    "DBC",
    "XLE",
    "FXI",
    "AUDJPY",
    "JNK",
    "XLU",
    "MSTR",
    "COIN",
    "IWM",
    "VGK",
    "UNG",
    "USDCAD",
    "XLF",
    "XLK",
    "LQD",
    "GVZ",
    "EWJ",
    "XLP",
    "XLY",
    "XLV",
    "TIP",
    "GDX",
    "EWG",
    "VTV",
    "VUG",
    "QQQ",
    "XBI",
    "KRE",
    "XLC",
    "XLI",
    "XLB",
    "IBIT",
    "VNQ",
    "SOXX",
    "ITB",
    "XRT",
    "EWZ",
    "MARA",
)
MACRO_FILES = {
    "SPX": "SPX_1d.csv",
    "DXY": "DXY_1d.csv",
    "VIX": "VIX_1d.csv",
    "TNX": "TNX_1d.csv",
    "GOLD": "GOLD_1d.csv",
    "STABLES": "STABLES_1d.csv",
    "ETF_FLOW": "ETF_FLOW_1d.csv",
    "BTC_OI": "BTC_OI_1d.csv",
    "BTC_BASIS": "BTC_BASIS_1d.csv",
    "TAKER_RATIO": "TAKER_RATIO_1d.csv",
    "TOP_TRADER": "TOP_TRADER_1d.csv",
    "DVOL": "DVOL_1d.csv",
    "YIELD_CURVE": "YIELD_CURVE_1d.csv",
    "CREDIT": "CREDIT_1d.csv",
    "COPPER_GOLD": "COPPER_GOLD_1d.csv",
    "OIL": "OIL_1d.csv",
    "CARRY": "CARRY_1d.csv",
    "VIX3M": "VIX3M_1d.csv",
    "MOVE": "MOVE_1d.csv",
    "SKEW": "SKEW_1d.csv",
    "RUT": "RUT_1d.csv",
    "ARKK": "ARKK_1d.csv",
    "EEM": "EEM_1d.csv",
    "WGMI": "WGMI_1d.csv",
    "VIX9D": "VIX9D_1d.csv",
    "VVIX": "VVIX_1d.csv",
    "TLT": "TLT_1d.csv",
    "HYG": "HYG_1d.csv",
    "SLV": "SLV_1d.csv",
    "SMH": "SMH_1d.csv",
    "USDJPY": "USDJPY_1d.csv",
    "VXN": "VXN_1d.csv",
    "DBC": "DBC_1d.csv",
    "XLE": "XLE_1d.csv",
    "FXI": "FXI_1d.csv",
    "AUDJPY": "AUDJPY_1d.csv",
    "JNK": "JNK_1d.csv",
    "XLU": "XLU_1d.csv",
    "MSTR": "MSTR_1d.csv",
    "COIN": "COIN_1d.csv",
    "IWM": "IWM_1d.csv",
    "VGK": "VGK_1d.csv",
    "UNG": "UNG_1d.csv",
    "USDCAD": "USDCAD_1d.csv",
    "XLF": "XLF_1d.csv",
    "XLK": "XLK_1d.csv",
    "LQD": "LQD_1d.csv",
    "GVZ": "GVZ_1d.csv",
    "EWJ": "EWJ_1d.csv",
    "XLP": "XLP_1d.csv",
    "XLY": "XLY_1d.csv",
    "XLV": "XLV_1d.csv",
    "TIP": "TIP_1d.csv",
    "GDX": "GDX_1d.csv",
    "EWG": "EWG_1d.csv",
    "VTV": "VTV_1d.csv",
    "VUG": "VUG_1d.csv",
    "QQQ": "QQQ_1d.csv",
    "XBI": "XBI_1d.csv",
    "KRE": "KRE_1d.csv",
    "XLC": "XLC_1d.csv",
    "XLI": "XLI_1d.csv",
    "XLB": "XLB_1d.csv",
    "IBIT": "IBIT_1d.csv",
    "VNQ": "VNQ_1d.csv",
    "SOXX": "SOXX_1d.csv",
    "ITB": "ITB_1d.csv",
    "XRT": "XRT_1d.csv",
    "EWZ": "EWZ_1d.csv",
    "MARA": "MARA_1d.csv",
}
VALUE_COLUMNS = {
    "SPX": "close",
    "DXY": "close",
    "VIX": "close",
    "TNX": "close",
    "GOLD": "close",
    "STABLES": "supply_usd",
    "ETF_FLOW": "net_flow_musd",
    "BTC_OI": "oi_btc",
    "BTC_BASIS": "basis_bps",
    "TAKER_RATIO": "ratio",
    "TOP_TRADER": "ratio",
    "DVOL": "close",
    "YIELD_CURVE": "spread",
    "CREDIT": "ratio",
    "COPPER_GOLD": "ratio",
    "OIL": "close",
    "CARRY": "close",
    "VIX3M": "close",
    "MOVE": "close",
    "SKEW": "close",
    "RUT": "close",
    "ARKK": "close",
    "EEM": "close",
    "WGMI": "close",
    "VIX9D": "close",
    "VVIX": "close",
    "TLT": "close",
    "HYG": "close",
    "SLV": "close",
    "SMH": "close",
    "USDJPY": "close",
    "VXN": "close",
    "DBC": "close",
    "XLE": "close",
    "FXI": "close",
    "AUDJPY": "close",
    "JNK": "close",
    "XLU": "close",
    "MSTR": "close",
    "COIN": "close",
    "IWM": "close",
    "VGK": "close",
    "UNG": "close",
    "USDCAD": "close",
    "XLF": "close",
    "XLK": "close",
    "LQD": "close",
    "GVZ": "close",
    "EWJ": "close",
    "XLP": "close",
    "XLY": "close",
    "XLV": "close",
    "TIP": "close",
    "GDX": "close",
    "EWG": "close",
    "VTV": "close",
    "VUG": "close",
    "QQQ": "close",
    "XBI": "close",
    "KRE": "close",
    "XLC": "close",
    "XLI": "close",
    "XLB": "close",
    "IBIT": "close",
    "VNQ": "close",
    "SOXX": "close",
    "ITB": "close",
    "XRT": "close",
    "EWZ": "close",
    "MARA": "close",
}
_CACHE: dict[str, tuple[tuple[int, int], list[tuple[datetime, float]]]] = {}


def macro_dir() -> Path:
    """The folder with the macro CSVs: app data, bundle, then the repo data."""
    from ..paths import app_dir, bundle_dir

    candidates = [
        app_dir() / "data" / "macro",
        bundle_dir() / "data" / "macro",
        Path(__file__).resolve().parents[2] / "data" / "macro",
    ]
    for folder in candidates:
        if folder.is_dir() and any(folder.glob("*_1d.csv")):
            return folder
    return candidates[2]


def _parse_day(text: str) -> datetime | None:
    try:
        day = datetime.strptime(str(text).strip()[:10], "%Y-%m-%d")
    except ValueError:
        return None
    return day.replace(tzinfo=timezone.utc) + timedelta(days=1)


def load_series(name: str, folder: Path | None = None) -> list[tuple[datetime, float]]:
    """One daily series as (stamp, value), cached by file stamp."""
    if name not in MACRO_FILES:
        return []
    path = (Path(folder) if folder is not None else macro_dir()) / MACRO_FILES[name]
    try:
        stat = path.stat()
    except OSError:
        return []
    key = f"{path.resolve()}:{stat.st_size}:{int(stat.st_mtime)}"
    cached = _CACHE.get(key)
    if cached is not None:
        return cached[1]
    column = VALUE_COLUMNS[name]
    rows: list[tuple[datetime, float]] = []
    try:
        with path.open(encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                stamp = _parse_day(str(row.get("date") or ""))
                if stamp is None:
                    continue
                try:
                    value = float(row.get(column) or 0.0)
                except (TypeError, ValueError):
                    continue
                rows.append((stamp, value))
    except OSError:
        return []
    rows.sort(key=lambda item: item[0])
    _CACHE[key] = ((stat.st_size, int(stat.st_mtime)), rows)
    return rows


def macro_series(folder: Path | None = None) -> dict[str, list[tuple[datetime, float]]]:
    """Every macro series that exists, keyed by name."""
    out: dict[str, list[tuple[datetime, float]]] = {}
    for name in MACRO_NAMES:
        series = load_series(name, folder)
        if series:
            out[name] = series
    return out


def _utc(when: datetime) -> datetime:
    return when.astimezone(timezone.utc) if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _until(series: list[tuple[datetime, float]] | None, when: datetime) -> list[tuple[datetime, float]]:
    if not series:
        return []
    stamp = _utc(when)
    lo, hi = 0, len(series)
    while lo < hi:
        mid = (lo + hi) // 2
        if series[mid][0] <= stamp:
            lo = mid + 1
        else:
            hi = mid
    return series[:lo]


def _cut(series: list[tuple[datetime, float]] | None, when: datetime) -> int:
    """How many points of the series are known at `when` (no list copy)."""
    if not series:
        return 0
    stamp = _utc(when)
    return bisect_right(series, stamp, key=lambda item: item[0])


def value_at(series: list[tuple[datetime, float]] | None, when: datetime) -> float | None:
    """The last value known at `when`, or None."""
    index = _cut(series, when)
    return series[index - 1][1] if index > 0 and series else None


def sma_at(series: list[tuple[datetime, float]] | None, when: datetime, days: int) -> float | None:
    span = max(1, int(days))
    index = _cut(series, when)
    if index < span or not series:
        return None
    return sum(value for _, value in series[index - span : index]) / span


def change_pct_at(series: list[tuple[datetime, float]] | None, when: datetime, days: int) -> float | None:
    span = max(1, int(days))
    index = _cut(series, when)
    if index <= span or not series:
        return None
    past = series[index - 1 - span][1]
    if past == 0:
        return None
    return (series[index - 1][1] / past - 1.0) * 100.0


def sum_at(series: list[tuple[datetime, float]] | None, when: datetime, days: int) -> float | None:
    span = max(1, int(days))
    index = _cut(series, when)
    if index < span or not series:
        return None
    return sum(value for _, value in series[index - span : index])


def percentile_at(series: list[tuple[datetime, float]] | None, when: datetime, days: int = 365) -> float | None:
    span = max(30, int(days))
    index = _cut(series, when)
    if index < 30 or not series:
        return None
    window = [value for _, value in series[max(0, index - span) : index]]
    current = window[-1]
    below = sum(1 for value in window if value <= current)
    return below / len(window) * 100.0


def _bar_time(bar: Any) -> datetime:
    return _utc(bar.t)


def _rolling_ranges(bars: list[Any], span: int) -> list[float | None]:
    """(high - low) / close * 100 of every `span`-bar window ending at each bar."""
    out: list[float | None] = [None] * len(bars)
    highs: deque[int] = deque()
    lows: deque[int] = deque()
    for index, bar in enumerate(bars):
        high = float(bar.h)
        low = float(bar.l)
        while highs and float(bars[highs[-1]].h) <= high:
            highs.pop()
        highs.append(index)
        while lows and float(bars[lows[-1]].l) >= low:
            lows.pop()
        lows.append(index)
        if highs[0] <= index - span:
            highs.popleft()
        if lows[0] <= index - span:
            lows.popleft()
        if index >= span - 1:
            close = float(bar.c)
            if close > 0:
                out[index] = (float(bars[highs[0]].h) - float(bars[lows[0]].l)) / close * 100.0
    return out


def squeeze_percentile(history: list[Any], squeeze_bars: int, lookback: int = 200) -> float | None:
    """Percentile of the last `squeeze_bars` range against the last `lookback` windows.

    `history` is the bars before the signal bar. The range is (high - low) /
    close * 100 of each window; a low percentile means a compressed market.
    """
    span = max(2, int(squeeze_bars))
    windows = max(20, int(lookback))
    if len(history) < span + windows:
        return None
    tail = history[-(windows + span - 1) :]
    ranges = [value for value in _rolling_ranges(tail, span) if value is not None]
    if not ranges:
        return None
    current = ranges[-1]
    below = sum(1 for value in ranges if value <= current)
    return below / len(ranges) * 100.0


def squeeze_percentile_before(bars: list[Any], when: datetime, squeeze_bars: int, lookback: int = 200) -> float | None:
    """Squeeze percentile of the bars before the signal bar that closed at `when`."""
    if not bars:
        return None
    stamp = _utc(when)
    index = bisect_left(bars, stamp, key=_bar_time)
    signal = index - 1
    if signal <= 0:
        return None
    return squeeze_percentile(bars[:signal], squeeze_bars, lookback)


def _last_index_at(bars: list[Any], when: datetime) -> int:
    """Index of the last bar at or before `when`, or -1."""
    if not bars:
        return -1
    return bisect_right(bars, _utc(when), key=_bar_time) - 1


def _last_bar_at(bars: list[Any] | None, when: datetime) -> Any | None:
    if not bars:
        return None
    index = _last_index_at(bars, when)
    return bars[index] if index >= 0 else None


def xs_momentum_percentile(
    market_bars: dict[str, list[Any]] | None,
    symbol: str,
    when: datetime,
    days: int,
) -> float | None:
    """Percentile rank of the coin's return over `days` against the other coins."""
    if not market_bars:
        return None
    back = max(1, int(days)) * 6
    returns: dict[str, float] = {}
    for name, bars in market_bars.items():
        if not bars or len(bars) <= back:
            continue
        position = _last_index_at(bars, when)
        if position < back:
            continue
        past = float(bars[position - back].c)
        if past <= 0:
            continue
        returns[str(name)] = (float(bars[position].c) / past - 1.0) * 100.0
    if symbol not in returns or len(returns) < 5:
        return None
    current = returns[symbol]
    below = sum(1 for value in returns.values() if value <= current)
    return below / len(returns) * 100.0


def alt_season_pct(
    market_bars: dict[str, list[Any]] | None,
    when: datetime,
    days: int,
) -> float | None:
    """Average alt return over BTC over `days` days, in percent (positive = alts beat BTC)."""
    if not market_bars:
        return None
    btc = market_bars.get("BTC")
    if not btc or len(btc) <= 1:
        return None
    back = max(1, int(days)) * 6
    btc_position = _last_index_at(btc, when)
    if btc_position < back:
        return None
    btc_past = float(btc[btc_position - back].c)
    btc_now = float(btc[btc_position].c)
    if btc_past <= 0 or btc_now <= 0:
        return None
    btc_return = btc_now / btc_past
    relative: list[float] = []
    for name, bars in market_bars.items():
        if str(name) == "BTC" or not bars or len(bars) <= back:
            continue
        position = _last_index_at(bars, when)
        if position < back:
            continue
        past = float(bars[position - back].c)
        now = float(bars[position].c)
        if past <= 0 or now <= 0:
            continue
        relative.append(((now / past) / btc_return - 1.0) * 100.0)
    if len(relative) < 5:
        return None
    return sum(relative) / len(relative)


def dispersion_pct(
    market_bars: dict[str, list[Any]] | None,
    when: datetime,
    days: int,
) -> float | None:
    """Cross-sectional standard deviation of the coins' returns over `days` days, in percent."""
    if not market_bars:
        return None
    back = max(1, int(days)) * 6
    returns: list[float] = []
    for bars in market_bars.values():
        if not bars or len(bars) <= back:
            continue
        position = _last_index_at(bars, when)
        if position < back:
            continue
        past = float(bars[position - back].c)
        if past <= 0:
            continue
        returns.append((float(bars[position].c) / past - 1.0) * 100.0)
    if len(returns) < 5:
        return None
    mean = sum(returns) / len(returns)
    variance = sum((value - mean) ** 2 for value in returns) / len(returns)
    return variance ** 0.5


def _daily_closes(bars: list[Any], when: datetime, days: int = 60) -> dict[str, float]:
    """Last close of each complete UTC day before the signal day, newest `days` days."""
    stamp = _utc(when)
    cutoff = stamp.date()
    end = bisect_left(bars, datetime.combine(cutoff, datetime.min.time(), tzinfo=timezone.utc), key=_bar_time)
    out: dict[str, float] = {}
    for index in range(end - 1, -1, -1):
        bar = bars[index]
        day = _utc(bar.t).date()
        key = day.isoformat()
        if key not in out:
            out[key] = float(bar.c)
            if len(out) >= max(10, int(days)):
                break
    return out


def spx_correlation(
    bars: list[Any] | None,
    series: list[tuple[datetime, float]] | None,
    when: datetime,
    days: int = 30,
) -> float | None:
    """Correlation of the coin's daily returns with the macro series over `days`."""
    if not bars or not series:
        return None
    coin = _daily_closes(bars, when, days * 2 + 10)
    stamp = _utc(when)
    lo, hi = 0, len(series)
    while lo < hi:
        mid = (lo + hi) // 2
        if series[mid][0] <= stamp:
            lo = mid + 1
        else:
            hi = mid
    macro: dict[str, float] = {}
    for entry_stamp, value in series[max(0, lo - (days * 2 + 20)) : lo]:
        day = (entry_stamp - timedelta(days=1)).date().isoformat()
        macro[day] = value
    common = sorted(set(coin) & set(macro))[-max(10, int(days)) :]
    if len(common) < 10:
        return None
    coin_returns: list[float] = []
    macro_returns: list[float] = []
    for index in range(1, len(common)):
        prev_day, day = common[index - 1], common[index]
        if coin[prev_day] <= 0 or macro[prev_day] == 0:
            continue
        coin_returns.append(coin[day] / coin[prev_day] - 1.0)
        macro_returns.append(macro[day] / macro[prev_day] - 1.0)
    if len(coin_returns) < 10:
        return None
    n = len(coin_returns)
    mean_x = sum(coin_returns) / n
    mean_y = sum(macro_returns) / n
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(coin_returns, macro_returns, strict=True))
    var_x = sum((x - mean_x) ** 2 for x in coin_returns)
    var_y = sum((y - mean_y) ** 2 for y in macro_returns)
    if var_x <= 0 or var_y <= 0:
        return None
    return cov / (var_x * var_y) ** 0.5


def dxy_regime(series: list[tuple[datetime, float]] | None, when: datetime, days: int = 50) -> str | None:
    """DXY against its SMA: 'above' or 'below', or None when the series is short."""
    value = value_at(series, when)
    average = sma_at(series, when, days)
    if value is None or average is None:
        return None
    return "above" if value >= average else "below"


_RATIO_CACHE: dict[tuple[int, int], tuple[list, list, list[tuple[datetime, float]]]] = {}


def ratio_series(
    first: list[tuple[datetime, float]] | None,
    second: list[tuple[datetime, float]] | None,
) -> list[tuple[datetime, float]]:
    """The first series divided by the second, aligned by date."""
    if not first or not second:
        return []
    key = (id(first), id(second))
    cached = _RATIO_CACHE.get(key)
    if cached is not None and cached[0] is first and cached[1] is second:
        return cached[2]
    lookup = {stamp: value for stamp, value in second}
    out: list[tuple[datetime, float]] = []
    for stamp, value in first:
        other = lookup.get(stamp)
        if other is None or other == 0:
            continue
        out.append((stamp, value / other))
    if len(_RATIO_CACHE) >= 32:
        _RATIO_CACHE.clear()
    _RATIO_CACHE[key] = (first, second, out)
    return out


def flow_regime(series: list[tuple[datetime, float]] | None, when: datetime, days: int) -> str | None:
    """Sign of a flow change: 'above' when positive, 'below' when negative."""
    change = change_pct_at(series, when, days)
    if change is None:
        return None
    if change > 0:
        return "above"
    if change < 0:
        return "below"
    return None


def etf_regime(series: list[tuple[datetime, float]] | None, when: datetime, days: int) -> str | None:
    """Sign of the ETF net flow sum: 'above' when positive, 'below' when negative."""
    total = sum_at(series, when, days)
    if total is None:
        return None
    if total > 0:
        return "above"
    if total < 0:
        return "below"
    return None


HALVING_DATES = (
    datetime(2012, 11, 28, tzinfo=timezone.utc),
    datetime(2016, 7, 9, tzinfo=timezone.utc),
    datetime(2020, 5, 11, tzinfo=timezone.utc),
    datetime(2024, 4, 19, tzinfo=timezone.utc),
)


def days_since_halving(when: datetime) -> int:
    """Days since the last Bitcoin halving (negative before the first one)."""
    stamp = _utc(when)
    last = HALVING_DATES[0]
    for moment in HALVING_DATES:
        if moment <= stamp:
            last = moment
    return (stamp - last).days
