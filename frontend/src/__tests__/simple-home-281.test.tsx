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
import {
  DEFAULT_PAPER_GOAL,
  paperGoalCount,
  paperGoalHint,
  paperGoalLine,
  paperGoalPfLabel,
  paperGoalProgress,
  paperGoalRule,
  paperGoalStatus,
} from "../paperGoal";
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

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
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

describe("paper goal helpers", () => {
  it("measures progress and caps the bar", () => {
    expect(paperGoalProgress(goal({ trades: 12 }))).toEqual({ pct: 30, tradesToGo: 28, done: false });
    expect(paperGoalProgress(goal({ trades: 40 }))).toEqual({ pct: 100, tradesToGo: 0, done: true });
    expect(paperGoalProgress(goal({ trades: 45 }))).toEqual({ pct: 100, tradesToGo: 0, done: true });
    expect(paperGoalProgress(goal({ trades: 0 })).pct).toBe(0);
  });

  it("names the four states", () => {
    expect(paperGoalStatus(goal()).word).toBe("Just started");
    expect(paperGoalStatus(goal({ trades: 3, on_track: true, status: "on_track" })).word).toBe("On track");
    expect(paperGoalStatus(goal({ trades: 3, status: "below" })).word).toBe("Below target");
    expect(
      paperGoalStatus(goal({ trades: 40, reached: true, on_track: true, status: "passed" })).word,
    ).toBe("Passed");
  });

  it("shows the profit factor or says there are no losses yet", () => {
    expect(paperGoalPfLabel(goal({ profit_factor: 1.8 }))).toBe("1.80");
    expect(paperGoalPfLabel(goal({ profit_factor: null, has_wins: true }))).toBe("no losses yet");
    expect(paperGoalPfLabel(goal())).toBe("—");
  });

  it("writes the status line, the rule and the hint", () => {
    expect(paperGoalLine(goal())).toBe(
      "No trades closed since 2026-12-23 yet. The test needs 40 closed trades.",
    );
    expect(
      paperGoalLine(goal({ trades: 12, profit_factor: 1.8, on_track: true, status: "on_track" })),
    ).toBe("On track: profit factor 1.80 is above 1.335. 28 more trades to close the test.");
    expect(
      paperGoalLine(goal({ trades: 3, profit_factor: null, has_wins: true, on_track: true, status: "on_track" })),
    ).toBe("On track: no losses yet. 37 more trades to close the test.");
    expect(paperGoalLine(goal({ trades: 5, profit_factor: 0.8, status: "below" }))).toBe(
      "Below target: profit factor 0.80 is under 1.335. 35 trades left to turn it around.",
    );
    expect(
      paperGoalLine(goal({ trades: 40, profit_factor: 1.52, reached: true, on_track: true, status: "passed" })),
    ).toBe("Goal reached: 40 trades closed and profit factor 1.52 is above 1.335.");
    expect(paperGoalRule(DEFAULT_PAPER_GOAL)).toBe(
      "The test passes when 40 trades close and the profit factor is above 1.335.",
    );
    expect(paperGoalHint(goal({ trades: 12 }))).toBe(
      "Started 2026-12-23 · 28 trades to go · Paper money only. No real order is placed.",
    );
    expect(paperGoalHint(goal({ trades: 40 }))).toContain("All trades closed");
    expect(paperGoalCount(goal({ trades: 12 }))).toBe("12 of 40 trades");
    expect(paperGoalCount(goal({ trades: 41 }))).toBe("41 trades closed");
  });
});

describe("weekSquares: the first week of January", () => {
  it("counts the days of the week that fall in December", () => {
    const weeks = weekSquares(
      [
        { closed_ts: "2025-12-30T10:00:00Z", pnl_net: 50 },
        { closed_ts: "2025-12-31T10:00:00Z", pnl_net: -10 },
        { closed_ts: "2026-01-01T10:00:00Z", pnl_net: 20 },
        { closed_ts: "2025-12-23T10:00:00Z", pnl_net: 999 },
        { closed_ts: "2026-01-05T10:00:00Z", pnl_net: 999 },
      ],
      Date.parse("2026-01-02T12:00:00Z"),
    );
    expect(weeks).toHaveLength(1);
    expect(weeks[0].key).toBe("2025-12-29");
    expect(weeks[0].trades).toBe(3);
    expect(weeks[0].wins).toBe(2);
    expect(weeks[0].losses).toBe(1);
    expect(weeks[0].pnl).toBe(60);
    expect(weeks[0].state).toBe("good");
  });
});

