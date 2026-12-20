import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  autoMode: vi.fn(),
  setAutoMode: vi.fn(),
}));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("../../api", () => ({ api }));
vi.mock("../../store", () => ({ useStore: () => ({ refresh }) }));

import { ToastProvider } from "../../toast";
import { AutoPresetStrip } from "../AutoPresetStrip";

const MODE = {
  mode: "auto" as "auto" | "manual",
  live: true,
  risk_now: { risk_per_trade_pct: 0.5, max_trades_per_day: 2, max_daily_loss_pct: 2 },
  changes: [
    {
      ts: "2026-12-19T18:30:00+00:00",
      line: "risk 1.0% -> 0.5% · trades/day 3 -> 2",
      changed: { risk_per_trade_pct: [1.0, 0.5] as [number, number] },
      before: {},
      after: {},
      reasons: ["low win rate: half size"],
      numbers: {
        trades: 30,
        win_rate: 32,
        expectancy_r: 0.08,
        profit_factor: 1.05,
        drawdown_pct: 4.5,
        loss_streak: 4,
        volatility: 1.2,
        bucket: "midday",
      },
    },
  ],
};

function renderStrip() {
  return render(
    <ToastProvider>
      <AutoPresetStrip />
    </ToastProvider>,
  );
}

describe("Manual | Auto risk mode on Start", () => {
  beforeEach(() => {
    api.autoMode.mockReset();
    api.setAutoMode.mockReset();
    refresh.mockReset();
    window.localStorage.clear();
  });

  it("opens in Auto by default and shows the live values with no apply button", async () => {
    api.autoMode.mockResolvedValue(MODE);
    const { container } = renderStrip();
    const strip = await waitFor(() => {
      const node = container.querySelector("[data-start-auto]") as HTMLElement | null;
      if (!node) throw new Error("strip not rendered");
      return node;
    });
    expect(strip.getAttribute("data-mode")).toBe("auto");
    expect((container.querySelector("[data-auto-mode-btn='auto']") as HTMLButtonElement).getAttribute("aria-pressed")).toBe("true");
    expect((container.querySelector("[data-auto-mode-btn='manual']") as HTMLButtonElement).getAttribute("aria-pressed")).toBe("false");
    const values = strip.querySelector("[data-start-auto-values]")?.textContent ?? "";
    expect(values).toContain("risk 0.5%");
    expect(values).toContain("daily loss 2%");
    expect(values).toContain("trades 2/day");
    expect(strip.querySelector("[data-start-auto-state]")?.textContent).toContain("Auto is on");
    expect(strip.querySelector("[data-start-auto-why]")?.textContent).toContain("risk 1.0% -> 0.5%");
    expect(strip.querySelector("[data-start-auto-why]")?.textContent).toContain("low win rate");
    expect(container.textContent).not.toMatch(/use this preset/i);
    expect(container.querySelector("[data-start-auto-apply]")).toBeNull();
  });

  it("switches to Manual, saves it on the server and remembers it locally", async () => {
    api.autoMode.mockResolvedValue(MODE);
    api.setAutoMode.mockResolvedValue({ ...MODE, mode: "manual", live: false, changes: [] });
    const { container } = renderStrip();
    const manual = await waitFor(() => {
      const node = container.querySelector("[data-auto-mode-btn='manual']") as HTMLButtonElement | null;
      if (!node) throw new Error("manual button not rendered");
      return node;
    });
    fireEvent.click(manual);
    await waitFor(() => expect(api.setAutoMode).toHaveBeenCalledWith("manual"));
    await waitFor(() => expect(refresh).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(container.querySelector("[data-start-auto]")?.getAttribute("data-mode")).toBe("manual"));
    expect(container.querySelector("[data-start-auto-state]")?.textContent).toContain("Manual:");
    expect(window.localStorage.getItem("ezur.autoMode")).toBe("manual");
    expect(screen.getAllByText("Manual mode on").length).toBeGreaterThan(0);
  });

  it("rolls back to the previous mode when the save fails", async () => {
    api.autoMode.mockResolvedValue(MODE);
    api.setAutoMode.mockRejectedValue(new Error("422: bad mode"));
    const { container } = renderStrip();
    const manual = await waitFor(() => {
      const node = container.querySelector("[data-auto-mode-btn='manual']") as HTMLButtonElement | null;
      if (!node) throw new Error("manual button not rendered");
      return node;
    });
    fireEvent.click(manual);
    await waitFor(() =>
      expect(container.querySelector("[data-start-auto-error]")?.textContent).toContain("422: bad mode"),
    );
    expect(container.querySelector("[data-start-auto]")?.getAttribute("data-mode")).toBe("auto");
    expect(refresh).not.toHaveBeenCalled();
  });

  it("stays out of the way when the mode cannot be read", async () => {
    api.autoMode.mockRejectedValue(new Error("503: history is locked"));
    const { container } = renderStrip();
    const line = await waitFor(() => {
      const node = container.querySelector("[data-start-auto-error]");
      if (!node) throw new Error("error not rendered");
      return node;
    });
    expect(line.textContent).toContain("503: history is locked");
  });
});
