import { describe, expect, it } from "vitest";

import type { JournalEntry } from "../api";
import { filterByDay } from "../pages/History";
import {
  buildWeekReview,
  weekReviewText,
  weekStart,
} from "../weekReview";

function entry(trade_id: number, tags: string[]): JournalEntry {
  return { trade_id, note: "", tags, updated_ts: "2026-12-16T10:00:00Z" };
}

const rows = [
  { id: 1, closed_ts: "2026-12-15T10:00:00Z", pnl_net: 10, exit_reason: "target" },
  { id: 2, closed_ts: "2026-12-15T11:00:00Z", pnl_net: -4, exit_reason: "stop" },
  { id: 3, closed_ts: "2026-12-16T09:00:00Z", pnl_net: 6, exit_reason: "target" },
  { id: 4, closed_ts: "2026-12-09T12:00:00Z", pnl_net: 2, exit_reason: "target" },
  { id: 5, closed_ts: "2026-12-08T12:00:00Z", pnl_net: -1, exit_reason: "stop" },
  { id: 6, closed_ts: "2026-12-01T12:00:00Z", pnl_net: 99, exit_reason: "target" },
  { id: 7, closed_ts: null, pnl_net: 5, exit_reason: "manual" },
];

const journal: Record<string, JournalEntry> = {
  "1": entry(1, ["fomo", "breakout"]),
  "2": entry(2, ["fomo", "early"]),
  "3": entry(3, ["breakout"]),
};

describe("week in review", () => {
  it("weeks start on Monday 00:00 UTC", () => {
    expect(weekStart(new Date("2026-12-16T15:00:00Z")).toISOString()).toBe(
      "2026-12-14T00:00:00.000Z",
    );
    // Sunday belongs to the week that started the Monday before.
    expect(weekStart(new Date("2026-12-20T23:59:00Z")).toISOString()).toBe(
      "2026-12-14T00:00:00.000Z",
    );
  });

  it("compares this week with the previous one and ignores older rows", () => {
    const review = buildWeekReview(rows, journal, new Date("2026-12-16T12:00:00Z"));
    expect(review.hasData).toBe(true);
    const week = review.thisWeek;
    expect(week.trades).toBe(3);
    expect(week.net).toBeCloseTo(12);
    expect(week.winRate).toBeCloseTo(2 / 3);
    expect(week.profitFactor).toBeCloseTo(4);
    expect(week.best).toBe(10);
    expect(week.worst).toBe(-4);
    expect(week.topExit).toBe("target");
    expect(week.bestTag).toBe("breakout");
    expect(week.worstTag).toBe("early");

    const last = review.lastWeek;
    expect(last.trades).toBe(2);
    expect(last.net).toBeCloseTo(1);
    expect(last.winRate).toBeCloseTo(0.5);
    expect(last.profitFactor).toBeCloseTo(2);
    expect(last.best).toBe(2);
    expect(last.worst).toBe(-1);
    expect(last.bestTag).toBeNull();
    expect(last.worstTag).toBeNull();
  });

  it("says there is no data instead of painting zeros", () => {
    const review = buildWeekReview([], {}, new Date("2026-12-16T12:00:00Z"));
    expect(review.hasData).toBe(false);
    expect(review.thisWeek.net).toBeNull();
    expect(review.thisWeek.winRate).toBeNull();
    expect(review.thisWeek.profitFactor).toBeNull();
    expect(weekReviewText(review)).toContain("No closed trades in this week");
  });

  it("plain text names both weeks and their numbers", () => {
    const review = buildWeekReview(rows, journal, new Date("2026-12-16T12:00:00Z"));
    const text = weekReviewText(review);
    expect(text).toContain("ezur bot week in review");
    expect(text).toContain("This week (2026-12-14 to 2026-12-21): 3 trades · net +12");
    expect(text).toContain("Last week (2026-12-07 to 2026-12-14): 2 trades · net +1");
    expect(text).toContain("best tag: breakout · worst tag: early");
    expect(text).toContain("made by ezur");
  });

  it("filterByDay keeps only rows closed on that UTC day", () => {
    expect(filterByDay(rows, null)).toHaveLength(rows.length);
    expect(filterByDay(rows, "2026-12-15").map((row) => row.id)).toEqual([1, 2]);
    expect(filterByDay(rows, "2026-12-31")).toEqual([]);
  });
});
