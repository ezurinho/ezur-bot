import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, PaperReplayInfo, ResearchInfo, SnapshotData } from "../types";
import {
  researchClosest,
  researchCompare,
  researchEngineLine,
  researchHeadline,
  researchIdeasLine,
  researchMonteCarloLine,
  researchRiskCells,
  researchRiskLine,
  researchVerdict,
} from "../research";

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
    paperReplay: vi.fn(),
    runPaperReplay: vi.fn(),
    paperGoal: vi.fn(),
    research: vi.fn(),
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
import { AutoTrading } from "../pages/AutoTrading";
import { SimpleDashboard } from "../pages/SimpleDashboard";

function snapshot(overrides: Record<string, unknown> = {}): SnapshotData {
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
    ...overrides,
  } as unknown as SnapshotData;
}

function goal(overrides: Partial<PaperGoalInfo> = {}): PaperGoalInfo {
  return { ...DEFAULT_PAPER_GOAL, ...overrides };
}

function replay(overrides: Partial<PaperReplayInfo> = {}): PaperReplayInfo {
  return {
    available: true,
    computing: false,
    cached: true,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
    symbols: ["BTC", "ETH", "FIL", "SOL", "XRP"],
    trades: 142,
    net: 19648.35,
    profit_factor: 2.598,
    win_rate: 0.2676,
    max_drawdown_pct: 18.69,
    fees: 854.78,
    funding: -131.7,
    goal: goal({ trades: 142, reached: true, on_track: true, status: "passed", trades_to_go: 0 }),
    ...overrides,
  };
}

function research(overrides: Partial<ResearchInfo> = {}): ResearchInfo {
  return {
    available: true,
    round: "0.3.1",
    generated_utc: "2026-12-24T14:20:00+00:00",
    window: { start: "2020-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    hypotheses: { rules: 33, strategy: 12 },
    labels: { rules: "risk settings", strategy: "combinations" },
    tested_line:
      "What was tested: risk per trade (0.5% to 2%), slots (1 to 8), correlation caps (0.5 to 0.8), open risk caps (3% to 10%), short weight, vol target and the drawdown brake, plus 12 combinations.",
    risk: {
      risk_pct: 1,
      max_concurrent: 4,
      max_open_risk_pct: 6,
      max_correlation: 0,
      short_weight: 0.85,
      vol_target: 0.48,
      brake_limit: 20,
      brake_floor: 1,
      brake_halt: 1.25,
    },
    tested: 45,
    passed: 0,
    baseline: {
      trades: 998,
      profit_factor: 2.062,
      win_rate: 0.3006,
      net: 470941.61,
      max_drawdown_pct: 16.91,
      marked_max_drawdown_pct: 17.24,
      losing_years: [],
      cagr7: 53.23,
    },
    chosen: {
      name: "baseline",
      stage: "baseline",
      trades: 998,
      profit_factor: 2.062,
      win_rate: 0.3006,
      net: 470941.61,
      max_drawdown_pct: 16.91,
      marked_max_drawdown_pct: 17.24,
      losing_years: [],
      cagr7: 53.23,
    },
    decision: {
      ship: false,
      reason: "no variant passed the pre-registered bars; the risk settings stay as in round 0.2.98",
      name: "baseline",
      stage: "baseline",
      engine_match: true,
    },
    rules: [
      { name: "risk_150", passes: false, cagr7: 72.92, why: "closed drawdown 23.67% deeper than 16.91%" },
      { name: "risk_125", passes: false, cagr7: 64.99, why: "closed drawdown 20.84% deeper than 16.91%" },
      { name: "slots_1", passes: false, cagr7: 26.14, why: "7-year CAGR 26.14% not above 53.23%" },
    ],
    strategy: [
      { name: "combo_risk125_short070", passes: false, cagr7: 62.96, why: "closed drawdown 20.62% deeper than 16.91%" },
      { name: "combo_risk125_vol040", passes: false, cagr7: 55.08, why: "closed drawdown 17.57% deeper than 16.91%" },
    ],
    engine_match: true,
    monte_carlo: {
      runs: 2000,
      median_return_pct: 50.93,
      median_max_drawdown_pct: 7.59,
      chance_losing_year: 0.038,
      chance_ruin: 0,
    },
    note: "In-sample research, not a promise. The forward test stays the gate.",
    source: "docs/research/round-0.3.1-report.json",
    ...overrides,
  };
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
  api.paperGoal.mockResolvedValue(goal({ trades: 0, status: "empty" }));
  api.paperReplay.mockResolvedValue(replay());
  api.research.mockResolvedValue(research());
});

