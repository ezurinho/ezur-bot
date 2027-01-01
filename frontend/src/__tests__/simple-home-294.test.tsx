import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ExcursionSummary } from "../api";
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
import { exitQuality, exitQualityLine } from "../excursions";
import { DEFAULT_PAPER_GOAL } from "../paperGoal";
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

function summary(overrides: Partial<ExcursionSummary> = {}): ExcursionSummary {
  return {
    trades: 12,
    covered: 12,
    uncovered: 0,
    misaligned: 0,
    no_risk: 0,
    invalid: 0,
    measured: 12,
    unmeasured: 0,
    available: true,
    reason: null,
    source: "engine",
    timeframe: "1m",
    symbol: "BTC",
    ready: true,
    avg_mfe_r: 1.2,
    avg_mae_r: 0.6,
    avg_realized_r: 0.3,
    winners: {
      count: 4,
      avg_mfe_r: 1.9,
      avg_mae_r: 0.4,
      avg_realized_r: 1.2,
      avg_giveback_r: 0.7,
      avg_capture_pct: 62.4,
      pct_went_negative: 25,
    },
    losers: { count: 8, avg_mfe_r: 0.5, avg_mae_r: 0.8, avg_realized_r: -0.5 },
    stopped: { count: 8, avg_mfe_r: 0.5, avg_mae_r: 0.8, pct_mfe_above_half_r: 25 },
    left_on_table_r: 2.44,
    rows: [],
    rows_total: 12,
    rows_truncated: false,
    note: "MFE and MAE use the high and low of each candle while the trade was open.",
    ...overrides,
  };
}

function trade(id: number, pnl: number, side = "long") {
  const closed = new Date(Date.now() - 3_600_000 + id * 60_000).toISOString();
  const opened = new Date(Date.now() - 7_200_000 + id * 60_000).toISOString();
  return {
    id,
    symbol: "BTC",
    side,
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
    exit_reason: "stop",
    mode: "paper",
  };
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

const FROZEN_NOW = new Date("2026-12-23T12:00:00Z");

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(FROZEN_NOW);
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.excursions.mockResolvedValue(undefined);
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

afterEach(() => {
  vi.useRealTimers();
});

describe("exit quality helpers", () => {
  it("reads the share kept and the R left on the table", () => {
    expect(exitQuality(summary())).toEqual({
      capturePct: 62,
      leftOnTableR: 2.44,
      covered: 12,
      small: false,
    });
    expect(exitQualityLine(summary())).toBe(
      "Winners kept 62% of their best move. Left on the table: 2.4R.",
    );
  });

  it("says when the sample is small", () => {
    expect(exitQualityLine(summary({ covered: 4 }))).toBe(
      "Winners kept 62% of their best move. Left on the table: 2.4R. Only 4 trades measured so far: a guide, not a verdict.",
    );
    expect(exitQualityLine(summary({ covered: 1 }))).toBe(
      "Winners kept 62% of their best move. Left on the table: 2.4R. Only 1 trade measured so far: a guide, not a verdict.",
    );
  });

  it("returns null without candles or winners", () => {
    expect(exitQuality(null)).toBeNull();
    expect(exitQualityLine(null)).toBeNull();
    expect(exitQuality(summary({ available: false }))).toBeNull();
    expect(exitQuality(summary({ covered: 0 }))).toBeNull();
    expect(
      exitQuality(summary({ winners: { ...summary().winners, avg_capture_pct: null } })),
    ).toBeNull();
  });
});

describe("exit quality and journal on the Simple home", () => {
  it("shows the exit quality line and the journal tags on recent closes", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(3, 60), trade(2, -30, "short"), trade(1, 90)]);
    api.journal.mockResolvedValue({
      entries: {
        "3": {
          trade_id: 3,
          note: "clean entry after the pullback",
          tags: ["breakout", "plan"],
          updated_ts: new Date().toISOString(),
        },
      },
    });
    api.excursions.mockResolvedValue(summary());
    const { container } = view();
    await screen.findByText("recent closes");

    expect(container.querySelector("[data-what-works-exit-quality]")?.textContent).toBe(
      "Winners kept 62% of their best move. Left on the table: 2.4R.",
    );
    const journal = container.querySelector('[data-recent-journal="3"]');
    expect(journal).not.toBeNull();
    expect(journal?.querySelector('[data-recent-tag="breakout"]')?.textContent).toBe("breakout");
    expect(journal?.querySelector('[data-recent-tag="plan"]')?.textContent).toBe("plan");
    expect(journal?.textContent).toContain("clean entry after the pullback");
    expect(container.querySelector('[data-recent-journal="2"]')).toBeNull();

    const row = container.querySelector('[data-glossary-row="left-on-table"]');
    expect(row).not.toBeNull();
    expect(row?.querySelector("dt")?.textContent).toBe("Left on the table");
    expect(row?.querySelector("dd")?.textContent).toContain("best move a winning trade reached");
  });

  it("hides the exit quality line when the server has no excursions", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(1, 60)]);
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-what-works-exit-quality]")).toBeNull();
  });
});
