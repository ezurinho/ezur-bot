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
import { blockedReason, rText } from "../brain";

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

const WAITING = {
  sentence: "Scanning paper: waiting for confirmation (ADX 18 below 25), risk 0.5% per trade.",
  tone: "ok" as const,
  action: "trade" as const,
  reasons: ["paper", "expectancy +0.06R", "confirm: ADX 18 below 25"],
  panic: false,
  bucket: "midday",
};

const TRADING = { ...WAITING, sentence: "Scanning paper: win rate 38%, risk 0.5% per trade.", reasons: ["paper", "expectancy +0.06R", "confirm: passed"] };

const TRADES = [
  { ts: "2026-12-21T09:00:00+00:00", symbol: "BTC-USDT", side: "long", r: 1.9, pnl: 46.3, outcome: "win", exit_reason: "target" },
  { ts: "2026-12-20T17:00:00+00:00", symbol: "BTC-USDT", side: "short", r: -1.0, pnl: -24.5, outcome: "loss", exit_reason: "stop" },
];

describe("blockedReason", () => {
  it("stays silent while the bot trades with a passed confirmation", () => {
    expect(blockedReason(TRADING)).toBeNull();
    expect(blockedReason(null)).toBeNull();
  });

  it("says why when waiting for confirmation, paused, braking or off", () => {
    const waiting = blockedReason(WAITING);
    expect(waiting?.reasons).toContain("confirm: ADX 18 below 25");
    expect(waiting?.sentence).toMatch(/waiting for confirmation \(ADX 18 below 25\)/);
    const off = blockedReason({ ...TRADING, action: "off", tone: "off", sentence: "The bot is off." });
    expect(off?.action).toBe("off");
    expect(off?.sentence).toBe("The bot is off.");
    const panic = blockedReason({ ...TRADING, panic: true, tone: "bad", sentence: "Panic mode: not trading because stale data." });
    expect(panic?.sentence).toMatch(/Panic mode/);
    const brake = blockedReason({ ...TRADING, action: "brake", tone: "watch", sentence: "Paused after 2 losses in a row; waiting for the cooldown.", reasons: ["streak 2/2"] });
    expect(brake?.action).toBe("brake");
    expect(blockedReason({ ...TRADING, sentence: "  ", action: "wait" })?.sentence).toBe("The bot is not trading right now.");
  });

  it("formats R multiples with sign and one decimal", () => {
    expect(rText(1.9)).toBe("+1.9R");
    expect(rText(-1)).toBe("-1.0R");
    expect(rText(0)).toBe("0.0R");
    expect(rText(Number.NaN)).toBe("0.0R");
  });
});

describe("Auto Trading page blocks", () => {
  beforeEach(() => {
    api.brain.mockReset();
    api.autoMode.mockReset();
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: WAITING, forward_trades: TRADES });
    api.autoMode.mockResolvedValue(MODE);
  });

  it("shows the not-trading reason only when the bot is waiting", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-blocked]")).not.toBeNull());
    const banner = container.querySelector("[data-auto-blocked]") as HTMLElement;
    expect(banner.getAttribute("data-blocked-action")).toBe("trade");
    expect(banner.textContent).toMatch(/trading/);
    expect(banner.textContent).toMatch(/waiting for confirmation \(ADX 18 below 25\)/);
    expect(banner.textContent).toMatch(/confirm: ADX 18 below 25/);
  });

  it("hides the reason banner while the bot is scanning normally", async () => {
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: TRADING, forward_trades: TRADES });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-preset] .auto-grid")).not.toBeNull());
    expect(container.querySelector("[data-auto-blocked]")).toBeNull();
  });

  it("lists the last forward trades with R, pnl and outcome", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-forward-trades]")).not.toBeNull());
    const card = container.querySelector("[data-auto-forward-trades]") as HTMLElement;
    expect(card.getAttribute("data-forward-count")).toBe("2");
    const rows = card.querySelectorAll("[data-forward-row]");
    expect(rows.length).toBe(2);
    expect(rows[0].getAttribute("data-forward-row")).toBe("win");
    expect(rows[0].textContent).toMatch(/\+1\.9R/);
    expect(rows[0].textContent).toMatch(/\+46\.3/);
    expect(rows[0].textContent).toMatch(/long BTC-USDT/);
    expect(rows[1].textContent).toMatch(/-1\.0R/);
    expect(rows[1].textContent).toMatch(/stop/);
  });

  it("hides the forward table when the payload has no closed trades", async () => {
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: [], decision: TRADING, forward_trades: [] });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-preset] .auto-grid")).not.toBeNull());
    expect(container.querySelector("[data-auto-forward-trades]")).toBeNull();
  });
});
