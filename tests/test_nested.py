"""Tests for the nested walk-forward (server/nested.py)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

from server import nested, oos

ROOT = Path(__file__).resolve().parent.parent


class _Trade:
    def __init__(self, closed: datetime, pnl: float, symbol: str = "BTC"):
        self.symbol = symbol
        self.side = "long"
        self.closed_ts = closed
        self.pnl_net = pnl
        self.fees = 1.0
        self.funding = -0.1
        self.r_multiple = 0.5


def _nested_fake(chosen_pnl: float = 80.0, baseline_pnl: float = 60.0, other_pnl: float = 20.0, trades: int = 45, calls=None):
    def fake(settings, start, end, folder=None):
        params = settings.strategy.params or {}
        shipped = params.get("bbw_mode") == "above"
        channel = int(params.get("channel", 30))
        if calls is not None:
            calls.append(
                (
                    start.date().isoformat(),
                    end.date().isoformat(),
                    channel,
                    shipped,
                    settings.risk.max_cost_r,
                )
            )
        if not shipped:
            pnl = baseline_pnl
        elif channel == 20:
            pnl = chosen_pnl
        else:
            pnl = other_pnl
        rows = [
            _Trade(
                datetime(start.year, start.month, 1, tzinfo=timezone.utc) + timedelta(days=i),
                pnl if i % 3 else -40.0,
            )
            for i in range(trades)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 300.0})

    return fake


def test_nested_folds_are_rolling_two_year_train_and_one_year_test() -> None:
    labels = [fold[0] for fold in nested.NESTED_FOLDS]
    assert labels == ["2024", "2025", "2026"]
    for label, train_start, train_end, test_start, test_end in nested.NESTED_FOLDS:
        assert train_end <= test_start, f"fold {label} has look-ahead"
        assert test_end <= oos.HOLDOUT_END, f"fold {label} touches the sealed holdout"
        assert train_start.year + 2 == train_end.year
        assert train_end == test_start
    assert nested.NESTED_FOLDS[0][1] == datetime(2022, 1, 1, tzinfo=timezone.utc)
    assert nested.NESTED_FOLDS[2][4] == datetime(2026, 12, 1, tzinfo=timezone.utc)


def test_nested_grid_is_pre_registered_and_spans_the_base_params() -> None:
    ids = [item["id"] for item in nested.NESTED_GRID]
    assert ids == ["shipped_base", "fast_channel", "slow_wide", "loose_trend"]
    assert nested.NESTED_GRID[0]["overrides"] == {}
    keys = set()
    for item in nested.NESTED_GRID[1:]:
        keys.update(item["overrides"]["strategy"])
    assert {"channel", "filter", "filter_slope_bars", "bbw_min", "atr_pct_min", "ma_sep_min", "ma_sep_fast"} <= keys
    assert nested.NESTED_RULE["accept_min_trades"] == 40
    assert nested.NESTED_RULE["accept_min_pf"] == 1.335
    assert any("no profile change" in note for note in nested.NESTED_NOTES)
    assert any("sealed holdout" in note for note in nested.NESTED_NOTES)


def test_run_nested_chooses_on_train_and_judges_on_the_next_period(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple] = []
    monkeypatch.setattr(oos, "engine_window", _nested_fake(calls=calls))
    result = nested.run_nested(root=tmp_path, folder=tmp_path, write=True)
    assert len(calls) == 18
    assert [fold["fold"] for fold in result["folds"]] == ["2024", "2025", "2026"]
    assert all(fold["chosen_index"] == 1 for fold in result["folds"])
    assert all(fold["chosen_id"] == "fast_channel" for fold in result["folds"])
    assert all(fold["chosen_on"] == "train" for fold in result["folds"])
    assert all(len(fold["grid_train"]) == 4 for fold in result["folds"])
    assert all(fold["accepted"] is True for fold in result["folds"])
    first = result["folds"][0]
    assert first["train_window"] == {"start": "2022-01-01", "end": "2024-01-01"}
    assert first["test_window"] == {"start": "2024-01-01", "end": "2025-01-01"}
    assert first["train"]["profit_factor"] == 4.0
    assert first["test"]["profit_factor"] == 4.0
    assert first["baseline_test"]["profit_factor"] == 3.0
    assert result["nested"]["folds_passed"] == 3
    assert result["nested"]["folds_total"] == 3
    assert result["nested"]["oos"]["trades"] == 135
    assert result["nested"]["oos"]["profit_factor"] == 4.0
    assert result["baseline"]["oos"]["profit_factor"] == 3.0
    assert result["accepted"] is True
    assert result["verdict"] == "accepted"
    assert result["profile_change"] is False
    assert result["kind"] == "nested_walk_forward"
    assert result["grid"] == nested._public_grid()
    # Every train window ends where its test starts, and the first train call is 2022-01-01..2024-01-01.
    train_calls = [call for call in calls if call[0] < call[1]]
    assert ("2022-01-01", "2024-01-01") in [(call[0], call[1]) for call in train_calls]
    saved = json.loads((tmp_path / "config" / "walk-forward-nested.json").read_text(encoding="utf-8"))
    assert saved["version"] == result["version"]
    check = nested.check_nested(saved)
    assert check["ok"] is True, check["detail"]
    assert "nested walk-forward on 3 folds" in check["detail"]
    assert "PF 4.0 over 135 trades" in check["detail"]
    assert "3/3 folds passed" in check["detail"]
    assert "-> accepted" in check["detail"]
    assert nested.load_nested(tmp_path)["verdict"] == "accepted"


def test_run_nested_reports_rejected_when_the_edge_does_not_survive(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _nested_fake(chosen_pnl=60.0, baseline_pnl=80.0))
    result = nested.run_nested(root=tmp_path, folder=tmp_path, write=False)
    assert result["accepted"] is False
    assert result["verdict"] == "rejected"
    assert result["profile_change"] is False
    assert result["nested"]["folds_passed"] == 0
    assert "not above the baseline" in result["reason"]
    assert nested.check_nested(result)["ok"] is True
    assert nested.load_nested(tmp_path) is None
    low = _nested_fake(chosen_pnl=80.0, baseline_pnl=60.0, trades=10)
    monkeypatch.setattr(oos, "engine_window", low)
    weak = nested.run_nested(root=tmp_path / "second", folder=tmp_path, write=False)
    assert weak["verdict"] == "rejected"
    assert "below 40" in weak["reason"]


def test_check_nested_catches_lies_leakage_and_a_profile_change(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _nested_fake())
    result = nested.run_nested(root=tmp_path, folder=tmp_path, write=False)
    assert nested.check_nested(None)["ok"] is False
    lying = json.loads(json.dumps(result))
    lying["verdict"] = "rejected"
    assert "verdict rejected differs from accepted" in nested.check_nested(lying)["detail"]
    lied = json.loads(json.dumps(result))
    lied["accepted"] = False
    assert "but the rule says True" in nested.check_nested(lied)["detail"]
    leaked = json.loads(json.dumps(result))
    leaked["folds"][0]["train_window"]["end"] = "2024-06-01"
    detail = nested.check_nested(leaked)["detail"]
    assert "look-ahead" in detail or "windows differ" in detail
    chosen = json.loads(json.dumps(result))
    chosen["folds"][0]["chosen_index"] = 0
    chosen["folds"][0]["chosen_overrides"] = {}
    assert "chosen_index is not the best train candidate" in nested.check_nested(chosen)["detail"]
    grid = json.loads(json.dumps(result))
    grid["grid"] = grid["grid"][:2]
    assert "nested grid differs" in nested.check_nested(grid)["detail"]
    profile = json.loads(json.dumps(result))
    profile["profile_change"] = True
    assert "must not change the profile" in nested.check_nested(profile)["detail"]
    sealed = json.loads(json.dumps(result))
    sealed["folds"][2]["test_window"]["end"] = "2027-01-01"
    assert "after 2026-12-01" in nested.check_nested(sealed)["detail"]
    folds = json.loads(json.dumps(result))
    folds["folds"] = folds["folds"][:2]
    assert "nested folds are incomplete" in nested.check_nested(folds)["detail"]
    fold_lie = json.loads(json.dumps(result))
    fold_lie["folds"][0]["accepted"] = False
    assert "fold 2024 accepted=False but the rule says True" in nested.check_nested(fold_lie)["detail"]
    kind = json.loads(json.dumps(result))
    kind["kind"] = "walk_forward"
    assert "not a nested walk-forward" in nested.check_nested(kind)["detail"]
    rule = json.loads(json.dumps(result))
    rule["rule"]["accept_min_pf"] = 2.0
    assert "rule targets differ" in nested.check_nested(rule)["detail"]


def test_run_nested_budget_stops_between_windows_and_the_cache_resumes(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple] = []
    monkeypatch.setattr(oos, "engine_window", _nested_fake(calls=calls))
    for expected in range(1, 18):
        partial = nested.run_nested(root=tmp_path, folder=tmp_path, write=False, budget_s=0)
        assert partial["incomplete"] is True
        assert partial["windows_done"] == expected
        assert len(calls) == expected
    done = nested.run_nested(root=tmp_path, folder=tmp_path, write=True, budget_s=1000)
    assert done.get("incomplete") is None
    assert len(calls) == 18
    again = nested.run_nested(root=tmp_path, folder=tmp_path, write=False, budget_s=1000)
    assert again.get("incomplete") is None
    assert len(calls) == 18
    assert again["verdict"] == "accepted"


def test_nested_cli_prints_the_table_and_writes_the_file(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(oos, "engine_window", _nested_fake())
    assert nested.main(["run", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "nested walk-forward" in out
    assert "fold 2024" in out
    assert "chose grid[1] fast_channel on train" in out
    assert "nested OOS" in out
    assert "baseline OOS" in out
    assert "folds passed: 3/3" in out
    assert "verdict: accepted" in out
    assert (tmp_path / "config" / "walk-forward-nested.json").is_file()
    assert nested.main(["show", "--root", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "fold 2025" in shown
    assert nested.main(["show", "--json", "--root", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "accepted"
    assert nested.main(["show", "--root", str(tmp_path / "missing")]) == 1
    assert "no saved result" in capsys.readouterr().out
    assert nested.main(["run", "--dry-run", "--json", "--root", str(tmp_path / "other")]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["verdict"] == "accepted"
    assert not (tmp_path / "other" / "config" / "walk-forward-nested.json").exists()


def test_the_committed_nested_result_is_valid() -> None:
    result = nested.load_nested(ROOT)
    assert result is not None, "config/walk-forward-nested.json is missing; run python -m server.nested run"
    check = nested.check_nested(result)
    assert check["ok"] is True, check["detail"]
    assert result["kind"] == "nested_walk_forward"
    assert result["profile_change"] is False
    assert [fold["fold"] for fold in result["folds"]] == ["2024", "2025", "2026"]
    assert result["nested"]["folds_total"] == 3
    assert result["verdict"] in {"accepted", "rejected"}
    assert result["baseline"]["oos"]["trades"] >= 40
    assert result["nested"]["oos"]["trades"] >= 40
    assert result["grid"] == nested._public_grid()
