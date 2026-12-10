"""The study promotion door, executable and applicable to startup.

Winning a backtest proves nothing. The four criteria come from
`docs/ESTUDIO-2026-11-24.md` and are applied with the same yardstick to all
configuration you want to operate:

- Out-of-sample PF > 1 with at least 100 out-of-sample operations;
- weighted cost < 0.25 R per operation (total fees / total risk);
- PF out of sample > 1 with the cost duplicated;
- PBO of the selection cycle of your universe <= 0.2;
- Cycle DSR >= 0.95 (Sharpe survives multiple attempts).

The PBO and DSR are not written here: they come out of `config/gates.json`, the same
file that the strategy engine reads, so that the same selection is not
measured with two rods.

And the evidence has to be of the strategy that is going to be operated: a backtest
about another strategy it says nothing about this one, no matter how well it scores.

    python -m server.promotion --config profiles/okx/config.json \
        --evidence bt.json --stress bt-2x.json --cycle cycle.json

Returns 1 if the configuration is not promoted. It is a decision, not a warning."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings

MIN_OOS_PF = 1.0
MIN_OOS_TRADES = 100
MAX_COST_R = 0.25
MAX_PBO = 0.20
MIN_DSR = 0.95


def _number(value: Any) -> float | None:
    """Number or None. Evidence with text should not knock down the door."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _instant(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


_TIMEFRAME = re.compile(r"_(1m|3m|5m|15m|30m|1h|2h|4h|6h|8h|12h|1d|1w)(?:_|\.|$)")


def _timeframe(dataset: Any) -> str:
    match = _TIMEFRAME.search(str(dataset or ""))
    return match.group(1) if match else ""


def _dataset_path(dataset: Any) -> str:
    """Route declared by an evidence or by the `inputs.dataset` block."""
    if isinstance(dataset, dict):
        dataset = dataset.get("path") or dataset.get("dataset") or ""
    return str(dataset or "").replace("\\", "/").lstrip("./").strip()


def _limits() -> dict[str, float]:
    """Shared contract selection thresholds (`config/gates.json`).

    The PBO and DSR are the same yardstick in the laboratory and at startup: if
    They write twice, they end up measuring differently. Send the file; the values
    of this module are the backup for when you are not there."""
    from . import gates

    try:
        research = gates.research_thresholds()
    except (OSError, ValueError):
        return {"max_pbo": MAX_PBO, "min_dsr": MIN_DSR}

    def pick(key: str, default: float) -> float:
        value = _number(research.get(key))
        return default if value is None else value

    return {"max_pbo": pick("max_pbo", MAX_PBO), "min_dsr": pick("min_dsr", MIN_DSR)}


def _check(name: str, value: Any, threshold: str, passed: bool, reason: str) -> dict[str, Any]:
    return {
        "name": name,
        "value": value,
        "threshold": threshold,
        "pass": bool(passed),
        "reason": "" if passed else reason,
    }


def _oos(evidence: dict[str, Any]) -> dict[str, Any]:
    return (evidence.get("split") or {}).get("out_of_sample") or {}


def _stress_from_cycle(cycle: dict[str, Any] | None) -> dict[str, Any] | None:
    """The 2x stress that the cycle already measured, with the form of the separate file.

    The loop saves one entry per configuration. If the candidate declares that
    operates profile (`candidate`), the door uses that; If not, use the one he
    own cycle selects (`stress.selected`). So stress cannot remain
    in a variant different from that of the profile when the cycle already declares it. The
    promotion does not need a second run with duplicate costs. The scope
    It is the complete cycle, not the OOS section of the file: its form is reused
    so as not to duplicate the door contract."""
    block = (cycle or {}).get("stress")
    if not isinstance(block, dict):
        return None
    configs = block.get("configs")
    if not isinstance(configs, list) or not configs:
        return None
    selected = str((cycle or {}).get("candidate") or "").strip() or block.get(
        "selected"
    )
    chosen = next(
        (
            item
            for item in configs
            if isinstance(item, dict) and item.get("name") == selected
        ),
        None,
    )
    if chosen is None:
        return None
    return {
        "split": {
            "out_of_sample": {
                "profit_factor": chosen.get("pf_net"),
                "trades": chosen.get("trades"),
                "expectancy_r": chosen.get("exp_r"),
            }
        },
        "multiplier": block.get("multiplier"),
        "source": "cycle",
    }


