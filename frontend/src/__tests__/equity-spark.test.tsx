import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  config: vi.fn(),
  patchConfig: vi.fn(),
  riskAutoPreview: vi.fn(),
  riskAutoApply: vi.fn(),
  brain: vi.fn(),
  autoMode: vi.fn(),
  setAutoMode: vi.fn(),
  autostart: vi.fn(),
  setAutostart: vi.fn(),
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { ToastProvider } from "../toast";
import { AutoTrading } from "../pages/AutoTrading";
import { equityChangeText, signedValue, sparkGeometry } from "../brain";

const PRESET = {
  risk_per_trade_pct: 0.5,
  max_daily_loss_pct: 2,
  max_trades_per_day: 2,
  no_trade_after_consecutive_losses: 2,
  cooldown_minutes: 60,
  max_concurrent_positions: 1,
  reasons: ["low win rate: half size"],
  base: { risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3 },
  basis: { trades: 34, min_sample: 10, win_rate_pct: 38.2, expectancy_r: 0.06, profit_factor: 1.08, drawdown_pct: 2.4, loss_streak: 3, volatility: 1.4, bucket: "midday" },
  forward: { trades: 34, min_trades: 40, profit_factor: 1.08, win_rate_pct: 38.2, expectancy_r: 0.06, min_profit_factor: 1.335, costs: "real and double", clears: false, text: "forward: 34 closed · PF 1.08" },
};

const MODE = {
  mode: "auto" as const,
  live: true,
  changes: [],
  risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2 },
};

const DECISION = {
  sentence: "Scanning paper.",
  tone: "ok" as const,
  action: "trade" as const,
  reasons: ["paper", "confirm: passed"],
  panic: false,
  bucket: "midday",
};

const EQUITY = {
  points: [
    { ts: "2026-12-12T16:26:00+00:00", value: 187.1 },
    { ts: "2026-12-13T11:02:00+00:00", value: 126.9 },
    { ts: "2026-12-15T18:40:00+00:00", value: 219.3 },
    { ts: "2026-12-16T09:15:00+00:00", value: 174.5 },
    { ts: "2026-12-17T21:05:00+00:00", value: 306.4 },
  ],
  trades: 5,
  change: 306.4,
  best: 306.4,
  worst: 0,
};

function renderPage() {
  return render(
    <ToastProvider>
      <AutoTrading />
    </ToastProvider>,
  );
}

describe("equity spark helpers", () => {
  it("builds a path and keeps the zero line inside the box", () => {
    const geo = sparkGeometry(EQUITY.points, 600, 120);
    expect(geo).not.toBeNull();
    if (!geo) return;
    expect(geo.d).toMatch(/^M0\.0 /);
    expect(geo.d.split(" L").length).toBe(5);
    expect(geo.area.endsWith("Z")).toBe(true);
    expect(geo.min).toBe(0);
    expect(geo.max).toBe(306.4);
    expect(geo.zeroY).toBeGreaterThanOrEqual(0);
    expect(geo.zeroY).toBeLessThanOrEqual(120);
    expect(geo.lastX).toBeCloseTo(600, 5);
    expect(geo.lastY).toBeLessThan(geo.zeroY);
  });

  it("sits a flat series on the middle line and rejects junk", () => {
    const flat = sparkGeometry(
      [
        { ts: "a", value: 5 },
        { ts: "b", value: 5 },
      ],
      100,
      40,
    );
    // zero is always part of the range, so a flat positive series sits on the top edge
    expect(flat?.d).toBe("M0.0 10.0 L100.0 10.0");
    expect(flat?.zeroY).toBe(30);
    expect(sparkGeometry([{ ts: "a", value: 1 }], 100, 40)).toBeNull();
    expect(sparkGeometry(null, 100, 40)).toBeNull();
    expect(sparkGeometry([{ ts: "a", value: Number.NaN }, { ts: "b", value: 2 }], 100, 40)).toBeNull();
    const mixed = sparkGeometry(
      [
        { ts: "a", value: 2 },
        { ts: "b", value: Number.POSITIVE_INFINITY },
        { ts: "c", value: 4 },
      ],
      100,
      40,
    );
    expect(mixed?.d.split(" L").length).toBe(2);
  });

  it("formats the signed net and the change line", () => {
    expect(signedValue(306.4)).toBe("+306.4");
    expect(signedValue(-24.5)).toBe("-24.5");
    expect(signedValue(0)).toBe("0.0");
    expect(signedValue(Number.NaN)).toBe("0.0");
    expect(equityChangeText(EQUITY)).toBe("5 closed paper trades · net +306.4");
    expect(equityChangeText({ ...EQUITY, change: -24.5 })).toBe("5 closed paper trades · net -24.5");
    expect(equityChangeText({ ...EQUITY, points: EQUITY.points.slice(0, 1) })).toBe("");
    expect(equityChangeText(null)).toBe("");
  });
});

describe("Auto Trading equity card", () => {
  beforeEach(() => {
    api.brain.mockReset();
    api.autoMode.mockReset();
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: DECISION, forward_equity: EQUITY });
    api.autoMode.mockResolvedValue(MODE);
  });

  it("draws the paper book equity from the closed trades", async () => {
    const { container } = renderPage();
    await waitFor(() => expect(container.querySelector("[data-auto-equity]")).not.toBeNull());
    const card = container.querySelector("[data-auto-equity]") as HTMLElement;
    expect(card.getAttribute("data-equity-points")).toBe("5");
    expect(card.getAttribute("data-equity-change")).toBe("+306.4");
    expect(card.querySelector(".auto-spark-line")?.getAttribute("d")).toMatch(/^M0\.0 /);
    expect(card.querySelector(".auto-spark-area")?.getAttribute("d")).toMatch(/Z$/);
    expect(card.querySelector(".auto-spark-dot")).not.toBeNull();
    expect(card.querySelector("[data-auto-equity-chip]")?.textContent).toMatch(/5 closed · \+306\.4/);
    expect(card.querySelector("[data-auto-equity-text]")?.textContent).toBe("5 closed paper trades · net +306.4");
    expect(card.querySelector("svg")?.getAttribute("aria-label")).toMatch(/last 5 closed paper trades: \+306\.4/);
    expect(container.querySelector("[data-auto-trading] [data-auto-apply]")).toBeNull();
  });

  it("hides the card without equity or with fewer than two points", async () => {
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: DECISION, forward_equity: { points: [], trades: 0, change: 0, best: 0, worst: 0 } });
    const { container } = renderPage();
    await waitFor(() => expect(container.querySelector("[data-auto-trading-preset] .auto-grid")).not.toBeNull());
    expect(container.querySelector("[data-auto-equity]")).toBeNull();
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: DECISION });
    expect(container.querySelector("[data-auto-equity]")).toBeNull();
  });
});
