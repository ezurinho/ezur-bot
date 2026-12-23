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
  paperGoalDrawdownLine,
  paperVsTest,
} from "../paperGoal";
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

describe("paper test against the old test", () => {
  it("compares profit factor and win rate inside the 20% band", () => {
    const paper = goal({
      trades: 12,
      wins: 4,
      losses: 8,
      has_wins: true,
      has_losses: true,
      profit_factor: 1.8,
      win_rate: 0.3333,
    });
    const vs = paperVsTest(DEFAULT_GOAL, paper);
    expect(vs.ready).toBe(true);
    expect(vs.bandPct).toBe(20);
    expect(vs.tone).toBe("good");
    expect(vs.pf).toMatchObject({ live: 1.8, test: 2.14, inside: true });
    expect(vs.pf?.diffPct).toBeCloseTo(-15.887, 2);
    expect(vs.pfLine).toBe("Profit factor 1.80 vs 2.14 in the test: 16% below, inside the 20% band.");
    expect(vs.winRate).toMatchObject({ live: 33, test: 28, inside: true });
    expect(vs.winRateLine).toBe("Win rate 33% vs 28% in the test: 18% above, inside the 20% band.");
    expect(vs.note).toBe("Only 12 trades so far: the band is a guide, not a verdict.");
  });

  it("calls a paper test far below the test bad and another miss a watch", () => {
    const bad = paperVsTest(
      DEFAULT_GOAL,
      goal({
        trades: 40,
        has_wins: true,
        has_losses: true,
        profit_factor: 0.9,
        win_rate: 0.25,
      }),
    );
    expect(bad.tone).toBe("bad");
    expect(bad.pf?.inside).toBe(false);
    expect(bad.pfLine).toBe("Profit factor 0.90 vs 2.14 in the test: 58% below, outside the 20% band.");
    expect(bad.winRate?.inside).toBe(true);
    expect(bad.winRateLine).toBe("Win rate 25% vs 28% in the test: 11% below, inside the 20% band.");
    expect(bad.note).toBeNull();

    const high = paperVsTest(
      DEFAULT_GOAL,
      goal({
        trades: 35,
        has_wins: true,
        has_losses: true,
        profit_factor: 2.8,
        win_rate: 0.2796,
      }),
    );
    expect(high.tone).toBe("watch");
    expect(high.pfLine).toBe("Profit factor 2.80 vs 2.14 in the test: 31% above, outside the 20% band.");
    expect(high.winRateLine).toBe("Win rate 28% vs 28% in the test: the same, inside the 20% band.");
  });

  it("is not ready before a win and a loss", () => {
    const noLoss = paperVsTest(DEFAULT_GOAL, goal({ trades: 2, wins: 2, win_rate: 1, has_wins: true }));
    expect(noLoss.ready).toBe(false);
    expect(noLoss.tone).toBe("none");
    expect(noLoss.pfLine).toBe("");
    expect(noLoss.winRateLine).toBe("");
    expect(noLoss.note).toBeNull();
    const empty = paperVsTest(DEFAULT_GOAL, goal());
    expect(empty.ready).toBe(false);
  });

  it("drops the small sample note at 30 trades", () => {
    const paper = goal({
      trades: 29,
      has_wins: true,
      has_losses: true,
      profit_factor: 1.8,
      win_rate: 0.3333,
    });
    expect(paperVsTest(DEFAULT_GOAL, paper).note).toBe(
      "Only 29 trades so far: the band is a guide, not a verdict.",
    );
    const enough = goal({ ...paper, trades: 30 });
    const vs = paperVsTest(DEFAULT_GOAL, enough);
    expect(vs.note).toBeNull();
    expect(vs.tone).toBe("good");
  });
});

