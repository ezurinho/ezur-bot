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
import { underwaterGeometry, underwaterLine } from "../brain";
import { DEFAULT_PAPER_GOAL, paperGoalRecoveryLine, paperGoalStreaksLine } from "../paperGoal";
import {
  yearConcentration,
  yearConcentrationLine,
  yearMonths,
  yearMonthsLine,
} from "../yearRide";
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

describe("paper test streaks and recovery factor", () => {
  it("names the longest losing and winning streaks with their money", () => {
    expect(
      paperGoalStreaksLine(
        goal({
          trades: 12,
          longest_loss_streak: 3,
          longest_loss_streak_pnl: -90,
          longest_win_streak: 2,
          longest_win_streak_pnl: 230,
        }),
      ),
    ).toBe(
      "Longest losing streak: 3 trades in a row (-90.00). Longest winning streak: 2 trades in a row (+230.00).",
    );
    expect(
      paperGoalStreaksLine(
        goal({ trades: 1, longest_loss_streak: 1, longest_loss_streak_pnl: -30 }),
      ),
    ).toBe("Longest losing streak: 1 trade in a row (-30.00). No winning streak yet.");
    expect(
      paperGoalStreaksLine(
        goal({ trades: 2, longest_win_streak: 2, longest_win_streak_pnl: 30 }),
      ),
    ).toBe("No losing streak yet. Longest winning streak: 2 trades in a row (+30.00).");
    expect(paperGoalStreaksLine(goal())).toBeNull();
  });

  it("writes the recovery factor in plain words", () => {
    expect(
      paperGoalRecoveryLine(goal({ trades: 12, net: 200, max_drawdown: 80, recovery_factor: 2.5 })),
    ).toBe("Recovery factor 2.50: net money divided by the deepest fall.");
    expect(
      paperGoalRecoveryLine(goal({ trades: 12, net: 200, max_drawdown: 80, recovery_factor: null })),
    ).toBe("Recovery factor 2.50: net money divided by the deepest fall.");
    expect(
      paperGoalRecoveryLine(goal({ trades: 2, net: 30, max_drawdown: 0, recovery_factor: null })),
    ).toBe("Recovery factor: no fall yet, so there is nothing to divide by.");
    expect(paperGoalRecoveryLine(goal())).toBeNull();
  });
});