def _execution_model(block: Any) -> dict[str, float] | None:
    """Commission and tick_value of an execution model, if complete."""
    if not isinstance(block, dict):
        return None
    commission = _number(block.get("commission_per_unit_side"))
    tick_value = _number(block.get("tick_value"))
    if commission is None or tick_value is None:
        return None
    if commission <= 0 or tick_value <= 0:
        return None
    return {"commission": commission, "tick_value": tick_value}


def _reprice_cost(
    cost: float, declared: dict[str, float], model: dict[str, float]
) -> float:
    """Reexpresses a cost in R with the profile execution model."""
    return cost * (model["commission"] / model["tick_value"]) / (
        declared["commission"] / declared["tick_value"]
    )


def daily_cap_rejections(rejections: Any) -> int:
    """Signals rejected by the daily trading limit.

    Not to be confused with `trades_at_cap`/`cap_rate`: these count operations whose
    **size** touched `max_units_per_trade`, not days sold out
    `max_trades_per_day`. The daily limit is seen in the rejection
    `max_trades_reached`."""
    if not isinstance(rejections, dict):
        return 0
    value = rejections.get("max_trades_reached", 0)
    return int(value) if isinstance(value, (int, float)) else 0


def cost_metrics(
    trades: list[Any],
    execution: dict[str, Any] | None,
    budget: float | None = None,
    max_units: int | None = None,
) -> dict[str, Any]:
    """Cost in R with the real risk of each operation.

    `cost_per_trade_r` is the **weighted** (`total fees / total risk`),
    comparable with the nominal (`fees / operaciones / presupuesto`). The **simple**
    (`average fees/risk per trade`) is kept separately as a distribution
    (median, p90, p99, tail >1R), not as approval metric: mix the
    average per trade with a weighted nominal gives a misleading factor."""
    empty = {
        "trades": 0,
        "avg_risk_per_trade": None,
        "avg_stop_ticks": None,
        "cost_per_trade_r": None,
        "cost_per_trade_r_weighted": None,
        "cost_per_trade_r_simple": None,
        "cost_per_trade_r_median": None,
        "cost_per_trade_r_p90": None,
        "cost_per_trade_r_p99": None,
        "cost_above_1r": 0,
        "cost_above_1r_rate": None,
        "cost_min": None,
        "cost_max": None,
        "cost_per_trade_r_nominal": None,
        "risk_budget_utilization": None,
        "trades_at_cap": 0,
        "trades_at_units_cap": 0,
        "cap_rate": None,
    }
    model = _execution_model(execution)
    if model is None:
        return empty
    raw_execution = execution if isinstance(execution, dict) else {}
    tick_size = _number(raw_execution.get("tick_size"))
    if tick_size is None or tick_size <= 0:
        return empty
    rows: list[tuple[float, float, float]] = []
    at_cap = 0
    for trade in trades:
        entry = _number(getattr(trade, "entry_price", None))
        stop = _number(getattr(trade, "stop_price", None))
        units = _number(getattr(trade, "units", None))
        fees = _number(getattr(trade, "fees", None))
        if entry is None or stop is None or units is None or fees is None:
            continue
        if units <= 0:
            continue
        stop_ticks = abs(entry - stop) / tick_size
        risk = stop_ticks * model["tick_value"] * units
        if risk <= 0:
            continue
        rows.append((risk, fees, stop_ticks))
        if max_units is not None and units >= max_units:
            at_cap += 1
    if not rows:
        return empty
    n = len(rows)
    total_risk = sum(risk for risk, _, _ in rows)
    total_fees = sum(fees for _, fees, _ in rows)
    costs = [fees / risk for risk, fees, _ in rows]
    ordered = sorted(costs)

    def percentile(fraction: float) -> float:
        position = fraction * (len(ordered) - 1)
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        weight = position - lower
        return ordered[lower] * (1 - weight) + ordered[upper] * weight

    weighted = total_fees / total_risk
    simple = sum(costs) / n
    above_one = sum(1 for cost in costs if cost > 1.0)
    return {
        "trades": n,
        "avg_risk_per_trade": total_risk / n,
        "avg_stop_ticks": sum(ticks for _, _, ticks in rows) / n,
        # Weighted: total fees / total risk. It is comparable to the
        # nominal (fees / operations / budget) and the one who uses the door.
        "cost_per_trade_r": weighted,
        "cost_per_trade_r_weighted": weighted,
        # Simple: average fees/risk per operation. It is a distribution,
        # not the approval metric.
        "cost_per_trade_r_simple": simple,
        "cost_per_trade_r_median": percentile(0.5),
        "cost_per_trade_r_p90": percentile(0.9),
        "cost_per_trade_r_p99": percentile(0.99),
        "cost_above_1r": above_one,
        "cost_above_1r_rate": above_one / n,
        "cost_min": ordered[0],
        "cost_max": ordered[-1],
        "cost_per_trade_r_nominal": (
            total_fees / n / budget if budget and budget > 0 else None
        ),
        "risk_budget_utilization": (
            total_risk / n / budget if budget and budget > 0 else None
        ),
        # The size touched `max_units_per_trade`. The daily limit is not measured here:
        # se ve en `diagnostics.rejections["max_trades_reached"]`.
        "trades_at_cap": at_cap,
        "trades_at_units_cap": at_cap,
        "cap_rate": at_cap / n,
    }


