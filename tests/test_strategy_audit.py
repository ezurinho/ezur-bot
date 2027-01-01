"""Tests for the look-ahead and recursive-indicator audit (server/strategy_audit.py)."""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path


from server import strategy_audit as audit
from server.strategy.base import Signal, StrategyOutput, Warmup


def _fast_factory():
    return audit._strategy_factory({**audit.load_shipped_params(), **audit.FAST_PARAMS})


def _market(count: int = 220):
    return audit.synthetic_market(count)


class _CleanStrategy:
    """Uses only the last 20 bars and slices the macro by the bar clock."""

    params = None

    def __init__(self) -> None:
        from server.strategy.channel_trend import ChannelTrendParams

        self.params = ChannelTrendParams.model_validate({})

    def warmup_requirements(self) -> Warmup:
        return Warmup(bars={"*": 20})

    def evaluate(self, md):
        bars = md.bars.get(md.primary, [])
        if len(bars) < 20:
            return StrategyOutput(state="warmup")
        last = bars[-1]
        window = bars[-20:]
        average = sum(bar.c for bar in window) / len(window)
        macro = (md.context or {}).get("macro") or {}
        spx = macro.get(audit.MACRO_KEY) or []
        known = [value for stamp, value in spx if stamp <= last.t]
        strength = round((last.c - average) / average, 6)
        if known:
            strength = round(strength + known[-1] / 1_000_000.0, 6)
        side = "long" if last.c >= average else "short"
        stop = last.c * 0.99 if side == "long" else last.c * 1.01
        return StrategyOutput(
            state="ready",
            signal=Signal(key=f"clean:{last.t.isoformat()}", side=side, ts=last.t, stop_price=stop, strength=strength),
        )


class _StatefulStrategy(_CleanStrategy):
    """Keeps a counter between calls: the second pass differs from the first."""

    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    def evaluate(self, md):
        self.calls += 1
        output = super().evaluate(md)
        if output.signal is not None:
            output = output.model_copy(
                update={"signal": output.signal.model_copy(update={"strength": float(self.calls)})}
            )
        return output


def test_synthetic_market_is_deterministic_and_valid() -> None:
    bars, context = audit.synthetic_market(60)
    assert set(bars) == {audit.PRIMARY, "BTC", "PEER"}
    assert all(len(series) == 60 for series in bars.values())
    first = bars[audit.PRIMARY]
    assert first == audit.synthetic_bars(60)
    for bar in first:
        assert bar.h >= max(bar.o, bar.c) >= min(bar.o, bar.c) >= bar.l > 0
        assert math.isfinite(bar.v) and bar.v > 0
    assert (first[1].t - first[0].t).total_seconds() == 4 * 3600
    series = context["macro"][audit.MACRO_KEY]
    assert series and all(isinstance(stamp, datetime) and isinstance(value, float) for stamp, value in series)
    assert series[0][0].hour == 0 and series[0][0].minute == 0
    other, other_context = audit.synthetic_market(60, seed=99)
    assert other[audit.PRIMARY] != first
    assert other_context != context


def test_output_fingerprint_captures_the_signal_and_rejection() -> None:
    last = audit.synthetic_bars(25)[-1]
    signal = Signal(key="k", side="long", ts=last.t, stop_price=1.23456789, strength=0.5, reason="break")
    fp = audit.output_fingerprint(StrategyOutput(state="ready", signal=signal, rejection={"x": "y"}))
    assert fp["state"] == "ready"
    assert fp["signal"]["stop"] == 1.23456789
    assert fp["signal"]["strength"] == 0.5
    assert fp["rejection"] == {"x": "y"}
    empty = audit.output_fingerprint(StrategyOutput())
    assert empty == {"state": "idle", "signal": None, "rejection": {}}


