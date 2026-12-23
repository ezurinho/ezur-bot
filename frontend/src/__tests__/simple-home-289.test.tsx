import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, SnapshotData } from "../types";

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
import {
  DEFAULT_PAPER_GOAL,
  paperGoalDependenceLine,
  paperGoalPfCurve,
  paperGoalPfCurveNote,
} from "../paperGoal";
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
        max_drawdown_pct: 20,
        max_concurrent_positions: 4,
        max_open_risk_pct: 6,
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

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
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

describe("profit dependence", () => {
  it("says what the profit factor would be without the best trades", () => {
    const carried = goal({
      trades: 6,
      profit_factor: 2.83,
      pf_without_best: 1.17,
      pf_without_top3: 0.85,
    });
    expect(paperGoalDependenceLine(carried)).toBe(
      "Without the best trade, profit factor would be 1.17 (now 2.83). Without the 3 best trades, 0.85. A few big trades carry the test.",
    );
    const one = goal({
      trades: 5,
      profit_factor: 2.5,
      pf_without_best: 0,
      pf_without_top3: 0,
    });
    expect(paperGoalDependenceLine(one)).toBe(
      "Without the best trade, profit factor would be 0.00 (now 2.50). Without the 3 best trades, 0.00. One trade carries the test.",
    );
    const steady = goal({
      trades: 10,
      profit_factor: 1.8,
      pf_without_best: 1.4,
      pf_without_top3: 1.1,
    });
    expect(paperGoalDependenceLine(steady)).toBe(
      "Without the best trade, profit factor would be 1.40 (now 1.80). Without the 3 best trades, 1.10.",
    );
    const two = goal({
      trades: 2,
      profit_factor: 2,
      pf_without_best: 0,
      pf_without_top3: null,
    });
    expect(paperGoalDependenceLine(two)).toBe(
      "Without the best trade, profit factor would be 0.00 (now 2.00). One trade carries the test.",
    );
  });

  it("stays hidden without trades, without losses or without the fields", () => {
    expect(paperGoalDependenceLine(goal())).toBeNull();
    expect(
      paperGoalDependenceLine(goal({ trades: 1, profit_factor: 2, pf_without_best: 0 })),
    ).toBeNull();
    expect(
      paperGoalDependenceLine(goal({ trades: 4, profit_factor: null, pf_without_best: null })),
    ).toBeNull();
    expect(
      paperGoalDependenceLine(goal({ trades: 4, profit_factor: 1.8, pf_without_best: null })),
    ).toBeNull();
  });
});

describe("profit factor after each trade", () => {
  it("draws the curve and keeps the target line inside the box", () => {
    const curve = paperGoalPfCurve(
      goal({
        cumulative_pf: [
          { trade: 1, pf: null },
          { trade: 2, pf: 2 },
          { trade: 3, pf: 1.5 },
          { trade: 4, pf: 1.8 },
        ],
      }),
    );
    expect(curve).not.toBeNull();
    expect(curve?.points).toBe(3);
    expect(curve?.lastPf).toBe(1.8);
    expect(curve?.maxPf).toBe(2);
    expect(curve?.d.startsWith("M")).toBe(true);
    expect(curve?.area.endsWith("Z")).toBe(true);
    expect(curve?.lastX).toBe(640);
    expect(curve?.oneY).toBeGreaterThanOrEqual(6);
    expect(curve?.oneY).toBeLessThanOrEqual(50);
    expect(curve?.targetY).toBeGreaterThanOrEqual(6);
    expect(curve?.targetY).toBeLessThanOrEqual(50);
    expect(curve?.targetY).toBeLessThan(curve?.oneY as number);
    const low = paperGoalPfCurve(
      goal({
        cumulative_pf: [
          { trade: 1, pf: 0.5 },
          { trade: 2, pf: 0.8 },
        ],
      }),
    );
    expect(low?.maxPf).toBe(0.8);
    expect(low?.targetY).toBeGreaterThanOrEqual(6);
    expect(low?.targetY).toBeLessThanOrEqual(50);
  });

  it("needs two points with a profit factor and names the dashed lines", () => {
    expect(paperGoalPfCurve(goal())).toBeNull();
    expect(paperGoalPfCurve(goal({ cumulative_pf: [{ trade: 1, pf: 2 }] }))).toBeNull();
    expect(
      paperGoalPfCurve(
        goal({
          cumulative_pf: [
            { trade: 1, pf: null },
            { trade: 2, pf: null },
          ],
        }),
      ),
    ).toBeNull();
    expect(paperGoalPfCurveNote(goal())).toBe("Dashed lines: 1.00 break-even and 1.335 target.");
  });
});

describe("Simple home 0.2.89: does one trade carry the test", () => {
  it("shows the dependence line and the profit factor strip in the paper test card", async () => {
    store.snapshot = snapshot({
      paper_goal: goal({
        trades: 4,
        wins: 3,
        losses: 1,
        profit_factor: 1.8,
        has_losses: true,
        has_wins: true,
        win_rate: 0.75,
        net: 200,
        trades_to_go: 36,
        progress_pct: 10,
        pf_without_best: 1.2,
        pf_without_top3: null,
        net_without_best: 100,
        net_without_top3: 0,
        cumulative_pf: [
          { trade: 1, pf: null },
          { trade: 2, pf: 2.5 },
          { trade: 3, pf: 1.6 },
          { trade: 4, pf: 1.8 },
        ],
        on_track: true,
        status: "on_track",
      }),
    });
    const { container } = view();
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-paper-goal]") as HTMLElement;
    expect(card.querySelector("[data-paper-goal-dependence]")?.textContent).toBe(
      "Without the best trade, profit factor would be 1.20 (now 1.80).",
    );
    const strip = card.querySelector("[data-paper-goal-pfcurve]") as HTMLElement;
    expect(strip).not.toBeNull();
    expect(strip.getAttribute("data-pfcurve-points")).toBe("3");
    expect(strip.getAttribute("data-pfcurve-last")).toBe("1.80");
    expect(strip.getAttribute("data-pfcurve-max")).toBe("2.50");
    expect(strip.querySelector("[data-paper-goal-pfcurve-note]")?.textContent).toBe(
      "Dashed lines: 1.00 break-even and 1.335 target.",
    );
    const row = container.querySelector('[data-glossary-row="profit-dependence"]') as HTMLElement;
    expect(row).not.toBeNull();
    expect(row.textContent).toContain("Profit dependence");
    expect(row.textContent).toContain("3 best trades");
  });
});
