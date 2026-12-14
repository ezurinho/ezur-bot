import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const { refresh } = vi.hoisted(() => ({ refresh: vi.fn() }));

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: null,
    connection: "closed",
    error: "Failed to fetch",
    lastUpdate: null,
    refresh,
  }),
}));

vi.mock("../api", () => ({
  api: { trades: () => new Promise(() => undefined) },
}));

import { SimpleDashboard } from "../pages/SimpleDashboard";
import { UiModeProvider } from "../mode";

describe("SimpleDashboard without a server", () => {
  it("names the error and gives one retry action", () => {
    render(
      <UiModeProvider>
        <SimpleDashboard />
      </UiModeProvider>,
    );
    const alert = screen.getByRole("alert");
    expect(alert).toHaveAttribute("data-start-error");
    expect(alert).toHaveTextContent("The dashboard cannot reach the local server.");
    expect(alert).toHaveTextContent("Start ezur.exe");
    expect(alert).toHaveTextContent("This page has not placed an order.");
    expect(screen.getByText("Failed to fetch")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(refresh).toHaveBeenCalledTimes(1);
  });
});