def test_replay_feeds_the_primary_prefix_and_the_whole_peers() -> None:
    bars, context = _market(40)
    seen: list[tuple[int, int]] = []

    class Probe(_CleanStrategy):
        def evaluate(self, md):
            seen.append((len(md.bars[audit.PRIMARY]), len(md.bars["BTC"])))
            return StrategyOutput(state="ready")

    records = audit.replay_strategy(Probe(), bars, context=context)
    assert len(records) == 40
    assert seen[0] == (1, 40)
    assert seen[-1] == (40, 40)
    assert records[0][0] == bars[audit.PRIMARY][0].t
    assert records[-1][0] == bars[audit.PRIMARY][-1].t


def test_lookahead_analysis_passes_the_shipped_strategy_and_catches_the_canary() -> None:
    bars, context = _market(260)
    good = audit.lookahead_analysis(_fast_factory(), bars, context=context)
    assert good["ok"] is True, good["detail"]
    assert good["checked"] > 0
    assert "match" in good["detail"]
    assert all(row["changed"] == 0 for row in good["cutoffs"])
    clean = audit.lookahead_analysis(_CleanStrategy, bars, context=context)
    assert clean["ok"] is True, clean["detail"]
    canary = audit.lookahead_analysis(audit.LookaheadCanary, bars, context=context)
    assert canary["ok"] is False
    assert "look-ahead" in canary["detail"]
    assert canary["mismatches"]
    first = canary["mismatches"][0]
    assert first["full"]["signal"]["strength"] != first["truncated"]["signal"]["strength"]


def test_lookahead_analysis_catches_a_peer_peek_without_time_slicing() -> None:
    bars, context = _market(120)

    class PeerPeek(_CleanStrategy):
        def evaluate(self, md):
            bars_now = md.bars.get(md.primary, [])
            if len(bars_now) < 20:
                return StrategyOutput(state="warmup")
            last = bars_now[-1]
            future_btc = md.bars["BTC"][-1].c
            side = "long" if future_btc >= last.c else "short"
            return StrategyOutput(
                state="ready",
                signal=Signal(key=f"peek:{last.t.isoformat()}", side=side, ts=last.t, stop_price=last.c * 0.99, strength=round(future_btc, 4)),
            )

    report = audit.lookahead_analysis(PeerPeek, bars, context=context)
    assert report["ok"] is False
    assert report["mismatches"]


def test_state_analysis_flags_a_strategy_that_keeps_state_between_calls() -> None:
    bars, context = _market(80)
    clean = audit.state_analysis(_CleanStrategy, bars, context=context)
    assert clean["ok"] is True, clean["detail"]
    assert clean["changed"] == []
    dirty = audit.state_analysis(_StatefulStrategy, bars, context=context)
    assert dirty["ok"] is False
    assert "keeps state" in dirty["detail"]
    assert dirty["changed"]


def test_convergence_analysis_passes_the_shipped_strategy_and_catches_the_canary() -> None:
    bars, context = _market(320)
    good = audit.convergence_analysis(
        _fast_factory(), bars, context=context, starts=(0, 40, 80, 120), tail=30
    )
    assert good["ok"] is True, good["detail"]
    assert good["checked"] == 90
    assert good["warmup"] > 0
    assert all(row["mismatches"] == 0 for row in good["suffixes"])
    canary = audit.convergence_analysis(
        audit.RecursiveCanary, bars, context=context, starts=(0, 40, 80, 120), tail=30
    )
    assert canary["ok"] is False
    assert "recursive" in canary["detail"]
    assert canary["mismatches"]


def test_convergence_analysis_skips_suffixes_shorter_than_the_warmup() -> None:
    bars, context = _market(80)
    report = audit.convergence_analysis(
        _fast_factory(), bars, context=context, starts=(0, 20, 40, 60), tail=30
    )
    skipped = [row for row in report["suffixes"] if row["skipped"]]
    assert skipped, report["suffixes"]
    assert report["ok"] is False
    assert "not enough bars" in report["detail"]


