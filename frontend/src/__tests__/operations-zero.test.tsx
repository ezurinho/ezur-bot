import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SnapshotData } from "../types";

const store = vi.hoisted(() => ({ snapshot: null as unknown }));

vi.mock("../store", () => ({
  useStore: () => ({
    snapshot: store.snapshot,
    connection: "open",
    error: null,
    refresh: () => undefined,
  }),
}));

import { ToastProvider } from "../toast";
import { OperationsPage } from "../pages/Operations";

describe("Operations con el tope diario apagado", () => {
  it("dice sin tope en vez de un maximo de cero", () => {
    store.snapshot = {
      day_stats: { trades: 5 },
      risk: {
        daily_pnl: 0,
        open_risk: 0,
        limits: { max_trades_per_day: 0, daily_loss_limit: -750 },
      },
      position: null,
      orders: [],
    } as unknown as SnapshotData;

    render(
      <ToastProvider>
        <OperationsPage />
      </ToastProvider>,
    );

    expect(screen.getByText(/5 \u00b7 sin tope/)).toBeTruthy();
    expect(screen.queryByText(/\/ 0/)).toBeNull();
  });
});
