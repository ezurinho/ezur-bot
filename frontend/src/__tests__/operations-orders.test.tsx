import { render, screen, within } from "@testing-library/react";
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

describe("Operations orders", () => {
  it("does not read a blank stop or target as a price of zero", () => {
    // Number("") is 0: a hand-edited or half-written order showed a real
    // $0.00 stop, which reads as a stop at the entry price.
    store.snapshot = {
      day_stats: { trades: 0 },
      risk: {
        daily_pnl: 0,
        open_risk: 0,
        limits: { max_trades_per_day: 5, daily_loss_limit: -750 },
      },
      position: null,
      orders: [
        {
          id: "o1",
          symbol: "BTC",
          side: "buy",
          units: 1,
          kind: "limit",
          price: 100,
          status: "pending",
          created_ts: new Date(Date.now() - 200_000).toISOString(),
          stop_price: "",
          target_price: " ",
        },
      ],
    } as unknown as SnapshotData;

    render(
      <ToastProvider>
        <OperationsPage />
      </ToastProvider>,
    );

    const row = screen.getByText("BTC").closest("tr");
    expect(row).not.toBeNull();
    const cells = within(row as HTMLElement);
    expect(cells.queryByText("0.00")).toBeNull();
    expect(cells.getAllByText("—").length).toBeGreaterThanOrEqual(2);
    // The quiet order also says how long it has been waiting.
    expect(cells.getByText("3 min ago")).toBeTruthy();
  });
});