def _measured_cost(
    evidence: dict[str, Any], execution: dict[str, Any] | None
) -> tuple[float | None, str, str]:
    """Cost per operation in R, method used and reason if it cannot be measured.

    The real number is the **weighted** (`total fees / total risk`), which is
    the comparable with the nominal; the simple one is a distribution and is not used
    to approve. The cost in R of an operation is
    2·commission/(stop·tick_value). The number that brings the evidence was measured with
    the commission and tick_value of that run; if the profile operates with another
    model, that number is not valid. The average stop is recovered from the run
    implicit (commissions, operations and risk budget) and is recalculated
    with the profile model. Without declared model there is no number: evidence
    that does not say with what costs it was measured cannot approve the criterion, and without the
    profile model, the inherited number is also not accepted."""
    if execution is None:
        return None, "unknown", "no profile to trade: cost cannot be verified"
    model = _execution_model(execution)
    if model is None:
        return (
            None,
            "unknown",
            "the profile does not declare commission and tick_value: non-verifiable cost",
        )
    declared = _execution_model(evidence.get("execution"))
    if declared is None:
        return (
            None,
            "unknown",
            "the evidence does not declare its execution model: non-verifiable cost",
        )

    real_cost = _number(evidence.get("cost_per_trade_r_weighted"))
    if real_cost is None:
        real_cost = _number(evidence.get("cost_per_trade_r"))
    if str(evidence.get("cost_method") or "") == "real_risk":
        if str(evidence.get("cost_scope") or "") != "out_of_sample":
            return (
                None,
                "unknown",
                "the real cost does not declare the out-of-sample section: non-verifiable cost",
            )
        if real_cost is None or real_cost <= 0:
            return (
                None,
                "unknown",
                "the actual declared cost is not valid: unverifiable cost",
            )
        return _reprice_cost(real_cost, declared, model), "real_risk", ""

    avg_stop = _number(evidence.get("avg_stop_ticks"))
    if avg_stop is not None and avg_stop > 0:
        measured = 2 * declared["commission"] / (avg_stop * declared["tick_value"])
        return _reprice_cost(measured, declared, model), "avg_stop", ""

    # Compatibility with evidence prior to measurement with real risk.
    metrics = evidence.get("metrics") or {}
    trades = _number(metrics.get("trades"))
    fees = _number(metrics.get("fees"))
    budget = _number(evidence.get("risk_budget"))
    if not trades or not fees or not budget or trades <= 0 or fees <= 0 or budget <= 0:
        return (
            None,
            "unknown",
            "The evidence does not declare operations, commissions and budget:"
            "cost not verifiable",
        )
    stop_ticks = (
        2 * declared["commission"] * trades * budget / (fees * declared["tick_value"])
    )
    if stop_ticks <= 0:
        return (
            None,
            "unknown",
            "the implicit stop of the run is not valid: unverifiable cost",
        )
    return 2 * model["commission"] / (stop_ticks * model["tick_value"]), "nominal", ""


def cost_per_trade_r(
    evidence: dict[str, Any], execution: dict[str, Any] | None
) -> tuple[float | None, str]:
    """Cost per operation and reason; the method remains in `_measured_cost`."""
    cost, _method, reason = _measured_cost(evidence, execution)
    return cost, reason


