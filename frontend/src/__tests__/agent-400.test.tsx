import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { AgentInfo, SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => {
  const known: Record<string, ReturnType<typeof vi.fn>> = {
    journal: vi.fn(),
    trades: vi.fn(),
    autoMode: vi.fn(),
    setAutoMode: vi.fn(),
    brain: vi.fn(),
    health: vi.fn(),
    agent: vi.fn(),
    runAgent: vi.fn(),
    rollbackAgent: vi.fn(),
    research: vi.fn(),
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
import { ToastProvider } from "../toast";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { AutoTrading } from "../pages/AutoTrading";
import {
  agentBucketLines,
  agentHeadline,
  agentJournalLine,
  agentMemoryLine,
  agentProposalExpected,
  agentProposalLine,
  agentProposalRule,
  agentProposalTone,
  agentProposalVerdict,
  agentProposalWhy,
  agentRollbackRows,
  agentScheduleLine,
  agentVersionLine,
} from "../agent";

const AGENT: AgentInfo = {
  available: true,
  round: { decision: "no proposal passed every bar; 2 learned" },
  round_id: "r20261225T060000-abc123",
  rounds: [
    {
      id: "r20261225T060000-abc123",
      created_ts: "2026-12-25T06:00:00+00:00",
      trigger: "manual",
      decision: "no proposal passed every bar; 2 learned",
      proposals: 2,
      passed: 0,
      promoted: null,
    },
  ],
  proposals: [
    {
      id: "r20261225T060000-abc123-1",
      name: "Trailing stop 3 ATR",
      rule: "Trail the stop 3 ATR behind the best price instead of 4 ATR.",
      why: "Exits left 1.23 R on the table on average: the book kept -6% of the best move.",
      expected: { statement: "A tighter trail keeps more of each move and raises the 7-year CAGR above 53.79% with drawdowns at or below 14.97% / 15.74%." },
      params: { trail_atr_k: 3.0 },
      status: "failed",
      result: { passes: false, why: "7-year CAGR 48.20% not above 53.79%", family: "trail_atr_k" },
      created_ts: "2026-12-25T06:00:00+00:00",
      decided_ts: "2026-12-25T06:03:00+00:00",
    },
    {
      id: "r20261225T060000-abc123-2",
      name: "RSI floor 60",
      rule: "Only take breakouts when RSI(14) is at least 60: keep the strong momentum, skip the middle.",
      why: "Middle RSI trades lost money: 87 trades, 20% wins, -0.41 R each, PF 0.38, net -36,642.56.",
      expected: { statement: "Taking only strong RSI breakouts raises the 7-year CAGR above 53.79% with drawdowns at or below 14.97% / 15.74%." },
      params: { rsi_period: 14, rsi_min: 60.0 },
      status: "passed",
      result: { passes: true, why: "7-year CAGR 55.10% with drawdowns 14.20% / 15.10%" },
      created_ts: "2026-12-25T06:00:00+00:00",
      decided_ts: "2026-12-25T06:04:00+00:00",
    },
  ],
  attribution: {
    trades: 922,
    skipped: 14,
    overall: { trades: 922, win_rate: 0.3015, profit_factor: 2.225, net: 483584.25, left_on_table_r: 1.234 },
    top_wins: [
      { key: "November", label: "month: November", trades: 68, expectancy_r: 0.407, net: 189424.88, line: "month: November: 68 trades, 37% wins, +0.41 R each, PF 10.66, net +189,424.88" },
    ],
    top_mistakes: [
      { key: "mid", label: "RSI: mid", trades: 87, expectancy_r: -0.414, net: -36642.56, line: "RSI: mid: 87 trades, 20% wins, -0.41 R each, PF 0.38, net -36,642.56" },
    ],
    skipped_top: [{ reason: "strategy_filter_adx", count: 9, line: "strategy_filter_adx: 9 skipped" }],
    note: "Counts and averages over the saved journal.",
  },
  memory: {
    total: 14,
    failed: 13,
    passed: 1,
    families: { trail_atr_k: { failed: 1, passed: 0 }, rsi_min: { failed: 0, passed: 1 } },
    prior_trials: 28,
  },
  versions: [
    { id: 2, version: "agent-r20261225T060000-abc123", created_ts: "2026-12-25T06:04:00+00:00", status: "active", source: "agent", proposal_id: "p2", strategy_id: "channel_trend", params: {}, note: "promoted", metrics: {} },
    { id: 1, version: "baseline-0.3.9", created_ts: "2026-12-25T05:00:00+00:00", status: "superseded", source: "baseline", proposal_id: "", strategy_id: "channel_trend", params: {}, note: "baseline", metrics: {} },
  ],
  active_version: { id: 2, version: "agent-r20261225T060000-abc123", created_ts: "2026-12-25T06:04:00+00:00", status: "active", source: "agent", proposal_id: "p2", strategy_id: "channel_trend", params: {}, note: "promoted", metrics: {} },
  running: false,
  progress: { stage: "", detail: "" },
  schedule: { mode: "weekly", next_due: "2026-12-27T06:00:00+00:00", last_round: "2026-12-25T06:00:00+00:00" },
  note: "The agent reads the journal and the memory. The engine computes every number; the gate decides. Paper only: it never touches risk settings or real money.",
};

function snapshot(): SnapshotData {
  const now = new Date().toISOString();
  const day = now.slice(0, 10);
  return {
    status: "running",
    mode: "paper",
    session: {
      id: `${day}:CRYPTO24`,
      label: "CRYPTO24",
      is_open: true,
      open_ts: `${day}T00:00:00Z`,
      close_ts: `${day}T23:59:59Z`,
      phase: "open",
    },
    data: { provider: "okx", quality: "ok", last_bar_ts: now, staleness_ms: 0, bars_available: 8 },
    instruments: [
      { symbol: "BTC", role: "primary", enabled: true, tick_size: 0.01, tick_value: 0.00001, point_value: null, currency: "USDT", decimals: 2 },
    ],
    quotes: { BTC: { last: 59_417.2, bid: 59_417.1, ask: 59_417.2, change: 40.9, change_pct: 0.07, ts: now } },
    chart: { primary: "BTC", timeframe: "4h", timeframes: ["4h"], candles: [], series: [], zones: [], markers: [] },
    strategy: {
      id: "channel_trend",
      name: "Channel trend",
      version: "0.1.0",
      state: "idle",
      state_label: "Waiting",
      timeframe: "4h",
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
        risk_per_trade_pct: 0.5,
        max_daily_loss_pct: 2,
        daily_loss_limit: 500,
        max_trades_per_day: 6,
        loss_streak_cooldown_min: 240,
      },
    },
    promotion: null,
    stats: { closed: { trades: 0 }, equity: [] },
    day_stats: { trades: 0 },
    rejections: {},
    settings: {},
    ui: { panels: [], theme: "dark", locale: "en" },
  } as unknown as SnapshotData;
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "auto", live: true, changes: [], risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2 } });
  api.brain.mockResolvedValue({});
  api.health.mockResolvedValue({});
  api.agent.mockResolvedValue(AGENT);
  api.research.mockResolvedValue({ available: false });
  api.paperReplay.mockResolvedValue(null);
  api.paperGoal.mockResolvedValue(null);
  api.runAgent.mockResolvedValue({ started: true, running: true });
  api.rollbackAgent.mockResolvedValue({ active: AGENT.versions?.[1] ?? null, agent: AGENT });
});

