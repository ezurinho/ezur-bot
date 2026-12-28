import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import {
  monthlyCellText,
  monthlyLevel,
  monthlyMoney,
  monthlyPct,
  monthlyReturns,
  monthlySummaryLine,
  monthlyTone,
} from "../monthly";
import { MonthlyHeatmap } from "../components/MonthlyHeatmap";
import { ResearchHistoryPanel } from "../components/ResearchHistoryPanel";

const api = vi.hoisted(() => ({
  stats: vi.fn(() =>
    Promise.resolve({
      closed: { trades: 3, impossible_durations: 0 },
      by_hour: {},
      by_weekday: {},
      by_month: {},
      by_side: {},
      by_day: {},
      equity: [
        { ts: "2026-01-02T00:00:00Z", equity: 25000 },
        { ts: "2026-01-05T00:00:00Z", equity: 27500 },
        { ts: "2026-01-08T00:00:00Z", equity: 24200 },
      ],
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
  researchHistory: vi.fn(async (): Promise<import("../types").ResearchHistoryInfo> => ({
      available: true,
      count: 2,
      tested: 25,
      passed: 1,
      best_round: "0.4.0",
      best_family: { family: "rsi_min", name: "RSI floor", source: "probe", passes: true, cagr7: 44.18, why: "x" },
      rounds: [
        {
          round: "0.4.0",
          tested: 13,
          passed: 1,
          ship: true,
          decision: "rsi_min",
          reason: "passed every bar",
          baseline_cagr7: 40.0,
          best: { family: "rsi_min", name: "RSI floor", source: "probe", passes: true, cagr7: 44.18, why: "x" },
          families: [],
          prior_trials: 100,
          seeded: 50,
        },
        {
          round: "0.20.0",
          tested: 12,
          passed: 0,
          ship: false,
          decision: "baseline",
          reason: "no proposal passed every bar",
          baseline_cagr7: 58.13,
          best: { family: "impulse", name: "Elder Impulse", source: "probe", passes: false, cagr7: 42.92, why: "y" },
          families: [],
          prior_trials: 234,
          seeded: 136,
        },
      ],
      note: "In-sample research, not a promise. The forward test stays the gate.",
    })),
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

describe("monthly returns heatmap", () => {
  it("groups the closed trades by month against the equity at the start of the month", () => {
    const view = monthlyReturns(ROWS, 1000);
    expect(view.years.length).toBe(2);
    expect(view.years[0].year).toBe(2025);
    expect(view.years[0].months[0]).toBeNull();
    const dec = view.years[0].months[11];
    expect(dec?.pnl).toBe(-100);
    expect(dec?.trades).toBe(1);
    expect(dec?.returnPct).toBeCloseTo(-10, 6);
    const jan = view.years[1].months[0];
    expect(jan?.pnl).toBe(50);
    expect(jan?.trades).toBe(2);
    expect(jan?.returnPct).toBeCloseTo((50 / 900) * 100, 6);
    const feb = view.years[1].months[1];
    expect(feb?.pnl).toBe(105);
    expect(feb?.returnPct).toBeCloseTo((105 / 950) * 100, 6);
    const year = view.years[1];
    expect(year.pnl).toBe(155);
    expect(year.trades).toBe(3);
    expect(year.returnPct).toBeCloseTo((155 / 900) * 100, 6);
    expect(year.best?.month).toBe(2);
    expect(year.worst?.month).toBe(1);
    expect(year.positive).toBe(2);
    expect(year.negative).toBe(0);
    expect(view.pnl).toBe(55);
    expect(view.trades).toBe(4);
    expect(view.best?.month).toBe(2);
    expect(view.best?.year).toBe(2026);
    expect(view.worst?.month).toBe(12);
    expect(view.worst?.year).toBe(2025);
    expect(view.positive).toBe(2);
    expect(view.negative).toBe(1);
  });

  it("ranks by money when there is no starting capital", () => {
    const view = monthlyReturns(ROWS, null);
    expect(view.years[0].months[11]?.returnPct).toBeNull();
    expect(view.best?.month).toBe(2);
    expect(view.worst?.month).toBe(12);
    expect(view.pnl).toBe(55);
  });

  it("skips rows without a date or a number and sorts by close time", () => {
    const view = monthlyReturns(
      [
        { closed_ts: "2026-01-20T00:00:00Z", pnl_net: 10 },
        { closed_ts: "bad", pnl_net: 999 },
        { closed_ts: "2026-01-10T00:00:00Z", pnl_net: "oops" },
        { closed_ts: "2026-01-05T00:00:00Z", pnl_net: -5 },
      ],
      100,
    );
    expect(view.trades).toBe(2);
    expect(view.pnl).toBe(5);
    expect(view.years[0].months[0]?.returnPct).toBeCloseTo(5, 6);
    expect(monthlyReturns([], 100).years).toEqual([]);
  });

  it("formats the cells in plain words", () => {
    expect(monthlyPct(5.5556)).toBe("+5.6%");
    expect(monthlyPct(-10)).toBe("-10.0%");
    expect(monthlyPct(null)).toBe("—");
    expect(monthlyMoney(1234.5)).toBe("+$1,234.50");
    expect(monthlyMoney(-100)).toBe("-$100.00");
    expect(monthlyMoney(0)).toBe("$0.00");
    expect(monthlyTone(5)).toBe("up");
    expect(monthlyTone(-1)).toBe("down");
    expect(monthlyTone(0)).toBe("flat");
    expect(monthlyTone(null, 50)).toBe("up");
    expect(monthlyLevel(0.5)).toBe(1);
    expect(monthlyLevel(3)).toBe(2);
    expect(monthlyLevel(7)).toBe(3);
    expect(monthlyLevel(12)).toBe(4);
    expect(monthlyLevel(0)).toBe(0);
    expect(monthlyLevel(null)).toBe(0);
    const view = monthlyReturns(ROWS, 1000);
    const feb = view.years[1].months[1];
    expect(feb && monthlyCellText(feb)).toBe("February 2026: +11.1% · +$105.00 · 1 trade · 100% wins");
    expect(monthlySummaryLine(view)).toBe(
      "3 months with trades · 2 up, 1 down · best Feb 2026 +11.1% · worst Dec 2025 -10.0%",
    );
  });

  it("renders the heatmap and shows the detail of a clicked month", () => {
    const view = render(<MonthlyHeatmap rows={ROWS} initialCapital={1000} />);
    expect(view.container.querySelector("[data-monthly]")).not.toBeNull();
    expect(view.container.querySelector("[data-monthly-cell='2026-2']")?.textContent).toBe("+11.1%");
    expect(view.container.querySelector("[data-monthly-cell='2025-12']")?.textContent).toBe("-10.0%");
    expect(view.container.querySelector("[data-monthly-year='2026']")?.textContent).toBe("+17.2%");
    expect(view.container.querySelector("[data-monthly-summary]")?.textContent).toContain("3 months with trades");
    expect(view.container.querySelector("[data-monthly-detail]")).toBeNull();
    fireEvent.click(view.container.querySelector("[data-monthly-cell='2026-2']") as HTMLElement);
    expect(view.container.querySelector("[data-monthly-detail]")?.textContent).toBe(
      "February 2026: +11.1% · +$105.00 · 1 trade · 100% wins",
    );
  });

  it("says when there are no closed trades yet", () => {
    const view = render(<MonthlyHeatmap rows={[]} initialCapital={1000} />);
    expect(view.container.textContent).toContain("No closed trades yet.");
  });
});

describe("research history panel", () => {
  it("lists the rounds with the best family and the decision", async () => {
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.querySelector("[data-research-round='0.20.0']")).not.toBeNull());
    expect(view.container.querySelector("[data-research-summary]")?.textContent).toContain(
      "2 rounds · 25 families tested · 1 passed · best rsi_min 44.18% in round 0.4.0",
    );
    const latest = view.container.querySelector("[data-research-round='0.20.0']");
    expect(latest?.textContent).toContain("impulse");
    expect(latest?.textContent).toContain("42.92%");
    expect(latest?.textContent).toContain("Baseline kept");
    const old = view.container.querySelector("[data-research-round='0.4.0']");
    expect(old?.textContent).toContain("Shipped rsi_min");
    expect(view.container.textContent).toContain("In-sample research, not a promise.");
  });

  it("says when the history cannot be loaded", async () => {
    api.researchHistory.mockRejectedValueOnce(new Error("boom"));
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.textContent).toContain("Research history could not be loaded."));
  });

  it("says when there is no round yet", async () => {
    api.researchHistory.mockResolvedValueOnce({ available: false });
    const view = render(<ResearchHistoryPanel />);
    await waitFor(() => expect(view.container.textContent).toContain("No research round with proposals yet."));
  });
});

describe("Statistics tabs for monthly returns and research history", () => {
  it("opens the Monthly tab with the heatmap", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.trades).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Monthly" }));
    await waitFor(() => expect(document.querySelector("[data-monthly]")).not.toBeNull());
    const cell = document.querySelector("[data-monthly-cell='2026-1']") as HTMLElement;
    expect(cell).not.toBeNull();
    fireEvent.click(cell);
    expect(document.querySelector("[data-monthly-detail]")?.textContent).toBe(
      "January 2026: — · +$500.00 · 3 trades · 67% wins",
    );
  });

  it("opens the Research tab with the history panel", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.stats).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Research" }));
    await waitFor(() => expect(document.querySelector("[data-research-history]")).not.toBeNull());
    await waitFor(() => expect(document.querySelector("[data-research-round='0.20.0']")).not.toBeNull());
  });
});
