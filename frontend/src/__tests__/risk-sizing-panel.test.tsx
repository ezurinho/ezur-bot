import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { RiskSizingSummary } from "../api";
import {
  MIN_RISK_SAMPLE,
  RiskSizingPanel,
  riskCells,
  riskChance,
  riskDrawdown,
  riskLevelRows,
  riskMultiple,
  riskPct,
  riskR,
  riskVerdict,
} from "../components/RiskSizingPanel";

function summary(overrides: Partial<RiskSizingSummary> = {}): RiskSizingSummary {
  return {
    trades: 0,
    measured: 0,
    unmeasured: 0,
    wins: 0,
    losses: 0,
    flats: 0,
    initial_capital: 25000,
    current_risk_pct: 1,
    win_rate: null,
    loss_rate: null,
    avg_win_r: null,
    avg_loss_r: null,
    payoff: null,
    expectancy_r: null,
    kelly_pct: null,
    half_kelly_pct: null,
    quarter_kelly_pct: null,
    levels: [],
    runs: 500,
    horizon: 100,
    ruin_pct: 20,
    seed: 1,
    ready: false,
    small_sample: true,
    method: "bootstrap-fixed-fraction",
    note: "resamples the closed book as R multiples: a stress map, not a forecast",
    ...overrides,
  };
}

function level(risk_pct: number, overrides: Partial<RiskSizingSummary["levels"][number]> = {}) {
  return {
    risk_pct,
    ruin_probability: 0.02,
    loss_probability: 0.3,
    median_final_multiple: 1.25,
    p05_final_multiple: 0.82,
    p95_final_multiple: 1.9,
    median_max_drawdown_pct: 8.4,
    p95_max_drawdown_pct: 21.5,
    expected_growth_pct: 0.5,
    ...overrides,
  };
}

describe("risk sizing words", () => {
  it("prints a dash for a missing number and keeps the sign on R", () => {
    expect(riskPct(null)).toBe("—");
    expect(riskPct(25)).toBe("25.00%");
    expect(riskPct(20, 0)).toBe("20%");
    expect(riskChance(0.024)).toBe("2%");
    expect(riskChance(null)).toBe("—");
    expect(riskMultiple(1.234)).toBe("1.23x");
    expect(riskMultiple(undefined)).toBe("—");
    expect(riskDrawdown(8.44)).toBe("8.4%");
    expect(riskDrawdown(Number.NaN)).toBe("—");
    expect(riskR(0.5)).toBe("+0.50R");
    expect(riskR(-1)).toBe("-1.00R");
    expect(riskR(null)).toBe("—");
  });

  it("reads the six cells in a fixed order and never invents a value", () => {
    const empty = riskCells(summary({ current_risk_pct: null }));
    expect(empty.map((cell) => cell.key)).toEqual([
      "win_rate",
      "payoff",
      "expectancy_r",
      "kelly_pct",
      "half_kelly_pct",
      "current_risk_pct",
    ]);
    for (const cell of empty) expect(cell.value).toBe("—");
    const filled = riskCells(
      summary({
        measured: 20,
        win_rate: 0.5,
        payoff: 2,
        expectancy_r: 0.5,
        kelly_pct: 25,
        half_kelly_pct: 12.5,
        current_risk_pct: 1,
      }),
    );
    expect(filled.map((cell) => cell.value)).toEqual([
      "50%",
      "2.00 : 1",
      "+0.50R",
      "25.00%",
      "12.50%",
      "1.00%",
    ]);
    expect(filled[2].tone).toBe("tone-good");
  });

  it("marks the current risk row and the nearest one when there is no exact match", () => {
    const exact = riskLevelRows(
      summary({
        current_risk_pct: 1,
        levels: [level(0.25), level(0.5), level(1), level(2), level(5)],
      }),
    );
    expect(exact.map((row) => row.active)).toEqual([false, false, true, false, false]);
    expect(exact.some((row) => row.nearest)).toBe(false);
    const nearest = riskLevelRows(
      summary({
        current_risk_pct: 0.8,
        levels: [level(0.25), level(0.5), level(1), level(2), level(5)],
      }),
    );
    expect(nearest.some((row) => row.active)).toBe(false);
    expect(nearest.filter((row) => row.nearest).map((row) => row.risk_pct)).toEqual([1]);
    expect(nearest[0].ruin).toBe("2%");
    expect(nearest[0].medianFinal).toBe("1.25x");
    expect(nearest[0].drawdown).toBe("8.4%");
  });

  it("paints a high ruin chance and leaves a low one quiet", () => {
    const rows = riskLevelRows(
      summary({
        levels: [
          level(0.25, { ruin_probability: 0 }),
          level(1, { ruin_probability: 0.15 }),
          level(5, { ruin_probability: 0.7 }),
        ],
      }),
    );
    expect(rows[0].ruinTone).toBe("");
    expect(rows[1].ruinTone).toBe("tone-warn");
    expect(rows[2].ruinTone).toBe("tone-bad");
  });

  it("writes a verdict from the numbers and stays honest without an edge", () => {
    expect(riskVerdict(summary())).toBeNull();
    expect(
      riskVerdict(summary({ measured: 20, kelly_pct: null, current_risk_pct: 1 })),
    ).toBe("No losing trade in the sample: Kelly has no finite answer.");
    expect(
      riskVerdict(summary({ measured: 20, kelly_pct: 0, current_risk_pct: 1 })),
    ).toBe("The closed book has no edge: Kelly says risk nothing.");
    expect(
      riskVerdict(
        summary({ measured: 20, kelly_pct: 25, half_kelly_pct: 12.5, current_risk_pct: 1 }),
      ),
    ).toBe(
      "Full Kelly is 25.00% of capital per trade; half Kelly is 12.50%. The current risk of 1.00% is below half Kelly.",
    );
    expect(
      riskVerdict(
        summary({ measured: 20, kelly_pct: 25, half_kelly_pct: 12.5, current_risk_pct: 20 }),
      ),
    ).toContain("is above half Kelly.");
    expect(
      riskVerdict(
        summary({ measured: 20, kelly_pct: 25, half_kelly_pct: 12.5, current_risk_pct: 30 }),
      ),
    ).toContain("is above full Kelly.");
  });
});