describe("round 0.4.0 agent helpers", () => {
  it("writes the last round decision in one plain line", () => {
    expect(agentHeadline(AGENT)).toBe("Last round: no proposal passed every bar; 2 learned.");
    expect(agentHeadline({ ...AGENT, round: null })).toBe("No round yet. The agent reads the journal and proposes one change at a time.");
    expect(agentHeadline({ ...AGENT, running: true, progress: { stage: "gate", detail: "proposal 1 of 2" } })).toBe(
      "A round is running (gate). The gate is testing the ideas on the 7-year candles.",
    );
    expect(agentHeadline({ ...AGENT, available: false })).toBe("The research agent is not on this server yet.");
  });

  it("counts the journal and the memory", () => {
    expect(agentJournalLine(AGENT)).toBe("The journal has 922 closed trades and 14 skipped signals.");
    expect(agentJournalLine({ ...AGENT, attribution: { trades: 0, skipped: 0 } })).toBe("The journal has no closed trades yet.");
    expect(agentMemoryLine(AGENT)).toBe("Memory: 14 ideas tried, 13 failed, 1 passed, 2 families.");
  });

  it("names the schedule and the active version", () => {
    expect(agentScheduleLine(AGENT)).toBe("Schedule: weekly. Next round: 2026-12-27 06:00 UTC.");
    expect(agentScheduleLine({ ...AGENT, schedule: { mode: "off" } })).toBe("Schedule: off. Run a round by hand when you want.");
    expect(agentVersionLine(AGENT.active_version)).toBe("Active version: agent-r20261225T060000-abc123 (active).");
    expect(agentVersionLine(null)).toBe("No strategy version saved yet.");
  });

  it("turns a proposal into a rule, a why, an expected line and a verdict", () => {
    const failed = AGENT.proposals![0];
    const passed = AGENT.proposals![1];
    expect(agentProposalRule(failed)).toContain("Trail the stop 3 ATR");
    expect(agentProposalWhy(failed)).toContain("left 1.23 R on the table");
    expect(agentProposalExpected(failed)).toContain("7-year CAGR above 53.79%");
    expect(agentProposalLine(failed)).toBe("Trailing stop 3 ATR — failed: 7-year CAGR 48.20% not above 53.79%.");
    expect(agentProposalVerdict(failed)).toBe("7-year CAGR 48.20% not above 53.79%");
    expect(agentProposalVerdict(passed)).toBe("Passed every bar. It is now the active strategy.");
    expect(agentProposalTone(failed)).toBe("wait");
    expect(agentProposalTone(passed)).toBe("ok");
  });

  it("lists the buckets and the rollback rows", () => {
    expect(agentBucketLines(AGENT.attribution?.top_wins)).toEqual([
      "month: November: 68 trades, 37% wins, +0.41 R each, PF 10.66, net +189,424.88",
    ]);
    expect(agentBucketLines(AGENT.attribution?.top_mistakes)).toEqual([
      "RSI: mid: 87 trades, 20% wins, -0.41 R each, PF 0.38, net -36,642.56",
    ]);
    expect(agentRollbackRows(AGENT).map((row) => row.version)).toEqual(["baseline-0.3.9"]);
  });
});

