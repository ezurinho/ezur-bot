import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Phase, SnapshotData } from "../types";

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
    excursions: vi.fn(),
    saveJournal: vi.fn(),
    clearJournal: vi.fn(),
    tradeReplay: vi.fn(),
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
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { channelWatch, parseChannelRange } from "../channelWatch";
import { marketFreshness } from "../utils";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function phase(key: string, detail: string | null): Phase {
  return { key, label: key, status: "pending", ts: "2026-12-24T20:00:00Z", detail };
}

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-24:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-24T00:00:00Z",
      close_ts: "2026-12-24T23:59:59Z",
      phase: "open",
    },
    data: {
      provider: "okx",
      quality: "ok",
      last_bar_ts: new Date(Date.now() - 60_000).toISOString(),
      staleness_ms: 0,
      bars_available: 241,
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
        last: 49_208.8,
        bid: 49_208.7,
        ask: 49_208.8,
        change: 120.5,
        change_pct: 0.25,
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
      id: "channel_trend",
      name: "Channel breakout with trend filter",
      version: "0.1.0",
      timeframe: "4h",
      state: "scanning",
      state_label: "Waiting for breakout",
      phases: [
        phase("warmup", "202/202 candles"),
        phase("channel", "44464.20 – 49974.90"),
        phase("trigger", "no breakout"),
        phase("confirm", "passed"),
      ],
      metrics: {},
      signal: null,
      rejection: null,
      rejections: {},
    },
    position: null,
    orders: [],
    risk: {
      equity: 25_000,
      peak_equity: 25_000,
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
        daily_loss_limit: 500,
        max_drawdown_pct: 20,
        max_concurrent_positions: 4,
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
    <ThemeProvider>
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.excursions.mockResolvedValue(undefined);
  api.saveJournal.mockResolvedValue(undefined);
  api.clearJournal.mockResolvedValue(undefined);
  api.tradeReplay.mockResolvedValue(undefined);
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({
    forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
  });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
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

describe("channel watch line", () => {
  it("parses the channel range from the phase detail", () => {
    expect(parseChannelRange("44464.20 – 49974.90")).toEqual({ low: 44464.2, high: 49974.9 });
    expect(parseChannelRange("44,464.20 - 49,974.90")).toEqual({ low: 44464.2, high: 49974.9 });
    expect(parseChannelRange("100 to 200")).toEqual({ low: 100, high: 200 });
    expect(parseChannelRange("200 – 100")).toBeNull();
    expect(parseChannelRange("no breakout")).toBeNull();
    expect(parseChannelRange(null)).toBeNull();
  });

  it("says the two closes that open a trade and the distance to each edge", () => {
    const phases = [phase("channel", "44464.20 – 49974.90")];
    const inside = channelWatch(phases, 49_208.8, "4h");
    expect(inside).not.toBeNull();
    expect(inside!.line).toBe(
      "Next 4 hour candle: a close above 49,974.90 opens a long; a close below 44,464.20 opens a short. Price 49,208.80 is 1.6% below the top edge and 9.6% above the bottom edge.",
    );
    const above = channelWatch(phases, 51_000, "4h");
    expect(above!.line).toContain("Price 51,000.00 is 2.0% above the top edge.");
    const below = channelWatch(phases, 40_000, "4h");
    expect(below!.line).toContain("Price 40,000.00 is 11.2% below the bottom edge.");
  });

  it("returns null without a range or a price", () => {
    expect(channelWatch([], 49_000, "4h")).toBeNull();
    expect(channelWatch([phase("channel", "no breakout")], 49_000, "4h")).toBeNull();
    expect(channelWatch([phase("channel", "44464.20 – 49974.90")], null, "4h")).toBeNull();
    expect(channelWatch([phase("channel", "44464.20 – 49974.90")], 0, "4h")).toBeNull();
  });

  it("uses the strategy timeframe in the sentence", () => {
    const phases = [phase("channel", "100 – 200")];
    expect(channelWatch(phases, 150, "1d")!.line.startsWith("Next day candle:")).toBe(true);
    expect(channelWatch(phases, 150, "15m")!.line.startsWith("Next 15 minute candle:")).toBe(true);
    expect(channelWatch(phases, 150, null)!.line.startsWith("Next candle:")).toBe(true);
  });

  it("shows the line on the Simple home while it waits for a breakout", async () => {
    const { container } = view();
    const line = await screen.findByText(/Next 4 hour candle: a close above 49,974.90 opens a long/);
    expect(line.getAttribute("data-channel-watch")).not.toBeNull();
    expect(container.textContent).toContain("Price 49,208.80 is 1.6% below the top edge");
  });

  it("keeps a 4h candle live while it is still open", async () => {
    const now = Date.parse("2026-12-25T00:31:00Z");
    expect(marketFreshness("2026-12-25T00:00:00Z", now).tone).toBe("stale");
    expect(marketFreshness("2026-12-25T00:00:00Z", now, "4h").tone).toBe("live");
    expect(marketFreshness("2026-12-24T20:21:00Z", now, "4h").tone).toBe("lag");
    expect(marketFreshness("2026-12-24T20:11:00Z", now, "4h").tone).toBe("stale");
    expect(marketFreshness("2026-12-24T22:00:00Z", now, "1d").tone).toBe("live");
    expect(marketFreshness("2026-12-25T00:00:00Z", now, "bogus").tone).toBe("stale");
  });

  it("shows the line on a 4h candle that is 31 minutes old", async () => {
    store.snapshot = snapshot({
      data: {
        provider: "okx",
        quality: "ok",
        last_bar_ts: new Date(Date.now() - 31 * 60_000).toISOString(),
        staleness_ms: 0,
        bars_available: 241,
      },
    });
    const { container } = view();
    await screen.findByText(/ezur is operating/);
    expect(container.querySelector("[data-channel-watch]")).not.toBeNull();
  });

  it("hides the line when a position is open or the channel is missing", async () => {
    store.snapshot = snapshot({
      position: {
        symbol: "BTC",
        side: "long",
        units: 0.01,
        entry_price: 49_000,
        stop_price: 47_000,
        target_price: null,
        opened_ts: "2026-12-24T20:00:00Z",
        unrealized: 2.1,
        r_open: 0.1,
      },
    });
    const first = view();
    await screen.findByText(/ezur is/);
    expect(first.container.querySelector("[data-channel-watch]")).toBeNull();
    first.unmount();

    store.snapshot = snapshot({
      strategy: {
        ...(snapshot().strategy as object),
        phases: [phase("channel", "no breakout")],
      },
    });
    const second = view();
    await screen.findByText(/ezur is/);
    expect(second.container.querySelector("[data-channel-watch]")).toBeNull();
  });
});