describe("RiskSizingPanel", () => {
  it("shows the empty message while loading or without data", () => {
    const { rerender } = render(<RiskSizingPanel summary={null} loading />);
    expect(screen.getByText("Risk sizing")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<RiskSizingPanel summary={null} error />);
    expect(screen.getByText("Risk sizing could not be loaded.")).toBeInTheDocument();
  });

  it("shows the empty state with no measured closes", () => {
    render(<RiskSizingPanel summary={summary()} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
    expect(document.querySelector("[data-risk-sizing-sample]")?.textContent).toBe("no closes");
  });

  it("renders the cells, the verdict and the risk table", () => {
    render(
      <RiskSizingPanel
        summary={summary({
          trades: 20,
          measured: 20,
          wins: 10,
          losses: 10,
          win_rate: 0.5,
          payoff: 2,
          expectancy_r: 0.5,
          kelly_pct: 25,
          half_kelly_pct: 12.5,
          current_risk_pct: 1,
          ready: true,
          small_sample: false,
          levels: [
            level(0.25, { ruin_probability: 0 }),
            level(1, { ruin_probability: 0.02 }),
            level(5, { ruin_probability: 0.6 }),
          ],
        })}
      />,
    );
    expect(document.querySelector("[data-risk-sizing-sample]")?.textContent).toBe("20 closes");
    expect(document.querySelector("[data-risk-sizing-verdict]")?.textContent).toContain(
      "Full Kelly is 25.00%",
    );
    expect(document.querySelector("[data-risk-cell='kelly_pct']")?.textContent).toContain("25.00%");
    expect(document.querySelector("[data-risk-cell='current_risk_pct']")?.textContent).toContain(
      "1.00%",
    );
    const current = document.querySelector("[data-risk-level='1']");
    expect(current?.getAttribute("data-current")).toBe("true");
    expect(current?.textContent).toContain("current");
    expect(current?.textContent).toContain("2%");
    expect(document.querySelector("[data-risk-level='5']")?.textContent).toContain("60%");
    expect(document.querySelector("[data-risk-sizing]")?.textContent).toContain(
      "500 runs × 100 trades",
    );
  });

  it("marks a small sample", () => {
    render(
      <RiskSizingPanel
        summary={summary({
          measured: MIN_RISK_SAMPLE - 1,
          win_rate: 0.5,
          payoff: 2,
          expectancy_r: 0.5,
          kelly_pct: 25,
          half_kelly_pct: 12.5,
          levels: [level(1)],
        })}
      />,
    );
    expect(document.querySelector("[data-risk-sizing-sample]")?.textContent).toContain(
      "small sample",
    );
  });
});
