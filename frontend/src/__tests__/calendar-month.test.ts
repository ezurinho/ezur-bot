import { describe, expect, it } from "vitest";

import {
  buildMonthGrid,
  currentMonth,
  monthTitle,
  shiftMonth,
  todayKey,
} from "../calendarMonth";

describe("month calendar", () => {
  it("moves across year boundaries", () => {
    expect(shiftMonth("2026-12", 1)).toBe("2027-01");
    expect(shiftMonth("2026-01", -1)).toBe("2025-12");
    expect(shiftMonth("2026-12", -12)).toBe("2025-12");
    expect(currentMonth(new Date("2026-12-15T23:00:00Z"))).toBe("2026-12");
    expect(todayKey(new Date("2026-12-15T23:00:00Z"))).toBe("2026-12-15");
    expect(monthTitle("2026-12")).toBe("december 2026");
  });

  it("pads the grid to full Monday-first weeks", () => {
    const grid = buildMonthGrid("2026-12", [], new Date("2026-12-15T10:00:00Z"));
    // December 2026 starts on a Tuesday and has 31 days: 35 cells.
    expect(grid.cells).toHaveLength(35);
    expect(grid.cells[0]).toMatchObject({ date: null, inMonth: false });
    expect(grid.cells[1]).toMatchObject({ date: "2026-12-01", day: 1, inMonth: true });
    expect(grid.cells[15]).toMatchObject({ date: "2026-12-15", isToday: true });
    expect(grid.cells[31]).toMatchObject({ date: "2026-12-31", day: 31 });
    expect(grid.cells[34]).toMatchObject({ date: null, inMonth: false });
  });

  it("shows the day net, count and text label so colour is not the only signal", () => {
    const grid = buildMonthGrid(
      "2026-12",
      [
        { date: "2026-12-15", trades: 3, measured: 3, wins: 2, losses: 1, net_pnl: 3 },
        { date: "2026-12-16", trades: 1, measured: 0, wins: 0, losses: 0, net_pnl: null },
      ],
      new Date("2026-12-15T10:00:00Z"),
    );
    const withTrades = grid.cells.find((cell) => cell.date === "2026-12-15");
    expect(withTrades).toMatchObject({ trades: 3, net: 3, label: "15 · 3 trades · +3" });
    const noPnl = grid.cells.find((cell) => cell.date === "2026-12-16");
    expect(noPnl).toMatchObject({ trades: 1, net: null, label: "16 · 1 trade · no P&L" });
    const empty = grid.cells.find((cell) => cell.date === "2026-12-10");
    expect(empty).toMatchObject({ trades: 0, net: null, label: "10" });
  });
});
