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
    closePosition: vi.fn(),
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
import { SimpleDashboard, weekSquares } from "../pages/SimpleDashboard";

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-23:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-23T00:00:00Z",
      close_ts: "2026-12-23T23:59:59Z",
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
        tick_size: 0.1,
        tick_value: 0.001,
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
      timeframe: "4h",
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
    stats: { closed: { trades: 0 } },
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

function openPosition() {
  return {
    symbol: "BTC",
    side: "long",
    units: 10,
    entry_price: 59_000,
    stop_price: 58_000,
    target_price: null,
    opened_ts: new Date().toISOString(),
    unrealized: 120,
    r_open: 0.2,
  };
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({ forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
  api.closePosition.mockResolvedValue({ closed: true });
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
});

describe("weekSquares: one square per week of the year", () => {
  it("adds the trades of each week and marks green, red and flat", () => {
    const now = Date.parse("2026-12-23T12:00:00Z");
    const weeks = weekSquares(
      [
        { closed_ts: "2026-12-21T10:00:00Z", pnl_net: 120 },
        { closed_ts: "2026-12-22T10:00:00Z", pnl_net: 30 },
        { closed_ts: "2026-12-14T10:00:00Z", pnl_net: -40 },
        { closed_ts: "2026-03-03T10:00:00Z", pnl_net: null },
        { closed_ts: "2025-12-31T10:00:00Z", pnl_net: 999 },
      ],
      now,
    );
    expect(weeks).toHaveLength(52);
    expect(weeks[0].key).toBe("2025-12-29");
    expect(weeks[weeks.length - 1].key).toBe("2026-12-21");
    const thisWeek = weeks.find((week) => week.key === "2026-12-21");
    expect(thisWeek?.pnl).toBe(150);
    expect(thisWeek?.state).toBe("good");
    const lastWeek = weeks.find((week) => week.key === "2026-12-14");
    expect(lastWeek?.pnl).toBe(-40);
    expect(lastWeek?.state).toBe("bad");
    const march = weeks.find((week) => week.key === "2026-03-02");
    expect(march?.pnl).toBeNull();
    expect(march?.state).toBe("flat");
    // The first week of 2026 starts on Monday 2025-12-29: its December days count.
    expect(weeks[0].pnl).toBe(999);
    expect(weeks[0].state).toBe("good");
  });

  it("shows no squares before the first week of the year", () => {
    const weeks = weekSquares([], Date.parse("2026-01-01T12:00:00Z"));
    expect(weeks).toHaveLength(1);
    expect(weeks[0].key).toBe("2025-12-29");
    expect(weeks[0].state).toBe("flat");
  });
});

describe("Simple home 0.2.79: how it works, close now, year in squares", () => {
  it("explains the bot in three plain steps", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-how-it-works]") as HTMLElement;
    expect(card).not.toBeNull();
    const steps = card.querySelectorAll("[data-how-step]");
    expect(steps).toHaveLength(3);
    expect(card.querySelector('[data-how-step="look"]')?.textContent).toContain("every 4 hours");
    expect(card.querySelector('[data-how-step="trade"]')?.textContent).toContain("buys or sells");
    expect(card.querySelector('[data-how-step="stop"]')?.textContent).toContain("stops out");
  });

  it("shows the year week by week with this week's money", async () => {
    api.trades.mockResolvedValue([
      {
        id: 1,
        side: "long",
        closed_ts: new Date().toISOString(),
        exit_reason: "target",
        pnl_net: 125,
      },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-week-card]") as HTMLElement;
    expect(card).not.toBeNull();
    const squares = card.querySelectorAll("[data-week-square]");
    expect(squares.length).toBeGreaterThanOrEqual(1);
    const thisWeek = card.querySelector("[data-week-this]") as HTMLElement;
    expect(thisWeek.textContent).toContain("+125");
    const good = card.querySelectorAll('[data-week-state="good"]');
    expect(good.length).toBe(1);
    expect(card.querySelector("[data-week-legend]")?.textContent).toContain("Green = money made");
  });

  it("closes the open trade only after the second press", async () => {
    store.snapshot = snapshot({ position: openPosition() });
    const { container } = view();
    await screen.findByText("recent closes");
    const button = container.querySelector("[data-close-now]") as HTMLButtonElement;
    expect(button).not.toBeNull();
    expect(button.textContent).toBe("Close now");
    fireEvent.click(button);
    expect(button.textContent).toBe("Yes, close now");
    expect(api.closePosition).not.toHaveBeenCalled();
    fireEvent.click(button);
    await waitFor(() => expect(api.closePosition).toHaveBeenCalledTimes(1));
    expect(container.querySelector("[data-close-error]")).toBeNull();
  });

  it("says in plain words when there was nothing to close", async () => {
    api.closePosition.mockResolvedValue({ closed: false });
    store.snapshot = snapshot({ position: openPosition() });
    const { container } = view();
    await screen.findByText("recent closes");
    const button = container.querySelector("[data-close-now]") as HTMLButtonElement;
    fireEvent.click(button);
    fireEvent.click(button);
    await waitFor(() => expect(container.querySelector("[data-close-error]")).not.toBeNull());
    expect(container.querySelector("[data-close-error]")?.textContent).toContain(
      "Nothing was open to close.",
    );
  });

  it("hides the close button when there is no open trade", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-close-now]")).toBeNull();
  });
});
