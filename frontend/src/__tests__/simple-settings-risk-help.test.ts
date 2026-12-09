import { describe, expect, it } from "vitest";

import { riskHelp } from "../pages/SimpleSettings";

describe("the settings risk help", () => {
  it("uses whole percentages and keeps the exact money", () => {
    expect(riskHelp(0.25, 25000)).toContain("Below 1% of 25,000 that is 63.");
    expect(riskHelp(1.5, 25000)).toContain("Between 1% and 2% of 25,000 that is 375.");
    expect(riskHelp(2, 25000)).toContain("At 2% of 25,000 that is 500.");
  });
});
