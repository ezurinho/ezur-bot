import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { AnnualBacktestResponse } from "../api";

const { api } = vi.hoisted(() => ({
  api: {
    annualBacktest: vi.fn(),
    runAnnualBacktest: vi.fn(),
  },
}));

vi.mock("../api", () => ({ api }));

import { AnnualBacktestCard } from "../components/AnnualBacktestCard";

function report(): AnnualBacktestResponse {
  return {
    available: true,
    generated_at: "2026-12-23T00:00:00+00:00",
    dataset: {
      name: "BTC-USDT-SWAP_4h.csv",
      id: "abc",
      rows: 15289,
      first_ts: "2020-01-01T00:00:00+00:00",
      last_ts: "2026-12-23T20:00:00+00:00",
      sha256: "abc",
    },
    window: { start: "2020-01-01T00:00:00+00:00", end: "2026-12-01" },
    strategy: { id: "channel_trend", version: "0.1.0" },
    initial_capital: 25_000,
    risk_per_trade_pct: 0.5,
    breakeven_at_r: 1,
    fee_taker_bps: 5,
    years: [
      {
        year: 2024,
        trades: 25,
        wins: 5,
        losses: 20,
        win_rate: 0.2,
        profit_factor: 2.49,
        pnl_net: 2562.87,
        return_pct: 8.91,
        max_drawdown: 1393.18,
        max_drawdown_pct: 4.84,
        fees: 99.65,
        start_equity: 28_778.11,
        end_equity: 31_340.98,
      },
      {
        year: 2025,
        trades: 18,
        wins: 2,
        losses: 16,
        win_rate: 0.111,
        profit_factor: 1.36,
        pnl_net: 529.75,
        return_pct: 1.69,
        max_drawdown: 661.39,
        max_drawdown_pct: 2.11,
        fees: 99.19,
        start_equity: 31_340.98,
        end_equity: 31_870.73,
      },
    ],
    total: {
      year: 0,
      trades: 43,
      wins: 7,
      losses: 36,
      win_rate: 0.163,
      profit_factor: 1.75,
      pnl_net: 3092.62,
      return_pct: 12.37,
      max_drawdown: 1393.18,
      max_drawdown_pct: 5.57,
      fees: 198.84,
      start_equity: 25_000,
      end_equity: 28_092.62,
    },
    average: {
      years: 2,
      trades: 21.5,
      win_rate: 0.1555,
      profit_factor: 1.925,
      pnl_net: 1546.31,
      return_pct: 5.3,
      cagr_pct: 6.0,
    },
    best_year: 2024,
    worst_year: 2025,
    losing_years: [],
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  api.annualBacktest.mockResolvedValue({ available: false });
  api.runAnnualBacktest.mockResolvedValue(report());
});

describe("annual backtest card", () => {
  it("offers the run button when there is no report yet", async () => {
    render(<AnnualBacktestCard />);
    const button = await screen.findByRole("button", { name: "Run annual backtest" });
    expect(screen.getByText(/No annual backtest yet/)).toBeInTheDocument();

    fireEvent.click(button);

    await waitFor(() => expect(api.runAnnualBacktest).toHaveBeenCalledTimes(1));
    await screen.findByText("Average per year");
    expect(screen.getByText("2024")).toBeInTheDocument();
    expect(screen.getByText("2025")).toBeInTheDocument();
    expect(screen.getByText("+$2,563")).toBeInTheDocument();
    expect(screen.getByText("+8.91%")).toBeInTheDocument();
    expect(screen.getByText("2.49")).toBeInTheDocument();
    expect(screen.getByText("none")).toBeInTheDocument();
  });

  it("shows the saved report without running again", async () => {
    api.annualBacktest.mockResolvedValue(report());
    render(<AnnualBacktestCard />);

    await screen.findByText("Average per year");
    expect(api.runAnnualBacktest).not.toHaveBeenCalled();
    expect(screen.getByText("+$1,546 · +5.30%")).toBeInTheDocument();
    expect(screen.getByText("+6.00%")).toBeInTheDocument();
    expect(screen.getByText("2020-01-01 → 2026-12-01")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Run again" })).toBeInTheDocument();
  });

  it("shows the primary coin and the Monte Carlo block", async () => {
    api.annualBacktest.mockResolvedValue({
      ...report(),
      primary: "ETH",
      monte_carlo: {
        runs: 2000,
        trades_per_year: 31,
        risk_pct: 1,
        seed: 1,
        return_pct: { p5: -6.9, p25: 2.72, median: 12.29, p75: 27.8, p95: 58.02 },
        max_drawdown_pct: { median: 5.38, p95: 10.38 },
        chance_losing_year: 0.19,
        chance_drawdown_over_20: 0,
        chance_ruin: 0,
        ruin_pct: 50,
      },
    });
    render(<AnnualBacktestCard />);

    await screen.findByText("Average per year");
    expect(screen.getByText("ETH · saved profile")).toBeInTheDocument();
    const block = document.querySelector("[data-annual-monte-carlo]");
    expect(block).not.toBeNull();
    expect(block).toHaveTextContent("Monte Carlo, 2000 runs of 31 trades at 1% risk");
    expect(block).toHaveTextContent("-6.90% to +58.02%, median +12.29%");
    expect(block).toHaveTextContent("losing year 19%");
    expect(block).toHaveTextContent("median drawdown 5.4%");
  });

  it("shows the error in plain words when the run fails", async () => {
    api.runAnnualBacktest.mockRejectedValueOnce(new Error("422: invalid dataset"));
    render(<AnnualBacktestCard />);

    fireEvent.click(await screen.findByRole("button", { name: "Run annual backtest" }));

    await waitFor(() => {
      expect(screen.getByText("422: invalid dataset")).toBeInTheDocument();
    });
  });
});
