import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, PaperReplayInfo, SnapshotData } from "../types";
import {
  paperReplayChip,
  paperReplayCompare,
  paperReplayCosts,
} from "../paperReplay";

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
    paperReplay: vi.fn(),
    runPaperReplay: vi.fn(),
    paperGoal: vi.fn(),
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
import { AutoTrading } from "../pages/AutoTrading";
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

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
}

function replay(overrides: Partial<PaperReplayInfo> = {}): PaperReplayInfo {
  return {
    available: true,
    computing: false,
    cached: true,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
    symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
    trades: 142,
    net: 19648.35,
    profit_factor: 2.598,
    win_rate: 0.2676,
    max_drawdown_pct: 18.69,
    fees: 854.78,
    funding: -131.7,
    goal: goal({ trades: 142, reached: true, on_track: true, status: "passed", trades_to_go: 0 }),
    ...overrides,
  };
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
  api.paperGoal.mockResolvedValue(goal({ trades: 0, status: "empty" }));
  api.paperReplay.mockResolvedValue({
    available: false,
    computing: false,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
  });
  api.runPaperReplay.mockResolvedValue({
    available: false,
    computing: true,
    started: true,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
  });
});

describe("paperReplay 0.2.99 helpers", () => {
  it("labels the replay goal chip", () => {
    expect(paperReplayChip(replay())).toEqual({ tone: "ok", label: "clears the test" });
    expect(
      paperReplayChip(replay({ goal: goal({ trades: 12, reached: false, trades_to_go: 28 }) })),
    ).toEqual({ tone: "wait", label: "28 trades to go" });
    expect(
      paperReplayChip(replay({ goal: goal({ trades: 39, reached: false, trades_to_go: 1 }) })),
    ).toEqual({ tone: "wait", label: "1 trade to go" });
  });

  it("puts the forward test next to the replay", () => {
    expect(paperReplayCompare(replay(), goal({ trades: 0, status: "empty" }))).toBe(
      "Forward test (the gate): 0 of 40 trades, profit factor —. Replay (in-sample): 142 trades, profit factor 2.60 against the 1.335 bar.",
    );
    expect(
      paperReplayCompare(replay(), goal({ trades: 12, profit_factor: 1.5, status: "on_track" })),
    ).toBe(
      "Forward test (the gate): 12 of 40 trades, profit factor 1.50. Replay (in-sample): 142 trades, profit factor 2.60 against the 1.335 bar.",
    );
    expect(paperReplayCompare(replay(), null)).toBe(
      "The forward test is the gate. Replay (in-sample): 142 trades, profit factor 2.60 against the 1.335 bar.",
    );
  });

  it("writes the replay costs and coins in one line", () => {
    expect(paperReplayCosts(replay())).toBe(
      "Max drawdown 18.7% · Fees $854.78 · Funding -$131.70 · Coins BTC, ETH, FIL, SOL, XRP",
    );
    expect(paperReplayCosts(replay({ max_drawdown_pct: undefined, fees: undefined, funding: undefined, symbols: undefined }))).toBe("");
  });
});

describe("paper replay comparison on the Simple home", () => {
  it("shows the goal chip, the forward test line and the replay costs", async () => {
    store.snapshot = snapshot({ paper_goal: goal({ trades: 0, status: "empty" }) });
    api.paperReplay.mockResolvedValue(replay());
    const { container } = view();
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay]")).not.toBeNull();
    });
    const block = container.querySelector("[data-paper-replay]") as HTMLElement;
    expect(block.querySelector("[data-paper-replay-chip]")?.textContent).toBe("clears the test");
    expect(block.querySelector("[data-paper-replay-chip]")?.getAttribute("data-paper-replay-chip-tone")).toBe("ok");
    expect(block.querySelector("[data-paper-replay-vs]")?.textContent).toBe(
      "Forward test (the gate): 0 of 40 trades, profit factor —. Replay (in-sample): 142 trades, profit factor 2.60 against the 1.335 bar.",
    );
    expect(block.querySelector("[data-paper-replay-costs]")?.textContent).toBe(
      "Max drawdown 18.7% · Fees $854.78 · Funding -$131.70 · Coins BTC, ETH, FIL, SOL, XRP",
    );
    expect(block.querySelector("[data-paper-replay-line]")?.textContent).toContain(
      "142 trades, profit factor 2.60, win rate 27%, net +$19,648.35.",
    );
  });

  it("shows a wait chip when the replay is short of the test", async () => {
    store.snapshot = snapshot({ paper_goal: goal({ trades: 0, status: "empty" }) });
    api.paperReplay.mockResolvedValue(
      replay({
        trades: 12,
        profit_factor: 1.1,
        win_rate: 0.25,
        net: -120.5,
        goal: goal({ trades: 12, reached: false, trades_to_go: 28 }),
      }),
    );
    const { container } = view();
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay]")).not.toBeNull();
    });
    const block = container.querySelector("[data-paper-replay]") as HTMLElement;
    expect(block.querySelector("[data-paper-replay-chip]")?.textContent).toBe("28 trades to go");
    expect(block.querySelector("[data-paper-replay-chip]")?.getAttribute("data-paper-replay-chip-tone")).toBe("wait");
    expect(block.querySelector("[data-paper-replay-vs]")?.textContent).toContain("12 trades, profit factor 1.10");
  });
});

describe("paper replay comparison on Auto Trading", () => {
  it("shows the forward test line and the extra cells in the Full view", async () => {
    api.autoMode.mockResolvedValue({ mode: "manual", live: false, changes: [] });
    api.brain.mockResolvedValue({
      auto_mode: "manual",
      forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
      forward_trades: [],
      auto_changes: [],
    });
    api.paperGoal.mockResolvedValue(goal({ trades: 0, status: "empty" }));
    api.paperReplay.mockResolvedValue(replay());
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-replay]")).not.toBeNull());
    const card = container.querySelector("[data-auto-replay]") as HTMLElement;
    await waitFor(() => {
      expect(card.querySelector("[data-auto-replay-vs]")?.textContent).toContain(
        "Forward test (the gate): 0 of 40 trades",
      );
    });
    expect(card.querySelector("[data-auto-replay-vs]")?.textContent).toContain(
      "Replay (in-sample): 142 trades, profit factor 2.60",
    );
    const numbers = card.querySelector("[data-auto-replay-numbers]")?.textContent ?? "";
    expect(numbers).toContain("win rate");
    expect(numbers).toContain("27%");
    expect(numbers).toContain("net");
    expect(numbers).toContain("19648.35");
  });
});
