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
import {
  SimpleDashboard,
  nextLookProgress,
  timeframeMinutes,
  timeframeWord,
} from "../pages/SimpleDashboard";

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

function members() {
  return [
    {
      symbol: "BTC",
      status: "running",
      has_position: true,
      has_pending: false,
      side: "long",
      units: 10,
      open_risk: 250,
      unrealized: 120,
      last_price: 60_000,
      block_reason: null,
    },
    {
      symbol: "ETH",
      status: "running",
      has_position: false,
      has_pending: false,
      side: null,
      units: 0,
      open_risk: 0,
      unrealized: 0,
      last_price: 3_000,
      block_reason: null,
    },
    {
      symbol: "FIL",
      status: "running",
      has_position: false,
      has_pending: false,
      side: null,
      units: 0,
      open_risk: 0,
      unrealized: 0,
      last_price: 4.2,
      block_reason: "correlation",
    },
    {
      symbol: "XRP",
      status: "running",
      has_position: false,
      has_pending: true,
      side: "short",
      units: 0,
      open_risk: 0,
      unrealized: 0,
      last_price: 2.1,
      block_reason: null,
    },
  ];
}

beforeEach(() => {
  vi.clearAllMocks();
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

describe("Simple home 0.2.78: the coins and the next look", () => {
  it("shows every coin the bot watches with plain words", async () => {
    store.snapshot = snapshot({
      portfolio: {
        enabled: true,
        symbols: ["BTC", "ETH", "FIL", "XRP"],
        open_positions: 1,
        max_concurrent: 5,
        open_risk: 250,
        max_open_risk_pct: 6,
        unrealized: 120,
        members: members(),
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const section = container.querySelector("[data-coin-chips]") as HTMLElement;
    expect(section).not.toBeNull();
    const chips = section.querySelectorAll("[data-coin-chip]");
    expect(chips).toHaveLength(4);
    const btc = section.querySelector('[data-coin-chip="BTC"]') as HTMLElement;
    expect(btc.getAttribute("data-coin-state")).toBe("in");
    expect(btc.textContent).toContain("in a trade");
    expect(btc.textContent).toContain("+120");
    const eth = section.querySelector('[data-coin-chip="ETH"]') as HTMLElement;
    expect(eth.getAttribute("data-coin-state")).toBe("watch");
    expect(eth.textContent).toContain("watching");
    const fil = section.querySelector('[data-coin-chip="FIL"]') as HTMLElement;
    expect(fil.getAttribute("data-coin-state")).toBe("wait");
    expect(fil.textContent).toContain("waiting");
    const xrp = section.querySelector('[data-coin-chip="XRP"]') as HTMLElement;
    expect(xrp.getAttribute("data-coin-state")).toBe("soon");
    expect(xrp.textContent).toContain("order ready");
  });

  it("says when the bot looks at the market next", async () => {
    store.snapshot = snapshot({
      portfolio: {
        enabled: true,
        symbols: ["BTC", "ETH", "FIL", "XRP"],
        open_positions: 0,
        max_concurrent: 5,
        open_risk: 0,
        max_open_risk_pct: 6,
        unrealized: 0,
        members: members(),
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const hint = container.querySelector("[data-next-look]")?.textContent ?? "";
    expect(hint).toContain("every 4 hours");
    expect(hint).toContain("Next look in");
    const ring = container.querySelector("[data-session-ring]") as HTMLElement;
    expect(ring.getAttribute("aria-label")).toContain("Next look in");
    expect(ring.textContent).toContain("next look");
  });

  it("does not show the coin row when the portfolio is off", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-coin-chips]")).toBeNull();
  });
});

describe("nextLookProgress and timeframe words", () => {
  it("reads the strategy timeframe", () => {
    expect(timeframeMinutes("4h")).toBe(240);
    expect(timeframeMinutes("15m")).toBe(15);
    expect(timeframeMinutes("1d")).toBe(1440);
    expect(timeframeMinutes("weird")).toBeNull();
    expect(timeframeMinutes(null)).toBeNull();
    expect(timeframeWord("4h")).toBe("4 hours");
    expect(timeframeWord("1h")).toBe("hour");
    expect(timeframeWord("15m")).toBe("15 minutes");
    expect(timeframeWord("1d")).toBe("day");
    expect(timeframeWord(null)).toBe("candle");
  });

  it("counts down to the next candle close", () => {
    const now = Date.parse("2026-12-23T01:30:00Z");
    const look = nextLookProgress("4h", now);
    expect(look).not.toBeNull();
    expect(look?.leftMs).toBe(2.5 * 3600_000);
    expect(look?.fraction).toBeCloseTo(0.375, 3);
    expect(nextLookProgress(null, now)).toBeNull();
  });
});
