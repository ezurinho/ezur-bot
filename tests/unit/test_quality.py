import json

import pandas as pd
import pytest


import pares.quality.report as report_module
from pares.domain.types import timeframe_ms
from pares.quality.report import QualityReport, write_report
from pares.quality.checks import (
    QualityThresholds,
    check_bars,
    check_funding,
    check_window_coverage,
    compare_venues,
    infer_funding_interval_h,
)

TF = "1h"
STEP = timeframe_ms(TF)


def _frame(timestamps: list[int], price: float = 100.0) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open_ts": timestamps,
            "open": [price] * len(timestamps),
            "high": [price * 1.01] * len(timestamps),
            "low": [price * 0.99] * len(timestamps),
            "close": [price] * len(timestamps),
            "volume_base": [1.0] * len(timestamps),
            "volume_quote": [price] * len(timestamps),
        }
    )


def test_a_failed_report_write_keeps_the_previous_file(tmp_path, monkeypatch) -> None:
    path = tmp_path / "20260101T000000Z.json"
    path.write_text('{"old": true}', encoding="utf-8")
    report = QualityReport(run_id="20260101T000000Z", generated_at="x", results=[])

    def disk_full(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(report_module.os, "replace", disk_full)
    with pytest.raises(OSError):
        write_report(report, tmp_path)

    assert json.loads(path.read_text(encoding="utf-8")) == {"old": True}
    assert list(tmp_path.glob("*.tmp")) == []


def test_two_runs_in_the_same_second_keep_both_reports(tmp_path) -> None:
    # The run id stops at the second, and os.replace replaces an existing file
    # silently: a second run inside the same second erased the first report.
    first = QualityReport(run_id="20260101T000000Z", generated_at="first", results=[])
    second = QualityReport(run_id="20260101T000000Z", generated_at="second", results=[])

    first_path = write_report(first, tmp_path)
    second_path = write_report(second, tmp_path)

    assert first_path.name == "20260101T000000Z.json"
    assert second_path.name == "20260101T000000Z-2.json"
    assert json.loads(first_path.read_text(encoding="utf-8"))["generated_at"] == "first"
    assert json.loads(second_path.read_text(encoding="utf-8"))["generated_at"] == "second"


def test_a_report_write_leaves_no_temporary_file(tmp_path) -> None:
    report = QualityReport(run_id="20260102T000000Z", generated_at="x", results=[])

    path = write_report(report, tmp_path)

    assert path.name == "20260102T000000Z.json"
    assert list(tmp_path.glob("*.tmp")) == []
    assert json.loads(path.read_text(encoding="utf-8"))["run_id"] == "20260102T000000Z"


def test_complete_series_passes() -> None:
    frame = _frame([i * STEP for i in range(48)])
    result = check_bars(frame, name="okx/spot/BTC/1h", timeframe=TF)
    assert result.passed, result.failures
    assert result.coverage == 1.0


def test_gap_is_measured_in_bars() -> None:
    stamps = [i * STEP for i in range(10)] + [(15 + i) * STEP for i in range(10)]
    result = check_bars(_frame(stamps), name="gap", timeframe=TF)
    assert result.max_gap_bars == 5
    assert not result.passed


def test_gap_ranges_name_each_hole_for_a_refetch() -> None:
    stamps = [0, STEP, 2 * STEP, 5 * STEP, 6 * STEP, 9 * STEP]
    result = check_bars(_frame(stamps), name="gaps", timeframe=TF)
    assert result.gap_ranges == [
        {"start_ts": 3 * STEP, "end_ts": 4 * STEP, "bars": 2},
        {"start_ts": 7 * STEP, "end_ts": 8 * STEP, "bars": 2},
    ]
    assert result.as_dict()["gap_ranges"] == result.gap_ranges


def test_an_off_grid_bar_cannot_push_coverage_over_one_hundred() -> None:
    # The bar at half a step sat between 0 and 1 h: the old row count made
    # coverage 150% and hid that no grid point was missing.
    result = check_bars(_frame([0, STEP // 2, STEP]), name="shifted", timeframe=TF)
    assert result.coverage == pytest.approx(1.0)
    assert result.on_grid_bars == 2
    assert result.misaligned == 1


def test_a_series_that_starts_off_grid_does_not_expect_a_missing_point() -> None:
    # Bars at 30 min, 1 h, 2 h and 2.5 h cover both grid points they span.
    # The old span count expected three and read 67% on a series with no hole.
    stamps = [STEP // 2, STEP, 2 * STEP, 2 * STEP + STEP // 2]
    result = check_bars(_frame(stamps), name="shifted", timeframe=TF)
    assert result.expected_bars == 2
    assert result.on_grid_bars == 2
    assert result.coverage == 1.0
    assert result.as_dict()["on_grid_bars"] == 2
    assert not result.passed


def test_a_gap_list_is_bounded_while_the_count_stays_exact() -> None:
    # 150 holes used to keep 150 dicts in memory for a list the JSON shows as
    # three. The count stays exact; the stored ranges stop at 100.
    stamps = [i * 3 * STEP for i in range(150)]
    result = check_bars(_frame(stamps), name="many gaps", timeframe=TF)
    assert result.gaps == 149
    assert len(result.gap_ranges) == 100


def test_an_impossible_funding_span_fails_before_building_the_list() -> None:
    # 9e15 is below the float precision limit, so the range guard passed it. With
    # an 8 h interval the check then built 312 million missing settlements.
    hour = 3_600_000
    frame = pd.DataFrame(
        {
            "funding_ts": [0, 8 * hour, 16 * hour, 24 * hour, 9 * 10**15],
            "rate": [0.0001] * 5,
        }
    )
    result = check_funding(frame, name="huge span", interval_h=8)
    assert not result.passed
    assert any("more than the 1000000" in failure for failure in result.failures)


def test_a_timestamp_beyond_the_supported_range_fails_instead_of_crashing() -> None:
    # 1e18 is finite and whole, but past the last exactly-held float integer.
    # The int64 cast saturated it, and the funding check then built a range of
    # billions of steps from the fake span.
    far = 10**18
    frame = _frame([i * STEP for i in range(6)])
    frame.loc[2, "open_ts"] = far
    reason = "outside the supported range"
    bars = check_bars(frame, name="far", timeframe=TF)
    assert any(reason in failure for failure in bars.failures)
    window = check_window_coverage(
        frame, name="far", start_ms=0, end_ms=6 * STEP, timeframe=TF
    )
    assert any(reason in failure for failure in window.failures)
    venues = compare_venues(_frame([i * STEP for i in range(6)]), frame,
                            name="far", symbol="BTC")
    assert any(reason in failure for failure in venues.failures)
    funding = check_funding(
        frame.rename(columns={"open_ts": "funding_ts"}), name="far", interval_h=8
    )
    assert any(reason in failure for failure in funding.failures)


def test_a_non_finite_price_fails_the_gate() -> None:
    # NaN <= 0 is false and pct_change drops it, so this bar used to pass.
    frame = _frame([i * STEP for i in range(20)])
    frame.loc[3, "close"] = float("nan")
    result = check_bars(frame, name="nan", timeframe=TF)
    assert result.nonfinite == 1
    assert any("non-finite" in failure for failure in result.failures)
    assert result.bad_price_samples == [{"open_ts": 3 * STEP, "reason": "not finite"}]
    assert not result.passed


def test_a_bar_with_high_below_low_fails_the_gate() -> None:
    frame = _frame([i * STEP for i in range(20)])
    frame.loc[4, "high"] = 50.0
    result = check_bars(frame, name="inverted", timeframe=TF)
    assert result.invalid_range == 1
    assert any("high-low range" in failure for failure in result.failures)
    assert not result.passed


def test_a_body_outside_the_high_low_range_fails_the_gate() -> None:
    frame = _frame([i * STEP for i in range(20)])
    frame.loc[5, "close"] = 500.0
    result = check_bars(frame, name="body", timeframe=TF)
    assert result.invalid_range == 1
    assert not result.passed


def test_negative_volume_fails_the_gate() -> None:
    frame = _frame([i * STEP for i in range(20)])
    frame.loc[6, "volume_base"] = -1.0
    result = check_bars(frame, name="volume", timeframe=TF)
    assert result.bad_volume == 1
    assert any("volume" in failure for failure in result.failures)
    assert not result.passed


def test_a_clean_series_has_no_price_problem() -> None:
    result = check_bars(_frame([i * STEP for i in range(20)]), name="ok", timeframe=TF)
    assert (result.nonfinite, result.invalid_range, result.bad_volume) == (0, 0, 0)
    assert result.bad_price_samples == []


def test_duplicates_fail() -> None:
    stamps = [i * STEP for i in range(5)] + [4 * STEP]
    result = check_bars(_frame(stamps), name="dupes", timeframe=TF)
    assert result.duplicates == 1
    assert not result.passed


def test_flat_bars_ratio_is_reported() -> None:
    frame = _frame([i * STEP for i in range(10)])
    frame.loc[:, "high"] = frame["open"]
    frame.loc[:, "low"] = frame["open"]
    result = check_bars(frame, name="flat", timeframe=TF)
    assert result.flat_ratio == 1.0
    assert not result.passed


def test_cross_venue_divergence_threshold_is_asset_aware() -> None:
    stamps = [i * STEP for i in range(20)]
    left = _frame(stamps, 100.0)
    right = _frame(stamps, 100.0)
    right.loc[0, "close"] = 100.6  # 0.6% on a major
    result = compare_venues(
        left, right, name="basis", symbol="BTC", thresholds=QualityThresholds()
    )
    assert result.divergence_p95 is not None
    assert not result.passed

    alt = compare_venues(
        left, right, name="basis", symbol="SUI", thresholds=QualityThresholds()
    )
    assert alt.passed


def test_funding_coverage_counts_distinct_settlements_when_a_row_is_duplicated() -> None:
    hour = 3_600_000
    stamps = [0, 8, 8, 16, 40]
    frame = pd.DataFrame(
        {
            "funding_ts": [stamp * hour for stamp in stamps],
            "rate": [0.0001] * len(stamps),
        }
    )
    result = check_funding(frame, name="funding", interval_h=8)
    assert result.expected_bars == 6
    assert result.duplicates == 1
    # 24 h and 32 h never arrived; the repeated 8 h row cannot stand in for them.
    assert result.funding_missing == 2
    assert result.coverage == pytest.approx(4 / 6)
    assert not result.passed


def test_duplicate_funding_settlement_fails_the_gate() -> None:
    hour = 3_600_000
    stamps = [0, 8, 8, 16]
    frame = pd.DataFrame(
        {
            "funding_ts": [stamp * hour for stamp in stamps],
            "rate": [0.0001] * len(stamps),
        }
    )
    result = check_funding(frame, name="funding", interval_h=8)
    assert result.funding_missing == 0
    assert result.duplicates == 1
    assert not result.passed


def test_a_text_funding_timestamp_fails_instead_of_raising() -> None:
    hour = 3_600_000
    frame = pd.DataFrame({"funding_ts": ["oops", 8 * hour], "rate": [0.0001, 0.0001]})
    result = check_funding(frame, name="funding", interval_h=8)
    assert not result.passed
    assert any("non-numeric timestamp" in failure for failure in result.failures)


def test_a_missing_settlement_does_not_change_the_interval() -> None:
    # 8 h and 16 h deltas: the median would say 12 h and hide the gap.
    hour = 3_600_000
    frame = pd.DataFrame({"funding_ts": [0, 8 * hour, 24 * hour], "rate": [0.0001] * 3})
    assert infer_funding_interval_h(frame) == 8


def test_a_sparse_series_cannot_double_its_own_funding_interval() -> None:
    # Every other settlement missing made every delta 16 h, so the inferred
    # interval doubled and the holes were measured against themselves: 3/3
    # settlements, 100% coverage, gate passed. The documented 8 h is a floor.
    hour = 3_600_000
    stamps = [0, 16 * hour, 32 * hour]
    frame = pd.DataFrame({"funding_ts": stamps, "rate": [0.0001] * len(stamps)})
    result = check_funding(frame, name="sparse", interval_h=8)
    assert result.interval_h == 8
    assert result.expected_bars == 5
    assert result.funding_missing == 2
    assert not result.passed


def test_consecutive_funding_holes_are_one_range() -> None:
    hour = 3_600_000
    stamps = [0, 8 * hour, 32 * hour]
    frame = pd.DataFrame({"funding_ts": stamps, "rate": [0.0001] * len(stamps)})
    result = check_funding(frame, name="funding", interval_h=8)
    assert result.funding_missing_samples == [16 * hour, 24 * hour]
    assert result.funding_missing_ranges == [
        {"start_ts": 16 * hour, "end_ts": 24 * hour, "bars": 2}
    ]
    assert result.as_dict()["funding_missing_ranges"] == result.funding_missing_ranges


def test_a_missing_settlement_is_named() -> None:
    hour = 3_600_000
    stamps = [0, 8 * hour, 24 * hour]
    frame = pd.DataFrame({"funding_ts": stamps, "rate": [0.0001] * len(stamps)})
    result = check_funding(frame, name="funding", interval_h=8)
    assert result.funding_missing == 1
    assert result.funding_missing_samples == [16 * hour]
    assert result.as_dict()["funding_missing_samples"] == [16 * hour]


def test_an_off_grid_settlement_cannot_fill_a_hole() -> None:
    # 17 h is not a settlement of the 8 h cycle: counting it made 3 stamps cover
    # 3 slots and reported 100% while 16 h was missing. It covers nothing.
    hour = 3_600_000
    frame = pd.DataFrame(
        {"funding_ts": [0, 8 * hour, 17 * hour], "rate": [0.0001] * 3}
    )
    result = check_funding(frame, name="shifted", interval_h=8)
    assert result.funding_missing == 1
    assert result.funding_off_grid == 1
    assert result.funding_off_grid_samples == [17 * hour]
    assert result.coverage == pytest.approx(2 / 3)
    assert not result.passed
    assert any("off the 8 h grid" in failure for failure in result.failures)
    assert result.as_dict()["funding_off_grid"] == 1


def test_funding_coverage_cannot_pass_one_hundred_percent() -> None:
    # An extra settlement made coverage 4/3 on a file with every slot filled.
    hour = 3_600_000
    frame = pd.DataFrame(
        {"funding_ts": [0, 8 * hour, 16 * hour, 17 * hour], "rate": [0.0001] * 4}
    )
    result = check_funding(frame, name="extra", interval_h=8)
    assert result.coverage == 1.0
    assert result.funding_off_grid == 1
    assert not result.passed


def test_a_nonfinite_funding_rate_fails_the_gate() -> None:
    hour = 3_600_000
    frame = pd.DataFrame({"funding_ts": [0, 8 * hour], "rate": [0.0001, float("nan")]})
    result = check_funding(frame, name="funding", interval_h=8)
    assert not result.passed
    assert any("non-finite rate" in failure for failure in result.failures)


def test_cross_venue_comparison_treats_a_zero_close_as_not_comparable() -> None:
    stamps = [i * STEP for i in range(20)]
    left = _frame(stamps, 100.0)
    right = _frame(stamps, 100.0)
    right.loc[3, "close"] = 0.0
    result = compare_venues(left, right, name="basis", symbol="BTC")
    assert result.divergence_median is not None, "the other rows are still comparable"
    assert any("not comparable" in failure for failure in result.failures)
    assert not result.passed


def test_cross_venue_comparison_fails_when_a_close_is_not_finite() -> None:
    stamps = [i * STEP for i in range(20)]
    left = _frame(stamps, 100.0)
    right = _frame(stamps, 100.0)
    left.loc[3, "close"] = float("nan")
    result = compare_venues(left, right, name="basis", symbol="BTC")
    assert result.divergence_median is not None
    assert not result.passed

    blank = compare_venues(_frame(stamps, float("nan")), right, name="basis", symbol="BTC")
    assert blank.divergence_median is None
    assert not blank.passed


def test_coverage_counts_distinct_bars_when_a_row_is_duplicated() -> None:
    stamps = [0, STEP, 2 * STEP, 2 * STEP, 4 * STEP]
    result = check_bars(_frame(stamps), name="dupes-and-gap", timeframe=TF)
    assert result.rows == 5
    assert result.duplicates == 1
    assert result.coverage == 0.8
    assert not result.passed


def test_window_coverage_fails_when_the_series_is_short() -> None:
    frame = _frame([i * STEP for i in range(24)])
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=0, end_ms=48 * STEP, timeframe=TF
    )
    assert result.expected_bars == 48
    assert result.coverage == 0.5
    assert not result.passed
    assert any("window coverage" in failure for failure in result.failures)


def test_window_coverage_accepts_a_complete_window() -> None:
    frame = _frame([i * STEP for i in range(48)])
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=0, end_ms=48 * STEP, timeframe=TF
    )
    assert result.coverage == 1.0
    assert result.passed, result.failures


def test_window_coverage_counts_grid_points_when_the_end_is_not_aligned() -> None:
    # [0, step + 1) holds two hourly opens. Flooring the span called it one bar,
    # so two bars read as 200% coverage and the gate passed.
    frame = _frame([0, STEP])
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=0, end_ms=STEP + 1, timeframe=TF
    )
    assert result.expected_bars == 2
    assert result.coverage == 1.0
    assert result.passed, result.failures


def test_window_coverage_does_not_count_a_bar_before_an_unaligned_start() -> None:
    # [step + 1, 3 * step) holds only the bar at 2 * step.
    frame = _frame([0, STEP, 2 * STEP])
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=STEP + 1, end_ms=3 * STEP, timeframe=TF
    )
    assert result.expected_bars == 1
    assert result.coverage == 1.0
    assert result.passed, result.failures


def test_window_coverage_names_the_missing_bars() -> None:
    frame = _frame([0, STEP, 2 * STEP, 3 * STEP, 5 * STEP])
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=0, end_ms=6 * STEP, timeframe=TF
    )
    assert result.missing_bars == 1
    assert result.missing_samples == [4 * STEP]
    assert not result.passed
    payload = result.as_dict()
    assert payload["missing_bars"] == 1
    assert payload["missing_samples"] == [4 * STEP]


