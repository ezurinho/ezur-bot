import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, Phase, ResearchInfo, SnapshotData } from "../types";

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
import { channelWatch, nextFillWeekday } from "../channelWatch";
import { DEFAULT_PAPER_GOAL, paperGoalHint } from "../paperGoal";
import { researchClosest, researchCompare, researchHeadline, researchVerdict } from "../research";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function phase(key: string, detail: string | null): Phase {
  return { key, label: key, status: "pending", ts: "2026-12-26T20:00:00Z", detail };
}

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-26:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-26T00:00:00Z",
      close_ts: "2026-12-26T23:59:59Z",
      phase: "open",
    },
    data: {
      provider: "okx",
      quality: "ok",
      last_bar_ts: "2026-12-26T20:00:00Z",
      staleness_ms: 0,
      bars_available: 241,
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
        last: 49_208.8,
        bid: 49_208.7,
        ask: 49_208.8,
        change: 120.5,
        change_pct: 0.25,
        ts: "2026-12-26T20:30:00Z",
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
      name: "Channel breakout with trend filter",
      version: "0.1.0",
      timeframe: "4h",
      state: "scanning",
      state_label: "Waiting for breakout",
      phases: [
        phase("warmup", "202/202 candles"),
        phase("channel", "44464.20 – 49974.90"),
        phase("trigger", "no breakout"),
        phase("confirm", "passed"),
      ],
      metrics: {},
      signal: null,
      rejection: null,
      rejections: {},
      excluded_entry_weekdays: [6],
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

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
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

afterEach(() => {
  vi.useRealTimers();
});

describe("next fill weekday", () => {
  it("adds the timeframe to the last bar and reads the UTC weekday", () => {
    // Friday 2026-12-25 00:00 UTC + 4h is still Friday.
    expect(nextFillWeekday("2026-12-25T00:00:00Z", "4h")).toBe(4);
    // Saturday 2026-12-26 20:00 UTC + 4h is Sunday 00:00 UTC.
    expect(nextFillWeekday("2026-12-26T20:00:00Z", "4h")).toBe(6);
    // Saturday 2026-12-26 00:00 UTC + 1 day is Sunday.
    expect(nextFillWeekday("2026-12-26T00:00:00Z", "1d")).toBe(6);
    // Monday 2026-12-28 00:00 UTC + 15m is still Monday.
    expect(nextFillWeekday("2026-12-28T00:00:00Z", "15m")).toBe(0);
    expect(nextFillWeekday("2026-12-26T20:00:00Z", null)).toBeNull();
    expect(nextFillWeekday("2026-12-26T20:00:00Z", "bogus")).toBeNull();
    expect(nextFillWeekday(null, "4h")).toBeNull();
    expect(nextFillWeekday("not a date", "4h")).toBeNull();
  });
});

describe("channel watch Sunday note", () => {
  const phases = [phase("channel", "44464.20 – 49974.90")];

  it("adds the note when the next fill falls on an excluded weekday", () => {
    const line = channelWatch(phases, 49_208.8, "4h", "2026-12-26T20:00:00Z", [6])!.line;
    expect(line).toBe(
      "Next 4 hour candle: a close above 49,974.90 opens a long; a close below 44,464.20 opens a short. Price 49,208.80 is 1.6% below the top edge and 9.6% above the bottom edge. No new entries on Sunday.",
    );
  });

  it("stays quiet on other days and without the rule", () => {
    const friday = channelWatch(phases, 49_208.8, "4h", "2026-12-25T00:00:00Z", [6])!.line;
    expect(friday).not.toContain("No new entries");
    const otherDay = channelWatch(phases, 49_208.8, "4h", "2026-12-26T20:00:00Z", [5])!.line;
    expect(otherDay).not.toContain("No new entries");
    const noRule = channelWatch(phases, 49_208.8, "4h", "2026-12-26T20:00:00Z", [])!.line;
    expect(noRule).not.toContain("No new entries");
    const noTs = channelWatch(phases, 49_208.8, "4h", null, [6])!.line;
    expect(noTs).not.toContain("No new entries");
  });

  it("shows the Sunday note on the Simple home while it waits for a breakout", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.setSystemTime(new Date("2026-12-26T20:30:00Z"));
    store.snapshot = snapshot();
    const { container } = view();
    const line = await screen.findByText(/No new entries on Sunday\./);
    expect(line.getAttribute("data-channel-watch")).not.toBeNull();
    expect(container.textContent).toContain("Next 4 hour candle: a close above 49,974.90 opens a long");
  });
});

