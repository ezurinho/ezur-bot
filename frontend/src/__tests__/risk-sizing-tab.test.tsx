import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  stats: vi.fn(() =>
    Promise.resolve({
      closed: { trades: 20, impossible_durations: 0 },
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
  trades: vi.fn(() => Promise.resolve([])),
  streaks: vi.fn(() => Promise.resolve(null)),
  ratios: vi.fn(() => Promise.resolve(null)),
  capture: vi.fn(() => Promise.resolve(null)),
  exits: vi.fn(() => Promise.resolve(null)),
  excursions: vi.fn(() => Promise.resolve(null)),
  costStress: vi.fn(() => Promise.resolve(null)),
  benchmark: vi.fn(() => Promise.resolve(null)),
  riskSizing: vi.fn(() =>
    Promise.resolve({
      trades: 20,
      measured: 20,
      unmeasured: 0,
      wins: 10,
      losses: 10,
      flats: 0,
      initial_capital: 25000,
      current_risk_pct: 1,
      win_rate: 0.5,
      loss_rate: 0.5,
      avg_win_r: 2,
      avg_loss_r: 1,
      payoff: 2,
      expectancy_r: 0.5,
      kelly_pct: 25,
      half_kelly_pct: 12.5,
      quarter_kelly_pct: 6.25,
      levels: [
        {
          risk_pct: 1,
          ruin_probability: 0.02,
          loss_probability: 0.3,
          median_final_multiple: 1.25,
          p05_final_multiple: 0.82,
          p95_final_multiple: 1.9,
          median_max_drawdown_pct: 8.4,
          p95_max_drawdown_pct: 21.5,
          expected_growth_pct: 0.5,
        },
      ],
      runs: 500,
      horizon: 100,
      ruin_pct: 20,
      seed: 1,
      ready: true,
      small_sample: false,
      method: "bootstrap-fixed-fraction",
      note: "resamples the closed book as R multiples: a stress map, not a forecast",
    }),
  ),
  statsSummaryCsvUrl: vi.fn(() => "/api/stats/summary.csv"),
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { StatsPage } from "../pages/Stats";
import { ThemeProvider } from "../theme";

beforeEach(() => {
  vi.clearAllMocks();
});

describe("Statistics risk sizing wiring", () => {
  it("loads the risk sizing card on the Performance tab", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.riskSizing).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Performance" }));
    await waitFor(() => expect(document.querySelector("[data-risk-sizing]")).not.toBeNull());
    const card = document.querySelector("[data-risk-sizing]");
    expect(card?.textContent).toContain("Risk sizing");
    expect(card?.textContent).toContain("Full Kelly is 25.00%");
    expect(card?.textContent).toContain("25.00%");
    expect(document.querySelector("[data-risk-level='1']")?.getAttribute("data-current")).toBe(
      "true",
    );
  });
});
