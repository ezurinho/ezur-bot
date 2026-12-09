import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => ({
  trades: vi.fn(),
  chart: vi.fn(),
}));

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    refresh: () => undefined,
  }),
}));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { ToastProvider } from "../toast";
import { SimpleDashboard, closedTodayLabel, nextOperationLabel } from "../pages/SimpleDashboard";

function snapshot(): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-11-28:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-11-28T00:00:00Z",
      close_ts: "2026-11-28T23:59:59Z",
      phase: "open",
    },
    data: {
      provider: "okx",
      quality: "ok",
      last_bar_ts: new Date(Date.now() - 60_000).toISOString(),
      staleness_ms: 0,
      bars_available: 8,
    },
    instruments: [
      {
        symbol: "BTC",
        role: "primary",
        enabled: true,
        tick_size: 0.01,
        tick_value: 0.00001,
        point_value: null,
        currency: "USDT",
        decimals: 2,
      },
    ],
    quotes: {
      BTC: {
        last: 59_417.2,
        bid: 59_417.1,
        ask: 59_417.2,
        change: 40.9,
        change_pct: 0.07,
        ts: new Date().toISOString(),
      },
    },
    chart: {
      primary: "BTC",
      timeframe: "15m",
      timeframes: ["15m"],
      candles: [],
      series: [],
      zones: [],
      markers: [],
    },
    strategy: {
      id: "reference",
      name: "Reference (unvalidated)",
      version: "0.1.0",
      state: "idle",
      state_label: "Engine stopped",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
      rejections: {},
    },
    position: {
      symbol: "BTC",
      side: "long",
      units: 256,
      entry_price: 59_376.31,
      stop_price: 58_437.8,
      target_price: 60_340.8,
      opened_ts: "2026-11-28T23:31:00Z",
      unrealized: -14.65,
      r_open: -0.033,
    },
    orders: [],
    risk: {
      equity: 25_000,
      open_risk: 240.26,
      daily_pnl: 0,
      daily_trades: 0,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {
        initial_capital: 25_000,
        risk_per_trade_pct: 1.0625,
        max_daily_loss_pct: 2,
        daily_loss_limit: 500,
        max_trades_per_day: 8,
        loss_streak_cooldown_min: 240,
      },
    },
    promotion: null,
    stats: { closed: { trades: 0 }, equity: [{ equity: 24_900 }, { equity: 25_000 }] },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "es" },
  } as unknown as SnapshotData;
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.chart.mockResolvedValue({ candles: [] });
});

describe("closures in basic view", () => {
  it("does not show zero percent for a small daily gain", async () => {
    const view = snapshot();
    view.risk.daily_pnl = 10;
    store.snapshot = view;

    render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("under 1% up of account money")).toBeInTheDocument();
    });
  });

  it("leaves status, money, position and closures", async () => {
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await waitFor(() => {
      expect(screen.getByText("No transaction has been closed yet.")).toBeInTheDocument();
    });

    expect(screen.getByText(/0 trades closed today/)).toBeInTheDocument();
    expect(screen.getByText(/1 open/)).toBeInTheDocument();
    expect(container.querySelector("[data-next-step]")?.textContent).toContain(
      "You need to close the open position.",
    );
    expect(screen.getByRole("heading", { name: "Latest closures" })).toBeInTheDocument();
    expect(container.querySelector("[data-open-activity]")).toBeNull();
    expect(screen.queryByText("Cerradas")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("How it works")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Evolution of money")).not.toBeInTheDocument();
    expect(container.querySelector(".simple-bar")).toBeNull();
    expect(container.querySelector("[data-decision-network]")).toBeNull();
  });

  it("singles out the KPI when there is a single closing", () => {
    expect(closedTodayLabel(0)).toBe("0 trades closed today");
    expect(closedTodayLabel(1)).toBe("1 trade closed today");
  });

  it("tells what is missing for the next operation without metrics", () => {
    expect(nextOperationLabel({ hasPosition: true, hasPending: false })).toBe(
      "You need to close the open position.",
    );
    expect(nextOperationLabel({ hasPosition: false, hasPending: true })).toBe(
      "The next candle is missing to execute the entry.",
    );
    expect(nextOperationLabel({ hasPosition: false, hasPending: false })).toBe(
      "There is a crossing left for the next entry.",
    );
  });
});