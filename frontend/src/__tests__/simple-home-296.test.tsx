import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { JournalEntry, TradeReplaySummary } from "../api";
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

function trade(id: number, pnl: number, side = "long") {
  const closed = new Date(Date.now() - 3_600_000 + id * 60_000).toISOString();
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

function bar(index: number, overrides: Partial<TradeReplaySummary["bars"][number]> = {}) {
  const base = 100 + index;
  return {
    t: `2026-12-23T${String(10 + index).padStart(2, "0")}:00:00+00:00`,
    o: base,
    h: base + 2,
    l: base - 2,
    c: base + 1,
    v: 1,
    r_close: 0.2 * index,
    r_high: 0.2 * index + 0.4,
    r_low: -0.2,
    in_trade: index >= 1 && index <= 3,
    ...overrides,
  };
}

function replay(overrides: Partial<TradeReplaySummary> = {}): TradeReplaySummary {
  return {
    available: true,
    reason: null,
    trade: {
      id: 3,
      symbol: "BTC",
      side: "long",
      units: 1,
      entry_price: 101,
      exit_price: 104,
      stop_price: 99,
      target_price: 110,
      opened_ts: "2026-12-23T11:00:00+00:00",
      closed_ts: "2026-12-23T13:00:00+00:00",
      pnl_net: 30,
      r_multiple: 1.5,
      exit_reason: "target",
    },
    bars: [bar(0), bar(1), bar(2), bar(3), bar(4)],
    open_index: 1,
    close_index: 3,
    padding: 1,
    risk_distance: 2,
    realized_r: 1.5,
    best_r: 2.4,
    worst_r: -0.4,
    bars_total: 5,
    trade_bars: 3,
    note: "The replay uses the candles while the trade was open.",
    source: "cache",
    timeframe: "4h",
    symbol: "BTC",
    ...overrides,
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
  api.tradeReplay.mockResolvedValue(replay());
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

describe("replay on the Simple home", () => {
  it("opens the replay from a recent close and steps through the candles", async () => {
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
    expect(container.querySelector("[data-trade-replay]")).toBeNull();

    fireEvent.click(container.querySelector('[data-recent-replay="3"]') as HTMLElement);
    await waitFor(() => expect(container.querySelector("[data-trade-replay]")).not.toBeNull());
    expect(api.tradeReplay).toHaveBeenCalledWith(3);
    expect(container.querySelector("[data-replay-trade]")?.textContent).toContain("long BTC");
    expect(container.querySelector("[data-replay-trade]")?.textContent).toContain("+1.50R");
    expect(container.querySelector("[data-replay-step]")?.textContent).toBe(
      "Candle 2 of 5 · in trade · close 102.00",
    );
    expect(container.querySelector("[data-replay-r]")?.textContent).toBe("+0.20R");
    expect(container.querySelectorAll("[data-replay-bar]").length).toBe(5);
    expect(container.querySelector('[data-recent-replay="3"]')?.textContent).toBe("hide replay");

    fireEvent.click(container.querySelector("[data-replay-next]") as HTMLElement);
    expect(container.querySelector("[data-replay-step]")?.textContent).toBe(
      "Candle 3 of 5 · in trade · close 103.00",
    );
    expect(container.querySelector("[data-replay-r]")?.textContent).toBe("+0.40R");

    fireEvent.click(container.querySelector("[data-replay-close]") as HTMLElement);
    expect(container.querySelector("[data-trade-replay]")).toBeNull();
    expect(container.querySelector('[data-recent-replay="3"]')?.textContent).toBe("replay");

    fireEvent.click(container.querySelector('[data-recent-replay="2"]') as HTMLElement);
    await waitFor(() => expect(container.querySelector("[data-trade-replay]")).not.toBeNull());
    expect(api.tradeReplay).toHaveBeenLastCalledWith(2);
    fireEvent.click(container.querySelector('[data-recent-replay="2"]') as HTMLElement);
    expect(container.querySelector("[data-trade-replay]")).toBeNull();
  });

  it("shows the reason when there are no candles and the error when the replay fails", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(3, 60), trade(2, -30, "short")]);
    api.tradeReplay.mockResolvedValueOnce(
      replay({
        available: false,
        reason: "no candles available",
        bars: [],
        open_index: null,
        close_index: null,
        realized_r: null,
        best_r: null,
        worst_r: null,
        bars_total: 0,
        trade_bars: 0,
      }),
    );
    const { container } = view();
    await screen.findByText("recent closes");

    fireEvent.click(container.querySelector('[data-recent-replay="3"]') as HTMLElement);
    await waitFor(() =>
      expect(container.querySelector("[data-replay-unavailable]")?.textContent).toBe(
        "No candles yet. Start the engine so it loads the public candles.",
      ),
    );
    fireEvent.click(container.querySelector("[data-replay-close]") as HTMLElement);

    api.tradeReplay.mockRejectedValueOnce(new Error("boom"));
    fireEvent.click(container.querySelector('[data-recent-replay="2"]') as HTMLElement);
    await waitFor(() =>
      expect(container.querySelector("[data-trade-replay]")?.textContent).toContain(
        "The replay could not be loaded.",
      ),
    );

    const row = container.querySelector('[data-glossary-row="replay"]');
    expect(row?.querySelector("dt")?.textContent).toBe("Replay");
    expect(row?.querySelector("dd")?.textContent).toContain("candles while one trade was open");
  });
});
