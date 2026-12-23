import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
import {
  DEFAULT_PAPER_GOAL,
  paperGoalSummaryText,
  paperGoalTestChanceLine,
} from "../paperGoal";
import { drawdownRoom, drawdownRoomLine } from "../riskRoom";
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

const RENDER_SEED = goal({
  trades: 12,
  wins: 4,
  losses: 8,
  gross_profit: 450,
  gross_loss: 250,
  profit_factor: 1.8,
  win_rate: 0.3333,
  avg_win: 112.5,
  avg_loss: 31.25,
  has_wins: true,
  has_losses: true,
  net: 200,
  avg_r: 1.6667,
  on_track: true,
  status: "on_track",
  trades_to_go: 28,
  progress_pct: 30,
});

const TEST_NUMBERS = { profit_factor: 2.03, win_rate: 0.3 };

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

describe("drawdown room helpers", () => {
  it("measures how far the account is under its best and the room left", () => {
    expect(drawdownRoom(37_025, 37_025, 20)).toEqual({
      underPct: 0,
      roomPct: 20,
      roomMoney: 7_405,
      limitPct: 20,
      atBest: true,
      reached: false,
    });
    const under = drawdownRoom(35_914.25, 37_025, 20);
    expect(under?.underPct).toBe(3);
    expect(under?.roomPct).toBe(17);
    expect(under?.roomMoney).toBeCloseTo(6_294.25, 2);
    expect(under?.atBest).toBe(false);
    expect(under?.reached).toBe(false);
    expect(drawdownRoom(29_620, 37_025, 20)?.reached).toBe(true);
    expect(drawdownRoom(37_025, 37_025, 0)).toBeNull();
    expect(drawdownRoom(null, 37_025, 20)).toBeNull();
    expect(drawdownRoom(37_025, null, 20)).toBeNull();
  });

  it("writes the drawdown room line in plain words", () => {
    expect(drawdownRoomLine(37_025, 37_025, 20)).toBe(
      "The account is at its best: 20% room before the drawdown stop.",
    );
    expect(drawdownRoomLine(35_914.25, 37_025, 20)).toBe(
      "The account is 3% under its best: 17% room before the drawdown stop.",
    );
    expect(drawdownRoomLine(29_620, 37_025, 20)).toBe(
      "The account is 20% under its best: past the 20% drawdown stop.",
    );
    expect(drawdownRoomLine(37_025, 37_025, 0)).toBe("No drawdown stop is set.");
    expect(drawdownRoomLine(null, 37_025, 20)).toBeNull();
  });
});

describe("paper goal test-numbers chance", () => {
  it("projects the chance to pass at the 2020-2026 test numbers", () => {
    expect(paperGoalTestChanceLine(RENDER_SEED, TEST_NUMBERS)).toBe(
      "At the 2020-2026 test numbers (won 30%, payoff 4.74), the chance to pass is about 89%.",
    );
    const safe = goal({
      trades: 12,
      gross_profit: 1000,
      gross_loss: 100,
      avg_win: 250,
      avg_loss: 12.5,
      win_rate: 0.5,
      has_wins: true,
      has_losses: true,
    });
    expect(paperGoalTestChanceLine(safe, TEST_NUMBERS)).toBe(
      "At the 2020-2026 test numbers (won 30%, payoff 4.74), the test would pass even if every trade left loses.",
    );
    const impossible = goal({
      trades: 12,
      gross_profit: 100,
      gross_loss: 600,
      avg_win: 25,
      avg_loss: 62.5,
      win_rate: 0.25,
      has_wins: true,
      has_losses: true,
    });
    expect(paperGoalTestChanceLine(impossible, TEST_NUMBERS)).toBe(
      "At the 2020-2026 test numbers (won 30%, payoff 4.74), the chance to pass is about 47%.",
    );
  });

  it("returns null without test numbers or a path", () => {
    expect(paperGoalTestChanceLine(RENDER_SEED, null)).toBeNull();
    expect(paperGoalTestChanceLine(RENDER_SEED, { profit_factor: 0, win_rate: 0.3 })).toBeNull();
    expect(paperGoalTestChanceLine(RENDER_SEED, { profit_factor: 2, win_rate: 0 })).toBeNull();
    expect(paperGoalTestChanceLine(goal(), TEST_NUMBERS)).toBeNull();
    expect(paperGoalTestChanceLine(goal({ ...RENDER_SEED, trades: 40 }), TEST_NUMBERS)).toBeNull();
  });

  it("adds the test line to the copy summary when the test numbers are given", () => {
    const text = paperGoalSummaryText(RENDER_SEED, TEST_NUMBERS);
    expect(text.split("\n")).toContain(
      "At the 2020-2026 test numbers (won 30%, payoff 4.74), the chance to pass is about 89%.",
    );
    expect(paperGoalSummaryText(RENDER_SEED).split("\n")).not.toContain(
      "At the 2020-2026 test numbers (won 30%, payoff 4.74), the chance to pass is about 89%.",
    );
  });
});

describe("risk room and test chance on the Simple home", () => {
  it("shows the drawdown stop, the daily stop and the room left", async () => {
    store.snapshot = snapshot({
      paper_goal: RENDER_SEED,
      risk: {
        equity: 37_025,
        peak_equity: 37_025,
        open_risk: 0,
        daily_pnl: 200,
        daily_trades: 12,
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
      portfolio: {
        enabled: true,
        symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
        open_positions: 1,
        max_concurrent: 4,
        open_risk: 0,
        max_open_risk_pct: 6,
        unrealized: 0,
        members: [],
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");

    const safe = container.querySelector("[data-safe-card]") as HTMLElement;
    expect(safe.querySelector("[data-safe-line]")?.textContent).toBe(
      "It can lose at most 370 on one trade and 500 in one day.",
    );
    expect(safe.textContent).toContain("It stops if the account drops 20% from its best.");
    expect(safe.textContent).toContain("At most 4 trades open at once.");
    expect(safe.querySelector("[data-safe-drawdown]")?.textContent).toBe(
      "The account is at its best: 20% room before the drawdown stop.",
    );

    expect(container.querySelector("[data-paper-goal-test-chance]")?.textContent).toBe(
      "At the 2020-2026 test numbers (won 30%, payoff 4.76), the chance to pass is about 88%.",
    );
  });

  it("copies the summary with the test chance line", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    const { container } = view();
    await screen.findByText("recent closes");
    const copy = container.querySelector("[data-paper-goal-copy]") as HTMLButtonElement;
    fireEvent.click(copy);
    const clipboard = navigator.clipboard.writeText as ReturnType<typeof vi.fn>;
    await waitFor(() => expect(clipboard).toHaveBeenCalledTimes(1));
    const copied = String(clipboard.mock.calls[0][0]);
    expect(copied).toContain(
      "At the 2020-2026 test numbers (won 30%, payoff 4.76), the chance to pass is about 88%.",
    );
  });
});
