import { act, fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  config: vi.fn(),
  patchConfig: vi.fn(),
  riskAutoPreview: vi.fn(),
  brain: vi.fn(),
  panicOn: vi.fn(),
  panicOff: vi.fn(),
  autostart: vi.fn(),
  setAutostart: vi.fn(),
  riskAutoApply: vi.fn(),
}));

vi.mock("../api", () => ({ api }));
vi.mock("../store", () => ({ useStore: () => ({ snapshot: null }) }));

import { UiModeProvider } from "../mode";
import { ToastProvider } from "../toast";
import { SimpleSettings } from "../pages/SimpleSettings";

const PRESET = {
  risk_per_trade_pct: 0.5,
  max_daily_loss_pct: 2,
  max_trades_per_day: 2,
  no_trade_after_consecutive_losses: 2,
  cooldown_minutes: 60,
  max_concurrent_positions: 1,
  reasons: [
    "low win rate: half size, two trades and a cooldown after two losses",
    "high dispersion of the results: half size until they are steadier",
  ],
};

function renderSettings() {
  return render(
    <UiModeProvider>
      <ToastProvider>
        <SimpleSettings />
      </ToastProvider>
    </UiModeProvider>,
  );
}

describe("Simple settings: auto preset", () => {
  beforeEach(() => {
    window.localStorage.clear();
    api.config.mockReset();
    api.patchConfig.mockReset();
    api.riskAutoPreview.mockReset();
    api.riskAutoApply.mockReset();
    api.config.mockResolvedValue({
      risk: { risk_per_trade_pct: 1, max_daily_loss_pct: 3, max_trades_per_day: 3 },
    });
    api.riskAutoPreview.mockResolvedValue(PRESET);
  });

  it("shows the proposed numbers and the reasons without saving anything", async () => {
    const { container } = renderSettings();
    await waitFor(() => expect(container.querySelector("[data-auto-preset] dd")).not.toBeNull());

    const card = container.querySelector("[data-auto-preset]") as HTMLElement;
    expect(card.textContent).toContain("0.5%");
    expect(card.textContent).toContain("2%");
    expect(card.textContent).toContain("60 min");
    expect(card.textContent).toContain("low win rate");
    expect(card.textContent).toContain("high dispersion");
    // Preview only: nothing is written until the button is pressed.
    expect(api.riskAutoApply).not.toHaveBeenCalled();
    expect(api.patchConfig).not.toHaveBeenCalled();
    expect(card.querySelector("[data-auto-apply]")).not.toBeNull();
    expect(card.querySelector("[data-auto-apply]")?.textContent).toContain("use this preset");
  });

  it("applies the preset and moves the sliders to the saved values", async () => {
    api.riskAutoApply.mockResolvedValue({
      preset: PRESET,
      config: { risk: { risk_per_trade_pct: 0.5, max_daily_loss_pct: 2, max_trades_per_day: 2 } },
    });
    const { container } = renderSettings();
    const button = await waitFor(() => {
      const node = container.querySelector("[data-auto-apply]") as HTMLButtonElement | null;
      if (!node) throw new Error("button not up yet");
      return node;
    });
    await act(async () => {
      fireEvent.click(button);
    });

    expect(api.riskAutoApply).toHaveBeenCalledTimes(1);
    await waitFor(() =>
      expect(container.textContent).toContain("Auto preset applied. It is used in the next operation."),
    );
    const range = container.querySelector('input[name="risk_per_trade_pct"]') as HTMLInputElement;
    expect(range.value).toBe("0.5");
    const trades = container.querySelector('input[name="max_trades_per_day"]') as HTMLInputElement;
    expect(trades.value).toBe("2");
  });

  it("shows the error when the history cannot be read, and the form still works", async () => {
    api.riskAutoPreview.mockRejectedValue(new Error("503: history is locked"));
    const { container } = renderSettings();
    await waitFor(() =>
      expect(container.querySelector("[data-auto-error]")?.textContent).toContain("history is locked"),
    );
    expect(container.querySelector("[data-auto-apply]")).toBeNull();
    expect(container.querySelector('input[name="risk_per_trade_pct"]')).not.toBeNull();
  });

  it("reports a failure when applying is rejected", async () => {
    api.riskAutoApply.mockRejectedValue(new Error("422: risk out of range"));
    const { container } = renderSettings();
    const button = await waitFor(() => {
      const node = container.querySelector("[data-auto-apply]") as HTMLButtonElement | null;
      if (!node) throw new Error("button not up yet");
      return node;
    });
    await act(async () => {
      fireEvent.click(button);
    });
    await waitFor(() =>
      expect(container.querySelector("[data-auto-error]")?.textContent).toContain("risk out of range"),
    );
    // The old slider values stay: a rejected apply does not fake a save.
    const range = container.querySelector('input[name="risk_per_trade_pct"]') as HTMLInputElement;
    expect(range.value).toBe("1");
  });
});
