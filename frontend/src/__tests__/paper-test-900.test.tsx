import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type {
  PaperBuyHoldInfo,
  PaperGoalInfo,
  PaperShadowInfo,
  PaperTestInfo,
  PaperTestTrade,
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
import { paperHoldBtc, paperHoldLine, paperHoldNet, paperHoldPct } from "../paperTest";
import { PaperTestPage } from "../pages/PaperTest";

const GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 1,
  wins: 0,
  losses: 1,
  gross_profit: 0,
  gross_loss: 52.45,
  profit_factor: 0,
  has_losses: true,
  has_wins: false,
  win_rate: 0,
  avg_r: -0.4,
  net: -52.45,
  max_drawdown: 52.45,
  trades_to_go: 39,
  progress_pct: 2.5,
  on_track: false,
  status: "below",
};

const CLOSED: PaperTestTrade = {
  status: "closed",
  symbol: "BTC",
  side: "long",
  units: 0.1,
  entry_price: 47000,
  exit_price: 46500,
  stop_price: 46000,
  target_price: 49000,
  opened_ts: "2026-12-23T04:00:00+00:00",
  closed_ts: "2026-12-23T12:00:00+00:00",
  pnl_net: -52.45,
  r_multiple: -0.4,
  exit_reason: "stop",
};

const OPEN: PaperTestTrade = {
  status: "open",
  symbol: "ETH",
  side: "long",
  units: 2.5,
  entry_price: 1610.23,
  exit_price: null,
  stop_price: 1550,
  target_price: 1750,
  opened_ts: "2026-12-25T12:00:00+00:00",
  closed_ts: null,
  pnl_net: -10,
  r_multiple: -0.1,
  exit_reason: "",
  unrealized: -10,
  r_open: -0.1,
};

const SHADOW: PaperShadowInfo = {
  available: true,
  computing: false,
  cached: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T12:00:00+00:00",
  symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
  trades: 0,
  open: 0,
  net: 0,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T12:00:00+00:00", net: 0 },
  ],
  rows: [],
  note: "Shadow: the same strategy on the same candles since the paper test started. It is not the test and never counts for the 40-trade gate.",
  computed_at: "2026-12-25T14:50:00+00:00",
};

const HOLD: PaperBuyHoldInfo = {
  available: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T12:00:00+00:00",
  symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
  initial: 25000,
  coins: [
    { symbol: "BTC", start_price: 47043.86, end_price: 49464.1, return_pct: 5.14 },
    { symbol: "ETH", start_price: 1517.92, end_price: 1574.34, return_pct: 3.72 },
    { symbol: "FIL", start_price: 0.4459, end_price: 0.4487, return_pct: 0.63 },
    { symbol: "SOL", start_price: 58.38, end_price: 61, return_pct: 4.49 },
    { symbol: "XRP", start_price: 0.7625, end_price: 0.8108, return_pct: 6.33 },
  ],
  equal_weight_pct: 4.06,
  equal_weight_net: 1015.59,
  btc_pct: 5.14,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T12:00:00+00:00", net: 1015.59 },
  ],
  note: "Buy and hold: the same starting capital split equally across the coins at the test start and held to the last closed bar. It is a yardstick, not a trade.",
  computed_at: "2026-12-25T14:50:00+00:00",
};

function payload(overrides: Partial<PaperTestInfo> = {}): PaperTestInfo {
  return {
    start: "2026-12-23T00:00:00+00:00",
    goal: GOAL,
    trades: [CLOSED, OPEN],
    equity: [
      { ts: "2026-12-23T00:00:00+00:00", net: 0 },
      { ts: "2026-12-23T12:00:00+00:00", net: -52.45 },
    ],
    shadow: SHADOW,
    buy_hold: HOLD,
    ...overrides,
  };
}

function snapshot(): SnapshotData {
  return {
    status: "below",
    mode: "paper",
    paper_goal: GOAL,
    paper_events: [],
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
});

describe("buy and hold helpers", () => {
  it("formats the equal weight return, the net and BTC", () => {
    expect(paperHoldPct(HOLD)).toBe("+4.06%");
    expect(paperHoldNet(HOLD)).toBe("+1,015.59");
    expect(paperHoldBtc(HOLD)).toBe("+5.14%");
    expect(paperHoldPct({ available: true })).toBe("—");
    expect(paperHoldNet({ available: true })).toBe("—");
    expect(paperHoldBtc({ available: true })).toBe("—");
    expect(paperHoldLine(HOLD)).toBe(
      "Buy and hold of the same 5 coins since the test start: +4.06% (+1,015.59). BTC: +5.14%.",
    );
  });
});

describe("paper test page buy and hold", () => {
  it("shows the buy and hold card, the curve line and the comparison line", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-hold]")).not.toBeNull());
    expect(container.querySelector("[data-paper-hold-chip]")?.textContent).toBe(
      "Yardstick — not the test",
    );
    expect(container.querySelector("[data-paper-hold-note]")?.textContent).toContain(
      "It is a yardstick, not a trade.",
    );
    expect(container.querySelector("[data-paper-hold-pct]")?.textContent).toBe("+4.06%");
    expect(container.querySelector("[data-paper-hold-net]")?.textContent).toBe("+1,015.59");
    expect(container.querySelector("[data-paper-hold-btc]")?.textContent).toBe("+5.14%");
    expect(container.querySelector("[data-paper-hold-coins]")?.textContent).toBe("5");
    const coins = [...container.querySelectorAll("[data-paper-hold-coin]")];
    expect(coins.map((row) => row.getAttribute("data-paper-hold-coin"))).toEqual([
      "BTC",
      "ETH",
      "FIL",
      "SOL",
      "XRP",
    ]);
    expect(coins[0].textContent).toContain("+5.14%");
    expect(container.querySelector("[data-paper-hold-line]")?.textContent).toContain(
      "Buy and hold of the same 5 coins since the test start: +4.06% (+1,015.59). BTC: +5.14%.",
    );
    expect(container.querySelector("[data-paper-curve-series='hold']")).not.toBeNull();
    expect(container.querySelector("[data-paper-curve-key='hold']")?.textContent).toContain(
      "Buy and hold (not the test)",
    );
  });

  it("hides the buy and hold card when there is no window yet", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(
      payload({
        buy_hold: { available: false, reason: "no closed candles after the paper test start yet" },
      }),
    );
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-hold]")).toBeNull();
    expect(container.querySelector("[data-paper-hold-line]")).toBeNull();
    expect(container.querySelector("[data-paper-curve-series='hold']")).toBeNull();
  });

  it("offers CSV export links for the test trades and the shadow trades", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-export]")).not.toBeNull());
    const testLink = container.querySelector("[data-paper-export]") as HTMLAnchorElement;
    expect(testLink.getAttribute("href")).toBe("/api/paper-test/trades.csv");
    expect(testLink.getAttribute("download")).toBe("ezur-paper-test-trades.csv");
    expect(testLink.textContent).toBe("Export CSV");
    const shadowLink = container.querySelector("[data-paper-shadow-export]") as HTMLAnchorElement;
    expect(shadowLink.getAttribute("href")).toBe("/api/paper-shadow/trades.csv");
    expect(shadowLink.getAttribute("download")).toBe("ezur-paper-shadow-trades.csv");
    expect(shadowLink.textContent).toBe("Export CSV");
  });
});
