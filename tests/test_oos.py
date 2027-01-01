"""Tests for the honest out-of-sample walk-forward validation (server/oos.py)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from server import oos

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / "config" / "walk-forward-baseline.json"
SHIPPED = ROOT / "profiles" / "okx" / "config.json"


class _Trade:
    def __init__(
        self,
        closed: datetime,
        pnl: float,
        fees: float = 1.0,
        funding: float = 0.1,
        r: float = 0.5,
        symbol: str = "BTC",
    ):
        self.symbol = symbol
        self.side = "long"
        self.closed_ts = closed
        self.pnl_net = pnl
        self.fees = fees
        self.funding = funding
        self.r_multiple = r


def _rows(*triples: tuple[str, float]) -> list[dict]:
    return [
        {
            "symbol": "BTC",
            "side": "long",
            "closed_ts": stamp,
            "pnl_net": pnl,
            "fees": 2.0,
            "funding": -0.5,
            "r_multiple": 0.25,
        }
        for stamp, pnl in triples
    ]


def _fake_engine_factory(calls: list[tuple[str, str, float | None]] | None = None):
    def fake(settings, start, end, folder=None):
        if calls is not None:
            calls.append(
                (
                    start.date().isoformat(),
                    end.date().isoformat(),
                    settings.risk.max_cost_r,
                )
            )
        rows = [
            _Trade(
                datetime(start.year + (i // 12), (i % 12) + 1, 1, tzinfo=timezone.utc),
                80.0 if i % 3 else -40.0,
            )
            for i in range(60)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 500.0})

    return fake


def test_metrics_from_rows_reads_pf_win_rate_net_fees_and_drawdown() -> None:
    rows = _rows(("2024-01-01T00:00:00+00:00", 100.0), ("2024-02-01T00:00:00+00:00", -50.0), ("2024-03-01T00:00:00+00:00", 0.0))
    block = oos.metrics_from_rows(rows, max_drawdown=125.0)
    assert block["trades"] == 3
    assert block["wins"] == 1
    assert block["losses"] == 1
    assert block["win_rate"] == pytest.approx(1 / 3, abs=1e-4)
    assert block["profit_factor"] == 2.0
    assert block["net"] == 50.0
    assert block["fees"] == 6.0
    assert block["funding"] == -1.5
    assert block["max_drawdown"] == 125.0
    assert block["max_drawdown_pct"] == 0.5
    assert block["closed_max_drawdown"] == 50.0
    assert block["return_pct"] == 0.2
    empty = oos.metrics_from_rows([])
    assert empty["trades"] == 0
    assert empty["profit_factor"] is None
    assert empty["win_rate"] is None
    assert empty["max_drawdown"] == 0.0


def test_fold_metrics_splits_the_out_of_sample_rows_by_test_year() -> None:
    rows = _rows(
        ("2024-06-01T00:00:00+00:00", 100.0),
        ("2024-07-01T00:00:00+00:00", -40.0),
        ("2025-03-01T00:00:00+00:00", -10.0),
        ("2026-02-01T00:00:00+00:00", 60.0),
        ("2026-12-05T00:00:00+00:00", 999.0),
    )
    folds = oos.fold_metrics(rows)
    assert [fold["fold"] for fold in folds] == ["2024", "2025", "2026"]
    assert [fold["trades"] for fold in folds] == [2, 1, 1]
    assert folds[0]["profit_factor"] == 2.5
    assert folds[0]["positive"] is True
    assert folds[1]["positive"] is False
    assert folds[2]["net"] == 60.0


def test_build_settings_merges_the_overrides_into_the_baseline_profile() -> None:
    base = oos.load_profile(PROFILE)
    settings = oos.build_settings(
        base,
        {
            "strategy": {"bbw_mode": "above", "bbw_min": 3.0, "ma_sep_min": 0.5, "atr_pct_max": 2.0},
            "risk": {"max_cost_r": 0.04, "max_hold_bars": 42},
            "portfolio": {"vol_target": 0.30},
        },
    )
    assert settings.strategy.params["bbw_mode"] == "above"
    assert settings.strategy.params["bbw_min"] == 3.0
    assert settings.strategy.params["ma_sep_min"] == 0.5
    assert settings.strategy.params["atr_pct_max"] == 2.0
    assert settings.strategy.params["channel"] == base["strategy"]["params"]["channel"]
    assert settings.risk.max_cost_r == 0.04
    assert settings.risk.max_hold_bars == 42
    assert settings.risk.risk_per_trade_pct == base["risk"]["risk_per_trade_pct"]
    assert settings.portfolio.vol_target == 0.30
    assert settings.portfolio.symbols == base["portfolio"]["symbols"]
    same = oos.build_settings(base, {})
    assert same.strategy.params["channel"] == base["strategy"]["params"]["channel"]
    assert same.portfolio.vol_target == base["portfolio"]["vol_target"]
    assert base["strategy"]["params"].get("bbw_mode") is None
    assert base["portfolio"]["vol_target"] == 0.48


def test_choose_on_train_takes_the_best_profit_factor_and_net_breaks_ties() -> None:
    grid = [
        {"overrides": {"a": 1}, "metrics": {"profit_factor": 1.5, "net": 100.0}},
        {"overrides": {"a": 2}, "metrics": {"profit_factor": 2.0, "net": 50.0}},
        {"overrides": {"a": 3}, "metrics": {"profit_factor": 2.0, "net": 70.0}},
    ]
    chosen = oos.choose_on_train(grid)
    assert chosen["overrides"] == {"a": 3}
    assert oos.choose_on_train([{"overrides": {}, "metrics": {"profit_factor": None, "net": 10.0}}])["overrides"] == {}


def test_judge_idea_needs_trades_pf_net_and_to_beat_the_baseline() -> None:
    baseline = {"profit_factor": 1.5, "trades": 100, "net": 500.0}
    good = {"profit_factor": 1.8, "trades": 60, "net": 900.0}
    ok, reason = oos.judge_idea(good, baseline)
    assert ok is True
    assert "1.8" in reason
    assert oos.judge_idea({"profit_factor": 1.8, "trades": 39, "net": 900.0}, baseline)[0] is False
    assert "below 40" in oos.judge_idea({"profit_factor": 1.8, "trades": 39, "net": 900.0}, baseline)[1]
    assert oos.judge_idea({"profit_factor": 1.3, "trades": 60, "net": 900.0}, baseline)[0] is False
    assert oos.judge_idea({"profit_factor": None, "trades": 60, "net": 900.0}, baseline)[0] is False
    assert oos.judge_idea({"profit_factor": 1.8, "trades": 60, "net": -5.0}, baseline)[0] is False
    assert oos.judge_idea({"profit_factor": 1.5, "trades": 60, "net": 900.0}, baseline)[0] is False
    assert "not above the baseline" in oos.judge_idea({"profit_factor": 1.5, "trades": 60, "net": 900.0}, baseline)[1]


def test_run_walk_forward_writes_a_result_that_passes_check_result(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple[str, str, float | None]] = []
    monkeypatch.setattr(oos, "engine_window", _fake_engine_factory(calls))
    result = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=True)
    assert len(calls) == 19
    assert result["window"]["train"] == {"start": "2020-01-01", "end": "2024-01-01"}
    assert result["window"]["test"] == {"start": "2024-01-01", "end": "2026-12-01"}
    assert result["baseline"]["oos"]["trades"] == 60
    assert [idea["id"] for idea in result["ideas"]] == [idea["id"] for idea in oos.IDEAS]
    assert all(idea["chosen_on"] == "train" for idea in result["ideas"])
    assert result["accepted"] == []
    assert sorted(result["rejected"]) == sorted(idea["id"] for idea in oos.IDEAS)
    assert result["gate"]["target_trades"] == 40
    assert result["gate"]["target_pf"] == 1.335
    assert result["gate"]["pf_oos"] == result["baseline"]["oos"]["profit_factor"]
    assert result["gate"]["baseline_pf_oos"] == result["baseline"]["oos"]["profit_factor"]
    saved = json.loads((tmp_path / "config" / "walk-forward.json").read_text(encoding="utf-8"))
    assert saved["version"] == result["version"]
    check = oos.check_result(saved)
    assert check["ok"] is True
    assert "6 ideas: 0 accepted, 6 rejected" in check["detail"]
    assert oos.load_result(tmp_path)["baseline"]["oos"]["trades"] == 60


def test_run_walk_forward_accepts_an_idea_only_when_it_beats_the_baseline_oos(tmp_path: Path, monkeypatch) -> None:
    def fake(settings, start, end, folder=None):
        pnl = 80.0 if settings.strategy.params.get("bbw_mode") == "above" else 60.0
        rows = [
            _Trade(datetime(start.year + (i // 12), (i % 12) + 1, 1, tzinfo=timezone.utc), pnl if i % 3 else -40.0)
            for i in range(60)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 400.0})

    monkeypatch.setattr(oos, "engine_window", fake)
    result = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=False)
    assert result["accepted"] == ["regime_filter", "combined"]
    assert result["rejected"] == ["atr_sizing", "circuit_breakers", "fee_edge", "triple_barrier"]
    assert oos.check_result(result)["ok"] is True


def test_budget_stops_between_windows_and_the_cache_resumes(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple[str, str, float | None]] = []
    monkeypatch.setattr(oos, "engine_window", _fake_engine_factory(calls))
    first = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=False, budget_s=0)
    assert first["incomplete"] is True
    assert first["windows_done"] == 1
    assert len(calls) == 1
    assert not (tmp_path / "config" / "walk-forward.json").exists()
    second = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=False, budget_s=0)
    assert second["incomplete"] is True
    assert second["windows_done"] == 2
    assert len(calls) == 2
    done = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=True, budget_s=1000)
    assert done.get("incomplete") is None
    assert len(calls) == 19
    again = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=False, budget_s=1000)
    assert again.get("incomplete") is None
    assert len(calls) == 19


def test_check_result_catches_look_ahead_and_an_inconsistent_verdict(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _fake_engine_factory())
    result = oos.run_walk_forward(root=tmp_path, folder=tmp_path, profile_path=PROFILE, write=False)
    assert oos.check_result(None)["ok"] is False
    look_ahead = json.loads(json.dumps(result))
    look_ahead["window"]["train"]["end"] = "2024-06-01"
    assert "look-ahead" in oos.check_result(look_ahead)["detail"]
    lying = json.loads(json.dumps(result))
    lying["ideas"][0]["accepted"] = True
    assert "accepted=True but the rule says False" in oos.check_result(lying)["detail"]
    missing = json.loads(json.dumps(result))
    missing["ideas"][0]["chosen_on"] = "test"
    assert "not chosen on train" in oos.check_result(missing)["detail"]
    gate = json.loads(json.dumps(result))
    gate["gate"]["pf_oos"] = 99.0
    assert "pf_oos" in oos.check_result(gate)["detail"]


def test_gate_status_reports_trades_left_and_the_oos_profit_factor() -> None:
    result = {
        "baseline": {"oos": {"profit_factor": 1.42, "trades": 130, "win_rate": 0.31, "net": 4200.0}},
        "accepted": [],
    }
    paper = {"trades": 1, "profit_factor": None, "target_trades": 40, "target_pf": 1.335, "reached": False, "win_rate": 0.0, "net": -118.72}
    block = oos.gate_status(paper, result)
    assert block["trades_done"] == 1
    assert block["trades_left"] == 39
    assert block["pf_oos"] == 1.42
    assert block["paper_profit_factor"] is None
    assert block["reached"] is False
    assert "1 of 40 paper trades closed, 39 left to the gate" in block["verdict"]
    assert "OOS PF 1.42" in block["verdict"]
    passed = oos.gate_status(
        {"trades": 40, "profit_factor": 1.52, "target_trades": 40, "target_pf": 1.335, "reached": True},
        result,
    )
    assert passed["trades_left"] == 0
    assert passed["verdict"].startswith("paper gate passed")
    assert oos.gate_status(None, None)["pf_oos"] is None


def test_current_gate_reads_the_paper_trades_from_a_read_only_database(tmp_path: Path) -> None:
    profile = tmp_path / "profile"
    profile.mkdir()
    connection = sqlite3.connect(profile / "terminal.db")
    connection.execute(
        "create table trades (id integer primary key, symbol text, side text, mode text, pnl_net real,"
        " fees real, funding real, r_multiple real, opened_ts text, closed_ts text)"
    )
    connection.executemany(
        "insert into trades (symbol, side, mode, pnl_net, fees, funding, r_multiple, opened_ts, closed_ts)"
        " values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("ETH", "long", "paper", -118.72, 2.5, -0.2, -0.47, "2026-12-24T00:00:00+00:00", "2026-12-28T04:00:00+00:00"),
            ("BTC", "long", "paper", 50.0, 1.5, 0.1, 0.2, "2026-12-20T00:00:00+00:00", "2026-12-22T00:00:00+00:00"),
        ],
    )
    connection.commit()
    connection.close()
    before = (profile / "terminal.db").read_bytes()
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "walk-forward.json").write_text(
        json.dumps(
            {
                "window": {"train": {"start": "2020-01-01", "end": "2024-01-01"}, "test": {"start": "2024-01-01", "end": "2026-12-01"}},
                "baseline": {"train": {}, "oos": {"profit_factor": 1.42, "trades": 130}},
                "ideas": [],
                "accepted": [],
                "rejected": [],
                "gate": {"target_trades": 40, "target_pf": 1.335, "pf_oos": 1.42},
            }
        ),
        encoding="utf-8",
    )
    block = oos.current_gate(profile_dir=profile, root=tmp_path, now=datetime(2027, 1, 1, tzinfo=timezone.utc))
    assert block["trades_done"] == 1
    assert block["trades_left"] == 39
    assert block["paper_profit_factor"] == 0.0
    assert block["pf_oos"] == 1.42
    assert (profile / "terminal.db").read_bytes() == before


def test_cli_show_prints_the_saved_table(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(oos, "engine_window", _fake_engine_factory())
    assert oos.main(["run", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "walk-forward" in out
    assert "baseline OOS" in out
    assert "accepted: none" in out
    assert oos.main(["show", "--root", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "baseline OOS" in shown
    assert "regime_filter OOS" in shown
    assert oos.main(["show", "--root", str(tmp_path / "missing")]) == 1


def test_gate_status_uses_the_shipped_profile_oos_when_the_combined_idea_passed() -> None:
    result = {
        "baseline": {"oos": {"profit_factor": 1.42, "trades": 130}},
        "ideas": [
            {"id": "combined", "accepted": True, "oos": {"profit_factor": 2.1, "trades": 90, "win_rate": 0.3, "net": 5000.0}}
        ],
        "accepted": ["combined"],
    }
    block = oos.gate_status(
        {"trades": 3, "profit_factor": 1.5, "target_trades": 40, "target_pf": 1.335, "reached": False},
        result,
    )
    assert block["pf_oos"] == 2.1
    assert block["oos_trades"] == 90
    assert "OOS PF 2.1" in block["verdict"]


def test_the_shipped_profile_carries_the_combined_accepted_overrides() -> None:
    result = oos.load_result(ROOT)
    assert result is not None
    combined = next(item for item in result["ideas"] if item["id"] == "combined")
    assert combined["accepted"] is True
    overrides = combined["chosen_overrides"]
    shipped = oos.load_profile(SHIPPED)
    for key, value in overrides["strategy"].items():
        assert shipped["strategy"]["params"][key] == value
    for key, value in overrides["portfolio"].items():
        assert shipped["portfolio"][key] == value
    for key, value in overrides["risk"].items():
        assert shipped["risk"][key] == value
    assert result["gate"]["pf_oos"] == combined["oos"]["profit_factor"]
    assert result["gate"]["trades_oos"] == combined["oos"]["trades"]
    assert result["gate"]["baseline_pf_oos"] == result["baseline"]["oos"]["profit_factor"]
    assert oos.check_result(result)["ok"] is True


def test_the_committed_walk_forward_result_is_valid() -> None:
    result = oos.load_result(ROOT)
    assert result is not None, "config/walk-forward.json is missing; run python -m server.oos run"
    check = oos.check_result(result)
    assert check["ok"] is True, check["detail"]
    assert result["baseline"]["oos"]["trades"] >= 40
    assert result["baseline"]["oos"]["max_drawdown"] > 0
    assert result["rule"]["train"]["end"] <= result["rule"]["test"]["start"]
    assert result["costs"]["fee_taker_bps"] == 5.0
    assert result["costs"]["funding"] == "csv"


def test_gate_endpoint_reads_the_paper_book_and_the_walk_forward(client, monkeypatch) -> None:
    monkeypatch.setattr(
        oos,
        "load_result",
        lambda root=None: {
            "baseline": {"oos": {"profit_factor": 2.6, "trades": 223, "win_rate": 0.4, "net": 37000.0}},
            "accepted": ["regime_filter"],
        },
    )
    from server import nested

    monkeypatch.setattr(nested, "load_nested", lambda root=None: _nested_result())
    response = client.get("/api/gate")
    assert response.status_code == 200
    body = response.json()
    assert body["target_trades"] == 40
    assert body["target_pf"] == 1.335
    assert body["trades_done"] == 0
    assert body["trades_left"] == 40
    assert body["pf_oos"] == 2.6
    assert body["oos_trades"] == 223
    assert body["accepted_ideas"] == ["regime_filter"]
    assert body["reached"] is False
    assert body["nested"]["pf_oos"] == 1.2
    assert body["nested"]["trades"] == 140
    assert body["nested"]["folds_passed"] == 1
    assert body["nested"]["verdict"] == "rejected"
    assert "nested walk-forward PF 1.2 on 140 trades (rejected)" in body["verdict"]
    assert body["verdict"].startswith("no real money: 0 of 40 paper trades closed, 40 left to the gate")
    assert "OOS PF 2.6" in body["verdict"]



# --------------------------------------------------------------------------- #
# round 0.40.0: unseen-coin holdout on the 9 other OKX 4h coins
# --------------------------------------------------------------------------- #


def _write_holdout_funding(root: Path) -> dict[str, str]:
    folder = root / "data" / "funding"
    folder.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}
    for symbol in oos.HOLDOUT_COINS:
        relative = f"data/funding/{symbol}USDT_funding_binance.csv"
        (root / relative).write_text(
            "ts,instrument,funding_rate,interval_hours\n"
            "2024-01-01T00:00:00+00:00,"
            f"{symbol}USDT,0.0001,8\n",
            encoding="utf-8",
            newline="\n",
        )
        files[symbol] = relative
    return files


def _holdout_fake(pnl_shipped: float = 80.0, pnl_baseline: float = 60.0, trades: int = 45, calls=None):
    from datetime import timedelta

    def fake(settings, start, end, folder=None):
        shipped = settings.strategy.params.get("bbw_mode") == "above"
        if calls is not None:
            calls.append(
                (
                    start.date().isoformat(),
                    end.date().isoformat(),
                    shipped,
                    settings.instruments.primary,
                    len(settings.instruments.items),
                    settings.execution.funding,
                    sorted(settings.execution.funding_files),
                )
            )
        pnl = pnl_shipped if shipped else pnl_baseline
        rows = [
            _Trade(
                datetime(start.year, start.month, 1, tzinfo=timezone.utc) + timedelta(days=i),
                pnl if i % 3 else -40.0,
                symbol=oos.HOLDOUT_COINS[i % len(oos.HOLDOUT_COINS)],
            )
            for i in range(trades)
        ]
        return SimpleNamespace(trades=rows, metrics={"max_drawdown": 300.0})

    return fake


def test_holdout_settings_builds_the_nine_unseen_coins() -> None:
    base = oos.load_profile(PROFILE)
    specs = oos.contract_specs()
    settings = oos.holdout_settings(base, specs=specs)
    from server.portfolio_engine import portfolio_symbols

    assert oos.HOLDOUT_COINS == ("ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR")
    assert portfolio_symbols(settings) == list(oos.HOLDOUT_COINS)
    assert settings.instruments.primary == "ADA"
    assert settings.portfolio.selection == "fixed"
    assert settings.portfolio.core_symbols == []
    assert len(settings.instruments.items) == 9
    assert [item.symbol for item in settings.instruments.items] == list(oos.HOLDOUT_COINS)
    ada = settings.instruments.items[0]
    assert ada.role == "primary"
    assert ada.contract_size == specs["ADA"]["ct_val"]
    assert ada.tick_size == specs["ADA"]["tick_sz"]
    assert ada.tick_value == pytest.approx(ada.contract_size * ada.tick_size)
    assert settings.instruments.items[1].role == "context"
    assert settings.risk.max_cost_r == base["risk"]["max_cost_r"]
    assert settings.strategy.params.get("bbw_mode") == base["strategy"]["params"].get("bbw_mode")
    assert base["portfolio"]["symbols"] == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert base["instruments"]["primary"] == "BTC"
    funding = oos.holdout_funding_files()
    assert sorted(funding) == list(oos.HOLDOUT_COINS)
    assert funding["ADA"] == "data/funding/ADAUSDT_funding_binance.csv"
    assert settings.execution.funding == "csv"
    assert settings.execution.funding_files == funding
    assert settings.execution.funding_csv == funding["ADA"]
    assert settings.execution.funding_instrument == "ADA"
    plain = oos.holdout_settings(base, specs=specs, funding={})
    assert plain.execution.funding == "none"
    assert plain.execution.funding_files == {}
    assert plain.execution.funding_csv is None
    assert plain.execution.funding_instrument is None
    with pytest.raises(ValueError):
        oos.holdout_settings(base, [])


def test_coin_item_falls_back_without_contract_specs() -> None:
    item = oos.coin_item("XYZ", specs={})
    assert item["symbol"] == "XYZ"
    assert item["role"] == "context"
    assert item["venue_symbol"] == "XYZ-USDT-SWAP"
    assert item["contract_size"] == 1.0
    assert item["tick_size"] == 0.01
    assert item["tick_value"] == 0.01
    assert item["decimals"] == 2
    assert item["session_template"] == "CRYPTO24"
    bad = oos.coin_item("BAD", primary=True, specs={"BAD": {"ct_val": "oops", "tick_sz": -1}})
    assert bad["role"] == "primary"
    assert bad["contract_size"] == 1.0
    assert bad["tick_size"] == 0.01
    tiny = oos.coin_item("TINY", specs={"TINY": {"ct_val": 1000, "tick_sz": 0.00001}})
    assert tiny["decimals"] == 6
    assert tiny["tick_value"] == pytest.approx(0.01)


def test_run_holdout_writes_a_confirmed_result_that_passes_check_holdout(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple] = []
    funding = _write_holdout_funding(tmp_path)
    monkeypatch.setattr(oos, "engine_window", _holdout_fake(80.0, 60.0, calls=calls))
    result = oos.run_holdout(root=tmp_path, folder=tmp_path, write=True)
    assert len(calls) == 6
    assert [call[2] for call in calls] == [True, True, True, False, False, False]
    assert all(call[3] == "ADA" and call[4] == 9 for call in calls)
    assert all(call[5] == "csv" and call[6] == sorted(funding) for call in calls)
    assert [call[0] for call in calls] == ["2024-01-01", "2025-01-01", "2026-01-01"] * 2
    assert result["kind"] == "unseen_coin_holdout"
    assert result["symbols"] == list(oos.HOLDOUT_COINS)
    assert result["window"] == {"start": "2024-01-01", "end": "2026-12-01", "folds": ["2024", "2025", "2026"]}
    assert result["shipped"]["oos"]["trades"] == 135
    assert result["shipped"]["oos"]["profit_factor"] == 4.0
    assert result["baseline"]["oos"]["profit_factor"] == 3.0
    assert result["shipped"]["oos"]["fees"] == 135.0
    assert result["shipped"]["oos"]["funding"] == 13.5
    assert result["shipped"]["oos"]["max_drawdown"] == 300.0
    assert [fold["fold"] for fold in result["shipped"]["folds"]] == ["2024", "2025", "2026"]
    assert all(fold["trades"] == 45 for fold in result["shipped"]["folds"])
    assert [coin["symbol"] for coin in result["shipped"]["coins"]] == list(oos.HOLDOUT_COINS)
    assert sum(coin["trades"] for coin in result["shipped"]["coins"]) == 135
    assert all(coin["trades"] == 15 for coin in result["shipped"]["coins"])
    assert all(coin["funding"] == 1.5 for coin in result["shipped"]["coins"])
    assert result["shipped"]["coins"][0]["symbol"] == "ADA"
    assert [coin["symbol"] for coin in result["baseline"]["coins"]] == list(oos.HOLDOUT_COINS)
    assert result["accepted"] is True
    assert result["verdict"] == "confirmed"
    assert result["costs"]["funding"] == "csv"
    assert result["costs"]["funding_files"] == sorted(funding)
    assert "real Binance funding CSVs for 9 of 9 unseen coins" in result["costs"]["funding_note"]
    assert any("diagnostic only" in note for note in result["notes"])
    assert any("2026-12-01" in note for note in result["notes"])
    assert result["rule"]["accept_min_trades"] == 40
    assert result["rule"]["accept_min_pf"] == 1.335
    saved = json.loads((tmp_path / "config" / "walk-forward-holdout.json").read_text(encoding="utf-8"))
    assert saved["version"] == result["version"]
    check = oos.check_holdout(saved)
    assert check["ok"] is True, check["detail"]
    assert "shipped PF 4.0" in check["detail"]
    assert "vs baseline PF 3.0" in check["detail"]
    assert "-> confirmed" in check["detail"]
    assert oos.load_holdout(tmp_path)["verdict"] == "confirmed"


def test_run_holdout_reports_weak_when_the_shipped_profile_loses_to_the_baseline(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _holdout_fake(60.0, 80.0))
    result = oos.run_holdout(root=tmp_path, folder=tmp_path, write=False)
    assert result["accepted"] is False
    assert result["verdict"] == "weak"
    assert "below" in result["reason"] or "not above" in result["reason"]
    assert oos.check_holdout(result)["ok"] is True
    assert oos.load_holdout(tmp_path) is None
    low = _holdout_fake(1.0, 0.5, trades=10)
    monkeypatch.setattr(oos, "engine_window", low)
    weak = oos.run_holdout(root=tmp_path / "second", folder=tmp_path, write=False)
    assert weak["verdict"] == "weak"
    assert "below 40" in weak["reason"]


def test_check_holdout_catches_lies_wrong_coins_and_the_sealed_window(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(oos, "engine_window", _holdout_fake())
    result = oos.run_holdout(root=tmp_path, folder=tmp_path, write=False)
    assert oos.check_holdout(None)["ok"] is False
    lying = json.loads(json.dumps(result))
    lying["verdict"] = "weak"
    assert "verdict weak differs from confirmed" in oos.check_holdout(lying)["detail"]
    lied = json.loads(json.dumps(result))
    lied["accepted"] = False
    assert "but the rule says True" in oos.check_holdout(lied)["detail"]
    coins = json.loads(json.dumps(result))
    coins["symbols"] = ["BTC"] + list(oos.HOLDOUT_COINS[1:])
    assert "holdout coins differ" in oos.check_holdout(coins)["detail"]
    sealed = json.loads(json.dumps(result))
    sealed["window"]["end"] = "2027-01-01"
    assert "after 2026-12-01" in oos.check_holdout(sealed)["detail"]
    folds = json.loads(json.dumps(result))
    folds["shipped"]["folds"] = folds["shipped"]["folds"][:2]
    assert "folds are incomplete" in oos.check_holdout(folds)["detail"]
    kind = json.loads(json.dumps(result))
    kind["kind"] = "walk_forward"
    assert "not an unseen-coin holdout" in oos.check_holdout(kind)["detail"]
    rule = json.loads(json.dumps(result))
    rule["rule"]["accept_min_pf"] = 2.0
    assert "rule targets differ" in oos.check_holdout(rule)["detail"]
    coins_missing = json.loads(json.dumps(result))
    coins_missing["shipped"]["coins"] = coins_missing["shipped"]["coins"][:8]
    assert "shipped per-coin breakdown is incomplete" in oos.check_holdout(coins_missing)["detail"]
    coins_sum = json.loads(json.dumps(result))
    coins_sum["shipped"]["coins"][0]["trades"] = 999
    assert "shipped per-coin trades do not sum to the total" in oos.check_holdout(coins_sum)["detail"]
    coins_key = json.loads(json.dumps(result))
    del coins_key["baseline"]["coins"][2]["funding"]
    assert "baseline.BNB misses funding" in oos.check_holdout(coins_key)["detail"]


def test_coin_breakdown_splits_rows_by_symbol_and_keeps_fees_and_funding() -> None:
    rows = [
        {"symbol": "ADA", "pnl_net": 100.0, "fees": 2.0, "funding": -1.0},
        {"symbol": "ADA", "pnl_net": -50.0, "fees": 2.0, "funding": -1.0},
        {"symbol": "BNB", "pnl_net": 25.0, "fees": 1.0, "funding": 0.5},
    ]
    table = oos.coin_breakdown(rows, ["ADA", "BNB", "DOGE"])
    assert [row["symbol"] for row in table] == ["ADA", "BNB", "DOGE"]
    ada, bnb, doge = table
    assert ada["trades"] == 2 and ada["wins"] == 1 and ada["losses"] == 1
    assert ada["profit_factor"] == 2.0 and ada["net"] == 50.0
    assert ada["fees"] == 4.0 and ada["funding"] == -2.0
    assert bnb["trades"] == 1 and bnb["profit_factor"] is None and bnb["net"] == 25.0
    assert bnb["funding"] == 0.5
    assert doge["trades"] == 0 and doge["net"] == 0.0 and doge["profit_factor"] is None
    assert doge["win_rate"] is None


def test_holdout_funding_csvs_cover_the_holdout_window() -> None:
    files = oos.holdout_funding_files()
    assert sorted(files) == list(oos.HOLDOUT_COINS)
    for symbol, relative in files.items():
        path = ROOT / relative
        manifest = json.loads((ROOT / (relative + ".manifest.json")).read_text(encoding="utf-8"))
        assert manifest["instrument"] == f"{symbol}USDT"
        assert manifest["rows"] > 5000
        assert manifest["first_ts"] <= "2020-12-01T00:00:00+00:00"
        assert manifest["last_ts"] == "2026-11-30T16:00:00+00:00"
        with path.open(encoding="utf-8", newline="") as handle:
            header = handle.readline().strip()
        assert header == "ts,instrument,funding_rate,interval_hours"


def test_run_holdout_budget_stops_between_windows_and_the_cache_resumes(tmp_path: Path, monkeypatch) -> None:
    calls: list[tuple] = []
    monkeypatch.setattr(oos, "engine_window", _holdout_fake(calls=calls))
    first = oos.run_holdout(root=tmp_path, folder=tmp_path, write=False, budget_s=0)
    assert first["incomplete"] is True
    assert first["windows_done"] == 1
    assert len(calls) == 1
    second = oos.run_holdout(root=tmp_path, folder=tmp_path, write=False, budget_s=0)
    assert second["incomplete"] is True
    assert second["windows_done"] == 2
    assert len(calls) == 2
    done = oos.run_holdout(root=tmp_path, folder=tmp_path, write=True, budget_s=1000)
    assert done.get("incomplete") is None
    assert len(calls) == 6
    again = oos.run_holdout(root=tmp_path, folder=tmp_path, write=False, budget_s=1000)
    assert again.get("incomplete") is None
    assert len(calls) == 6
    assert again["verdict"] == "confirmed"


def _nested_result() -> dict:
    return {
        "kind": "nested_walk_forward",
        "folds": [
            {
                "fold": "2024",
                "chosen_id": "fast_channel",
                "test": {"profit_factor": 1.5, "trades": 50},
                "baseline_test": {"profit_factor": 1.4},
                "verdict": "accepted",
            },
            {
                "fold": "2025",
                "chosen_id": "shipped_base",
                "test": {"profit_factor": 0.95, "trades": 46},
                "baseline_test": {"profit_factor": 1.3},
                "verdict": "rejected",
            },
            {
                "fold": "2026",
                "chosen_id": "slow_wide",
                "test": {"profit_factor": 1.2, "trades": 44},
                "baseline_test": {"profit_factor": 1.35},
                "verdict": "rejected",
            },
        ],
        "nested": {
            "oos": {
                "profit_factor": 1.2,
                "trades": 140,
                "net": 800.0,
                "fees": 100.0,
                "funding": -20.0,
                "max_drawdown_pct": 6.0,
            },
            "folds_passed": 1,
            "folds_total": 3,
        },
        "baseline": {"oos": {"profit_factor": 1.3, "trades": 150}},
        "verdict": "rejected",
        "reason": "out-of-sample profit factor 1.2 below 1.335",
    }


def test_gate_status_and_current_gate_include_the_holdout_block(tmp_path: Path, monkeypatch) -> None:
    _write_holdout_funding(tmp_path)
    monkeypatch.setattr(oos, "engine_window", _holdout_fake())
    oos.run_holdout(root=tmp_path, folder=tmp_path, write=True)
    holdout = oos.load_holdout(tmp_path)
    paper = {"trades": 1, "profit_factor": None, "target_trades": 40, "target_pf": 1.335, "reached": False}
    block = oos.gate_status(paper, {"baseline": {"oos": {"profit_factor": 2.5, "trades": 200}}, "accepted": []}, holdout)
    assert block["holdout"]["pf_oos"] == 4.0
    assert block["holdout"]["trades"] == 135
    assert block["holdout"]["baseline_pf_oos"] == 3.0
    assert block["holdout"]["verdict"] == "confirmed"
    assert block["holdout"]["coins"] == list(oos.HOLDOUT_COINS)
    assert block["holdout"]["funding"] == 13.5
    assert block["holdout"]["funding_files"] == sorted(oos.HOLDOUT_COINS)
    assert len(block["holdout"]["by_coin"]) == 9
    assert block["holdout"]["by_coin"][0] == {
        "symbol": "ADA",
        "trades": 15,
        "profit_factor": 0.0,
        "net": -600.0,
        "funding": 1.5,
    }
    assert block["holdout"]["by_coin"][1] == {
        "symbol": "AVAX",
        "trades": 15,
        "profit_factor": None,
        "net": 1200.0,
        "funding": 1.5,
    }
    assert "unseen-coin holdout PF 4.0 on 135 trades (confirmed)" in block["verdict"]
    assert block["nested"] is None
    assert "nested walk-forward" not in block["verdict"]
    nested = _nested_result()
    with_nested = oos.gate_status(
        paper,
        {"baseline": {"oos": {"profit_factor": 2.5, "trades": 200}}, "accepted": []},
        holdout,
        nested,
    )
    assert with_nested["nested"]["pf_oos"] == 1.2
    assert with_nested["nested"]["trades"] == 140
    assert with_nested["nested"]["baseline_pf_oos"] == 1.3
    assert with_nested["nested"]["folds_passed"] == 1
    assert with_nested["nested"]["folds_total"] == 3
    assert with_nested["nested"]["verdict"] == "rejected"
    assert with_nested["nested"]["folds"][0] == {
        "fold": "2024",
        "chosen_id": "fast_channel",
        "pf": 1.5,
        "trades": 50,
        "baseline_pf": 1.4,
        "verdict": "accepted",
    }
    assert "nested walk-forward PF 1.2 on 140 trades (rejected)" in with_nested["verdict"]
    plain = oos.gate_status(paper, {"baseline": {"oos": {"profit_factor": 2.5, "trades": 200}}, "accepted": []})
    assert plain["holdout"] is None
    assert plain["nested"] is None
    assert "unseen-coin holdout" not in plain["verdict"]
    assert "nested walk-forward" not in plain["verdict"]
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "walk-forward.json").write_text(
        json.dumps({"baseline": {"oos": {"profit_factor": 2.5, "trades": 200}}, "accepted": []}),
        encoding="utf-8",
    )
    (tmp_path / "config" / "walk-forward-nested.json").write_text(json.dumps(nested), encoding="utf-8")
    current = oos.current_gate(root=tmp_path, now=datetime(2027, 1, 1, tzinfo=timezone.utc))
    assert current["pf_oos"] == 2.5
    assert current["holdout"]["pf_oos"] == 4.0
    assert current["nested"]["pf_oos"] == 1.2
    assert "unseen-coin holdout PF 4.0" in current["verdict"]
    assert "nested walk-forward PF 1.2" in current["verdict"]


def test_holdout_cli_prints_the_table_and_writes_the_file(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setattr(oos, "engine_window", _holdout_fake())
    assert oos.main(["holdout", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "unseen-coin holdout" in out
    assert "shipped OOS" in out
    assert "baseline OOS" in out
    assert "verdict: confirmed" in out
    assert "note: The 9 coins were not used" in out
    assert (tmp_path / "config" / "walk-forward-holdout.json").is_file()
    assert oos.main(["holdout-show", "--root", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "folds:" in shown
    assert oos.main(["holdout-show", "--json", "--root", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["verdict"] == "confirmed"
    assert oos.main(["holdout-show", "--root", str(tmp_path / "missing")]) == 1
    assert "no saved result" in capsys.readouterr().out
    assert oos.main(["holdout", "--dry-run", "--json", "--root", str(tmp_path / "other")]) == 0
    dry = json.loads(capsys.readouterr().out)
    assert dry["verdict"] == "confirmed"
    assert not (tmp_path / "other" / "config" / "walk-forward-holdout.json").exists()
    assert oos.main(["gate", "--root", str(tmp_path)]) == 0
    gate_out = capsys.readouterr().out
    assert "gate:" in gate_out
    assert "holdout: PF 4.0" in gate_out
    assert "confirmed" in gate_out


def test_the_committed_holdout_result_is_valid() -> None:
    result = oos.load_holdout(ROOT)
    assert result is not None, "config/walk-forward-holdout.json is missing; run python -m server.oos holdout"
    check = oos.check_holdout(result)
    assert check["ok"] is True, check["detail"]
    assert result["symbols"] == list(oos.HOLDOUT_COINS)
    assert result["window"]["end"] <= "2026-12-01"
    assert result["shipped"]["oos"]["trades"] >= 40
    assert result["baseline"]["oos"]["trades"] >= 40
    assert result["shipped"]["oos"]["fees"] > 0
    assert result["shipped"]["oos"]["funding"] != 0.0
    assert result["verdict"] in {"confirmed", "weak"}
    assert result["costs"]["fee_taker_bps"] == 5.0
    assert result["costs"]["funding"] == "csv"
    assert result["costs"]["funding_files"] == sorted(oos.HOLDOUT_COINS)
    assert [coin["symbol"] for coin in result["shipped"]["coins"]] == list(oos.HOLDOUT_COINS)
    assert sum(coin["trades"] for coin in result["shipped"]["coins"]) == result["shipped"]["oos"]["trades"]
    assert any("sealed holdout" in note for note in result["notes"])
