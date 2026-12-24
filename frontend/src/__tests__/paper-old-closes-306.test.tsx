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
import {
  DEFAULT_PAPER_GOAL,
  paperGoalOldCloses,
  paperGoalOldClosesNote,
} from "../paperGoal";
import { SimpleDashboard } from "../pages/SimpleDashboard";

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

function trade(id: number, pnl: number, closed: string) {
  const opened = new Date(Date.parse(closed) - 3_600_000).toISOString();
  return {
    id,
    symbol: "BTC",
    side: "long",
    units: 1,
    entry_price: 59_000,
    exit_price: 59_000 + pnl / 100,
    stop_price: 58_900,
    target_price: null,
    opened_ts: opened,
    closed_ts: closed,
    pnl_gross: pnl + 1.5,
    fees: 1.5,
    funding: 0,
    pnl_net: pnl,
    r_multiple: pnl / 60,
    exit_reason: pnl > 0 ? "target" : "stop",
    mode: "paper",
  };
}

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
}

const EMPTY_GOAL = goal({
  trades: 0,
  wins: 0,
  losses: 0,
  gross_profit: 0,
  gross_loss: 0,
  profit_factor: null,
  win_rate: 0,
  avg_win: 0,
  avg_loss: 0,
  has_wins: false,
  has_losses: false,
  net: 0,
  avg_r: 0,
  on_track: false,
  status: "empty",
  trades_to_go: 40,
  progress_pct: 0,
});

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot({ paper_goal: EMPTY_GOAL });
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

describe("paper test old closes", () => {
  it("counts only closes before the paper test start", () => {
    const trades = [
      trade(1, -10, "2026-12-22T11:45:00+00:00"),
      trade(2, 5, "2026-12-22T23:59:59+00:00"),
      trade(3, 20, "2026-12-23T00:00:00+00:00"),
      trade(4, 30, "2026-12-24T08:00:00+00:00"),
      { id: 5, closed_ts: null },
      { id: 6, closed_ts: "not a date" },
    ];
    expect(paperGoalOldCloses(trades, EMPTY_GOAL)).toBe(2);
  });

  it("returns zero when the goal has no valid start", () => {
    const trades = [trade(1, -10, "2026-12-22T11:45:00+00:00")];
    expect(paperGoalOldCloses(trades, goal({ start: "" }))).toBe(0);
    expect(paperGoalOldClosesNote(trades, goal({ start: "" }))).toBeNull();
  });

  it("writes the note in plain words for one or many old closes", () => {
    const one = [trade(1, -10, "2026-12-22T11:45:00+00:00")];
    expect(paperGoalOldClosesNote(one, EMPTY_GOAL)).toBe(
      "1 close is from before the paper test started (2026-12-23). The test counts only closes after that date.",
    );
    const many = [
      trade(1, -10, "2026-12-22T11:45:00+00:00"),
      trade(2, 5, "2026-12-21T10:00:00+00:00"),
    ];
    expect(paperGoalOldClosesNote(many, EMPTY_GOAL)).toBe(
      "2 closes are from before the paper test started (2026-12-23). The test counts only closes after that date.",
    );
  });

  it("returns null when every close is inside the test window", () => {
    const trades = [trade(1, 20, "2026-12-23T00:00:00+00:00")];
    expect(paperGoalOldClosesNote(trades, EMPTY_GOAL)).toBeNull();
  });

  it("shows the note under recent closes when the list holds old closes", async () => {
    api.trades.mockResolvedValue([
      trade(1, -12, "2026-12-22T11:45:00+00:00"),
      trade(2, -8, "2026-12-21T10:00:00+00:00"),
      trade(3, 25, "2026-12-24T08:00:00+00:00"),
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const note = await screen.findByText(
      "2 closes are from before the paper test started (2026-12-23). The test counts only closes after that date.",
    );
    expect(note.getAttribute("data-old-closes-note")).not.toBeNull();
    expect(container.textContent).toContain("No trades closed since 2026-12-23 yet.");
  });

  it("hides the note when every close is inside the test window", async () => {
    api.trades.mockResolvedValue([trade(1, 25, "2026-12-24T08:00:00+00:00")]);
    const { container } = view();
    await screen.findByText("recent closes");
    await screen.findAllByText("+25");
    expect(container.querySelector("[data-old-closes-note]")).toBeNull();
  });
});
