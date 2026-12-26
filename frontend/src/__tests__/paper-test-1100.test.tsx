import { render, waitFor } from "@testing-library/react";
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
  nextCheckFrom,
  paperLastClosed,
  paperNextCheck,
  paperOpenDistance,
  paperOpenPositionLine,
  paperOpenRisk,
  paperTestSummaryText,
  paperVsShadow,
  timeframeMinutes,
} from "../paperTest";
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
  target_price: 1790.69,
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

const POSITION: Position = {
  symbol: "ETH",
  side: "long",
  units: 2.5,
  entry_price: 1610.23,
  stop_price: 1550,
  target_price: 1790.69,
  opened_ts: "2026-12-25T12:00:00+00:00",
  unrealized: -10,
  r_open: -0.1,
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
    last_bar: "2026-12-25T16:00:00+00:00",
    next_check: "2026-12-25T20:00:00+00:00",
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

describe("next check helpers", () => {
  it("reads the timeframe and adds it to the last closed bar", () => {
    expect(timeframeMinutes("4h")).toBe(240);
    expect(timeframeMinutes("15m")).toBe(15);
    expect(timeframeMinutes("1d")).toBe(1440);
    expect(timeframeMinutes("weird")).toBe(240);
    expect(timeframeMinutes(null)).toBe(240);
    expect(nextCheckFrom("2026-12-25T16:00:00+00:00", "4h")).toBe("2026-12-25T20:00:00.000Z");
    expect(nextCheckFrom(null, "4h")).toBeNull();
    expect(nextCheckFrom("not a date", "4h")).toBeNull();
  });

  it("writes the next check in UTC with the time left", () => {
    const now = Date.parse("2026-12-25T17:50:00+00:00");
    expect(paperNextCheck("2026-12-25T20:00:00+00:00", now)).toBe(
      "Next check at 20:00 UTC (in 2h 10m).",
    );
    expect(paperNextCheck("2026-12-25T18:05:00+00:00", now)).toBe(
      "Next check at 18:05 UTC (in 15m).",
    );
    expect(paperNextCheck("2026-12-25T17:00:00+00:00", now)).toBe(
      "Next check at 17:00 UTC (due now).",
    );
    expect(paperNextCheck(null, now)).toBeNull();
    expect(paperNextCheck("bad", now)).toBeNull();
  });
});

describe("open trade risk and distance helpers", () => {
  it("reads the dollars at risk and the share of the account", () => {
    expect(paperOpenRisk(OPEN, 25000)).toBe("Risk 150.58 (0.6% of the account).");
    expect(paperOpenRisk(OPEN, null)).toBe("Risk 150.58.");
    expect(paperOpenRisk({ ...OPEN, stop_price: null }, 25000)).toBeNull();
    expect(paperOpenRisk({ ...OPEN, stop_price: OPEN.entry_price }, 25000)).toBeNull();
  });

  it("reads the distance to the stop and the target", () => {
    expect(paperOpenDistance(OPEN)).toBe("3.7% to stop · 11.2% to target");
    expect(paperOpenDistance({ ...OPEN, target_price: null })).toBe("3.7% to stop");
    expect(paperOpenDistance({ ...OPEN, stop_price: null })).toBeNull();
  });
});

describe("test vs shadow and last closed trade helpers", () => {
  it("compares the test with the shadow", () => {
    expect(paperVsShadow(GOAL, SHADOW)).toBe("The shadow is +52.45 ahead of the test.");
    expect(paperVsShadow({ ...GOAL, net: 100 }, SHADOW)).toBe(
      "The test is +100.00 ahead of the shadow.",
    );
    expect(paperVsShadow({ ...GOAL, net: 0 }, SHADOW)).toBe("The test and the shadow are even.");
    expect(paperVsShadow(GOAL, { available: false, computing: false })).toBeNull();
  });

  it("writes the last closed trade in one line", () => {
    expect(paperLastClosed([CLOSED, OPEN])).toBe("Last closed trade: BTC buy · -52.45 · -0.40R");
    expect(paperLastClosed([OPEN])).toBeNull();
    expect(paperLastClosed([])).toBeNull();
  });

  it("writes an open position from the snapshot in one line", () => {
    expect(paperOpenPositionLine(POSITION)).toBe(
      "ETH buy · entry 1,610.23 · stop 1,550.00 · target 1,790.69 · now -10.00 · -0.10R",
    );
  });

  it("adds the open trade and the shadow to the clipboard summary", () => {
    const text = paperTestSummaryText(GOAL, [CLOSED, OPEN], HOLD, SHADOW);
    expect(text).toContain("Open: ETH buy · entry 1,610.23 · stop 1,550.00 · target 1,790.69 · now -10.00 · -0.10R.");
    expect(text).toContain("The shadow is +52.45 ahead of the test.");
  });
});

describe("paper test page round 0.11.0", () => {
  it("shows the next check and the last closed trade", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-next-check]")).not.toBeNull());
    expect(container.querySelector("[data-paper-next-check]")?.textContent).toMatch(
      /^Next check at 20:00 UTC \(/,
    );
    expect(container.querySelector("[data-paper-last-closed]")?.textContent).toBe(
      "Last closed trade: BTC buy · -52.45 · -0.40R",
    );
  });

  it("hides the last closed trade when nothing closed yet", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload({ trades: [OPEN] }));
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-open]")).not.toBeNull());
    expect(container.querySelector("[data-paper-last-closed]")).toBeNull();
  });

  it("shows the open trade risk, the distance and the test against the shadow", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-open-risk]")).not.toBeNull());
    expect(container.querySelector("[data-paper-open-risk]")?.textContent).toBe(
      "Risk 150.58 (0.6% of the account).",
    );
    expect(container.querySelector("[data-paper-open-dist]")?.textContent).toBe(
      "3.7% to stop · 11.2% to target",
    );
    expect(container.querySelector("[data-paper-vs-shadow]")?.textContent).toBe(
      "The shadow is +52.45 ahead of the test.",
    );
  });
});
