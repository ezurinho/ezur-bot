"""Round 0.2.97: this week in review, a simpler interface, and the 30% drawdown rule."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from server.config import load_settings
from server.walk_forward import walk_forward_list

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "research" / "round-0.2.97-report.json"
PREREG = ROOT / "docs" / "research" / "round-0.2.97-preregistration.md"
NOTE = ROOT / "docs" / "research" / "round-0.2.97.md"
STRATEGY = ROOT / "docs" / "research" / "round-0.2.97-strategy.md"
WALK_FORWARD = ROOT / "data" / "okx" / "walk_forward.json"
VALIDATION = ROOT / "config" / "okx-validation.json"
PROFILE = ROOT / "profiles" / "okx" / "config.json"


def test_research_report_is_honest_and_matches_the_profile() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    digest = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    assert report["preregistration_sha256"] == digest
    assert report["schema"] == "ezur-bot-round-0.2.97-report"
    assert report["window"]["start"].startswith("2020-01-01")
    assert report["window"]["end"].startswith("2026-12-01")
    assert report["initial_capital"] == 25_000.0
    assert report["costs"] == {"fee_taker_bps": 5.0, "fill_model": "next_open", "slippage_ticks": 1}
    assert report["hypotheses"] == {"rules": 14, "combos": 15, "strategy": 8}
    assert len(report["rules"]) == 14
    assert len(report["combos"]) == 15
    assert len(report["strategy"]) == 8

    assert report["chosen_rule"] == "year_pf16_n75_dd30_core"
    assert report["chosen_rule_params"] == {
        "core": ["BTC", "ETH", "SOL", "XRP"],
        "freq": "year",
        "max_dd": 0.3,
        "min_pf": 1.6,
        "min_trades": 75,
    }
    chosen = report["chosen"]
    assert chosen["rule"] == "year_pf16_n75_dd30_core"
    assert chosen["stage"] == "combo"
    assert chosen["name"] == "baseline"
    assert chosen["strategy_params"] is None
    assert chosen["params"] == {
        "long_weight": 1.0,
        "max_concurrent": 4,
        "max_correlation": 0.0,
        "max_open_risk_pct": 6.0,
        "risk_pct": 1.0,
        "short_weight": 0.85,
        "vol_target": 0.48,
    }
    assert chosen["brake"] == {"floor": 1.0, "halt": 1.25, "limit": 20.0}
    summary = chosen["summary"]
    assert summary["trades"] == 998
    assert summary["pnl_net"] == pytest.approx(470941.61, abs=0.01)
    assert summary["profit_factor"] == pytest.approx(2.062, abs=0.001)
    assert summary["win_rate"] == pytest.approx(0.3006, abs=0.0001)
    assert summary["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert summary["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert summary["losing_years"] == []
    assert summary["avg_year"] == pytest.approx(67277.37, abs=0.01)
    assert summary["years"] == {
        "2020": 23223.34,
        "2021": 9706.47,
        "2022": 3107.28,
        "2023": 74039.6,
        "2024": 120302.91,
        "2025": 35019.3,
        "2026": 205542.72,
    }
    assert chosen["cagr7"] == pytest.approx(53.23, abs=0.01)
    assert chosen["lists"]["2026-01-01"] == ["BTC", "ETH", "FIL", "SOL", "XRP"]

    robust = report["robustness"]
    assert robust["best_symbol"] == "BTC"
    assert robust["best_side"] == "long"
    assert robust["best_opened"].startswith("2026-08-17")
    assert robust["best_pnl"] == pytest.approx(94753.08, abs=0.01)
    assert robust["summary"]["pnl_net"] == pytest.approx(363688.05, abs=0.01)
    assert robust["cagr7"] == pytest.approx(47.99, abs=0.01)
    assert robust["summary"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert robust["summary"]["marked_max_drawdown_peak_pct"] == pytest.approx(17.24, abs=0.01)
    assert robust["summary"]["losing_years"] == []

    fresh = report["fresh"]
    assert fresh["baseline"]["pnl_net"] == pytest.approx(61772.81, abs=0.01)
    assert fresh["chosen"]["trades"] == 501
    assert fresh["chosen"]["pnl_net"] == pytest.approx(66788.9, abs=0.01)
    assert fresh["chosen"]["max_drawdown_peak_pct"] == pytest.approx(16.91, abs=0.01)
    assert fresh["chosen"]["marked_max_drawdown_peak_pct"] == pytest.approx(27.21, abs=0.01)
    assert fresh["chosen"]["losing_years"] == []

    engine = report["engine"]
    assert engine["2024_2026"]["match"]["accepted"] is True
    assert engine["2024_2026"]["match"]["within_5pct"] is True
    assert engine["2024_2026"]["engine"]["pnl_net"] == pytest.approx(63428.94, abs=0.01)
    assert engine["2024_2026"]["replay"]["pnl_net"] == pytest.approx(63274.82, abs=0.01)
    assert engine["2026_only"]["match"]["accepted"] is True
    assert engine["2026_only"]["engine"]["pnl_net"] == pytest.approx(19648.39, abs=0.01)
    assert engine["2026_only"]["replay"]["pnl_net"] == pytest.approx(17694.86, abs=0.01)

    mc = report["monte_carlo"]
    assert mc["runs"] == 2000
    assert mc["chance_ruin"] == 0.0
    assert mc["chance_losing_year"] == pytest.approx(0.038, abs=0.001)
    assert mc["return_pct"]["median"] == pytest.approx(50.93, abs=0.01)
    assert mc["max_drawdown_pct"]["median"] == pytest.approx(7.59, abs=0.01)

    assert report["decision"]["ship"] is True
    assert report["decision"]["engine_match"] is True
    assert report["decision"]["name"] == "baseline"
    assert NOTE.is_file()
    assert STRATEGY.is_file()
    assert "Round 0.2.97" in NOTE.read_text(encoding="utf-8")
    assert "year_pf16_n75_dd30_core" in STRATEGY.read_text(encoding="utf-8")


def test_profile_and_validation_carry_the_30_percent_rule() -> None:
    profile = load_settings(PROFILE)
    assert profile.portfolio.enabled is True
    assert profile.portfolio.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert profile.portfolio.core_symbols == ["BTC", "ETH", "SOL", "XRP"]
    assert profile.portfolio.vol_target == 0.48
    assert profile.portfolio.max_correlation == 0.0
    assert profile.portfolio.short_weight == 0.85
    assert profile.portfolio.selection == "walk_forward"
    assert profile.portfolio.rebalance == "yearly"
    assert profile.portfolio.min_trades == 75
    assert profile.portfolio.min_pf == 1.6
    assert profile.portfolio.max_dd_pct == 30.0
    assert profile.portfolio.risk_pct == 1.0
    assert profile.portfolio.max_concurrent == 4
    assert profile.portfolio.max_open_risk_pct == 6.0
    assert profile.risk.max_drawdown_pct == 20.0
    assert profile.risk.soft_brakes is True
    assert profile.risk.soft_brake_floor == 1.0
    assert profile.risk.soft_brake_halt_multiple == 1.25
    assert profile.auto_start is True
    assert profile.instruments.primary == "BTC"
    assert profile.instruments.symbols == ["BTC", "ETH", "FIL", "SOL", "XRP"]

    validation = json.loads(VALIDATION.read_text(encoding="utf-8"))
    assert validation["portfolio"] == profile.portfolio.model_dump()


def test_walk_forward_file_carries_the_30_percent_rule_and_the_same_lists() -> None:
    data = json.loads(WALK_FORWARD.read_text(encoding="utf-8"))
    assert data["rule"] == {
        "min_trades": 75,
        "min_pf": 1.6,
        "max_dd_pct": 30.0,
        "rebalance": "yearly",
    }
    rule = data["rule"]
    kwargs = {
        "min_trades": rule["min_trades"],
        "min_pf": rule["min_pf"],
        "max_dd_pct": rule["max_dd_pct"],
        "initial_capital": data["initial_capital"],
    }
    core = ["BTC", "ETH", "SOL", "XRP"]
    assert walk_forward_list(
        data, datetime(2026, 1, 1, tzinfo=timezone.utc), core=core, **kwargs
    ) == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert walk_forward_list(
        data, datetime(2027, 1, 1, tzinfo=timezone.utc), core=core, **kwargs
    ) == ["BTC", "ETH", "FIL", "SOL", "XRP"]
    assert walk_forward_list(
        data, datetime(2025, 1, 1, tzinfo=timezone.utc), core=core, **kwargs
    ) == ["BTC", "DOGE", "ETC", "ETH", "FIL", "SOL", "XRP"]


def test_one_engine_per_account_and_hidden_workers(monkeypatch, tmp_path) -> None:
    import subprocess
    import sys
    import time

    from server import main as main_module
    from server import update as update_module
    from server.autostart import RestartSupervisor, startup_command
    from server.instance_lock import InstanceLock

    command = startup_command(ROOT)
    assert "--shared" in command
    assert "--port 8765" in command
    if not getattr(sys, "frozen", False) and sys.platform == "win32":
        assert "pythonw.exe" in command

    lock_path = tmp_path / "terminal.lock"
    held = InstanceLock(lock_path)
    held.acquire()
    try:
        monkeypatch.setenv("EZUR_PROFILE_DIR", str(tmp_path))
        assert main_module.account_lock_busy() is True
    finally:
        held.release()
    monkeypatch.setenv("EZUR_PROFILE_DIR", str(tmp_path))
    assert main_module.account_lock_busy() is False

    calls: list[int] = []

    class FakeServer:
        should_exit = False

        def run(self) -> None:
            return None

    def run_server():
        calls.append(1)
        return FakeServer()

    supervisor = RestartSupervisor(
        run_server, backoff=(0.01,), should_stop=lambda: len(calls) >= 1
    )
    supervisor.start()
    for _ in range(200):
        if not supervisor.running:
            break
        time.sleep(0.01)
    assert not supervisor.running
    assert len(calls) == 1

    captured: dict = {}

    def fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["kwargs"] = kwargs
        return object()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)
    update_module._launch_command(["ezur.exe", "--updated"])
    assert captured["cmd"] == ["ezur.exe", "--updated"]
    if sys.platform == "win32":
        flags = captured["kwargs"]["creationflags"]
        assert flags & getattr(subprocess, "CREATE_NO_WINDOW", 0)
        assert "startupinfo" in captured["kwargs"]
