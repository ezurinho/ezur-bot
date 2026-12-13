import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { BacktestRunResponse } from "../api";
import type { Review2025 } from "../types";

const api = vi.hoisted(() => ({
  review2025: vi.fn(),
  runBacktest: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

vi.mock("../components/EquityChart", () => ({
  EquityChart: ({ points }: { points: { ts: string; equity: number }[] }) => (
    <div data-review-equity-chart data-points={points.length} />
  ),
}));

import { Review2025Card } from "../components/Review2025Card";

const review = {
  window: { from: "2025-01-01", to: "2026-01-01" },
  dataset: "data/BTC_15m_2025.csv",
  config_hash: "6a599496fbf3a324",
  rows: [],
  note: "only closed",
  capital_source: "25.000 $",
  benchmark: { method: "opening to closing", daily_closes: 365 },
  equity: {
    points: [
      { ts: "2025-01-01T00:00:00+00:00", equity: 25_000 },
      { ts: "2025-12-31T23:59:59+00:00", equity: 25_107.61 },
    ],
    note: "only closed",
    source: "data/research/promotion/profile-15m-2025-spot-gates-equity.json",
  },
} as unknown as Review2025;

const result = {
  run_id: "abc123",
  dataset_id: "d".repeat(64),
  config_hash: "6a599496fbf3a324",
  run_group: null,
  trades: 132,
  metrics: {
    win_rate: 0.523,
    profit_factor: 1.03,
    expectancy_r: 0.028,
    expectancy_ci80_low: -0.086,
    pnl_net: 107.61,
    fees: 254.22,
    max_drawdown: 947.26,
  },
  metrics_closed: {
    max_drawdown: 947.26,
  },
  verdict: "RECHAZADA",
  validation: {
    verdict: "RECHAZADA",
    failed: ["G5", "G6"],
    not_measured: ["G12", "G13"],
    outcomes: [
      {
        id: "G5",
        description: "Esperanza",
        status: "fail",
        measured: 0.028,
        threshold: "> 0",
        detail: "esperanza +0.028 R",
      },
      {
        id: "G6",
        description: "Drawdown",
        status: "fail",
        measured: 947.26,
        threshold: "< 3 %",
        detail: "DD 3.79 %",
      },
      {
        id: "G12",
        description: "Walk-forward",
        status: "not_measured",
        measured: null,
        threshold: ">= 2 years",
        detail: "needs two years of data",
      },
      {
        id: "G13",
        description: "OOS trades",
        status: "not_measured",
        measured: null,
        threshold: ">= 30",
        detail: "needs 30 out-of-sample trades",
      },
    ],
  },
  experiment_id: "exp-1",
} as unknown as BacktestRunResponse;

beforeEach(() => {
  api.review2025.mockReset();
  api.runBacktest.mockReset();
  api.review2025.mockResolvedValue(review);
});

describe("2025 backtest from the panel", () => {
  it("uses the current dataset, window, profile and doors", async () => {
    api.runBacktest.mockResolvedValue(result);
    const { container } = render(<Review2025Card />);

    await waitFor(() => {
      expect(container.querySelector('[data-review="ready"]')).not.toBeNull();
    });
    expect(container.querySelector("[data-review-equity-chart]")).toHaveAttribute(
      "data-points",
      "2",
    );
    fireEvent.click(screen.getByRole("button", { name: "Run 2025 again" }));

    await waitFor(() => {
      expect(api.runBacktest).toHaveBeenCalledWith("data/BTC_15m_2025.csv", {
        stress: true,
        save: true,
        start: "2025-01-01",
        end: "2026-01-01",
      });
    });
    expect(await screen.findByText("Current run · active profile")).toBeInTheDocument();
    expect(screen.getByText("RECHAZADA")).toBeInTheDocument();
    expect(screen.getByText(/Failed 2 gates/)).toBeInTheDocument();
    expect(screen.getByText("G5 G6")).toBeInTheDocument();
    expect(screen.getByText("947.26 $")).toBeInTheDocument();
    expect(screen.getByText("same profile as the artifact")).toBeInTheDocument();
    // Two ids must stay two ids: the footer used to join them with no space.
    expect(screen.getByText("G12 G13")).toBeInTheDocument();
    expect(screen.getByText("needs two years of data")).toBeInTheDocument();
  });

  it("If the bullfight fails, he says so and does not invent a verdict", async () => {
    api.runBacktest.mockRejectedValue(new Error("422: invalid dataset"));
    const { container } = render(<Review2025Card />);

    await waitFor(() => {
      expect(container.querySelector('[data-review="ready"]')).not.toBeNull();
    });
    fireEvent.click(screen.getByRole("button", { name: "Run 2025 again" }));

    expect(await screen.findByText(/did not run: 422: invalid dataset/)).toBeInTheDocument();
    expect(screen.queryByText("Current run · active profile")).not.toBeInTheDocument();
  });
});