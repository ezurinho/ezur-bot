import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({ api: {} }));

import { endExposureNote } from "../pages/Lab";

describe("exposure at the end of a backtest", () => {
  it("It doesn't say anything if the run ended flat.", () => {
    expect(endExposureNote({ open_position: null, pending_orders: 0 })).toBeNull();
  });

  it("clarifies that an open position does not enter the metrics", () => {
    const note = endExposureNote({ open_position: { symbol: "BTC" }, pending_orders: 0 });
    expect(note).toContain("BTC");
    expect(note).toContain("The run ended with an open position in BTC: that result is not included in the curve or metrics.");
  });

  it("also lists orders that were never executed", () => {
    const note = endExposureNote({ open_position: null, pending_orders: 2 });
    expect(note).toContain("2 orders pendientes");
  });
});