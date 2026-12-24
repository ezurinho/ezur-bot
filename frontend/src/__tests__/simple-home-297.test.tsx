import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { JournalEntry } from "../api";
import type { PaperGoalInfo, SnapshotData } from "../types";
import {
  homeWeekReview,
  homeWeekReviewBestLine,
  homeWeekReviewCostsLine,
  homeWeekReviewDaysLine,
  homeWeekReviewSummaryText,
  homeWeekReviewTagLine,
  weekWindow,
} from "../homeWeekReview";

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

function trade(
  id: number,
  pnl: number,
  closed: string,
  overrides: Record<string, unknown> = {},
) {
  const opened = new Date(Date.parse(closed) - 3_600_000).toISOString();
  return {
    id,
    symbol: "BTC",
    side: "long",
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
    exit_reason: pnl > 0 ? "target" : "stop",
    mode: "paper",
    ...overrides,
  };
}

function entry(tradeId: number, note: string, tags: string[]): JournalEntry {
  return { trade_id: tradeId, note, tags, updated_ts: new Date().toISOString() };
}

function mondayAt(hour: number): Date {
  const now = new Date();
  const monday = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const offset = (monday.getUTCDay() + 6) % 7;
  monday.setUTCDate(monday.getUTCDate() - offset);
  monday.setUTCHours(hour, 0, 0, 0);
  return monday;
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
});

