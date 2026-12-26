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
import {
  paperClosedStats,
  paperExitReasonLabel,
  paperHoldDuration,
  paperHoldLabel,
} from "../paperTest";
import { PaperTestPage } from "../pages/PaperTest";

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

describe("exit reason labels round 0.13.0", () => {
  it("turns engine exit reasons into plain words", () => {
    expect(paperExitReasonLabel("stop")).toBe("Stop");
    expect(paperExitReasonLabel("target")).toBe("Target");
    expect(paperExitReasonLabel("trailing")).toBe("Trailing stop");
    expect(paperExitReasonLabel("breakeven")).toBe("Break-even stop");
    expect(paperExitReasonLabel("time_stop")).toBe("Time stop");
    expect(paperExitReasonLabel("opposite")).toBe("Opposite signal");
    expect(paperExitReasonLabel("session_close")).toBe("Session close");
    expect(paperExitReasonLabel("end_of_data")).toBe("End of data");
    expect(paperExitReasonLabel("risk")).toBe("Risk");
    expect(paperExitReasonLabel("manual")).toBe("Manual");
    expect(paperExitReasonLabel("replay")).toBe("Replay");
    expect(paperExitReasonLabel("")).toBe("—");
    expect(paperExitReasonLabel(null)).toBe("—");
    expect(paperExitReasonLabel("weird_reason")).toBe("weird reason");
  });
});

describe("hold time helpers round 0.13.0", () => {
  it("reads the hold time between the open and the close", () => {
    expect(paperHoldDuration("2026-12-25T12:00:00+00:00", "2026-12-25T21:20:00+00:00")).toBe("9h 20m");
    expect(paperHoldDuration("2026-12-23T09:00:00+00:00", "2026-12-25T12:00:00+00:00")).toBe("2d 3h");
    expect(paperHoldDuration("2026-12-25T12:00:00+00:00", "2026-12-25T12:30:00+00:00")).toBe("30m");
    expect(paperHoldDuration("2026-12-25T12:00:00+00:00", "2026-12-25T12:00:30+00:00")).toBe("<1m");
    expect(paperHoldDuration("2026-12-25T12:00:00+00:00", "2026-12-25T11:00:00+00:00")).toBeNull();
    expect(paperHoldDuration("", "2026-12-25T12:00:00+00:00")).toBeNull();
    expect(paperHoldDuration("2026-12-25T12:00:00+00:00", null)).toBeNull();
    expect(paperHoldDuration("bad", "2026-12-25T12:00:00+00:00")).toBeNull();
  });

  it("shows the hold time when closed and the age when open", () => {
    const opened = Date.parse("2026-12-25T12:00:00+00:00");
    expect(paperHoldLabel(CLOSED, opened + 100 * 3600000)).toBe("9h 20m");
    expect(paperHoldLabel(OPEN, opened + (9 * 60 + 20) * 60000)).toBe("9h 20m");
    expect(paperHoldLabel(OPEN, opened + (2 * 24 + 3) * 3600000)).toBe("2d 3h");
    expect(paperHoldLabel(OPEN, opened - 60000)).toBe("—");
    expect(paperHoldLabel({ ...CLOSED, closed_ts: null }, opened)).toBe("—");
  });
});

describe("closed trade stats round 0.13.0", () => {
  it("sums up the closed trades in one line", () => {
    expect(paperClosedStats([OPEN])).toBeNull();
    expect(paperClosedStats([])).toBeNull();
    expect(paperClosedStats([CLOSED, STOPPED, OPEN])).toBe(
      "Closed trades: avg hold 4h 55m · best +1.50R · worst -1.00R",
    );
  });

  it("keeps the line when a closed trade has no R", () => {
    const noR = { ...CLOSED, r_multiple: null };
    expect(paperClosedStats([noR])).toBe("Closed trades: avg hold 9h 20m");
    const noStamps = { ...CLOSED, opened_ts: "", closed_ts: "2026-12-25T21:20:00+00:00" };
    expect(paperClosedStats([noStamps])).toBe("Closed trades: best +1.50R · worst +1.50R");
  });
});

describe("paper test page round 0.13.0", () => {
  it("shows why each trade closed and how long it was held", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-trades]")).not.toBeNull());
    const rows = [...container.querySelectorAll("[data-paper-test-row]")];
    expect(rows.map((row) => row.getAttribute("data-paper-test-row"))).toEqual([
      "closed",
      "closed",
      "open",
    ]);
    const headers = [...container.querySelectorAll("[data-paper-test-trades] thead th")].map(
      (th) => th.textContent,
    );
    expect(headers).toContain("Held");
    expect(headers).toContain("Why");
    const closedWhy = rows[0].querySelector("[data-paper-trade-why]");
    const closedHeld = rows[0].querySelector("[data-paper-trade-held]");
    expect(closedWhy?.textContent).toBe("Target");
    expect(closedHeld?.textContent).toBe("9h 20m");
    expect(rows[1].querySelector("[data-paper-trade-why]")?.textContent).toBe("Stop");
    expect(rows[1].querySelector("[data-paper-trade-held]")?.textContent).toBe("30m");
    const openWhy = rows[2].querySelector("[data-paper-trade-why]");
    const openHeld = rows[2].querySelector("[data-paper-trade-held]");
    expect(openWhy?.textContent).toBe("—");
    expect(openHeld?.textContent).toMatch(/^(\d+d \d+h|\d+h \d+m|\d+m|<1m)$/);
  });

  it("shows the closed stats line only when a trade closed", async () => {
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-closed-stats]")).not.toBeNull());
    const stats = container.querySelector("[data-paper-closed-stats]");
    expect(stats?.textContent).toBe("Closed trades: avg hold 4h 55m · best +1.50R · worst -1.00R");
  });

  it("hides the closed stats line while every trade is still open", async () => {
    (api.paperTest as ReturnType<typeof vi.fn>).mockResolvedValue(payload({ trades: [OPEN] }));
    const { container } = view(<PaperTestPage />);
    await waitFor(() => expect(container.querySelector("[data-paper-test-row]")).not.toBeNull());
    expect(container.querySelector("[data-paper-closed-stats]")).toBeNull();
  });
});
