"""Data quality gates.

The lake is not trusted because it was downloaded; it is trusted because these
checks passed. Thresholds are the ones in the design document and are enforced
as an admission gate for Phase 2.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pares.domain.types import timeframe_ms

# A float64 holds integers exactly up to 2**53. One millisecond above that is
# not a date: the int64 cast saturates, and the funding check then builds a
# range long enough to hang. Corrupt rows stop here, far above any real date.
MAX_TS = 2**53 - 1

# A real funding series is hourly to daily over a few decades. A span that needs
# more settlements than this is corrupt, and building the list would hang.
MAX_FUNDING_SAMPLES = 1_000_000
# A window of a million hourly bars is 114 years, far beyond any study. A bad
# config date would otherwise build a missing-bar list until memory ran out.
MAX_WINDOW_BARS = 1_000_000
# The JSON already shows three ranges; keep the in-memory list bounded too.
MAX_RANGES = 100


def _beyond_range(stamps: pd.Series) -> int:
    return int((stamps.abs() > MAX_TS).sum())


@dataclass(frozen=True, slots=True)
class QualityThresholds:
    min_coverage: float = 0.995
    max_gap_bars: int = 3
    max_flat_ratio: float = 0.005
    outlier_sigma: float = 12.0
    divergence_major: float = 0.004
    divergence_alt: float = 0.010
    majors: tuple[str, ...] = ("BTC", "ETH")


@dataclass(slots=True)
class CheckResult:
    name: str
    rows: int = 0
    first_ts: int | None = None
    last_ts: int | None = None
    expected_bars: int = 0
    coverage: float = 0.0
    aligned_ratio: float = 0.0
    duplicates: int = 0
    conflicting_duplicates: int = 0
    duplicate_samples: list[dict[str, object]] = field(default_factory=list)
    misaligned: int = 0
    misaligned_samples: list[int] = field(default_factory=list)
    nonpositive: int = 0
    nonfinite: int = 0
    invalid_range: int = 0
    bad_volume: int = 0
    bad_price_samples: list[dict[str, object]] = field(default_factory=list)
    flat_ratio: float = 0.0
    outlier_ratio: float = 0.0
    max_gap_bars: int = 0
    gaps: int = 0
    gap_samples: list[dict[str, int]] = field(default_factory=list)
    funding_expected: int = 0
    funding_missing: int = 0
    funding_missing_samples: list[int] = field(default_factory=list)
    funding_missing_ranges: list[dict[str, int]] = field(default_factory=list)
    funding_off_grid: int = 0
    funding_off_grid_samples: list[int] = field(default_factory=list)
    interval_h: int | None = None
    divergence_median: float | None = None
    divergence_p95: float | None = None
    divergence_samples: list[dict[str, object]] = field(default_factory=list)
    uncomparable_closes: int = 0
    uncomparable_samples: list[dict[str, object]] = field(default_factory=list)
    missing_bars: int = 0
    on_grid_bars: int = 0
    missing_samples: list[int] = field(default_factory=list)
    missing_ranges: list[dict[str, int]] = field(default_factory=list)
    gap_ranges: list[dict[str, int]] = field(default_factory=list)
    window_start_ts: int | None = None
    window_end_ts: int | None = None
    passed: bool = False
    failures: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "name": self.name,
            "rows": self.rows,
            "first_ts": self.first_ts,
            "last_ts": self.last_ts,
            "expected_bars": self.expected_bars,
            "coverage": round(self.coverage, 6),
            "aligned_ratio": round(self.aligned_ratio, 6),
            "duplicates": self.duplicates,
            "nonpositive": self.nonpositive,
            "nonfinite": self.nonfinite,
            "invalid_range": self.invalid_range,
            "bad_volume": self.bad_volume,
            "flat_ratio": round(self.flat_ratio, 6),
            "outlier_ratio": round(self.outlier_ratio, 6),
            "max_gap_bars": self.max_gap_bars,
            "on_grid_bars": self.on_grid_bars,
            "gaps": self.gaps,
            "gap_samples": self.gap_samples[:10],
            "passed": self.passed,
            "failures": self.failures,
        }
        if self.conflicting_duplicates:
            payload["conflicting_duplicates"] = self.conflicting_duplicates
            payload["duplicate_samples"] = self.duplicate_samples[:3]
        if self.misaligned:
            payload["misaligned"] = self.misaligned
            if self.misaligned_samples:
                payload["misaligned_samples"] = self.misaligned_samples[:5]
        if self.bad_price_samples:
            payload["bad_price_samples"] = self.bad_price_samples[:5]
        if self.funding_expected:
            payload["funding_expected"] = self.funding_expected
            payload["funding_missing"] = self.funding_missing
            if self.funding_missing_samples:
                payload["funding_missing_samples"] = self.funding_missing_samples[:5]
            if self.funding_missing_ranges:
                payload["funding_missing_ranges"] = self.funding_missing_ranges[:3]
            if self.funding_off_grid:
                payload["funding_off_grid"] = self.funding_off_grid
                payload["funding_off_grid_samples"] = self.funding_off_grid_samples[:5]
        if self.interval_h:
            payload["interval_h"] = self.interval_h
        if self.divergence_median is not None:
            payload["divergence_median"] = round(self.divergence_median, 6)
            payload["divergence_p95"] = round(self.divergence_p95 or 0.0, 6)
        if self.divergence_samples:
            payload["divergence_samples"] = self.divergence_samples[:3]
        if self.uncomparable_closes:
            payload["uncomparable_closes"] = self.uncomparable_closes
            payload["uncomparable_samples"] = self.uncomparable_samples[:3]
        if self.missing_bars:
            payload["missing_bars"] = self.missing_bars
            payload["missing_samples"] = self.missing_samples[:5]
            if self.missing_ranges:
                payload["missing_ranges"] = self.missing_ranges[:3]
        if self.gap_ranges:
            payload["gap_ranges"] = self.gap_ranges[:3]
        if self.window_start_ts is not None and self.window_end_ts is not None:
            payload["window_start_ts"] = self.window_start_ts
            payload["window_end_ts"] = self.window_end_ts
        return payload


def check_bars(
    frame: pd.DataFrame,
    *,
    name: str,
    timeframe: str,
    thresholds: QualityThresholds | None = None,
) -> CheckResult:
    limits = thresholds or QualityThresholds()
    result = CheckResult(name=name)
    if frame.empty:
        result.failures.append("empty series")
        return result

    required = ("open_ts", "open", "high", "low", "close")
    missing = [column for column in required if column not in frame.columns]
    if missing:
        result.failures.append("missing column: " + ", ".join(missing))
        return result
    stamps = pd.to_numeric(frame["open_ts"], errors="coerce")
    if stamps.isna().any():
        # Sorting mixed text and numbers can crash the timestamp cast later, so a
        # corrupt file is a failed check with a reason, not a traceback.
        result.failures.append(f"{int(stamps.isna().sum())} rows with a non-numeric timestamp")
        return result
    # `inf` is numeric to pandas and `int(inf)` raises: a hand-edited file
    # used to take the gate down instead of failing it. A fractional stamp
    # would be truncated by the same cast, so both stop here.
    infinite = int((~np.isfinite(stamps)).sum())
    if infinite:
        result.failures.append(f"{infinite} rows with a non-finite timestamp")
        return result
    fractional = int((stamps % 1 != 0).sum())
    if fractional:
        result.failures.append(f"{fractional} rows with a non-integer timestamp")
        return result
    far = _beyond_range(stamps)
    if far:
        result.failures.append(f"{far} rows with a timestamp outside the supported range")
        return result
    ordered = frame.assign(open_ts=stamps).sort_values("open_ts").reset_index(drop=True)
    result.rows = len(ordered)
    result.first_ts = int(ordered["open_ts"].iloc[0])
    result.last_ts = int(ordered["open_ts"].iloc[-1])
    step = timeframe_ms(timeframe)

    # Count the grid points the span covers, not the raw span: an off-grid
    # first bar used to add a point that no bar could ever fill.
    first_grid = (result.first_ts + step - 1) // step
    last_grid = result.last_ts // step
    result.expected_bars = max(0, last_grid - first_grid + 1)
    result.duplicates = int(ordered["open_ts"].duplicated().sum())
    # Coverage counts distinct bars on the timeframe grid, not rows. A duplicate
    # used to raise coverage over 100%, and so did an off-grid bar: it stood in
    # for the grid point it replaced while the hole stayed unnamed. The window
    # check already counts only grid bars.
    on_grid = ordered.loc[(ordered["open_ts"] % step) == 0, "open_ts"]
    result.on_grid_bars = int(on_grid.nunique())
    result.coverage = (
        result.on_grid_bars / result.expected_bars if result.expected_bars else 0.0
    )

    # A text price in a corrupt file used to raise in `to_numpy(dtype=float)`.
    # Coercing it to NaN turns it into the same non-finite failure as a real
    # NaN, with a sample that names the bar.
    prices = ordered[["open", "high", "low", "close"]].apply(pd.to_numeric, errors="coerce")
    values = prices.to_numpy(dtype=float)
    if result.duplicates:
        # A repeated row is a rewrite; a duplicated timestamp with two different
        # candles is corruption. The report names the second kind, so an
        # operator knows whether to deduplicate or re-download.
        repeated = ordered.loc[ordered["open_ts"].duplicated(keep=False), ["open_ts"]]
        rows = repeated.join(prices)
        spread = rows.groupby("open_ts").nunique(dropna=False)
        conflict_times = spread.index[spread.max(axis=1) > 1]
        result.conflicting_duplicates = int(len(conflict_times))
        for stamp in conflict_times[:3]:
            closes = rows.loc[rows["open_ts"] == stamp, "close"].tolist()
            result.duplicate_samples.append(
                {
                    "open_ts": int(stamp),
                    "closes": [float(value) if np.isfinite(value) else None for value in closes],
                }
            )
    finite = np.isfinite(values)
    # NaN and infinity pass every comparison: `nan <= 0` is false and a NaN
    # close is dropped by pct_change, so a corrupt bar used to reach the gate
    # with no failure at all. Finiteness is checked first.
    result.nonfinite = int((~finite).any(axis=1).sum())
    result.nonpositive = int(((values <= 0) & finite).any(axis=1).sum())
    # A candle is a range: the high is the maximum of the interval and the
    # low the minimum (Binance and OKX define them that way). A body outside
    # that range is corrupt data, not a price, even when high >= low.
    finite_rows = finite.all(axis=1)
    body_top = np.maximum(values[:, 0], values[:, 3])
    body_bottom = np.minimum(values[:, 0], values[:, 3])
    malformed = finite_rows & (
        (values[:, 1] < values[:, 2])
        | (values[:, 1] < body_top)
        | (values[:, 2] > body_bottom)
    )
    result.invalid_range = int(malformed.sum())
    for index in np.flatnonzero((~finite).any(axis=1) | malformed)[:5]:
        reason = "not finite" if not finite[index].all() else "outside its high-low range"
        result.bad_price_samples.append(
            {"open_ts": int(ordered["open_ts"].iloc[index]), "reason": reason}
        )
    if "volume_base" in ordered.columns:
        volume = pd.to_numeric(ordered["volume_base"], errors="coerce").to_numpy(dtype=float)
        # A negative or missing volume is corrupt data too: the writer keeps
        # volume non-negative, and a gate that ignores it admits a bad file.
        result.bad_volume = int((~np.isfinite(volume) | (volume < 0)).sum())

    flat = (
        (prices["open"] == prices["high"])
        & (prices["high"] == prices["low"])
        & (prices["low"] == prices["close"])
    )
    result.flat_ratio = float(flat.sum()) / result.rows

    # The coerced closes, not the raw column: a text price would raise here.
    returns = prices["close"].pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    if len(returns) > 10:
        sigma = float(returns.std())
        if sigma > 0:
            result.outlier_ratio = float((returns.abs() > limits.outlier_sigma * sigma).sum()) / len(
                returns
            )

    deltas = ordered["open_ts"].diff().dropna().astype("int64")
    bad = deltas[deltas > step]
    result.gaps = int(len(bad))
    if result.gaps:
        result.max_gap_bars = int((bad.max() // step) - 1)
        for idx in bad.index:
            previous = int(ordered.loc[idx - 1, "open_ts"])
            current = int(ordered.loc[idx, "open_ts"])
            missing = int((current - previous) // step - 1)
            if len(result.gap_samples) < 10:
                result.gap_samples.append(
                    {"after_ts": previous, "before_ts": current, "missing": missing}
                )
            # Every gap is already one contiguous run, so a refetch can ask for
            # [start, end] without rebuilding the list from the delta.
            if len(result.gap_ranges) < MAX_RANGES:
                result.gap_ranges.append(
                    {"start_ts": previous + step, "end_ts": current - step, "bars": missing}
                )

    misaligned = int((ordered["open_ts"] % step != 0).sum())
    result.misaligned = misaligned
    if misaligned:
        # Name the first bad stamps: a count alone forces a full re-scan of a
        # series with one shifted bar.
        off_grid = ordered.loc[ordered["open_ts"] % step != 0, "open_ts"]
        result.misaligned_samples = [int(stamp) for stamp in off_grid.iloc[:5]]
        result.failures.append(f"{misaligned} bars not aligned to the {timeframe} grid")

    if result.coverage < limits.min_coverage:
        result.failures.append(
            f"coverage {result.coverage:.4%} below {limits.min_coverage:.2%}"
        )
    if result.max_gap_bars > limits.max_gap_bars:
        result.failures.append(
            f"gap of {result.max_gap_bars} bars exceeds {limits.max_gap_bars}"
        )
    if result.duplicates:
        if result.conflicting_duplicates:
            result.failures.append(
                f"{result.duplicates} duplicate timestamps, "
                f"{result.conflicting_duplicates} with different prices"
            )
        else:
            result.failures.append(f"{result.duplicates} duplicate timestamps")
    if result.nonpositive:
        result.failures.append(f"{result.nonpositive} non-positive prices")
    if result.nonfinite:
        result.failures.append(f"{result.nonfinite} bars with a non-finite price")
    if result.invalid_range:
        result.failures.append(f"{result.invalid_range} bars with an invalid high-low range")
    if result.bad_volume:
        result.failures.append(f"{result.bad_volume} bars with negative or non-finite volume")
    if result.flat_ratio >= limits.max_flat_ratio:
        result.failures.append(f"flat bars ratio {result.flat_ratio:.4%} too high")

    result.passed = not result.failures
    return result


def compare_venues(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    name: str,
    symbol: str,
    thresholds: QualityThresholds | None = None,
) -> CheckResult:
    limits = thresholds or QualityThresholds()
    result = CheckResult(name=name)
    if left.empty or right.empty:
        result.failures.append("one side has no data")
        return result

    # A corrupt venue file must fail the gate, not crash it. A missing column
    # raised KeyError in the merge, and a text close raised in the subtraction.
    required = ("open_ts", "close")
    missing = sorted({column for column in required
                     for side in (left, right) if column not in side.columns})
    if missing:
        result.failures.append("missing column: " + ", ".join(missing))
        return result
    left_stamps = pd.to_numeric(left["open_ts"], errors="coerce")
    right_stamps = pd.to_numeric(right["open_ts"], errors="coerce")
    bad_stamps = int(left_stamps.isna().sum() + right_stamps.isna().sum())
    if bad_stamps:
        result.failures.append(f"{bad_stamps} rows with a non-numeric timestamp")
        return result
    fractional = int((left_stamps % 1 != 0).sum() + (right_stamps % 1 != 0).sum())
    if fractional:
        result.failures.append(f"{fractional} rows with a non-integer timestamp")
        return result
    far = _beyond_range(left_stamps) + _beyond_range(right_stamps)
    if far:
        result.failures.append(f"{far} rows with a timestamp outside the supported range")
        return result
    left = pd.DataFrame(
        {"open_ts": left_stamps.astype("int64"),
         "close": pd.to_numeric(left["close"], errors="coerce")}
    )
    right = pd.DataFrame(
        {"open_ts": right_stamps.astype("int64"),
         "close": pd.to_numeric(right["close"], errors="coerce")}
    )

    # A duplicate timestamp makes the merge emit more rows than either side
    # holds. The alignment ratio then goes over 1 and a pair with a missing bar
    # can look fully covered. Reject the frame before the join.
    duplicates = int(left["open_ts"].duplicated().sum() + right["open_ts"].duplicated().sum())
    result.duplicates = duplicates
    if duplicates:
        result.failures.append(f"{duplicates} duplicate timestamps in the venue frames")
        result.passed = False
        return result

    merged = left[["open_ts", "close"]].merge(
        right[["open_ts", "close"]], on="open_ts", suffixes=("_a", "_b")
    )
    if merged.empty:
        result.failures.append("no aligned timestamps")
        return result

    basis = (merged["close_a"] - merged["close_b"]).abs() / merged["close_b"].abs()
    result.rows = len(merged)
    # The basis is measured on the join, so two venues that share five bars in a
    # hundred used to agree with themselves and pass the gate. A comparison that
    # covers almost nothing is not evidence of anything.
    smaller = min(len(left), len(right))
    result.aligned_ratio = result.rows / smaller if smaller else 0.0
    if result.aligned_ratio < limits.min_coverage:
        result.failures.append(
            f"only {result.rows} of {smaller} bars align ({result.aligned_ratio:.2%})"
        )
    # A zero or non-finite close makes its basis non-finite, and NaN compares
    # false against every threshold: a frame with no comparable close used to
    # pass the gate with a NaN median. The gate needs evidence, so those rows
    # are a failure, not a silent omission.
    # A negative close is corrupt, not a price. Two venues that share the same
    # sign flip agreed on it and passed with a zero basis, so positivity is part
    # of comparability, next to finite and non-zero values.
    positive = ((merged["close_a"] > 0) & (merged["close_b"] > 0)).to_numpy()
    finite = np.isfinite(basis.to_numpy(dtype=float)) & positive
    if not finite.all():
        result.uncomparable_closes = int((~finite).sum())
        result.failures.append(
            f"{result.uncomparable_closes} of {len(basis)} closes are not comparable "
            "(zero, negative or not finite)"
        )
        for index, ok in zip(merged.index, finite, strict=True):
            if ok or len(result.uncomparable_samples) >= 3:
                continue
            close_a = float(merged.loc[index, "close_a"])
            close_b = float(merged.loc[index, "close_b"])
            result.uncomparable_samples.append(
                {
                    "open_ts": int(merged.loc[index, "open_ts"]),
                    "close_a": close_a if np.isfinite(close_a) else None,
                    "close_b": close_b if np.isfinite(close_b) else None,
                }
            )
    comparable = basis[finite]
    if comparable.empty:
        result.failures.append("no comparable closes")
        return result
    result.divergence_median = float(comparable.median())
    result.divergence_p95 = float(comparable.quantile(0.95))
    threshold = (
        limits.divergence_major if symbol in limits.majors else limits.divergence_alt
    )
    breaches = int((comparable > threshold).sum())
    if breaches:
        result.failures.append(
            f"{breaches} of {len(comparable)} closes diverge more than {threshold:.2%}"
        )
        for index in comparable.nlargest(3).index:
            result.divergence_samples.append(
                {
                    "open_ts": int(merged.loc[index, "open_ts"]),
                    "close_a": float(merged.loc[index, "close_a"]),
                    "close_b": float(merged.loc[index, "close_b"]),
                    "basis": float(basis.loc[index]),
                }
            )
    result.passed = not result.failures
    return result


def infer_funding_interval_h(frame: pd.DataFrame, default: int = 8) -> int:
    """Settlement spacing from the data itself (4 h or 8 h per contract).

    The median is not the interval: with one missing settlement, half the
    deltas can be the doubled gap, so the median of 8 h and 16 h lands on 12 h.
    The most common positive spacing is the venue's interval; ties go to the
    shorter one, so one gap cannot inflate the expected count.
    """
    if frame.empty or len(frame) < 2:
        return default
    deltas = frame.sort_values("funding_ts")["funding_ts"].diff().dropna()
    hours = [int(round(float(delta) / 3_600_000)) for delta in deltas if delta > 0]
    counts: dict[int, int] = {}
    for value in hours:
        if value > 0:
            counts[value] = counts.get(value, 0) + 1
    if not counts:
        return default
    return min(counts, key=lambda value: (-counts[value], value))


def check_window_coverage(
    frame: pd.DataFrame,
    *,
    name: str,
    start_ms: int,
    end_ms: int,
    timeframe: str,
    thresholds: QualityThresholds | None = None,
) -> CheckResult:
    """Coverage against the requested analysis window, not the series span.

    A one-day series can have 100% internal coverage and still be unusable for
    a 180-day walk-forward. This check compares distinct bars in
    ``[start_ms, end_ms)`` with the bars the window requires.
    """
    limits = thresholds or QualityThresholds()
    result = CheckResult(name=name)
    result.window_start_ts = int(start_ms)
    result.window_end_ts = int(end_ms)
    step = timeframe_ms(timeframe)
    # An inverted window used to report only "coverage 0.00%", which reads like
    # a short series instead of a caller error.
    if end_ms <= start_ms:
        result.failures.append("window ends before it starts")
        return result
    # Count the grid points whose open falls in [start, end), not the length of
    # the window divided by the step. A window that ends between two bars used
    # to floor the last partial step, and two bars then read as 200% coverage:
    # a full window, with no failure, even when one bar was missing.
    first_index = (start_ms + step - 1) // step
    last_index = (end_ms - 1) // step if end_ms > 0 else -1
    result.expected_bars = max(0, last_index - first_index + 1)
    # The missing list below has one entry per absent grid point. A config date
    # far in the future (or a bad unit) would allocate millions of them; the
    # gate names the oversize window instead of exhausting memory.
    if result.expected_bars > MAX_WINDOW_BARS:
        result.failures.append(
            f"window needs {result.expected_bars} bars, "
            f"more than the {MAX_WINDOW_BARS} this check verifies"
        )
        return result
    if frame.empty:
        result.failures.append("no bars in the requested window")
        return result

    if "open_ts" not in frame.columns:
        result.failures.append("missing column: open_ts")
        return result
    stamps = pd.to_numeric(frame["open_ts"], errors="coerce")
    bad_stamps = int(stamps.isna().sum())
    if bad_stamps:
        result.failures.append(f"{bad_stamps} rows with a non-numeric timestamp")
        return result
    fractional = int((stamps % 1 != 0).sum())
    if fractional:
        result.failures.append(f"{fractional} rows with a non-integer timestamp")
        return result
    far = _beyond_range(stamps)
    if far:
        result.failures.append(f"{far} rows with a timestamp outside the supported range")
        return result
    ordered = frame.assign(open_ts=stamps).sort_values("open_ts")
    in_window = ordered[
        (ordered["open_ts"] >= start_ms) & (ordered["open_ts"] < end_ms)
    ]
    result.rows = len(in_window)
    if result.rows:
        result.first_ts = int(in_window["open_ts"].iloc[0])
        result.last_ts = int(in_window["open_ts"].iloc[-1])
    present = {int(value) for value in in_window["open_ts"].unique()}
    # Only a bar on the grid covers a grid point. An off-grid bar inside the
    # window used to raise coverage to 100% while the grid point it replaced
    # was named missing: the gate passed over a hole it had just reported.
    on_grid = {stamp for stamp in present if stamp % step == 0}
    result.misaligned = int((in_window["open_ts"] % step != 0).sum())
    result.coverage = len(on_grid) / result.expected_bars if result.expected_bars else 0.0
    # An unaligned window edge cannot hold a bar: the first possible open is the
    # next grid point. Comparing against the raw edge failed a complete series
    # whenever the window started or ended between two bars.
    if result.rows and result.first_ts is not None and result.first_ts > first_index * step:
        result.failures.append(
            f"series starts {result.first_ts - first_index * step} ms after the first bar of the window"
        )
    if result.rows and result.last_ts is not None and result.last_ts < last_index * step:
        result.failures.append(
            f"series ends {last_index * step - result.last_ts} ms before the last bar of the window"
        )
    if result.misaligned:
        result.failures.append(f"{result.misaligned} bars not aligned to the {timeframe} grid")
    if result.coverage < limits.min_coverage:
        result.failures.append(
            f"window coverage {result.coverage:.4%} below {limits.min_coverage:.2%}"
        )
    # Count the grid points the window needs but the series does not have, and
    # name the first few so an operator can refetch them instead of guessing
    # from a percentage. Consecutive holes are also kept as runs, so a refetch
    # asks for a range instead of a list of stamps.
    missing = [
        index * step for index in range(first_index, last_index + 1)
        if index * step not in present
    ]
    result.missing_bars = len(missing)
    result.missing_samples = missing[:5]
    for stamp in missing[:MAX_RANGES]:
        if result.missing_ranges and stamp - result.missing_ranges[-1]["end_ts"] == step:
            result.missing_ranges[-1]["end_ts"] = stamp
            result.missing_ranges[-1]["bars"] += 1
        else:
            result.missing_ranges.append({"start_ts": stamp, "end_ts": stamp, "bars": 1})
    result.passed = not result.failures
    return result


def check_funding(
    frame: pd.DataFrame,
    *,
    name: str,
    interval_h: int,
) -> CheckResult:
    result = CheckResult(name=name)
    if frame.empty:
        result.failures.append("no funding data")
        return result
    if "funding_ts" not in frame.columns:
        result.failures.append("missing column: funding_ts")
        return result
    # A hand-edited or half-written funding file used to raise in the sort or in
    # the integer cast; the gate must fail with a reason, like the bar checks.
    stamps = pd.to_numeric(frame["funding_ts"], errors="coerce")
    bad_stamps = int(stamps.isna().sum())
    if bad_stamps:
        result.failures.append(f"{bad_stamps} rows with a non-numeric timestamp")
        return result
    fractional = int((stamps % 1 != 0).sum())
    if fractional:
        result.failures.append(f"{fractional} rows with a non-integer timestamp")
        return result
    far = _beyond_range(stamps)
    if far:
        result.failures.append(f"{far} rows with a timestamp outside the supported range")
        return result
    ordered = (frame.assign(funding_ts=stamps.astype("int64"))
               .sort_values("funding_ts").reset_index(drop=True))
    result.rows = len(ordered)
    result.first_ts = int(ordered["funding_ts"].iloc[0])
    result.last_ts = int(ordered["funding_ts"].iloc[-1])
    if "rate" in ordered.columns:
        rates = pd.to_numeric(ordered["rate"], errors="coerce").to_numpy(dtype=float)
        bad_rates = int((~np.isfinite(rates)).sum())
    else:
        bad_rates = 0

    # Hard-coding 8 h would overstate cost on 4 h contracts.
    inferred = infer_funding_interval_h(ordered, default=interval_h)
    # The data can shorten the documented interval (a 4 h contract), but it
    # cannot lengthen it: when every other settlement is missing, the spacing
    # doubles and the gate would check the holes against their own spacing.
    interval_h = inferred if inferred <= interval_h else interval_h
    result.interval_h = interval_h
    step = interval_h * 3600 * 1000
    # Settlements are not always phase-aligned with the window edges, so round
    # instead of flooring: otherwise coverage can exceed 100%.
    span_intervals = (result.last_ts - result.first_ts) / step
    if span_intervals > MAX_FUNDING_SAMPLES:
        # A finite but impossible span (9e15 ms, say) used to build this list
        # with hundreds of millions of entries and hang on corrupt data.
        result.expected_bars = int(span_intervals) + 1
        result.funding_expected = result.expected_bars
        result.failures.append(
            f"funding span needs {result.expected_bars} settlements, "
            f"more than the {MAX_FUNDING_SAMPLES} this check verifies"
        )
        result.passed = False
        return result
    result.expected_bars = int(round(span_intervals)) + 1
    result.funding_expected = result.expected_bars
    # Distinct settlements, not rows: a repeated row used to stand in for a
    # settlement the venue never published, hiding the gap.
    present = {int(value) for value in ordered["funding_ts"].unique()}
    result.duplicates = int(ordered["funding_ts"].duplicated().sum())
    # Tolerate the venue skipping a settlement around a halt; count, do not fail.
    missing = [result.first_ts + index * step
               for index in range(result.expected_bars)
               if result.first_ts + index * step not in present]
    result.funding_missing = len(missing)
    result.funding_missing_samples = missing[:5]
    # Consecutive holes are one refetch, as in the bar window: a two-settlement
    # outage is a range, not two separate stamps the caller has to rejoin.
    for stamp in missing[:MAX_RANGES]:
        if result.funding_missing_ranges and stamp - result.funding_missing_ranges[-1]["end_ts"] == step:
            result.funding_missing_ranges[-1]["end_ts"] = stamp
            result.funding_missing_ranges[-1]["bars"] += 1
        else:
            result.funding_missing_ranges.append(
                {"start_ts": stamp, "end_ts": stamp, "bars": 1}
            )
    # Only a settlement on the phase grid covers a grid point. Counting every
    # stamp let an off-grid row stand in for a missing settlement: [0, 8 h,
    # 17 h] read 100% while 16 h was absent, and an extra stamp read 133%.
    off_grid = sorted(
        stamp for stamp in present if (stamp - result.first_ts) % step
    )
    result.funding_off_grid = len(off_grid)
    result.funding_off_grid_samples = off_grid[:5]
    on_grid = result.expected_bars - result.funding_missing
    result.coverage = on_grid / result.expected_bars if result.expected_bars else 0.0
    if result.funding_missing > 1:
        result.failures.append(f"{result.funding_missing} missing settlements")
    if result.funding_off_grid:
        result.failures.append(
            f"{result.funding_off_grid} settlements off the {interval_h} h grid"
        )
    if result.duplicates:
        result.failures.append(f"{result.duplicates} duplicate settlement timestamps")
    if bad_rates:
        result.failures.append(f"{bad_rates} settlements with a non-finite rate")
    result.passed = not result.failures
    return result
