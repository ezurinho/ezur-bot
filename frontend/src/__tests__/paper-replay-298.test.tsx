import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { PaperGoalInfo, PaperReplayInfo, SnapshotData } from "../types";
import {
  paperReplayAutoNote,
  paperReplayEngineCheck,
  paperReplayLine,
  paperReplayWindow,
} from "../paperReplay";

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
  api.paperReplay.mockResolvedValue({
    available: false,
    computing: false,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
  });
  api.runPaperReplay.mockResolvedValue({
    available: false,
    computing: true,
    started: true,
    key: "ba762c350f2cb99e",
    window: { start: "2026-01-01T00:00:00+00:00", end: "2026-12-01T00:00:00+00:00" },
    note: "Paper replay: the same rules and costs on 2026 candles, before the sealed holdout. In-sample, not a promise. The forward test stays the gate.",
  });
});

describe("paperReplay helpers", () => {
  it("writes the replay result in one plain line", () => {
    expect(paperReplayLine(replay())).toBe(
      "142 trades, profit factor 2.60, win rate 27%, net +$19,648.35. It clears the 40-trade test.",
    );
    expect(
      paperReplayLine(
        replay({
          trades: 12,
          profit_factor: 1.1,
          win_rate: 0.25,
          net: -120.5,
          goal: goal({ trades: 12, reached: false, trades_to_go: 28 }),
        }),
      ),
    ).toBe("12 trades, profit factor 1.10, win rate 25%, net -$120.50. 28 trades short of the test.");
    expect(
      paperReplayLine(
        replay({
          trades: 39,
          goal: goal({ trades: 39, reached: false, trades_to_go: 1 }),
        }),
      ),
    ).toContain("1 trade short of the test.");
  });

  it("shows the replay window as two plain dates", () => {
    expect(paperReplayWindow(replay())).toBe("2026-01-01 to 2026-12-01");
    expect(paperReplayWindow(replay({ window: { start: "", end: "" } }))).toBe("");
  });

  it("explains what the risk mode means for the paper test", () => {
    expect(paperReplayAutoNote("auto")).toEqual({
      tone: "warn",
      line: "Full auto is on: it changes the rules and risk, so the paper test no longer matches the tested rules. Turn Full auto off to run the tested rules.",
    });
    expect(paperReplayAutoNote("manual")).toEqual({
      tone: "ok",
      line: "Full auto is off: the bot runs the tested rules.",
    });
    expect(paperReplayAutoNote(null)).toBeNull();
  });

  it("checks that the engine is running and sees fresh candles", () => {
    const now = Date.parse("2026-12-24T08:40:00Z");
    const fresh = paperReplayEngineCheck(
      snapshot({ data: { provider: "okx", quality: "ok", last_bar_ts: "2026-12-24T08:00:00Z", staleness_ms: 0, bars_available: 240 } }),
      now,
    );
    expect(fresh.state).toBe("ok");
    expect(fresh.line).toBe(
      "The bot is running and sees fresh data: last candle 08:00 UTC. It checks the market every 4 hours.",
    );
    const old = paperReplayEngineCheck(
      snapshot({ data: { provider: "okx", quality: "ok", last_bar_ts: "2026-12-23T20:00:00Z", staleness_ms: 0, bars_available: 240 } }),
      now,
    );
    expect(old.state).toBe("wait");
    expect(old.line).toContain("last candle is old");
    const off = paperReplayEngineCheck(snapshot({ status: "stopped" }), now);
    expect(off.state).toBe("off");
    const none = paperReplayEngineCheck(
      snapshot({ data: { provider: "okx", quality: "ok", last_bar_ts: null, staleness_ms: 0, bars_available: 0 } }),
      now,
    );
    expect(none.state).toBe("wait");
  });
});

