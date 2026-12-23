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
import { DEFAULT_PAPER_GOAL, paperGoalEdgeTLine } from "../paperGoal";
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

describe("is the edge real yet", () => {
  it("names the t-statistic and how many trades are needed to reach the line", () => {
    const small = goal({ trades: 12, avg_r: 0.28, t_stat: 0.97, t_trades_needed: 52 });
    expect(paperGoalEdgeTLine(small)).toBe(
      "The average trade is +0.28R. With 12 trades the t-statistic is 0.97: not enough to say the edge is real yet (2.0 is the usual line). At this spread, about 52 trades are needed to reach it.",
    );
    const above = goal({ trades: 40, avg_r: 0.28, t_stat: 2.31, t_trades_needed: null });
    expect(paperGoalEdgeTLine(above)).toBe(
      "The average trade is +0.28R. With 40 trades the t-statistic is 2.31: above the usual 2.0 line, so the edge is likely real.",
    );
    const losing = goal({ trades: 12, avg_r: -0.1, t_stat: -0.4, t_trades_needed: null });
    expect(paperGoalEdgeTLine(losing)).toBe(
      "The average trade is -0.10R. With 12 trades the t-statistic is -0.40: the test is not in profit yet.",
    );
    const flat = goal({ trades: 12, avg_r: 0, t_stat: 0, t_trades_needed: null });
    expect(paperGoalEdgeTLine(flat)).toBe(
      "The average trade is 0.00R. With 12 trades the t-statistic is 0.00: the test is not in profit yet.",
    );
    const many = goal({ trades: 12, avg_r: 0.05, t_stat: 0.2, t_trades_needed: 5000 });
    expect(paperGoalEdgeTLine(many)).toBe(
      "The average trade is +0.05R. With 12 trades the t-statistic is 0.20: not enough to say the edge is real yet (2.0 is the usual line). At this spread it would take many more trades to reach it.",
    );
    const noNeed = goal({ trades: 12, avg_r: 0.2, t_stat: 0.5, t_trades_needed: null });
    expect(paperGoalEdgeTLine(noNeed)).toBe(
      "The average trade is +0.20R. With 12 trades the t-statistic is 0.50: not enough to say the edge is real yet (2.0 is the usual line).",
    );
  });

  it("stays hidden without two trades or without a t-statistic", () => {
    expect(paperGoalEdgeTLine(goal())).toBeNull();
    expect(paperGoalEdgeTLine(goal({ trades: 1, avg_r: 0.5, t_stat: 2.5 }))).toBeNull();
    expect(paperGoalEdgeTLine(goal({ trades: 12, avg_r: 0.28, t_stat: null }))).toBeNull();
  });
});

describe("Simple home 0.2.90: is the edge real yet", () => {
  it("shows the t-statistic line in the paper test card and the glossary row", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 12,
        wins: 4,
        losses: 8,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        avg_r: 0.28,
        net: 200,
        trades_to_go: 28,
        progress_pct: 30,
        r_std: 1.0,
        t_stat: 0.97,
        t_trades_needed: 52,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-tstat]")?.textContent).toBe(
      "The average trade is +0.28R. With 12 trades the t-statistic is 0.97: not enough to say the edge is real yet (2.0 is the usual line). At this spread, about 52 trades are needed to reach it.",
    );
    const row = container.querySelector('[data-glossary-row="t-statistic"]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.textContent).toContain("t-statistic");
    expect(row.textContent).toContain("2 or more");
  });
});
