import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({ historyLab: vi.fn() }));
vi.mock("../api", () => ({ api }));

import { BacktestCard } from "../components/BacktestCard";

const LAB = {
  available: true,
  generated_at: "2026-12-19T23:40:00+00:00",
  method: "walk-forward expanding window on Binance spot monthly klines",
  symbols: ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"],
  range: { start: "2021-01", end: "2025-12", interval: "1h" },
  oos: {
    trades: 2438,
    win_rate: 30.19,
    profit_factor: 1.091,
    net_pct: 174.85,
    end_equity: 2748.52,
    max_drawdown_pct: 33.73,
    sharpe: 1.599,
    bootstrap: { draws: 2000, mean_r: 0.0731, p_value: 0.0195, significant: true },
    yearly: [
      { year: 2025, symbol: "BTCUSDT", trades: 108, win_rate: 30, profit_factor: 1.1, net_pct: 8.79, buy_hold_pct: -7.15, sharpe: 1.0, max_drawdown_pct: 10.2 },
      { year: 2025, symbol: "SOLUSDT", trades: 109, win_rate: 31, profit_factor: 1.2, net_pct: 40.32, buy_hold_pct: -35.26, sharpe: 1.2, max_drawdown_pct: 12.0 },
    ],
  },
  curve: [
    { t: 1, equity: 1000 },
    { t: 2, equity: 1400 },
    { t: 3, equity: 1250 },
    { t: 4, equity: 1888 },
  ],
  memory: { strategy: "channel_trend", params: { channel: 100, stop_atr: 2.5, rr: 3.0 }, enabled: true, reason: "out-of-sample positive after fees" },
  preregistration_sha256: "b0bb5593e7eed9e20b67abb539428749f596c008efd4472781e1afbe8061046a",
  preset: { strategy: "channel_trend", params: { channel: 100, stop_atr: 2.5, rr: 3.0 }, source: "history-memory", oos_net_pct: 174.85 },
};

describe("BacktestCard (history lab on the dashboard)", () => {
  beforeEach(() => api.historyLab.mockReset());

  it("draws the out-of-sample equity curve with honest metrics, years and preset", async () => {
    api.historyLab.mockResolvedValue(LAB);
    const { container } = render(<BacktestCard />);
    await waitFor(() => expect(container.querySelector("[data-backtest]")?.getAttribute("data-state")).toBe("enabled"));
    expect(container.querySelector("[data-backtest-net]")?.textContent).toBe("+174.85%");
    expect(container.querySelector("[data-backtest-curve]")).not.toBeNull();
    expect(container.querySelector("[data-backtest-years]")?.textContent).toContain("SOL");
    expect(container.querySelector("[data-backtest-years]")?.textContent).toContain("+40.32%");
    expect(container.querySelector("[data-backtest-years]")?.textContent).toContain("-35.26%");
    expect(container.querySelector("[data-backtest-preset]")?.textContent).toContain("channel 100");
    expect(container.textContent).toMatch(/bootstrap p\s*0\.0(19|20)/);
    expect(container.textContent).toContain("hash b0bb5593e7ee");
    expect(container.textContent).toContain("2021-01 → 2025-12 · 1h");
  });

  it("says the preset is off when the walk-forward is not positive", async () => {
    api.historyLab.mockResolvedValue({ ...LAB, memory: { ...LAB.memory, enabled: false } });
    const { container } = render(<BacktestCard />);
    await waitFor(() => expect(container.querySelector("[data-backtest]")?.getAttribute("data-state")).toBe("disabled"));
    expect(container.querySelector("[data-backtest-preset]")?.textContent).toContain("preset off");
  });

  it("shows a clear empty state when there is no memory file", async () => {
    api.historyLab.mockResolvedValue({ available: false, memory: null, preset: null });
    const { container } = render(<BacktestCard />);
    await waitFor(() => expect(container.querySelector("[data-backtest-empty]")?.textContent).toContain("no backtest yet"));
  });
});
