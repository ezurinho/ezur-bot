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
import { DEFAULT_GOAL } from "../goal";
import {
  DEFAULT_PAPER_GOAL,
  binomialTail,
  paperGoalNeedLine,
  paperGoalPassChanceLine,
  paperGoalPath,
  paperGoalSummaryText,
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

describe("paper goal path helpers", () => {
  it("says how many wins the trades left need", () => {
    const path = paperGoalPath(RENDER_SEED);
    expect(path).toEqual({
      remaining: 28,
      winsNeeded: 7,
      shareNeeded: 0.25,
      safe: false,
      impossible: false,
    });
    expect(paperGoalNeedLine(RENDER_SEED)).toBe(
      "To pass at 40 trades, the next 28 trades need at least 7 wins at the current average win and loss. That is 25% of the trades left; the test wins 33% now.",
    );
  });

  it("says when the test is safe even if every trade left loses", () => {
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
    expect(paperGoalPath(safe)).toEqual({
      remaining: 28,
      winsNeeded: 0,
      shareNeeded: 0,
      safe: true,
      impossible: false,
    });
    expect(paperGoalNeedLine(safe)).toBe(
      "Even if every trade left loses, the test stays above 1.335.",
    );
    expect(paperGoalPassChanceLine(safe)).toBeNull();
  });

  it("says when even winning every trade left is not enough", () => {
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
    expect(paperGoalPath(impossible)).toEqual({
      remaining: 28,
      winsNeeded: 29,
      shareNeeded: 1,
      safe: false,
      impossible: true,
    });
    expect(paperGoalNeedLine(impossible)).toBe(
      "Even winning all 28 trades left is not enough at this average win and loss: the test needs bigger wins or smaller losses.",
    );
    expect(paperGoalPassChanceLine(impossible)).toBeNull();
  });

  it("uses the singular when one trade is left", () => {
    const oneLeft = goal({
      trades: 39,
      gross_profit: 200,
      gross_loss: 100,
      avg_win: 100,
      avg_loss: 100,
      win_rate: 0.3333,
      has_wins: true,
      has_losses: true,
    });
    expect(paperGoalPath(oneLeft)).toEqual({
      remaining: 1,
      winsNeeded: 1,
      shareNeeded: 1,
      safe: false,
      impossible: false,
    });
    expect(paperGoalNeedLine(oneLeft)).toBe(
      "To pass at 40 trades, the next 1 trade needs at least 1 win at the current average win and loss. That is 100% of the trades left; the test wins 33% now.",
    );

    const lastOne = goal({
      trades: 39,
      gross_profit: 100,
      gross_loss: 500,
      avg_win: 25,
      avg_loss: 62.5,
      win_rate: 0.25,
      has_wins: true,
      has_losses: true,
    });
    expect(paperGoalNeedLine(lastOne)).toBe(
      "Even winning the last trade is not enough at this average win and loss: the test needs bigger wins or smaller losses.",
    );
  });

  it("returns null when there is nothing to project", () => {
    expect(paperGoalPath(goal())).toBeNull();
    expect(paperGoalNeedLine(goal())).toBeNull();
    expect(paperGoalPassChanceLine(goal())).toBeNull();
    expect(paperGoalPath(goal({ ...RENDER_SEED, trades: 40 }))).toBeNull();
    expect(paperGoalPath(goal({ ...RENDER_SEED, reached: true, status: "passed" }))).toBeNull();
    expect(paperGoalPath(goal({ ...RENDER_SEED, has_losses: false }))).toBeNull();
    expect(paperGoalPath(goal({ ...RENDER_SEED, avg_win: 0 }))).toBeNull();
    expect(paperGoalPath(goal({ ...RENDER_SEED, target_pf: 0 }))).toBeNull();
  });

  it("projects the chance to pass from the current win rate", () => {
    expect(binomialTail(28, 7, 4 / 12)).toBeCloseTo(0.8738, 3);
    expect(binomialTail(28, 7, 0.25)).toBeCloseTo(0.5721, 3);
    expect(binomialTail(28, 7, 0.5)).toBeCloseTo(0.9981, 3);
    expect(binomialTail(28, 0, 0.5)).toBe(1);
    expect(binomialTail(28, 29, 0.5)).toBe(0);

    expect(paperGoalPassChanceLine(RENDER_SEED)).toBe(
      "At the current win rate, the chance to pass at 40 trades is about 87% (a projection from 12 trades).",
    );
    expect(
      paperGoalPassChanceLine(goal({ ...RENDER_SEED, win_rate: 0.25 })),
    ).toBe("At the current win rate, the chance to pass at 40 trades is about 57% (a projection from 12 trades).");
    expect(
      paperGoalPassChanceLine(goal({ ...RENDER_SEED, win_rate: 0.5 })),
    ).toBe("At the current win rate, the chance to pass at 40 trades is over 99% (a projection from 12 trades).");
    expect(
      paperGoalPassChanceLine(goal({ ...RENDER_SEED, trades: 1, win_rate: 0.5 })),
    ).toContain("(a projection from 1 trade)");
  });

  it("writes the plain summary for the copy button", () => {
    expect(paperGoalSummaryText(RENDER_SEED)).toBe(
      [
        "ezur bot paper test",
        "12 of 40 trades · profit factor 1.80 · win rate 33%",
        "Net +200.00 · average +1.67 R",
        "To pass at 40 trades, the next 28 trades need at least 7 wins at the current average win and loss. That is 25% of the trades left; the test wins 33% now.",
        "At the current win rate, the chance to pass at 40 trades is about 87% (a projection from 12 trades).",
        "Paper money only. Not a promise.",
      ].join("\n"),
    );
    expect(paperGoalSummaryText(goal())).toBe(
      [
        "ezur bot paper test",
        "0 of 40 trades · profit factor — · win rate 0%",
        "Net 0.00 · average 0.00 R",
        "Paper money only. Not a promise.",
      ].join("\n"),
    );
  });
});

describe("paper test path card", () => {
  it("shows the need line, the chance line and the copy button", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    const { container } = view();
    await screen.findByText("recent closes");

    expect(container.querySelector("[data-paper-goal-to-pass]")?.textContent).toBe(
      "To pass at 40 trades, the next 28 trades need at least 7 wins at the current average win and loss. That is 25% of the trades left; the test wins 33% now.",
    );
    expect(container.querySelector("[data-paper-goal-chance]")?.textContent).toBe(
      "At the current win rate, the chance to pass at 40 trades is about 87% (a projection from 12 trades).",
    );

    const copy = container.querySelector("[data-paper-goal-copy]") as HTMLButtonElement;
    expect(copy).not.toBeNull();
    expect(copy.textContent).toBe("copy summary");
    fireEvent.click(copy);
    const clipboard = navigator.clipboard.writeText as ReturnType<typeof vi.fn>;
    await waitFor(() => expect(clipboard).toHaveBeenCalledTimes(1));
    expect(String(clipboard.mock.calls[0][0])).toBe(paperGoalSummaryText(RENDER_SEED, DEFAULT_GOAL));
    await waitFor(() =>
      expect(container.querySelector("[data-paper-goal-copy-note]")?.textContent).toBe(
        "summary copied",
      ),
    );

    const row = container.querySelector('[data-glossary-row="test-needs"]');
    expect(row).not.toBeNull();
    expect(row?.querySelector("dt")?.textContent).toBe("What the test needs");
    expect(row?.querySelector("dd")?.textContent).toContain("1.335 profit factor");
  });

  it("says when the clipboard is not available", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: undefined,
    });
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    const { container } = view();
    await screen.findByText("recent closes");
    const copy = container.querySelector("[data-paper-goal-copy]") as HTMLButtonElement;
    fireEvent.click(copy);
    await waitFor(() =>
      expect(container.querySelector("[data-paper-goal-copy-note]")?.textContent).toBe(
        "clipboard not available",
      ),
    );
  });
});
