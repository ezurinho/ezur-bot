import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DEFAULT_PAPER_GOAL, paperGoalEtaDays, paperGoalEtaLine, paperGoalPfVsTarget } from "../paperGoal";
import { drawdownDays, drawdownEpisodes, drawdownSummary, topDrawdowns } from "../drawdown";
import {
  mulberry32,
  simulateWhatIf,
  whatIfChance,
  whatIfCurvePath,
  whatIfRisk,
  whatIfTrades,
} from "../whatIf";
import { DrawdownPanel } from "../components/DrawdownPanel";
import { WhatIfPanel } from "../components/WhatIfPanel";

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
        { ts: "2026-01-12T00:00:00Z", equity: 26400 },
        { ts: "2026-01-15T00:00:00Z", equity: 28600 },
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
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { StatsPage } from "../pages/Stats";
import { ThemeProvider } from "../theme";

beforeEach(() => {
  vi.clearAllMocks();
});

describe("paper goal: PF against the target and days to go", () => {
  it("counts the days at the backtest pace while there are no trades", () => {
    expect(paperGoalEtaDays(DEFAULT_PAPER_GOAL)).toBe(112);
    expect(paperGoalEtaLine(DEFAULT_PAPER_GOAL)).toBe(
      "About 112 days to go at the backtest pace (about 2.5 trades a week).",
    );
  });

  it("uses the server pace when there is one", () => {
    const goal = { ...DEFAULT_PAPER_GOAL, trades: 10, eta_days: 30, trades_per_day: 0.5 };
    expect(paperGoalEtaDays(goal)).toBe(30);
    expect(paperGoalEtaLine(goal)).toBe("About 30 days to go at this pace.");
  });

  it("falls back to the pace so far without eta_days", () => {
    const goal = { ...DEFAULT_PAPER_GOAL, trades: 10, eta_days: null, trades_per_day: 0.5 };
    expect(paperGoalEtaDays(goal)).toBe(60);
    expect(paperGoalEtaLine(goal)).toBe("About 60 days to go at this pace.");
  });

  it("says nothing is left once the test is full", () => {
    const goal = { ...DEFAULT_PAPER_GOAL, trades: 40, reached: true, status: "passed" as const };
    expect(paperGoalEtaDays(goal)).toBe(0);
    expect(paperGoalEtaLine(goal)).toBe("All trades closed.");
  });

  it("compares the profit factor with the 1.335 target", () => {
    const empty = paperGoalPfVsTarget(DEFAULT_PAPER_GOAL);
    expect(empty.tone).toBe("none");
    expect(empty.text).toBe("PF — vs 1.335 target: no closed trade yet.");
    const winsOnly = paperGoalPfVsTarget({ ...DEFAULT_PAPER_GOAL, trades: 1, has_wins: true });
    expect(winsOnly.text).toBe("PF — vs 1.335 target: no losing trade yet.");
    const good = paperGoalPfVsTarget({ ...DEFAULT_PAPER_GOAL, trades: 5, profit_factor: 1.5 });
    expect(good.tone).toBe("good");
    expect(good.diff).toBeCloseTo(0.17, 6);
    expect(good.text).toBe("PF 1.50 vs 1.335 target: 0.17 above.");
    const bad = paperGoalPfVsTarget({ ...DEFAULT_PAPER_GOAL, trades: 5, profit_factor: 1.2 });
    expect(bad.tone).toBe("bad");
    expect(bad.text).toBe("PF 1.20 vs 1.335 target: 0.13 under.");
  });
});

