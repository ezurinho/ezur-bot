import { describe, expect, it } from "vitest";

import { dailyPercentLabel } from "../pages/SimpleDashboard";

describe("the Today percentage", () => {
  it("does not turn a small gain or loss into zero", () => {
    expect(dailyPercentLabel(0.04)).toBe("under 1% up");
    expect(dailyPercentLabel(-0.04)).toBe("under 1% down");
  });

  it("keeps normal values whole and signed", () => {
    expect(dailyPercentLabel(2.4)).toBe("+2%");
    expect(dailyPercentLabel(-2.4)).toBe("-2%");
    expect(dailyPercentLabel(0)).toBe("0%");
  });
});
