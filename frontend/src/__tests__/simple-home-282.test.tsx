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
import {
  DEFAULT_PAPER_GOAL,
  formatHoldHours,
  paperGoalBreakevenLine,
  paperGoalBreakevenTone,
  paperGoalEdgeLine,
  paperGoalExpectancyLine,
  paperGoalHint,
  paperGoalHoldLine,
  paperGoalLine,
} from "../paperGoal";
import { exitWord, whatWorks } from "../whatWorks";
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

describe("paper goal edge helpers", () => {
  it("writes the average win, average loss and payoff line", () => {
    expect(paperGoalEdgeLine(goal())).toBe("No trades yet.");
    expect(
      paperGoalEdgeLine(
        goal({ trades: 5, has_wins: true, has_losses: true, avg_win: 110, avg_loss: 40, payoff_ratio: 2.75 }),
      ),
    ).toBe("Average win +110.00 · Average loss -40.00 · Payoff 2.75");
    expect(
      paperGoalEdgeLine(goal({ trades: 2, has_wins: true, avg_win: 15 })),
    ).toBe("Average win +15.00");
    expect(
      paperGoalEdgeLine(goal({ trades: 2, has_losses: true, avg_loss: 15 })),
    ).toBe("Average loss -15.00");
    expect(
      paperGoalEdgeLine(goal({ trades: 1, flat: 1 })),
    ).toBe("All trades were flat.");
  });

  it("compares the win rate with the breakeven win rate", () => {
    const good = goal({
      trades: 12,
      wins: 4,
      losses: 8,
      win_rate: 0.3333,
      has_wins: true,
      has_losses: true,
      breakeven_win_rate: 0.2174,
      beats_breakeven: true,
    });
    expect(paperGoalBreakevenLine(good)).toBe(
      "Breakeven win rate 22%. The test wins 33%, above breakeven.",
    );
    expect(paperGoalBreakevenTone(good)).toBe("good");

    const bad = goal({
      trades: 3,
      wins: 1,
      losses: 2,
      win_rate: 0.3333,
      has_wins: true,
      has_losses: true,
      breakeven_win_rate: 0.6667,
      beats_breakeven: false,
    });
    expect(paperGoalBreakevenLine(bad)).toBe(
      "Breakeven win rate 67%. The test wins 33%, below breakeven.",
    );
    expect(paperGoalBreakevenTone(bad)).toBe("bad");

    const noLosses = goal({ trades: 2, wins: 2, win_rate: 1, has_wins: true });
    expect(paperGoalBreakevenLine(noLosses)).toBe(
      "No losing trade yet, so the win rate is above breakeven.",
    );
    expect(paperGoalBreakevenTone(noLosses)).toBe("none");

    const noWins = goal({ trades: 2, losses: 2, has_losses: true });
    expect(paperGoalBreakevenLine(noWins)).toBe(
      "No winning trade yet, so the breakeven win rate is not set.",
    );
    expect(paperGoalBreakevenLine(goal())).toBe("No trades yet.");
  });

  it("writes the expectancy per trade and the hold time", () => {
    expect(paperGoalExpectancyLine(goal())).toBe("No trades yet.");
    expect(
      paperGoalExpectancyLine(goal({ trades: 12, expectancy: 16.6667, avg_r: 0.0667 })),
    ).toBe("Each trade made +16.67 on average (+0.07 R).");
    expect(
      paperGoalExpectancyLine(goal({ trades: 3, expectancy: -12.5, avg_r: -0.05 })),
    ).toBe("Each trade lost 12.50 on average (-0.05 R).");
    expect(paperGoalExpectancyLine(goal({ trades: 1, expectancy: 0, avg_r: 0 }))).toBe(
      "Each trade broke even on average (0.00 R).",
    );

    expect(formatHoldHours(0)).toBe("0m");
    expect(formatHoldHours(0.5)).toBe("30m");
    expect(formatHoldHours(5)).toBe("5h");
    expect(formatHoldHours(30)).toBe("30h");
    expect(formatHoldHours(48)).toBe("2.0 days");
    expect(
      paperGoalHoldLine(
        goal({ trades: 12, avg_win_hold_hours: 10, avg_loss_hold_hours: 2, avg_hold_hours: 4.7 }),
      ),
    ).toBe("Winners stay 10h in a trade. Losers stay 2h.");
    expect(
      paperGoalHoldLine(goal({ trades: 3, avg_hold_hours: 5.8 })),
    ).toBe("Average time in a trade: 6h.");
    expect(paperGoalHoldLine(goal({ trades: 3 }))).toBeNull();
    expect(paperGoalHoldLine(goal())).toBeNull();
  });

  it("says the test is not passed when 40 trades closed below target", () => {
    expect(
      paperGoalLine(goal({ trades: 40, profit_factor: 0.9, has_losses: true, has_wins: true, status: "below" })),
    ).toBe("Below target: profit factor 0.90 is under 1.335. 40 trades closed; the test is not passed.");
    expect(paperGoalHint(goal({ trades: 40 }))).toContain("All trades closed");
  });
});

