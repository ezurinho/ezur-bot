import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { api } = vi.hoisted(() => ({
  api: {
    portfolio: vi.fn(),
  },
}));

vi.mock("../api", () => ({ api }));

import { PortfolioCard } from "../components/PortfolioCard";

const PAYLOAD = {
  available: true,
  window: { start: "2020-01-01", end: "2026-12-01", holdout: "sealed" },
  start_capital: 25000,
  target_per_year: 24000,
  note: "Equal-risk replay of the closed books. The passing coins are chosen with the full window, so the passing lines are an in-sample selection.",
  passing: ["BTC", "ETH", "XRP", "ETC", "SOL", "NEAR", "AVAX", "FIL"],
  variants: [
    {
      id: "btc_alone",
      name: "BTC alone",
      summary: "The balanced candidate on BTC, the 0.2.75 baseline.",
      slots: 1,
      risk_pct: 1,
      trades: 212,
      profit_factor: 2.143,
      pnl_net: 44716.54,
      avg_year: 6388.08,
      cagr_pct: 15.78,
      max_drawdown_pct: 13.41,
      peak_drawdown_pct: 7.33,
      losing_years: [2025],
      capital_for_24k: 93925,
    },
    {
      id: "portfolio_pass_vol20",
      name: "Passing, 5 slots, vol 20%",
      summary: "Same trades with the volatility target at 20% a year.",
      slots: 5,
      risk_pct: 1,
      trades: 1391,
      profit_factor: 1.768,
      pnl_net: 87663.62,
      avg_year: 12523.37,
      cagr_pct: 24,
      max_drawdown_pct: 47.68,
      peak_drawdown_pct: 11.5,
      losing_years: [],
      capital_for_24k: 47910,
    },
  ],
  coins: [
    {
      symbol: "BTC",
      trades: 214,
      win_rate: 0.3178,
      profit_factor: 2.096,
      pnl_net: 43330.78,
      max_drawdown_pct: 13.14,
      avg_year: 6190.11,
      cagr_pct: 15.45,
      losing_years: [2025],
    },
  ],
  walk_forward_coins: {
    rows: [
      { year: 2023, passing: [], trades: 0, pnl: 0, profit_factor: 0, start_equity: 25000, end_equity: 25000 },
      {
        year: 2024,
        passing: ["ALGO", "AVAX", "BTC", "ETC", "ETH", "SOL", "XRP"],
        trades: 203,
        pnl: 17009.17,
        profit_factor: 1.81,
        start_equity: 25000,
        end_equity: 42009.17,
      },
    ],
    total_pnl: 22670.57,
    end_equity: 47670.57,
    return_pct: 90.68,
    years: 3,
    cagr_pct: 24,
  },
};

beforeEach(() => {
  vi.clearAllMocks();
  api.portfolio.mockResolvedValue(PAYLOAD);
});

describe("portfolio card", () => {
  it("shows the variants, the passing coins and the walk-forward list", async () => {
    render(<PortfolioCard />);

    await screen.findByText("BTC alone");
    expect(screen.getByText("Passing, 5 slots, vol 20%")).toBeInTheDocument();
    expect(screen.getByText("+$6,388")).toBeInTheDocument();
    expect(screen.getByText("+$12,523")).toBeInTheDocument();
    expect(screen.getByText("$93,925")).toBeInTheDocument();
    expect(screen.getByText("$47,910")).toBeInTheDocument();
    expect(screen.getByText("8 passing coins")).toBeInTheDocument();
    expect(screen.getByText("+$43,331")).toBeInTheDocument();
    expect(screen.getByText("ALGO, AVAX, BTC, ETC, ETH, SOL, XRP")).toBeInTheDocument();
    expect(screen.getByText(/in-sample selection/)).toBeInTheDocument();
    expect(screen.getByText(/\+90\.7%/)).toBeInTheDocument();
  });

  it("shows a plain error when the replay cannot be read", async () => {
    api.portfolio.mockRejectedValueOnce(new Error("offline"));
    render(<PortfolioCard />);
    await screen.findByText("could not read the portfolio replay");
  });
});
