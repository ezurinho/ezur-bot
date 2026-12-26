import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type {
  PaperBuyHoldInfo,
  PaperGoalInfo,
  PaperShadowInfo,
  PaperTestInfo,
  PaperTestTrade,
  Position,
  SnapshotData,
} from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    paperTest: vi.fn(),
    paperShadow: vi.fn(),
    runPaperShadow: vi.fn(),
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
  paperClosedExits,
  paperExitReasonTone,
  paperOpenPositionAge,
} from "../paperTest";
import { PaperTestPage } from "../pages/PaperTest";
import { SimpleDashboard } from "../pages/SimpleDashboard";

const GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 2,
  trades_to_go: 38,
  progress_pct: 5,
  status: "on_track",
};

const OPEN: PaperTestTrade = {
  status: "open",
  symbol: "ETH",
  side: "long",
  units: 14,
  entry_price: 1610.23,
  exit_price: null,
  stop_price: 1517.07,
  target_price: null,
  opened_ts: "2026-12-25T12:00:00+00:00",
  closed_ts: null,
  pnl_net: 0,
  r_multiple: null,
  exit_reason: "",
  unrealized: -31.67,
  r_open: -0.24,
};

const CLOSED: PaperTestTrade = {
  status: "closed",
  symbol: "BTC",
  side: "long",
  units: 0.5,
  entry_price: 47000,
  exit_price: 48500,
  stop_price: 46000,
  target_price: 48500,
  opened_ts: "2026-12-25T12:00:00+00:00",
  closed_ts: "2026-12-25T21:20:00+00:00",
  pnl_net: 750,
  r_multiple: 1.5,
  exit_reason: "target",
};

const STOPPED: PaperTestTrade = {
  ...CLOSED,
  symbol: "SOL",
  side: "short",
  opened_ts: "2026-12-25T20:00:00+00:00",
  closed_ts: "2026-12-25T20:30:00+00:00",
  pnl_net: -100,
  r_multiple: -1,
  exit_reason: "stop",
};

const SHADOW: PaperShadowInfo = {
  available: true,
  computing: false,
  cached: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T20:00:00+00:00",
  symbols: ["BTC", "ETH"],
  trades: 0,
  open: 0,
  net: 0,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T20:00:00+00:00", net: 0 },
  ],
  rows: [],
  computed_at: "2026-12-25T21:00:00+00:00",
};

const HOLD: PaperBuyHoldInfo = {
  available: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T20:00:00+00:00",
  symbols: ["BTC", "ETH"],
  initial: 25000,
  coins: [{ symbol: "BTC", start_price: 47043.86, end_price: 49464.1, return_pct: 5.14 }],
  equal_weight_pct: 4.72,
  equal_weight_net: 1180.75,
  btc_pct: 6.09,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T20:00:00+00:00", net: 1180.75 },
  ],
  computed_at: "2026-12-25T21:00:00+00:00",
};

const POSITION: Position = {
  symbol: "ETH",
  side: "long",
  units: 14,
  entry_price: 1610.23,
  stop_price: 1517.07,
  target_price: null,
  opened_ts: "2026-12-25T12:00:00+00:00",
  unrealized: -31.67,
  r_open: -0.24,
};

function payload(overrides: Partial<PaperTestInfo> = {}): PaperTestInfo {
  return {
    start: "2026-12-23T00:00:00+00:00",
    goal: GOAL,
    trades: [CLOSED, STOPPED, OPEN],
    equity: [{ ts: "2026-12-23T00:00:00+00:00", net: 0 }],
    shadow: SHADOW,
    buy_hold: HOLD,
    last_bar: "2026-12-26T00:00:00+00:00",
    next_check: "2026-12-26T04:00:00+00:00",
    ...overrides,
  };
}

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
    data: {
      provider: "okx",
      quality: "ok",
      last_bar_ts: new Date(Date.now() - 60_000).toISOString(),
      staleness_ms: 0,
      bars_available: 8,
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
    positions: [],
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
  (api.runPaperShadow as ReturnType<typeof vi.fn>).mockResolvedValue({ ...SHADOW, started: true });
  (api.trades as ReturnType<typeof vi.fn>).mockResolvedValue([]);
  (api.journal as ReturnType<typeof vi.fn>).mockResolvedValue({ entries: {} });
  (api.brain as ReturnType<typeof vi.fn>).mockResolvedValue({
    forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
  });
});

describe("exit reason tone round 0.14.0", () => {
  it("marks win exits good and stops bad", () => {
    expect(paperExitReasonTone("target")).toBe("good");
    expect(paperExitReasonTone("trailing")).toBe("good");
    expect(paperExitReasonTone("stop")).toBe("bad");
    expect(paperExitReasonTone("breakeven")).toBe("");
    expect(paperExitReasonTone("time_stop")).toBe("");
    expect(paperExitReasonTone("")).toBe("");
    expect(paperExitReasonTone(null)).toBe("");
    expect(paperExitReasonTone("weird_reason")).toBe("");
  });
});

