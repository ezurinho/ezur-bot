import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { WalkForwardReport } from "../api";
import {
  WalkForwardPanel,
  bestCombination,
  downloadWalkForward,
  moneyText,
  orderedCombinations,
  paramsLabel,
  percentText,
  verdictText,
  rText,
  walkForwardFile,
  windowSpanText,
} from "../components/WalkForwardPanel";

function report(overrides: Partial<WalkForwardReport> = {}): WalkForwardReport {
  return {
    schema: "ezur-bot.walk-forward.v1",
    strategy: "reference",
    windows: [
      { window: 1, days: 2, first_day: "2026-11-05", last_day: "2026-11-06" },
      { window: 2, days: 2, first_day: "2026-11-07", last_day: "2026-11-08" },
      { window: 3, days: 2, first_day: "2026-11-09", last_day: "2026-11-10" },
    ],
    combinations: [
      {
        params: { fast: 9 },
        windows: 3,
        trades: 6,
        mean_expectancy_r: -0.4,
        worst_window_pnl: -12,
        consistency: 0.333,
        runs: [
          { window: 1, params: { fast: 9 }, trades: 2, expectancy_r: 0.2, profit_factor: 1.1, pnl_net: 4, max_drawdown: 2, verdict: "APROBADA", first_day: "2026-11-05", last_day: "2026-11-06" },
          { window: 2, params: { fast: 9 }, trades: 2, expectancy_r: -0.4, profit_factor: 0.8, pnl_net: -4, max_drawdown: 5, verdict: "INCONCLUSO", first_day: "2026-11-07", last_day: "2026-11-08" },
          { window: 3, params: { fast: 9 }, trades: 2, expectancy_r: -1.0, profit_factor: 0.5, pnl_net: -12, max_drawdown: 9, verdict: "RECHAZADA", first_day: "2026-11-09", last_day: "2026-11-10" },
        ],
      },
      {
        params: { fast: 5 },
        windows: 3,
        trades: 5,
        mean_expectancy_r: 0.35,
        worst_window_pnl: -3,
        consistency: 0.667,
        runs: [
          { window: 1, params: { fast: 5 }, trades: 2, expectancy_r: 0.5, profit_factor: 1.5, pnl_net: 9, max_drawdown: 1, verdict: "APROBADA", first_day: "2026-11-05", last_day: "2026-11-06" },
          { window: 2, params: { fast: 5 }, trades: 1, expectancy_r: 0.8, profit_factor: 2, pnl_net: 8, max_drawdown: 1, verdict: "APROBADA", first_day: "2026-11-07", last_day: "2026-11-08" },
          { window: 3, params: { fast: 5 }, trades: 2, expectancy_r: -0.25, profit_factor: 0.9, pnl_net: -3, max_drawdown: 4, verdict: "RECHAZADA", first_day: "2026-11-09", last_day: "2026-11-10" },
        ],
      },
    ],
    ranking: [{ fast: 5 }, { fast: 9 }],
    note: "The table does not choose a winner. A maximum on development data is not evidence: the holdout is sealed and opened once.",
    experiments: [],
    request: {
      strategy: "reference",
      windows: 3,
      days_per_window: 2,
      bars: 120,
      grid: { fast: [5, 9] },
    },
    ...overrides,
  };
}

describe("walk-forward formatting", () => {
  it("labels parameters in sorted order and dashes missing numbers", () => {
    expect(paramsLabel({ slow: 21, fast: 5 })).toBe("fast 5 · slow 21");
    expect(paramsLabel({})).toBe("default params");
    expect(percentText(null)).toBe("—");
    expect(rText(undefined)).toBe("—");
    expect(moneyText(Number.NaN)).toBe("—");
    expect(verdictText("APROBADA")).toBe("approved");
    expect(verdictText("RECHAZADA")).toBe("rejected");
    expect(verdictText("INCONCLUSO")).toBe("inconclusive");
  });

  it("orders combinations by the server ranking and falls back to server order", () => {
    const data = report();
    expect(orderedCombinations(data).map((item) => item.params.fast)).toEqual([5, 9]);
    expect(bestCombination(data)?.params.fast).toBe(5);
    const unranked = report({ ranking: [] });
    expect(orderedCombinations(unranked).map((item) => item.params.fast)).toEqual([9, 5]);
    expect(windowSpanText(data)).toBe("2026-11-05 → 2026-11-10");
  });

  it("builds a dated json export with the full table", () => {
    const file = walkForwardFile(report(), new Date("2026-12-16T12:00:00Z"));
    expect(file.filename).toBe("ezur-bot-walk-forward-2026-12-16.json");
    expect(file.blob.type).toContain("application/json");
  });
});

