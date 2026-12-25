import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type {
  PaperGoalInfo,
  PaperShadowInfo,
  PaperTestInfo,
  PaperTestTrade,
  SnapshotData,
} from "../types";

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
    paperTest: vi.fn(),
    paperShadow: vi.fn(),
    runPaperShadow: vi.fn(),
    paperReplay: vi.fn(),
    research: vi.fn(),
    agent: vi.fn(),
    config: vi.fn(),
    chart: vi.fn(),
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
import {
  paperShadowAvgR,
  paperShadowNet,
  paperShadowPf,
  paperShadowSummary,
  paperShadowWinRate,
  paperShadowWindow,
  paperTestCounts,
  paperTestTradeLine,
} from "../paperTest";
import { equityGeometry, type EquitySeries } from "../components/PaperEquityCurve";
import { PaperTestPage } from "../pages/PaperTest";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { SIMPLE_VIEWS, VIEWS } from "../components/Sidebar";

const GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 2,
  wins: 1,
  losses: 1,
  gross_profit: 120,
  gross_loss: 40,
  profit_factor: 3,
  has_losses: true,
  has_wins: true,
  win_rate: 0.5,
  avg_r: 0.6,
  net: 80,
  max_drawdown: 40,
  trades_to_go: 38,
  progress_pct: 5,
  on_track: true,
  status: "on_track",
};

const CLOSED: PaperTestTrade = {
  status: "closed",
  symbol: "BTC",
  side: "long",
  units: 300,
  entry_price: 45540.11,
  exit_price: 45260.39,
  stop_price: 45284.275,
  target_price: 45967.3375,
  opened_ts: "2026-12-23T04:00:00+00:00",
  closed_ts: "2026-12-23T12:00:00+00:00",
  pnl_net: -97.73,
  r_multiple: -1.27,
  exit_reason: "stop",
};

const OPEN: PaperTestTrade = {
  status: "open",
  symbol: "ETH",
  side: "short",
  units: 2.5,
  entry_price: 3100,
  exit_price: null,
  stop_price: 3200,
  target_price: 2900,
  opened_ts: "2026-12-24T08:00:00+00:00",
  closed_ts: null,
  pnl_net: 12.5,
  r_multiple: 0.4,
  exit_reason: "",
  unrealized: 12.5,
  r_open: 0.4,
};

const SHADOW: PaperShadowInfo = {
  available: true,
  computing: false,
  cached: true,
  key: "abc123",
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T08:00:00+00:00",
  symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
  trades: 1,
  open: 1,
  net: 44.23,
  profit_factor: 2.5,
  win_rate: 1,
  avg_r: 0.34,
  max_drawdown: 0,
  max_drawdown_pct: 0,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-24T12:00:00+00:00", net: 44.23 },
  ],
  rows: [
    {
      ...CLOSED,
      opened_ts: "2026-12-24T00:00:00+00:00",
      closed_ts: "2026-12-24T12:00:00+00:00",
      pnl_net: 44.23,
      r_multiple: 0.34,
      exit_reason: "target",
    },
    { ...OPEN, symbol: "SOL", opened_ts: "2026-12-25T00:00:00+00:00" },
  ],
  note: "Shadow: the same strategy on the same candles since the paper test started. It is not the test and never counts for the 40-trade gate.",
  computed_at: "2026-12-25T14:50:00+00:00",
};

function payload(overrides: Partial<PaperTestInfo> = {}): PaperTestInfo {
  return {
    start: "2026-12-23T00:00:00+00:00",
    goal: GOAL,
    trades: [CLOSED, OPEN],
    equity: [
      { ts: "2026-12-23T00:00:00+00:00", net: 0 },
      { ts: "2026-12-23T12:00:00+00:00", net: -97.73 },
    ],
    shadow: SHADOW,
    ...overrides,
  };
}

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
  return {
    status: "on_track",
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
    paper_goal: GOAL,
    paper_events: [],
    ...overrides,
  } as unknown as SnapshotData;
}

function view(ui: React.ReactNode) {
  return render(
    <ThemeProvider>
      <UiModeProvider>
        <ToastProvider>{ui}</ToastProvider>
      </UiModeProvider>
    </ThemeProvider>,
  );
}

