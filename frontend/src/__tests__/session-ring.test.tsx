import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
import { SimpleDashboard, sessionProgress, timeLeftLabel } from "../pages/SimpleDashboard";

function snapshot(status: "running" | "stopped"): SnapshotData {
  const now = new Date();
  const day = now.toISOString().slice(0, 10);
  return {
    status,
    mode: "paper",
    session: {
      id: `${day}:CRYPTO24`,
      label: "CRYPTO24",
      is_open: true,
      open_ts: `${day}T00:00:00Z`,
      close_ts: `${day}T23:59:59Z`,
      phase: "open",
    },
    data: { provider: "okx", quality: "ok", last_bar_ts: now.toISOString(), staleness_ms: 0, bars_available: 8 },
    instruments: [],
    quotes: {},
    chart: { primary: "BTC", timeframe: "15m", timeframes: ["15m"], candles: [], series: [], zones: [], markers: [] },
    strategy: {
      id: "reference",
      name: "Reference (unvalidated)",
      version: "0.1.0",
      state: "idle",
      state_label: "Engine stopped",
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
        daily_loss_limit: 500,
        max_trades_per_day: 8,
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

function view() {
  return render(
    <UiModeProvider>
      <ToastProvider>
        <SimpleDashboard />
      </ToastProvider>
    </UiModeProvider>,
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  store.snapshot = snapshot("running");
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "auto", live: true });
  api.brain.mockResolvedValue({});
  api.health.mockResolvedValue({});
});

describe("sessionProgress", () => {
  it("measures how far the session has moved", () => {
    const open = "2026-12-22T00:00:00Z";
    const close = "2026-12-22T12:00:00Z";
    const half = sessionProgress(open, close, Date.parse("2026-12-22T06:00:00Z"));
    expect(half?.fraction).toBeCloseTo(0.5, 5);
    expect(half?.leftMs).toBe(6 * 3600 * 1000);
  });

  it("clamps before the open and after the close", () => {
    const open = "2026-12-22T00:00:00Z";
    const close = "2026-12-22T12:00:00Z";
    expect(sessionProgress(open, close, Date.parse("2026-12-21T23:00:00Z"))?.fraction).toBe(0);
    const after = sessionProgress(open, close, Date.parse("2026-12-22T13:00:00Z"));
    expect(after?.fraction).toBe(1);
    expect(after?.leftMs).toBe(0);
  });

  it("returns null without a usable window", () => {
    expect(sessionProgress(null, null, Date.now())).toBeNull();
    expect(sessionProgress("2026-12-22T12:00:00Z", "2026-12-22T00:00:00Z", Date.now())).toBeNull();
  });
});

describe("timeLeftLabel", () => {
  it("keeps the label short", () => {
    expect(timeLeftLabel(45 * 60_000)).toBe("45m");
    expect(timeLeftLabel(2 * 3600_000 + 5 * 60_000)).toBe("2h 5m");
    expect(timeLeftLabel(3 * 3600_000)).toBe("3h");
    expect(timeLeftLabel(0)).toBe("0m");
  });
});

describe("the session ring on the Essential home", () => {
  it("shows the time left in the session with a real progress value", async () => {
    const { container } = view();
    await screen.findByText("recent closes");
    const ring = container.querySelector("[data-session-ring]") as HTMLElement | null;
    expect(ring).not.toBeNull();
    expect(ring?.getAttribute("role")).toBe("img");
    expect(ring?.getAttribute("aria-label")).toContain("left");
    const progress = Number(ring?.getAttribute("data-progress"));
    expect(progress).toBeGreaterThanOrEqual(0);
    expect(progress).toBeLessThanOrEqual(1);
    expect(ring?.querySelector(".home-ring-arc")).not.toBeNull();
  });

  it("offers Resume in the empty state when the engine is stopped", async () => {
    store.snapshot = snapshot("stopped");
    const { container } = view();
    await waitFor(() => expect(container.querySelector("[data-empty-closes]")).not.toBeNull());
    const empty = container.querySelector("[data-empty-closes]") as HTMLElement;
    expect(empty.textContent).toContain("No trades closed yet.");
    expect(empty.textContent).toContain("Press Resume");
    expect(empty.querySelector("[data-action='start']")).not.toBeNull();
  });

  it("does not offer Resume while the engine is running", async () => {
    const { container } = view();
    await waitFor(() => expect(container.querySelector("[data-empty-closes]")).not.toBeNull());
    const empty = container.querySelector("[data-empty-closes]") as HTMLElement;
    expect(empty.textContent).toContain("No trades closed yet.");
    expect(empty.textContent).toContain("watching the market");
    expect(empty.querySelector("[data-action='start']")).toBeNull();
  });
});
