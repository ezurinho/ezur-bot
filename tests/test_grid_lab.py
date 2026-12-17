"""Walk-forward grid lab helpers: axes, trial count, keys and the deflated leader."""

from __future__ import annotations

import math

from server import grid_lab


def _report(combinations, ranking=None, grid=None):
    return {
        "combinations": combinations,
        "ranking": ranking if ranking is not None else [item["params"] for item in combinations],
        "request": {"grid": grid or {}},
    }


def _combination(params, windows_r, trades_per_window=4):
    runs = [
        {
            "window": index + 1,
            "params": params,
            "trades": trades_per_window,
            "expectancy_r": value,
            "profit_factor": 1.0,
            "pnl_net": value * 100,
            "max_drawdown": 10.0,
            "verdict": "INCONCLUSO",
            "first_day": "2026-12-01",
            "last_day": "2026-12-02",
        }
        for index, value in enumerate(windows_r)
    ]
    return {
        "params": params,
        "windows": len(windows_r),
        "trades": trades_per_window * len(windows_r),
        "mean_expectancy_r": round(sum(windows_r) / len(windows_r), 4),
        "worst_window_pnl": round(min(windows_r) * 100, 2),
        "consistency": 0.0,
        "runs": runs,
    }


def test_grid_axes_sorts_numbers_and_groups_duplicates():
    axes = grid_lab.grid_axes({"slow": [21, 21, 9], "fast": [5, 10]})
    assert axes == [
        {"key": "fast", "values": [5, 10], "count": 2},
        {"key": "slow", "values": [9, 21], "count": 2},
    ]
    assert grid_lab.grid_axes({}) == []


def test_grid_overview_names_axes_and_the_trial_count():
    combos = [
        _combination({"fast": 5}, [0.4, 0.2]),
        _combination({"fast": 9}, [0.1, -0.1]),
    ]
    overview = grid_lab.grid_overview(_report(combos, grid={"fast": [5, 9]}))
    assert overview["trials"] == 2
    assert overview["summary"] == "2 sets over fast ×2"
    single = grid_lab.grid_overview(_report([_combination({"fast": 5}, [0.4])]))
    assert single == {"axes": [], "trials": 1, "summary": "single default set"}


def test_deflated_leader_uses_the_ranking_leader_and_never_improves_the_mean():
    leader = _combination({"fast": 5}, [0.9, 0.7, 0.5])
    other = _combination({"fast": 9}, [-0.2, 0.1, 0.0])
    report = _report([other, leader], ranking=[{"fast": 5}, {"fast": 9}], grid={"fast": [5, 9]})
    result = grid_lab.deflated_leader(report)
    assert result is not None
    assert result["trials"] == 2
    assert result["windows"] == 3
    assert result["mean_r"] == 0.7
    assert result["spread_known"] is True
    assert result["penalty_r"] > 0
    assert math.isclose(result["deflated_r"], round(0.7 - result["penalty_r"], 4), abs_tol=1e-4)
    assert result["deflated_r"] < result["mean_r"]


def test_deflated_leader_one_set_has_no_selection_drift():
    single = _combination({"fast": 5}, [0.8, 0.8])
    result = grid_lab.deflated_leader(_report([single]))
    assert result["spread_r"] == 0
    assert result["penalty_r"] == 0
    assert result["deflated_r"] == result["mean_r"] == 0.8


def test_deflated_leader_needs_two_windows_to_know_the_spread():
    one_window = _combination({"fast": 5}, [0.5])
    result = grid_lab.deflated_leader(_report([one_window, _combination({"fast": 9}, [0.1])]))
    assert result["spread_known"] is False
    assert result["penalty_r"] == 0
    assert result["deflated_r"] == result["mean_r"]


def test_deflated_leader_grows_with_more_trials_and_returns_none_without_sets():
    windows = [1.0, 1.0, 1.0, 1.0, -3.0]
    small = _report([_combination({"fast": 5}, windows), _combination({"fast": 9}, [0.0] * 5)])
    wide = _report(
        [_combination({"fast": value}, windows) for value in range(12)]
        + [_combination({"fast": 100}, [0.0] * 5)]
    )
    assert grid_lab.deflated_leader(small)["penalty_r"] < grid_lab.deflated_leader(wide)["penalty_r"]
    assert grid_lab.deflated_leader({"combinations": [], "ranking": []}) is None


def test_expected_max_normal_is_monotone_and_bounded():
    values = [grid_lab._expected_max_normal(count) for count in (0, 1, 2, 3, 6, 12, 50)]
    assert values[0] == 0 and values[1] == 0
    assert all(start < end for start, end in zip(values[1:-1], values[2:], strict=False))
    assert values[-1] < 4.0


def test_grid_keys_reads_the_strategy_schema_and_rejects_unknowns():
    keys = {item["key"]: item for item in grid_lab.grid_keys("reference")}
    assert {"fast", "slow", "rr"} <= set(keys)
    assert keys["fast"]["type"] == "integer"
    assert keys["fast"]["minimum"] == 2 and keys["fast"]["maximum"] == 200
    assert keys["rr"]["exclusive_minimum"] == 0
    assert grid_lab.grid_keys("null") == []
    try:
        grid_lab.grid_keys("ghost")
    except ValueError as error:
        assert "ghost" in str(error)
    else:  # pragma: no cover - the raise above is the expectation
        raise AssertionError("unknown strategy must raise ValueError")