def evaluate(
    evidence: dict[str, Any] | None,
    stress: dict[str, Any] | None = None,
    cycle: dict[str, Any] | None = None,
    strategy: dict[str, Any] | None = None,
    config_hash: str | None = None,
    execution: dict[str, Any] | None = None,
    research_hash: str | None = None,
    profile_hash: str | None = None,
    brakes: dict[str, Any] | None = None,
    require_holdout: bool = False,
    study_hash: str | None = None,
    strategy_hash: str | None = None,
    dataset_id: str | None = None,
    window: tuple[str, str] | None = None,
    holdout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    holdout_block: dict[str, Any] | None = None
    if require_holdout:
        from .holdout import verify_consumed

        evidence_for_holdout = evidence or {}
        if holdout is not None and "holdout" not in evidence_for_holdout:
            evidence_for_holdout = {**evidence_for_holdout, "holdout": holdout}
        try:
            verified = verify_consumed(
                evidence_for_holdout,
                dataset_id=dataset_id,
                study_hash=study_hash,
                strategy_hash=strategy_hash,
                window=window,
            )
            holdout_block = verified.get("block")
            reasons = verified.get("reasons") or []
            for name, item in verified["checks"].items():
                checks.append(
                    _check(
                        name,
                        (holdout_block or {}).get(name, (holdout_block or {}).get("state")),
                        "CONSUMED and valid attestation",
                        bool(item["pass"]),
                        str(item["reason"] or (reasons[0] if reasons else "invalid holdout")),
                    )
                )
        except Exception as error:  # ledger roto o bloque ilegible: fail closed
            reason = f"could not verify the holdout: {error}"
            for name in (
                "holdout_consumed",
                "holdout_atestacion",
                "holdout_identidad",
                "holdout_ventana",
                "holdout_unico",
                "holdout_sin_incidentes",
            ):
                checks.append(_check(name, None, "CONSUMED and valid attestation", False, reason))
    if execution is None and config_hash:
        # Hash gate can use the model that declares the evidence;
        # Without hash, the profile that will operate is still mandatory.
        execution = (evidence or {}).get("execution")

    metrics = (evidence or {}).get("metrics") or {}
    split = (evidence or {}).get("split") or {}
    last_ts = str(metrics.get("last_ts") or "")
    cut_at = str(split.get("at") or "")
    last = _instant(last_ts)
    cut = _instant(cut_at)
    if last is not None and cut is not None:
        checks.append(
            _check(
                "complete_run_until_the_cut",
                last_ts,
                f"≥ {cut_at}",
                last >= cut,
                f"the run ended at {last_ts}, before the cut at {cut_at}: "
                "there is no out-of-sample period",
            )
        )

    oos = _oos(evidence or {})
    pf = oos.get("profit_factor")
    trades = oos.get("trades")
    checks.append(
        _check(
            "pf_fuera_de_muestra",
            pf,
            f"> {MIN_OOS_PF}",
            (pf_value := _number(pf)) is not None and pf_value > MIN_OOS_PF,
            "no PF out of sample, or below 1",
        )
    )
    checks.append(
        _check(
            "operaciones_fuera_de_muestra",
            trades,
            f">= {MIN_OOS_TRADES}",
            (trades_value := _number(trades)) is not None
            and trades_value >= MIN_OOS_TRADES,
            "out-of-sample sample insuficiente",
        )
    )

    evidence_doc = evidence or {}
    cost, cost_method, cost_reason = _measured_cost(evidence_doc, execution)
    if cost_reason:
        cost_failure = cost_reason
    elif cost is not None:
        kind = {
            "real_risk": "weighted",
            "avg_stop": "estimated from the average stop",
            "nominal": "nominal",
        }.get(cost_method, cost_method)
        cost_failure = f"cost {kind} {cost:.3f} R >= {MAX_COST_R:g} R"
    else:
                    cost_failure = "no measured cost"
    cost_check = _check(
        "coste_por_operacion",
        cost,
        f"< {MAX_COST_R} R",
        (cost_value := _number(cost)) is not None and cost_value < MAX_COST_R,
        cost_failure,
    )
    cost_check["method"] = cost_method
    cost_check["metric"] = "weighted" if cost_method == "real_risk" else cost_method
    cost_check["simple"] = _number(evidence_doc.get("cost_per_trade_r_simple"))
    cost_check["scope"] = evidence_doc.get("cost_scope")
    checks.append(cost_check)

    cycle_stress = _stress_from_cycle(cycle)
    stress_source = (
        "cycle"
        if cycle_stress is not None
        else ("file" if stress is not None else None)
    )
    if cycle_stress is not None:
        stress = cycle_stress
    stressed_oos = _oos(stress or {})
    stressed_pf = stressed_oos.get("profit_factor")
    stressed_value = _number(stressed_pf)
    stress_reason = "the run is missing with double cost"
    if stressed_value is not None:
        where = " (cycle)" if stress_source == "cycle" else ""
        stress_reason = f"PF with doubled cost{where} {stressed_value:g} ≤ 1"
    stress_check = _check(
        "pf_con_coste_duplicado",
        stressed_pf,
        f"> {MIN_OOS_PF}",
        stressed_value is not None and stressed_value > MIN_OOS_PF,
        stress_reason,
    )
    stress_check["source"] = stress_source
    stress_check["scope"] = stress_source or "ninguno"
    stress_check["multiplier"] = (stress or {}).get("multiplier")
    checks.append(stress_check)

    pbo = ((cycle or {}).get("pbo") or {}).get("pbo")
    evidence_tf = str((evidence or {}).get("timeframe") or "") or _timeframe((evidence or {}).get("dataset"))
    cycle_tfs = {
        str(item.get("timeframe"))
        for item in ((cycle or {}).get("universe") or [])
        if isinstance(item, dict) and item.get("timeframe")
    }
    if (cycle or {}).get("timeframe"):
        cycle_tfs.add(str((cycle or {}).get("timeframe")))
    limits = _limits()
    max_pbo = limits["max_pbo"]
    min_dsr = limits["min_dsr"]
    comparable = True
    pbo_value = _number(pbo)
    pbo_reason = "no selection cycle, or the universe is indistinguishable from noise"
    if not evidence_tf:
        comparable = False
        pbo_reason = (
            "evidence does not declare a dataset: cannot verify PBO framework"
        )
    elif not cycle_tfs:
        comparable = False
        pbo_reason = "loop does not declare framework: cannot verify PBO"
    elif evidence_tf not in cycle_tfs:
        comparable = False
        pbo_reason = (
            f"the cycle measures {'/'.join(sorted(cycle_tfs))}, not {evidence_tf}: "
            "PBO not comparable"
        )
    elif pbo_value is None:
        pbo_reason = "cycle does not declare PBO: selection cannot be measured"
    elif pbo_value > max_pbo:
        pbo_reason = (
            f"PBO {pbo_value:.3f} > {max_pbo:g}: the best in the universe does not"
            " differ from the median"
        )
    checks.append(
        _check(
            "pbo_del_ciclo",
            pbo,
            f"<= {max_pbo:g}",
            comparable and pbo_value is not None and pbo_value <= max_pbo,
            pbo_reason,
        )
    )

    # The PBO tells if the selection is noise; the DSR says if the Sharpe that the
    # sostiene sobrevive a haber probado muchas configuraciones. Faltaba: el
    # cycle measured it and the door did not look at it.
    dsr_block = (cycle or {}).get("dsr")
    dsr = dsr_block.get("dsr") if isinstance(dsr_block, dict) else None
    dsr_value = _number(dsr)
    if not comparable:
        dsr_reason = "no comparable cycle: DSR not verifiable"
    elif dsr_value is None:
        dsr_reason = "loop does not declare DSR: cannot measure selection"
    else:
        dsr_reason = (
            f"DSR {dsr_value:.3f} < {min_dsr:g}: the Sharpe does not survive the"
            "selection attempts"
        )
    checks.append(
        _check(
            "dsr_del_ciclo",
            dsr,
            f">= {min_dsr:g}",
            comparable and dsr_value is not None and dsr_value >= min_dsr,
            dsr_reason,
        )
    )

    expected_id = str((strategy or {}).get("id") or "")
    expected_version = str((strategy or {}).get("version") or "")
    if expected_id:
        found = (evidence or {}).get("strategy") or {}
        found_id = str(found.get("id") or "")
        found_version = str(found.get("version") or "")
        matches = found_id == expected_id and (
            not expected_version or found_version == expected_version
        )
        expected = f"{expected_id}@{expected_version or '?'}"
        # First the provenance: if the evidence is from another strategy, the
        # Other criteria say nothing about this configuration.
        checks.insert(
            0,
            _check(
                "evidence_of_strategy",
                f"{found_id or '?'}@{found_version or '?'}",
                expected,
                matches,
                f"the evidence is {found_id or '?'}@{found_version or '?'}, "
                f"not from {expected}",
            )
        )

        # The evidence may be of the correct strategy and the cycle measure another
        # implementation or other source. Without this check, the PBO/DSR of a
        # foreign artifact sneaks into the profile verdict.
        cycle_provenance = isinstance(cycle, dict) and any(
            key in cycle for key in ("strategy", "candidate", "inputs")
        )
        if research_hash or profile_hash or cycle_provenance:
            cycle_strategy = (cycle or {}).get("strategy") or {}
            cycle_strategy_id = str(cycle_strategy.get("id") or "")
            cycle_strategy_version = str(cycle_strategy.get("version") or "")
            cycle_matches = cycle_strategy_id == expected_id and (
                not expected_version or cycle_strategy_version == expected_version
            )
            checks.append(
                _check(
                    "strategy_cycle",
                    f"{cycle_strategy_id or '?'}@"
                    f"{cycle_strategy_version or '?'}",
                    expected,
                    cycle_matches,
                    "the cycle does not declare the profile strategy"
                    if not cycle_strategy_id
                    else f"the cycle measures {cycle_strategy_id}@"
                    f"{cycle_strategy_version or '?'}, no {expected}",
                )
            )

            evidence_dataset = _dataset_path((evidence or {}).get("dataset"))
            cycle_dataset = _dataset_path(
                (((cycle or {}).get("inputs") or {}).get("dataset"))
            )
            evidence_digest = str(
                (evidence or {}).get("dataset_id")
                or (evidence or {}).get("dataset_sha256")
                or ""
            )
            cycle_dataset_block = (
                ((cycle or {}).get("inputs") or {}).get("dataset") or {}
            )
            cycle_digest = str(
                cycle_dataset_block.get("dataset_id")
                or cycle_dataset_block.get("sha256")
                or ""
            )
            dataset_matches = (
                bool(evidence_dataset) and evidence_dataset == cycle_dataset
            )
            if evidence_digest and cycle_digest:
                dataset_matches = dataset_matches and evidence_digest == cycle_digest
            checks.append(
                _check(
                    "ciclo_del_dataset",
                    cycle_dataset or "?",
                    evidence_dataset or "?",
                    dataset_matches,
                    "the loop does not declare dataset"
                    if not cycle_dataset
                    else f"the cycle measures {cycle_dataset}, not {evidence_dataset}",
                )
            )

            candidate = str((cycle or {}).get("candidate") or "").strip()
            names = {
                str(item.get("name"))
                for item in ((cycle or {}).get("universe") or [])
                if isinstance(item, dict) and item.get("name")
            }
            candidate_matches = bool(candidate) and (not names or candidate in names)
            checks.append(
                _check(
                    "ciclo_declarar_candidato",
                    candidate or "?",
                    "a candidate from the universe",
                    candidate_matches,
                    "the cycle does not declare the profile candidate"
                    if not candidate
                    else f"{candidate}does not belong to the universe of the cycle",
                )
            )

    expected_hash = str(config_hash or "")
    expected_research = str(research_hash or "")
    if expected_research:
        found_research = str((evidence or {}).get("research_hash") or "")
        found_hash = str((evidence or {}).get("config_hash") or "")
        if found_research:
            matches = found_research == expected_research
            detail = (
                f"The evidence was measured with another research setup:"
                f"{found_research}, no {expected_research}"
            )
            found_value, expected_value = found_research, expected_research
        else:
            # Pre-track evidence: compares as
            # before instead of accepting it without checking anything.
            matches = bool(expected_hash) and found_hash == expected_hash
            detail = (
                "The evidence is prior to the separation of footprints and declares"
                f"{found_hash or 'no hash'}, no {expected_hash or expected_research}"
            )
            found_value = found_hash or "?"
            expected_value = expected_hash or expected_research
        checks.append(
            _check(
                "evidencia_de_la_configuracion",
                found_value,
                expected_value,
                matches,
                detail,
            )
        )
    elif expected_hash:
        found_hash = str((evidence or {}).get("config_hash") or "")
        checks.append(
            _check(
                "evidencia_de_la_configuracion",
                found_hash or "?",
                expected_hash,
                found_hash == expected_hash,
                f"the evidence states {found_hash or 'no hash'}, not "
                f"{expected_hash}: it was measured with another configuration",
            )
        )

    failed = [check for check in checks if not check["pass"]]
    reason = failed[0]["reason"] if failed else ""
    if (
        failed
        and failed[0]["name"] == "pf_fuera_de_muestra"
        and any(check["name"] == "operaciones_fuera_de_muestra" for check in failed)
    ):
        trades_value = _number(trades)
        if trades_value is not None:
            reason = (
                "out-of-sample sample insuficiente: "
                f"{trades_value:g} < {MIN_OOS_TRADES}"
            )
    found = (evidence or {}).get("strategy") or {}
    return {
        "passed": not failed,
        "checks": checks,
        "reason": reason,
        "failed": [check["name"] for check in failed],
        # It is published next to PBO/DSR, but it is not a gate: it measures whether the inputs
        # of the candidate beat random entries with the same risk.
        "random_entries": (cycle or {}).get("random_entries"),
        # Which run does the verdict come from: without this, a criteria table cannot
        # tells whether the good strategy, time frame, or sample was measured.
        "source": {
            "strategy": f"{found.get('id') or '?'}@{found.get('version') or '?'}",
            "dataset": (evidence or {}).get("dataset"),
            "split_at": ((evidence or {}).get("split") or {}).get("at"),
            "oos_trades": trades,
            # What brakes was it measured with, not the ones the profile operates with now: the
            # door requires the investigation fingerprint, but leaves a record of the
            # measurement profile so that the difference is not invisible.
            "research_hash": (evidence or {}).get("research_hash"),
            "profile_hash": (evidence or {}).get("profile_hash"),
            "brakes": (evidence or {}).get("brakes"),
            "profile_hash_current": profile_hash,
            "brakes_current": brakes,
            "cycle_strategy": (cycle or {}).get("strategy"),
            "cycle_dataset": (
                ((cycle or {}).get("inputs") or {}).get("dataset")
            ),
            "cycle_candidate": (cycle or {}).get("candidate"),
        },
        "holdout": (
            {
                "state": (holdout_block or {}).get("state"),
                "attestation": (holdout_block or {}).get("attestation_sha256"),
                "consumed_at": (holdout_block or {}).get("consumed_at"),
                "checks": {
                    check["name"]: check["pass"]
                    for check in checks
                    if check["name"].startswith("holdout_")
                },
            }
            if require_holdout
            else None
        ),
    }


def load(path: str | Path | None) -> dict[str, Any] | None:
    if not path:
        return None
    target = Path(path)
    if not target.is_file():
        return None
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return document if isinstance(document, dict) else None


def evaluate_paths(
    evidence_path: str | None,
    stress_path: str | None,
    cycle_path: str | None,
    strategy: dict[str, Any] | None = None,
    config_hash: str | None = None,
    execution: dict[str, Any] | None = None,
    research_hash: str | None = None,
    profile_hash: str | None = None,
    brakes: dict[str, Any] | None = None,
    require_holdout: bool = False,
    study_hash: str | None = None,
    strategy_hash: str | None = None,
    dataset_id: str | None = None,
    window: tuple[str, str] | None = None,
    holdout: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return evaluate(
        load(evidence_path),
        load(stress_path),
        load(cycle_path),
        strategy,
        config_hash,
        execution,
        research_hash,
        profile_hash,
        brakes,
        require_holdout=require_holdout,
        study_hash=study_hash,
        strategy_hash=strategy_hash,
        dataset_id=dataset_id,
        window=window,
        holdout=holdout,
    )


def execution_model(settings: Settings) -> dict[str, float] | None:
    """Execution model of the profile's primary instrument."""
    primary = next(
        (
            item
            for item in settings.instruments.items
            if item.symbol == settings.instruments.primary
        ),
        None,
    )
    if primary is None:
        return None
    return {
        "commission_per_unit_side": settings.execution.commission_per_unit_side,
        "tick_size": primary.tick_size,
        "tick_value": primary.tick_value,
    }


def effective_settings_and_verdict(
    settings: Settings,
    config_hash: str | None = None,
) -> tuple[Settings, dict[str, Any] | None]:
    """Configuration that the engine should use and the verdict that explains it.

    The reduction due to lack of promotion is a starting decision: it cannot
    be written to `risk_per_trade_pct` because the next save would take it
    as configured value and it would reduce it again. The file preserves the value
    which the operator chose; the engine receives an effective copy.

    Returns the verdict so that the boot can record the reason
    without re-evaluating the evidence. If the door is off, the verdict
    is `None`; if it passes or the mode is `block`, the configuration returns intact."""
    if not settings.promotion.required:
        return settings, None
    from .backtest import profile_fingerprint, research_fingerprint, risk_brakes

    execution = execution_model(settings)
    from .holdout import holdout_config, strategy_payload
    from .confirmatory import canonical_hash
    from .strategy.registry import resolve_strategy

    require_holdout = settings.promotion.required and settings.promotion.require_holdout
    if require_holdout:
        study_strategy = resolve_strategy(settings.strategy.id, settings.strategy.params)
        study_hash = canonical_hash(holdout_config(settings))
        strategy_hash = canonical_hash(strategy_payload(study_strategy))
    else:
        study_hash = None
        strategy_hash = None
    verdict = evaluate_paths(
        settings.promotion.evidence,
        settings.promotion.stress_evidence,
        settings.promotion.cycle,
        {"id": settings.strategy.id, "version": settings.strategy.version},
        config_hash=config_hash,
        execution=execution,
        research_hash=research_fingerprint(settings),
        profile_hash=profile_fingerprint(settings),
        brakes=risk_brakes(settings),
        require_holdout=require_holdout,
        study_hash=study_hash,
        strategy_hash=strategy_hash,
    )
    if verdict["passed"] or settings.promotion.mode != "reduce":
        return settings, verdict
    effective = settings.model_copy(deep=True)
    effective.risk.risk_per_trade_pct = round(
        settings.risk.risk_per_trade_pct * settings.promotion.size_factor, 4
    )
    return effective, verdict


def effective_settings(settings: Settings) -> Settings:
    """Shortcut for those who only need the effective configuration."""
    return effective_settings_and_verdict(settings)[0]


def _shown(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def render(verdict: dict[str, Any]) -> str:
    source = verdict.get("source") or {}
    parts = [
        str(part)
        for part in (
            source.get("strategy"),
            source.get("dataset"),
            f"corte {source['split_at']}" if source.get("split_at") else None,
            f"{source['oos_trades']} ops OOS" if source.get("oos_trades") is not None else None,
        )
        if part
    ]
    lines: list[str] = [f"evidence: {' · '.join(parts)}", ""] if parts else []
    lines.append(f"{'criterio':<26} {'valor':>10} {'umbral':>14}  pasa")
    for check in verdict["checks"]:
        shown = _shown(check["value"])
        if check["name"] == "pbo_del_ciclo" and any(
            marker in check["reason"]
            for marker in ("not comparable", "no declara", "it can't be done")
        ):
            shown = "—"
        lines.append(
            f"{check['name']:<26} {shown:>10} "
            f"{check['threshold']:>14}  {'si' if check['pass'] else 'NO'}"
        )
    random = verdict.get("random_entries") or {}
    if random.get("available"):
        lines.append("")
        lines.append(
            "entradas aleatorias "
            f"{random.get('config') or '':<26} "
            f"PF real {_shown(random.get('actual_pf'))} vs "
            f"mediana {_shown(random.get('random_pf_median'))} "
            f"(p={_shown(random.get('p_value'))}, n={random.get('trades')})"
        )
        lines.append(
            "  rango aleatorio "
            f"{_shown(random.get('random_pf_p05'))}..{_shown(random.get('random_pf_p95'))} "
            f"· percentil {_shown(random.get('percentile'))}"
        )
    lines.append("")
    lines.append("promovida" if verdict["passed"] else f"no promovida: {verdict['reason']}")
    failed = [check for check in verdict["checks"] if not check["pass"]]
    if failed:
        lines.append("motivos:")
        for check in failed:
            lines.append(f"  · {check['name']}: {check['reason']}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Promotion rule before trading")
    parser.add_argument("--evidence", required=True, help="backtest with split IS/OOS")
    parser.add_argument(
        "--stress",
        default=None,
        help="backtest with duplicate cost; the cycle with stress takes priority",
    )
    parser.add_argument("--cycle", default=None, help="selection cycle (PBO)")
    parser.add_argument(
        "--strategy",
        default=None,
        help="id@version that should have produced the evidence; Without this, the origin cannot be verified.",
    )
    parser.add_argument(
        "--config",
        required=True,
        help="profile with which you are going to operate; the cost is recalculated with its execution",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if not Path(args.evidence).is_file():
        print(f"there is no evidence in{args.evidence}", flush=True)
        return 1

    expected = None
    if args.strategy:
        identifier, _, version = args.strategy.partition("@")
        expected = {"id": identifier, "version": version or None}
    profile_path = Path(args.config)
    if not profile_path.is_file():
        print(f"there is no profile in{args.config}", flush=True)
        return 1
    try:
        profile = Settings.model_validate(
            json.loads(profile_path.read_text(encoding="utf-8"))
        )
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"invalid profile in{args.config}: {error}", flush=True)
        return 1
    execution = execution_model(profile)
    from .backtest import config_fingerprint
    from .confirmatory import canonical_hash
    from .holdout import holdout_config, strategy_payload
    from .strategy.registry import resolve_strategy

    config_hash = config_fingerprint(profile)
    require_holdout = profile.promotion.required and profile.promotion.require_holdout
    if require_holdout:
        study_strategy = resolve_strategy(profile.strategy.id, profile.strategy.params)
        study_hash = canonical_hash(holdout_config(profile))
        strategy_hash = canonical_hash(strategy_payload(study_strategy))
    else:
        study_hash = None
        strategy_hash = None
    verdict = evaluate_paths(
        args.evidence,
        args.stress,
        args.cycle,
        expected,
        config_hash=config_hash,
        execution=execution,
        require_holdout=require_holdout,
        study_hash=study_hash,
        strategy_hash=strategy_hash,
    )
    if args.json:
        print(json.dumps(verdict, indent=2, ensure_ascii=False))
    else:
        print(render(verdict))
    if verdict["passed"]:
        return 0
    if any(name.startswith("holdout_") for name in verdict["failed"]):
        return 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
