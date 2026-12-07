import { describe, expect, it } from "vitest";

import { effectiveRiskNote } from "../effectiveRisk";

describe("effective risk note", () => {
  it("explains the two figures when the promotion reduces the risk", () => {
    const note = effectiveRiskNote(1, 0.25) ?? "";
    expect(note).toMatch(/0[.,]25 % effective/);
    expect(note).toMatch(/1 % configured/);
  });

  it("accepts the decimal point that the form writes", () => {
    expect(effectiveRiskNote("1,0", 0.25)).toContain("configured");
  });

  it("It doesn't matter when they match or the data is not valid", () => {
    expect(effectiveRiskNote(1, 1)).toBeNull();
    expect(effectiveRiskNote(1, 1.0005)).toBeNull();
    expect(effectiveRiskNote("", 0.25)).toBeNull();
    expect(effectiveRiskNote(1, undefined)).toBeNull();
  });
});