describe("paper replay on the Simple home", () => {
  it("shows the replay line, the honest note, the manual rule note and the engine check", async () => {
    store.snapshot = snapshot({ paper_goal: goal({ trades: 0, status: "empty" }) });
    api.paperReplay.mockResolvedValue(replay());
    const { container } = view();
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay]")).not.toBeNull();
    });
    const block = container.querySelector("[data-paper-replay]") as HTMLElement;
    expect(block.getAttribute("data-paper-replay-trades")).toBe("142");
    expect(block.getAttribute("data-paper-replay-pf")).toBe("2.598");
    expect(block.getAttribute("data-paper-replay-reached")).toBe("yes");
    expect(block.querySelector("[data-paper-replay-line]")?.textContent).toContain(
      "142 trades, profit factor 2.60, win rate 27%, net +$19,648.35.",
    );
    expect(block.querySelector("[data-paper-replay-note]")?.textContent).toContain("In-sample, not a promise.");
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay-auto]")?.textContent).toBe(
        "Full auto is off: the bot runs the tested rules.",
      );
    });
    expect(container.querySelector("[data-paper-replay-auto]")?.getAttribute("data-paper-replay-auto-tone")).toBe("ok");
    const engine = container.querySelector("[data-paper-engine]") as HTMLElement;
    expect(engine.getAttribute("data-paper-engine-state")).toBe("ok");
    expect(engine.textContent).toContain("The bot is running and sees fresh data");
    expect(api.runPaperReplay).not.toHaveBeenCalled();
  });

  it("warns when Full auto is on and starts the replay once when it is missing", async () => {
    store.snapshot = snapshot({ paper_goal: goal({ trades: 0, status: "empty" }) });
    api.autoMode.mockResolvedValue({ mode: "auto", live: true });
    api.brain.mockResolvedValue({
      auto_mode: "auto",
      forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
    });
    const { container } = view();
    await waitFor(() => {
      expect(api.runPaperReplay).toHaveBeenCalledTimes(1);
    });
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay-auto]")?.textContent).toContain("Full auto is on");
    });
    expect(container.querySelector("[data-paper-replay-auto]")?.getAttribute("data-paper-replay-auto-tone")).toBe("warn");
    await waitFor(() => {
      expect(container.querySelector("[data-paper-replay]")?.getAttribute("data-paper-replay-state")).toBe("computing");
    });
  });
});

describe("paper replay on Auto Trading", () => {
  it("shows the full replay card in the Full view and can run it again", async () => {
    api.autoMode.mockResolvedValue({ mode: "manual", live: false, changes: [] });
    api.brain.mockResolvedValue({
      auto_mode: "manual",
      forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 },
      forward_trades: [],
      auto_changes: [],
    });
    api.paperReplay.mockResolvedValue(replay());
    api.runPaperReplay.mockResolvedValue({ ...replay(), started: true });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-replay]")).not.toBeNull());
    expect(container.querySelector("[data-auto-trading]")?.getAttribute("data-view")).toBe("simple");
    fireEvent.click(container.querySelector('[data-auto-view="advanced"]') as HTMLButtonElement);
    await waitFor(() =>
      expect(container.querySelector("[data-auto-trading]")?.getAttribute("data-view")).toBe("advanced"),
    );
    const card = container.querySelector("[data-auto-replay]") as HTMLElement;
    expect(card.getAttribute("data-replay-available")).toBe("yes");
    expect(card.querySelector("[data-auto-replay-line]")?.textContent).toContain(
      "142 trades, profit factor 2.60",
    );
    expect(card.querySelector("[data-auto-replay-chip]")?.textContent).toBe("clears the test");
    expect(card.querySelector("[data-auto-replay-numbers]")?.textContent).toContain("2026-01-01 to 2026-12-01");
    expect(card.querySelector("[data-auto-replay-numbers]")?.textContent).toContain("BTC · ETH · FIL · SOL · XRP");
    const run = card.querySelector("[data-auto-replay-run]") as HTMLButtonElement;
    fireEvent.click(run);
    await waitFor(() => expect(api.runPaperReplay).toHaveBeenCalledWith(true));
  });
});