describe("what worked this year", () => {
  it("uses plain words for how a trade ended", () => {
    expect(exitWord("stop")).toBe("the stop went off");
    expect(exitWord("target")).toBe("reached the target");
    expect(exitWord("TARGET")).toBe("reached the target");
    expect(exitWord("trailing")).toBe("the trailing stop went off");
    expect(exitWord("risk_budget_exceeded")).toBe("closed by the risk guard");
    expect(exitWord("end_of_data")).toBe("closed at the end of the data");
    expect(exitWord("something_new")).toBe("something_new");
    expect(exitWord("")).toBe("—");
    expect(exitWord(null)).toBe("—");
    expect(exitWord("unlabelled")).toBe("no reason saved");
  });

  it("cuts this year's trades by coin and by how they ended", () => {
    const now = Date.parse("2026-12-23T12:00:00Z");
    const trades = [
      { symbol: "BTC", exit_reason: "target", pnl_net: 120, closed_ts: "2026-12-23T02:00:00Z" },
      { symbol: "BTC", exit_reason: "stop", pnl_net: -30, closed_ts: "2026-12-23T03:00:00Z" },
      { symbol: "BTC", exit_reason: "stop", pnl_net: -30, closed_ts: "2026-12-23T04:00:00Z" },
      { symbol: "ETH", exit_reason: "target", pnl_net: 80, closed_ts: "2026-12-23T05:00:00Z" },
      { symbol: "FIL", exit_reason: "session_close", pnl_net: 20, closed_ts: "2026-12-23T06:00:00Z" },
      { symbol: "XRP", exit_reason: "target", pnl_net: null, closed_ts: "2026-12-23T07:00:00Z" },
      { symbol: "BTC", exit_reason: "target", pnl_net: 999, closed_ts: "2025-12-30T07:00:00Z" },
    ];
    const out = whatWorks(trades, now);
    expect(out.trades).toBe(5);
    expect(out.enough).toBe(false);
    expect(out.byCoin.map((row) => [row.key, row.trades, row.wins, row.losses, row.net])).toEqual([
      ["BTC", 3, 1, 2, 60],
      ["ETH", 1, 1, 0, 80],
      ["FIL", 1, 1, 0, 20],
    ]);
    expect(out.byExit.map((row) => [row.key, row.word, row.trades, row.net])).toEqual([
      ["target", "reached the target", 2, 200],
      ["stop", "the stop went off", 2, -60],
      ["session_close", "closed at the end of the day", 1, 20],
    ]);
  });

  it("marks ten or more trades as enough", () => {
    const now = Date.parse("2026-12-23T12:00:00Z");
    const trades = Array.from({ length: 10 }, (_, index) => ({
      symbol: "BTC",
      exit_reason: index % 2 ? "stop" : "target",
      pnl_net: index % 2 ? -20 : 30,
      closed_ts: `2026-12-${String(10 + index).padStart(2, "0")}T02:00:00Z`,
    }));
    const out = whatWorks(trades, now);
    expect(out.trades).toBe(10);
    expect(out.enough).toBe(true);
  });
});

