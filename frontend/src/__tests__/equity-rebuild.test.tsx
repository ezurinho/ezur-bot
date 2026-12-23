import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const { refresh, store, api } = vi.hoisted(() => ({
  refresh: vi.fn(),
  store: { snapshot: null as unknown },
  api: {
    events: vi.fn(),
    rebuildEquity: vi.fn(),
    trades: vi.fn(),
    chart: vi.fn(),
    riskAutoPreview: vi.fn(),
    brain: vi.fn(),
    autoMode: vi.fn(),
    setAutoMode: vi.fn(),
    strategyComparison: vi.fn(),
    systemAlerts: vi.fn(),
    journal: vi.fn(),
    bot: vi.fn(),
  },
}));

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    lastUpdate: null,
    refresh,
  }),
}));

vi.mock("../api", () => ({ api }));

import { BlockedBanner } from "../components/BlockedBanner";
import { UiModeProvider } from "../mode";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { plainReason, unblockHint } from "../reasons";
import { ToastProvider } from "../toast";

function snapshot(): SnapshotData {
  return {
    status: "error",
    mode: "paper",
    session: {
      id: "2026-12-22:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-22T00:00:00Z",
      close_ts: "2026-12-22T23:59:59Z",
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
        last: 48_499.24,
        bid: 48_499.1,
        ask: 48_499.24,
        change: 40.9,
        change_pct: 0.07,
        ts: new Date().toISOString(),
      },
    },
    chart: {
      primary: "BTC",
      timeframe: "4h",
      timeframes: ["4h"],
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
    position: null,
    orders: [],
    risk: {
      equity: 24_765,
      open_risk: 0,
      daily_pnl: -131,
      daily_trades: 0,
      blocked: true,
      block_reason: "equity_mismatch",
      block_count: 1,
      limits: {
        initial_capital: 25_000,
        risk_per_trade_pct: 0.5,
        max_daily_loss_pct: 2,
        daily_loss_limit: 500,
        max_trades_per_day: 8,
        loss_streak_cooldown_min: 240,
      },
    },
    promotion: null,
    stats: { closed: { trades: 0 }, equity: [{ equity: 24_765 }] },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "en" },
  } as unknown as SnapshotData;
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.events.mockResolvedValue([]);
  api.rebuildEquity.mockResolvedValue({
    rebuilt: true,
    ok: true,
    started: true,
    backup: "C:/ezur/backups/terminal.db",
    issues: [],
    equity: 24_764.79,
    error: null,
  });
  api.trades.mockResolvedValue([]);
  api.chart.mockResolvedValue({ candles: [] });
  api.riskAutoPreview.mockResolvedValue(null);
  api.brain.mockResolvedValue(null);
  api.autoMode.mockResolvedValue({ mode: "auto" });
  api.strategyComparison.mockResolvedValue({
    dataset: null,
    active: "reference",
    generated_at: "2026-12-22T00:00:00+00:00",
    rows: [],
  });
  api.systemAlerts.mockResolvedValue({
    status: "ok",
    summary: "all systems normal",
    checked_at: "2026-12-22T00:00:00+00:00",
    alerts: [],
    checks: {
      engine_status: "error",
      engine_mode: "paper",
      ready: false,
      ready_reasons: [],
      last_bar_age_s: 1,
      feed_status: "ok",
      feed_record_age_s: 1,
      recent_errors: 0,
      recent_error_window_min: 15,
      drawdown_pct: null,
      drawdown_alert_pct: 5,
      notifier_failed: 0,
      notifier_dropped: 0,
    },
  });
  api.journal.mockResolvedValue({ entries: [] });
});

describe("the account does not match the trade book", () => {
  it("explains the fix in plain English with no terminal command", () => {
    const reason = plainReason("equity_mismatch");
    expect(reason).toContain("Rebuild account");
    expect(reason).not.toContain("ejecuta");
    expect(reason).not.toContain("python");
    expect(unblockHint("equity_mismatch")).toContain("Rebuild account");
  });

  it("the blocked banner offers Rebuild account and refreshes after the fix", async () => {
    render(<BlockedBanner snapshot={snapshot()} />);

    const button = screen.getByRole("button", { name: "Rebuild account" });
    fireEvent.click(button);

    await waitFor(() => expect(api.rebuildEquity).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("the blocked banner shows the error when the rebuild fails", async () => {
    api.rebuildEquity.mockResolvedValueOnce({
      rebuilt: false,
      ok: false,
      started: false,
      backup: null,
      issues: ["bad_curve"],
      equity: null,
      error: "the database cannot be read",
    });
    render(<BlockedBanner snapshot={snapshot()} />);

    fireEvent.click(screen.getByRole("button", { name: "Rebuild account" }));

    await waitFor(() => {
      expect(screen.getByText("the database cannot be read")).toBeInTheDocument();
    });
  });

  it("the simple dashboard offers Rebuild account in the hero", async () => {
    render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    const button = await screen.findByRole("button", { name: "Rebuild account" });
    fireEvent.click(button);

    await waitFor(() => expect(api.rebuildEquity).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("the simple dashboard shows the error when the rebuild fails", async () => {
    api.rebuildEquity.mockResolvedValueOnce({
      rebuilt: false,
      ok: false,
      started: false,
      backup: null,
      issues: [],
      equity: null,
      error: "could not read the trade book",
    });
    render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    fireEvent.click(await screen.findByRole("button", { name: "Rebuild account" }));

    await waitFor(() => {
      expect(screen.getByText("could not read the trade book")).toBeInTheDocument();
    });
  });
});
