import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const { api } = vi.hoisted(() => ({
  api: {
    presets: vi.fn(),
    applyPreset: vi.fn(),
  },
}));

vi.mock("../api", () => ({ api }));

import { PresetsCard } from "../components/PresetsCard";
import { ToastProvider } from "../toast";

const PRESETS = {
  presets: [
    {
      id: "conservative",
      name: "Conservative",
      summary: "Fixed 6R target, 0.5% risk, funding filter 3 bps.",
      risk_pct: 0.5,
      coin: "BTC",
      measured: {
        trades: 115,
        win_rate: 0.287,
        profit_factor: 2.061,
        pnl_net: 8748.29,
        return_pct: 34.99,
        max_drawdown: 1103.53,
        max_drawdown_pct: 4.41,
        avg_year: 1249.76,
        cagr_pct: 4.38,
        losing_years: [2022],
        capital_for_24k: 480092,
      },
      patch: {},
    },
    {
      id: "balanced",
      name: "Balanced",
      summary: "4 ATR trailing stop, one pyramid add at 1R, 1% risk, funding filter 3 bps.",
      risk_pct: 1,
      coin: "BTC",
      measured: {
        trades: 214,
        win_rate: 0.3178,
        profit_factor: 2.096,
        pnl_net: 43330.78,
        return_pct: 173.32,
        max_drawdown: 3284.98,
        max_drawdown_pct: 13.14,
        avg_year: 6190.11,
        cagr_pct: 15.45,
        losing_years: [2025],
        capital_for_24k: 96929,
      },
      patch: {},
    },
  ],
};

beforeEach(() => {
  vi.clearAllMocks();
  api.presets.mockResolvedValue(PRESETS);
  api.applyPreset.mockResolvedValue({ preset: "balanced", config: {} });
});

describe("presets card", () => {
  it("lists the measured numbers and applies a preset", async () => {
    render(
      <ToastProvider>
        <PresetsCard />
      </ToastProvider>,
    );

    await screen.findByText("Balanced");
    expect(screen.getByText("Conservative")).toBeInTheDocument();
    expect(screen.getByText("+$6,190")).toBeInTheDocument();
    expect(screen.getByText("+$43,331")).toBeInTheDocument();
    expect(screen.getByText("2025")).toBeInTheDocument();
    expect(screen.getByText("$96,929")).toBeInTheDocument();
    expect(screen.getByText("$480,092")).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole("button", { name: "Apply" })[1]);

    await waitFor(() => expect(api.applyPreset).toHaveBeenCalledWith("balanced"));
  });

  it("shows the error in plain words when a preset does not apply", async () => {
    api.applyPreset.mockRejectedValueOnce(new Error("422: invalid preset"));
    render(
      <ToastProvider>
        <PresetsCard />
      </ToastProvider>,
    );

    fireEvent.click((await screen.findAllByRole("button", { name: "Apply" }))[0]);

    await waitFor(() => {
      expect(screen.getByText("422: invalid preset")).toBeInTheDocument();
    });
  });
});
