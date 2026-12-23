import { render, screen } from "@testing-library/react";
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
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { DAY_KEYS, DAY_WORDS, holdBucket, whatWorks } from "../whatWorks";
import { SimpleDashboard } from "../pages/SimpleDashboard";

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
        max_concurrent_positions: 4,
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
    <ThemeProvider>
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>
    </ThemeProvider>,
  );
}

function todayIso(hour: number): string {
  const now = new Date();
  return new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), hour, 0, 0),
  ).toISOString();
}

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({ forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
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

describe("hold time buckets", () => {
  it("puts a hold time in hours into the right bucket", () => {
    expect(holdBucket(0)).toBe("under_4h");
    expect(holdBucket(3.99)).toBe("under_4h");
    expect(holdBucket(4)).toBe("h4_to_1d");
    expect(holdBucket(23.9)).toBe("h4_to_1d");
    expect(holdBucket(24)).toBe("d1_to_3d");
    expect(holdBucket(71.9)).toBe("d1_to_3d");
    expect(holdBucket(72)).toBe("over_3d");
    expect(holdBucket(500)).toBe("over_3d");
    expect(holdBucket(-1)).toBeNull();
    expect(holdBucket(Number.NaN)).toBeNull();
    expect(holdBucket(Number.POSITIVE_INFINITY)).toBeNull();
  });
});

describe("what worked this year: weekday and hold time", () => {
  it("cuts the year's trades by UTC weekday and by hold time", () => {
    const now = Date.parse("2026-12-27T12:00:00Z");
    const trades = [
      { symbol: "BTC", exit_reason: "target", pnl_net: 100, opened_ts: "2026-12-21T10:00:00Z", closed_ts: "2026-12-21T12:00:00Z" },
      { symbol: "BTC", exit_reason: "stop", pnl_net: -30, opened_ts: "2026-12-22T04:00:00Z", closed_ts: "2026-12-22T12:00:00Z" },
      { symbol: "ETH", exit_reason: "stop", pnl_net: -20, opened_ts: "2026-12-22T12:00:00Z", closed_ts: "2026-12-22T18:00:00Z" },
      { symbol: "BTC", exit_reason: "target", pnl_net: 120, opened_ts: "2026-12-22T06:00:00Z", closed_ts: "2026-12-23T12:00:00Z" },
      { symbol: "ETH", exit_reason: "target", pnl_net: 80, opened_ts: "2026-12-19T12:00:00Z", closed_ts: "2026-12-24T12:00:00Z" },
      { symbol: "FIL", exit_reason: "target", pnl_net: 10, closed_ts: "2026-12-25T12:00:00Z" },
      { symbol: "FIL", exit_reason: "target", pnl_net: 5, opened_ts: "2026-12-25T14:00:00Z", closed_ts: "2026-12-25T13:00:00Z" },
      { symbol: "BTC", exit_reason: "target", pnl_net: 999, opened_ts: "2025-12-22T10:00:00Z", closed_ts: "2025-12-22T12:00:00Z" },
    ];
    const out = whatWorks(trades, now);
    expect(out.trades).toBe(7);
    expect(out.byDay.map((row) => [row.key, row.word, row.trades, row.net])).toEqual([
      ["fri", "Friday", 2, 15],
      ["tue", "Tuesday", 2, -50],
      ["wed", "Wednesday", 1, 120],
      ["mon", "Monday", 1, 100],
      ["thu", "Thursday", 1, 80],
    ]);
    expect(out.byHold.map((row) => [row.key, row.word, row.trades, row.net])).toEqual([
      ["h4_to_1d", "4h to 1 day", 2, -50],
      ["d1_to_3d", "1 to 3 days", 1, 120],
      ["under_4h", "under 4h", 1, 100],
      ["over_3d", "over 3 days", 1, 80],
    ]);
  });

  it("leaves the hold rows empty when no trade has usable times", () => {
    const now = Date.parse("2026-12-27T12:00:00Z");
    const trades = [
      { symbol: "BTC", exit_reason: "target", pnl_net: 10, closed_ts: "2026-12-21T12:00:00Z" },
    ];
    const out = whatWorks(trades, now);
    expect(out.byHold).toEqual([]);
    expect(out.byDay).toHaveLength(1);
    expect(out.byDay[0].key).toBe("mon");
  });
});

describe("Simple home 0.2.84: weekday and hold time in what worked, Average R word", () => {
  it("shows the weekday and hold time blocks in the what worked card", async () => {
    const todayKey = DAY_KEYS[new Date().getUTCDay()];
    const todayWord = DAY_WORDS[todayKey];
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 120, opened_ts: todayIso(0), closed_ts: todayIso(1) },
      { id: 2, symbol: "BTC", side: "short", exit_reason: "stop", pnl_net: -30, opened_ts: todayIso(1), closed_ts: todayIso(2) },
      {
        id: 3,
        symbol: "ETH",
        side: "long",
        exit_reason: "target",
        pnl_net: 80,
        opened_ts: new Date(Date.parse(todayIso(3)) - 30 * 3_600_000).toISOString(),
        closed_ts: todayIso(3),
      },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card.querySelector("[data-what-works-days]")).not.toBeNull();
    const days = card.querySelectorAll("[data-what-works-day]");
    expect(Array.from(days).map((el) => el.getAttribute("data-what-works-day"))).toEqual([todayKey]);
    expect(days[0].textContent).toContain(todayWord);
    expect(days[0].textContent).toContain("3 trades");
    expect(days[0].textContent).toContain("+170");

    const holds = card.querySelectorAll("[data-what-works-hold]");
    expect(Array.from(holds).map((el) => el.getAttribute("data-what-works-hold"))).toEqual([
      "under_4h",
      "d1_to_3d",
    ]);
    expect(holds[0].textContent).toContain("under 4h");
    expect(holds[0].textContent).toContain("2 trades");
    expect(holds[0].textContent).toContain("+90");
    expect(holds[1].textContent).toContain("1 to 3 days");
    expect(holds[1].textContent).toContain("1 trade");
    expect(holds[1].textContent).toContain("+80");
  });

  it("leaves out the hold time block when no trade has an open time", async () => {
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 50, closed_ts: todayIso(2) },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card.querySelector("[data-what-works-days]")).not.toBeNull();
    expect(card.querySelector("[data-what-works-holds]")).toBeNull();
    expect(card.querySelectorAll("[data-what-works-hold]")).toHaveLength(0);
  });

  it("explains Average R in plain words", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    const row = card.querySelector('[data-glossary-row="average-r"]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.textContent).toContain("Average R");
    expect(row.textContent).toContain("+1R means the trade made back");
  });
});
