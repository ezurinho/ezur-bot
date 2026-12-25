import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type {
  PaperBuyHoldInfo,
  PaperGoalInfo,
  PaperShadowInfo,
  PaperTestInfo,
  PaperTestTrade,
  ResearchInfo,
  SnapshotData,
} from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    paperTest: vi.fn(),
    paperShadow: vi.fn(),
    runPaperShadow: vi.fn(),
    research: vi.fn(),
    autoMode: vi.fn(),
    brain: vi.fn(),
    paperReplay: vi.fn(),
    paperGoal: vi.fn(),
    agent: vi.fn(),
    health: vi.fn(),
    liveStatus: vi.fn(),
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
  paperOpenLine,
  paperOpenProgress,
  paperTestSummaryText,
  paperVsHold,
} from "../paperTest";
import { researchFamilies } from "../research";
import { PaperTestPage } from "../pages/PaperTest";
import { AutoTrading } from "../pages/AutoTrading";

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

describe("open trade helpers", () => {
  it("places the open trade between its stop and its target", () => {
    // risk 60.23, reward 180.46 -> rr 3; at -0.1R the trade sits at (0.9 / 4) = 22.5%.
    expect(paperOpenProgress(OPEN)).toBeCloseTo(22.5, 1);
    expect(paperOpenProgress({ ...OPEN, r_open: -1 })).toBe(0);
    expect(paperOpenProgress({ ...OPEN, r_open: 3 })).toBe(100);
    expect(paperOpenProgress({ ...OPEN, r_open: 9 })).toBe(100);
    expect(paperOpenProgress({ ...OPEN, stop_price: null })).toBeNull();
    expect(paperOpenProgress({ ...OPEN, target_price: null })).toBeNull();
    expect(paperOpenProgress({ ...OPEN, r_open: null, r_multiple: null })).toBeNull();
    expect(paperOpenProgress({ ...OPEN, stop_price: OPEN.entry_price })).toBeNull();
  });

  it("writes one plain line for the open trade", () => {
    expect(paperOpenLine(OPEN)).toBe(
      "ETH buy · entry 1,610.23 · stop 1,550.00 · target 1,790.69 · now -10.00 · -0.10R",
    );
  });

  it("compares the test with buy and hold", () => {
    expect(paperVsHold(GOAL, HOLD)).toBe("Buy and hold is +1,068.04 ahead of the test.");
    expect(paperVsHold({ ...GOAL, net: 2000 }, HOLD)).toBe("The test is +984.41 ahead of buy and hold.");
    expect(paperVsHold({ ...GOAL, net: 1015.59 }, HOLD)).toBe("The test and buy and hold are even.");
    expect(paperVsHold(GOAL, { available: true })).toBeNull();
  });

  it("builds a short plain text summary for the clipboard", () => {
    const text = paperTestSummaryText(GOAL, [CLOSED, OPEN], HOLD, SHADOW);
    expect(text).toContain("Paper test: 1 of 40 closed trades, 1 open.");
    expect(text).toContain("Net -52.45 · PF 0.00 · win rate 0% · avg R -0.40R.");
    expect(text).toContain("Buy and hold of the same 5 coins since the test start: +4.06% (+1,015.59). BTC: +5.14%.");
    expect(text).toContain("Buy and hold is +1,068.04 ahead of the test.");
    expect(text).toContain("Shadow (not the test): 0 closed trades");
    expect(text).toContain("Paper money only. No real order is placed.");
  });
});