beforeEach(() => {
  store.snapshot = snapshot();
  window.localStorage.clear();
  vi.clearAllMocks();
  (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload());
  (api.runPaperShadow as ReturnType<typeof vi.fn>).mockResolvedValue({
    ...SHADOW,
    started: true,
  });
  (api.trades as ReturnType<typeof vi.fn>).mockResolvedValue([]);
  (api.journal as ReturnType<typeof vi.fn>).mockResolvedValue({ entries: {} });
  (api.excursions as ReturnType<typeof vi.fn>).mockResolvedValue(undefined);
  (api.autoMode as ReturnType<typeof vi.fn>).mockResolvedValue({ mode: "manual", live: false });
  (api.brain as ReturnType<typeof vi.fn>).mockResolvedValue({
    forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
  });
  (api.health as ReturnType<typeof vi.fn>).mockResolvedValue({
    storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" },
  });
  (api.liveStatus as ReturnType<typeof vi.fn>).mockResolvedValue({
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

describe("paper test helpers", () => {
  it("counts closed and open trades", () => {
    expect(paperTestCounts([CLOSED, OPEN, { ...OPEN, symbol: "SOL" }])).toEqual({
      closed: 1,
      open: 2,
    });
    expect(paperTestCounts([])).toEqual({ closed: 0, open: 0 });
  });

  it("writes one plain line for a trade", () => {
    expect(paperTestTradeLine(CLOSED)).toBe("BTC buy · 300 units · entry 45,540.11 · exit 45,260.39");
    expect(paperTestTradeLine(OPEN)).toContain("ETH sell");
    expect(paperTestTradeLine(OPEN)).toContain("now +12.50");
  });

  it("formats the shadow numbers without inventing a profit factor", () => {
    expect(paperShadowPf(SHADOW)).toBe("2.50");
    expect(paperShadowPf({ available: true, computing: false, trades: 0 })).toBe("—");
    expect(paperShadowPf({ available: true, computing: false, trades: 2, win_rate: 1 })).toBe(
      "no losses yet",
    );
    expect(paperShadowWinRate(SHADOW)).toBe("100%");
    expect(paperShadowWinRate({ available: true, computing: false, trades: 0 })).toBe("—");
    expect(paperShadowAvgR(SHADOW)).toBe("+0.34R");
    expect(paperShadowNet(SHADOW)).toBe("+44.23");
    expect(paperShadowWindow(SHADOW)).toContain("5 coins");
    expect(paperShadowWindow({ available: true, computing: false })).toBeNull();
    expect(paperShadowSummary(SHADOW)).toContain("1 closed trade · 1 open");
    expect(paperShadowSummary(SHADOW)).toContain("PF 2.50");
  });
});

describe("equity curve geometry", () => {
  it("keeps the zero line in view and extends a flat test line to the shadow end", () => {
    const series: EquitySeries[] = [
      {
        id: "test",
        label: "Paper test",
        tone: "test",
        points: [{ ts: "2026-12-23T00:00:00+00:00", net: 0 }],
      },
      {
        id: "shadow",
        label: "Shadow (not the test)",
        tone: "shadow",
        points: [
          { ts: "2026-12-23T00:00:00+00:00", net: 0 },
          { ts: "2026-12-25T08:00:00+00:00", net: 44.23 },
        ],
      },
    ];
    const geo = equityGeometry(series, 220);
    expect(geo.minNet).toBe(0);
    expect(geo.maxNet).toBe(44.23);
    expect(geo.zeroY).toBe(220 - 30);
    const test = geo.lines.find((line) => line.id === "test");
    const shadow = geo.lines.find((line) => line.id === "shadow");
    expect(test?.coords.length).toBe(2);
    expect(test?.coords[0].y).toBeCloseTo(test?.coords[1].y ?? 0, 5);
    expect(shadow?.coords.length).toBe(2);
    expect(shadow?.coords[1].y).toBeLessThan(shadow?.coords[0].y ?? 0);
    expect(shadow?.coords[1].x).toBeGreaterThan(shadow?.coords[0].x ?? 0);
  });

  it("handles a single flat point and an empty series", () => {
    const geo = equityGeometry(
      [{ id: "test", label: "Paper test", tone: "test", points: [{ ts: "2026-12-23T00:00:00+00:00", net: 0 }] }],
      220,
    );
    expect(geo.lines[0].coords.length).toBe(1);
    expect(geo.zeroY).toBe(220 - 30);
    expect(equityGeometry([], 220).lines).toEqual([]);
  });
});

describe("paper test page", () => {
  it("shows the goal, the stats, every trade and the shadow marked as shadow", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-test-count]")?.textContent).toBe("2 of 40 trades");
    expect(container.querySelector("[data-paper-test-pf]")?.textContent).toBe("3.00");
    expect(container.querySelector("[data-paper-test-winrate]")?.textContent).toBe("50%");
    expect(container.querySelector("[data-paper-test-avgr]")?.textContent).toBe("+0.60R");
    expect(container.querySelector("[data-paper-test-net]")?.textContent).toBe("+80.00");
    expect(container.querySelector("[data-paper-test-trades-count]")?.textContent).toBe(
      "1 closed · 1 open",
    );
    const rows = [...container.querySelectorAll("[data-paper-test-trades] [data-paper-test-row]")];
    expect(rows.map((row) => row.getAttribute("data-paper-test-row"))).toEqual(["closed", "open"]);
    expect(rows[0].textContent).toContain("BTC buy");
    expect(rows[0].textContent).toContain("-97.73");
    expect(rows[0].textContent).toContain("-1.27R");
    expect(rows[1].textContent).toContain("ETH sell");
    expect(rows[1].textContent).toContain("Open");
    expect(container.querySelector("[data-paper-curve-series='test']")).not.toBeNull();
    expect(container.querySelector("[data-paper-curve-series='shadow']")).not.toBeNull();
    expect(container.querySelector("[data-paper-shadow]")?.getAttribute("data-paper-shadow-state")).toBe(
      "ready",
    );
    expect(container.querySelector("[data-paper-shadow-chip]")?.textContent).toBe(
      "Shadow — not the test",
    );
    expect(container.querySelector("[data-paper-shadow-note]")?.textContent).toContain(
      "never counts for the 40-trade gate",
    );
    expect(container.querySelector("[data-paper-shadow-pf]")?.textContent).toBe("2.50");
    expect(container.querySelector("[data-paper-shadow-net]")?.textContent).toBe("+44.23");
    expect(container.querySelector("[data-paper-shadow-summary]")?.textContent).toContain(
      "1 closed trade · 1 open",
    );
    const shadowRows = [...container.querySelectorAll("[data-paper-shadow] [data-paper-test-row]")];
    expect(shadowRows.length).toBe(2);
  });

  it("shows the empty state when no paper trade closed yet", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(
      payload({
        goal: { ...DEFAULT_PAPER_GOAL },
        trades: [],
        equity: [{ ts: "2026-12-23T00:00:00+00:00", net: 0 }],
        shadow: {
          available: false,
          computing: false,
          reason: "no closed candles after the paper test start yet",
        },
      }),
    );
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-test-count]")?.textContent).toBe("0 of 40 trades");
    expect(container.querySelector("[data-paper-test-pf]")?.textContent).toBe("—");
    expect(container.querySelector("[data-paper-test-trades] [data-paper-test-empty]")?.textContent).toContain(
      "No paper trades since the test started yet",
    );
    expect(container.querySelector("[data-paper-shadow]")?.getAttribute("data-paper-shadow-state")).toBe(
      "empty",
    );
    expect(container.querySelector("[data-paper-shadow-wait]")?.textContent).toContain(
      "no closed candles after the paper test start yet",
    );
    expect(container.querySelector("[data-paper-curve-series='shadow']")).toBeNull();
  });

  it("shows the computing state while the shadow runs", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(
      payload({ shadow: { available: false, computing: true } }),
    );
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-shadow]")).not.toBeNull());
    expect(container.querySelector("[data-paper-shadow]")?.getAttribute("data-paper-shadow-state")).toBe(
      "computing",
    );
    expect(container.querySelector("[data-paper-shadow-wait]")?.textContent).toContain(
      "Computing the shadow",
    );
  });

  it("asks for a fresh shadow when the button is pressed", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-shadow-refresh]")).not.toBeNull());
    fireEvent.click(container.querySelector("[data-paper-shadow-refresh]") as HTMLElement);
    await waitFor(() => expect(api.runPaperShadow).toHaveBeenCalledWith(true));
  });
});

describe("home link to the paper test", () => {
  it("shows the button and opens the paper test page", async () => {
    (api.trades as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.chart as ReturnType<typeof vi.fn>).mockResolvedValue({ bars: [] });
    const onOpen = vi.fn();
    const { container } = view(<SimpleDashboard onOpenPaperTest={onOpen} />);
    await waitFor(() => expect(container.querySelector("[data-paper-goal-open]")).not.toBeNull());
    fireEvent.click(container.querySelector("[data-paper-goal-open]") as HTMLElement);
    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it("does not show the button without a handler", async () => {
    (api.trades as ReturnType<typeof vi.fn>).mockResolvedValue([]);
    (api.chart as ReturnType<typeof vi.fn>).mockResolvedValue({ bars: [] });
    const { container } = view(<SimpleDashboard />);
    await waitFor(() => expect(container.querySelector("[data-paper-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-goal-open]")).toBeNull();
  });
});

describe("sidebar paper test entry", () => {
  it("is in both the simple and the advanced views", () => {
    expect(SIMPLE_VIEWS.map((item) => item.id)).toContain("paper");
    expect(VIEWS.map((item) => item.id)).toContain("paper");
    expect(VIEWS.find((item) => item.id === "paper")?.label).toBe("Paper test");
  });
});
