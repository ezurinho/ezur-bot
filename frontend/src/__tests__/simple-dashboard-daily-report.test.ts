import { describe, expect, it, vi } from "vitest";

import {
  dailyReportText,
  downloadDailyReport,
  localDay,
  sessionDay,
  type DailyReportRecap,
  type DailyReportSession,
} from "../dailyReport";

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
    expect(text).toContain("Win rate: 67% (2 of 3 measured)");
    expect(text).toContain("Most common close: target");
    expect(text).toContain("Paper trading only.");
    expect(text).toContain("made by ezur");
  });

  it("uses the local calendar day instead of the UTC day", () => {
    const localOnly = {
      getFullYear: () => 2026,
      getMonth: () => 11,
      getDate: () => 11,
      toISOString: () => {
        throw new Error("the report must not use the UTC day");
      },
    } as unknown as Date;
    expect(localDay(localOnly)).toBe("2026-12-11");
  });

  it("rounds money in the report instead of printing float noise", () => {
    const noisy = {
      ...recap,
      best: 0.1 + 0.2,
      worst: -0.05,
      fees: 0.1,
      gross: 0.1 + 0.2,
    };
    const text = dailyReportText(noisy, "2026-12-11");
    expect(text).toContain("Best: 0.3");
    expect(text).toContain("Worst: -0.05");
    expect(text).toContain("Net: 0.2");
    expect(text).not.toContain("30000000000000004");
  });

  it("does not invent a win rate when no result was measured", () => {
    const text = dailyReportText(
      { ...recap, wins: 0, losses: 0, unmeasured: 3 },
      "2026-12-11",
    );
    expect(text).toContain("Win rate: —");
  });

  it("does not turn a missing close reason into a word", () => {
    expect(dailyReportText({ ...recap, mainReason: null }, "2026-12-11"))
      .toContain("Most common close: none");
  });

  const session: DailyReportSession = {
    label: "Tokyo",
    utc: "00:00 → 09:00",
    local: "09:00 → 18:00",
  };

  it("names the session that the numbers cover", () => {
    const text = dailyReportText(recap, "2026-12-11", session);
    expect(text).toContain("Session: Tokyo");
    expect(text).toContain("Window: 00:00 → 09:00 UTC (09:00 → 18:00 local)");
  });

  it("takes the report day from the session start in UTC", () => {
    expect(sessionDay("2026-12-11T00:00:00Z")).toBe("2026-12-11");
    expect(sessionDay("2026-12-11T23:00:00-05:00")).toBe("2026-12-12");
    expect(sessionDay(null)).toBeNull();
    expect(sessionDay("junk")).toBeNull();
  });
});

describe("daily report download", () => {
  it("removes the link and keeps the blob url until after the click", () => {
    vi.useFakeTimers();
    const url = URL as unknown as Record<string, unknown>;
    const originalCreate = url.createObjectURL;
    const originalRevoke = url.revokeObjectURL;
    const create = vi.fn(() => "blob:report");
    const revoke = vi.fn();
    url.createObjectURL = create;
    url.revokeObjectURL = revoke;
    const anchor = document.createElement("a");
    const click = vi.fn();
    anchor.click = click;
    const createElement = vi.spyOn(document, "createElement").mockReturnValue(anchor);
    try {
      downloadDailyReport(recap, "2026-12-11", {
        label: "Tokyo",
        utc: "00:00 → 09:00",
        local: "09:00 → 18:00",
      });
      expect(create).toHaveBeenCalledTimes(1);
      expect(click).toHaveBeenCalledTimes(1);
      expect(document.body.contains(anchor)).toBe(false);
      // Revoking in the same task can cancel the download in Firefox.
      expect(revoke).not.toHaveBeenCalled();
      vi.advanceTimersByTime(1000);
      expect(revoke).toHaveBeenCalledWith("blob:report");
    } finally {
      createElement.mockRestore();
      if (originalCreate === undefined) delete url.createObjectURL;
      else url.createObjectURL = originalCreate;
      if (originalRevoke === undefined) delete url.revokeObjectURL;
      else url.revokeObjectURL = originalRevoke;
      vi.useRealTimers();
    }
  });
});