describe("paper test page round 0.10.0", () => {
  it("shows the open trade card with the stop to target bar", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-open]")).not.toBeNull());
    const card = container.querySelector("[data-paper-open]") as HTMLElement;
    expect(card.querySelector("[data-paper-open-chip]")?.textContent).toBe("1 open");
    const row = card.querySelector("[data-paper-open-row='ETH']") as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.querySelector("[data-paper-open-pnl]")?.textContent).toBe("-10.00");
    expect(row.querySelector("[data-paper-open-r]")?.textContent).toBe("-0.10R");
    expect(row.querySelector("[data-paper-open-stop]")?.textContent).toBe("1,550.00");
    expect(row.querySelector("[data-paper-open-entry]")?.textContent).toBe("1,610.23");
    expect(row.querySelector("[data-paper-open-target]")?.textContent).toBe("1,790.69");
    const bar = row.querySelector("[data-paper-open-bar]") as HTMLElement;
    expect(bar.getAttribute("data-paper-open-pct")).toBe("23");
    expect(row.querySelector("[data-paper-open-marker]")).not.toBeNull();
    expect(row.querySelector("[data-paper-open-line]")?.textContent).toContain("ETH buy · entry 1,610.23");
  });

  it("hides the open trade card when nothing is open", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload({ trades: [CLOSED] }));
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-goal]")).not.toBeNull());
    expect(container.querySelector("[data-paper-open]")).toBeNull();
  });

  it("shows the test against buy and hold and the goal milestones", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-vs-hold]")).not.toBeNull());
    expect(container.querySelector("[data-paper-vs-hold]")?.textContent).toBe(
      "Buy and hold is +1,068.04 ahead of the test.",
    );
    const marks = [...container.querySelectorAll("[data-paper-test-milestone]")];
    expect(marks.map((mark) => mark.getAttribute("data-paper-test-milestone"))).toEqual([
      "25",
      "50",
      "75",
    ]);
  });

  it("copies the summary to the clipboard", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-copy]")).not.toBeNull());
    fireEvent.click(container.querySelector("[data-paper-copy]") as HTMLButtonElement);
    await waitFor(() => expect(writeText).toHaveBeenCalled());
    expect(String(writeText.mock.calls[0][0])).toContain("Paper test: 1 of 40 closed trades, 1 open.");
    await waitFor(() =>
      expect(container.querySelector("[data-paper-copy-note]")?.textContent).toBe("copied"),
    );
  });
});

describe("research families round 0.10.0", () => {
  const RESEARCH: ResearchInfo = {
    available: true,
    round: "0.10.0",
    hypotheses: { rules: 0, strategy: 0, proposals: 3 },
    labels: { rules: "coin rules", strategy: "strategy variants", proposals: "agent proposals and new family probes" },
    tested: 3,
    passed: 0,
    decision: {
      ship: false,
      reason: "no proposal passed every bar; the strategy stays as in round 0.6.0",
      name: "baseline",
      stage: "baseline",
      engine_match: true,
    },
    baseline: {
      trades: 868,
      profit_factor: 2.29,
      win_rate: 0.32,
      net: 593086.23,
      max_drawdown_pct: 13.38,
      marked_max_drawdown_pct: 14.0,
      losing_years: [],
      cagr7: 58.13,
    },
    proposals: [
      { name: "Wick cap 50%", passes: false, cagr7: 30.1, why: "7-year CAGR 30.10% not above 40.45%", family: "wick", source: "probe" },
      { name: "BTC correlation cap 0.8", passes: false, cagr7: 35.2, why: "7-year CAGR 35.20% not above 40.45%", family: "btc_corr", source: "probe" },
      { name: "Volume filter 1x", passes: false, cagr7: 38.7, why: "7-year CAGR 38.72% not above 40.45%", family: "vol_mult", source: "agent" },
    ],
  };

  it("lists one row per family tested", () => {
    const rows = researchFamilies(RESEARCH);
    expect(rows.map((row) => row.family)).toEqual(["wick", "btc_corr", "vol_mult"]);
    expect(rows[0].label).toBe("wick");
    expect(rows[1].label).toBe("btc corr");
    expect(rows.every((row) => row.passes === false)).toBe(true);
    expect(researchFamilies({ available: true })).toEqual([]);
  });

  it("shows the family chips on the research card", async () => {
    (api.research as ReturnType<typeof vi.fn>).mockResolvedValue(RESEARCH);
    (api.autoMode as ReturnType<typeof vi.fn>).mockResolvedValue({ mode: "auto", live: false, changes: [], risk_now: {} });
    (api.brain as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    (api.paperReplay as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    (api.paperGoal as ReturnType<typeof vi.fn>).mockResolvedValue(GOAL);
    (api.agent as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    const { container } = view(<AutoTrading />);
    await waitFor(() => expect(container.querySelector("[data-auto-research-families]")).not.toBeNull());
    const chips = [...container.querySelectorAll("[data-research-family]")];
    expect(chips.map((chip) => chip.getAttribute("data-research-family"))).toEqual([
      "wick",
      "btc_corr",
      "vol_mult",
    ]);
    expect(chips[0].textContent).toBe("wick failed");
    expect(chips[0].getAttribute("data-research-family-pass")).toBe("no");
  });
});