describe("homeWeekReview: this week in one place", () => {
  const NOW = Date.parse("2026-12-24T12:00:00Z");

  it("counts only the trades closed from Monday to Sunday in UTC", () => {
    const win = weekWindow(NOW);
    expect(win.key).toBe("2026-12-21");
    expect(win.startLabel).toBe("Dec 21");
    expect(win.endLabel).toBe("Dec 27");
    const trades = [
      trade(1, 100, "2026-12-20T23:59:59Z"),
      trade(2, 50, "2026-12-21T00:00:00Z"),
      trade(3, -20, "2026-12-27T23:59:59Z"),
      trade(4, 500, "2026-12-28T00:00:00Z"),
    ];
    const review = homeWeekReview(trades, {}, NOW);
    expect(review.trades).toBe(2);
    expect(review.net).toBe(30);
    expect(review.wins).toBe(1);
    expect(review.losses).toBe(1);
  });

  it("adds up totals, average R, profit factor, best and worst trade, days and tags", () => {
    const trades = [
      trade(1, 180, "2026-12-21T01:00:00Z", { r_multiple: 3, fees: 1.5 }),
      trade(2, -35, "2026-12-21T02:00:00Z", { symbol: "ETH", side: "short", r_multiple: -0.5833, fees: 1.5 }),
      trade(3, -30, "2026-12-22T01:00:00Z", { r_multiple: -0.5, fees: 1.5 }),
      trade(4, 60, "2026-12-22T02:00:00Z", { symbol: "SOL", r_multiple: 1, fees: 1.5 }),
      trade(5, 500, "2026-12-20T12:00:00Z", { r_multiple: 5 }),
    ];
    const journal: Record<string, JournalEntry> = {
      "1": entry(1, "clean entry after the pullback", ["breakout", "plan"]),
      "2": entry(2, "entered too early", ["chop"]),
      "4": entry(4, "waited for the signal", ["plan"]),
    };
    const review = homeWeekReview(trades, journal, NOW);
    expect(review.trades).toBe(4);
    expect(review.wins).toBe(2);
    expect(review.losses).toBe(2);
    expect(review.flats).toBe(0);
    expect(review.net).toBe(175);
    expect(review.grossProfit).toBe(240);
    expect(review.grossLoss).toBe(65);
    expect(review.profitFactor).toBeCloseTo(240 / 65, 6);
    expect(review.avgR).toBeCloseTo((3 - 0.5833 - 0.5 + 1) / 4, 6);
    expect(review.best?.id).toBe("1");
    expect(review.worst?.id).toBe("2");
    expect(review.greenDays).toBe(2);
    expect(review.redDays).toBe(0);
    expect(review.fees).toBe(6);
    expect(review.funding).toBe(0);
    expect(review.costs).toBe(6);
    expect(review.tagged).toBe(3);
    expect(review.untagged).toBe(1);
    expect(review.tags.map((row) => row.tag)).toEqual(["plan", "breakout", "chop"]);
    expect(review.tags[0]).toMatchObject({ tag: "plan", trades: 2, net: 240 });
    expect(review.tags[1]).toMatchObject({ tag: "breakout", trades: 1, net: 180 });
    expect(review.tags[2]).toMatchObject({ tag: "chop", trades: 1, net: -35 });

    expect(homeWeekReviewBestLine(review)).toBe(
      "Best trade: BTC +180 (+3.00R). Worst trade: ETH -35 (-0.58R).",
    );
    expect(homeWeekReviewTagLine(review)).toBe(
      "By tag: plan 2 trades +240 · breakout 1 trade +180 · chop 1 trade -35. 1 trade has no tag.",
    );
    expect(homeWeekReviewDaysLine(review)).toBe("2 green days, 0 red days this week.");
    expect(homeWeekReviewCostsLine(review)).toBe("Fees and funding took 6 this week.");
  });

  it("says no losses yet without a losing trade and handles one trade", () => {
    const one = homeWeekReview([trade(1, 60, "2026-12-21T01:00:00Z", { r_multiple: 1 })], {}, NOW);
    expect(one.profitFactor).toBeNull();
    expect(one.grossLoss).toBe(0);
    expect(homeWeekReviewBestLine(one)).toBe("Only trade this week: BTC +60 (+1.00R).");
    expect(homeWeekReviewTagLine(one)).toBeNull();
    expect(homeWeekReviewDaysLine(one)).toBe("1 green day, 0 red days this week.");
    expect(homeWeekReviewCostsLine(one)).toBe("Fees and funding took 2 this week.");
    expect(homeWeekReviewSummaryText(one)).toBe(
      [
        "ezur bot week in review (Dec 21 to Dec 27)",
        "Trades: 1 (1 won, 0 lost)",
        "Net +60.00 · average +1.00R · no losses yet",
        "Only trade: BTC +60.00 (+1.00R)",
        "Fees and funding took 1.50",
        "1 green day, 0 red days",
        "A week is a small sample: a hint, not a verdict. Paper money only.",
      ].join("\n"),
    );
  });

  it("says when the week has no closed trades yet", () => {
    const empty = homeWeekReview([], {}, NOW);
    expect(empty.trades).toBe(0);
    expect(empty.best).toBeNull();
    expect(empty.worst).toBeNull();
    expect(empty.profitFactor).toBeNull();
    expect(empty.avgR).toBeNull();
    expect(homeWeekReviewBestLine(empty)).toBeNull();
    expect(homeWeekReviewTagLine(empty)).toBeNull();
    expect(homeWeekReviewDaysLine(empty)).toBeNull();
    expect(homeWeekReviewCostsLine(empty)).toBeNull();
    expect(homeWeekReviewSummaryText(empty)).toBe(
      [
        "ezur bot week in review (Dec 21 to Dec 27)",
        "No trades closed this week yet.",
        "A week is a small sample: a hint, not a verdict. Paper money only.",
      ].join("\n"),
    );
  });

  it("writes the full week summary as plain text", () => {
    const trades = [
      trade(1, 180, "2026-12-21T01:00:00Z", { r_multiple: 3, fees: 1.5 }),
      trade(2, -35, "2026-12-21T02:00:00Z", { symbol: "ETH", side: "short", r_multiple: -0.5833, fees: 1.5 }),
      trade(3, -30, "2026-12-22T01:00:00Z", { r_multiple: -0.5, fees: 1.5 }),
      trade(4, 60, "2026-12-22T02:00:00Z", { symbol: "SOL", r_multiple: 1, fees: 1.5 }),
    ];
    const journal: Record<string, JournalEntry> = {
      "1": entry(1, "clean entry after the pullback", ["breakout", "plan"]),
      "2": entry(2, "entered too early", ["chop"]),
      "4": entry(4, "waited for the signal", ["plan"]),
    };
    expect(homeWeekReviewSummaryText(homeWeekReview(trades, journal, NOW))).toBe(
      [
        "ezur bot week in review (Dec 21 to Dec 27)",
        "Trades: 4 (2 won, 2 lost)",
        "Net +175.00 · average +0.73R · profit factor 3.69",
        "Best trade: BTC +180.00 (+3.00R)",
        "Worst trade: ETH -35.00 (-0.58R)",
        "By tag: plan 2 trades +240.00 · breakout 1 trade +180.00 · chop 1 trade -35.00 · 1 trade with no tag",
        "Fees and funding took 6.00",
        "2 green days, 0 red days",
        "A week is a small sample: a hint, not a verdict. Paper money only.",
      ].join("\n"),
    );
  });
});

