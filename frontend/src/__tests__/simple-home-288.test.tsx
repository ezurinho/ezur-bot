import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, SnapshotData } from "../types";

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
import { DEFAULT_PAPER_GOAL, paperGoalPaceLine } from "../paperGoal";
import {
  yearConsistency,
  yearConsistencyLine,
  yearDays,
  yearDaysRideLine,
} from "../yearRide";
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

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
}

const YEAR = new Date().getUTCFullYear();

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

describe("year consistency", () => {
  it("names the best day share of the year's net and the 50% line", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const carried = yearConsistency(
      [
        { pnl_net: 100, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: -20, closed_ts: `${YEAR}-01-11T12:00:00Z` },
        { pnl_net: 50, closed_ts: `${YEAR}-01-12T12:00:00Z` },
      ],
      now,
    );
    expect(carried.days).toBe(3);
    expect(carried.net).toBe(130);
    expect(carried.bestDay).toBe(100);
    expect(carried.bestSharePct).toBeCloseTo(76.923, 2);
    expect(yearConsistencyLine(carried)).toBe(
      "The best day made 77% of the year's net. Over 50% means one day carries the year.",
    );
    const steady = yearConsistency(
      [
        { pnl_net: 40, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: 30, closed_ts: `${YEAR}-01-11T12:00:00Z` },
        { pnl_net: 30, closed_ts: `${YEAR}-01-12T12:00:00Z` },
      ],
      now,
    );
    expect(steady.bestSharePct).toBeCloseTo(40, 2);
    expect(yearConsistencyLine(steady)).toBe(
      "The best day made 40% of the year's net. Under 50% is steady.",
    );
    const losing = yearConsistency(
      [
        { pnl_net: -10, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: -20, closed_ts: `${YEAR}-01-11T12:00:00Z` },
      ],
      now,
    );
    expect(losing.bestSharePct).toBeNull();
    expect(yearConsistencyLine(losing)).toBe(
      "The best day made -10.00. The year is not in profit yet, so there is no share to show.",
    );
    const one = yearConsistency([{ pnl_net: 200, closed_ts: `${YEAR}-12-02T12:00:00Z` }], now);
    expect(yearConsistencyLine(one)).toBeNull();
    expect(yearConsistencyLine(yearConsistency([], now))).toBeNull();
  });
});

describe("day ride", () => {
  it("averages green and red days and counts the longest red day streak", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const out = yearDays(
      [
        { pnl_net: 100, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: -20, closed_ts: `${YEAR}-01-11T12:00:00Z` },
        { pnl_net: -30, closed_ts: `${YEAR}-01-12T12:00:00Z` },
        { pnl_net: 50, closed_ts: `${YEAR}-01-13T12:00:00Z` },
      ],
      now,
    );
    expect(out.avgGreen).toBe(75);
    expect(out.avgRed).toBe(-25);
    expect(out.longestRedStreak).toBe(2);
    expect(yearDaysRideLine(out)).toBe(
      "Average green day +75.00, average red day -25.00. Longest red streak: 2 days.",
    );
    const allGreen = yearDays(
      [
        { pnl_net: 80, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: 40, closed_ts: `${YEAR}-01-11T12:00:00Z` },
      ],
      now,
    );
    expect(allGreen.avgRed).toBeNull();
    expect(allGreen.longestRedStreak).toBe(0);
    expect(yearDaysRideLine(allGreen)).toBe("Average green day +60.00. No red day yet.");
    const allRed = yearDays(
      [
        { pnl_net: -10, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: -20, closed_ts: `${YEAR}-01-11T12:00:00Z` },
      ],
      now,
    );
    expect(allRed.avgGreen).toBeNull();
    expect(yearDaysRideLine(allRed)).toBe("Average red day -15.00. Longest red streak: 2 days.");
    const one = yearDays([{ pnl_net: 200, closed_ts: `${YEAR}-12-02T12:00:00Z` }], now);
    expect(yearDaysRideLine(one)).toBeNull();
    expect(yearDaysRideLine(yearDays([], now))).toBeNull();
  });
});