describe("WalkForwardPanel", () => {
  it("shows the summary cells, ranked sets and the best set windows", () => {
    render(<WalkForwardPanel report={report()} windows={3} days={5} grid="fast=5,9" />);
    const card = document.querySelector("[data-walk-forward]") as HTMLElement;
    expect(card.textContent).toContain("3 windows · 2 sets");
    expect(document.querySelector("[data-wf-cell='span']")?.textContent).toContain("2026-11-05 → 2026-11-10");
    expect(document.querySelector("[data-wf-cell='consistency']")?.textContent).toContain("67%");
    expect(document.querySelector("[data-wf-cell='expectancy']")?.textContent).toContain("+0.35 R");
    expect(document.querySelector("[data-wf-cell='worst']")?.textContent).toContain("-3");
    expect(document.querySelectorAll("[data-wf-row]")).toHaveLength(2);
    expect(document.querySelector("[data-wf-row]")?.textContent).toContain("fast 5");
    expect(document.querySelector("[data-wf-row]")?.getAttribute("data-active")).toBe("true");
    expect(document.querySelectorAll("[data-wf-window]")).toHaveLength(3);
    expect(document.querySelector("[data-wf-window='3']")?.textContent).toContain("-3");
    expect(document.querySelector("[data-wf-window='3']")?.textContent).toContain("rejected");
    expect(card.textContent).not.toContain("RECHAZADA");
    expect(card.textContent).toContain("does not choose a winner");
    expect(card.textContent).toContain("2 sessions/window · 120 bars");
  });

  it("wires controls, run and export", () => {
    const onWindowsChange = vi.fn();
    const onDaysChange = vi.fn();
    const onGridChange = vi.fn();
    const onRun = vi.fn();
    const onExport = vi.fn();
    render(
      <WalkForwardPanel
        report={report()}
        windows={3}
        days={5}
        grid="fast=5,9"
        onWindowsChange={onWindowsChange}
        onDaysChange={onDaysChange}
        onGridChange={onGridChange}
        onRun={onRun}
        onExport={onExport}
      />,
    );
    fireEvent.change(document.querySelector("[data-wf-windows]") as HTMLElement, {
      target: { value: "4" },
    });
    fireEvent.change(document.querySelector("[data-wf-days]") as HTMLElement, {
      target: { value: "10" },
    });
    fireEvent.change(document.querySelector("[data-wf-grid]") as HTMLElement, {
      target: { value: "fast=5,9;slow=21" },
    });
    fireEvent.click(document.querySelector("[data-wf-run]") as HTMLElement);
    fireEvent.click(document.querySelector("[data-wf-export]") as HTMLElement);
    expect(onWindowsChange).toHaveBeenCalledWith(4);
    expect(onDaysChange).toHaveBeenCalledWith(10);
    expect(onGridChange).toHaveBeenCalledWith("fast=5,9;slow=21");
    expect(onRun).toHaveBeenCalledTimes(1);
    expect(onExport).toHaveBeenCalledTimes(1);
  });

  it("shows loading and error states without inventing a table", () => {
    const { unmount } = render(
      <WalkForwardPanel report={null} loading error={null} windows={3} days={5} grid="fast=5,9" />,
    );
    expect(screen.getByText("Loading…")).toBeTruthy();
    unmount();
    render(
      <WalkForwardPanel
        report={null}
        loading={false}
        error="422: invalid grid"
        windows={3}
        days={5}
        grid="fast"
      />,
    );
    expect(screen.getByText(/Walk-forward could not be loaded/)).toBeTruthy();
    expect(document.querySelector("[data-wf-export]")?.hasAttribute("disabled")).toBe(true);
  });

  it("downloads the export as a json file", () => {
    vi.useFakeTimers();
    const originalCreate = URL.createObjectURL;
    const originalRevoke = URL.revokeObjectURL;
    URL.createObjectURL = vi.fn(() => "blob:walk-forward");
    URL.revokeObjectURL = vi.fn();
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    try {
      downloadWalkForward(report());
      vi.runAllTimers();
      expect(click).toHaveBeenCalledTimes(1);
      expect(URL.createObjectURL).toHaveBeenCalledTimes(1);
      expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:walk-forward");
    } finally {
      click.mockRestore();
      URL.createObjectURL = originalCreate;
      URL.revokeObjectURL = originalRevoke;
      vi.useRealTimers();
    }
  });
});
