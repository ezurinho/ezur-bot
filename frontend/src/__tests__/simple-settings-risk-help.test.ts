import { describe, expect, it } from "vitest";

import { riskHelp } from "../pages/SimpleSettings";

describe("the settings risk help", () => {
  it("shows the same fractional percentage that the slider sets", () => {
    expect(riskHelp(0.25, 25000)).toContain("At 0.25% of 25,000 that is 63.");
    expect(riskHelp(1.5, 25000)).toContain("At 1.5% of 25,000 that is 375.");
  });
});
