import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  stats: vi.fn(() =>
    Promise.resolve({
      closed: { trades: 2, impossible_durations: 0 },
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
  excursions: vi.fn(() =>
    Promise.resolve({
      trades: 2,
      covered: 2,
      uncovered: 0,
      misaligned: 0,
      no_risk: 0,
      invalid: 0,
      measured: 2,
      unmeasured: 0,
      available: true,
      reason: null,
      source: "engine",
      timeframe: "4h",
      symbol: "BTC",
      ready: false,
      avg_mfe_r: 2.4,
      avg_mae_r: 0.4,
      avg_realized_r: 1.6,
      winners: {
        count: 1,
        avg_mfe_r: 2.4,
        avg_mae_r: 0.4,
        avg_realized_r: 1.6,
        avg_giveback_r: 0.8,
        avg_capture_pct: 66.7,
        pct_went_negative: 100,
      },
      losers: { count: 1, avg_mfe_r: 0.6, avg_mae_r: 1.2, avg_realized_r: -1.2 },
      stopped: { count: 1, avg_mfe_r: 0.6, avg_mae_r: 1.2, pct_mfe_above_half_r: 100 },
      left_on_table_r: 0.8,
      rows: [],
      rows_total: 0,
      rows_truncated: false,
      note: "MFE and MAE use the high and low of each candle.",
    }),
  ),
  costStress: vi.fn(() =>
    Promise.resolve({
      trades: 2,
      measured: 2,
      unmeasured: 0,
      initial_capital: 25000,
      net_total: 20,
      net_total_pct: 0.08,
      fees_total: 15,
      net_before_fees: 35,
      fees_per_trade: 7.5,
      fees_share_of_gross_pct: 42.9,
      break_even_fee_multiple: 2.33,
      profitable_before_fees: true,
      scenarios: [
        { multiple: 1, net: 20, delta: 0, net_pct: 0.08, profit_factor: 2, wins: 1, losses: 1, measured: 2 },
      ],
      slippage_scenarios: [
        { bps_per_side: 1, extra_cost: 0.4, net: 19.6, delta: -0.4, net_pct: 0.08, profit_factor: 1.96, wins: 1, losses: 1, measured: 2, skipped: 0 },
      ],
      slippage_skipped: 0,
      ready: false,
      note: "Scales the fees saved on each trade.",
    }),
  ),
  benchmark: vi.fn(() =>
    Promise.resolve({
      available: true,
      reason: null,
      symbol: "BTC",
      timeframe: "4h",
      source: "engine",
      trades: 2,
      measured: 2,
      unmeasured: 0,
      initial_capital: 25000,
      ready: false,
      window: {
        start_ts: "2026-01-15T10:00:00Z",
        end_ts: "2026-01-15T13:00:00Z",
        start_price: 100,
        end_price: 110,
        bars: 4,
      },
      bot_pnl: 20,
      bot_return_pct: 0.08,
      buy_hold_pnl: 2500,
      buy_hold_return_pct: 10,
      difference_pct: -9.92,
      outperformed: false,
      bot_max_drawdown_pct: 1.9,
      buy_hold_max_drawdown_pct: 0.95,
      note: "Buy and hold buys at the open of the first trade candle.",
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

describe("Statistics page wiring", () => {
  it("loads the three review cards on the Review tab", async () => {
    render(
      <ThemeProvider>
        <StatsPage />
      </ThemeProvider>,
    );
    await waitFor(() => expect(api.excursions).toHaveBeenCalled());
    await waitFor(() => expect(api.costStress).toHaveBeenCalled());
    await waitFor(() => expect(api.benchmark).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("button", { name: "Review" }));
    await waitFor(() => expect(document.querySelector("[data-excursions]")).not.toBeNull());
    expect(document.querySelector("[data-excursions]")?.textContent).toContain("Trade excursions");
    expect(document.querySelector("[data-excursions]")?.textContent).toContain("2.40R");
    expect(document.querySelector("[data-cost-stress]")?.textContent).toContain("Cost stress");
    expect(document.querySelector("[data-cost-stress]")?.textContent).toContain("Break-even at 2.33x fees.");
    expect(document.querySelector("[data-benchmark]")?.textContent).toContain("Versus buy and hold");
    expect(document.querySelector("[data-benchmark]")?.textContent).toContain("Buy and hold beat the bot by 9.92 points.");
  });
});