describe("drawdown episodes", () => {
  const points = [
    { ts: "2026-01-01T00:00:00Z", equity: 1000 },
    { ts: "2026-01-11T00:00:00Z", equity: 1200 },
    { ts: "2026-01-21T00:00:00Z", equity: 900 },
    { ts: "2026-02-05T00:00:00Z", equity: 1100 },
    { ts: "2026-02-10T00:00:00Z", equity: 1250 },
    { ts: "2026-02-20T00:00:00Z", equity: 1000 },
  ];

  it("finds the dips, their depth and their dates", () => {
    const episodes = drawdownEpisodes(points, 1000);
    expect(episodes.length).toBe(2);
    expect(episodes[0].depthPct).toBeCloseTo(25, 6);
    expect(episodes[0].recovered).toBe(true);
    expect(episodes[0].daysToTrough).toBe(10);
    expect(episodes[0].daysToRecover).toBe(20);
    expect(episodes[0].daysTotal).toBe(30);
    expect(episodes[1].recovered).toBe(false);
    expect(episodes[1].depthPct).toBeCloseTo(20, 6);
    expect(episodes[1].recoveryTs).toBeNull();
  });

  it("starts the peak at the initial capital so a losing first trade counts", () => {
    const episodes = drawdownEpisodes(
      [
        { ts: "2026-01-01T00:00:00Z", equity: 950 },
        { ts: "2026-01-03T00:00:00Z", equity: 1000 },
      ],
      1000,
    );
    expect(episodes.length).toBe(1);
    expect(episodes[0].depthPct).toBeCloseTo(5, 6);
    expect(episodes[0].peakIndex).toBe(-1);
    expect(episodes[0].peakTs).toBeNull();
    expect(episodes[0].recovered).toBe(true);
  });

  it("summarises the worst, the longest and the time under water", () => {
    const summary = drawdownSummary(points, 1000);
    expect(summary.maxDepthPct).toBeCloseTo(25, 6);
    expect(summary.worst?.troughTs).toBe("2026-01-21T00:00:00Z");
    expect(summary.longest?.peakTs).toBe("2026-01-11T00:00:00Z");
    expect(summary.currentPct).toBeCloseTo(20, 6);
    expect(summary.currentDays).toBe(10);
    expect(summary.timeUnderPct).toBeCloseTo((3 / 6) * 100, 6);
    expect(summary.avgDepthPct).toBeCloseTo(22.5, 6);
    expect(summary.recoveredCount).toBe(1);
    expect(topDrawdowns(summary.episodes, 1)[0].depthPct).toBeCloseTo(25, 6);
  });

  it("returns nothing for a curve that never falls", () => {
    const summary = drawdownSummary(
      [
        { ts: "2026-01-01T00:00:00Z", equity: 1000 },
        { ts: "2026-01-02T00:00:00Z", equity: 1100 },
      ],
      1000,
    );
    expect(summary.episodes).toEqual([]);
    expect(summary.worst).toBeNull();
    expect(summary.maxDepthPct).toBe(0);
    expect(summary.currentPct).toBe(0);
  });

  it("formats days in plain words", () => {
    expect(drawdownDays(0)).toBe("under a day");
    expect(drawdownDays(1)).toBe("1 day");
    expect(drawdownDays(12.4)).toBe("12 days");
  });

  it("renders the drawdown panel with the worst dip and the table", () => {
    const view = render(<DrawdownPanel points={points} baseline={1000} />);
    expect(view.container.querySelector("[data-drawdown]")).not.toBeNull();
    expect(view.container.querySelector("[data-drawdown-worst]")?.textContent).toContain("25.0%");
    expect(view.container.querySelector("[data-drawdown-now]")?.textContent).toContain("20.0%");
    expect(view.container.querySelectorAll("[data-drawdown-episode]").length).toBe(2);
    expect(view.container.textContent).toContain("2026-01-11");
    expect(view.container.textContent).toContain("still open");
  });

  it("says when there is nothing to measure yet", () => {
    const view = render(<DrawdownPanel points={[{ ts: "2026-01-01T00:00:00Z", equity: 1000 }]} />);
    expect(view.container.textContent).toContain("At least two closed trades are needed");
  });
});

