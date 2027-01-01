import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperEvent, PaperGoalInfo, ResearchInfo, SnapshotData } from "../types";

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
import { ToastProvider, useToast } from "../toast";
import { DEFAULT_PAPER_GOAL } from "../paperGoal";
import {
  paperGoalCloseExpectation,
  paperGoalExpectedClose,
  paperGoalSummaryLine,
} from "../paperGoal";
import { newPaperEvents, paperEventKey, paperEventLine, paperEventNotice } from "../paperLog";
import { researchClosest, researchHeadline } from "../research";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { useEngineNotices } from "../useEngineNotices";

const NOW = Date.parse("2026-12-25T12:00:00Z");

const EMPTY_GOAL: PaperGoalInfo = {
  ...DEFAULT_PAPER_GOAL,
  trades: 0,
  trades_to_go: 40,
  progress_pct: 0,
  status: "empty",
};

const OPENED: PaperEvent = {
  kind: "opened",
  ts: "2026-12-25T08:00:00+00:00",
  symbol: "BTC",
  side: "long",
  units: 8,
  price: 47525.41,
  stop_price: 46000,
  target_price: 49000,
  pnl_net: null,
  r_multiple: null,
  exit_reason: null,
};

const CLOSED: PaperEvent = {
  kind: "closed",
  ts: "2026-12-25T10:00:00+00:00",
  symbol: "BTC",
  side: "long",
  units: 8,
  price: 48000,
  stop_price: null,
  target_price: null,
  pnl_net: 57.5,
  r_multiple: 1.2,
  exit_reason: "target",
};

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

const FROZEN_NOW = new Date("2026-12-25T12:00:00Z");

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(FROZEN_NOW);
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot({ paper_goal: EMPTY_GOAL });
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.excursions.mockResolvedValue(undefined);
  api.saveJournal.mockResolvedValue(undefined);
  api.clearJournal.mockResolvedValue(undefined);
  api.tradeReplay.mockResolvedValue(undefined);
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({
    forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
  });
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

describe("paper goal close date", () => {
  it("projects the close date from the backtest pace while the test waits", () => {
    expect(paperGoalExpectedClose(EMPTY_GOAL, NOW)).toBe("Apr 14, 2027");
    expect(paperGoalCloseExpectation(EMPTY_GOAL, NOW)).toBe(
      "At the backtest pace (about 2.5 trades a week), the test closes around Apr 14, 2027.",
    );
    expect(paperGoalSummaryLine(EMPTY_GOAL, NOW)).toBe(
      "0 of 40 trades · PF — · 40 trades to go · expected to close around Apr 14, 2027",
    );
  });

  it("uses the measured pace once trades are in", () => {
    const goal: PaperGoalInfo = {
      ...EMPTY_GOAL,
      trades: 10,
      trades_to_go: 30,
      profit_factor: 1.8,
      trades_per_day: 0.1,
      eta_days: 300,
      eta_date: "2027-10-21",
      status: "on_track",
    };
    expect(paperGoalExpectedClose(goal, NOW)).toBe("Oct 21, 2027");
    expect(paperGoalCloseExpectation(goal, NOW)).toBe("At this pace, the test closes around Oct 21, 2027.");
    expect(paperGoalSummaryLine(goal, NOW)).toBe(
      "10 of 40 trades · PF 1.80 · 30 trades to go · expected to close around Oct 21, 2027",
    );
  });

  it("says today when the date is today and stops once the test is full", () => {
    const today = new Date(NOW).toISOString().slice(0, 10);
    const goal: PaperGoalInfo = {
      ...EMPTY_GOAL,
      trades: 39,
      trades_to_go: 1,
      trades_per_day: 1,
      eta_days: 0,
      eta_date: today,
      status: "on_track",
    };
    expect(paperGoalCloseExpectation(goal, NOW)).toBe("At this pace, the test closes today.");
    expect(paperGoalSummaryLine(goal, NOW)).toBe(
      "39 of 40 trades · PF — · 1 trade to go · expected to close today",
    );
    const done: PaperGoalInfo = { ...EMPTY_GOAL, trades: 40, trades_to_go: 0, reached: true, status: "passed" };
    expect(paperGoalExpectedClose(done, NOW)).toBeNull();
    expect(paperGoalCloseExpectation(done, NOW)).toBeNull();
    expect(paperGoalSummaryLine(done, NOW)).toBe("40 of 40 trades · PF — · test passed");
  });
});

