import { act, render, waitFor } from "@testing-library/react";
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

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { SimpleSettings } from "../pages/SimpleSettings";
import { AutoTrading } from "../pages/AutoTrading";
import { idleReason } from "../idle";
import { presetProgress } from "../brain";

const PRESET = {
  risk_per_trade_pct: 0.5,
  max_daily_loss_pct: 2,
  max_trades_per_day: 2,
  no_trade_after_consecutive_losses: 2,
  cooldown_minutes: 60,
  max_concurrent_positions: 1,
  reasons: ["sample too small (3/10 closed): base preset until there is a sample"],
  base: { risk_per_trade_pct: 1, max_trades_per_day: 3, max_daily_loss_pct: 3 },
  basis: { trades: 3, min_sample: 10, win_rate_pct: 0, expectancy_r: 0, profit_factor: 0, drawdown_pct: 1.2, loss_streak: 0, volatility: null, bucket: "midday" },
  explained: [{ label: "sample", tone: "plain", text: "3 of 10 closed trades: sample too small, base preset stays" }],
  forward: { trades: 3, min_trades: 40, profit_factor: 25.84, win_rate_pct: 66.7, expectancy_r: 0.21, min_profit_factor: 1.335, costs: "real and double", clears: false, text: "forward: 3 closed · PF 25.84 · base preset stays" },
};

const MODE = {
  mode: "auto" as const,
  live: true,
  changes: [
    { ts: "2026-12-20T23:09:55+00:00", line: "risk 0.125% -> 0.5% · trades/day 2 -> 3", changed: {}, before: {}, after: {}, reasons: ["sample too small"], numbers: { trades: 3, win_rate: 0, expectancy_r: 0, profit_factor: 0, drawdown_pct: 1.2, loss_streak: 0, volatility: null, bucket: "midday" } },
  ],
  risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 3, max_daily_loss_pct: 3 },
};

describe("Simple settings: no auto preset block any more", () => {
  beforeEach(() => {
    window.localStorage.clear();
    api.config.mockReset();
    api.autostart.mockReset();
    api.config.mockResolvedValue({ risk: { risk_per_trade_pct: 1, max_daily_loss_pct: 3, max_trades_per_day: 3 } });
    api.autostart.mockResolvedValue({ supported: true, enabled: true });
  });

  it("does not show the old auto preset card or its button", async () => {
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleSettings />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-simple-input]")).not.toBeNull());
    expect(container.querySelector("[data-auto-preset]")).toBeNull();
    expect(container.textContent).not.toMatch(/use this preset/i);
  });
});

