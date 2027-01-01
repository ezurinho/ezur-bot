"""Tests for the general train-only parameter search (server/param_search.py)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from server import oos, param_search as search

ROOT = Path(__file__).resolve().parent.parent
SMALL_SPACE = {
    "strategy.channel": {"choices": [10, 20, 30]},
    "strategy.bbw_min": {"choices": [1.0, 3.0]},
    "risk.max_cost_r": {"min": 0.1, "max": 0.2, "step": 0.1},
}


class _Trade:
    def __init__(self, closed: datetime, pnl: float):
        self.symbol = "BTC"
        self.side = "long"
        self.closed_ts = closed
        self.pnl_net = pnl
        self.fees = 1.0
        self.funding = -0.1
        self.r_multiple = 0.2


def _write_baseline(root: Path, pf: float = 1.5, trades: int = 200) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "walk-forward.json").write_text(
        json.dumps({"baseline": {"oos": {"profit_factor": pf, "trades": trades, "net": 5000.0}}}),
        encoding="utf-8",
    )


def _fake_engine(*, good_cost_r: float = 0.2, test_pnl: float = 80.0, calls=None):
    def fake(settings, start, end, folder=None):
        channel = settings.strategy.params.get("channel")
        cost_r = settings.risk.max_cost_r
        if calls is not None:
            calls.append(
                {
                    "start": start.date().isoformat(),
                    "end": end.date().isoformat(),
                    "channel": channel,
                    "bbw_min": settings.strategy.params.get("bbw_min"),
                    "max_cost_r": cost_r,
                }
            )
        is_test = start.date().isoformat() >= "2024-01-01"
        if is_test:
            pnl = test_pnl
        else:
            pnl = 90.0 if abs(float(cost_r) - good_cost_r) < 1e-9 else 60.0
        rows = [
            _Trade(datetime(start.year, start.month, 1, tzinfo=timezone.utc) + timedelta(days=i), pnl if i % 3 else -40.0)
            for i in range(45)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 400.0})

    return fake


def test_spec_values_expands_choices_and_ranges() -> None:
    assert search.spec_values({"choices": [10, 20]}) == [10, 20]
    assert search.spec_values({"min": 0.1, "max": 0.3, "step": 0.1}) == [0.1, 0.2, 0.3]
    assert search.spec_values({"min": 1, "max": 3, "step": 1, "integer": True}) == [1, 2, 3]
    assert search.spec_values({"min": 0.25, "max": 0.55, "step": 0.05}) == [0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55]
    with pytest.raises(ValueError):
        search.spec_values({"choices": []})
    with pytest.raises(ValueError):
        search.spec_values({"min": 1.0, "max": 2.0})
    with pytest.raises(ValueError):
        search.spec_values({"min": 1.0, "max": 2.0, "step": 0})


def test_overrides_from_values_groups_by_section_and_rejects_unknown() -> None:
    overrides = search.overrides_from_values(
        {"strategy.channel": 30, "risk.max_cost_r": 0.1, "portfolio.vol_target": 0.3}
    )
    assert overrides == {
        "strategy": {"channel": 30},
        "risk": {"max_cost_r": 0.1},
        "portfolio": {"vol_target": 0.3},
    }
    with pytest.raises(ValueError):
        search.overrides_from_values({"live.broker": "okx"})
    with pytest.raises(ValueError):
        search.overrides_from_values({"strategy.a.b": 1})


def test_grid_candidates_enumerates_combinations_in_order_and_caps() -> None:
    grid = search.grid_candidates(SMALL_SPACE)
    assert len(grid) == 3 * 2 * 2
    assert grid[0] == {"strategy": {"channel": 10, "bbw_min": 1.0}, "risk": {"max_cost_r": 0.1}}
    assert grid[1]["risk"]["max_cost_r"] == 0.2
    assert grid[2]["strategy"]["bbw_min"] == 3.0
    assert grid[-1] == {"strategy": {"channel": 30, "bbw_min": 3.0}, "risk": {"max_cost_r": 0.2}}
    assert len(search.grid_candidates(SMALL_SPACE, limit=5)) == 5
    assert search.grid_candidates({}) == []


def test_random_candidates_is_deterministic_distinct_and_capped() -> None:
    first = search.random_candidates(SMALL_SPACE, 6, seed=7)
    again = search.random_candidates(SMALL_SPACE, 6, seed=7)
    other = search.random_candidates(SMALL_SPACE, 6, seed=8)
    assert first == again
    assert first != other
    assert len(first) == 6
    keys = [json.dumps(item, sort_keys=True) for item in first]
    assert len(set(keys)) == 6
    assert all(set(item) == {"strategy", "risk"} for item in first)
    assert all(item["strategy"]["channel"] in {10, 20, 30} for item in first)
    assert all(item["risk"]["max_cost_r"] in {0.1, 0.2} for item in first)
    assert len(search.random_candidates(SMALL_SPACE, 100, seed=1)) == 12
    assert search.random_candidates(SMALL_SPACE, 0, seed=1) == []
    assert search.random_candidates({}, 5, seed=1) == []


def test_build_candidates_switches_mode_and_rejects_unknown() -> None:
    assert len(search.build_candidates(SMALL_SPACE, mode="grid", count=4)) == 4
    assert len(search.build_candidates(SMALL_SPACE, mode="random", count=4, seed=3)) == 4
    with pytest.raises(ValueError):
        search.build_candidates(SMALL_SPACE, mode="bayes")
    assert len(search.build_candidates(None, mode="random", count=3, seed=1)) == 3
    assert search.SPACE["strategy.channel"]["choices"] == [20, 30, 40, 50]


def test_run_parameter_search_chooses_on_train_and_judges_once_on_test(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    calls: list[dict] = []
    monkeypatch.setattr(oos, "engine_window", _fake_engine(good_cost_r=0.2, calls=calls))
    result = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=True
    )
    assert result["kind"] == "train_only_search"
    assert result["mode"] == "grid"
    assert result["count"] == 2
    assert result["chosen_on"] == "train"
    assert [call["max_cost_r"] for call in calls] == [0.1, 0.2, 0.2]
    assert [call["channel"] for call in calls] == [10, 10, 10]
    assert [call["start"] for call in calls] == ["2020-01-01", "2020-01-01", "2024-01-01"]
    assert result["chosen_index"] == 1
    assert result["chosen_overrides"]["risk"]["max_cost_r"] == 0.2
    assert result["train"]["profit_factor"] == 4.5
    assert result["test"]["profit_factor"] == 4.0
    assert result["test"]["trades"] == 45
    assert [fold["fold"] for fold in result["folds"]] == ["2024", "2025", "2026"]
    assert result["accepted"] is True
    assert result["verdict"] == "accepted"
    assert result["baseline"]["oos"]["profit_factor"] == 1.5
    assert result["window"] == {
        "train": {"start": "2020-01-01", "end": "2024-01-01"},
        "test": {"start": "2024-01-01", "end": "2026-12-01"},
    }
    saved = json.loads((tmp_path / "config" / "param-search.json").read_text(encoding="utf-8"))
    assert saved["version"] == result["version"]
    check = search.check_search(saved)
    assert check["ok"] is True, check["detail"]
    assert "chosen grid[1]" in check["detail"]
    assert "-> accepted" in check["detail"]
    assert search.load_search(tmp_path)["chosen_index"] == 1


def test_run_parameter_search_rejects_when_test_fails_the_rule(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    monkeypatch.setattr(oos, "engine_window", _fake_engine(test_pnl=1.0))
    result = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=False
    )
    assert result["accepted"] is False
    assert result["verdict"] == "rejected"
    assert "below" in result["reason"] or "not positive" in result["reason"]
    assert search.check_search(result)["ok"] is True
    _write_baseline(tmp_path / "second", pf=99.0)
    monkeypatch.setattr(oos, "engine_window", _fake_engine(test_pnl=80.0))
    beaten = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=1, root=tmp_path / "second", folder=tmp_path, write=False
    )
    assert beaten["accepted"] is False
    assert "not above the baseline 99.0" in beaten["reason"]


def test_run_parameter_search_needs_the_saved_baseline(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _fake_engine())
    with pytest.raises(ValueError, match="walk-forward baseline"):
        search.run_parameter_search(space=SMALL_SPACE, mode="grid", count=1, root=tmp_path, folder=tmp_path)


def test_check_search_catches_look_ahead_and_inconsistent_verdict(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    monkeypatch.setattr(oos, "engine_window", _fake_engine())
    result = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=False
    )
    assert search.check_search(None)["ok"] is False
    look_ahead = json.loads(json.dumps(result))
    look_ahead["window"]["train"]["end"] = "2024-06-01"
    assert "look-ahead" in search.check_search(look_ahead)["detail"]
    lying = json.loads(json.dumps(result))
    lying["accepted"] = False
    assert "but the rule says True" in search.check_search(lying)["detail"]
    verdict = json.loads(json.dumps(result))
    verdict["verdict"] = "rejected"
    assert "verdict rejected differs" in search.check_search(verdict)["detail"]
    chosen_on = json.loads(json.dumps(result))
    chosen_on["chosen_on"] = "test"
    assert "not chosen on train" in search.check_search(chosen_on)["detail"]
    overrides = json.loads(json.dumps(result))
    overrides["chosen_overrides"] = {"strategy": {"channel": 999}}
    assert "chosen_overrides differs" in search.check_search(overrides)["detail"]
    train = json.loads(json.dumps(result))
    train["train"]["profit_factor"] = 9.9
    assert "train metrics differ" in search.check_search(train)["detail"]
    index = json.loads(json.dumps(result))
    index["chosen_index"] = 5
    assert "chosen_index out of range" in search.check_search(index)["detail"]
    once = json.loads(json.dumps(result))
    once["rule"]["judge_once"] = False
    assert "not judge-once" in search.check_search(once)["detail"]
    no_candidates = json.loads(json.dumps(result))
    no_candidates["candidates"] = []
    assert "no candidates" in search.check_search(no_candidates)["detail"]


def test_run_parameter_search_budget_stops_between_windows_and_cache_resumes(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    calls: list[dict] = []
    monkeypatch.setattr(oos, "engine_window", _fake_engine(calls=calls))
    first = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=False, budget_s=0
    )
    assert first["incomplete"] is True
    assert first["windows_done"] == 1
    assert len(calls) == 1
    second = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=False, budget_s=0
    )
    assert second["incomplete"] is True
    assert second["windows_done"] == 2
    assert len(calls) == 2
    done = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=True, budget_s=1000
    )
    assert done.get("incomplete") is None
    assert len(calls) == 3
    assert done["chosen_index"] == 1
    again = search.run_parameter_search(
        space=SMALL_SPACE, mode="grid", count=2, root=tmp_path, folder=tmp_path, write=False, budget_s=1000
    )
    assert again.get("incomplete") is None
    assert len(calls) == 3
    assert again["verdict"] == "accepted"


def test_search_cli_prints_table_and_writes_file(tmp_path: Path, monkeypatch, capsys) -> None:
    _write_baseline(tmp_path, pf=1.5)
    monkeypatch.setattr(oos, "engine_window", _fake_engine())
    assert search.main(["run", "--mode", "grid", "--count", "2", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "parameter search" in out
    assert "grid[0] train PF" in out
    assert "chosen grid[0] on train" in out
    assert "verdict: accepted" in out
    assert (tmp_path / "config" / "param-search.json").is_file()
    assert search.main(["show", "--root", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "folds:" in shown
    assert search.main(["show", "--json", "--root", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "accepted"
    assert search.main(["show", "--root", str(tmp_path / "missing")]) == 1
    assert "no saved result" in capsys.readouterr().out
    assert search.main(["run", "--mode", "grid", "--count", "1", "--dry-run", "--root", str(tmp_path / "other")]) == 1
    assert "walk-forward baseline" in capsys.readouterr().out
    _write_baseline(tmp_path / "other", pf=1.5)
    assert search.main(["run", "--mode", "grid", "--count", "1", "--dry-run", "--json", "--root", str(tmp_path / "other")]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["verdict"] == "accepted"
    assert not (tmp_path / "other" / "config" / "param-search.json").exists()


def test_the_committed_search_result_is_valid() -> None:
    result = search.load_search(ROOT)
    if result is None:
        pytest.skip("config/param-search.json not generated yet")
    check = search.check_search(result)
    assert check["ok"] is True, check["detail"]
    assert result["kind"] == "train_only_search"
    assert result["chosen_on"] == "train"
    assert result["count"] == len(result["candidates"])
    assert result["window"]["train"]["end"] <= result["window"]["test"]["start"]
    assert result["baseline"]["oos"]["profit_factor"] > 0


def test_run_parameter_search_uses_the_fold_baseline_for_a_fold_window(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "config").mkdir(parents=True, exist_ok=True)
    (tmp_path / "config" / "walk-forward.json").write_text(
        json.dumps(
            {
                "window": {
                    "train": {"start": "2020-01-01", "end": "2024-01-01"},
                    "test": {"start": "2024-01-01", "end": "2026-12-01"},
                },
                "baseline": {
                    "oos": {"profit_factor": 2.45, "trades": 370, "net": 71515.65},
                    "folds": [
                        {
                            "fold": "2024",
                            "from": "2024-01-01",
                            "to": "2025-01-01",
                            "trades": 110,
                            "profit_factor": 4.258,
                            "net": 26141.31,
                        }
                    ],
                },
            }
        ),
        encoding="utf-8",
    )
    calls: list[dict] = []
    monkeypatch.setattr(oos, "engine_window", _fake_engine(calls=calls))
    result = search.run_parameter_search(
        space=SMALL_SPACE,
        mode="grid",
        count=1,
        root=tmp_path,
        folder=tmp_path,
        write=False,
        train_start=datetime(2022, 1, 1, tzinfo=timezone.utc),
        train_end=datetime(2024, 1, 1, tzinfo=timezone.utc),
        test_start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        test_end=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    assert result["baseline"]["oos"]["profit_factor"] == 4.258
    assert result["window"]["train"] == {"start": "2022-01-01", "end": "2024-01-01"}
    assert result["window"]["test"] == {"start": "2024-01-01", "end": "2025-01-01"}
    assert result["rule"]["train"] == {"start": "2022-01-01", "end": "2024-01-01"}
    assert result["rule"]["test"] == {"start": "2024-01-01", "end": "2025-01-01"}
    assert calls[0]["start"] == "2022-01-01" and calls[-1]["start"] == "2024-01-01"
    assert result["test"]["profit_factor"] == 4.0
    assert result["accepted"] is False
    assert "not above the baseline 4.258" in result["reason"]
    assert search.check_search(result)["ok"] is True
    with pytest.raises(ValueError, match="walk-forward baseline"):
        search.run_parameter_search(
            space=SMALL_SPACE,
            mode="grid",
            count=1,
            root=tmp_path,
            folder=tmp_path,
            test_start=datetime(2025, 6, 1, tzinfo=timezone.utc),
            test_end=datetime(2026, 6, 1, tzinfo=timezone.utc),
        )


def test_flat_values_and_neighbor_values_walk_the_space() -> None:
    overrides = search.overrides_from_values({"strategy.channel": 20, "risk.max_cost_r": 0.1})
    assert search.flat_values(overrides) == {"strategy.channel": 20, "risk.max_cost_r": 0.1}
    assert search.flat_values({}) == {}
    assert search.neighbor_values({"choices": [10, 20, 30]}, 20) == [10, 30]
    assert search.neighbor_values({"choices": [10, 20, 30]}, 10) == [20]
    assert search.neighbor_values({"choices": [10, 20, 30]}, 30) == [20]
    assert search.neighbor_values({"choices": [10, 20, 30]}, 99) == []
    assert search.neighbor_values({"min": 0.1, "max": 0.2, "step": 0.1}, 0.1) == [0.2]


def test_refine_candidates_are_one_parameter_neighbors_with_a_limit() -> None:
    base = {"strategy": {"channel": 20, "bbw_min": 3.0}, "risk": {"max_cost_r": 0.1}}
    moves = search.refine_candidates(SMALL_SPACE, base)
    assert moves == [
        {"strategy": {"channel": 10, "bbw_min": 3.0}, "risk": {"max_cost_r": 0.1}},
        {"strategy": {"channel": 30, "bbw_min": 3.0}, "risk": {"max_cost_r": 0.1}},
        {"strategy": {"channel": 20, "bbw_min": 1.0}, "risk": {"max_cost_r": 0.1}},
        {"strategy": {"channel": 20, "bbw_min": 3.0}, "risk": {"max_cost_r": 0.2}},
    ]
    assert len(search.refine_candidates(SMALL_SPACE, base, limit=2)) == 2
    assert search.refine_candidates(SMALL_SPACE, base, limit=0) == []
    assert search.refine_candidates({}, base) == []


def test_run_parameter_search_serial_refines_around_the_coarse_best(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    calls: list[dict] = []
    space = {"strategy.channel": {"choices": [10, 20, 30]}}

    def fake(settings, start, end, folder=None):
        channel = settings.strategy.params.get("channel")
        calls.append((start.date().isoformat(), end.date().isoformat(), channel))
        is_test = start.date().isoformat() >= "2024-01-01"
        pnl = 80.0 if is_test else (90.0 if channel == 30 else 60.0)
        rows = [
            _Trade(datetime(start.year, start.month, 1, tzinfo=timezone.utc) + timedelta(days=i), pnl if i % 3 else -40.0)
            for i in range(45)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 400.0})

    monkeypatch.setattr(oos, "engine_window", fake)
    result = search.run_parameter_search(
        space=space, mode="serial", count=1, seed=7, refine=2, root=tmp_path, folder=tmp_path, write=True
    )
    assert result["mode"] == "serial"
    assert result["coarse_count"] == 1
    assert result["refine_count"] == 2
    assert result["refine_of"] == 0
    assert result["count"] == 3
    assert [call[2] for call in calls] == [20, 10, 30, 30]
    assert [call[0] for call in calls] == ["2020-01-01", "2020-01-01", "2020-01-01", "2024-01-01"]
    assert [item["stage"] for item in result["candidates"]] == ["coarse", "refine", "refine"]
    assert result["chosen_index"] == 2
    assert result["chosen_overrides"] == {"strategy": {"channel": 30}}
    assert result["train"]["profit_factor"] == 4.5
    assert result["test"]["profit_factor"] == 4.0
    assert result["accepted"] is True
    check = search.check_search(result)
    assert check["ok"] is True, check["detail"]
    assert "3 candidates searched on train" in check["detail"]


def test_check_search_catches_a_serial_refine_that_is_not_a_neighbor(tmp_path: Path, monkeypatch) -> None:
    _write_baseline(tmp_path, pf=1.5)
    space = {"strategy.channel": {"choices": [10, 20, 30]}, "strategy.bbw_min": {"choices": [1.0, 3.0]}}
    monkeypatch.setattr(oos, "engine_window", _fake_engine())
    result = search.run_parameter_search(
        space=space, mode="serial", count=1, seed=7, refine=2, root=tmp_path, folder=tmp_path, write=False
    )
    assert search.check_search(result)["ok"] is True
    two_changes = json.loads(json.dumps(result))
    two_changes["candidates"][1]["overrides"] = {
        "strategy": {"channel": 30, "bbw_min": 3.0}
    }
    assert "not a one-parameter neighbor" in search.check_search(two_changes)["detail"]
    base_bbw = result["candidates"][0]["overrides"]["strategy"]["bbw_min"]
    outside = json.loads(json.dumps(result))
    outside["candidates"][1]["overrides"] = {"strategy": {"channel": 99, "bbw_min": base_bbw}}
    assert "outside the space" in search.check_search(outside)["detail"]
    wrong_refine = json.loads(json.dumps(result))
    wrong_refine["coarse_count"] = 2
    wrong_refine["refine_count"] = 1
    wrong_refine["refine_of"] = 1
    assert search.check_search(wrong_refine)["ok"] is False
    counts = json.loads(json.dumps(result))
    counts["coarse_count"] = 5
    assert "counts do not match" in search.check_search(counts)["detail"]
    missing = json.loads(json.dumps(result))
    missing["coarse_count"] = None
    assert "misses the coarse/refine counts" in search.check_search(missing)["detail"]


def test_search_cli_serial_mode_prints_and_writes(tmp_path: Path, monkeypatch, capsys) -> None:
    _write_baseline(tmp_path, pf=1.5)
    monkeypatch.setattr(oos, "engine_window", _fake_engine())
    assert search.main(
        ["run", "--mode", "serial", "--count", "1", "--refine", "1", "--seed", "7", "--root", str(tmp_path)]
    ) == 0
    out = capsys.readouterr().out
    assert "parameter search" in out
    assert "serial" in out
    data = json.loads((tmp_path / "config" / "param-search.json").read_text(encoding="utf-8"))
    assert data["mode"] == "serial"
    assert data["coarse_count"] == 1
    assert data["refine_count"] == 1
    assert search.check_search(data)["ok"] is True
