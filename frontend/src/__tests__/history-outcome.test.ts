import { describe, expect, it } from "vitest";

import { filterByOutcome } from "../pages/History";

const rows = [
  { id: 1, pnl_net: 12 },
  { id: 2, pnl_net: -4 },
  { id: 3, pnl_net: 0 },
  { id: 4, pnl_net: null },
  { id: 5, pnl_net: 6 },
];

describe("record outcome filter", () => {
  it("all leaves every row in place", () => {
    expect(filterByOutcome(rows, "all")).toHaveLength(5);
  });

  it("wins keeps only measured positive results", () => {
    expect(filterByOutcome(rows, "wins").map((row) => row.id)).toEqual([1, 5]);
  });

  it("losses keeps only measured negative results", () => {
    expect(filterByOutcome(rows, "losses").map((row) => row.id)).toEqual([2]);
  });

  it("does not treat a flat or missing result as win or loss", () => {
    expect(filterByOutcome(rows, "wins").some((row) => row.id === 3)).toBe(false);
    expect(filterByOutcome(rows, "losses").some((row) => row.id === 4)).toBe(false);
    expect(filterByOutcome([], "wins")).toEqual([]);
  });
});
