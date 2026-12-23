import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    journal: vi.fn(),
    trades: vi.fn(),
    autoMode: vi.fn(),
    setAutoMode: vi.fn(),
    brain: vi.fn(),
    health: vi.fn(),
    liveStatus: vi.fn(),
    liveArm: vi.fn(),
    liveDisarm: vi.fn(),
  };
  return new Proxy(known, {
    get(target, key) {
      if (typeof key === "string" && !(key in target)) {
        target[key] = vi.fn().mockResolvedValue(undefined);
      }
      return target[key as string];
    },
  });
});

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    lastUpdate: Date.now(),
    refresh: () => undefined,
  }),
}));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { ToastProvider } from "../toast";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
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
      id: "channel_trend",
      name: "Channel trend",
      version: "0.1.0",
      state: "idle",
      state_label: "Engine running",
      phases: [],
      metrics: {},
      signal: null,
      rejection: null,
      rejections: {},
    },
    position: null,
    orders: [],
    risk: {
      equity: 25_000,
      open_risk: 0,
      daily_pnl: 0,
      daily_trades: 0,
      blocked: false,
      block_reason: null,
      block_count: 0,
      limits: {
        initial_capital: 25_000,
        risk_per_trade_pct: 1,
        max_daily_loss_pct: 2,
        max_drawdown_pct: 20,
        max_concurrent_positions: 5,
        max_open_risk_pct: 6,
        max_trades_per_day: 6,
      },
    },
    promotion: null,
    stats: {
      closed: { trades: 12 },
      year: {
        year: 2026,
        trades: 12,
        pnl_net: 3450,
        start_equity: 25_000,
        return_pct: 13.8,
        wins: 7,
        losses: 5,
      },
    },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "en" },
    ...overrides,
  } as unknown as SnapshotData;
}

function view() {
  return render(
    <UiModeProvider>
      <ToastProvider>
        <SimpleDashboard />
      </ToastProvider>
    </UiModeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "auto", live: true });
  api.brain.mockResolvedValue({ forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
  api.liveStatus.mockResolvedValue({
    mode: "paper",
    broker: "okx",
    environment: "demo",
    can_start: true,
    live_enabled: false,
    adapter_implemented: true,
    confirmation_set: false,
    dry_run: true,
    keys_present: true,
    kill_switch: false,
    kill_switch_file: "data/LIVE_KILL",
    limits: {
      max_order_notional_usd: 100,
      max_position_notional_usd: 250,
      max_daily_loss_usd: 50,
      max_orders_per_day: 10,
      allowed_symbols: [],
      leverage: 1,
      margin_mode: "isolated",
      attach_tp_sl: true,
    },
    status: null,
  });
  api.liveArm.mockResolvedValue({ armed: true, missing: [], restarting: true, written: true, mode: "live" });
  api.liveDisarm.mockResolvedValue({ armed: false, restarting: true, written: true, mode: "paper" });
});

