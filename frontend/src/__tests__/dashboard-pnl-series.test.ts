import { describe, expect, it } from "vitest";

import { pnlByClose } from "../pages/Dashboard";

describe("daily P&L KPI series", () => {
  it("It's the equity curve differences, not the equity", () => {
    expect(pnlByClose([25000, 25010, 25000, 25025])).toEqual([10, -10, 25]);
  });

  it("with a single point there is no result to draw", () => {
    expect(pnlByClose([25000])).toBeUndefined();
    expect(pnlByClose([])).toBeUndefined();
  });
});