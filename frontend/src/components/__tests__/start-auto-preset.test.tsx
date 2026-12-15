import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  riskAutoPreview: vi.fn(),
  riskAutoApply: vi.fn(),
}));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("../../api", () => ({ api }));
vi.mock("../../store", () => ({ useStore: () => ({ refresh }) }));

import { ToastProvider } from "../../toast";
import { AutoPresetStrip } from "../AutoPresetStrip";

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

function renderStrip() {
  return render(
    <ToastProvider>
      <AutoPresetStrip />
    </ToastProvider>,
  );
}

describe("Auto preset strip on Start", () => {
  beforeEach(() => {
    api.riskAutoPreview.mockReset();
    api.riskAutoApply.mockReset();
    refresh.mockReset();
  });

  it("shows the proposal in one line without saving anything", async () => {
    api.riskAutoPreview.mockResolvedValue(PRESET);
    const { container } = renderStrip();
    const strip = await waitFor(() => {
      const node = container.querySelector("[data-start-auto]");
      if (!node) throw new Error("strip not rendered");
      return node as HTMLElement;
    });
    const values = strip.querySelector("[data-start-auto-values]")?.textContent ?? "";
    expect(values).toContain("risk 0.5%");
    expect(values).toContain("daily loss 2%");
    expect(values).toContain("trades 2/day");
    expect(values).toContain("brake 2 losses");
    expect(values).toContain("cooldown 60 min");
    expect(strip.querySelector("[data-start-auto-why]")?.textContent).toContain("low win rate");
    expect(api.riskAutoApply).not.toHaveBeenCalled();
    expect(strip.querySelector("[data-start-auto-apply]")?.textContent).toContain("use this preset");
  });

  it("saves the preset, refreshes the store and says it is applied", async () => {
    api.riskAutoPreview.mockResolvedValue(PRESET);
    api.riskAutoApply.mockResolvedValue({ preset: PRESET, config: { risk: {} } });
    const { container } = renderStrip();
    const button = await waitFor(() => {
      const node = container.querySelector("[data-start-auto-apply]") as HTMLButtonElement | null;
      if (!node) throw new Error("button not rendered");
      return node;
    });
    fireEvent.click(button);
    await waitFor(() => expect(api.riskAutoApply).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    await waitFor(() =>
      expect(container.querySelector("[data-start-auto-state]")?.textContent).toContain("saved"),
    );
    expect(button.textContent).toContain("apply again");
    expect(screen.getByText("Auto preset applied")).toBeInTheDocument();
  });

  it("shows the apply error next to the preset and keeps the button", async () => {
    api.riskAutoPreview.mockResolvedValue(PRESET);
    api.riskAutoApply.mockRejectedValue(new Error("422: risk out of range"));
    const { container } = renderStrip();
    const button = await waitFor(() => {
      const node = container.querySelector("[data-start-auto-apply]") as HTMLButtonElement | null;
      if (!node) throw new Error("button not rendered");
      return node;
    });
    fireEvent.click(button);
    await waitFor(() =>
      expect(container.querySelector("[data-start-auto-error]")?.textContent).toContain(
        "422: risk out of range",
      ),
    );
    expect(refresh).not.toHaveBeenCalled();
    expect(container.querySelector("[data-start-auto-apply]")).not.toBeNull();
    expect(container.querySelector("[data-start-auto-values]")?.textContent).toContain("risk 0.5%");
  });

  it("stays out of the way when the preview fails", async () => {
    api.riskAutoPreview.mockRejectedValue(new Error("503: history is locked"));
    const { container } = renderStrip();
    const line = await waitFor(() => {
      const node = container.querySelector("[data-start-auto-error]");
      if (!node) throw new Error("error not rendered");
      return node;
    });
    expect(line.textContent).toContain("auto preset unavailable");
    expect(line.textContent).toContain("503: history is locked");
    expect(container.querySelector("[data-start-auto-apply]")).toBeNull();
  });
});