describe("Auto Trading page", () => {
  beforeEach(() => {
    api.brain.mockReset();
    api.autoMode.mockReset();
    api.brain.mockResolvedValue({ preset: PRESET, risk_now: MODE.risk_now, auto_mode: "auto", auto_changes: MODE.changes });
    api.autoMode.mockResolvedValue(MODE);
  });

  it("shows the live preset, what changed and why, and forward vs base with no apply button", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-preset] .auto-grid")).not.toBeNull());
    const text = container.textContent ?? "";
    expect(text).toMatch(/Auto Trading/);
    expect(text).toMatch(/risk 0\.125% -> 0\.5%/);
    expect(text).toMatch(/sample too small/);
    expect(text).toMatch(/forward: 3 closed/);
    expect(container.querySelector("[data-auto-trading-preset] button")).toBeNull();
    expect(text).not.toMatch(/use this preset/i);
  });

  it("shows how far the book is from the sample gate and the forward bar", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-progress]")).not.toBeNull());
    const head = container.querySelector("[data-auto-progress-headline]")?.textContent ?? "";
    expect(head).toMatch(/next evaluation after 7 more closed trades \(3\/10\)/);
    expect(container.querySelector('[data-auto-bar="sample"]')?.textContent).toMatch(/3\/10/);
    expect(container.querySelector('[data-auto-bar="forward"]')?.textContent).toMatch(/3\/40/);
    const bar = container.querySelector('[data-auto-bar="forward"] [role="progressbar"]');
    expect(bar?.getAttribute("aria-valuenow")).toBe("3");
    expect(bar?.getAttribute("aria-valuemax")).toBe("40");
  });

  it("says the forward bar cleared once 40 trades pass with PF above the bar", async () => {
    api.brain.mockResolvedValue({
      preset: {
        ...PRESET,
        basis: { ...PRESET.basis, trades: 44 },
        forward: { ...PRESET.forward, trades: 44, profit_factor: 1.9, clears: true, text: "forward: 44 closed · PF 1.90 · clears" },
      },
      risk_now: MODE.risk_now,
      auto_mode: "auto",
      auto_changes: MODE.changes,
    });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-progress]")).not.toBeNull());
    expect(container.querySelector("[data-auto-progress-headline]")?.textContent).toMatch(/forward bar cleared \(44\/40 closed/);
    expect(container.querySelector('[data-auto-bar="forward"]')?.className).toMatch(/clears/);
  });

  it("shows today's paper book sentence and numbers from the brain payload", async () => {
    api.brain.mockResolvedValue({
      preset: PRESET,
      risk_now: MODE.risk_now,
      auto_mode: "auto",
      auto_changes: MODE.changes,
      today: { trades: 2, wins: 1, losses: 1, pnl: -12.5, best: 46.3, worst: -58.8, sentence: "2 trades today: 1 won, 1 lost, down 13.", day: "2026-12-21" },
    });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-today]")).not.toBeNull());
    const card = container.querySelector("[data-auto-trading-today]") as HTMLElement;
    expect(card.getAttribute("data-today-trades")).toBe("2");
    expect(card.getAttribute("data-today-pnl")).toBe("-12.5");
    expect(card.textContent).toMatch(/2 trades today: 1 won, 1 lost, down 13\./);
    expect(card.textContent).toMatch(/2026-12-21/);
    expect(card.textContent).toMatch(/-12\.5/);
    expect(card.textContent).toMatch(/1 \/ 1/);
  });

  it("hides the today card when the payload has no today summary", async () => {
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector("[data-auto-trading-preset] .auto-grid")).not.toBeNull());
    expect(container.querySelector("[data-auto-trading-today]")).toBeNull();
  });

  it("switches mode through the saved api", async () => {
    api.setAutoMode.mockResolvedValue({ ...MODE, mode: "manual" });
    const { container } = render(
      <ToastProvider>
        <AutoTrading />
      </ToastProvider>,
    );
    await waitFor(() => expect(container.querySelector('[data-auto-trading-mode="manual"]')).not.toBeNull());
    await act(async () => {
      (container.querySelector('[data-auto-trading-mode="manual"]') as HTMLButtonElement).click();
    });
    expect(api.setAutoMode).toHaveBeenCalledWith("manual");
  });
});

describe("presetProgress", () => {
  it("counts trades to go for both gates", () => {
    const out = presetProgress(PRESET);
    expect(out?.samplePct).toBe(30);
    expect(out?.sampleToGo).toBe(7);
    expect(out?.forwardPct).toBe(8);
    expect(out?.forwardToGo).toBe(37);
    expect(out?.headline).toMatch(/next evaluation after 7 more closed trades/);
  });

  it("moves to the forward gate once the sample is ready and flags a PF miss", () => {
    const ready = presetProgress({ ...PRESET, basis: { ...PRESET.basis, trades: 12 }, forward: { ...PRESET.forward, trades: 12 } });
    expect(ready?.sampleToGo).toBe(0);
    expect(ready?.headline).toMatch(/sample ready · forward bar needs 28 more closed trades \(12\/40\)/);
    const miss = presetProgress({ ...PRESET, basis: { ...PRESET.basis, trades: 40 }, forward: { ...PRESET.forward, trades: 40, clears: false } });
    expect(miss?.headline).toMatch(/forward bar reached 40\/40 but PF is not above/);
    expect(presetProgress(null)).toBeNull();
  });
});

describe("idle reason", () => {
  const base = {
    status: "running",
    data: { quality: "ok", last_bar_ts: "2026-12-20T23:12:00+00:00" },
    session: { is_open: true },
    strategy: { timeframe: "4h" },
    chart: { timeframe: "1m" },
    risk: { block_reason: null, blocked: false },
  } as never;

  it("says feed down when the data is stale", () => {
    expect(idleReason({ ...(base as object), data: { quality: "stale", last_bar_ts: null } } as never)?.code).toBe("feed_down");
  });

  it("says market closed outside the session", () => {
    expect(idleReason({ ...(base as object), session: { is_open: false } } as never)?.code).toBe("weekend");
  });

  it("says waiting for candle close with minutes left", () => {
    const now = Date.parse("2026-12-20T23:10:00Z");
    const out = idleReason(base, now);
    expect(out?.code).toBe("waiting_candle");
    expect(out?.text).toMatch(/4h candle closes in 50 min \(00:00 UTC\)/);
  });

  it("says no signal just after the candle closes", () => {
    const now = Date.parse("2026-12-20T23:59:30Z");
    expect(idleReason(base, now)?.code).not.toBe("waiting_candle");
  });

  it("stays silent when a block reason already explains the pause", () => {
    expect(idleReason({ ...(base as object), risk: { block_reason: "stale_data", blocked: true } } as never)).toBeNull();
  });
});
