import { fireEvent, render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));
const api = vi.hoisted(() => ({
  config: vi.fn(),
  riskAutoPreview: vi.fn(),
  brain: vi.fn(),
  panicOn: vi.fn(),
  panicOff: vi.fn(),
  autostart: vi.fn(),
  setAutostart: vi.fn(),
  riskAutoApply: vi.fn(),
}));

vi.mock("../store", () => ({ useStore: () => ({ snapshot: store.snapshot }) }));
vi.mock("../api", () => ({ api }));

import { UiModeProvider } from "../mode";
import { ThemeProvider } from "../theme";
import { ToastProvider } from "../toast";
import { SimpleSettings } from "../pages/SimpleSettings";

function snapshot(effectiveRisk: number): SnapshotData {
  return {
    risk: {
      equity: 25000,
      limits: { risk_per_trade_pct: effectiveRisk },
    },
  } as unknown as SnapshotData;
}

function renderSettings() {
  return render(
    <ThemeProvider>
      <UiModeProvider>
        <ToastProvider>
          <SimpleSettings />
        </ToastProvider>
      </UiModeProvider>
    </ThemeProvider>,
  );
}

describe("Simple settings: effective risk", () => {
  beforeEach(() => {
    window.localStorage.clear();
    api.config.mockReset();
    api.riskAutoPreview.mockReset();
    api.riskAutoApply.mockReset();
    api.riskAutoPreview.mockResolvedValue({
      risk_per_trade_pct: 1,
      max_daily_loss_pct: 3,
      max_trades_per_day: 3,
      no_trade_after_consecutive_losses: 0,
      cooldown_minutes: 0,
      max_concurrent_positions: 1,
      reasons: ["normal band: base preset"],
    });
    api.config.mockResolvedValue({
      risk: { risk_per_trade_pct: 1, max_daily_loss_pct: 3, max_trades_per_day: 8 },
    });
  });

  it("explains that the motor uses less risk than configured", async () => {
    store.snapshot = snapshot(0.25);
    const { container } = renderSettings();

    await waitFor(() =>
      expect(container.querySelector("[data-effective-risk]")).not.toBeNull(),
    );
    const note = container.querySelector("[data-effective-risk]")?.textContent ?? "";
    expect(note).toMatch(/0[.,]25 % effective/);
    expect(note).toMatch(/1 % configured/);
  });

  it("The note does not appear when the cash matches the configured value.", async () => {
    store.snapshot = snapshot(1);
    const { container } = renderSettings();

    await waitFor(() =>
      expect(container.querySelectorAll("input[type='range']").length).toBe(3),
    );
    expect(container.querySelector("[data-effective-risk]")).toBeNull();
  });

  it("turns the RGB hue cycle on and off from Essential settings", async () => {
    store.snapshot = snapshot(1);
    const { container } = renderSettings();
    const toggle = (await waitFor(() => {
      const node = container.querySelector("[data-rgb-toggle]") as HTMLButtonElement | null;
      expect(node).not.toBeNull();
      return node as HTMLButtonElement;
    })) as HTMLButtonElement;
    expect(toggle.getAttribute("aria-checked")).toBe("false");

    fireEvent.click(toggle);

    await waitFor(() => expect(toggle.getAttribute("aria-checked")).toBe("true"));
    expect(document.documentElement.dataset.theme).toBe("rgb");
    expect(container.querySelector("[data-rgb-card]")?.textContent).toContain("cycling");

    fireEvent.click(toggle);

    await waitFor(() => expect(toggle.getAttribute("aria-checked")).toBe("false"));
    expect(document.documentElement.dataset.theme).toBe("wraith");
  });
});