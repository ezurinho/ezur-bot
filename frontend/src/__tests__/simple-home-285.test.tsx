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
import { DEFAULT_GOAL } from "../goal";
import { liveChecklist } from "../liveChecklist";
import { DEFAULT_PAPER_GOAL } from "../paperGoal";
import { yearCosts, yearCostsLine } from "../yearCosts";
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

function todayIso(hour: number): string {
  const now = new Date();
  return new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), hour, 0, 0),
  ).toISOString();
}

const LIMITS = { max_order_notional_usd: 100, max_daily_loss_usd: 50 };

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

describe("before real money checklist", () => {
  it("marks all four checks done when the test passed, matches, limits are on and data is fresh", () => {
    const out = liveChecklist({
      goal: DEFAULT_GOAL,
      paper: goal({
        trades: 40,
        wins: 14,
        losses: 26,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3,
        reached: true,
        status: "passed",
      }),
      limits: LIMITS,
      killSwitch: false,
      online: true,
      fresh: true,
    });
    expect(out.total).toBe(4);
    expect(out.done).toBe(4);
    expect(out.ready).toBe(true);
    expect(out.items.map((item) => [item.key, item.done])).toEqual([
      ["test", true],
      ["match", true],
      ["limits", true],
      ["live", true],
    ]);
    expect(out.items[0].line).toBe("40 trades closed and profit factor 1.80 is above 1.335.");
    expect(out.items[1].line).toBe(
      "Profit factor and win rate are inside the 20% band of the 2020-2026 test.",
    );
    expect(out.items[2].line).toBe("Max 100 per order and a stop after 50 lost in a day.");
    expect(out.items[3].line).toBe("The bot is answering and new candles are arriving.");
  });

  it("shows what is still missing before real money", () => {
    const out = liveChecklist({
      goal: DEFAULT_GOAL,
      paper: goal({
        trades: 12,
        wins: 4,
        losses: 8,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        on_track: true,
        status: "on_track",
      }),
      limits: null,
      killSwitch: false,
      online: false,
      fresh: false,
    });
    expect(out.done).toBe(1);
    expect(out.ready).toBe(false);
    expect(out.items.map((item) => [item.key, item.done])).toEqual([
      ["test", false],
      ["match", true],
      ["limits", false],
      ["live", false],
    ]);
    expect(out.items[0].line).toBe("40 trades must close with profit factor above 1.335.");
    expect(out.items[2].line).toBe("The safety limits were not read from the server yet.");
    expect(out.items[3].line).toBe("The bot is not answering right now.");
  });

  it("handles a failed test, a mismatch, the kill switch and stale data", () => {
    const out = liveChecklist({
      goal: DEFAULT_GOAL,
      paper: goal({
        trades: 40,
        wins: 10,
        losses: 30,
        profit_factor: 0.9,
        has_losses: true,
        has_wins: true,
        win_rate: 0.25,
        status: "below",
      }),
      limits: LIMITS,
      killSwitch: true,
      online: true,
      fresh: false,
    });
    expect(out.done).toBe(0);
    expect(out.items[0].line).toBe("40 trades closed; profit factor 0.90 is not above 1.335 yet.");
    expect(out.items[1].line).toBe(
      "Profit factor or win rate is outside the 20% band of the 2020-2026 test.",
    );
    expect(out.items[2].line).toBe("The kill switch file is there: real orders are blocked.");
    expect(out.items[3].line).toBe("No new candles are arriving right now.");
  });

  it("asks for one win and one loss before comparing with the old test", () => {
    const out = liveChecklist({
      goal: DEFAULT_GOAL,
      paper: goal({ trades: 40, wins: 40, losses: 0, profit_factor: null, has_wins: true, win_rate: 1 }),
      limits: LIMITS,
      killSwitch: false,
      online: true,
      fresh: true,
    });
    expect(out.items[0].done).toBe(false);
    expect(out.items[0].line).toBe("40 trades closed; the profit factor is not above 1.335 yet.");
    expect(out.items[1].done).toBe(false);
    expect(out.items[1].line).toBe("Needs one win and one loss to compare with the 2020-2026 test.");
  });
});

describe("year costs", () => {
  it("adds up this year's fees, funding and net before them", () => {
    const now = Date.parse("2026-12-27T12:00:00Z");
    const out = yearCosts(
      [
        { pnl_net: 100, fees: 2, funding: 0, closed_ts: "2026-12-21T12:00:00Z" },
        { pnl_net: -30, fees: 1.5, funding: -0.5, closed_ts: "2026-12-22T12:00:00Z" },
        { pnl_net: 50, fees: 1, funding: 0, closed_ts: "2025-12-22T12:00:00Z" },
        { pnl_net: null, fees: 9, funding: 9, closed_ts: "2026-12-23T12:00:00Z" },
        { pnl_net: 10, fees: 1, funding: 0, closed_ts: null },
      ],
      now,
    );
    expect(out).toEqual({ trades: 2, fees: 3.5, funding: -0.5, costs: 4, net: 70, gross: 74 });
  });

  it("writes the year costs line in plain words", () => {
    expect(yearCostsLine({ trades: 0, fees: 0, funding: 0, costs: 0, net: 0, gross: 0 })).toBeNull();
    expect(
      yearCostsLine({ trades: 3, fees: 0, funding: 0, costs: 0, net: 50, gross: 50 }),
    ).toBe("No fees or funding this year so far.");
    expect(
      yearCostsLine({ trades: 2, fees: 3.5, funding: -0.5, costs: 4, net: 70, gross: 74 }),
    ).toBe("Fees and funding took 4.00 this year. Before them the year would be +74.00.");
    expect(
      yearCostsLine({ trades: 2, fees: 1, funding: 3.5, costs: -2.5, net: 70, gross: 67.5 }),
    ).toBe("Fees and funding added 2.50 this year. Before them the year would be +67.50.");
  });
});

