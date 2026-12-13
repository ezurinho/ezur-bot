import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { PromotionCard, gateLabel, gateSummary } from "../components/PromotionCard";
import type { Promotion } from "../types";

function promotion(overrides: Partial<Promotion> = {}): Promotion {
  return {
    required: true,
    passed: false,
    reason: "two gates failed",
    mode: "reduce",
    size_factor: 0.25,
    configured_risk_pct: 0.25,
    effective_risk_pct: 0.0625,
    pbo: 0.31,
    pbo_threshold: "> 0.20",
    dsr: 0.71,
    dsr_threshold: "< 0.95",
    candidate: "candidate-a",
    stress_candidate: null,
    config_hash: null,
    wfa_oos_trades: 120,
    wfa_folds: 4,
    wfa_pf: 1.12,
    stress_pf: null,
    blocking_gate: "wfa_pf_minimo",
    blocking_detail: "the out-of-sample PF is under the floor",
    blocking_value: 1.12,
    blocking_threshold: "> 1.20",
    checks: [
      { name: "pbo_del_ciclo", passed: true, value: 0.31, threshold: "< 0.35", reason: null },
      {
        name: "wfa_pf_minimo",
        passed: false,
        value: 1.12,
        threshold: "> 1.20",
        reason: "the out-of-sample PF is under the floor",
      },
      {
        name: "coste_por_operacion",
        passed: false,
        value: 0.9,
        threshold: "< 0.8",
        reason: "each trade costs more than it returns",
      },
    ],
    cycle_path: "cycles/a.json",
    cycle_generated_at: "2026-12-01T10:00:00Z",
    cycle_id: "a",
    ...overrides,
  };
}

describe("promotion gate labels", () => {
  it("names a gate this build knows", () => {
    expect(gateLabel("pbo_del_ciclo")).toBe("Cycle PBO");
  });

  it("keeps the word breaks of a gate the table does not know", () => {
    // The fallback used to remove the underscores and return `wfapfminimo`.
    expect(gateLabel("wfa_pf_minimo")).toBe("wfa pf minimo");
  });

  it("only counts a summary when a gate is red", () => {
    expect(gateSummary(2, 5)).toBe("2 of 5 gates in red");
    expect(gateSummary(0, 5)).toBeNull();
    expect(gateSummary(1, 0)).toBeNull();
  });
});

describe("promotion card", () => {
  it("shows how many gates are red and the rest of the compact list", () => {
    render(<PromotionCard promotion={promotion()} compact />);

    expect(screen.getByText("2 of 3 gates in red")).toBeInTheDocument();
    expect(screen.getByText(/wfa pf minimo/)).toBeInTheDocument();
    expect(screen.getByText("1 more in red")).toBeInTheDocument();
  });

  it("does not add a red summary to a promoted cycle", () => {
    render(
      <PromotionCard
        promotion={promotion({
          passed: true,
          checks: [{ name: "pbo_del_ciclo", passed: true, value: 0.1, threshold: null, reason: null }],
        })}
        compact
      />,
    );

    expect(screen.queryByText(/gates in red/)).not.toBeInTheDocument();
  });
});