describe("paper event lines and notices", () => {
  it("writes one plain line for an open and a close", () => {
    expect(paperEventLine(OPENED)).toBe("BTC buy opened at 47,525.41");
    expect(paperEventLine(CLOSED)).toBe("BTC buy closed at 48,000.00, +57.50, +1.20R");
    expect(paperEventLine({ ...CLOSED, symbol: "ETH", side: "short", pnl_net: -30, r_multiple: -0.5 })).toBe(
      "ETH sell closed at 48,000.00, -30.00, -0.50R",
    );
  });

  it("builds the open toast with entry, stop and target", () => {
    const notice = paperEventNotice(OPENED);
    expect(notice.title).toBe("Paper trade opened: BTC buy");
    expect(notice.detail).toBe("Entry 47,525.41 · stop 46,000.00 · target 49,000.00. Paper money only.");
    expect(notice.tone).toBe("info");
    expect(notice.ttl).toBe(8000);
  });

  it("builds the close toast with the result and the R multiple", () => {
    const win = paperEventNotice(CLOSED);
    expect(win.title).toBe("Paper trade closed: BTC buy +57.50");
    expect(win.detail).toBe("+1.20R · The result is in Home and History.");
    expect(win.tone).toBe("good");
    const loss = paperEventNotice({ ...CLOSED, symbol: "ETH", side: "short", pnl_net: -30, r_multiple: -0.5 });
    expect(loss.title).toBe("Paper trade closed: ETH sell -30.00");
    expect(loss.detail).toBe("-0.50R · The result is in Home and History.");
    expect(loss.tone).toBe("info");
  });

  it("returns only the events that were not seen yet", () => {
    expect(newPaperEvents(null, [OPENED])).toBeNull();
    expect(newPaperEvents(new Set(), undefined)).toBeNull();
    const seen = new Set([paperEventKey(OPENED)]);
    expect(newPaperEvents(seen, [OPENED, CLOSED])?.map(paperEventKey)).toEqual([paperEventKey(CLOSED)]);
    expect(newPaperEvents(new Set([paperEventKey(OPENED), paperEventKey(CLOSED)]), [OPENED, CLOSED])).toEqual([]);
  });
});

function NoticeHarness({
  snap,
  onOpenHistory = () => undefined,
}: {
  snap: SnapshotData;
  onOpenHistory?: () => void;
}) {
  const { push } = useToast();
  useEngineNotices(snap, "open", Date.now(), Date.now(), push, onOpenHistory);
  return null;
}

describe("paper trade toasts", () => {
  it("fires on a new open and on a new close, never on the first snapshot", () => {
    const onOpenHistory = vi.fn();
    const view = render(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [] })} onOpenHistory={onOpenHistory} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
    view.rerender(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [OPENED] })} onOpenHistory={onOpenHistory} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")?.textContent).toContain("Paper trade opened: BTC buy");
    expect(view.container.querySelector("[data-toast]")?.textContent).toContain(
      "Entry 47,525.41 · stop 46,000.00 · target 49,000.00. Paper money only.",
    );
    view.rerender(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [CLOSED, OPENED] })} onOpenHistory={onOpenHistory} />
      </ToastProvider>,
    );
    const texts = Array.from(view.container.querySelectorAll("[data-toast]")).map((node) => node.textContent ?? "");
    expect(texts.some((text) => text.includes("Paper trade closed: BTC buy +57.50"))).toBe(true);
    const action = view.container.querySelector("[data-toast-action]") as HTMLButtonElement;
    expect(action.textContent).toBe("open History");
    fireEvent.click(action);
    expect(onOpenHistory).toHaveBeenCalledTimes(1);
  });

  it("does not toast the same event twice", () => {
    const view = render(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [OPENED] })} />
      </ToastProvider>,
    );
    expect(view.container.querySelector("[data-toast]")).toBeNull();
    view.rerender(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [CLOSED, OPENED] })} />
      </ToastProvider>,
    );
    expect(view.container.querySelectorAll("[data-toast]").length).toBe(1);
    view.rerender(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [CLOSED, OPENED] })} />
      </ToastProvider>,
    );
    expect(view.container.querySelectorAll("[data-toast]").length).toBe(1);
  });

  it("keeps the plain count toast when the server sends no paper events", async () => {
    const view = render(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ risk: { ...snapshot().risk, daily_trades: 0 } })} />
      </ToastProvider>,
    );
    view.rerender(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ risk: { ...snapshot().risk, daily_trades: 1 } })} />
      </ToastProvider>,
    );
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("A trade was closed"));
  });

  it("skips the plain count toast when paper events already carry the close", async () => {
    const view = render(
      <ToastProvider>
        <NoticeHarness snap={snapshot({ paper_events: [], risk: { ...snapshot().risk, daily_trades: 0 } })} />
      </ToastProvider>,
    );
    view.rerender(
      <ToastProvider>
        <NoticeHarness
          snap={snapshot({ paper_events: [CLOSED], risk: { ...snapshot().risk, daily_trades: 1 } })}
        />
      </ToastProvider>,
    );
    expect(view.container.querySelectorAll("[data-toast]").length).toBe(1);
    expect(view.container.querySelector("[data-toast]")?.textContent).toContain("Paper trade closed: BTC buy +57.50");
    expect(api.trades).not.toHaveBeenCalled();
  });
});