def test_an_off_grid_bar_cannot_stand_in_for_a_missing_grid_point() -> None:
    # 4 * step is missing and a bar half a step later took its place. Coverage
    # counted every distinct stamp, so it read 100% and the gate passed while
    # naming the missing bar it had just found.
    stamps = [0, STEP, 2 * STEP, 3 * STEP, 4 * STEP + STEP // 2, 5 * STEP]
    result = check_window_coverage(
        _frame(stamps), name="okx/spot/BTC/1h", start_ms=0, end_ms=6 * STEP, timeframe=TF
    )
    assert result.misaligned == 1
    assert result.missing_bars == 1
    assert result.coverage == pytest.approx(5 / 6)
    assert not result.passed
    assert any("not aligned" in failure for failure in result.failures)


def test_window_coverage_names_each_missing_run() -> None:
    result = check_window_coverage(
        _frame([0, STEP, 5 * STEP]), name="window", start_ms=0, end_ms=6 * STEP, timeframe=TF
    )
    assert result.missing_bars == 3
    assert result.missing_samples == [2 * STEP, 3 * STEP, 4 * STEP]
    assert result.missing_ranges == [{"start_ts": 2 * STEP, "end_ts": 4 * STEP, "bars": 3}]
    payload = result.as_dict()
    assert payload["missing_ranges"] == result.missing_ranges
    assert not result.passed


def test_a_window_too_long_for_the_check_fails_before_building_it() -> None:
    # A bad config date used to build one missing-bar entry per grid point;
    # 1.5 million entries took memory for a gate that could never pass now.
    result = check_window_coverage(
        _frame([0, STEP]), name="huge", start_ms=0, end_ms=1_500_000 * STEP, timeframe=TF
    )
    assert not result.passed
    assert result.missing_bars == 0
    assert result.missing_ranges == []
    assert any("more than the 1000000" in failure for failure in result.failures)
    assert result.as_dict()["window_end_ts"] == 1_500_000 * STEP


def test_a_window_that_ends_before_it_starts_names_the_order() -> None:
    result = check_window_coverage(
        _frame([0, STEP]), name="inverted", start_ms=6 * STEP, end_ms=0, timeframe=TF
    )
    assert not result.passed
    assert result.failures == ["window ends before it starts"]


def test_window_coverage_names_the_window_it_checked() -> None:
    result = check_window_coverage(
        _frame([0, STEP, 2 * STEP]), name="window", start_ms=0, end_ms=3 * STEP, timeframe=TF
    )
    payload = result.as_dict()
    assert payload["window_start_ts"] == 0
    assert payload["window_end_ts"] == 3 * STEP


def test_a_text_timestamp_fails_window_coverage_instead_of_raising() -> None:
    frame = _frame([0, STEP, 2 * STEP])
    frame["open_ts"] = frame["open_ts"].astype(object)
    frame.loc[1, "open_ts"] = "oops"
    result = check_window_coverage(
        frame, name="okx/spot/BTC/1h", start_ms=0, end_ms=3 * STEP, timeframe=TF
    )
    assert not result.passed
    assert any("non-numeric timestamp" in failure for failure in result.failures)


def test_a_duplicate_timestamp_cannot_inflate_the_venue_alignment() -> None:
    stamps = [i * STEP for i in range(100)]
    left = _frame(stamps, 100.0)
    right = _frame(stamps[:-1] + [stamps[-1], stamps[-1]], 100.0)
    result = compare_venues(left, right, name="basis", symbol="BTC")
    assert result.duplicates == 1
    assert result.aligned_ratio == 0.0
    assert any("duplicate timestamps" in failure for failure in result.failures)
    assert not result.passed


def test_a_venue_comparison_over_a_tiny_overlap_fails() -> None:
    # The basis is measured on the join, so two venues that share five bars in a
    # hundred agreed with each other and passed the gate.
    left = _frame([i * STEP for i in range(100)])
    right = _frame([(i + 95) * STEP for i in range(100)])
    result = compare_venues(left, right, name="okx/binance/BTC/1h", symbol="BTC")
    assert not result.passed
    assert any("align" in failure for failure in result.failures), result.failures
    assert abs(result.aligned_ratio - 0.05) < 1e-9


def test_a_full_overlap_keeps_its_aligned_ratio() -> None:
    stamps = [i * STEP for i in range(40)]
    result = compare_venues(_frame(stamps), _frame(stamps), name="okx/binance/BTC/1h", symbol="BTC")
    assert result.passed, result.failures
    assert result.aligned_ratio == 1.0


def test_a_venue_breach_names_the_worst_bars() -> None:
    stamps = [i * STEP for i in range(40)]
    left = _frame(stamps)
    right = _frame(stamps)
    right.loc[3, "close"] = 101.0  # ~1% over the 0.4% major threshold

    result = compare_venues(left, right, name="okx/binance/BTC/1h", symbol="BTC")

    assert not result.passed
    assert result.divergence_samples
    worst = result.divergence_samples[0]
    assert worst["open_ts"] == stamps[3]
    assert worst["close_a"] == 100.0
    assert worst["close_b"] == 101.0
    assert worst["basis"] == pytest.approx(1.0 / 101.0, rel=1e-6)
    payload = result.as_dict()
    assert payload["divergence_samples"] == result.divergence_samples[:3]


def test_a_clean_venue_comparison_has_no_divergence_samples() -> None:
    stamps = [i * STEP for i in range(10)]
    result = compare_venues(_frame(stamps), _frame(stamps), name="okx/binance/ETH/1h", symbol="ETH")
    assert result.passed, result.failures
    assert result.divergence_samples == []
    assert "divergence_samples" not in result.as_dict()


def test_a_missing_price_column_fails_instead_of_raising() -> None:
    frame = _frame([i * STEP for i in range(5)]).drop(columns=["close"])
    result = check_bars(frame, name="missing", timeframe=TF)
    assert not result.passed
    assert result.failures == ["missing column: close"]


def test_a_text_timestamp_fails_the_gate_instead_of_sorting_as_text() -> None:
    frame = _frame([i * STEP for i in range(5)])
    frame["open_ts"] = frame["open_ts"].astype(object)
    frame.loc[1, "open_ts"] = "later"
    result = check_bars(frame, name="stamp", timeframe=TF)
    assert not result.passed
    assert any("non-numeric timestamp" in failure for failure in result.failures)


def test_a_non_finite_timestamp_fails_instead_of_raising() -> None:
    frame = _frame([i * STEP for i in range(5)])
    frame["open_ts"] = frame["open_ts"].astype(object)
    frame.loc[2, "open_ts"] = float("inf")
    result = check_bars(frame, name="inf-stamp", timeframe=TF)
    assert not result.passed
    assert any("non-finite timestamp" in failure for failure in result.failures)


def test_a_fractional_bar_timestamp_is_named_not_truncated() -> None:
    frame = _frame([i * STEP for i in range(5)])
    frame["open_ts"] = frame["open_ts"].astype(object)
    frame.loc[2, "open_ts"] = 2 * STEP + 0.5
    result = check_bars(frame, name="frac-stamp", timeframe=TF)
    assert not result.passed
    assert any("non-integer timestamp" in failure for failure in result.failures)


def test_an_off_grid_bar_counts_are_reported_in_the_json() -> None:
    frame = _frame([i * STEP + STEP // 2 for i in range(5)])
    result = check_bars(frame, name="off-grid", timeframe=TF)
    assert not result.passed
    assert result.misaligned == 5
    assert result.as_dict()["misaligned"] == 5
    assert result.as_dict()["misaligned_samples"] == [i * STEP + STEP // 2 for i in range(5)]


def test_a_text_price_fails_the_gate_instead_of_raising() -> None:
    frame = _frame([i * STEP for i in range(10)])
    frame["close"] = frame["close"].astype(object)
    frame.loc[2, "close"] = "oops"
    result = check_bars(frame, name="text-price", timeframe=TF)
    assert result.nonfinite == 1
    assert result.bad_price_samples[0]["open_ts"] == 2 * STEP
    assert not result.passed


def test_a_conflicting_duplicate_is_named_apart_from_a_repeated_row() -> None:
    stamps = [i * STEP for i in range(5)] + [2 * STEP]
    frame = _frame(stamps)
    frame.loc[5, "close"] = 100.5  # same timestamp, different candle, valid range
    result = check_bars(frame, name="conflict", timeframe=TF)

    assert result.duplicates == 1
    assert result.conflicting_duplicates == 1
    assert any("different prices" in failure for failure in result.failures)
    payload = result.as_dict()
    assert payload["conflicting_duplicates"] == 1
    assert payload["duplicate_samples"] == [
        {"open_ts": 2 * STEP, "closes": [100.0, 100.5]}
    ]
    assert not result.passed


def test_a_missing_venue_column_fails_instead_of_raising() -> None:
    stamps = [i * STEP for i in range(5)]
    left = _frame(stamps).drop(columns=["close"])
    result = compare_venues(left, _frame(stamps), name="basis", symbol="BTC")
    assert result.failures == ["missing column: close"]
    assert not result.passed


def test_a_text_close_fails_the_gate_and_is_named() -> None:
    stamps = [i * STEP for i in range(10)]
    right = _frame(stamps)
    right["close"] = right["close"].astype(object)
    right.loc[4, "close"] = "oops"
    result = compare_venues(_frame(stamps), right, name="basis", symbol="BTC")
    assert result.uncomparable_closes == 1
    assert any("not comparable" in failure for failure in result.failures)
    assert result.uncomparable_samples == [
        {"open_ts": 4 * STEP, "close_a": 100.0, "close_b": None}
    ]
    payload = result.as_dict()
    assert payload["uncomparable_closes"] == 1
    assert payload["uncomparable_samples"] == result.uncomparable_samples
    assert not result.passed


def test_a_fractional_timestamp_fails_instead_of_aligning() -> None:
    stamps = [i * STEP for i in range(10)]
    left = _frame(stamps)
    right = _frame(stamps)
    left["open_ts"] = left["open_ts"].astype(object)
    left.loc[3, "open_ts"] = stamps[3] + 0.5
    result = compare_venues(left, right, name="basis", symbol="BTC")
    assert not result.passed
    assert any("non-integer timestamp" in failure for failure in result.failures)


def test_a_text_timestamp_in_a_venue_frame_fails_the_gate() -> None:
    stamps = [i * STEP for i in range(10)]
    right = _frame(stamps)
    right["open_ts"] = right["open_ts"].astype(object)
    right.loc[2, "open_ts"] = "later"
    result = compare_venues(_frame(stamps), right, name="basis", symbol="BTC")
    assert result.failures == ["1 rows with a non-numeric timestamp"]
    assert not result.passed


def test_a_shared_negative_close_is_not_evidence() -> None:
    # A sign flip in both venue files agrees with itself. A close is a price,
    # so a negative one is corrupt even when both sides carry it.
    stamps = [i * STEP for i in range(20)]
    result = compare_venues(
        _frame(stamps, -100.0), _frame(stamps, -100.0), name="basis", symbol="BTC"
    )
    assert result.uncomparable_closes == len(stamps)
    assert any("not comparable" in failure for failure in result.failures)
    assert not result.passed


def test_a_zero_close_samples_both_sides() -> None:
    stamps = [i * STEP for i in range(10)]
    right = _frame(stamps)
    right.loc[3, "close"] = 0.0
    result = compare_venues(_frame(stamps), right, name="basis", symbol="BTC")
    assert result.uncomparable_closes == 1
    assert result.uncomparable_samples == [
        {"open_ts": stamps[3], "close_a": 100.0, "close_b": 0.0}
    ]
    assert not result.passed


def test_a_repeated_row_is_not_called_a_conflict() -> None:
    stamps = [i * STEP for i in range(5)] + [2 * STEP]
    result = check_bars(_frame(stamps), name="repeat", timeframe=TF)

    assert result.duplicates == 1
    assert result.conflicting_duplicates == 0
    assert result.failures == ["1 duplicate timestamps"]
    assert "duplicate_samples" not in result.as_dict()