describe("research 0.3.1 helpers", () => {
  it("writes the headline with the round labels and the verdict", () => {
    expect(researchHeadline(research())).toBe(
      "Tested 45 ideas: 33 risk settings and 12 combinations. None passed every bar, so the rules stay the same.",
    );
    expect(researchVerdict(research())).toEqual({ tone: "wait", label: "no change" });
    const shipped = research({
      passed: 1,
      decision: {
        ship: true,
        reason: "risk_125 passed every bar with the highest 7-year CAGR",
        name: "risk_125",
        stage: "risk",
        engine_match: true,
      },
    });
    expect(researchHeadline(shipped)).toBe(
      "Tested 45 ideas: 33 risk settings and 12 combinations. 1 passed every bar; risk_125 ships.",
    );
    expect(researchVerdict(shipped)).toEqual({ tone: "ok", label: "new rules ship" });
  });

  it("keeps the old labels when the report has none", () => {
    const old = research({ labels: undefined, tested_line: undefined, hypotheses: { rules: 11, strategy: 11 }, tested: 22 });
    expect(researchHeadline(old)).toBe(
      "Tested 22 ideas: 11 coin rules and 11 strategy variants. None passed every bar, so the rules stay the same.",
    );
    expect(researchIdeasLine(old)).toContain("more coins (40)");
    expect(researchIdeasLine(research())).toContain("risk per trade (0.5% to 2%)");
    expect(researchIdeasLine()).toContain("momentum filters (30 and 90 days)");
  });

  it("lists the closest ideas by CAGR and the compare line", () => {
    const rows = researchClosest(research());
    expect(rows.map((row) => row.name)).toEqual(["risk_150", "risk_125", "combo_risk125_short070"]);
    expect(rows[0].text).toBe("CAGR 72.92% — closed drawdown 23.67% deeper than 16.91%");
    expect(researchCompare(research())).toBe(
      "Baseline: 998 trades, profit factor 2.06, 7-year CAGR 53.23%, max drawdown 16.91% closed / 17.24% marked. The rules stay the same.",
    );
    expect(researchEngineLine(research())).toContain("matched the replay");
    expect(researchMonteCarloLine(research())).toContain("Monte Carlo (2,000 draws of one year): median return 50.93%");
  });

  it("writes the risk settings line and cells in plain words", () => {
    expect(researchRiskLine(research())).toBe(
      "Each trade risks 1% of the paper equity. Up to 4 trades open at once, 6% open risk in total. Correlation cap off. Vol target 48%. Shorts at 0.85 weight. Soft brake: no new trades past 25% drawdown from the peak.",
    );
    expect(researchRiskCells(research())).toEqual([
      { label: "risk per trade", value: "1%" },
      { label: "slots", value: "4" },
      { label: "max open risk", value: "6%" },
      { label: "correlation cap", value: "off" },
      { label: "vol target", value: "48%" },
      { label: "short weight", value: "0.85" },
      { label: "brake halt", value: "25%" },
    ]);
    const tighter = research({
      risk: {
        risk_pct: 1.25,
        max_concurrent: 3,
        max_open_risk_pct: 4,
        max_correlation: 0.7,
        short_weight: 0.7,
        vol_target: null,
        brake_limit: 15,
        brake_floor: 0.5,
        brake_halt: 1.5,
      },
    });
    expect(researchRiskLine(tighter)).toBe(
      "Each trade risks 1.25% of the paper equity. Up to 3 trades open at once, 4% open risk in total. Correlation cap 0.7. Vol target off. Shorts at 0.7 weight. Soft brake: size cut from 7.5% to 15% drawdown down to 50%, no new trades past 22.5%.",
    );
    expect(researchRiskCells(tighter).map((row) => row.value)).toEqual(["1.25%", "3", "4%", "0.7", "off", "0.7", "22.5%"]);
    expect(researchRiskLine(research({ risk: null }))).toBe("");
    expect(researchRiskCells(research({ risk: null }))).toEqual([]);
  });
});