describe("what-if simulator", () => {
  const trades = whatIfTrades([
    { r_multiple: 1, closed_ts: "2026-01-02T00:00:00Z" },
    { r_multiple: -1, closed_ts: "2026-01-05T00:00:00Z" },
    { r_multiple: 2, closed_ts: "2026-01-08T00:00:00Z" },
    { r_multiple: 0, closed_ts: "2026-01-09T00:00:00Z" },
    { r_multiple: 1.5, closed_ts: "2026-01-10T00:00:00Z" },
    { r_multiple: "bad", closed_ts: "2026-01-11T00:00:00Z" },
  ]);

  it("keeps the trades with an R multiple in close order", () => {
    expect(trades.length).toBe(5);
    expect(trades.map((trade) => trade.r_multiple)).toEqual([1, -1, 2, 0, 1.5]);
  });

  it("replays the R sequence at a fixed risk share of the equity", () => {
    const result = simulateWhatIf(trades, { capital: 10_000, riskPct: 1 });
    expect(result.trades).toBe(5);
    expect(result.finalEquity).toBeCloseTo(10_351.9647, 2);
    expect(result.totalReturnPct).toBeCloseTo(3.5196, 3);
    expect(result.maxDrawdownPct).toBeCloseTo(1, 6);
    expect(result.worstStreak).toBe(1);
    expect(result.nextRiskMoney).toBeCloseTo(103.5196, 3);
    expect(result.points.length).toBe(5);
    expect(result.points[0].equity).toBeCloseTo(10_100, 6);
  });

  it("scales the money with the capital and the risk", () => {
    const small = simulateWhatIf(trades, { capital: 5_000, riskPct: 1 });
    const big = simulateWhatIf(trades, { capital: 10_000, riskPct: 1 });
    expect(big.finalEquity).toBeCloseTo(small.finalEquity * 2, 6);
    const risky = simulateWhatIf(trades, { capital: 10_000, riskPct: 2 });
    expect(risky.maxDrawdownPct).toBeGreaterThan(simulateWhatIf(trades, { capital: 10_000, riskPct: 1 }).maxDrawdownPct);
  });

  it("stops at zero when the equity is gone", () => {
    const ruin = simulateWhatIf(
      [
        { r_multiple: -50, closed_ts: "2026-01-02T00:00:00Z" },
        { r_multiple: 1, closed_ts: "2026-01-03T00:00:00Z" },
      ],
      { capital: 10_000, riskPct: 2 },
    );
    expect(ruin.ruined).toBe(true);
    expect(ruin.finalEquity).toBe(0);
    expect(ruin.trades).toBe(1);
  });

  it("shuffles the same trades with a fixed seed", () => {
    const first = mulberry32(1);
    const second = mulberry32(1);
    expect(first()).toBe(second());
    const risk = whatIfRisk(trades, { capital: 10_000, riskPct: 1 }, 50, 1);
    const again = whatIfRisk(trades, { capital: 10_000, riskPct: 1 }, 50, 1);
    expect(risk).toEqual(again);
    expect(risk.runs).toBe(50);
    expect(risk.chanceDrawdown20).toBeGreaterThanOrEqual(0);
    expect(risk.chanceDrawdown20).toBeLessThanOrEqual(1);
    expect(risk.chanceLoss).toBeGreaterThanOrEqual(0);
    expect(risk.chanceLoss).toBeLessThanOrEqual(1);
    expect(risk.medianFinal).toBeGreaterThan(0);
    expect(risk.p05Final).toBeLessThanOrEqual(risk.p95Final);
  });

  it("draws the curve and words the chance", () => {
    const result = simulateWhatIf(trades, { capital: 10_000, riskPct: 1 });
    const curve = whatIfCurvePath(result.points, 10_000);
    expect(curve).not.toBeNull();
    expect(curve?.d.startsWith("M")).toBe(true);
    expect(curve?.area.endsWith("Z")).toBe(true);
    expect(curve?.zeroY).toBeGreaterThan(0);
    expect(whatIfCurvePath([], 10_000)).toBeNull();
    expect(whatIfChance(0)).toBe("0%");
    expect(whatIfChance(0.002)).toBe("under 1%");
    expect(whatIfChance(0.42)).toBe("about 42%");
    expect(whatIfChance(0.999)).toBe("over 99%");
  });

  it("renders the sliders and moves the final equity with the capital", () => {
    const view = render(
      <WhatIfPanel
        rows={[
          { r_multiple: 1, closed_ts: "2026-01-02T00:00:00Z" },
          { r_multiple: -1, closed_ts: "2026-01-05T00:00:00Z" },
          { r_multiple: 2, closed_ts: "2026-01-08T00:00:00Z" },
        ]}
        initialCapital={25_000}
      />,
    );
    const capital = view.container.querySelector("[data-whatif-capital]") as HTMLInputElement;
    const risk = view.container.querySelector("[data-whatif-risk]") as HTMLInputElement;
    expect(capital.value).toBe("25000");
    expect(risk.value).toBe("1");
    const before = view.container.querySelector("[data-whatif-final]")?.textContent ?? "";
    fireEvent.change(capital, { target: { value: "50000" } });
    const after = view.container.querySelector("[data-whatif-final]")?.textContent ?? "";
    expect(after).not.toBe(before);
    expect(view.container.querySelector("[data-whatif-curve]")).not.toBeNull();
    expect(view.container.querySelector("[data-whatif-ruin]")?.textContent).toContain("shuffled orders");
    fireEvent.change(risk, { target: { value: "2" } });
    expect(view.container.querySelector("[data-whatif-risk-value]")?.textContent).toBe("2.00%");
  });

  it("says when there are no closed trades yet", () => {
    const view = render(<WhatIfPanel rows={[]} />);
    expect(view.container.textContent).toContain("No closed trade with an R multiple yet.");
  });
});

describe("Statistics tabs for drawdown and what-if", () => {
  it("opens the Drawdown tab with the panel", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.stats).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Drawdown" }));
    await waitFor(() => expect(document.querySelector("[data-drawdown]")).not.toBeNull());
    expect(document.querySelector("[data-drawdown-worst]")?.textContent).toContain("12.0%");
  });

  it("opens the What-if tab with the simulator", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.trades).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "What-if" }));
    await waitFor(() => expect(document.querySelector("[data-whatif]")).not.toBeNull());
    expect(document.querySelector("[data-whatif-capital]")).not.toBeNull();
    expect(document.querySelector("[data-whatif-risk]")).not.toBeNull();
    expect(document.querySelector("[data-whatif-final]")?.textContent).toContain("25,497.45");
  });
});
