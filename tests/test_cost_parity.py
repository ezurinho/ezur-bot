"""The door measures the cost with the execution of the profile that will operate.

On 11/24 the evidence declared 0.0375 R per operation and the paper paid 0.26 R:
The door approved the criterion with the commission of another run. These tests
fix the correction, the parity with the **weighted** cost (total fees /
total risk), the divergence limit and the rejection of the inherited cost when
profile is missing. The simple cost remains as a distribution, not as comparable."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from server.promotion import cost_per_trade_r, evaluate

RESEARCH_EXECUTION = {
    "commission_per_unit_side": 25.2279,
    "tick_size": 0.01,
    "tick_value": 0.01,
}
PROFILE_EXECUTION = {
    "commission_per_unit_side": 0.049,
    "tick_size": 0.01,
    "tick_value": 1e-05,
}
EVIDENCE = {
    "strategy": {"id": "reference", "version": "0.1.0"},
    "dataset": "data/BTC_1m_2025.csv",
    "split": {"out_of_sample": {"trades": 0, "profit_factor": 0.0}},
    "metrics": {"trades": 234, "fees": 2195.788},
    "risk_budget": 250.0,
    "execution": RESEARCH_EXECUTION,
    "cost_per_trade_r": 0.0375348376068376,
}
# A real paper trade: 160 units, stop at $370.22 and $15.68 commission.
PAPER_UNITS = 160
PAPER_STOP_TICKS = 37022
PAPER_FEES = 0.049 * PAPER_UNITS * 2
PAPER_RISK = PAPER_UNITS * 1e-05 * PAPER_STOP_TICKS
# Aggregate of the 13 closed operations of the paper (breakdown 11/24):
# weighted = total fees / total risk; simple = average per operation.
PAPER_TRADES = 13
PAPER_WEIGHTED_COST = 0.3163128017
PAPER_SIMPLE_COST = 0.3318228842


def test_el_coste_de_un_trade_es_un_punto_de_la_distribucion():
    single = PAPER_FEES / PAPER_RISK
    assert single == pytest.approx(0.2647, rel=1e-3)
    # A single trade is not the paper aggregate: it is not used for parity.
    assert single != pytest.approx(PAPER_WEIGHTED_COST)


def test_la_puerta_recalcula_el_coste_con_la_ejecucion_del_perfil():
    cost, reason = cost_per_trade_r(EVIDENCE, PROFILE_EXECUTION)

    assert reason == ""
    assert cost == pytest.approx(0.0729, rel=5e-3)
    assert cost != pytest.approx(EVIDENCE["cost_per_trade_r"])

    check = next(
        item
        for item in evaluate(EVIDENCE, execution=PROFILE_EXECUTION)["checks"]
        if item["name"] == "coste_por_operacion"
    )
    assert check["value"] == pytest.approx(cost)
    assert check["pass"] is True


def test_sin_modelo_de_ejecucion_el_coste_no_es_verificable():
    incomplete = {key: value for key, value in EVIDENCE.items() if key != "execution"}
    cost, reason = cost_per_trade_r(incomplete, PROFILE_EXECUTION)

    assert cost is None
    assert "does not declare its execution model" in reason

    check = next(
        item
        for item in evaluate(incomplete, execution=PROFILE_EXECUTION)["checks"]
        if item["name"] == "coste_por_operacion"
    )
    assert check["pass"] is False


def test_without_profile_the_inherited_cost_cannot_be_verified():
    cost, reason = cost_per_trade_r(EVIDENCE, None)

    assert cost is None
    assert "profile" in reason

    check = next(
        item for item in evaluate(EVIDENCE)["checks"] if item["name"] == "coste_por_operacion"
    )
    assert check["pass"] is False


def _model_cost(execution):
    return 2 * execution["commission_per_unit_side"] / execution["tick_value"]


def test_el_coste_por_unidad_de_stop_no_diverge_mas_de_dos_veces():
    research = _model_cost(RESEARCH_EXECUTION)
    profile = _model_cost(PROFILE_EXECUTION)

    assert max(research, profile) / min(research, profile) <= 2


# Run generated with config/okx-paper-regime.json on data/BTC_1m_2025.csv:
# stop limit 40,000 ticks, commission 0.049 and tick_value 1e-5, cut-off 2026-01-01.
EVIDENCE_PAPER_REGIME = (
    Path(__file__).resolve().parents[1]
    / "data/research/promotion/reference-1m-paper-regime.json"
)


def test_el_paper_y_la_evidencia_no_divergen_mas_de_dos_veces():
    if not EVIDENCE_PAPER_REGIME.is_file():
        pytest.fail(
            "falta the evidence de paridad: "
            "data/research/promotion/reference-1m-paper-regime.json"
        )
    evidence = json.loads(EVIDENCE_PAPER_REGIME.read_text(encoding="utf-8"))
    execution = evidence["execution"]
    assert execution["commission_per_unit_side"] == pytest.approx(
        PROFILE_EXECUTION["commission_per_unit_side"]
    )
    assert execution["tick_value"] == pytest.approx(PROFILE_EXECUTION["tick_value"])
    # Without a budget the implicit stop cannot be reconstructed; with less than
    # 100 operations out of sample the run does not serve as evidence.
    assert evidence["risk_budget"] > 0
    assert evidence["split"]["out_of_sample"]["trades"] >= 100

    research, reason = cost_per_trade_r(evidence, PROFILE_EXECUTION)
    assert reason == ""
    # The correct comparable is the weighted one of the 13 operations of the paper
    # (0.3163 R), not the 0.2647 R of a single trade. The simple one (0.3318 R) remains
    # as a distribution and is not used here. The 2× threshold is not touched.
    paper = PAPER_WEIGHTED_COST
    ratio = max(paper, research) / min(paper, research)

    assert ratio <= 2, (
        f"the weighted divergence is{ratio:.2f}×; falta evidencia de research "
        "in the paper stop regime"
    )