describe("the AI research card on the Simple home", () => {
  it("shows what the bot learned, the last round and the memory", async () => {
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );
    await screen.findByText("recent closes");
    await waitFor(() => expect(container.querySelector("[data-ai-research]")).not.toBeNull());
    const card = container.querySelector("[data-ai-research]") as HTMLElement;
    expect(card.getAttribute("data-agent-available")).toBe("yes");
    expect(card.querySelector("[data-agent-headline]")?.textContent).toBe("Last round: no proposal passed every bar; 2 learned.");
    expect(card.querySelector("[data-agent-journal]")?.textContent).toBe("The journal has 922 closed trades and 14 skipped signals.");
    expect(card.querySelector("[data-agent-wins]")?.textContent).toContain("month: November");
    expect(card.querySelector("[data-agent-mistakes]")?.textContent).toContain("RSI: mid");
    expect(card.querySelectorAll("[data-agent-proposal]").length).toBe(2);
    expect(card.querySelector("[data-agent-proposal-status='failed']")?.textContent).toBe("failed");
    expect(card.querySelector("[data-agent-proposal-status='passed']")?.textContent).toBe("passed");
    expect(card.textContent).toContain("Trailing stop 3 ATR");
    expect(card.textContent).toContain("7-year CAGR 48.20% not above 53.79%");
    expect(card.querySelector("[data-agent-memory]")?.textContent).toBe("Memory: 14 ideas tried, 13 failed, 1 passed, 2 families.");
    expect(card.querySelector("[data-agent-schedule]")?.textContent).toBe("Schedule: weekly. Next round: 2026-12-27 06:00 UTC.");
  });

  it("says when the agent is not on the server", async () => {
    api.agent.mockResolvedValue({ available: false });
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );
    await screen.findByText("recent closes");
    await waitFor(() => expect(container.querySelector("[data-ai-research]")).not.toBeNull());
    const card = container.querySelector("[data-ai-research]") as HTMLElement;
    expect(card.getAttribute("data-agent-available")).toBe("no");
    expect(card.querySelector("[data-agent-headline]")?.textContent).toBe("The research agent is not on this server yet.");
  });
});

describe("the AI research card on the Advanced page", () => {
  it("shows the numbers, the proposals, the run button and the rollback rows", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-agent]")).not.toBeNull());
    const card = container.querySelector("[data-auto-agent]") as HTMLElement;
    expect(card.getAttribute("data-agent-memory")).toBe("14");
    expect(card.getAttribute("data-agent-proposals")).toBe("2");
    expect(card.querySelector("[data-auto-agent-line]")?.textContent).toBe("Last round: no proposal passed every bar; 2 learned.");
    expect(card.querySelector("[data-auto-agent-wins]")?.textContent).toContain("month: November");
    expect(card.querySelector("[data-auto-agent-mistakes]")?.textContent).toContain("RSI: mid");
    expect(card.querySelectorAll("[data-auto-agent-proposal]").length).toBe(2);
    expect(card.querySelector("[data-auto-agent-proposal-status='passed']")?.textContent).toBe("passed");
    expect(card.querySelector("[data-auto-agent-version]")?.textContent).toBe("Active version: agent-r20261225T060000-abc123 (active).");
    const run = card.querySelector("[data-auto-agent-run]") as HTMLButtonElement;
    expect(run).not.toBeNull();
    fireEvent.click(run);
    await waitFor(() => expect(api.runAgent).toHaveBeenCalledWith(3));
    const rollback = card.querySelector("[data-auto-agent-rollback='baseline-0.3.9']") as HTMLButtonElement;
    expect(rollback).not.toBeNull();
    fireEvent.click(rollback);
    await waitFor(() => expect(api.rollbackAgent).toHaveBeenCalledWith(1));
  });
});
