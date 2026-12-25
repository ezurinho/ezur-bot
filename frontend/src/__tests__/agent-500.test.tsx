import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { AgentInfo, Phase, SnapshotData } from "../types";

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
import { agentBlockedLine, agentClosestLine, agentMemoryLine } from "../agent";
import { channelWatch, nextFillHour } from "../channelWatch";

const AGENT: AgentInfo = {
  available: true,
  round: { decision: "no proposal passed every bar; 3 learned" },
  round_id: "r20261225T080000-abc123",
  rounds: [],
  proposals: [],
  attribution: { trades: 922, skipped: 14, top_wins: [], top_mistakes: [], skipped_top: [] },
  memory: {
    total: 15,
    failed: 15,
    passed: 0,
    families: { weekday_exclude: { failed: 2, passed: 0 }, trail_atr_k: { failed: 1, passed: 0 } },
    blocked_families: ["weekday_exclude"],
    closest: { name: "Trailing stop 3 ATR", why: "7-year CAGR 28.68% not above 53.79%", family: "trail_atr_k", score: 30.0 },
    prior_trials: 28,
  },
  versions: [],
  active_version: null,
  running: false,
  progress: { stage: "", detail: "" },
  schedule: { mode: "weekly", next_due: "2026-12-27T06:00:00+00:00", last_round: null },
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
});

describe("round 0.5.0 agent memory helpers", () => {
  it("names the blocked families and the closest failed idea", () => {
    expect(agentBlockedLine(AGENT)).toBe("Blocked families: weekday_exclude.");
    expect(agentClosestLine(AGENT)).toBe("Closest idea: Trailing stop 3 ATR — 7-year CAGR 28.68% not above 53.79%.");
    expect(agentBlockedLine({ ...AGENT, memory: { ...AGENT.memory!, blocked_families: [] } })).toBe("");
    expect(agentClosestLine({ ...AGENT, memory: { ...AGENT.memory!, closest: null } })).toBe("");
    expect(agentMemoryLine(AGENT)).toBe("Memory: 15 ideas tried, 15 failed, 0 passed, 2 families.");
  });

  it("shows the blocked families and the closest idea on the Simple card", async () => {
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
    expect(card.querySelector("[data-agent-blocked]")?.textContent).toBe("Blocked families: weekday_exclude.");
    expect(card.querySelector("[data-agent-closest]")?.textContent).toBe(
      "Closest idea: Trailing stop 3 ATR — 7-year CAGR 28.68% not above 53.79%.",
    );
  });
});

describe("round 0.5.0 hour-of-day note on the channel watch", () => {
  const phases: Phase[] = [{ key: "channel", label: "Channel", status: "done", detail: "44464.20 – 49974.90", ts: "2026-12-25T12:00:00Z" }];

  it("reads the UTC hour of the fill bar", () => {
    expect(nextFillHour("2026-12-25T12:00:00Z", "4h")).toBe(16);
    expect(nextFillHour("2026-12-25T20:00:00Z", "4h")).toBe(0);
    expect(nextFillHour(null, "4h")).toBeNull();
    expect(nextFillHour("2026-12-25T12:00:00Z", null)).toBeNull();
  });

  it("adds the hour note only when the next fill hour is excluded", () => {
    const blocked = channelWatch(phases, 49_000, "4h", "2026-12-25T12:00:00Z", [], [16]);
    expect(blocked?.line).toContain("No new entries at 16:00 UTC.");
    const allowed = channelWatch(phases, 49_000, "4h", "2026-12-25T12:00:00Z", [], [12]);
    expect(allowed?.line).not.toContain("No new entries at");
    const both = channelWatch(phases, 49_000, "4h", "2026-12-25T12:00:00Z", [4], [16]);
    expect(both?.line).toContain("No new entries on Friday.");
    expect(both?.line).toContain("No new entries at 16:00 UTC.");
  });
});
