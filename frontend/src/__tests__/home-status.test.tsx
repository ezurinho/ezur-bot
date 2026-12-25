import { render, screen, waitFor } from "@testing-library/react";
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

function snapshot(): SnapshotData {
  const now = new Date().toISOString();
  const day = now.slice(0, 10);
  return {
    status: "running",
    mode: "paper",
    session: {
      id: `${day}:CRYPTO24`,
      label: "CRYPTO24",
      is_open: true,
      open_ts: `${day}T00:00:00Z`,
      close_ts: `${day}T23:59:59Z`,
      phase: "open",
    },
    data: { provider: "okx", quality: "ok", last_bar_ts: now, staleness_ms: 0, bars_available: 8 },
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
    quotes: { BTC: { last: 59_417.2, bid: 59_417.1, ask: 59_417.2, change: 40.9, change_pct: 0.07, ts: now } },
    chart: { primary: "BTC", timeframe: "4h", timeframes: ["4h"], candles: [], series: [], zones: [], markers: [] },
    strategy: {
      id: "channel_trend",
      name: "Channel trend",
      version: "0.1.0",
      state: "idle",
      state_label: "Waiting",
      timeframe: "4h",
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
        risk_per_trade_pct: 0.5,
        max_daily_loss_pct: 2,
        daily_loss_limit: 500,
        max_trades_per_day: 6,
        loss_streak_cooldown_min: 240,
      },
    },
    promotion: null,
    stats: { closed: { trades: 0 }, equity: [] },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "en" },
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
  api.brain.mockResolvedValue({});
  api.health.mockResolvedValue({});
});

describe("Operating or waiting on the Essential home", () => {
  it("says Operating and why it waits for the next candle when the engine runs with no block", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const chip = container.querySelector("[data-engine-state]");
    expect(chip?.getAttribute("data-engine-state")).toBe("operating");
    expect(chip?.textContent).toContain("Operating");
    expect(container.querySelector("[data-headline]")?.textContent).toBe("ezur is operating");
    const why = await waitFor(() => {
      const node = container.querySelector("[data-idle-reason]");
      expect(node).not.toBeNull();
      return node as HTMLElement;
    });
    expect(why.textContent).toContain("Why:");
    expect(why.textContent).toMatch(/candle|signal/i);
  });

  it("says Waiting and shows the plain block reason when a risk brake stops new trades", async () => {
    const blocked = snapshot();
    blocked.risk.blocked = true;
    blocked.risk.block_reason = "daily_loss_limit";
    store.snapshot = blocked;
    const { container } = view();
    await screen.findByText("recent closes");
    const chip = container.querySelector("[data-engine-state]");
    expect(chip?.getAttribute("data-engine-state")).toBe("waiting");
    expect(chip?.textContent).toContain("Waiting");
    expect(container.querySelector("[data-headline]")?.textContent).toBe("ezur is waiting");
    const why = container.querySelector(".simple-reason[data-why]")?.textContent ?? "";
    expect(why).toContain("You have already lost the maximum allowed today");
  });

  it("says Waiting for the market when the feed is stale", async () => {
    const stale = snapshot();
    stale.data.quality = "stale";
    stale.data.last_bar_ts = new Date(Date.now() - 5 * 3_600_000).toISOString();
    store.snapshot = stale;
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-engine-state]")?.getAttribute("data-engine-state")).toBe("waiting");
    expect(container.querySelector("[data-headline]")?.textContent).toBe("ezur is waiting for the market");
    expect(container.querySelector("[data-why]")?.textContent ?? "").toMatch(/No new market candles/);
  });

  it("says Stopped when the engine is not running", async () => {
    const stopped = snapshot();
    stopped.status = "stopped";
    store.snapshot = stopped;
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-engine-state]")?.getAttribute("data-engine-state")).toBe("stopped");
    expect(container.querySelector("[data-engine-state]")?.textContent).toContain("Stopped");
    expect(container.querySelector("[data-headline]")?.textContent).toBe("ezur is stopped");
  });
});