describe("home paper card 0.7.0", () => {
  it("shows the summary line, the close date and the recent paper trades", () => {
    const goal: PaperGoalInfo = {
      ...EMPTY_GOAL,
      trades: 10,
      trades_to_go: 30,
      profit_factor: 1.8,
      trades_per_day: 0.1,
      eta_days: 300,
      eta_date: "2027-10-21",
      status: "on_track",
    };
    store.snapshot = snapshot({ paper_goal: goal, paper_events: [CLOSED, OPENED] });
    view();
    expect(document.querySelector("[data-paper-goal-summary]")?.textContent).toBe(
      "10 of 40 trades · PF 1.80 · 30 trades to go · expected to close around Oct 21, 2027",
    );
    expect(document.querySelector("[data-paper-goal-close]")?.textContent).toBe(
      "At this pace, the test closes around Oct 21, 2027.",
    );
    const rows = Array.from(document.querySelectorAll("[data-paper-event]"));
    expect(rows.map((row) => row.getAttribute("data-paper-event"))).toEqual(["closed", "opened"]);
    expect(rows[0]?.textContent).toContain("BTC buy closed at 48,000.00, +57.50, +1.20R");
    expect(rows[1]?.textContent).toContain("BTC buy opened at 47,525.41");
    expect(document.querySelector("[data-paper-log-empty]")).toBeNull();
  });

  it("shows the empty log line before any paper trade", () => {
    store.snapshot = snapshot({ paper_goal: EMPTY_GOAL, paper_events: [] });
    view();
    expect(document.querySelector("[data-paper-log-empty]")?.textContent).toBe(
      "No paper trades opened or closed yet. Opens and closes show here as they happen.",
    );
    expect(document.querySelector("[data-paper-goal-close]")?.textContent).toBe(
      "At the backtest pace (about 2.5 trades a week), the test closes around Apr 14, 2027.",
    );
  });
});

function research(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.7.0",
    hypotheses: { rules: 0, strategy: 0, proposals: 2 },
    labels: { rules: "coin rules", strategy: "strategy variants", proposals: "agent proposals" },
    tested: 2,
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
      { name: "Skip Monday entries", passes: false, cagr7: 57.2, why: "7-year CAGR 57.20% not above 58.13%" },
      { name: "Market breadth floor 30%", passes: false, cagr7: 55.4, why: "7-year CAGR 55.40% not above 58.13%" },
    ],
    ...overrides,
  };
}

describe("research 0.7.0 card", () => {
  it("names the agent proposals in the headline", () => {
    expect(researchHeadline(research())).toBe(
      "Tested 2 ideas: 2 agent proposals. None passed every bar, so the rules stay the same.",
    );
  });

  it("lists the closest agent proposals", () => {
    const rows = researchClosest(research(), 2);
    expect(rows.map((row) => row.name)).toEqual(["Skip Monday entries", "Market breadth floor 30%"]);
    expect(rows[0].text).toBe("CAGR 57.20% — 7-year CAGR 57.20% not above 58.13%");
  });
});
