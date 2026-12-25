import { act, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Sidebar, SIMPLE_VIEWS, VIEWS } from "../components/Sidebar";
import { UiModeProvider, useUiMode } from "../mode";
import { ToastProvider } from "../toast";
import { SimpleDashboard } from "../pages/SimpleDashboard";
import { ThemeProvider } from "../theme";
import { SimpleSettings } from "../pages/SimpleSettings";

function ModeProbe() {
  const { mode, setMode } = useUiMode();
  return (
    <>
      <span data-testid="mode">{mode}</span>
      <button type="button" onClick={() => setMode("advanced")}>
        ir a pro
      </button>
    </>
  );
}

describe("interface mode", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("starts easy the first time, without asking anything", () => {
    render(
      <UiModeProvider>
        <ModeProbe />
      </UiModeProvider>,
    );
    expect(screen.getByTestId("mode")).toHaveTextContent("simple");
  });

  it("remember the choice: a UI setting is not lost on reload", () => {
    window.localStorage.setItem("ezur.ui.mode", "advanced");
    render(
      <UiModeProvider>
        <ModeProbe />
      </UiModeProvider>,
    );
    expect(screen.getByTestId("mode")).toHaveTextContent("advanced");
  });

  it("writes preference to localStorage when changing it", () => {
    render(
      <UiModeProvider>
        <ModeProbe />
      </UiModeProvider>,
    );
    act(() => {
      screen.getByRole("button", { name: "ir a pro" }).click();
    });
    expect(window.localStorage.getItem("ezur.ui.mode")).toBe("advanced");
  });

  it("mark the mode in the document so that the CSS can respond", () => {
    render(
      <UiModeProvider>
        <ModeProbe />
      </UiModeProvider>,
    );
    expect(document.documentElement.dataset.uiMode).toBe("simple");
  });

  it("ignore a corrupt value instead of breaking the page", () => {
    window.localStorage.setItem("ezur.ui.mode", "ultra");
    render(
      <UiModeProvider>
        <ModeProbe />
      </UiModeProvider>,
    );
    expect(screen.getByTestId("mode")).toHaveTextContent("simple");
  });
});

describe("Sidebar by mode", () => {
  it("basic teaches four views only, no expert screens", () => {
    const { container } = render(<Sidebar active="home" onSelect={() => undefined} simple />);
    const labels = [...container.querySelectorAll(".nav-label")].map((node) => node.textContent);
    expect(labels).toEqual(["Start", "Paper test", "Record", "Settings"]);
    expect(labels).not.toContain("Console");
    expect(labels).not.toContain("Auto Trading");
    expect(SIMPLE_VIEWS.length).toBe(4);
  });

  it("advanced continues teaching all, laboratory included", () => {
    render(<Sidebar active="home" onSelect={() => undefined} />);
    expect(screen.getAllByRole("button").length).toBe(VIEWS.length);
    expect(VIEWS.map((view) => view.id)).toContain("lab");
    expect(VIEWS.map((view) => view.id)).toContain("auto");
  });

  it("the mode is announced in the DOM, not just with color", () => {
    const { container } = render(<Sidebar active="home" onSelect={() => undefined} simple />);
    expect(container.querySelector("nav")?.dataset.mode).toBe("simple");
  });
});

describe("vistas de principiante", () => {
  it("the easy start shows a skeleton instead of inventing figures", async () => {
    // The history and price uploads are pending: the test looks at the
    // first render, and a failing promise afterward would only add act() noise.
    const { api } = await import("../api");
    const tradesSpy = vi.spyOn(api, "trades").mockReturnValue(new Promise(() => {}));
    const chartSpy = vi.spyOn(api, "chart").mockReturnValue(new Promise(() => {}));
    const { container } = render(
      <UiModeProvider>
        <ToastProvider>
          <SimpleDashboard />
        </ToastProvider>
      </UiModeProvider>,
    );
    expect(container.querySelector("[aria-busy='true']")).not.toBeNull();
    expect(container.querySelectorAll(".skeleton").length).toBeGreaterThan(2);
    tradesSpy.mockRestore();
    chartSpy.mockRestore();
  });

  it("simple settings do not show numbers until reading them from the server", async () => {
    const { api } = await import("../api");
    const spy = vi.spyOn(api, "config").mockResolvedValue({
      risk: { risk_per_trade_pct: 1, max_daily_loss_pct: 3, max_trades_per_day: 8 },
    });
    const { container } = render(
      <ThemeProvider>
        <UiModeProvider>
          <ToastProvider>
            <SimpleSettings />
          </ToastProvider>
        </UiModeProvider>
      </ThemeProvider>,
    );
    // A slider with example values ​​reads as if they were real values.
    expect(container.querySelectorAll("input[type='range']").length).toBe(0);
    expect(screen.getByText(/Reading the current bot configuration/)).toBeInTheDocument();
    await waitFor(() =>
      expect(container.querySelectorAll("input[type='range']").length).toBe(3),
    );
    expect(screen.getByText("How much to risk on each trade")).toBeInTheDocument();
    expect(screen.getByText("How much can you lose in a day")).toBeInTheDocument();
    expect(screen.getByText("Maximum trades per day")).toBeInTheDocument();
    expect(screen.getByText(/8 ops/)).toBeInTheDocument();
    // The control must be able to drop exactly to the motor value: with one step
    // which does not reach it, the slider showed 3.25% where the motor had 3%.
    const loss = container.querySelector<HTMLInputElement>("input[name='max_daily_loss_pct']");
    expect(loss?.value).toBe("3");
    spy.mockRestore();
  });
});