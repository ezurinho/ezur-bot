import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DailyResults, dailyCsv, dailyRows, dailySummary } from "../components/DailyResults";

const now = new Date(2026, 11, 12, 12, 0, 0);
const trades = [
  { symbol: "BTC", pnl_net: 5, closed_ts: "2026-12-12T09:00:00" },
  { symbol: "BTC", pnl_net: -2, closed_ts: "2026-12-11T09:00:00" },
  { symbol: "ETH", pnl_net: 1, closed_ts: "2026-12-11T11:00:00" },
  { symbol: "ETH", pnl_net: 0, closed_ts: "2026-12-10T11:00:00" },
  { symbol: "SOL", pnl_net: null, closed_ts: "2026-12-09T11:00:00" },
  { symbol: "SOL", pnl_net: 9, closed_ts: "not a date" },
  { symbol: "ADA", pnl_net: 100, closed_ts: "2026-11-01T11:00:00" },
];

describe("daily net result", () => {
  // The component reads the real clock for its window. Freeze it to the same
  // day as the fixture so the test does not break when the date moves past
  // the 7-day window (it failed on 2026-12-19 after the trades aged out).
  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(now);
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
  });
  it("groups 14 local days and keeps missing apart from zero", () => {
    const rows = dailyRows(trades, now);
    expect(rows).toHaveLength(14);
    expect(rows[0].key).toBe("2026-11-29");
    expect(rows[13]).toMatchObject({ key: "2026-12-12", pnl: 5, trades: 1 });
    expect(rows[12]).toMatchObject({ key: "2026-12-11", pnl: -1, trades: 2 });
    expect(rows[11]).toMatchObject({ key: "2026-12-10", pnl: 0, trades: 1 });
    expect(rows[10]).toMatchObject({ key: "2026-12-09", pnl: null, trades: 0 });
  });

  it("draws one flat bar per measured day, including break-even", () => {
    const { container } = render(<DailyResults trades={trades} />);
    expect(screen.getByRole("img", { name: /Daily net result over 14 days: 4/ })).toBeInTheDocument();
    expect(container.querySelectorAll(".daily-bar")).toHaveLength(3);
    expect(container.querySelectorAll(".daily-bar-good")).toHaveLength(2);
    expect(container.querySelectorAll(".daily-bar-bad")).toHaveLength(1);
    expect(screen.getByText("A missing day has no measured close. Zero is a break-even day.")).toBeInTheDocument();
  });

  it("shows an empty state when the window has no measured close", () => {
    render(<DailyResults trades={[{ pnl_net: null, closed_ts: "2026-12-12T09:00:00" }]} />);
    expect(screen.getByText("No measured closes in the last 14 days.")).toBeInTheDocument();
  });

  it("switches the window between 7, 14 and 30 days and remembers it", () => {
    window.localStorage.clear();
    const { container } = render(<DailyResults trades={trades} />);
    expect(dailyRows(trades, now, 7)).toHaveLength(7);
    expect(dailyRows(trades, now, 30)).toHaveLength(30);
    expect(dailyRows(trades, now, 9)).toHaveLength(14);
    fireEvent.click(screen.getByRole("button", { name: "7d" }));
    expect(screen.getByRole("img", { name: /Daily net result over 7 days/ })).toBeInTheDocument();
    expect(window.localStorage.getItem("ezur-bot-daily-range")).toBe("7");
    expect(container.querySelectorAll(".daily-bar").length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "30d" }));
    expect(screen.getByRole("img", { name: /Daily net result over 30 days/ })).toBeInTheDocument();
    expect(screen.getByText("Measured closes over the last 30 local days.")).toBeInTheDocument();
  });

  it("summarises measured days and exports one csv row per day", () => {
    const rows = dailyRows(trades, now, 7);
    const summary = dailySummary(rows);
    expect(summary).toMatchObject({ measured: 3, total: 4 });
    expect(summary.best?.pnl).toBe(5);
    expect(summary.worst?.pnl).toBe(-1);
    const csv = dailyCsv(rows);
    expect(csv.split("\n")[0]).toBe("date,pnl_net,trades");
    expect(csv).toContain("2026-12-12,5.00,1");
    expect(csv).toContain("2026-12-11,-1.00,2");
    expect(csv).toContain("2026-12-09,,0");
    render(<DailyResults trades={trades} />);
    expect(document.querySelector("[data-daily-summary]")?.textContent).toContain("net +4");
    expect(document.querySelector("[data-daily-best]")?.textContent).toBe("+5");
    expect(document.querySelector("[data-daily-worst]")?.textContent).toBe("-1");
    expect(screen.getByRole("button", { name: "export csv" })).toBeEnabled();
  });
});
