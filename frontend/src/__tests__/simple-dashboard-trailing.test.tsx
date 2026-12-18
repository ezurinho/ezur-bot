import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => ({
  trades: vi.fn(),
  chart: vi.fn(),
  riskAutoPreview: vi.fn(),
  brain: vi.fn(),
  panicOn: vi.fn(),
  panicOff: vi.fn(),
  autostart: vi.fn(),
  setAutostart: vi.fn(),
  riskAutoApply: vi.fn(),
  strategyComparison: vi.fn(),
  systemAlerts: vi.fn(),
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
import { SimpleDashboard } from "../pages/SimpleDashboard";

function snapshot(): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-18:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-18T00:00:00Z",
      close_ts: "2026-12-18T23:59:59Z",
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
      stop_price: 59_376.32,
      target_price: 60_340.8,
      opened_ts: "2026-12-18T09:31:00Z",
      unrealized: 14.65,
      r_open: 0.5,
      breakeven: false,
      trailing: true,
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
  api.riskAutoPreview.mockResolvedValue(null);
  api.strategyComparison.mockResolvedValue({
    dataset: { name: "BTC_1m.csv", label: "data/BTC_1m.csv", id: "seed", rows: 1, note: "seed dataset" },
    active: "reference",
    generated_at: "2026-12-18T00:00:00+00:00",
    rows: [],
  });
  api.systemAlerts.mockResolvedValue({
    status: "ok",
    summary: "all systems normal",
    checked_at: "2026-12-18T00:00:00+00:00",
    alerts: [],
    checks: {
      engine_status: "running", engine_mode: "paper", ready: true, ready_reasons: [],
      last_bar_age_s: 1, feed_status: "ok", feed_record_age_s: 1, recent_errors: 0,
      recent_error_window_min: 15, drawdown_pct: null, drawdown_alert_pct: 5,
      notifier_failed: 0, notifier_dropped: 0,
    },
  });
});

describe("trailing stop chip on the open position", () => {
  it("shows the trailing line when the stop trails the peak", async () => {
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await screen.findByText("recent closes");
    const chip = container.querySelector("[data-trailing]");
    expect(chip).not.toBeNull();
    expect(chip?.textContent).toContain("Trailing stop armed");
    expect(chip?.textContent).toContain("follows the best price");
  });

  it("hides the trailing line when the trailing stop is off", async () => {
    const view = snapshot();
    view.position!.stop_price = 58_437.8;
    view.position!.trailing = false;
    store.snapshot = view;

    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await screen.findByText("recent closes");
    expect(container.querySelector("[data-trailing]")).toBeNull();
  });
});