describe("paper test pace", () => {
  it("says how fast the test fills and when it should close", () => {
    const now = Date.parse("2026-12-23T17:00:00Z");
    const fast = goal({
      start: "2026-12-23T00:00:00Z",
      trades: 12,
      trades_to_go: 28,
      target_trades: 40,
      trades_per_day: 24,
      eta_days: 1.17,
      eta_date: "2026-12-25",
    });
    expect(paperGoalPaceLine(fast, now)).toBe(
      "12 trades in 17 hours. At this pace, 40 trades close around Dec 25.",
    );
    expect(paperGoalPaceLine({ ...fast, eta_date: "2026-12-23" }, now)).toBe(
      "12 trades in 17 hours. At this pace, 40 trades close today.",
    );
    expect(paperGoalPaceLine({ ...fast, eta_date: "2027-01-05" }, now)).toBe(
      "12 trades in 17 hours. At this pace, 40 trades close around Jan 5, 2027.",
    );
    const slow = goal({
      start: "2026-12-20T00:00:00Z",
      trades: 12,
      trades_to_go: 28,
      target_trades: 40,
      trades_per_day: null,
      eta_days: null,
      eta_date: null,
    });
    expect(paperGoalPaceLine(slow, Date.parse("2026-12-23T00:00:00Z"))).toBe(
      "12 trades in 3 days. At this pace, 40 trades close around Dec 30.",
    );
    const firstHour = goal({
      start: "2026-12-23T00:00:00Z",
      trades: 2,
      trades_to_go: 38,
      target_trades: 40,
      trades_per_day: null,
      eta_days: null,
      eta_date: null,
    });
    expect(paperGoalPaceLine(firstHour, Date.parse("2026-12-23T00:30:00Z"))).toBe(
      "2 trades in the first hour. At this pace, 40 trades close today.",
    );
    expect(paperGoalPaceLine(goal(), now)).toBeNull();
    expect(paperGoalPaceLine({ ...fast, trades_to_go: 0 }, now)).toBeNull();
    expect(paperGoalPaceLine({ ...fast, start: "2026-12-24T00:00:00Z" }, now)).toBeNull();
  });
});

describe("Simple home 0.2.88: steady days and the finish line", () => {
  it("shows the pace line in the paper test card", async () => {
    const start = new Date(Date.now() - 12 * 3_600_000).toISOString();
    const eta = new Date(Date.now() + 3 * 86_400_000);
    const etaKey = eta.toISOString().slice(0, 10);
    const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const etaLabel = `${months[eta.getUTCMonth()]} ${eta.getUTCDate()}${
      eta.getUTCFullYear() === new Date().getUTCFullYear() ? "" : `, ${eta.getUTCFullYear()}`
    }`;
    store.snapshot = snapshot({
      paper_goal: goal({
        start,
        trades: 12,
        wins: 4,
        losses: 8,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        net: 200,
        trades_to_go: 28,
        progress_pct: 30,
        trades_per_day: 24,
        eta_days: 1.17,
        eta_date: etaKey,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-pace]")?.textContent).toBe(
      `12 trades in 12 hours. At this pace, 40 trades close around ${etaLabel}.`,
    );
  });

  it("shows the day ride and consistency lines in the what worked card", async () => {
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 100, opened_ts: `${YEAR}-01-10T08:00:00Z`, closed_ts: `${YEAR}-01-10T12:00:00Z` },
      { id: 2, symbol: "BTC", side: "long", exit_reason: "stop", pnl_net: -30, opened_ts: `${YEAR}-01-11T08:00:00Z`, closed_ts: `${YEAR}-01-11T12:00:00Z` },
      { id: 3, symbol: "ETH", side: "short", exit_reason: "target", pnl_net: 50, opened_ts: `${YEAR}-01-12T08:00:00Z`, closed_ts: `${YEAR}-01-12T12:00:00Z` },
      { id: 4, symbol: "ETH", side: "short", exit_reason: "stop", pnl_net: -20, opened_ts: `${YEAR}-01-12T13:00:00Z`, closed_ts: `${YEAR}-01-12T18:00:00Z` },
      { id: 5, symbol: "FIL", side: "short", exit_reason: "target", pnl_net: 10, opened_ts: `${YEAR}-01-13T08:00:00Z`, closed_ts: `${YEAR}-01-13T12:00:00Z` },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card.querySelector("[data-what-works-dayride]")?.textContent).toBe(
      "Average green day +46.67, average red day -30.00. Longest red streak: 1 day.",
    );
    expect(card.querySelector("[data-what-works-consistency]")?.textContent).toBe(
      "The best day made 91% of the year's net. Over 50% means one day carries the year.",
    );
    const row = container.querySelector('[data-glossary-row="consistency"]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.textContent).toContain("Consistency");
    expect(row.textContent).toContain("best day");
  });
});
