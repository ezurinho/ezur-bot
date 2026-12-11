import { describe, expect, it } from "vitest";

import { dailyReportText, type DailyReportRecap } from "../dailyReport";

const recap: DailyReportRecap = {
  total: 3,
  wins: 2,
  losses: 1,
  unmeasured: 0,
  worst: -12,
  best: 20,
  mainReason: "target",
  fees: 1.5,
  gross: 9.5,
};

describe("daily report text", () => {
  it("states the day, the counts and the net result", () => {
    const text = dailyReportText(recap, "2026-12-11");
    expect(text).toContain("Day: 2026-12-11");
    expect(text).toContain("Operations: 3");
    expect(text).toContain("Wins: 2");
    expect(text).toContain("Losses: 1");
    expect(text).toContain("Net: 8");
    expect(text).toContain("Most common close: target");
    expect(text).toContain("Paper trading only.");
    expect(text).toContain("made by ezur");
  });

  it("does not turn a missing close reason into a word", () => {
    expect(dailyReportText({ ...recap, mainReason: null }, "2026-12-11"))
      .toContain("Most common close: none");
  });
});
