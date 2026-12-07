import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const api = vi.hoisted(() => ({
  bot: vi.fn(),
  closePosition: vi.fn(),
  cancelOrders: vi.fn(),
  emergency: vi.fn(),
}));

vi.mock("../api", () => ({ api }));

import { DispatchButton } from "../components/Controls";
import { ToastProvider } from "../toast";

function renderButton() {
  render(
    <ToastProvider>
      <DispatchButton action="cancel" label="Cancel orders" />
    </ToastProvider>,
  );
}

beforeEach(() => {
  api.cancelOrders.mockReset();
});

describe("cancel orders tells what really happened", () => {
  it("with empty queue it does not announce a cancellation", async () => {
    api.cancelOrders.mockResolvedValue({ cancelled: false, count: 0 });
    renderButton();
    fireEvent.click(screen.getByRole("button", { name: "Cancel orders" }));
    await waitFor(() => {
      expect(screen.getByText("There were no pending orders")).toBeInTheDocument();
    });
    expect(screen.queryByText("Canceled orders")).not.toBeInTheDocument();
  });

  it("with a pending order it says how many it canceled", async () => {
    api.cancelOrders.mockResolvedValue({ cancelled: true, count: 2 });
    renderButton();
    fireEvent.click(screen.getByRole("button", { name: "Cancel orders" }));
    await waitFor(() => {
      expect(screen.getByText("Canceled orders")).toBeInTheDocument();
    });
    expect(screen.getByText("2 orders pendientes.")).toBeInTheDocument();
  });
});