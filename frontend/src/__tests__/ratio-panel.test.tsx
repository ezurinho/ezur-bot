import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { RatioSummary } from "../api";
import { MIN_RATIO_SAMPLE, RatioPanel, ratioCells, ratioText } from "../components/RatioPanel";

function summary(overrides: Partial<RatioSummary> = {}): RatioSummary {
  return {
    trades: 0,
    measured: 0,
    unmeasured: 0,
    wins: 0,
    losses: 0,
    initial_capital: 10000,
    mean_return_pct: null,
    std_return_pct: null,
    downside_pct: null,
    sharpe: null,
    sortino: null,
    calmar: null,
    max_drawdown_pct: null,
    profit_factor: null,
    expectancy: null,
    ready: false,
    ...overrides,
  };
}

describe("ratio words", () => {
  it("prints a dash for a missing ratio and two places for a number", () => {
    expect(ratioText(null)).toBe("—");
    expect(ratioText(undefined)).toBe("—");
    expect(ratioText(Number.NaN)).toBe("—");
    expect(ratioText("1.5")).toBe("—");
    expect(ratioText(1.23456)).toBe("1.23");
    expect(ratioText(-0.5)).toBe("-0.50");
  });

  it("reads the six cells in a fixed order and never invents a value", () => {
    const empty = ratioCells(summary());
    expect(empty.map((cell) => cell.key)).toEqual([
      "sharpe",
      "sortino",
      "calmar",
      "profit_factor",
      "max_drawdown_pct",
      "expectancy",
    ]);
    for (const cell of empty) {
      expect(cell.value).toBe("—");
    }
    const filled = ratioCells(
      summary({
        trades: 25,
        measured: 25,
        sharpe: 0.435,
        sortino: 0.612,
        calmar: 1.234,
        profit_factor: 1.556,
        max_drawdown_pct: 6.4,
        expectancy: 3.25,
        ready: true,
      }),
    );
    expect(filled.map((cell) => cell.value)).toEqual([
      "0.43",
      "0.61",
      "1.23",
      "1.56",
      "6.40%",
      "3.25",
    ]);
    for (const cell of filled) expect(cell.ready).toBe(true);
  });
});

describe("RatioPanel", () => {
  it("shows the empty message while loading or without data", () => {
    const { rerender } = render(<RatioPanel summary={null} loading />);
    expect(screen.getByText("Risk-adjusted ratios")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<RatioPanel summary={null} error />);
    expect(screen.getByText("Ratios could not be loaded.")).toBeInTheDocument();
  });

  it("paints the measured badge and marks a small sample", () => {
    render(
      <RatioPanel
        summary={summary({
          trades: 6,
          measured: 5,
          unmeasured: 1,
          sharpe: 0.3,
          sortino: 0.5,
          profit_factor: 1.4,
          max_drawdown_pct: 2.1,
          expectancy: 1.5,
          ready: false,
        })}
      />,
    );
    expect(screen.getByText("Risk-adjusted ratios")).toBeInTheDocument();
    expect(document.querySelector("[data-ratio-measured]")?.textContent).toContain("5 measured closes");
    expect(document.querySelector("[data-ratio-measured]")?.textContent).toContain("1 unmeasured");
    expect(document.querySelector("[data-ratio='sharpe']")?.textContent).toContain("0.30");
    expect(document.querySelector("[data-ratio='calmar']")?.textContent).toContain("—");
    expect(document.querySelectorAll(".small").length).toBeGreaterThan(0);
    expect(screen.getAllByText("small sample").length).toBeGreaterThan(0);
  });

  it("does not mark a ready sample as small", () => {
    render(
      <RatioPanel
        summary={summary({
          trades: MIN_RATIO_SAMPLE + 5,
          measured: MIN_RATIO_SAMPLE + 5,
          sharpe: 0.435,
          sortino: 0.612,
          calmar: 1.234,
          profit_factor: 1.556,
          max_drawdown_pct: 6.4,
          expectancy: 3.25,
          ready: true,
        })}
      />,
    );
    expect(screen.queryByText("small sample")).toBeNull();
    expect(document.querySelector("[data-ratio-measured]")?.textContent).toContain("15 measured closes");
    expect(document.querySelector("[data-ratio='max_drawdown_pct']")?.textContent).toContain("6.40%");
  });
});