describe("Simple home 0.2.77: money this year, safety and real money", () => {
  it("shows the money made this year from the engine stats", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-year-card]") as HTMLElement;
    expect(card).not.toBeNull();
    expect(card.textContent).toContain("Money made this year");
    expect(card.textContent).toContain("3,450");
    expect(card.textContent).toContain("2026");
    expect(card.textContent).toContain("+13.8%");
    expect(card.textContent).toContain("12 trades closed");
  });

  it("says it is safe in plain words with the real limits", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-safe-card]") as HTMLElement;
    expect(card.getAttribute("data-safe")).toBe("safe");
    expect(container.querySelector("[data-safe-answer]")?.textContent).toBe("Yes");
    const line = container.querySelector("[data-safe-line]")?.textContent ?? "";
    expect(line).toContain("250");
    expect(line).toContain("500");
    expect(card.textContent).toContain("20%");
    expect(card.textContent).toContain("5 trades open at once");
  });

  it("says careful when the engine is blocked", async () => {
    store.snapshot = snapshot({
      risk: {
        equity: 25_000,
        open_risk: 0,
        daily_pnl: -500,
        daily_trades: 3,
        blocked: true,
        block_reason: "daily_loss",
        block_count: 1,
        limits: { initial_capital: 25_000, risk_per_trade_pct: 1, max_daily_loss_pct: 2 },
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-safe-card]")?.getAttribute("data-safe")).toBe("care");
    expect(container.querySelector("[data-safe-answer]")?.textContent).toBe("Careful");
  });

  it("asks once before turning real money on, then calls the arm endpoint", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    await waitFor(() => expect(api.liveStatus).toHaveBeenCalled());
    const button = container.querySelector("[data-real-toggle]") as HTMLButtonElement;
    expect(container.querySelector("[data-real-state]")?.textContent).toBe("Off");
    fireEvent.click(button);
    expect(button.textContent).toContain("Yes, use real money");
    expect(api.liveArm).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() => expect(api.liveArm).toHaveBeenCalledWith(true));
  });

  it("explains what is missing when the OKX keys are not there", async () => {
    api.liveStatus.mockResolvedValue({
      mode: "paper",
      broker: "none",
      environment: "demo",
      can_start: false,
      live_enabled: false,
      adapter_implemented: false,
      confirmation_set: false,
      dry_run: true,
      keys_present: false,
      kill_switch: false,
      kill_switch_file: "data/LIVE_KILL",
      limits: {
        max_order_notional_usd: 100,
        max_position_notional_usd: 250,
        max_daily_loss_usd: 50,
        max_orders_per_day: 10,
        allowed_symbols: [],
        leverage: 1,
        margin_mode: "isolated",
        attach_tp_sl: true,
      },
      status: null,
    });
    api.liveArm.mockResolvedValue({ armed: false, missing: ["keys"], restarting: false, mode: "paper" });
    const { container } = view();
    await screen.findByText("recent closes");
    await waitFor(() => expect(container.querySelector("[data-real-keys]")).not.toBeNull());
    const button = container.querySelector("[data-real-toggle]") as HTMLButtonElement;
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() =>
      expect(container.querySelector("[data-real-error]")?.textContent).toContain("OKX keys"),
    );
  });

  it("shows the real money state and the way back to play money", async () => {
    store.snapshot = snapshot({ mode: "live" });
    api.liveStatus.mockResolvedValue({
      mode: "live",
      broker: "okx",
      environment: "demo",
      can_start: true,
      live_enabled: true,
      adapter_implemented: true,
      confirmation_set: true,
      dry_run: false,
      keys_present: true,
      kill_switch: false,
      kill_switch_file: "data/LIVE_KILL",
      limits: {
        max_order_notional_usd: 100,
        max_position_notional_usd: 250,
        max_daily_loss_usd: 50,
        max_orders_per_day: 10,
        allowed_symbols: [],
        leverage: 1,
        margin_mode: "isolated",
        attach_tp_sl: true,
      },
      status: null,
    });
    const { container } = view();
    await screen.findByText("recent closes");
    await waitFor(() => expect(container.querySelector("[data-real-state]")?.textContent).toBe("On"));
    const button = container.querySelector("[data-real-toggle]") as HTMLButtonElement;
    expect(button.textContent).toContain("Back to play money");
    fireEvent.click(button);
    await waitFor(() => expect(api.liveDisarm).toHaveBeenCalled());
  });

  it("lists every open trade of the portfolio", async () => {
    store.snapshot = snapshot({
      position: {
        symbol: "BTC",
        side: "long",
        units: 10,
        entry_price: 60_000,
        stop_price: 58_000,
        target_price: null,
        opened_ts: "2026-12-18T01:00:00Z",
        unrealized: 120,
        r_open: 0.5,
      },
      positions: [
        {
          symbol: "BTC",
          side: "long",
          units: 10,
          entry_price: 60_000,
          stop_price: 58_000,
          target_price: null,
          opened_ts: "2026-12-18T01:00:00Z",
          unrealized: 120,
          r_open: 0.5,
        },
        {
          symbol: "ETH",
          side: "short",
          units: 4,
          entry_price: 3_000,
          stop_price: 3_100,
          target_price: null,
          opened_ts: "2026-12-18T02:00:00Z",
          unrealized: -40,
          r_open: -0.2,
        },
      ],
      portfolio: {
        enabled: true,
        symbols: ["BTC", "ETH", "FIL", "XRP"],
        open_positions: 2,
        max_concurrent: 5,
        open_risk: 500,
        max_open_risk_pct: 6,
        unrealized: 80,
        members: [],
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const list = container.querySelector("[data-portfolio-positions]") as HTMLElement;
    expect(list).not.toBeNull();
    expect(list.querySelectorAll("li")).toHaveLength(2);
    expect(list.textContent).toContain("BTC");
    expect(list.textContent).toContain("ETH");
    expect(container.querySelector("[data-portfolio-line]")?.textContent).toContain("2 of 5 open");
  });
});
