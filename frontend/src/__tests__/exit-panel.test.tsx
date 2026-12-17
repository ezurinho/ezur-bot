import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { ExitBucket, ExitSummary } from "../api";
import {
  MIN_EXIT_SAMPLE,
  ExitPanel,
  exitFactor,
  exitMoney,
  exitPct,
  exitR,
  exitReasonLabel,
  exitRows,
} from "../components/ExitPanel";

function bucket(overrides: Partial<ExitBucket> = {}): ExitBucket {
  return {
    reason: "stop",
    trades: 0,
    unmeasured: 0,
    wins: 0,
    losses: 0,
    win_rate: null,
    gross_profit: 0,
    gross_loss: 0,
    net_pnl: null,
    profit_factor: null,
    avg_pnl: null,
    avg_r: null,
    ...overrides,
  };
}

function summary(overrides: Partial<ExitSummary> = {}): ExitSummary {
  return {
    trades: 0,
    measured: 0,
    unmeasured: 0,
    reasons: [],
    best: null,
    worst: null,
    all: bucket({ reason: "all" }),
    ready: false,
    ...overrides,
  };
}

describe("exit words", () => {
  it("prints a dash for a missing number and a sign for money", () => {
    expect(exitPct(null)).toBe("—");
    expect(exitPct(undefined)).toBe("—");
    expect(exitPct(Number.NaN)).toBe("—");
    expect(exitPct("50")).toBe("—");
    expect(exitPct(50)).toBe("50.0%");
    expect(exitFactor(null)).toBe("—");
    expect(exitFactor(1.2345)).toBe("1.23");
    expect(exitMoney(null)).toBe("—");
    expect(exitMoney(70)).toBe("+70.00");
    expect(exitMoney(-90)).toBe("-90.00");
    expect(exitR(null)).toBe("—");
    expect(exitR(0.75)).toBe("+0.75R");
    expect(exitR(-0.5)).toBe("-0.50R");
  });

  it("names the known reasons in words and keeps an unknown one readable", () => {
    expect(exitReasonLabel("stop")).toBe("Stop hit");
    expect(exitReasonLabel("target")).toBe("Target hit");
    expect(exitReasonLabel("session_close")).toBe("Session close");
    expect(exitReasonLabel("")).toBe("Unlabelled");
    expect(exitReasonLabel("trail")).toBe("Trail");
  });

  it("reads the rows from the server payload and tags best and worst", () => {
    const rows = exitRows(
      summary({
        best: "target",
        worst: "stop",
        reasons: [
          bucket({ reason: "stop", trades: 2, win_rate: 0, net_pnl: -30, profit_factor: 0, avg_r: -0.75 }),
          bucket({ reason: "target", trades: 2, win_rate: 100, net_pnl: 40, avg_r: 0.75 }),
        ],
      }),
    );
    expect(rows.map((row) => row.label)).toEqual(["Stop hit", "Target hit"]);
    expect(rows[0]).toMatchObject({ trades: 2, winRate: "0.0%", net: "-30.00", factor: "0.00", avgR: "-0.75R", worst: true, best: false });
    expect(rows[1]).toMatchObject({ trades: 2, winRate: "100.0%", net: "+40.00", factor: "—", avgR: "+0.75R", best: true, worst: false });
  });
});

describe("ExitPanel", () => {
  it("shows the empty message while loading, after an error or without data", () => {
    const { rerender } = render(<ExitPanel summary={null} loading />);
    expect(screen.getByText("Exit reasons")).toBeInTheDocument();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    rerender(<ExitPanel summary={null} error />);
    expect(screen.getByText("Exit reasons could not be loaded.")).toBeInTheDocument();
    rerender(<ExitPanel summary={null} />);
    expect(screen.getByText("No closed trades yet.")).toBeInTheDocument();
  });

  it("paints the table, the badge, the best and worst tags and marks a small sample", () => {
    render(
      <ExitPanel
        summary={summary({
          trades: 6,
          measured: 6,
          best: "target",
          worst: "stop",
          ready: false,
          reasons: [
            bucket({ reason: "stop", trades: 2, losses: 2, win_rate: 0, net_pnl: -30, profit_factor: 0, avg_r: -0.75 }),
            bucket({ reason: "target", trades: 4, wins: 4, win_rate: 100, net_pnl: 90, avg_r: 1.1 }),
          ],
        })}
      />,
    );
    expect(screen.getByText("Exit reasons")).toBeInTheDocument();
    expect(document.querySelector("[data-exits-measured]")?.textContent).toContain("6 measured closes");
    const stop = document.querySelector("[data-exit-reason='stop']");
    expect(stop?.textContent).toContain("Stop hit");
    expect(stop?.textContent).toContain("-30.00");
    expect(stop?.getAttribute("data-exit-worst")).toBe("1");
    const target = document.querySelector("[data-exit-reason='target']");
    expect(target?.textContent).toContain("Target hit");
    expect(target?.textContent).toContain("+90.00");
    expect(target?.textContent).toContain("100.0%");
    expect(target?.getAttribute("data-exit-best")).toBe("1");
    expect(document.querySelectorAll(".exit-row").length).toBe(2);
    expect(screen.getAllByText("small sample").length).toBeGreaterThan(0);
  });

  it("does not mark a ready sample as small and shows the empty line without rows", () => {
    const { rerender } = render(
      <ExitPanel
        summary={summary({
          trades: MIN_EXIT_SAMPLE + 2,
          measured: MIN_EXIT_SAMPLE + 2,
          best: "manual",
          worst: null,
          ready: true,
          reasons: [
            bucket({ reason: "manual", trades: 12, wins: 7, losses: 5, win_rate: 58.3, net_pnl: 12.5, profit_factor: 1.4, avg_r: 0.22 }),
          ],
        })}
      />,
    );
    expect(screen.queryByText("small sample")).toBeNull();
    expect(document.querySelector("[data-exit-reason='manual']")?.textContent).toContain("+12.50");
    expect(document.querySelector("[data-exit-reason='manual']")?.textContent).toContain("1.40");
    rerender(<ExitPanel summary={summary({ trades: 0, measured: 0, ready: false })} />);
    expect(screen.getByText("No closed trade yet.")).toBeInTheDocument();
  });
});