def test_indicator_convergence_passes_the_required_probes_and_flags_a_bad_seed() -> None:
    bars = audit.synthetic_bars(700)
    report = audit.indicator_convergence(bars, starts=(200, 400))
    assert report["required_ok"] is True, report["recursive"]
    assert "sma_200" in report["required"]
    assert report["probes"] > 60
    assert report["converged"] >= report["probes"] - 5
    by_name = {row["name"]: row for row in report["rows"]}
    assert by_name["sma_20"]["ok"] is True
    assert by_name["sma_20"]["worst_diff"] == 0.0
    assert by_name["ema_20"]["ok"] is True
    assert by_name["price_volume_trend"]["ok"] is False
    assert "dropped" in by_name["price_volume_trend"]["detail"]

    def bad_seed(values):
        return sum(bar.c for bar in values) / len(values)

    def broken(values):
        raise ValueError("boom")

    probes = [
        ("bad_seed", bad_seed),
        ("broken", broken),
        ("good", lambda values: values[-1].c),
        ("pair", lambda values: (values[-1].c, 1.0)),
    ]
    custom = audit.indicator_convergence(bars, probes=probes, starts=(200,))
    rows = {row["name"]: row for row in custom["rows"]}
    assert rows["bad_seed"]["ok"] is False
    assert rows["broken"]["ok"] is False and "ValueError" in rows["broken"]["detail"]
    assert rows["good"]["ok"] is True
    assert rows["pair"]["ok"] is True
    assert custom["required_ok"] is True
    assert custom["recursive"] == ["bad_seed", "broken"]


def test_values_close_handles_numbers_tuples_dicts_and_none() -> None:
    assert audit._values_close(None, None, rel_tol=1e-3, abs_tol=1e-6) == (True, 0.0)
    assert audit._values_close(None, 1.0, rel_tol=1e-3, abs_tol=1e-6)[0] is False
    assert audit._values_close(1.0, 1.0001, rel_tol=1e-3, abs_tol=1e-6)[0] is True
    assert audit._values_close(1.0, 1.01, rel_tol=1e-3, abs_tol=1e-6)[0] is False
    assert audit._values_close(0.0, 1e-9, rel_tol=1e-3, abs_tol=1e-6)[0] is True
    assert audit._values_close((1.0, 2.0), (1.0, 2.001), rel_tol=1e-2, abs_tol=1e-6)[0] is True
    assert audit._values_close((1.0, 2.0), (1.0, 3.0), rel_tol=1e-2, abs_tol=1e-6)[0] is False
    assert audit._values_close({"a": 1.0}, {"a": 1.0, "b": 2.0}, rel_tol=1e-3, abs_tol=1e-6)[0] is False
    assert audit._values_close({"a": 1.0}, {"a": 1.0}, rel_tol=1e-3, abs_tol=1e-6) == (True, 0.0)
    assert audit._values_close(True, 1.0, rel_tol=1e-3, abs_tol=1e-6)[0] is False
    assert audit._values_close("above", "above", rel_tol=1e-3, abs_tol=1e-6)[0] is True


def test_engine_lookahead_analysis_passes_and_checks_the_order_path() -> None:
    params = dict(audit.load_shipped_params())
    params.update(audit.FAST_PARAMS)
    report = audit.engine_lookahead_analysis(params, bars_count=300, cutoffs=(0.7,))
    assert report["ok"] is True, report["detail"]
    assert report["checked"] >= 1
    assert report["coins"] == list(audit.ENGINE_COINS)
    row = report["cutoffs"][0]
    assert row["full_trades"] == row["truncated_trades"] == report["checked"]
    assert row["changed"] == 0
    assert row["equity_ok"] is True
    assert "real portfolio engine" in report["detail"]


def test_engine_lookahead_analysis_catches_the_engine_canary() -> None:
    params = dict(audit.load_shipped_params())
    params.update(audit.FAST_PARAMS)
    canary = audit.engine_canary_caught(params)
    assert canary["caught"] is True
    assert "engine look-ahead mismatch" in canary["detail"]
    assert canary["trades"] >= 1