describe("year concentration and months", () => {
  it("says how much of the year's net came from the best trades", () => {
    const trades = [
      { pnl_net: 100, closed_ts: `${YEAR}-01-10T12:00:00Z` },
      { pnl_net: -30, closed_ts: `${YEAR}-02-10T12:00:00Z` },
      { pnl_net: 50, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      { pnl_net: 20, closed_ts: `${YEAR}-04-10T12:00:00Z` },
      { pnl_net: 10, closed_ts: `${YEAR}-05-10T12:00:00Z` },
      { pnl_net: 999, closed_ts: `${YEAR - 1}-05-10T12:00:00Z` },
      { pnl_net: null, closed_ts: `${YEAR}-06-10T12:00:00Z` },
    ];
    const out = yearConcentration(trades, Date.parse(`${YEAR}-12-27T12:00:00Z`));
    expect(out.trades).toBe(5);
    expect(out.net).toBe(150);
    expect(out.bestTrade).toBe(100);
    expect(out.bestSharePct).toBeCloseTo(66.67, 1);
    expect(out.top3SharePct).toBeCloseTo(113.33, 1);
    expect(yearConcentrationLine(out)).toBe(
      "The best trade made 67% of the year's net. The best 3 trades made 113%.",
    );
  });

  it("handles a short year and a year that is not in profit", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const two = yearConcentration(
      [
        { pnl_net: 100, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: 50, closed_ts: `${YEAR}-02-10T12:00:00Z` },
      ],
      now,
    );
    expect(yearConcentrationLine(two)).toBe("The best trade made 67% of the year's net.");
    const down = yearConcentration(
      [
        { pnl_net: -10, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: -5, closed_ts: `${YEAR}-02-10T12:00:00Z` },
      ],
      now,
    );
    expect(down.bestSharePct).toBeNull();
    expect(yearConcentrationLine(down)).toBe(
      "The best trade made -5.00. The year is not in profit yet, so there is no share to show.",
    );
    expect(yearConcentrationLine(yearConcentration([], now))).toBeNull();
  });

  it("names the best and worst month of the year", () => {
    const now = Date.parse(`${YEAR}-12-27T12:00:00Z`);
    const trades = [
      { pnl_net: 100, closed_ts: `${YEAR}-01-10T12:00:00Z` },
      { pnl_net: -20, closed_ts: `${YEAR}-01-20T12:00:00Z` },
      { pnl_net: 50, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      { pnl_net: -10, closed_ts: `${YEAR}-03-20T12:00:00Z` },
      { pnl_net: -30, closed_ts: `${YEAR}-07-10T12:00:00Z` },
      { pnl_net: 999, closed_ts: `${YEAR - 1}-07-10T12:00:00Z` },
    ];
    const out = yearMonths(trades, now);
    expect(out.rows.map((row) => [row.key, row.word, row.trades, row.net])).toEqual([
      [`${YEAR}-01`, "January", 2, 80],
      [`${YEAR}-03`, "March", 2, 40],
      [`${YEAR}-07`, "July", 1, -30],
    ]);
    expect(out.best?.word).toBe("January");
    expect(out.worst?.word).toBe("July");
    expect(out.green).toBe(2);
    expect(out.red).toBe(1);
    expect(yearMonthsLine(out)).toBe(
      "Best month: January +80.00. Worst month: July -30.00. 2 green months, 1 red month.",
    );
    const one = yearMonths([{ pnl_net: 200, closed_ts: `${YEAR}-12-02T12:00:00Z` }], now);
    expect(yearMonthsLine(one)).toBe("Only one month so far: December +200.00.");
    const allGreen = yearMonths(
      [
        { pnl_net: 80, closed_ts: `${YEAR}-01-10T12:00:00Z` },
        { pnl_net: 40, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      ],
      now,
    );
    expect(yearMonthsLine(allGreen)).toBe(
      "Best month: January +80.00. Worst month: March +40.00. 2 green months, no red month.",
    );
    expect(yearMonthsLine(yearMonths([], now))).toBeNull();
  });
});

describe("underwater drawdown strip", () => {
  it("maps how far the curve sat under its best day", () => {
    const geo = underwaterGeometry(
      [
        { ts: "a", value: 0 },
        { ts: "b", value: 100 },
        { ts: "c", value: 60 },
        { ts: "d", value: 120 },
        { ts: "e", value: 90 },
      ],
      640,
      56,
      6,
    );
    expect(geo).not.toBeNull();
    expect(geo?.maxDrop).toBe(40);
    expect(geo?.lastDrop).toBe(30);
    expect(geo?.zeroY).toBe(6);
    expect(geo?.d.startsWith("M0.0 6.0")).toBe(true);
    expect(geo?.area.endsWith("L640.0 6.0 L0 6.0 Z")).toBe(true);
    expect(underwaterLine(geo)).toBe(
      "Deepest fall from the best day: 40.00. Right now 30.00 under the best day.",
    );
  });

  it("says when the curve is at its best day or never fell", () => {
    const atHigh = underwaterGeometry([
      { ts: "a", value: 0 },
      { ts: "b", value: 100 },
      { ts: "c", value: 60 },
      { ts: "d", value: 120 },
    ]);
    expect(atHigh?.lastDrop).toBe(0);
    expect(underwaterLine(atHigh)).toBe(
      "Deepest fall from the best day: 40.00. Right now it is at its best day.",
    );
    const never = underwaterGeometry([
      { ts: "a", value: 0 },
      { ts: "b", value: 10 },
      { ts: "c", value: 20 },
    ]);
    expect(never).toBeNull();
    expect(underwaterLine(never)).toBe("The curve never went under its best day.");
    expect(underwaterGeometry([{ ts: "a", value: 0 }])).toBeNull();
  });
});

describe("Simple home 0.2.86: the bumpy ride", () => {
  it("shows the streaks and the recovery factor in the paper test card", async () => {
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
        max_drawdown: 80,
        max_drawdown_days: 0.375,
        drawdown_days: 0.375,
        longest_loss_streak: 3,
        longest_loss_streak_pnl: -90,
        longest_win_streak: 2,
        longest_win_streak_pnl: 230,
        recovery_factor: 2.5,
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-streaks]")?.textContent).toBe(
      "Longest losing streak: 3 trades in a row (-90.00). Longest winning streak: 2 trades in a row (+230.00).",
    );
    expect(card.querySelector("[data-paper-goal-recovery]")?.textContent).toBe(
      "Recovery factor 2.50: net money divided by the deepest fall.",
    );
  });

  it("shows the concentration and the months in the what worked card", async () => {
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 100, opened_ts: `${YEAR}-01-10T08:00:00Z`, closed_ts: `${YEAR}-01-10T12:00:00Z` },
      { id: 2, symbol: "BTC", side: "short", exit_reason: "stop", pnl_net: -30, opened_ts: `${YEAR}-02-10T08:00:00Z`, closed_ts: `${YEAR}-02-10T12:00:00Z` },
      { id: 3, symbol: "ETH", side: "long", exit_reason: "target", pnl_net: 50, opened_ts: `${YEAR}-03-10T08:00:00Z`, closed_ts: `${YEAR}-03-10T12:00:00Z` },
      { id: 4, symbol: "ETH", side: "long", exit_reason: "target", pnl_net: 20, opened_ts: `${YEAR}-04-10T08:00:00Z`, closed_ts: `${YEAR}-04-10T12:00:00Z` },
      { id: 5, symbol: "FIL", side: "long", exit_reason: "target", pnl_net: 10, opened_ts: `${YEAR}-05-10T08:00:00Z`, closed_ts: `${YEAR}-05-10T12:00:00Z` },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card.querySelector("[data-what-works-concentration]")?.textContent).toBe(
      "The best trade made 67% of the year's net. The best 3 trades made 113%.",
    );
    expect(card.querySelector("[data-what-works-months]")?.textContent).toBe(
      "Best month: January +100.00. Worst month: February -30.00. 4 green months, 1 red month.",
    );
  });

  it("shows the underwater strip under the account curve", async () => {
    api.brain.mockResolvedValue({
      forward_equity: {
        points: [
          { ts: `${YEAR}-12-01T00:00:00Z`, value: 0 },
          { ts: `${YEAR}-12-02T00:00:00Z`, value: 100 },
          { ts: `${YEAR}-12-03T00:00:00Z`, value: 60 },
          { ts: `${YEAR}-12-04T00:00:00Z`, value: 120 },
        ],
        trades: 4,
        change: 120,
        best: 120,
        worst: 0,
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-equity-card]") as HTMLElement;
    expect(card).not.toBeNull();
    const strip = card.querySelector("[data-underwater]") as HTMLElement;
    expect(strip).not.toBeNull();
    expect(strip.getAttribute("data-underwater-max")).toBe("40.00");
    expect(card.querySelector("[data-underwater-line]")?.textContent).toBe(
      "Deepest fall from the best day: 40.00. Right now it is at its best day.",
    );
  });

  it("explains recovery factor and losing streak in plain words", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    const recovery = card.querySelector('[data-glossary-row="recovery-factor"]') as HTMLElement;
    expect(recovery).not.toBeNull();
    expect(recovery.textContent).toContain("Recovery factor");
    expect(recovery.textContent).toContain("deepest fall");
    const streak = card.querySelector('[data-glossary-row="losing-streak"]') as HTMLElement;
    expect(streak).not.toBeNull();
    expect(streak.textContent).toContain("Losing streak");
    expect(streak.textContent).toContain("one after another");
  });
});
