import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import appSource from "../App.tsx?raw";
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
    excursions: vi.fn(),
    saveJournal: vi.fn(),
    clearJournal: vi.fn(),
    tradeReplay: vi.fn(),
    update: vi.fn(),
    config: vi.fn(),
    autostart: vi.fn(),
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
import { TopBar } from "../components/TopBar";
import { Sidebar, SIMPLE_VIEWS, VIEWS } from "../components/Sidebar";
import { AutoTrading } from "../pages/AutoTrading";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
}

function trade(id: number, pnl: number, closed: string, overrides: Record<string, unknown> = {}) {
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

const PAPER_SEED = goal({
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
  avg_hold_hours: 4,
  avg_win_hold_hours: 4,
  avg_loss_hold_hours: 4,
  max_drawdown: 155,
  longest_loss_streak: 5,
  longest_loss_streak_pnl: -155,
  longest_win_streak: 1,
  longest_win_streak_pnl: 180,
  recovery_factor: 1.29,
  trades_per_day: 12,
  eta_days: 3,
  r_std: 1.1,
  t_stat: 0.76,
  t_trades_needed: 83,
  pf_without_best: 1.08,
  pf_without_top3: 0.24,
  net_without_best: 20,
  net_without_top3: -40,
  days: 1,
  cumulative_pf: [
    { trade: 1, pf: null },
    { trade: 2, pf: 1.2 },
    { trade: 3, pf: 1.8 },
    { trade: 4, pf: 2.1 },
  ],
});

function seedHome() {
  store.snapshot = snapshot({ paper_goal: PAPER_SEED });
  api.trades.mockResolvedValue([
    trade(1, 180, "2026-12-23T04:00:00Z", { r_multiple: 3 }),
    trade(2, -35, "2026-12-23T08:00:00Z", { symbol: "ETH", side: "short", r_multiple: -0.58 }),
    trade(3, 60, "2026-12-23T12:00:00Z", { symbol: "SOL", r_multiple: 1 }),
    trade(4, 120, "2026-03-10T04:00:00Z", { r_multiple: 2 }),
    trade(5, -40, "2026-05-11T04:00:00Z", { symbol: "ETH", r_multiple: -0.67 }),
  ]);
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

const FROZEN_NOW = new Date("2026-12-23T12:00:00Z");

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(FROZEN_NOW);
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
  api.autoMode.mockResolvedValue({ mode: "manual", live: false, changes: [], risk_now: null });
  api.brain.mockResolvedValue({
    preset: null,
    risk_now: null,
    auto_mode: "manual",
    auto_changes: [],
    forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
  });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
  api.update.mockResolvedValue(null);
  api.config.mockResolvedValue({ risk: { risk_per_trade_pct: 1, max_daily_loss_pct: 3, max_trades_per_day: 3 } });
  api.autostart.mockResolvedValue({ supported: true, enabled: true });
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

describe("one name for the two modes: Simple and Advanced", () => {
  it("the top bar switch says Simple and Advanced, never Essential", () => {
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <TopBar snapshot={snapshot()} connection="open" onOpenPalette={() => undefined} />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    const simple = container.querySelector('[data-mode-option="simple"]') as HTMLElement;
    const advanced = container.querySelector('[data-mode-option="advanced"]') as HTMLElement;
    expect(simple.textContent).toBe("Simple");
    expect(advanced.textContent).toBe("Advanced");
    expect(container.textContent).not.toMatch(/Essential/);
  });

  it("the sidebar calls the light mode simple and the full mode console", () => {
    const { container, rerender } = render(
      <Sidebar active="home" onSelect={() => undefined} simple />,
    );
    expect(container.querySelector(".sidebar-title")?.textContent).toBe("simple");
    expect(container.querySelector(".sidebar-foot")?.textContent).toContain("simple mode");
    expect(container.querySelector(".sidebar-foot")?.textContent).not.toMatch(/essential/i);
    rerender(<Sidebar active="home" onSelect={() => undefined} />);
    expect(container.querySelector(".sidebar-title")?.textContent).toBe("console");
    expect(SIMPLE_VIEWS.map((item) => item.label)).toEqual(["Start", "Paper test", "Record", "Settings"]);
    expect(VIEWS.map((item) => item.label)).toContain("Auto Trading");
  });

  it("the Auto Trading page uses Summary and Full so it does not clash with the mode switch", async () => {
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <AutoTrading />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-view]")).not.toBeNull());
    const summary = container.querySelector('[data-auto-view="simple"]') as HTMLElement;
    const full = container.querySelector('[data-auto-view="advanced"]') as HTMLElement;
    expect(summary.textContent).toBe("Summary");
    expect(full.textContent).toBe("Full");
    expect(container.textContent).toContain("Switch to Full for every number and change.");
    expect(container.querySelector("h2")?.className).toContain("page-title");
  });

  it("the shell copy has no broken toast title and no Basic mode", () => {
    expect(appSource).not.toContain("Unable To");
    expect(appSource).toContain("Could not ${action} the engine");
    expect(appSource).not.toContain("Switch to Basic mode");
    expect(appSource).toContain("Switch to Simple mode");
  });
});

describe("the simple home keeps the long lists one click away", () => {
  it("the paper test card folds its extra numbers into a closed details block", async () => {
    seedHome();
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleDashboard />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await screen.findByText("recent closes");
    const more = container.querySelector("[data-paper-goal-more]") as HTMLDetailsElement;
    expect(more).not.toBeNull();
    expect(more.tagName).toBe("DETAILS");
    expect(more.open).toBe(false);
    expect(more.querySelector("summary")?.textContent).toBe("More about the test numbers");
    expect(more.querySelector("[data-paper-goal-tstat]")).not.toBeNull();
    expect(more.querySelector("[data-paper-goal-hold]")).not.toBeNull();
    expect(more.querySelector("[data-paper-goal-pfcurve]")).not.toBeNull();
    expect(more.querySelector("[data-paper-goal-vs]")).not.toBeNull();
    const edge = container.querySelector("[data-paper-goal-edge]") as HTMLElement;
    expect(edge.querySelector("[data-paper-goal-edge-line]")).not.toBeNull();
    expect(edge.querySelector("[data-paper-goal-need]")).not.toBeNull();
    expect(edge.querySelector("[data-paper-goal-expectancy]")).not.toBeNull();
    expect(edge.querySelector("[data-paper-goal-tstat]")).toBeNull();
  });

  it("the glossary folds its 22 rows into a closed details block", async () => {
    seedHome();
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleDashboard />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await screen.findByText("recent closes");
    const card = container.querySelector("[data-glossary]") as HTMLElement;
    const more = card.querySelector("[data-glossary-more]") as HTMLDetailsElement;
    expect(more).not.toBeNull();
    expect(more.tagName).toBe("DETAILS");
    expect(more.open).toBe(false);
    expect(more.querySelector("summary")?.textContent).toBe("Open the word list");
    expect(more.querySelectorAll("[data-glossary-row]").length).toBe(22);
    expect(more.querySelector('[data-glossary-row="week-review"]')).not.toBeNull();
  });

  it("the what worked card folds its extra lines into a closed details block", async () => {
    seedHome();
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleDashboard />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await screen.findByText("recent closes");
    const more = container.querySelector("[data-what-works-more]") as HTMLDetailsElement;
    expect(more).not.toBeNull();
    expect(more.tagName).toBe("DETAILS");
    expect(more.open).toBe(false);
    expect(more.querySelector("summary")?.textContent).toBe("More about this year");
  });
});

describe("the daylight theme keeps text readable", () => {
  function luminance(hex: string): number {
    const value = hex.replace("#", "");
    const channels = [0, 2, 4].map((index) => parseInt(value.slice(index, index + 2), 16) / 255);
    const linear = channels.map((channel) =>
      channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
    );
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2];
  }
  function contrast(a: string, b: string): number {
    const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
    return (high + 0.05) / (low + 0.05);
  }

  it("muted and accent text pass 4.5:1 on the daylight surfaces", () => {
    const css = readFileSync(resolve(process.cwd(), "src", "styles.css"), "utf8");
    const block = css.match(/\[data-theme="daylight"\]\s*\{([^}]*)\}/);
    expect(block).not.toBeNull();
    const tokens: Record<string, string> = {};
    for (const match of (block?.[1] ?? "").matchAll(/--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})/g)) {
      tokens[match[1]] = match[2];
    }
    for (const surface of ["bg", "panel", "surface-1"]) {
      expect(contrast(tokens.muted, tokens[surface])).toBeGreaterThanOrEqual(4.5);
      expect(contrast(tokens.accent, tokens[surface])).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(tokens["text-dim"], tokens.panel)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(tokens.good, tokens.panel)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(tokens.bad, tokens.panel)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(tokens.warn, tokens.panel)).toBeGreaterThanOrEqual(4.5);
  });
});