def test_engine_lookahead_analysis_catches_a_funding_leak(monkeypatch) -> None:
    from bisect import bisect_right

    from server.execution import FundingSchedule

    params = dict(audit.load_shipped_params())
    params.update(audit.FAST_PARAMS)

    def leaky_sum(self, start, end):
        stamps = self._stamps()
        lo = bisect_right(stamps, start)
        return sum(rate for _, rate in self.rows[lo:])

    monkeypatch.setattr(FundingSchedule, "sum_between", leaky_sum)
    report = audit.engine_lookahead_analysis(params, bars_count=300, cutoffs=(0.7,))
    assert report["ok"] is False
    trade_diffs = [item for item in report["mismatches"] if isinstance(item.get("full"), dict)]
    assert trade_diffs
    assert any(item["full"]["funding"] != item["truncated"]["funding"] for item in trade_diffs)


def test_run_audit_fast_passes_and_reports_the_canaries(tmp_path: Path) -> None:
    report = audit.run_audit(mode="fast", root=tmp_path, write=True)
    assert report["ok"] is True, report["detail"]
    assert report["mode"] == "fast"
    assert report["lookahead"]["ok"] is True
    assert report["state"]["ok"] is True
    assert report["convergence"]["ok"] is True
    assert report["indicators"]["required_ok"] is True
    assert report["engine"]["ok"] is True
    assert report["engine"]["checked"] >= 1
    assert report["canaries"]["lookahead_caught"] is True
    assert report["canaries"]["recursive_caught"] is True
    assert report["canaries"]["engine_caught"] is True
    assert "engine:" in report["detail"]
    assert "canaries caught" in report["detail"]
    saved = audit.load_report(tmp_path)
    assert saved is not None and saved["ok"] is True
    assert (tmp_path / "config" / "strategy-audit.json").is_file()
    assert saved["version"] == report["version"]


def test_audit_cli_prints_the_report_and_writes_the_file(tmp_path: Path, capsys) -> None:
    assert audit.main(["run", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "strategy audit" in out
    assert "look-ahead:" in out
    assert "engine:" in out
    assert "canaries:" in out
    assert "engine caught=True" in out
    assert (tmp_path / "config" / "strategy-audit.json").is_file()
    assert audit.main(["show", "--root", str(tmp_path)]) == 0
    shown = capsys.readouterr().out
    assert "recursive:" in shown
    assert audit.main(["show", "--json", "--root", str(tmp_path)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert audit.main(["show", "--root", str(tmp_path / "missing")]) == 1
    assert "no saved report" in capsys.readouterr().out
    assert audit.main(["run", "--no-write", "--json", "--root", str(tmp_path / "other")]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["canaries"]["lookahead_caught"] is True
    assert data["canaries"]["engine_caught"] is True
    assert not (tmp_path / "other" / "config" / "strategy-audit.json").exists()


def test_load_shipped_params_reads_the_profile(tmp_path: Path) -> None:
    params = audit.load_shipped_params()
    assert params["channel"] == 30
    assert params["bbw_mode"] == "above"
    assert audit.load_shipped_params(tmp_path) == {}
    (tmp_path / "profiles" / "okx").mkdir(parents=True)
    (tmp_path / "profiles" / "okx" / "config.json").write_text(
        json.dumps({"strategy": {"params": {"channel": 12}}}), encoding="utf-8"
    )
    assert audit.load_shipped_params(tmp_path) == {"channel": 12}


def test_the_committed_audit_report_is_valid() -> None:
    report = audit.load_report()
    assert report is not None, "config/strategy-audit.json is missing; run python -m server.strategy_audit run"
    assert report["ok"] is True, report.get("detail")
    assert report["version"] == audit.__version__
    assert report["lookahead"]["ok"] is True
    assert report["state"]["ok"] is True
    assert report["convergence"]["ok"] is True
    assert report["indicators"]["required_ok"] is True
    assert report["engine"]["ok"] is True
    assert report["engine"]["checked"] >= 1
    assert report["canaries"]["lookahead_caught"] is True
    assert report["canaries"]["recursive_caught"] is True
    assert report["canaries"]["engine_caught"] is True
    assert report["indicators"]["converged"] >= report["indicators"]["probes"] - 3
