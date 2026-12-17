import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { CaptureSummary } from "../api";
import {
  MIN_CAPTURE_SAMPLE,
  CapturePanel,
  captureCells,
  captureMoney,
  capturePct,
} from "../components/CapturePanel";

function summary(overrides: Partial<CaptureSummary> = {}): CaptureSummary {
  return {
    trades: 0,
    measured: 0,
    unmeasured: 0,
    wins: 0,
    losses: 0,
    gross_profit: 0,
    gross_loss: 0,
    net_pnl: null,
    top: {
      "1": { sum: 0, count: 0, share_pct: null, without_pnl: null },
      "3": { sum: 0, count: 0, share_pct: null, without_pnl: null },
      "5": { sum: 0, count: 0, share_pct: null, without_pnl: null },
    },
    rows: [],
    rows_total: 0,
    ready: false,
    ...overrides,
  };
}

describe("capture words", () => {
  it("prints a dash for a missing number and one place for a percent", () => {
    expect(capturePct(null)).toBe("—");
    expect(capturePct(undefined)).toBe("—");
    expect(capturePct(Number.NaN)).toBe("—");
    expect(capturePct("50")).toBe("—");
    expect(capturePct(50)).toBe("50.0%");
    expect(capturePct(12.3456)).toBe("12.3%");
    expect(captureMoney(null)).toBe("—");
    expect(captureMoney(70)).toBe("+70.00");
    expect(captureMoney(-90)).toBe("-90.00");
  });

  it("reads the three cells in a fixed order and never invents a value", () => {
    const empty = captureCells(summary());
    expect(empty.map((cell) => cell.key)).toEqual(["1", "3", "5"]);
    for (const cell of empty) {
      expect(cell.share).toBe("—");
      expect(cell.without).toBe("—");
      expect(cell.count).toBe(0);
    }
    const filled = captureCells(
      summary({
        measured: 20,
        ready: true,
        top: {
          "1": { sum: 200, count: 1, share_pct: 50, without_pnl: 70 },
          "3": { sum: 360, count: 3, share_pct: 90, without_pnl: -90 },
          "5": { sum: 400, count: 4, share_pct: 100, without_pnl: -130 },
        },
      }),
    );
    expect(filled.map((cell) => cell.share)).toEqual(["50.0%", "90.0%", "100.0%"]);
    expect(filled.map((cell) => cell.without)).toEqual(["+70.00", "-90.00", "-130.00"]);
    expect(filled.map((cell) => cell.count)).toEqual([1, 3, 4]);
    for (const cell of filled) expect(cell.ready).toBe(true);
  });
});

describe("CapturePanel", () => {
  it("shows the empty message while loading, after an error or without data", () => {
    const { rerender } = render(<CapturePanel summary={null} loading />);
    expect(screen.getByText("Profit capture")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<CapturePanel summary={null} error />);
    expect(screen.getByText("Profit capture could not be loaded.")).toBeInTheDocument();
    rerender(<CapturePanel summary={null} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
  });

  it("paints the cells, the badge and marks a small sample", () => {
    render(
      <CapturePanel
        summary={summary({
          trades: 6,
          measured: 6,
          unmeasured: 0,
          wins: 4,
          losses: 2,
          gross_profit: 400,
          net_pnl: 270,
          top: {
            "1": { sum: 200, count: 1, share_pct: 50, without_pnl: 70 },
            "3": { sum: 360, count: 3, share_pct: 90, without_pnl: -90 },
            "5": { sum: 400, count: 4, share_pct: 100, without_pnl: -130 },
          },
          rows: [
            { rank: 1, id: 3, pnl_net: 200, date: "2026-01-03", exit_reason: "target", share_pct: 50, cumulative_pct: 50 },
            { rank: 2, id: 1, pnl_net: 100, date: "2026-01-01", exit_reason: "target", share_pct: 25, cumulative_pct: 75 },
          ],
          rows_total: 4,
          ready: false,
        })}
      />,
    );
    expect(screen.getByText("Profit capture")).toBeInTheDocument();
    expect(document.querySelector("[data-capture-measured]")?.textContent).toContain("6 measured closes");
    expect(document.querySelector("[data-capture-top='1']")?.textContent).toContain("50.0%");
    expect(document.querySelector("[data-capture-top='1']")?.textContent).toContain("+70.00");
    expect(document.querySelectorAll(".capture-row").length).toBe(2);
    expect(document.querySelector("[data-capture-row='1']")?.textContent).toContain("50.0%");
    expect(document.querySelector("[data-capture-row='1']")?.textContent).toContain("+200.00");
    expect(screen.getAllByText("small sample").length).toBeGreaterThan(0);
  });

  it("does not mark a ready sample as small and shows the no-win line", () => {
    const { rerender } = render(
      <CapturePanel
        summary={summary({
          trades: MIN_CAPTURE_SAMPLE + 2,
          measured: MIN_CAPTURE_SAMPLE + 2,
          wins: 6,
          losses: 6,
          gross_profit: 300,
          top: {
            "1": { sum: 100, count: 1, share_pct: 33.33, without_pnl: 10 },
            "3": { sum: 250, count: 3, share_pct: 83.33, without_pnl: -50 },
            "5": { sum: 300, count: 5, share_pct: 100, without_pnl: -100 },
          },
          rows: [
            { rank: 1, id: 9, pnl_net: 100, date: "2026-02-01", exit_reason: "target", share_pct: 33.33, cumulative_pct: 33.33 },
          ],
          rows_total: 6,
          ready: true,
        })}
      />,
    );
    expect(screen.queryByText("small sample")).toBeNull();
    expect(document.querySelector("[data-capture-top='1']")?.textContent).toContain("33.3%");
    rerender(<CapturePanel summary={summary({ trades: 2, measured: 2, losses: 2, gross_loss: 30, net_pnl: -30, ready: false })} />);
    expect(screen.getByText("No winning close yet.")).toBeInTheDocument();
  });
});