describe("Simple home 0.2.85: before real money checklist and year costs", () => {
  it("shows the checklist card with three of four checks done", async () => {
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
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-ready-card]") as HTMLElement;
    expect(card).not.toBeNull();
    expect(card.getAttribute("data-ready-done")).toBe("3");
    expect(card.getAttribute("data-ready-total")).toBe("4");
    expect(card.getAttribute("data-ready-state")).toBe("wait");
    expect(card.querySelector("[data-ready-count]")?.textContent).toBe("3 of 4 checks done");
    const items = card.querySelectorAll("[data-ready-item]");
    expect(Array.from(items).map((el) => [el.getAttribute("data-ready-item"), el.getAttribute("data-ready-check")])).toEqual([
      ["test", "todo"],
      ["match", "done"],
      ["limits", "done"],
      ["live", "done"],
    ]);
    expect(items[0].textContent).toContain("The paper test passed");
    expect(items[0].textContent).toContain("40 trades must close with profit factor above 1.335.");
    expect(items[1].textContent).toContain("The paper test looks like the old test");
    expect(items[2].textContent).toContain("Max 100 per order and a stop after 50 lost in a day.");
    expect(items[3].textContent).toContain("The bot is answering and new candles are arriving.");
    expect(card.querySelector("[data-ready-hint]")?.textContent).toContain("a gate, not a promise");
  });

  it("shows all four checks done when the paper test passed", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 40,
        wins: 14,
        losses: 26,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3,
        net: 500,
        reached: true,
        status: "passed",
        trades_to_go: 0,
        progress_pct: 100,
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-ready-card]") as HTMLElement;
    expect(card.getAttribute("data-ready-done")).toBe("4");
    expect(card.getAttribute("data-ready-state")).toBe("ready");
    expect(card.querySelector("[data-ready-count]")?.textContent).toBe("4 of 4 checks done");
    expect(card.querySelector("[data-ready-count]")?.className).toContain("home-ready-chip-done");
    const test = card.querySelector('[data-ready-item="test"]') as HTMLElement;
    expect(test.getAttribute("data-ready-check")).toBe("done");
    expect(test.textContent).toContain("40 trades closed and profit factor 1.80 is above 1.335.");
  });

  it("shows the kill switch and stale data as checks not done", async () => {
    store.snapshot = snapshot({
      data: {
        provider: "okx",
        quality: "ok",
        last_bar_ts: new Date(Date.now() - 5 * 3_600_000).toISOString(),
        staleness_ms: 0,
        bars_available: 8,
      },
    });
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
      kill_switch: true,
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
    const card = container.querySelector("[data-ready-card]") as HTMLElement;
    const limits = card.querySelector('[data-ready-item="limits"]') as HTMLElement;
    expect(limits.getAttribute("data-ready-check")).toBe("todo");
    expect(limits.textContent).toContain("The kill switch file is there: real orders are blocked.");
    const live = card.querySelector('[data-ready-item="live"]') as HTMLElement;
    expect(live.getAttribute("data-ready-check")).toBe("todo");
    expect(live.textContent).toContain("No new candles are arriving right now.");
  });

  it("shows the year costs line in the what worked card", async () => {
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 100, fees: 2, funding: 0, opened_ts: todayIso(0), closed_ts: todayIso(1) },
      { id: 2, symbol: "BTC", side: "short", exit_reason: "stop", pnl_net: -30, fees: 1.5, funding: -0.5, opened_ts: todayIso(1), closed_ts: todayIso(2) },
      { id: 3, symbol: "ETH", side: "long", exit_reason: "target", pnl_net: 50, fees: 1, funding: 0, opened_ts: "2025-12-20T10:00:00Z", closed_ts: "2025-12-20T12:00:00Z" },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    const line = card.querySelector("[data-what-works-costs]") as HTMLElement;
    expect(line).not.toBeNull();
    expect(line.textContent).toBe(
      "Fees and funding took 4.00 this year. Before them the year would be +74.00.",
    );
  });

  it("explains fees and funding in plain words", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    const row = card.querySelector('[data-glossary-row="fees-funding"]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.textContent).toContain("Fees and funding");
    expect(row.textContent).toContain("every few hours");
  });
});
