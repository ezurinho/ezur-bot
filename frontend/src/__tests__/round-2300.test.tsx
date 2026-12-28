import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  monthlyCellLevel,
  monthlyCellText,
  monthlyCellTone,
  monthlyCellValue,
  monthlyReturns,
  monthlyYearValue,
} from "../monthly";
import { MonthlyHeatmap } from "../components/MonthlyHeatmap";
import {
  rollingPath,
  rollingPctText,
  rollingPfText,
  rollingRText,
  rollingStats,
  rollingTrades,
} from "../rolling";
import { RollingPanel } from "../components/RollingPanel";

const api = vi.hoisted(() => ({
  stats: vi.fn(() =>
    Promise.resolve({
      closed: { trades: 3, impossible_durations: 0 },
      by_hour: {},
      by_weekday: {},
      by_month: {},
      by_side: {},
      by_day: {},
      equity: [],
    }),
  ),
  validation: vi.fn(() => Promise.resolve(null)),
  funnel: vi.fn(() => Promise.resolve(null)),
  trades: vi.fn(() =>
    Promise.resolve([
      { symbol: "BTC", side: "long", r_multiple: 1.0, pnl_net: 250, closed_ts: "2026-01-02T00:00:00Z" },
      { symbol: "ETH", side: "short", r_multiple: -1.0, pnl_net: -250, closed_ts: "2026-01-05T00:00:00Z" },
      { symbol: "SOL", side: "long", r_multiple: 2.0, pnl_net: 500, closed_ts: "2026-01-08T00:00:00Z" },
    ]),
  ),
  streaks: vi.fn(() => Promise.resolve(null)),
  ratios: vi.fn(() => Promise.resolve(null)),
  capture: vi.fn(() => Promise.resolve(null)),
  exits: vi.fn(() => Promise.resolve(null)),
  excursions: vi.fn(() => Promise.resolve(null)),
  costStress: vi.fn(() => Promise.resolve(null)),
  benchmark: vi.fn(() => Promise.resolve(null)),
  monteCarlo: vi.fn(() => Promise.resolve(null)),
  riskSizing: vi.fn(() => Promise.resolve(null)),
  walkForwardKeys: vi.fn(() => Promise.resolve({ schema: "x", strategy: "reference", keys: [] })),
  walkForward: vi.fn(() => Promise.resolve(null)),
  walkForwardExportUrl: vi.fn(() => "/api/stats/walk-forward/export"),
  statsSummaryCsvUrl: vi.fn(() => "/api/stats/summary.csv"),
  researchHistory: vi.fn(() => Promise.resolve({ available: false })),
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { StatsPage } from "../pages/Stats";
import { ThemeProvider } from "../theme";

beforeEach(() => {
  vi.clearAllMocks();
});

const ROWS = [
  { closed_ts: "2026-01-10T00:00:00Z", pnl_net: 100 },
  { closed_ts: "2026-01-20T00:00:00Z", pnl_net: -50 },
  { closed_ts: "2026-02-05T00:00:00Z", pnl_net: 105 },
  { closed_ts: "2025-12-15T00:00:00Z", pnl_net: -100 },
];

const TRADES = Array.from({ length: 25 }, (_, i) => ({
  closed_ts: `2026-01-${String(i + 1).padStart(2, "0")}T00:00:00Z`,
  pnl_net: i === 24 ? -300 : i % 2 === 0 ? 100 : -50,
  r_multiple: i === 24 ? -3 : i % 2 === 0 ? 1 : -0.5,
}));

describe("monthly heatmap modes", () => {
  it("counts wins, losses and the win rate per month and per year", () => {
    const view = monthlyReturns(ROWS, 1000);
    const jan = view.years[1].months[0];
    expect(jan?.wins).toBe(1);
    expect(jan?.losses).toBe(1);
    expect(jan?.winRate).toBeCloseTo(50, 6);
    const feb = view.years[1].months[1];
    expect(feb?.wins).toBe(1);
    expect(feb?.losses).toBe(0);
    expect(feb?.winRate).toBeCloseTo(100, 6);
    const year = view.years[1];
    expect(year.wins).toBe(2);
    expect(year.losses).toBe(1);
    expect(year.winRate).toBeCloseTo((2 / 3) * 100, 6);
    expect(monthlyCellText(feb as NonNullable<typeof feb>)).toBe(
      "February 2026: +11.1% · +$105.00 · 1 trade · 100% wins",
    );
  });

  it("shows the return, the win rate or the trade count for each mode", () => {
    const view = monthlyReturns(ROWS, 1000);
    const jan = view.years[1].months[0]!;
    const feb = view.years[1].months[1]!;
    const year = view.years[1];
    expect(monthlyCellValue(jan, "returns")).toBe("+5.6%");
    expect(monthlyCellValue(jan, "winrate")).toBe("50%");
    expect(monthlyCellValue(jan, "trades")).toBe("2");
    expect(monthlyCellValue(feb, "winrate")).toBe("100%");
    expect(monthlyYearValue(year, "returns")).toBe("+17.2%");
    expect(monthlyYearValue(year, "winrate")).toBe("67%");
    expect(monthlyYearValue(year, "trades")).toBe("3");
    expect(monthlyCellTone(jan, "winrate")).toBe("flat");
    expect(monthlyCellTone(feb, "winrate")).toBe("up");
    expect(monthlyCellTone(jan, "trades")).toBe("flat");
    expect(monthlyCellLevel(feb, "winrate")).toBe(4);
    expect(monthlyCellLevel(jan, "winrate")).toBe(0);
    expect(monthlyCellLevel(jan, "trades")).toBe(1);
    expect(monthlyCellLevel(feb, "trades")).toBe(1);
    expect(monthlyCellLevel(jan, "returns")).toBe(3);
  });

  it("switches the heatmap between returns, win rate and trades", () => {
    const view = render(<MonthlyHeatmap rows={ROWS} initialCapital={1000} />);
    expect(view.container.querySelector("[data-monthly-cell='2026-2']")?.textContent).toBe("+11.1%");
    fireEvent.click(view.container.querySelector("[data-monthly-mode='winrate']") as HTMLElement);
    expect(view.container.querySelector("[data-monthly-cell='2026-2']")?.textContent).toBe("100%");
    expect(view.container.querySelector("[data-monthly-cell='2026-1']")?.textContent).toBe("50%");
    expect(view.container.querySelector("[data-monthly-year='2026']")?.textContent).toBe("67%");
    fireEvent.click(view.container.querySelector("[data-monthly-mode='trades']") as HTMLElement);
    expect(view.container.querySelector("[data-monthly-cell='2026-1']")?.textContent).toBe("2");
    expect(view.container.querySelector("[data-monthly-cell='2026-2']")?.textContent).toBe("1");
    expect(view.container.querySelector("[data-monthly-year='2026']")?.textContent).toBe("3");
    fireEvent.click(view.container.querySelector("[data-monthly-mode='returns']") as HTMLElement);
    expect(view.container.querySelector("[data-monthly-cell='2026-2']")?.textContent).toBe("+11.1%");
  });
});

describe("rolling trade stats", () => {
  it("sorts the closed trades and skips rows without a date or a number", () => {
    const trades = rollingTrades([
      { closed_ts: "2026-01-20T00:00:00Z", pnl_net: 10 },
      { closed_ts: "bad", pnl_net: 999 },
      { closed_ts: "2026-01-10T00:00:00Z", pnl_net: "oops" },
      { closed_ts: "2026-01-05T00:00:00Z", pnl_net: -5, r_multiple: -0.5 },
    ]);
    expect(trades.length).toBe(2);
    expect(trades[0].pnl).toBe(-5);
    expect(trades[0].r).toBeCloseTo(-0.5, 6);
    expect(trades[1].r).toBeNull();
    expect(rollingTrades([])).toEqual([]);
  });

  it("computes the rolling profit factor, win rate and expectancy", () => {
    const view = rollingStats(TRADES, 20);
    expect(view.window).toBe(20);
    expect(view.trades).toBe(25);
    expect(view.points.length).toBe(6);
    const latest = view.latest!;
    expect(latest.index).toBe(25);
    expect(latest.profitFactor).toBeCloseTo(900 / 800, 6);
    expect(latest.winRate).toBeCloseTo(45, 6);
    expect(latest.expectancyR).toBeCloseTo(0.05, 6);
    expect(latest.net).toBe(100);
    expect(view.best?.profitFactor).toBeCloseTo(2, 6);
    expect(view.worst?.profitFactor).toBeCloseTo(900 / 800, 6);
    expect(view.aboveOnePct).toBeCloseTo(100, 6);
    expect(rollingPfText(latest)).toBe("1.13");
    expect(rollingPctText(latest.winRate)).toBe("45%");
    expect(rollingRText(latest.expectancyR)).toBe("+0.05 R");
  });

  it("marks a window with no losing trade as no loss", () => {
    const view = rollingStats(
      [
        { closed_ts: "2026-01-01T00:00:00Z", pnl_net: 10 },
        { closed_ts: "2026-01-02T00:00:00Z", pnl_net: 20 },
        { closed_ts: "2026-01-03T00:00:00Z", pnl_net: 30 },
      ],
      2,
    );
    expect(view.points.length).toBe(2);
    expect(view.points[0].noLoss).toBe(true);
    expect(view.points[0].profitFactor).toBeNull();
    expect(view.best).toBeNull();
    expect(view.worst).toBeNull();
    expect(view.aboveOnePct).toBe(0);
    expect(rollingPfText(view.points[0])).toBe("no loss");
    expect(rollingPfText(null)).toBe("—");
    expect(rollingPctText(null)).toBe("—");
    expect(rollingRText(null)).toBe("—");
  });

  it("builds a line path with the reference line", () => {
    const view = rollingStats(TRADES, 20);
    const path = rollingPath(view.points, "profitFactor", 640, 140, 8, 1);
    expect(path).not.toBeNull();
    expect(path!.d.startsWith("M8.0,")).toBe(true);
    expect(path!.d.split("L").length).toBe(6);
    expect(path!.min).toBeCloseTo(1, 6);
    expect(path!.max).toBeCloseTo(2, 6);
    expect(path!.refY).toBeCloseTo(132, 6);
    const rate = rollingPath(view.points, "winRate", 640, 140, 8, 50);
    expect(rate!.refY).toBeCloseTo(8, 6);
    expect(rollingPath(view.points.slice(0, 1), "profitFactor")).toBeNull();
    expect(rollingPath([], "winRate")).toBeNull();
  });
});

describe("rolling panel", () => {
  it("shows the latest stats, the charts and the last rows", () => {
    const view = render(<RollingPanel rows={TRADES} />);
    expect(view.container.querySelector("[data-rolling]")).not.toBeNull();
    expect(view.container.querySelector("[data-rolling-latest-pf]")?.textContent).toContain("1.13");
    expect(view.container.querySelector("[data-rolling-latest-winrate]")?.textContent).toContain("45%");
    expect(view.container.querySelector("[data-rolling-latest-r]")?.textContent).toContain("+0.05 R");
    expect(view.container.querySelector("[data-rolling-above-one]")?.textContent).toContain("100%");
    expect(view.container.querySelector("[data-rolling-chart='profitFactor'] svg")).not.toBeNull();
    expect(view.container.querySelector("[data-rolling-chart='winRate'] svg")).not.toBeNull();
    expect(view.container.querySelectorAll("[data-rolling-row]").length).toBe(6);
    expect(view.container.querySelector("[data-rolling-row='25']")?.textContent).toContain("1.13");
    fireEvent.click(view.container.querySelector("[data-rolling-window='10']") as HTMLElement);
    expect(view.container.querySelectorAll("[data-rolling-row]").length).toBe(8);
    expect(view.container.querySelector("[data-rolling-row='25']")?.textContent).toContain("0.73");
  });

  it("says when the book is too short for the window", () => {
    const view = render(<RollingPanel rows={TRADES.slice(0, 5)} />);
    expect(view.container.textContent).toContain("Need at least 20 closed trades for this window. The book has 5.");
  });

  it("says when there are no closed trades yet", () => {
    const view = render(<RollingPanel rows={[]} />);
    expect(view.container.textContent).toContain("No closed trades yet.");
  });
});

describe("Statistics tab for rolling stats", () => {
  it("opens the Rolling tab with the panel", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.trades).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Rolling" }));
    await waitFor(() => expect(document.querySelector("[data-rolling]")).not.toBeNull());
    expect(document.querySelector("[data-rolling]")?.textContent).toContain("The book has 3.");
  });
});
