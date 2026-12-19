import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "../api";
import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    refresh: () => undefined,
  }),
}));

import { ToastProvider } from "../toast";
import { DashboardPage, equityFoot } from "../pages/Dashboard";

function snapshot(withPosition: boolean): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    rejections: {},
    session: {
      id: "2026-11-24:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-11-24T00:00:00Z",
      close_ts: "2026-11-24T23:59:59Z",
      phase: "open",
    },
    data: {
      provider: "okx",
      quality: "ok",
      last_bar_ts: "2026-11-24T12:00:00Z",
      staleness_ms: 0,
      bars_available: 500,
    },
    instruments: [
      {
        symbol: "BTC",
        role: "primary",
        enabled: true,
        tick_size: 10,
        tick_value: 0.1,
        point_value: 1,
        currency: "USD",
        decimals: 2,
      },
    ],
    quotes: {
      BTC: { last: 60517.5, bid: 60517, ask: 60518, change: 10, change_pct: 0.02, ts: null },
    },
    chart: {
      primary: "BTC",
      timeframe: "5m",
      timeframes: ["5m"],
      candles: [],
      series: [],
      zones: [],
      markers: [],
    },
    strategy: {
      id: "donchian",
      name: "Donchian",
      version: "1.0.0",
      state: "scanning",
      state_label: "Waiting",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
    },
    position: withPosition
      ? {
          symbol: "BTC",
          side: "short",
          units: 231,
          entry_price: 60657.09,
          stop_price: 60921.3143,
          target_price: 60340.0429,
          opened_ts: "2026-11-24T11:00:00Z",
          unrealized: null,
          r_open: null,
        }
      : null,
    orders: [],
    risk: {
      equity: 24510.3,
      open_risk: 61.04,
      daily_pnl: 153.9,
      daily_trades: 3,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {
        risk_per_trade_pct: 0.25,
        max_daily_loss_pct: 3,
        daily_loss_limit: 750,
        initial_capital: 25000,
        max_trades_per_day: 8,
        loss_streak_cooldown_min: 45,
        no_trade_after_consecutive_losses: 3,
        soft_brake_at: 600,
      },
    },
    stats: {
      equity: [
        { ts: "2026-11-24T10:00:00Z", equity: 24356.4 },
        { ts: "2026-11-24T11:30:00Z", equity: 24510.3 },
      ],
      closed: { trades: 2, wins: 1, losses: 1, profit_factor: 1.5, expectancy_r: 0.2 },
    },
    day_stats: { trades: 3, wins: 3, losses: 0, pnl: 153.9, consecutive_losses: 0 },
    settings: {},
    ui: { panels: [], theme: "dark", locale: "es" },
  };
}

function equityTooltip(): HTMLElement {
  const button = screen.getByRole("button", { name: "What is Equity" });
  const id = button.getAttribute("aria-describedby");
  const tooltip = id ? document.getElementById(id) : null;
  if (!tooltip) throw new Error("Equity has no explanation");
  return tooltip;
}

beforeEach(() => {
  store.snapshot = snapshot(true);
  vi.spyOn(api, "alerts").mockReturnValue(new Promise<never>(() => undefined));
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("realized equity", () => {
  it("the foot says that an open position is outside the figure", () => {
    expect(equityFoot(0, false)).toBe("0 closures · closed only");
    expect(equityFoot(1, true)).toBe("1 closing · without the open one");
  });

  it("the explanation does not promise to include the floating result", () => {
    render(
      <ToastProvider>
        <DashboardPage />
      </ToastProvider>,
    );
    const tooltip = equityTooltip();
    expect(tooltip).toHaveTextContent("closed operations");
    expect(tooltip).toHaveTextContent("does not calculate its floating result");
    expect(tooltip).not.toHaveTextContent("included in open operations");
    expect(screen.getByText("2 closures · without the open one")).toBeInTheDocument();
  });

  it("with the daily stop off the gauge does not show a maximum of zero", () => {
    const data = snapshot(true);
    data.risk.limits.max_trades_per_day = 0;
    store.snapshot = data;
    render(
      <ToastProvider>
        <DashboardPage />
      </ToastProvider>,
    );
    expect(screen.getByText("No operations limit in the snapshot.")).toBeInTheDocument();
    expect(screen.queryByText("operations")).not.toBeInTheDocument();
  });

  it("no open position of the foot does not suggest that something is missing to add", () => {
    store.snapshot = snapshot(false);
    render(
      <ToastProvider>
        <DashboardPage />
      </ToastProvider>,
    );
    expect(screen.getByText("2 closures · closed only")).toBeInTheDocument();
    expect(screen.queryByText(/without the open one/)).not.toBeInTheDocument();
  });
});
describe("advanced start keeps the brain visible", () => {
  it("renders the live brain sentence on the advanced Start page", async () => {
    vi.spyOn(api, "brain").mockResolvedValue({
      decision: {
        sentence: "Scanning paper: win rate 55%, risk 1.25% per trade.",
        tone: "ok",
        action: "trade",
        reasons: ["paper", "expectancy +0.15R"],
        panic: false,
        bucket: "midday",
      },
      panic: { on: false, reasons: [], drawdown_pct: 1, daily_loss_pct: 0.4, loss_streak: 0 },
      manual_panic: false,
      today: { trades: 2, wins: 1, losses: 1, pnl: 80, best: 120, worst: -40, sentence: "2 trades today.", day: "2026-12-18" },
      preset: {
        risk_per_trade_pct: 1.25,
        max_daily_loss_pct: 3.5,
        max_trades_per_day: 4,
        no_trade_after_consecutive_losses: 0,
        cooldown_minutes: 0,
        max_concurrent_positions: 1,
        reasons: ["one step up"],
        bucket: "midday",
      },
      risk_now: { risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3 },
      stats: { trades: 25, win_rate: 0.55, expectancy_r: 0.15, profit_factor: 1.4, max_loss_streak: 1, max_drawdown: 500 },
    });
    const { container } = render(
      <ToastProvider>
        <DashboardPage />
      </ToastProvider>,
    );
    expect(await screen.findByText("Scanning paper: win rate 55%, risk 1.25% per trade.")).toBeInTheDocument();
    expect(container.querySelector("[data-brain]")).not.toBeNull();
  });
});