describe("paper test hint with the days running", () => {
  it("says how many days ago the test started", () => {
    const goal: PaperGoalInfo = { ...DEFAULT_PAPER_GOAL, start: "2026-12-23T00:00:00Z" };
    const twoDays = Date.parse("2026-12-25T01:00:00Z");
    expect(paperGoalHint(goal, twoDays)).toBe(
      "Started 2026-12-23 (2 days ago) · 40 trades to go · Paper money only. No real order is placed.",
    );
    expect(paperGoalHint(goal, Date.parse("2026-12-24T12:00:00Z"))).toBe(
      "Started 2026-12-23 (1 day ago) · 40 trades to go · Paper money only. No real order is placed.",
    );
    expect(paperGoalHint(goal, Date.parse("2026-12-23T12:00:00Z"))).toBe(
      "Started 2026-12-23 (today) · 40 trades to go · Paper money only. No real order is placed.",
    );
    expect(paperGoalHint(goal)).toBe(
      "Started 2026-12-23 · 40 trades to go · Paper money only. No real order is placed.",
    );
  });

  it("shows the days running on the Simple home", async () => {
    const start = new Date(Date.now() - 2 * 86_400_000 - 3_600_000).toISOString();
    store.snapshot = snapshot({ paper_goal: { ...DEFAULT_PAPER_GOAL, start } });
    view();
    const hint = await screen.findByText(/\(2 days ago\) · 40 trades to go · Paper money only\./);
    expect(hint.getAttribute("data-paper-goal-hint")).not.toBeNull();
  });
});

function info(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.3.8",
    hypotheses: { rules: 0, strategy: 7, day: 6, combo: 14 },
    labels: {
      rules: "coin rules",
      strategy: "near-miss refinements",
      day: "day-of-week entry filters",
      combo: "combinations",
    },
    tested: 27,
    passed: 1,
    decision: {
      ship: true,
      reason: "skip_sun_fill passed every bar with the highest 7-year CAGR",
      name: "skip_sun_fill",
      stage: "day",
      engine_match: true,
    },
    baseline: {
      trades: 998,
      profit_factor: 2.062,
      win_rate: 0.3006,
      net: 470941.61,
      max_drawdown_pct: 16.91,
      marked_max_drawdown_pct: 17.24,
      losing_years: [],
      cagr7: 53.23,
    },
    chosen: {
      name: "skip_sun_fill",
      stage: "day",
      trades: 922,
      profit_factor: 2.225,
      win_rate: 0.3015,
      net: 483584.25,
      max_drawdown_pct: 14.97,
      marked_max_drawdown_pct: 15.74,
      losing_years: [],
      cagr7: 53.79,
    },
    rules: [],
    strategy: [
      { name: "stop_25_trail_45_adx_22", passes: false, cagr7: 78.29, why: "closed drawdown 20.48% deeper than 16.91%" },
    ],
    day: [
      { name: "skip_sun_fill", passes: true, cagr7: 53.79, why: "7-year CAGR 53.79% with drawdowns 14.97% / 15.74%" },
      { name: "skip_weekend_short_fill", passes: false, cagr7: 50.09, why: "7-year CAGR 50.09% not above 53.23%" },
    ],
    combo: [
      { name: "regime_risk_125_075", passes: true, cagr7: 58.21, why: "7-year CAGR 58.21% with drawdowns 16.80% / 17.24%" },
      { name: "stop_25_trail_45_skip_weekend", passes: false, cagr7: 69.55, why: "2024-2026 fresh marked drawdown 36.47% deeper than 27.21%" },
    ],
    ...overrides,
  };
}

describe("research 0.3.8 helpers", () => {
  it("writes the headline with the day family and the shipped rule", () => {
    expect(researchHeadline(info())).toBe(
      "Tested 27 ideas: 7 near-miss refinements, 6 day-of-week entry filters and 14 combinations. 1 passed every bar; skip_sun_fill ships.",
    );
    expect(researchVerdict(info())).toEqual({ tone: "ok", label: "new rules ship" });
  });

  it("compares the baseline and the chosen rule", () => {
    const line = researchCompare(info());
    expect(line).toContain("Baseline: 998 trades");
    expect(line).toContain("7-year CAGR 53.23%");
    expect(line).toContain("Chosen skip_sun_fill: 922 trades");
    expect(line).toContain("7-year CAGR 53.79%");
    expect(line).toContain("max drawdown 14.97% closed / 15.74% marked");
  });

  it("lists the closest ideas across day, strategy and combo variants", () => {
    const rows = researchClosest(info());
    expect(rows.map((row) => row.name)).toEqual([
      "stop_25_trail_45_adx_22",
      "stop_25_trail_45_skip_weekend",
      "skip_weekend_short_fill",
    ]);
    expect(rows[2].text).toBe("CAGR 50.09% — 7-year CAGR 50.09% not above 53.23%");
  });
});