describe("Simple home 0.2.82: edge numbers and what worked card", () => {
  it("shows the edge numbers in the paper test card", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 12,
        wins: 4,
        losses: 8,
        gross_profit: 450,
        gross_loss: 250,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.3333,
        avg_r: 0.0667,
        avg_win: 112.5,
        avg_loss: 31.25,
        payoff_ratio: 3.6,
        breakeven_win_rate: 0.2174,
        beats_breakeven: true,
        expectancy: 16.67,
        net: 200,
        avg_hold_hours: 8,
        avg_win_hold_hours: 14,
        avg_loss_hold_hours: 5,
        trades_to_go: 28,
        progress_pct: 30,
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-edge-line]")?.textContent).toBe(
      "Average win +112.50 · Average loss -31.25 · Payoff 3.60",
    );
    const need = card.querySelector("[data-paper-goal-need]") as HTMLElement;
    expect(need.textContent).toBe("Breakeven win rate 22%. The test wins 33%, above breakeven.");
    expect(need.getAttribute("data-beats-breakeven")).toBe("good");
    expect(need.className).toContain("tone-good");
    expect(card.querySelector("[data-paper-goal-expectancy]")?.textContent).toBe(
      "Each trade made +16.67 on average (+0.07 R).",
    );
    expect(card.querySelector("[data-paper-goal-hold]")?.textContent).toBe(
      "Winners stay 14h in a trade. Losers stay 5h.",
    );
    expect(card.querySelector("[data-paper-goal-backtest]")?.textContent).toContain("It won 28% of them.");
  });

  it("shows a below-breakeven test and the failed 40-trade line", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 40,
        wins: 10,
        losses: 30,
        profit_factor: 0.9,
        has_losses: true,
        has_wins: true,
        win_rate: 0.25,
        avg_r: -0.1,
        avg_win: 45,
        avg_loss: 50,
        payoff_ratio: 0.9,
        breakeven_win_rate: 0.5263,
        beats_breakeven: false,
        expectancy: -26.25,
        net: -1050,
        avg_hold_hours: 3,
        avg_win_hold_hours: 2,
        avg_loss_hold_hours: 3.3,
        trades_to_go: 0,
        progress_pct: 100,
        status: "below",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    const need = card.querySelector("[data-paper-goal-need]") as HTMLElement;
    expect(need.textContent).toBe("Breakeven win rate 53%. The test wins 25%, below breakeven.");
    expect(need.getAttribute("data-beats-breakeven")).toBe("bad");
    expect(need.className).toContain("tone-bad");
    expect(card.querySelector("[data-paper-goal-expectancy]")?.textContent).toBe(
      "Each trade lost 26.25 on average (-0.10 R).",
    );
    expect(card.querySelector("[data-paper-goal-line]")?.textContent).toBe(
      "Below target: profit factor 0.90 is under 1.335. 40 trades closed; the test is not passed.",
    );
    expect(card.querySelector("[data-paper-goal-to-go]")?.textContent).toBe("All trades closed");
  });

  it("shows the what worked card by coin and by exit word", async () => {
    const trades = [
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 120, closed_ts: todayIso(1) },
      { id: 2, symbol: "BTC", side: "short", exit_reason: "stop", pnl_net: -30, closed_ts: todayIso(2) },
      { id: 3, symbol: "BTC", side: "short", exit_reason: "trailing", pnl_net: -30, closed_ts: todayIso(3) },
      { id: 4, symbol: "ETH", side: "long", exit_reason: "target", pnl_net: 80, closed_ts: todayIso(4) },
    ];
    api.trades.mockResolvedValue(trades);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card).not.toBeNull();
    const coins = card.querySelectorAll("[data-what-works-coin]");
    expect(Array.from(coins).map((el) => el.getAttribute("data-what-works-coin"))).toEqual(["BTC", "ETH"]);
    expect(coins[0].textContent).toContain("BTC");
    expect(coins[0].textContent).toContain("3 trades");
    expect(coins[0].textContent).toContain("+60");
    expect(coins[1].textContent).toContain("ETH");
    expect(coins[1].textContent).toContain("1 trade");
    expect(coins[1].textContent).toContain("+80");
    const exits = card.querySelectorAll("[data-what-works-exit]");
    expect(Array.from(exits).map((el) => el.getAttribute("data-what-works-exit"))).toEqual([
      "target",
      "stop",
      "trailing",
    ]);
    expect(exits[0].textContent).toContain("reached the target");
    expect(exits[0].textContent).toContain("2 trades");
    expect(exits[0].textContent).toContain("+200");
    expect(exits[1].textContent).toContain("the stop went off");
    expect(exits[1].textContent).toContain("-30");
    expect(exits[2].textContent).toContain("the trailing stop went off");
    expect(card.querySelector("[data-what-works-hint]")?.textContent).toContain(
      "Only 4 trades this year: too few to tell what works.",
    );
    // The recent closes list now says it in plain words too.
    expect(container.querySelector(".simple-list-why")?.textContent ?? "").not.toBe("");
    expect(container.textContent).toContain("the trailing stop went off");
  });

  it("says when there are no closed trades this year in the what worked card", async () => {
    api.trades.mockResolvedValue([
      { id: 1, symbol: "BTC", side: "long", exit_reason: "target", pnl_net: 50, closed_ts: "2025-12-30T02:00:00Z" },
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-what-works]") as HTMLElement;
    expect(card.querySelector("[data-what-works-empty]")?.textContent).toBe(
      "No closed trades this year yet.",
    );
    expect(card.querySelectorAll("[data-what-works-coin]")).toHaveLength(0);
  });
});
