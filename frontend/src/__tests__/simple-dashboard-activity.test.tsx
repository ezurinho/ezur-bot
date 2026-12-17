import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

const createObjectURL = vi.fn((_blob: Blob) => "blob:report");
const revokeObjectURL = vi.fn();

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.chart.mockResolvedValue({ candles: [] });
  api.riskAutoPreview.mockResolvedValue(null);
  api.riskAutoApply.mockReset();
  api.strategyComparison.mockResolvedValue({
    dataset: { name: "BTC_1m.csv", label: "data/BTC_1m.csv", id: "seed", rows: 1, note: "seed dataset" },
    active: "reference",
    generated_at: "2026-12-16T00:00:00+00:00",
    rows: [],
  });
  api.systemAlerts.mockResolvedValue({
    status: "ok",
    summary: "all systems normal",
    checked_at: "2026-12-16T00:00:00+00:00",
    alerts: [],
    checks: {
      engine_status: "running", engine_mode: "paper", ready: true, ready_reasons: [],
      last_bar_age_s: 1, feed_status: "ok", feed_record_age_s: 1, recent_errors: 0,
      recent_error_window_min: 15, drawdown_pct: null, drawdown_alert_pct: 5,
      notifier_failed: 0, notifier_dropped: 0,
    },
  });
  Object.defineProperty(URL, "createObjectURL", { configurable: true, value: createObjectURL });
  Object.defineProperty(URL, "revokeObjectURL", { configurable: true, value: revokeObjectURL });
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

  it("hides the outlook when the stop sits on the entry", async () => {
    const view = snapshot();
    view.position!.entry_price = view.position!.stop_price;
    view.risk.open_risk = 0;
    store.snapshot = view;

    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await screen.findByText("recent closes");
    expect(container.querySelector("[data-position-outlook]")).toBeNull();
  });

  it("keeps the stop outlook and drops the target line when no target is set", async () => {
    const view = snapshot();
    view.position!.target_price = null;
    store.snapshot = view;

    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    await screen.findByText("recent closes");
    const outlook = container.querySelector("[data-position-outlook]")?.textContent ?? "";
    expect(outlook).toContain("If it hits the stop it loses 240");
    expect(outlook).toContain("The figure is before fees.");
    expect(outlook).not.toContain("target");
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
    expect(screen.getByRole("heading", { name: "recent closes" })).toBeInTheDocument();
    expect(screen.getByText("+0.07% today")).toBeInTheDocument();
    // The open position names both exits in money and in R, so the risk is
    // readable without doing the stop arithmetic in your head.
    const outlook = container.querySelector("[data-position-outlook]")?.textContent ?? "";
    expect(outlook).toContain("If it hits the stop it loses 240");
    expect(outlook).toContain("the target is at 1 R");
    expect(container.querySelector("[data-open-activity]")).toBeNull();
    expect(screen.queryByText("Cerradas")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("How it works")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Evolution of money")).not.toBeInTheDocument();
    expect(container.querySelector(".simple-bar")).toBeNull();
    expect(container.querySelector("[data-decision-network]")).toBeNull();
  });

  it("retries the trade history after a failed load", async () => {
    api.trades.mockRejectedValueOnce(new Error("network down")).mockResolvedValueOnce([]);

    render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    const retry = await screen.findByRole("button", { name: "Try again" });
    fireEvent.click(retry);

    await waitFor(() => {
      expect(screen.getByText("No transaction has been closed yet.")).toBeInTheDocument();
    });
    expect(api.trades).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(/Could not load trade history/)).not.toBeInTheDocument();
  });

  it("downloads the daily report with the button and a real file name", async () => {
    api.trades.mockResolvedValue([
      { id: 1, closed_ts: "2026-11-28T10:00:00Z", pnl_net: 8, fees: 1, exit_reason: "target" },
    ]);
    let clicked: HTMLAnchorElement | null = null;
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked = this;
    });

    render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    const button = await screen.findByRole("button", { name: "Download today's report" });
    fireEvent.click(button);

    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const blob = createObjectURL.mock.calls[0][0] as Blob;
    expect(blob.type).toContain("text/plain");
    const text = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(reader.error);
      reader.readAsText(blob);
    });
    expect(text).toContain("Operations: 1");
    expect(text).toContain("Net: 8");
    expect(text).toContain("made by ezur");
    expect(clicked).not.toBeNull();
    expect(clicked!.download).toMatch(/^ezur-daily-\d{4}-\d{2}-\d{2}\.txt$/);
    // The URL dies after the click, not in the same task: Firefox can cancel
    // the download when the blob URL is revoked at once.
    expect(revokeObjectURL).not.toHaveBeenCalled();
    await waitFor(
      () => expect(revokeObjectURL).toHaveBeenCalledWith("blob:report"),
      { timeout: 2500 },
    );
    click.mockRestore();
  });

  it("downloads the full session report even before any close", async () => {
    let clicked: HTMLAnchorElement | null = null;
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked = this;
    });

    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );

    const button = await screen.findByRole("button", { name: "download full report" });
    fireEvent.click(button);

    expect(createObjectURL).toHaveBeenCalledTimes(1);
    const blob = createObjectURL.mock.calls[0][0] as Blob;
    const text = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(reader.error);
      reader.readAsText(blob);
    });
    expect(text).toContain("ezur bot session report");
    expect(text).toContain("Equity: 25000");
    expect(text).toContain("Risk per trade: 1.06%");
    expect(text).toContain("Daily loss limit: 2%");
    expect(text).toContain("buy BTC");
    expect(text).toContain("No closes recorded for this session.");
    expect(text).toContain("made by ezur");
    expect(clicked).not.toBeNull();
    expect(clicked!.download).toMatch(/^ezur-session-\d{4}-\d{2}-\d{2}\.txt$/);
    expect(container.querySelector("[data-session-report]")).not.toBeNull();
    click.mockRestore();
    await waitFor(
      () => expect(revokeObjectURL).toHaveBeenCalledWith("blob:report"),
      { timeout: 2500 },
    );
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