import { describe, expect, it } from "vitest";

import { dailyLossText, dailyPercentLabel, dailyRoomLeft, dayChangeLabel } from "../pages/SimpleDashboard";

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

describe("the quote day change", () => {
  it("names a real move, a flat day and a missing quote", () => {
    expect(dayChangeLabel(1.234)).toBe("+1.23% today");
    expect(dayChangeLabel(-0.5)).toBe("-0.50% today");
    expect(dayChangeLabel(0)).toBe("flat today");
    expect(dayChangeLabel(null)).toBeNull();
    expect(dayChangeLabel(Number.NaN)).toBeNull();
  });
});

describe("the daily loss wall", () => {
  it("counts down from the limit with today's result", () => {
    expect(dailyRoomLeft(750, -500)).toBe(250);
    expect(dailyRoomLeft(750, 120)).toBe(750);
    expect(dailyRoomLeft(750, -900)).toBe(0);
    expect(dailyRoomLeft(null, -10)).toBeNull();
  });

  it("says the room left, the brake and the reached wall", () => {
    expect(dailyLossText(750, null, -500)).toBe("It can lose at most 750 per day. 250 left.");
    expect(dailyLossText(750, 600, -100)).toContain("size is halved");
    expect(dailyLossText(750, null, -900)).toContain("The daily wall is reached.");
    expect(dailyLossText(null, null, 0)).toContain("did not send the daily loss limit");
  });
});
