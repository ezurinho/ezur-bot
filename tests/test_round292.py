"""Round 0.2.92: the path to passing the paper test, and English in the internals."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pytest

from server import datasets, holdout, selection
from server.holdout import HoldoutSealed
from server.paper_goal import paper_goal

START = datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc)


def _rows(values: list[float]) -> list[dict]:
    return [
        {
            "closed_ts": (START + timedelta(hours=index + 1)).isoformat(),
            "pnl_net": value * 10.0,
            "r_multiple": value,
            "mode": "paper",
        }
        for index, value in enumerate(values)
    ]


def test_paper_goal_block_carries_the_fields_for_the_path_line() -> None:
    values = [6.0, -3.0, -3.0, 9.0, -3.5, -3.0, 12.0, -3.5, -3.0, 18.0, -3.0, -3.0]
    goal = paper_goal(_rows(values), now=START + timedelta(hours=13))
    assert goal["trades"] == 12
    assert goal["wins"] == 4
    assert goal["losses"] == 8
    assert goal["gross_profit"] == 450.0
    assert goal["gross_loss"] == 250.0
    assert goal["avg_win"] == 112.5
    assert goal["avg_loss"] == 31.25
    assert goal["win_rate"] == 0.3333
    assert goal["has_wins"] is True
    assert goal["has_losses"] is True
    assert goal["target_trades"] == 40
    assert goal["target_pf"] == 1.335
    assert goal["trades_to_go"] == 28
    assert goal["reached"] is False
    assert goal["status"] == "on_track"


def test_bad_rule_error_is_english() -> None:
    with pytest.raises(ValueError) as error:
        datasets._bucket(START, "7D")
    message = str(error.value)
    assert "rule not supported" in message
    assert "regla" not in message
    assert "usa" not in message


def _matrix(days: int = 10, configs: int = 2) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    index = pd.date_range("2024-01-01", periods=days, freq="D")
    return pd.DataFrame(
        rng.normal(0.0, 0.01, size=(days, configs)),
        index=index,
        columns=[f"cfg{i}" for i in range(configs)],
    )


def test_short_series_reasons_are_english() -> None:
    pbo = selection.cscv_pbo(_matrix(), blocks=10)
    assert pbo["pbo"] is None
    assert pbo["reason"] == "universe or series too short"

    paths = selection.cpcv(_matrix(), blocks=10)
    assert paths["paths"] == 0
    assert paths["reason"] == "universe or series too short"


def test_holdout_ledger_errors_are_english(monkeypatch, tmp_path) -> None:
    ledger = tmp_path / "events.jsonl"
    monkeypatch.setattr(holdout, "EVENTS_FILE", ledger)

    ledger.write_text(
        json.dumps({"kind": "seal", "prev_hash": "wrong", "chain_hash": "x"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(HoldoutSealed) as broken_prev:
        holdout._read_events()
    assert broken_prev.value.code == "HO-011"
    assert "prev_hash does not match" in str(broken_prev.value)
    assert "no coincide" not in str(broken_prev.value)

    body = {"kind": "seal"}
    ledger.write_text(
        json.dumps({**body, "prev_hash": "", "chain_hash": "bad"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(HoldoutSealed) as broken_chain:
        holdout._read_events()
    assert broken_chain.value.code == "HO-011"
    assert "chain_hash does not match" in str(broken_chain.value)
    assert "no corresponde" not in str(broken_chain.value)
