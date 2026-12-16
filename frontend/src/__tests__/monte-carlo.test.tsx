import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { MonteCarloSummary } from "../api";
import {
  MonteCarloPanel,
  chanceText,
  moneyText,
  percentText,
  rangeText,
} from "../components/MonteCarloPanel";

function summary(overrides: Partial<MonteCarloSummary> = {}): MonteCarloSummary {
  return {
    rows: 12,
    trades: 12,
    measured: 12,
    unmeasured: 0,
    runs: 500,
    horizon: 12,
    seed: 1,
    initial_capital: 25000,
    ruin_pct: 20,
    small_sample: false,
    final_net: { p05: -120, p25: -40, p50: 35, p75: 110, p95: 260 },
    drawdown_pct: { p50: 4.2, p95: 11.8, worst: 16.4 },
    loss_probability: 0.34,
    ruin_probability: 0.02,
    note: "resamples the closed history with replacement: a stress map, not a forecast of future results",
    method: "bootstrap",
    ...overrides,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Monte Carlo formatting", () => {
  it("prints a dash for a missing figure and never a zero", () => {
    expect(moneyText(null)).toBe("—");
    expect(percentText(undefined)).toBe("—");
    expect(chanceText(null)).toBe("—");
    expect(rangeText({ p05: null, p25: null, p50: null, p75: null, p95: null })).toBe("—");
  });

  it("keeps the sign on a result and the percent with one decimal", () => {
    expect(moneyText(35)).toMatch(/^\+/);
    expect(moneyText(-40)).toMatch(/^-/);
    expect(percentText(4.2)).toContain("%");
    expect(chanceText(0.34)).toBe("34%");
  });

  it("writes the 5th to 95th range from both ends", () => {
    const text = rangeText(summary().final_net);
    expect(text).toContain("to");
    expect(text).toMatch(/^-/);
    expect(text).toMatch(/\+/);
  });
});

describe("Monte Carlo card", () => {
  it("shows the five cells with the server numbers", () => {
    render(<MonteCarloPanel summary={summary()} />);
    const card = document.querySelector("[data-monte-carlo]") as HTMLElement;
    expect(card.textContent).toContain("500 runs × 12 trades");
    expect(document.querySelector("[data-mc-cell='median']")?.textContent).toContain("+35");
    expect(document.querySelector("[data-mc-cell='drawdown']")?.textContent).toContain("4.2%");
    expect(document.querySelector("[data-mc-cell='loss']")?.textContent).toContain("34%");
    expect(document.querySelector("[data-mc-cell='ruin']")?.textContent).toContain("2%");
    expect(card.textContent).toContain("not a forecast");
  });

  it("marks a small sample instead of hiding it", () => {
    render(<MonteCarloPanel summary={summary({ trades: 3, measured: 3, small_sample: true })} />);
    expect(document.querySelector("[data-monte-carlo-small]")?.textContent).toContain("small sample");
    expect(document.querySelector("[data-monte-carlo-small]")?.textContent).toContain("3 closes");
  });

  it("says there are no closes when the history is empty", () => {
    render(
      <MonteCarloPanel
        summary={summary({
          rows: 0,
          trades: 0,
          measured: 0,
          runs: 0,
          horizon: 0,
          final_net: { p05: null, p25: null, p50: null, p75: null, p95: null },
          drawdown_pct: { p50: null, p95: null, worst: null },
          loss_probability: null,
          ruin_probability: null,
          small_sample: true,
        })}
      />,
    );
    expect(screen.getByText("No measured closes yet.")).toBeTruthy();
  });

  it("resamples on click and reports a failed load", () => {
    const onResample = vi.fn();
    render(<MonteCarloPanel summary={summary()} onResample={onResample} />);
    fireEvent.click(screen.getByText("resample"));
    expect(onResample).toHaveBeenCalledTimes(1);
    render(<MonteCarloPanel summary={null} error />);
    expect(screen.getByText("Monte Carlo could not be loaded.")).toBeTruthy();
  });

  it("explains that ruin needs a capital when the server sends null", () => {
    render(<MonteCarloPanel summary={summary({ ruin_probability: null, initial_capital: null })} />);
    expect(document.querySelector("[data-mc-cell='ruin']")?.textContent).toContain(
      "needs an initial capital",
    );
  });
});