describe("closed exits line round 0.14.0", () => {
  it("counts the closed trades by exit reason", () => {
    expect(paperClosedExits([OPEN])).toBeNull();
    expect(paperClosedExits([])).toBeNull();
    expect(paperClosedExits([CLOSED, STOPPED, OPEN])).toBe("Exits: Stop 1 · Target 1");
    expect(paperClosedExits([CLOSED, { ...CLOSED, symbol: "ETH" }, STOPPED])).toBe(
      "Exits: Target 2 · Stop 1",
    );
    expect(paperClosedExits([{ ...CLOSED, exit_reason: "weird_reason" }])).toBe("Exits: weird reason 1");
    expect(paperClosedExits([{ ...CLOSED, exit_reason: "" }])).toBeNull();
  });
});

describe("open position age round 0.14.0", () => {
  it("reads the age of the live open position", () => {
    const opened = Date.parse("2026-12-25T12:00:00+00:00");
    expect(paperOpenPositionAge(POSITION, opened + (9 * 60 + 20) * 60000)).toBe("Open for 9h 20m");
    expect(paperOpenPositionAge(POSITION, opened + (2 * 24 + 3) * 3600000)).toBe("Open for 2d 3h");
    expect(paperOpenPositionAge(POSITION, opened + 30 * 60000)).toBe("Open for 30m");
    expect(paperOpenPositionAge(POSITION, opened + 30000)).toBe("Open for under 1m");
    expect(paperOpenPositionAge(POSITION, opened - 60000)).toBeNull();
    expect(paperOpenPositionAge({ ...POSITION, opened_ts: "" }, opened)).toBeNull();
    expect(paperOpenPositionAge({ ...POSITION, opened_ts: "bad" }, opened)).toBeNull();
  });
});

describe("paper test page round 0.14.0", () => {
  it("filters the trade table with the All, Open and Closed chips", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-row]")).not.toBeNull());
    const chips = [...container.querySelectorAll("[data-paper-trades-filter]")];
    expect(chips.map((chip) => chip.getAttribute("data-paper-trades-filter"))).toEqual([
      "all",
      "open",
      "closed",
    ]);
    expect(chips.map((chip) => chip.textContent)).toEqual(["All", "Open", "Closed"]);
    expect(chips[0].getAttribute("aria-pressed")).toBe("true");
    const rows = () =>
      [...container.querySelectorAll("[data-paper-test-row]")].map((row) =>
        row.getAttribute("data-paper-test-row"),
      );
    expect(rows()).toEqual(["closed", "closed", "open"]);
    fireEvent.click(chips[1]);
    expect(rows()).toEqual(["open"]);
    expect(chips[1].getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(chips[2]);
    expect(rows()).toEqual(["closed", "closed"]);
    fireEvent.click(chips[0]);
    expect(rows()).toEqual(["closed", "closed", "open"]);
  });

  it("shows the empty text of the chosen filter", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload({ trades: [OPEN] }));
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-row]")).not.toBeNull());
    fireEvent.click(container.querySelector('[data-paper-trades-filter="closed"]') as HTMLElement);
    expect(container.querySelector("[data-paper-test-empty]")?.textContent).toBe(
      "No closed paper trade yet. Closed trades show here with why they closed.",
    );
  });

  it("tones the why cell and shows the exits line", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-row]")).not.toBeNull());
    const rows = [...container.querySelectorAll("[data-paper-test-row]")];
    const targetWhy = rows[0].querySelector("[data-paper-trade-why]");
    const stopWhy = rows[1].querySelector("[data-paper-trade-why]");
    const openWhy = rows[2].querySelector("[data-paper-trade-why]");
    expect(targetWhy?.className).toContain("paper-test-why-good");
    expect(stopWhy?.className).toContain("paper-test-why-bad");
    expect(openWhy?.className).not.toContain("paper-test-why-good");
    expect(openWhy?.className).not.toContain("paper-test-why-bad");
    const exits = container.querySelector("[data-paper-closed-exits]");
    expect(exits?.textContent).toBe("Exits: Stop 1 · Target 1");
    expect(container.querySelector("[data-paper-closed-stats]")?.textContent).toBe(
      "Closed trades: avg hold 4h 55m · best +1.50R · worst -1.00R",
    );
  });

  it("hides the exits line while every trade is still open", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload({ trades: [OPEN] }));
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-row]")).not.toBeNull());
    expect(container.querySelector("[data-paper-closed-exits]")).toBeNull();
  });
});

describe("simple home open age round 0.14.0", () => {
  it("shows how long the open trade has been open", async () => {
    const opened = new Date(Date.now() - (9 * 60 + 20) * 60000).toISOString();
    store.snapshot = snapshot({ position: { ...POSITION, opened_ts: opened }, positions: [{ ...POSITION, opened_ts: opened }] });
    const { container } = view(<SimpleDashboard />);
    await waitFor(() => expect(container.querySelector("[data-paper-goal-open-line]")).not.toBeNull());
    expect(container.querySelector("[data-paper-goal-open-line]")?.textContent).toMatch(
      /^Open now: ETH buy · entry 1,610\.23 · stop 1,517\.07 · now -31\.67 · -0\.24R$/,
    );
    expect(container.querySelector("[data-paper-goal-open-age]")?.textContent).toMatch(
      /^Open for 9h (19|20|21)m$/,
    );
  });

  it("hides the open age line when no trade is open", async () => {
    const { container } = view(<SimpleDashboard />);
    await waitFor(() => expect(container.querySelector("[data-paper-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-goal-open-age]")).toBeNull();
  });
});
