import { fireEvent, render, screen } from "@testing-library/react";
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
import { DEFAULT_GOAL, goalProgress, goalYearsLine } from "../goal";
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

function yearStats(pnl: number) {
  return {
    closed: { trades: 10 },
    year: {
      year: 2026,
      trades: 10,
      pnl_net: pnl,
      start_equity: 25_000,
      return_pct: (pnl / 25_000) * 100,
      wins: 6,
      losses: 4,
    },
  };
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

describe("goal helpers", () => {
  it("measures progress toward the goal and caps the bar", () => {
    expect(goalProgress(12_000, 24_000)).toEqual({ pct: 50, rawPct: 50, reached: false, left: 12_000 });
    expect(goalProgress(30_000, 24_000)).toEqual({ pct: 100, rawPct: 125, reached: true, left: 0 });
    const down = goalProgress(-500, 24_000);
    expect(down.pct).toBe(0);
    expect(down.rawPct).toBeCloseTo(-2.0833, 3);
    expect(down.reached).toBe(false);
    expect(down.left).toBe(24_500);
    expect(goalProgress(100, 0).pct).toBe(0);
  });

  it("says the test years and the honest tail", () => {
    expect(goalYearsLine(DEFAULT_GOAL)).toBe(
      "Test years: 2020 +23,223 · 2021 +9,706 · 2022 +3,107 · 2023 +74,040 · 2024 +120,303 · 2025 +19,150 · 2026 +194,310. No losing year in the test. Not a promise.",
    );
    expect(goalYearsLine({ ...DEFAULT_GOAL, losing_years: [2025] })).toContain(
      "Losing years in the test: 2025.",
    );
  });
});

describe("weekSquares: trades, wins and losses per week", () => {
  it("counts the trades of each week", () => {
    const weeks = weekSquares(
      [
        { closed_ts: "2026-12-21T10:00:00Z", pnl_net: 120 },
        { closed_ts: "2026-12-22T10:00:00Z", pnl_net: -20 },
        { closed_ts: "2026-12-22T11:00:00Z", pnl_net: 30 },
        { closed_ts: "2026-12-14T10:00:00Z", pnl_net: -40 },
      ],
      Date.parse("2026-12-23T12:00:00Z"),
    );
    const thisWeek = weeks.find((week) => week.key === "2026-12-21");
    expect(thisWeek?.trades).toBe(3);
    expect(thisWeek?.wins).toBe(2);
    expect(thisWeek?.losses).toBe(1);
    expect(thisWeek?.pnl).toBe(130);
    const lastWeek = weeks.find((week) => week.key === "2026-12-14");
    expect(lastWeek?.trades).toBe(1);
    expect(lastWeek?.wins).toBe(0);
    expect(lastWeek?.losses).toBe(1);
  });
});

describe("Simple home 0.2.80: goal, day/night, plain words, week line", () => {
  it("shows the goal card with the honest numbers", async () => {
    store.snapshot = snapshot({ stats: yearStats(12_000) });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-goal-card]") as HTMLElement;
    expect(card).not.toBeNull();
    expect(card.querySelector("[data-goal-title]")?.textContent).toBe("24,000 a year");
    expect(card.querySelector("[data-goal-this-year]")?.textContent).toContain("+12,000");
    const bar = card.querySelector("[data-goal-bar]") as HTMLElement;
    expect(bar.getAttribute("data-goal-pct")).toBe("50");
    expect(bar.getAttribute("aria-valuenow")).toBe("50");
    expect(card.querySelector("[data-goal-progress]")?.textContent).toContain("50% of the goal");
    expect(card.querySelector("[data-goal-progress]")?.textContent).toContain("12,000 to go this year");
    expect(card.querySelector("[data-goal-honest]")?.textContent).toContain(
      "With 25,000 the average year is 63,406. To make 24,000 a year you need about 9,463.",
    );
    expect(card.querySelector("[data-goal-years]")?.textContent).toContain("2025 +19,150");
    expect(card.querySelector("[data-goal-years]")?.textContent).toContain("Not a promise.");
    expect(card.getAttribute("data-goal-reached")).toBe("false");
  });

  it("says when the goal is reached and when the year is down", async () => {
    store.snapshot = snapshot({ stats: yearStats(30_000) });
    const first = view();
    await screen.findByText("recent closes");
    const card = first.container.querySelector("[data-goal-card]") as HTMLElement;
    expect(card.getAttribute("data-goal-reached")).toBe("true");
    expect(card.querySelector("[data-goal-progress]")?.textContent).toContain("Goal reached");
    expect(card.querySelector("[data-goal-progress]")?.textContent).toContain("125%");
    first.unmount();

    store.snapshot = snapshot({ stats: yearStats(-500) });
    const second = view();
    await screen.findByText("recent closes");
    const down = second.container.querySelector("[data-goal-card]") as HTMLElement;
    expect(down.querySelector("[data-goal-progress]")?.textContent).toContain("This year is down 500");
    expect(down.querySelector("[data-goal-bar]")?.getAttribute("data-goal-pct")).toBe("-2");
  });

  it("uses the goal block the server sends", async () => {
    store.snapshot = snapshot({
      stats: yearStats(6_000),
      goal: { ...DEFAULT_GOAL, target_per_year: 12_000, avg_year: 9_000, capital_for_target: 33_333 },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-goal-card]") as HTMLElement;
    expect(card.querySelector("[data-goal-title]")?.textContent).toBe("12,000 a year");
    expect(card.querySelector("[data-goal-honest]")?.textContent).toContain("the average year is 9,000");
    expect(card.querySelector("[data-goal-honest]")?.textContent).toContain("about 33,333");
  });

  it("switches between day and night from the home", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const toggle = container.querySelector("[data-daynight]") as HTMLElement;
    expect(toggle).not.toBeNull();
    expect(toggle.getAttribute("data-daynight")).toBe("night");
    const dayButton = container.querySelector("[data-daynight-day]") as HTMLButtonElement;
    const nightButton = container.querySelector("[data-daynight-night]") as HTMLButtonElement;
    expect(dayButton.getAttribute("aria-pressed")).toBe("false");
    expect(nightButton.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(dayButton);
    expect(document.documentElement.dataset.theme).toBe("daylight");
    expect(toggle.getAttribute("data-daynight")).toBe("day");
    expect(dayButton.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(nightButton);
    expect(document.documentElement.dataset.theme).toBe("wraith");
    expect(toggle.getAttribute("data-daynight")).toBe("night");
  });

  it("explains the words in plain English", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    expect(card).not.toBeNull();
    const rows = card.querySelectorAll("[data-glossary-row]");
    expect(rows).toHaveLength(22);
    const words = Array.from(rows).map((row) => row.querySelector("dt")?.textContent);
    expect(words).toEqual([
      "Stop",
      "Drawdown",
      "Profit factor",
      "Win rate",
      "Payoff",
      "Breakeven win rate",
      "What the test needs",
      "Expectancy",
      "Average R",
      "Fees and funding",
      "Recovery factor",
      "Losing streak",
      "Consistency",
      "Profit dependence",
      "Left on the table",
      "Tag",
      "Replay",
      "Week review",
      "t-statistic",
      "Volatility",
      "Walk-forward list",
      "Backtest",
    ]);
    expect(card.querySelector('[data-glossary-row="drawdown"] dd')?.textContent).toContain(
      "below its best day",
    );
  });

  it("shows this week's trades, wins and losses in the week card", async () => {
    const now = new Date();
    const monday = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
    const offset = (monday.getUTCDay() + 6) % 7;
    monday.setUTCDate(monday.getUTCDate() - offset);
    monday.setUTCHours(10, 0, 0, 0);
    api.trades.mockResolvedValue([
      { id: 1, side: "long", closed_ts: monday.toISOString(), exit_reason: "target", pnl_net: 150 },
      { id: 2, side: "short", closed_ts: new Date(monday.getTime() + 3_600_000).toISOString(), exit_reason: "stop", pnl_net: -25 },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const line = container.querySelector("[data-week-line]") as HTMLElement;
    expect(line).not.toBeNull();
    expect(line.textContent).toBe("This week: 2 trades closed · 1 won · 1 lost · +125.");
  });

  it("says when this week has no closed trades yet", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-week-line]")?.textContent).toBe(
      "This week: no closed trades yet.",
    );
  });
});
