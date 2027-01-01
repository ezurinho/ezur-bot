import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { GateInfo } from "../gate";
import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    journal: vi.fn(),
    trades: vi.fn(),
    autoMode: vi.fn(),
    setAutoMode: vi.fn(),
    brain: vi.fn(),
    health: vi.fn(),
    gate: vi.fn(),
    paperReplay: vi.fn(),
    paperGoal: vi.fn(),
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
import { GateCard } from "../components/GateCard";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { gateChip, gateLine, holdoutHeadline, holdoutLine, holdoutNote } from "../gate";

function gate(overrides: Partial<GateInfo> = {}): GateInfo {
  return {
    target_trades: 40,
    target_pf: 1.335,
    trades_done: 1,
    trades_left: 39,
    paper_profit_factor: 0,
    reached: false,
    pf_oos: 2.634,
    oos_trades: 223,
    holdout: {
      coins: ["ADA", "AVAX", "BNB", "DOGE", "DOT", "ETC", "LINK", "LTC", "NEAR"],
      window: { start: "2024-01-01", end: "2026-12-01", folds: ["2024", "2025", "2026"] },
      pf_oos: 1.197,
      trades: 341,
      net: 2413.97,
      max_drawdown_pct: 8.0,
      fees: 506.97,
      funding: 0.0,
      baseline_pf_oos: 1.174,
      verdict: "weak",
      reason: "out-of-sample profit factor 1.197 below 1.335",
    },
    verdict: "no real money: 1 of 40 paper trades closed",
    ...overrides,
  };
}

function snapshot(): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-24:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-24T00:00:00Z",
      close_ts: "2026-12-24T23:59:59Z",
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
  } as unknown as SnapshotData;
}

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  delete document.documentElement.dataset.theme;
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.brain.mockResolvedValue({});
  api.health.mockResolvedValue({});
  api.paperReplay.mockResolvedValue(null);
  api.paperGoal.mockResolvedValue(null);
  api.gate.mockResolvedValue(gate());
});

describe("round 0.40.0 gate and unseen-coin holdout helpers", () => {
  it("writes the gate line in plain words", () => {
    expect(gateChip(gate())).toBe("no real money");
    expect(gateChip(gate({ reached: true, trades_done: 40, paper_profit_factor: 1.52 }))).toBe(
      "paper gate passed",
    );
    expect(gateLine(gate())).toBe(
      "1 of 40 paper trades closed, 39 left to the gate. Paper profit factor 0.00 (need above 1.335). OOS profit factor 2.634 over 223 trades.",
    );
    expect(gateLine(gate({ paper_profit_factor: null }))).toContain("Paper profit factor none yet");
    expect(gateLine(gate({ pf_oos: null, oos_trades: null }))).toContain("OOS profit factor n/a.");
    expect(
      gateLine(gate({ reached: true, trades_done: 40, paper_profit_factor: 1.52, pf_oos: 2.1, oos_trades: 90 })),
    ).toBe("40 paper trades closed. Paper profit factor 1.52 is above 1.335. OOS profit factor 2.100 over 90 trades.");
  });

  it("writes the holdout headline, numbers and note", () => {
    const holdout = gate().holdout!;
    expect(holdoutHeadline(holdout)).toBe("Unseen-coin holdout: weak on 9 coins");
    expect(holdoutHeadline({ ...holdout, verdict: "confirmed" })).toBe(
      "Unseen-coin holdout: confirmed on 9 coins",
    );
    expect(holdoutLine(holdout)).toBe(
      "Profit factor 1.197 over 341 trades, net +2,413.97, max drawdown 8.0%, fees +506.97. Baseline 1.174. below the 1.335 bar.",
    );
    expect(holdoutLine({ ...holdout, verdict: "confirmed", net: -120 })).toContain("net -120.00");
    expect(holdoutLine({ ...holdout, max_drawdown_pct: null, baseline_pf_oos: null })).toContain(
      "max drawdown n/a",
    );
    expect(holdoutNote(holdout)).toContain("Coins: ADA, AVAX, BNB, DOGE, DOT, ETC, LINK, LTC, NEAR.");
    expect(holdoutNote(holdout)).toContain("Window: 2024-01-01 to 2026-12-01.");
    expect(holdoutNote(holdout)).toContain("out-of-sample profit factor 1.197 below 1.335.");
  });
});

describe("round 0.40.0 gate card", () => {
  it("shows the gate line and the weak holdout block", () => {
    const { container } = render(<GateCard gate={gate()} />);
    expect(container.querySelector("[data-gate-card]")).not.toBeNull();
    expect(container.querySelector("[data-gate-card]")?.getAttribute("data-gate-reached")).toBe("no");
    expect(screen.getByText("The real-money gate")).toBeTruthy();
    expect(container.querySelector("[data-gate-chip]")?.textContent).toBe("no real money");
    expect(container.querySelector("[data-gate-line]")?.textContent).toContain("1 of 40 paper trades closed");
    expect(container.querySelector("[data-gate-holdout]")?.getAttribute("data-gate-holdout-verdict")).toBe(
      "weak",
    );
    expect(container.querySelector("[data-gate-holdout-chip]")?.textContent).toBe(
      "Unseen-coin holdout: weak on 9 coins",
    );
    expect(container.querySelector("[data-gate-holdout-line]")?.textContent).toContain(
      "Profit factor 1.197 over 341 trades",
    );
    expect(container.querySelector("[data-gate-holdout-note]")?.textContent).toContain("Coins: ADA");
  });

  it("shows the confirmed holdout and the missing holdout message", () => {
    const confirmed = gate({ reached: true, trades_done: 40, paper_profit_factor: 1.6 });
    confirmed.holdout = { ...confirmed.holdout!, verdict: "confirmed" };
    const { container, rerender } = render(<GateCard gate={confirmed} />);
    expect(container.querySelector("[data-gate-card]")?.getAttribute("data-gate-reached")).toBe("yes");
    expect(container.querySelector("[data-gate-holdout]")?.getAttribute("data-gate-holdout-verdict")).toBe(
      "confirmed",
    );
    expect(container.querySelector("[data-gate-holdout-line]")?.textContent).toContain("above the 1.335 bar");
    rerender(<GateCard gate={gate({ holdout: null })} />);
    expect(container.querySelector("[data-gate-holdout]")).toBeNull();
    expect(container.querySelector("[data-gate-holdout-missing]")?.textContent).toContain(
      "No unseen-coin holdout saved yet",
    );
    rerender(<GateCard gate={null} />);
    expect(container.querySelector("[data-gate-card]")).toBeNull();
  });

  it("renders the gate card on the Simple home after the gate fetch resolves", async () => {
    render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleDashboard />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await waitFor(() => {
      expect(document.querySelector("[data-gate-card]")).not.toBeNull();
    });
    expect(api.gate).toHaveBeenCalled();
    expect(document.querySelector("[data-gate-holdout-line]")?.textContent).toContain(
      "Profit factor 1.197 over 341 trades",
    );
    expect(document.querySelector("[data-gate-holdout-chip]")?.textContent).toBe(
      "Unseen-coin holdout: weak on 9 coins",
    );
  });
});
