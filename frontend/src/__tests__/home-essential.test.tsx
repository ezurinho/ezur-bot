import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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
import { SimpleDashboard } from "../pages/SimpleDashboard";

function snapshot(): SnapshotData {
  return {
    status: "running",
    mode: "paper",
    session: {
      id: "2026-12-18:CRYPTO24",
      label: "CRYPTO24",
      is_open: true,
      open_ts: "2026-12-18T00:00:00Z",
      close_ts: "2026-12-18T23:59:59Z",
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
        tick_size: 0.01,
        tick_value: 0.00001,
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
    stats: { closed: { trades: 0 }, equity: [{ equity: 24_900 }, { equity: 25_000 }] },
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
  store.snapshot = snapshot();
  api.trades.mockResolvedValue([]);
  api.journal.mockResolvedValue({ entries: {} });
  api.autoMode.mockResolvedValue({ mode: "manual", live: false });
  api.setAutoMode.mockImplementation(async (mode: string) => ({ mode, live: mode === "auto" }));
  api.brain.mockResolvedValue({ forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
  api.health.mockResolvedValue({ storage: { db: "C:/Users/x/ezur/profiles/okx/terminal.db" } });
});

describe("Full auto switch on the Essential home", () => {
  it("turns on through POST /api/auto-mode and shows the new state", async () => {
    const { container } = view();
    const toggle = (await waitFor(() => {
      const node = container.querySelector("[data-full-auto-toggle]") as HTMLButtonElement | null;
      expect(node).not.toBeNull();
      expect(node?.disabled).toBe(false);
      return node as HTMLButtonElement;
    })) as HTMLButtonElement;
    expect(toggle.getAttribute("aria-checked")).toBe("false");
    expect(container.querySelector("[data-full-auto-state]")?.textContent).toBe("Off");

    fireEvent.click(toggle);

    await waitFor(() => expect(toggle.getAttribute("aria-checked")).toBe("true"));
    expect(api.setAutoMode).toHaveBeenCalledWith("auto");
    expect(container.querySelector("[data-full-auto-state]")?.textContent).toBe("On");
  });

  it("turns off from auto through the same POST", async () => {
    api.autoMode.mockResolvedValue({ mode: "auto", live: true });
    const { container } = view();
    const toggle = (await waitFor(() => {
      const node = container.querySelector("[data-full-auto-toggle]") as HTMLButtonElement | null;
      expect(node?.getAttribute("aria-checked")).toBe("true");
      return node as HTMLButtonElement;
    })) as HTMLButtonElement;

    fireEvent.click(toggle);

    await waitFor(() => expect(toggle.getAttribute("aria-checked")).toBe("false"));
    expect(api.setAutoMode).toHaveBeenCalledWith("manual");
  });

  it("keeps the previous state and shows the error inline when the call fails", async () => {
    api.setAutoMode.mockRejectedValueOnce(new Error("mode endpoint refused"));
    const { container } = view();
    const toggle = (await waitFor(() => {
      const node = container.querySelector("[data-full-auto-toggle]") as HTMLButtonElement | null;
      expect(node?.disabled).toBe(false);
      return node as HTMLButtonElement;
    })) as HTMLButtonElement;

    fireEvent.click(toggle);

    await screen.findByText("mode endpoint refused");
    expect(toggle.getAttribute("aria-checked")).toBe("false");
    expect(container.querySelector("[data-full-auto-state]")?.textContent).toBe("Off");
  });

  it("leaves the switch disabled while the mode is unknown", async () => {
    api.autoMode.mockResolvedValue({});
    api.brain.mockResolvedValue({});
    const { container } = view();
    await screen.findByText("recent closes");
    const toggle = container.querySelector("[data-full-auto-toggle]") as HTMLButtonElement;
    expect(toggle.disabled).toBe(true);
    expect(container.querySelector("[data-full-auto-state]")?.textContent).toBe("…");
  });
});

describe("account curve on the Essential home", () => {
  it("draws the paper book curve when forward_equity has at least two points", async () => {
    api.brain.mockResolvedValue({
      forward_equity: {
        points: [
          { ts: "2026-12-14T00:00:00Z", value: 100 },
          { ts: "2026-12-15T00:00:00Z", value: 104.5 },
          { ts: "2026-12-16T00:00:00Z", value: 102 },
        ],
        trades: 3,
        change: 2,
        best: 2.5,
        worst: -2,
      },
    });
    const { container } = view();
    await waitFor(() => expect(container.querySelector("[data-equity-card] svg.home-spark")).not.toBeNull());
    const card = container.querySelector("[data-equity-card]") as HTMLElement;
    expect(card.textContent).toContain("Account curve");
    expect(card.querySelector(".home-spark-line")).not.toBeNull();
    expect(card.querySelector(".home-spark-area")).not.toBeNull();
  });

  it("hides the curve when the book has fewer than two points", async () => {
    api.brain.mockResolvedValue({
      forward_equity: {
        points: [{ ts: "2026-12-14T00:00:00Z", value: 100 }],
        trades: 1,
        change: 0,
        best: 0,
        worst: 0,
      },
    });
    const { container } = view();
    await screen.findByText("recent closes");
    await waitFor(() => expect(api.brain).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(container.querySelector("[data-equity-card]")).toBeNull();
  });
});

describe("folded details", () => {
  it("mounts the folded cards only when More details opens", async () => {
    api.brain.mockResolvedValue(null);
    const { container } = view();
    await screen.findByText("recent closes");
    await waitFor(() => expect(api.brain).toHaveBeenCalledTimes(1));
    expect(container.querySelector(".simple-more-body")).toBeNull();
    expect(container.querySelector("[data-brain]")).toBeNull();

    const details = container.querySelector("[data-simple-more]") as HTMLDetailsElement;
    details.open = true;
    fireEvent(details, new Event("toggle"));

    await waitFor(() => expect(container.querySelector(".simple-more-body")).not.toBeNull());
    await waitFor(() => expect(container.querySelector("[data-risk-budget]")).not.toBeNull());
    await waitFor(() => expect(api.brain.mock.calls.length).toBeGreaterThanOrEqual(2));
  });
});