describe("research line on the Simple home", () => {
  it("shows the 0.3.1 headline inside the replay block", async () => {
    const { container } = view();
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay-research]")).not.toBeNull();
    });
    const line = container.querySelector("[data-paper-replay-research]") as HTMLElement;
    expect(line.textContent).toBe(
      "Tested 45 ideas: 33 risk settings and 12 combinations. None passed every bar, so the rules stay the same.",
    );
    expect(line.getAttribute("data-research-round")).toBe("0.3.1");
    expect(line.getAttribute("data-research-ship")).toBe("no");
  });
});

describe("research lab and risk settings cards on Auto Trading", () => {
  it("shows the round, the closest ideas and the risk settings that ship", async () => {
    api.autoMode.mockResolvedValue({ mode: "manual", live: false, changes: [] });
    api.brain.mockResolvedValue({
      auto_mode: "manual",
      forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
      forward_trades: [],
      auto_changes: [],
    });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-research]")).not.toBeNull());
    const card = container.querySelector("[data-auto-research]") as HTMLElement;
    expect(card.getAttribute("data-research-round")).toBe("0.3.1");
    expect(card.getAttribute("data-research-ship")).toBe("no");
    expect(card.getAttribute("data-research-tested")).toBe("45");
    expect(card.getAttribute("data-research-passed")).toBe("0");
    expect(card.querySelector("[data-auto-research-chip]")?.textContent).toBe("round 0.3.1 · no change");
    expect(card.querySelector("[data-auto-research-line]")?.textContent).toContain("33 risk settings and 12 combinations");
    expect(card.querySelector("[data-auto-research-ideas]")?.textContent).toContain("risk per trade (0.5% to 2%)");
    const closest = card.querySelectorAll("[data-research-idea]");
    expect(closest).toHaveLength(3);
    expect(closest[0].getAttribute("data-research-idea")).toBe("risk_150");
    expect(closest[0].textContent).toContain("CAGR 72.92%");

    const riskCard = container.querySelector("[data-auto-risk-settings]") as HTMLElement;
    expect(riskCard).not.toBeNull();
    expect(riskCard.getAttribute("data-risk-slots")).toBe("4");
    expect(riskCard.getAttribute("data-risk-pct")).toBe("1");
    expect(riskCard.querySelector("[data-auto-risk-chip]")?.textContent).toBe("round 0.3.1");
    const cells = riskCard.querySelectorAll("[data-risk-cell]");
    expect(cells).toHaveLength(7);
    expect(cells[0].getAttribute("data-risk-cell")).toBe("risk per trade");
    expect(cells[0].textContent).toContain("1%");
    expect(cells[1].textContent).toContain("4");
    expect(cells[3].textContent).toContain("off");
    expect(cells[6].textContent).toContain("25%");
    expect(riskCard.querySelector("[data-auto-risk-line]")?.textContent).toBe(
      "Each trade risks 1% of the paper equity. Up to 4 trades open at once, 6% open risk in total. Correlation cap off. Vol target 48%. Shorts at 0.85 weight. Soft brake: no new trades past 25% drawdown from the peak.",
    );
  });

  it("hides both cards when no research report is found", async () => {
    api.autoMode.mockResolvedValue({ mode: "manual", live: false, changes: [] });
    api.brain.mockResolvedValue({
      auto_mode: "manual",
      forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
      forward_trades: [],
      auto_changes: [],
    });
    api.research.mockResolvedValue({ available: false });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-replay]")).not.toBeNull());
    expect(container.querySelector("[data-auto-research]")).toBeNull();
    expect(container.querySelector("[data-auto-risk-settings]")).toBeNull();
  });
});
