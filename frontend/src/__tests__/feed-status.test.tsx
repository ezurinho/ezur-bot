import { fireEvent, render, waitFor } from "@testing-library/react";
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
import { feedClock, feedText, feedTone } from "../brain";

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

const FEED = { ts: "2026-12-21T11:59:18+00:00", age_s: 42, state: "ok", text: "feed ok · last candle 42s ago" };

function brainWith(feed: unknown) {
  return {
    decision: DECISION,
    panic: { on: false, reasons: [], drawdown_pct: 0, daily_loss_pct: 0, loss_streak: 0, status: "ok" },
    manual_panic: false,
    today: null,
    preset: PRESET,
    risk_now: MODE.risk_now,
    stats: { trades: 0, win_rate: 0, expectancy_r: 0, profit_factor: 0, max_loss_streak: 0, max_drawdown: 0 },
    feed,
  };
}

function renderPage() {
  return render(
    <ToastProvider>
      <AutoTrading />
    </ToastProvider>,
  );
}

describe("feed freshness helpers", () => {
  it("uses the server sentence and falls back without inventing an age", () => {
    expect(feedText(FEED as never)).toBe("feed ok · last candle 42s ago");
    expect(feedText({ state: "stale", ts: null, age_s: null })).toBe("feed stale");
    expect(feedText({ state: "delayed", ts: null, age_s: null })).toBe("feed delayed");
    expect(feedText({ state: "unknown", ts: null, age_s: null })).toBe("feed unknown · waiting for the first candle");
    expect(feedText({ state: "ok", ts: null, age_s: null, text: "  " })).toBe("feed ok");
    expect(feedText(null)).toBe("");
    expect(feedText("abc" as never)).toBe("");
  });

  it("shows the local clock time of the last candle", () => {
    expect(feedClock(FEED as never)).toMatch(/\d{2}:\d{2}|\d{1}:\d{2}/);
    expect(feedClock({ state: "unknown", ts: null, age_s: null })).toBe("");
    expect(feedClock({ state: "ok", ts: "not a date", age_s: 0 })).toBe("");
    expect(feedClock(null)).toBe("");
  });

  it("maps each feed state to a tone", () => {
    expect(feedTone(FEED as never)).toBe("good");
    expect(feedTone({ state: "delayed", ts: null, age_s: null })).toBe("watch");
    expect(feedTone({ state: "stale", ts: null, age_s: null })).toBe("bad");
    expect(feedTone({ state: "unknown", ts: null, age_s: null })).toBe("off");
    expect(feedTone(null)).toBe("off");
  });
});

describe("feed chip on Auto Trading", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    api.config.mockResolvedValue({});
    api.riskAutoPreview.mockResolvedValue({});
    api.brain.mockResolvedValue(brainWith(FEED));
    api.autoMode.mockResolvedValue(MODE);
    api.autostart.mockResolvedValue({ enabled: false });
  });

  it("shows the feed chip with its state when the payload has feed", async () => {
    const view = renderPage();
    await waitFor(() => expect(view.container.querySelector("[data-auto-feed]")).not.toBeNull());
    const chip = view.container.querySelector("[data-auto-feed]") as HTMLElement;
    expect(chip.getAttribute("data-feed-state")).toBe("ok");
    expect(chip.textContent).toContain("feed ok · last candle 42s ago");
    expect(chip.className).toContain("tone-good");
    const clock = view.container.querySelector("[data-auto-feed-clock]") as HTMLElement;
    expect(clock).not.toBeNull();
    expect(clock.textContent).toMatch(/data \d{1,2}:\d{2}/);
  });

  it("opens in simple mode and switches to advanced", async () => {
    const view = renderPage();
    await waitFor(() => expect(view.container.querySelector("[data-auto-trading]")).not.toBeNull());
    const root = view.container.querySelector("[data-auto-trading]") as HTMLElement;
    expect(root.className).toContain("auto-view-simple");
    expect(root.getAttribute("data-view")).toBe("simple");
    fireEvent.click(view.container.querySelector('[data-auto-view="advanced"]') as HTMLElement);
    expect(root.className).toContain("auto-view-advanced");
    expect(root.getAttribute("data-view")).toBe("advanced");
    fireEvent.click(view.container.querySelector('[data-auto-view="simple"]') as HTMLElement);
    expect(root.getAttribute("data-view")).toBe("simple");
  });

  it("colors a stale feed red", async () => {
    api.brain.mockResolvedValue(brainWith({ ts: null, age_s: 1200, state: "stale", text: "feed stale · last candle 20 min ago" }));
    const view = renderPage();
    await waitFor(() => expect(view.container.querySelector("[data-auto-feed]")).not.toBeNull());
    const chip = view.container.querySelector("[data-auto-feed]") as HTMLElement;
    expect(chip.getAttribute("data-feed-state")).toBe("stale");
    expect(chip.className).toContain("tone-bad");
    expect(chip.textContent).toContain("feed stale");
  });

  it("stays hidden when the payload has no feed block", async () => {
    api.brain.mockResolvedValue(brainWith(undefined));
    const view = renderPage();
    await waitFor(() => expect(api.brain).toHaveBeenCalled());
    expect(view.container.querySelector("[data-auto-feed]")).toBeNull();
  });
});