describe("Simple home 0.2.81: paper test card", () => {
  it("shows the paper test with an empty book", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card).not.toBeNull();
    expect(card.getAttribute("data-paper-goal-status")).toBe("empty");
    expect(card.querySelector("[data-paper-goal-title]")?.textContent).toBe("40 trades on paper");
    expect(card.querySelector("[data-paper-goal-status-word]")?.textContent).toBe("Just started");
    expect(card.querySelector("[data-paper-goal-trades]")?.textContent).toBe("0 of 40 trades");
    expect(card.querySelector("[data-paper-goal-to-go]")?.textContent).toBe("40 trades to go");
    expect(card.querySelector("[data-paper-goal-pf]")?.textContent).toBe("—");
    expect(card.querySelector("[data-paper-goal-winrate]")?.textContent).toBe("—");
    expect(card.querySelector("[data-paper-goal-avgr]")?.textContent).toBe("—");
    expect(card.querySelector("[data-paper-goal-net]")?.textContent).toBe("—");
    const bar = card.querySelector("[data-paper-goal-bar]") as HTMLElement;
    expect(bar.getAttribute("data-paper-goal-pct")).toBe("0");
    expect(bar.getAttribute("aria-valuenow")).toBe("0");
    expect(card.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "No trades closed since 2026-12-23 yet. The test needs 40 closed trades.",
    );
    expect(card.querySelector("[data-paper-goal-rule]")?.textContent).toBe(
      "The test passes when 40 trades close and the profit factor is above 1.335.",
    );
    expect(card.querySelector("[data-paper-goal-hint]")?.textContent).toMatch(
      /^Started 2026-12-23( \(\d+ (day|days) ago\)| \(today\))? · 40 trades to go · Paper money only\. No real order is placed\.$/,
    );
    expect(card.querySelector("[data-paper-goal-backtest]")?.textContent).toContain(
      "The 2020-2026 test made profit factor 2.03 over 994 trades.",
    );
    expect(card.querySelector("[data-paper-goal-backtest]")?.textContent).toContain(
      "40 trades take about 3 months.",
    );
  });

  it("shows an on-track paper test with the numbers", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 12,
        wins: 4,
        losses: 8,
        gross_profit: 900,
        gross_loss: 500,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        avg_r: 0.42,
        net: 400,
        max_drawdown: 120,
        days: 5,
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.getAttribute("data-paper-goal-status")).toBe("on_track");
    expect(card.querySelector("[data-paper-goal-status-word]")?.textContent).toBe("On track");
    expect(card.querySelector("[data-paper-goal-trades]")?.textContent).toBe("12 of 40 trades");
    expect(card.querySelector("[data-paper-goal-to-go]")?.textContent).toBe("28 trades to go");
    expect(card.querySelector("[data-paper-goal-pf]")?.textContent).toBe("1.80");
    expect(card.querySelector("[data-paper-goal-winrate]")?.textContent).toBe("33%");
    expect(card.querySelector("[data-paper-goal-avgr]")?.textContent).toBe("+0.42 R");
    expect(card.querySelector("[data-paper-goal-net]")?.textContent).toBe("+400");
    expect(card.querySelector("[data-paper-goal-bar]")?.getAttribute("data-paper-goal-pct")).toBe("30");
    expect(card.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "On track: profit factor 1.80 is above 1.335. 28 more trades to close the test.",
    );
  });

  it("shows a passed paper test", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 40,
        wins: 14,
        losses: 26,
        profit_factor: 1.52,
        has_losses: true,
        has_wins: true,
        win_rate: 0.35,
        avg_r: 0.31,
        net: 1_250,
        trades_to_go: 0,
        progress_pct: 100,
        on_track: true,
        reached: true,
        status: "passed",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.getAttribute("data-paper-goal-status")).toBe("passed");
    expect(card.querySelector("[data-paper-goal-status-word]")?.textContent).toBe("Passed");
    expect(card.querySelector("[data-paper-goal-trades]")?.textContent).toBe("40 of 40 trades");
    expect(card.querySelector("[data-paper-goal-to-go]")?.textContent).toBe("All trades closed");
    expect(card.querySelector("[data-paper-goal-pf]")?.textContent).toBe("1.52");
    expect(card.querySelector("[data-paper-goal-net]")?.textContent).toBe("+1,250");
    expect(card.querySelector("[data-paper-goal-bar]")?.getAttribute("data-paper-goal-pct")).toBe("100");
    expect(card.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "Goal reached: 40 trades closed and profit factor 1.52 is above 1.335.",
    );
  });

  it("shows a below-target paper test and a no-losses paper test", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 5,
        wins: 1,
        losses: 4,
        profit_factor: 0.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.2,
        avg_r: -0.15,
        net: -60,
        trades_to_go: 35,
        progress_pct: 12.5,
        status: "below",
      }),
    });
    const first = view();
    await screen.findByText("recent closes");
    const below = first.container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(below.getAttribute("data-paper-goal-status")).toBe("below");
    expect(below.querySelector("[data-paper-goal-status-word]")?.textContent).toBe("Below target");
    expect(below.querySelector("[data-paper-goal-pf]")?.textContent).toBe("0.80");
    expect(below.querySelector("[data-paper-goal-net]")?.textContent).toBe("-60");
    expect(below.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "Below target: profit factor 0.80 is under 1.335. 35 trades left to turn it around.",
    );
    first.unmount();

    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 3,
        wins: 3,
        losses: 0,
        profit_factor: null,
        has_losses: false,
        has_wins: true,
        win_rate: 1,
        avg_r: 1.1,
        net: 300,
        trades_to_go: 37,
        progress_pct: 7.5,
        on_track: true,
        status: "on_track",
      }),
    });
    const second = view();
    await screen.findByText("recent closes");
    const noLosses = second.container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(noLosses.querySelector("[data-paper-goal-pf]")?.textContent).toBe("no losses yet");
    expect(noLosses.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "On track: no losses yet. 37 more trades to close the test.",
    );
  });

  it("uses the paper goal block the server sends", async () => {
    store.snapshot = snapshot({
      goal: { ...DEFAULT_GOAL, profit_factor: 1.9, trades: 300 },
      paper_goal: goal({
        target_trades: 30,
        target_pf: 1.5,
        trades: 10,
        profit_factor: 1.7,
        has_losses: true,
        has_wins: true,
        on_track: true,
        status: "on_track",
        trades_to_go: 20,
        progress_pct: 33.3,
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-title]")?.textContent).toBe("30 trades on paper");
    expect(card.querySelector("[data-paper-goal-trades]")?.textContent).toBe("10 of 30 trades");
    expect(card.querySelector("[data-paper-goal-rule]")?.textContent).toBe(
      "The test passes when 30 trades close and the profit factor is above 1.5.",
    );
    expect(card.querySelector("[data-paper-goal-backtest]")?.textContent).toContain(
      "profit factor 1.90 over 300 trades",
    );
  });
});