describe("paper goal drawdown wait line", () => {
  it("writes the deepest fall and how long the money stayed under its best day", () => {
    expect(paperGoalDrawdownLine(goal())).toBeNull();
    expect(paperGoalDrawdownLine(goal({ trades: 3, max_drawdown: 0 }))).toBe(
      "No drawdown yet: the money is at its best day.",
    );
    expect(
      paperGoalDrawdownLine(
        goal({ trades: 12, max_drawdown: 80, max_drawdown_days: 0.375, drawdown_days: 0.375 }),
      ),
    ).toBe("Deepest fall 80.00. Money stayed under its best day for 9h at the longest.");
    expect(
      paperGoalDrawdownLine(
        goal({ trades: 12, max_drawdown: 40, max_drawdown_days: 3, drawdown_days: 0.125 }),
      ),
    ).toBe(
      "Deepest fall 40.00. Money stayed under its best day for 3.0 days at the longest. Right now it is 3h under its best day.",
    );
  });

  it("keeps the depth when an older server sends no duration", () => {
    const old = goal({ trades: 5, max_drawdown: 20 });
    old.max_drawdown_days = undefined as unknown as number;
    old.drawdown_days = undefined as unknown as number;
    expect(paperGoalDrawdownLine(old)).toBe("Deepest fall 20.00.");
  });
});

describe("Simple home 0.2.83: against the old test and drawdown wait", () => {
  it("shows the old test box and the drawdown wait in the paper test card", async () => {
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
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    const vs = card.querySelector("[data-paper-goal-vs]") as HTMLElement;
    expect(vs).not.toBeNull();
    expect(vs.getAttribute("data-paper-goal-vs-tone")).toBe("good");
    expect(vs.querySelector("[data-paper-goal-vs-title]")?.textContent).toBe("Against the old test");
    expect(vs.querySelector("[data-paper-goal-vs-pf]")?.textContent).toBe(
      "Profit factor 1.80 vs 2.14 in the test: 16% below, inside the 20% band.",
    );
    expect(vs.querySelector("[data-paper-goal-vs-winrate]")?.textContent).toBe(
      "Win rate 33% vs 28% in the test: 18% above, inside the 20% band.",
    );
    expect(vs.querySelector("[data-paper-goal-vs-note]")?.textContent).toBe(
      "Only 12 trades so far: the band is a guide, not a verdict.",
    );
    expect(card.querySelector("[data-paper-goal-dd]")?.textContent).toBe(
      "Deepest fall 80.00. Money stayed under its best day for 9h at the longest.",
    );
  });

  it("hides the old test box until there is a profit factor and tints a bad miss", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 2,
        wins: 2,
        win_rate: 1,
        has_wins: true,
        profit_factor: null,
      }),
    });
    const first = view();
    await screen.findByText("recent closes");
    const card = first.container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-vs]")).toBeNull();
    expect(card.querySelector("[data-paper-goal-dd]")?.textContent).toBe(
      "No drawdown yet: the money is at its best day.",
    );
    first.unmount();

    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 40,
        wins: 10,
        losses: 30,
        profit_factor: 0.9,
        has_losses: true,
        has_wins: true,
        win_rate: 0.25,
        net: -1050,
        max_drawdown: 1100,
        max_drawdown_days: 5,
        drawdown_days: 0,
        trades_to_go: 0,
        progress_pct: 100,
        status: "below",
      }),
    });
    const second = view();
    await screen.findByText("recent closes");
    const badCard = second.container.querySelector("[data-paper-goal]") as HTMLElement;
    const badVs = badCard.querySelector("[data-paper-goal-vs]") as HTMLElement;
    expect(badVs.getAttribute("data-paper-goal-vs-tone")).toBe("bad");
    expect(badVs.querySelector("[data-paper-goal-vs-pf]")?.textContent).toBe(
      "Profit factor 0.90 vs 2.14 in the test: 58% below, outside the 20% band.",
    );
    expect(badVs.querySelector("[data-paper-goal-vs-note]")).toBeNull();
    expect(badCard.querySelector("[data-paper-goal-dd]")?.textContent).toBe(
      "Deepest fall 1,100.00. Money stayed under its best day for 5.0 days at the longest.",
    );
  });

  it("explains win rate, payoff, breakeven win rate and expectancy in plain words", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    expect(card.querySelector('[data-glossary-row="win-rate"] dd')?.textContent).toContain(
      "1 in 3 trades won",
    );
    expect(card.querySelector('[data-glossary-row="payoff"] dd')?.textContent).toContain(
      "average win divided by the average loss",
    );
    expect(card.querySelector('[data-glossary-row="breakeven-win-rate"] dd')?.textContent).toContain(
      "break even at its own average win and loss",
    );
    expect(card.querySelector('[data-glossary-row="expectancy"] dd')?.textContent).toContain(
      "Net money divided by closed trades",
    );
  });
});
