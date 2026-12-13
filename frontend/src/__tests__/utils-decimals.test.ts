import { describe, expect, it } from "vitest";

import { formatValue } from "../utils";

describe("the requested decimals reach the screen", () => {
  it("a price is not rounded to a whole number", () => {
    // An entry price of 60,371.20 rendered as 60,371 is a different number.
    expect(formatValue(60371.2, "price", 2)).toMatch(/60[.,\s]?371[.,]20/);
    expect(formatValue(0.5, "price", 2)).toMatch(/0[.,]50/);
  });

  it("a percentage below one is not painted as zero", () => {
    expect(formatValue(0.43, "pct")).toMatch(/0[.,]43%/);
  });

  it("zero decimals still group the number", () => {
    expect(formatValue(60371.2, "price", 0)).toMatch(/60[.,\s]?371/);
  });

  it("the percentage and the price share one separator", () => {
    const price = formatValue(0.43, "price");
    expect(formatValue(0.43, "pct")).toBe(`${price}%`);
  });
});