describe("this week in review on the Simple home", () => {
  it("shows the week totals, best and worst trade, tags, days and fees", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    const monday = mondayAt(1);
    const tuesday = new Date(monday.getTime() + 86_400_000);
    api.trades.mockResolvedValue([
      trade(1, 180, monday.toISOString(), { r_multiple: 3 }),
      trade(2, -35, new Date(monday.getTime() + 3_600_000).toISOString(), {
        symbol: "ETH",
        side: "short",
        r_multiple: -0.5833,
      }),
      trade(3, -30, tuesday.toISOString(), { r_multiple: -0.5 }),
      trade(4, 60, new Date(tuesday.getTime() + 3_600_000).toISOString(), {
        symbol: "SOL",
        r_multiple: 1,
      }),
      trade(5, 500, new Date(monday.getTime() - 86_400_000).toISOString(), { r_multiple: 5 }),
    ]);
    api.journal.mockResolvedValue({
      entries: {
        "1": entry(1, "clean entry after the pullback", ["breakout", "plan"]),
        "2": entry(2, "entered too early", ["chop"]),
        "4": entry(4, "waited for the signal", ["plan"]),
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const win = weekWindow(Date.now());
    const card = container.querySelector("[data-week-review]") as HTMLElement;
    expect(card).not.toBeNull();
    expect(container.querySelector("[data-week-review-range]")?.textContent).toBe(
      `Week of ${win.startLabel} to ${win.endLabel}`,
    );
    expect(container.querySelector("[data-week-review-trades]")?.textContent).toContain("4");
    expect(container.querySelector("[data-week-review-trades]")?.textContent).toContain("2 won · 2 lost");
    expect(container.querySelector("[data-week-review-net]")?.textContent).toContain("+175");
    expect(container.querySelector("[data-week-review-net]")?.textContent).toContain("Average +0.73R");
    expect(container.querySelector("[data-week-review-pf]")?.textContent).toContain("3.69");
    expect(container.querySelector("[data-week-review-pf]")?.textContent).toContain(
      "made 240 · lost 65",
    );
    expect(container.querySelector("[data-week-review-best]")?.textContent).toBe(
      "Best trade: BTC +180 (+3.00R). Worst trade: ETH -35 (-0.58R).",
    );
    expect(container.querySelector("[data-week-review-tags]")?.textContent).toBe(
      "By tag: plan 2 trades +240 · breakout 1 trade +180 · chop 1 trade -35. 1 trade has no tag.",
    );
    expect(container.querySelector("[data-week-review-days]")?.textContent).toBe(
      "2 green days, 0 red days this week.",
    );
    expect(container.querySelector("[data-week-review-costs]")?.textContent).toBe(
      "Fees and funding took 6 this week.",
    );
    expect(container.querySelector("[data-week-review-note]")?.textContent).toBe(
      "A week is a small sample: a hint, not a verdict. Paper money only.",
    );

    const copy = container.querySelector("[data-week-copy]") as HTMLButtonElement;
    expect(copy).not.toBeNull();
    expect(copy.textContent).toBe("copy week summary");
    fireEvent.click(copy);
    const clipboard = navigator.clipboard.writeText as ReturnType<typeof vi.fn>;
    await waitFor(() => expect(clipboard).toHaveBeenCalledTimes(1));
    const copied = String(clipboard.mock.calls[0][0]);
    expect(copied).toContain("ezur bot week in review");
    expect(copied).toContain("Trades: 4 (2 won, 2 lost)");
    expect(copied).toContain("Net +175.00 · average +0.73R · profit factor 3.69");
    expect(copied).toContain("Best trade: BTC +180.00 (+3.00R)");
    expect(copied).toContain("Worst trade: ETH -35.00 (-0.58R)");
    expect(copied).toContain("By tag: plan 2 trades +240.00");
    expect(copied).toContain("Fees and funding took 6.00");
    expect(copied).toContain("A week is a small sample: a hint, not a verdict. Paper money only.");
    await waitFor(() =>
      expect(container.querySelector("[data-week-copy-note]")?.textContent).toBe("summary copied"),
    );

    const row = container.querySelector('[data-glossary-row="week-review"]');
    expect(row?.querySelector("dt")?.textContent).toBe("Week review");
    expect(row?.querySelector("dd")?.textContent).toContain("Monday to Sunday");
  });

  it("says when the week has no closed trades yet and hides the copy button", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([
      trade(1, 500, new Date(mondayAt(1).getTime() - 86_400_000).toISOString(), { r_multiple: 5 }),
    ]);
    const { container } = view();
    await screen.findByText("recent closes");
    expect(container.querySelector("[data-week-review-empty]")?.textContent).toBe(
      "No trades closed this week yet. The review fills in as trades close.",
    );
    expect(container.querySelector("[data-week-copy]")).toBeNull();
    expect(container.querySelector("[data-week-review-trades]")).toBeNull();
  });

  it("says when the clipboard is not available or the copy fails", async () => {
    store.snapshot = snapshot({ paper_goal: RENDER_SEED });
    api.trades.mockResolvedValue([trade(1, 60, mondayAt(1).toISOString(), { r_multiple: 1 })]);
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: undefined });
    const { container } = view();
    await screen.findByText("recent closes");
    fireEvent.click(container.querySelector("[data-week-copy]") as HTMLElement);
    await waitFor(() =>
      expect(container.querySelector("[data-week-copy-note]")?.textContent).toBe(
        "clipboard not available",
      ),
    );

    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockRejectedValue(new Error("boom")) },
    });
    fireEvent.click(container.querySelector("[data-week-copy]") as HTMLElement);
    await waitFor(() =>
      expect(container.querySelector("[data-week-copy-note]")?.textContent).toBe("could not copy"),
    );
  });
});
