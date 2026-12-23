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
import { DEFAULT_PAPER_GOAL, paperGoalRHistogram } from "../paperGoal";
import { yearDays, yearDaysLine } from "../yearRide";
import { whatWorks } from "../whatWorks";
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

describe("what worked by side", () => {
  it("cuts the year's trades into long, short and other", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const trades = [
      { symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 100, closed_ts: `${YEAR}-12-21T12:00:00Z` },
      { symbol: "BTC", side: "long", exit_reason: "stop", pnl_net: -30, closed_ts: `${YEAR}-12-22T12:00:00Z` },
      { symbol: "ETH", side: "short", exit_reason: "target", pnl_net: 50, closed_ts: `${YEAR}-12-22T13:00:00Z` },
      { symbol: "ETH", side: "short", exit_reason: "stop", pnl_net: -20, closed_ts: `${YEAR}-12-22T14:00:00Z` },
      { symbol: "FIL", side: "short", exit_reason: "target", pnl_net: 10, closed_ts: `${YEAR}-12-23T12:00:00Z` },
      { symbol: "FIL", exit_reason: "target", pnl_net: 5, closed_ts: `${YEAR}-12-23T13:00:00Z` },
      { symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 999, closed_ts: `${YEAR - 1}-12-23T13:00:00Z` },
    ];
    const out = whatWorks(trades, now);
    expect(out.bySide.map((row) => [row.key, row.word, row.trades, row.net])).toEqual([
      ["short", "Short", 3, 40],
      ["long", "Long", 2, 70],
      ["other", "Other", 1, 5],
    ]);
  });
});

describe("year days", () => {
  it("names the best and worst day and counts green and red days", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const trades = [
      { pnl_net: 100, closed_ts: `${YEAR}-01-10T08:00:00Z` },
      { pnl_net: -20, closed_ts: `${YEAR}-01-10T12:00:00Z` },
      { pnl_net: -30, closed_ts: `${YEAR}-02-10T12:00:00Z` },
      { pnl_net: 50, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      { pnl_net: 10, closed_ts: `${YEAR}-03-10T18:00:00Z` },
      { pnl_net: 999, closed_ts: `${YEAR - 1}-03-10T18:00:00Z` },
    ];
    const out = yearDays(trades, now);
    expect(out.rows.map((row) => [row.key, row.trades, row.net])).toEqual([
      [`${YEAR}-01-10`, 2, 80],
      [`${YEAR}-02-10`, 1, -30],
      [`${YEAR}-03-10`, 2, 60],
    ]);
    expect(out.best?.key).toBe(`${YEAR}-01-10`);
    expect(out.worst?.key).toBe(`${YEAR}-02-10`);
    expect(out.green).toBe(2);
    expect(out.red).toBe(1);
    expect(yearDaysLine(out)).toBe("Best day: +80.00. Worst day: -30.00. 2 green days, 1 red day.");
    const one = yearDays([{ pnl_net: 200, closed_ts: `${YEAR}-12-02T12:00:00Z` }], now);
    expect(yearDaysLine(one)).toBe("Only one day so far: +200.00.");
    const allGreen = yearDays(
      [
        { pnl_net: 80, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: 40, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      ],
      now,
    );
    expect(yearDaysLine(allGreen)).toBe("Best day: +80.00. Worst day: +40.00. 2 green days, no red day.");
    expect(yearDaysLine(yearDays([], now))).toBeNull();
  });
});

describe("paper test R histogram", () => {
  it("orders the five buckets and hides an empty histogram", () => {
    const out = paperGoalRHistogram(
      goal({
        r_histogram: [
          { key: "over_2", label: "over 2R", count: 1 },
          { key: "under_-1", label: "under -1R", count: 2 },
          { key: "1_to_2", label: "1R to 2R", count: 3 },
        ],
      }),
    );
    expect(out.map((bucket) => [bucket.key, bucket.label, bucket.count])).toEqual([
      ["under_-1", "under -1R", 2],
      ["m1_to_0", "-1R to 0", 0],
      ["0_to_1", "0 to 1R", 0],
      ["1_to_2", "1R to 2R", 3],
      ["over_2", "over 2R", 1],
    ]);
    expect(paperGoalRHistogram(goal())).toEqual([]);
    expect(
      paperGoalRHistogram(
        goal({
          r_histogram: [
            { key: "under_-1", label: "under -1R", count: 0 },
            { key: "m1_to_0", label: "-1R to 0", count: 0 },
            { key: "0_to_1", label: "0 to 1R", count: 0 },
            { key: "1_to_2", label: "1R to 2R", count: 0 },
            { key: "over_2", label: "over 2R", count: 0 },
          ],
        }),
      ),
    ).toEqual([]);
  });
});

describe("Simple home 0.2.87: where the edge comes from", () => {
  it("shows the R histogram in the paper test card", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 12,
        wins: 4,
        losses: 8,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        net: 200,
        r_histogram: [
          { key: "under_-1", label: "under -1R", count: 0 },
          { key: "m1_to_0", label: "-1R to 0", count: 3 },
          { key: "0_to_1", label: "0 to 1R", count: 2 },
          { key: "1_to_2", label: "1R to 2R", count: 4 },
          { key: "over_2", label: "over 2R", count: 2 },
        ],
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    const hist = card.querySelector("[data-paper-goal-rhist]") as HTMLElement;
    expect(hist).not.toBeNull();
    expect(hist.querySelector(".home-rhist-title")?.textContent).toBe("How the trades ended, in R");
    const buckets = hist.querySelectorAll("[data-rhist-bucket]");
    expect(
      Array.from(buckets).map((el) => [el.getAttribute("data-rhist-bucket"), el.getAttribute("data-rhist-count")]),
    ).toEqual([
      ["under_-1", "0"],
      ["m1_to_0", "3"],
      ["0_to_1", "2"],
      ["1_to_2", "4"],
      ["over_2", "2"],
    ]);
    expect(buckets[0].querySelector(".home-rhist-bar")?.getAttribute("style")).toContain("height: 0%");
    expect(buckets[3].querySelector(".home-rhist-bar")?.getAttribute("style")).toContain("height: 100%");
    expect(buckets[1].textContent).toContain("-1R to 0");
    expect(buckets[1].textContent).toContain("3");
  });

  it("shows the by side block and the day stats in the what worked card", async () => {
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
    const sides = card.querySelector("[data-what-works-sides]") as HTMLElement;
    expect(sides).not.toBeNull();
    const short = sides.querySelector('[data-what-works-side="short"]') as HTMLElement;
    expect(short.textContent).toContain("Short");
    expect(short.textContent).toContain("3 trades");
    expect(short.textContent).toContain("+40");
    const long = sides.querySelector('[data-what-works-side="long"]') as HTMLElement;
    expect(long.textContent).toContain("Long");
    expect(long.textContent).toContain("2 trades");
    expect(long.textContent).toContain("+70");
    expect(card.querySelector("[data-what-works-daystats]")?.textContent).toBe(
      "Best day: +100.00. Worst day: -30.00. 3 green days, 1 red day.",
    );
  });
});
