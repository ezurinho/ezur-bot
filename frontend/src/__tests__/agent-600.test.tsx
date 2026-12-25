import { render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, ResearchInfo, SnapshotData } from "../types";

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
import { DEFAULT_PAPER_GOAL, paperGoalPaceExpectation } from "../paperGoal";
import { researchClosest, researchHeadline } from "../research";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-25:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-25T00:00:00Z",
      close_ts: "2026-12-25T23:59:59Z",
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
        last: 49_836.1,
        bid: 49_836.0,
        ask: 49_836.1,
        change: 40.9,
        change_pct: 0.07,
        ts: new Date().toISOString(),
      },
    },
    chart: {
      primary: "BTC",
      timeframe: "4h",
      timeframes: ["4h"],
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

const EMPTY_GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 0,
  trades_to_go: 40,
  progress_pct: 0,
  status: "empty",
};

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

describe("paper goal pace expectation", () => {
  it("says how long 40 trades take when the test has no trades yet", () => {
    expect(paperGoalPaceExpectation(EMPTY_GOAL)).toBe(
      "The backtest averages about 2.5 trades a week, so 40 trades take about 4 months.",
    );
  });

  it("stays quiet once a trade is in or the goal is reached", () => {
    expect(paperGoalPaceExpectation({ ...EMPTY_GOAL, trades: 1 })).toBeNull();
    expect(paperGoalPaceExpectation({ ...EMPTY_GOAL, reached: true })).toBeNull();
  });

  it("shows the line on the Simple dashboard while the test waits", () => {
    view();
    const line = document.querySelector("[data-paper-goal-pace-expectation]");
    expect(line?.textContent).toBe(
      "The backtest averages about 2.5 trades a week, so 40 trades take about 4 months.",
    );
  });

  it("hides the line after the first trade", () => {
    store.snapshot = snapshot({ paper_goal: { ...EMPTY_GOAL, trades: 1, trades_to_go: 39, progress_pct: 2.5 } });
    view();
    expect(document.querySelector("[data-paper-goal-pace-expectation]")).toBeNull();
  });
});

function research(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.6.0",
    hypotheses: {
      rules: 0,
      strategy: 0,
      crowd: 6,
      breadth: 8,
      ethbtc: 6,
      vol: 6,
      sentiment: 6,
      onchain: 6,
      timeframe: 1,
    },
    labels: {
      rules: "coin rules",
      strategy: "strategy variants",
      crowd: "aggregate funding regime filters",
      breadth: "market breadth filters",
      ethbtc: "ETH/BTC regime filters",
      vol: "volatility percentile filters",
      sentiment: "Fear & Greed filters",
      onchain: "on-chain active address filters",
      timeframe: "one-day timeframe variants",
    },
    tested: 39,
    passed: 1,
    decision: {
      ship: true,
      reason: "skip_all_vol_pct_gt_90 passed every bar with the highest 7-year CAGR",
      name: "skip_all_vol_pct_gt_90",
      stage: "vol",
      engine_match: true,
    },
    baseline: {
      trades: 922,
      profit_factor: 2.225,
      win_rate: 0.3015,
      net: 483584.25,
      max_drawdown_pct: 14.97,
      marked_max_drawdown_pct: 15.74,
      losing_years: [],
      cagr7: 53.79,
    },
    breadth: [
      { name: "skip_shorts_breadth_gt_70", passes: false, cagr7: 54.82, why: "closed drawdown 16.64% deeper than 14.97%" },
    ],
    ethbtc: [
      { name: "skip_shorts_ethbtc_above", passes: false, cagr7: 54.5, why: "marked drawdown 16.23% deeper than 15.74%" },
    ],
    sentiment: [
      { name: "skip_all_fng_le_10", passes: false, cagr7: 54.8, why: "40-coin rerun 53.55% not above 53.79%" },
    ],
    onchain: [
      { name: "skip_shorts_onchain_above", passes: false, cagr7: 53.87, why: "fresh marked drawdown 29.06% deeper than 26.21%" },
    ],
    timeframe: [
      { name: "timeframe_1d", passes: false, cagr7: 12.65, why: "7-year CAGR 12.65% not above 53.79%" },
    ],
    vol: [
      { name: "skip_all_vol_pct_gt_90", passes: true, cagr7: 58.13, why: "7-year CAGR 58.13% with drawdowns 13.38% / 14.00%" },
    ],
    ...overrides,
  };
}

describe("research 0.6.0 card", () => {
  it("names the new families in the headline", () => {
    expect(researchHeadline(research())).toBe(
      "Tested 39 ideas: 6 aggregate funding regime filters, 8 market breadth filters, 6 ETH/BTC regime filters, 6 volatility percentile filters, 6 Fear & Greed filters, 6 on-chain active address filters and 1 one-day timeframe variants. 1 passed every bar; skip_all_vol_pct_gt_90 ships.",
    );
  });

  it("lists the closest ideas from the new families", () => {
    const rows = researchClosest(research(), 5);
    expect(rows.map((row) => row.name)).toEqual([
      "skip_shorts_breadth_gt_70",
      "skip_all_fng_le_10",
      "skip_shorts_ethbtc_above",
      "skip_shorts_onchain_above",
      "timeframe_1d",
    ]);
  });
});
