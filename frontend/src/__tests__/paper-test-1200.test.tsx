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
import { paperOpenAge, paperOpenRiskProgress } from "../paperTest";
import { researchFamilies } from "../research";
import { PaperTestPage } from "../pages/PaperTest";
import { AutoTrading } from "../pages/AutoTrading";

const GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 0,
  trades_to_go: 40,
  progress_pct: 0,
  status: "empty",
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

const SHADOW: PaperShadowInfo = {
  available: true,
  computing: false,
  cached: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T20:00:00+00:00",
  symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
  trades: 0,
  open: 0,
  net: 0,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T20:00:00+00:00", net: 0 },
  ],
  rows: [],
  note: "Shadow: the same strategy on the same candles since the paper test started. It is not the test and never counts for the 40-trade gate.",
  computed_at: "2026-12-25T21:00:00+00:00",
};

const HOLD: PaperBuyHoldInfo = {
  available: true,
  start: "2026-12-23T00:00:00+00:00",
  end: "2026-12-25T20:00:00+00:00",
  symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
  initial: 25000,
  coins: [{ symbol: "BTC", start_price: 47043.86, end_price: 49464.1, return_pct: 5.14 }],
  equal_weight_pct: 4.72,
  equal_weight_net: 1180.75,
  btc_pct: 6.09,
  equity: [
    { ts: "2026-12-23T00:00:00+00:00", net: 0 },
    { ts: "2026-12-25T20:00:00+00:00", net: 1180.75 },
  ],
  note: "Buy and hold: the same starting capital split equally across the coins at the test start and held to the last closed bar. It is a yardstick, not a trade.",
  computed_at: "2026-12-25T21:00:00+00:00",
};

function payload(overrides: Partial<PaperTestInfo> = {}): PaperTestInfo {
  return {
    start: "2026-12-23T00:00:00+00:00",
    goal: GOAL,
    trades: [OPEN],
    equity: [{ ts: "2026-12-23T00:00:00+00:00", net: 0 }],
    shadow: SHADOW,
    buy_hold: HOLD,
    last_bar: "2026-12-26T00:00:00+00:00",
    next_check: "2026-12-26T04:00:00+00:00",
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

describe("open trade risk bar helper", () => {
  it("maps the open R between the stop and +1R", () => {
    expect(paperOpenRiskProgress(OPEN)).toBeCloseTo(38, 0);
    expect(paperOpenRiskProgress({ ...OPEN, r_open: -1 })).toBe(0);
    expect(paperOpenRiskProgress({ ...OPEN, r_open: 0 })).toBe(50);
    expect(paperOpenRiskProgress({ ...OPEN, r_open: 1 })).toBe(100);
    expect(paperOpenRiskProgress({ ...OPEN, r_open: 3 })).toBe(100);
    expect(paperOpenRiskProgress({ ...OPEN, stop_price: null })).toBeNull();
    expect(paperOpenRiskProgress({ ...OPEN, r_open: null, r_multiple: null })).toBeNull();
    expect(paperOpenRiskProgress({ ...OPEN, stop_price: OPEN.entry_price })).toBeNull();
  });
});

describe("open trade age helper", () => {
  it("reads how long the trade has been open", () => {
    const opened = Date.parse("2026-12-25T12:00:00+00:00");
    expect(paperOpenAge(OPEN, opened + (9 * 60 + 20) * 60000)).toBe("Open for 9h 20m");
    expect(paperOpenAge(OPEN, opened + (2 * 24 + 3) * 3600000)).toBe("Open for 2d 3h");
    expect(paperOpenAge(OPEN, opened + 30 * 60000)).toBe("Open for 30m");
    expect(paperOpenAge(OPEN, opened + 30000)).toBe("Open for under 1m");
    expect(paperOpenAge(OPEN, opened - 60000)).toBeNull();
    expect(paperOpenAge({ ...OPEN, opened_ts: "" }, opened)).toBeNull();
    expect(paperOpenAge({ ...OPEN, opened_ts: "bad" }, opened)).toBeNull();
  });
});

describe("paper test page round 0.12.0", () => {
  it("shows the risk bar and the open age when the trade has no target", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-open]")).not.toBeNull());
    const row = container.querySelector("[data-paper-open-row='ETH']") as HTMLElement;
    expect(row).not.toBeNull();
    const bar = row.querySelector("[data-paper-open-bar]") as HTMLElement;
    expect(bar).not.toBeNull();
    expect(bar.getAttribute("data-paper-open-bar-mode")).toBe("risk");
    expect(bar.getAttribute("data-paper-open-pct")).toBe("38");
    expect(row.querySelector("[data-paper-open-marker]")).not.toBeNull();
    expect(row.querySelector("[data-paper-open-age]")?.textContent).toMatch(/^Open for /);
  });

  it("keeps the stop to target bar when the trade has a target", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(
      payload({ trades: [{ ...OPEN, target_price: 1790.69 }] }),
    );
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-open]")).not.toBeNull());
    const bar = container.querySelector("[data-paper-open-bar]") as HTMLElement;
    expect(bar.getAttribute("data-paper-open-bar-mode")).toBe("target");
    expect(bar.getAttribute("data-paper-open-pct")).toBe("26");
  });
});

describe("research family chips round 0.12.0", () => {
  const RESEARCH = {
    available: true,
    round: "0.12.0",
    proposals: [
      { name: "Taker buy/sell ratio confirms the trade", passes: false, cagr7: 38.2, why: "7-year CAGR 38.20% not above 40.45%", family: "taker_flow", source: "probe" },
      { name: "DVOL cap 70", passes: false, cagr7: 35.1, why: "7-year CAGR 35.10% not above 40.45%", family: "dvol", source: "probe" },
    ],
  };

  it("carries the failure reason on each family row", () => {
    const rows = researchFamilies(RESEARCH);
    expect(rows.map((row) => row.family)).toEqual(["taker_flow", "dvol"]);
    expect(rows[0].why).toBe("7-year CAGR 38.20% not above 40.45%");
    expect(rows[1].label).toBe("dvol");
  });

  it("puts the failure reason on the chip title", async () => {
    (api.research as ReturnType<typeof vi.fn>).mockResolvedValue(RESEARCH);
    (api.autoMode as ReturnType<typeof vi.fn>).mockResolvedValue({ mode: "auto", live: false, changes: [], risk_now: {} });
    (api.brain as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    (api.paperReplay as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    (api.paperGoal as ReturnType<typeof vi.fn>).mockResolvedValue(GOAL);
    (api.agent as ReturnType<typeof vi.fn>).mockResolvedValue({ available: false });
    const { container } = view(<AutoTrading />);
    await waitFor(() => expect(container.querySelector("[data-auto-research-families]")).not.toBeNull());
    const chips = [...container.querySelectorAll("[data-research-family]")];
    expect(chips.map((chip) => chip.getAttribute("data-research-family"))).toEqual(["taker_flow", "dvol"]);
    expect(chips[0].getAttribute("title")).toBe("7-year CAGR 38.20% not above 40.45%");
    expect(chips[0].textContent).toBe("taker flow failed");
  });
});
