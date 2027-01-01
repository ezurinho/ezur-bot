import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { JournalEntry } from "../api";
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
import { tagPerformance, tagPerformanceLine } from "../journalStats";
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

function trade(id: number, pnl: number, side = "long", closedAt?: string) {
  const closed = closedAt ?? new Date(Date.now() - 3_600_000 + id * 60_000).toISOString();
  const opened = new Date(Date.parse(closed) - 3_600_000).toISOString();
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

function entry(tradeId: number, note: string, tags: string[]): JournalEntry {
  return { trade_id: tradeId, note, tags, updated_ts: new Date().toISOString() };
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
  api.saveJournal.mockResolvedValue(undefined);
  api.clearJournal.mockResolvedValue(undefined);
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

describe("tag performance helpers", () => {
  it("adds up each tag, the tagged trades and the rest", () => {
    const now = Date.parse("2026-12-23T12:00:00Z");
    const trades = [
      trade(1, 60, "long", "2026-12-23T04:00:00Z"),
      trade(2, -30, "short", "2026-12-23T08:00:00Z"),
      trade(3, 90, "long", "2026-12-23T12:00:00Z"),
      trade(4, -35, "short", "2026-12-23T16:00:00Z"),
      trade(5, 500, "long", "2025-12-23T16:00:00Z"),
    ];
    const journal: Record<string, JournalEntry> = {
      "1": entry(1, "clean entry", ["plan", "breakout"]),
      "2": entry(2, "entered too early", ["chop"]),
      "3": entry(3, "note only", []),
    };
    const perf = tagPerformance(trades, journal, now);
    expect(perf.rows).toEqual([
      { tag: "breakout", trades: 1, wins: 1, losses: 0, net: 60 },
      { tag: "plan", trades: 1, wins: 1, losses: 0, net: 60 },
      { tag: "chop", trades: 1, wins: 0, losses: 1, net: -30 },
    ]);
    expect(perf.tagged).toEqual({ trades: 2, net: 30 });
    expect(perf.untagged).toEqual({ trades: 2, net: 55 });
    expect(perf.multi).toBe(1);
    expect(tagPerformanceLine(perf)).toBe(
      "Trades with a tag: 2 trades, +30. Trades with no tag: 2 trades, +55. A trade with two tags counts in both rows.",
    );
  });

  it("returns null without tags or trades and uses singular words", () => {
    const now = Date.parse("2026-12-23T12:00:00Z");
    const trades = [
      trade(1, 60, "long", "2026-12-23T04:00:00Z"),
      trade(2, -30, "short", "2026-12-23T08:00:00Z"),
    ];
    expect(tagPerformanceLine(tagPerformance(trades, {}, now))).toBeNull();
    expect(tagPerformanceLine(tagPerformance([], {}, now))).toBeNull();
    const journal: Record<string, JournalEntry> = { "1": entry(1, "", ["plan"]) };
    expect(tagPerformanceLine(tagPerformance(trades, journal, now))).toBe(
      "Trades with a tag: 1 trade, +60. Trades with no tag: 1 trade, -30.",
    );
  });
});

describe("journal on the Simple home: write it and see what each tag makes", () => {
  it("shows the tag rows and saves a note from a recent close", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(3, 60), trade(2, -30, "short"), trade(1, 90)]);
    api.journal.mockResolvedValue({
      entries: {
        "3": entry(3, "clean entry after the pullback", ["breakout", "plan"]),
        "2": entry(2, "entered too early", ["chop"]),
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");

    const plan = container.querySelector('[data-what-works-tag="plan"]') as HTMLElement;
    expect(plan.textContent).toContain("1 trade");
    expect(plan.textContent).toContain("+60");
    expect(container.querySelector('[data-what-works-tag="breakout"]')).not.toBeNull();
    expect(container.querySelector('[data-what-works-tag="chop"]')?.textContent).toContain("-30");
    expect(container.querySelector("[data-what-works-tags-line]")?.textContent).toBe(
      "Trades with a tag: 2 trades, +30. Trades with no tag: 1 trade, +90. A trade with two tags counts in both rows.",
    );
    const row = container.querySelector('[data-glossary-row="tag"]');
    expect(row?.querySelector("dt")?.textContent).toBe("Tag");
    expect(row?.querySelector("dd")?.textContent).toContain("short word you save on a trade");

    fireEvent.click(container.querySelector('[data-recent-edit="3"]') as HTMLElement);
    const editor = container.querySelector('[data-recent-editor="3"]') as HTMLElement;
    expect(editor).not.toBeNull();
    expect((editor.querySelector("[data-recent-note]") as HTMLTextAreaElement).value).toBe(
      "clean entry after the pullback",
    );
    expect((editor.querySelector("[data-recent-tags]") as HTMLInputElement).value).toBe(
      "breakout, plan",
    );
    fireEvent.change(editor.querySelector("[data-recent-note]") as HTMLElement, {
      target: { value: "clean entry after the pullback, added size" },
    });
    fireEvent.change(editor.querySelector("[data-recent-tags]") as HTMLElement, {
      target: { value: "Breakout, plan, size" },
    });
    api.saveJournal.mockResolvedValue(
      entry(3, "clean entry after the pullback, added size", ["breakout", "plan", "size"]),
    );
    fireEvent.click(editor.querySelector("[data-recent-save]") as HTMLElement);
    await waitFor(() =>
      expect(api.saveJournal).toHaveBeenCalledWith(3, {
        note: "clean entry after the pullback, added size",
        tags: ["breakout", "plan", "size"],
      }),
    );
    await waitFor(() => expect(container.querySelector('[data-recent-editor="3"]')).toBeNull());
    expect(container.querySelector('[data-recent-tag="size"]')).not.toBeNull();
    expect(container.querySelector('[data-what-works-tag="size"]')).not.toBeNull();
  });

  it("clears a note and shows the server error when a save fails", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(2, -30, "short"), trade(1, 90)]);
    api.journal.mockResolvedValue({
      entries: { "2": entry(2, "entered too early", ["chop"]) },
    });
    const { container } = view();
    await screen.findByText("recent closes");

    fireEvent.click(container.querySelector('[data-recent-edit="2"]') as HTMLElement);
    fireEvent.click(container.querySelector("[data-recent-clear]") as HTMLElement);
    await waitFor(() => expect(api.clearJournal).toHaveBeenCalledWith(2));
    await waitFor(() => expect(container.querySelector('[data-recent-journal="2"]')).toBeNull());
    expect(container.querySelector('[data-what-works-tag="chop"]')).toBeNull();
    expect(container.querySelector("[data-what-works-tags-empty]")).not.toBeNull();

    fireEvent.click(container.querySelector('[data-recent-edit="1"]') as HTMLElement);
    const editor = container.querySelector('[data-recent-editor="1"]') as HTMLElement;
    expect(editor).not.toBeNull();
    fireEvent.change(editor.querySelector("[data-recent-tags]") as HTMLElement, {
      target: { value: "a tag that is far too long to save" },
    });
    api.saveJournal.mockRejectedValue(new Error("tags are at most 24 characters"));
    fireEvent.click(editor.querySelector("[data-recent-save]") as HTMLElement);
    await waitFor(() =>
      expect(container.querySelector("[data-recent-error]")?.textContent).toBe(
        "tags are at most 24 characters",
      ),
    );
    expect(container.querySelector('[data-recent-editor="1"]')).not.toBeNull();
  });
});
