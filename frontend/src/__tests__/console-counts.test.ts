import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({ api: {} }));

import { newestEventAge, levelCounts, categoryFilter, consoleText } from "../pages/Console";

const event = (level: string, ts: string) => ({ id: 1, ts, level, category: "bot", message: "" });

describe("console level counts", () => {
  it("the All tab counts the whole list, not a key named todos", () => {
    const counts = levelCounts([
      event("info", "2026-12-13T10:00:00Z"),
      event("info", "2026-12-13T10:00:01Z"),
      event("error", "2026-12-13T10:00:02Z"),
    ]);
    expect(counts.all).toBe(3);
    expect(counts.info).toBe(2);
    expect(counts.error).toBe(1);
    expect(counts.warn).toBe(0);
  });

  it("an unknown level still counts in All but not in a named row", () => {
    const counts = levelCounts([event("debug", "2026-12-13T10:00:00Z")]);
    expect(counts.all).toBe(1);
    expect(counts.info + counts.warn + counts.error).toBe(0);
  });
});

describe("console category filter", () => {
  it("keeps a category that the list still has", () => {
    expect(categoryFilter(["all", "bot", "market"], "market")).toBe("market");
  });

  it("falls back to all when the category rolled out of the last events", () => {
    // The select showed "all" while the state filtered by "market": the list
    // was empty and nothing on screen explained the filter.
    expect(categoryFilter(["all", "bot"], "market")).toBe("all");
  });
});

describe("console text", () => {
  it("writes the visible rows one per line with the exact stamp", () => {
    expect(
      consoleText([
        { id: 2, ts: "2026-12-13T10:00:02Z", level: "warn", category: "feed", message: "late" },
        { id: 1, ts: "2026-12-13T10:00:01Z", level: "info", category: "bot", message: "ok" },
      ]),
    ).toBe(
      "2026-12-13T10:00:02Z warn feed late\n2026-12-13T10:00:01Z info bot ok",
    );
  });

  it("writes an empty string for an empty list", () => {
    expect(consoleText([])).toBe("");
  });
});

describe("console newest event", () => {
  const now = Date.parse("2026-12-13T10:05:00Z");

  it("finds the newest stamp even when the list is out of order", () => {
    expect(
      newestEventAge(
        [
          { ts: "2026-12-13T10:01:00Z" },
          { ts: "2026-12-13T10:03:00Z" },
          { ts: "2026-12-13T10:02:00Z" },
        ],
        now,
      ),
    ).toBe("2 min ago");
  });

  it("ignores an unreadable stamp and says nothing with no readable one", () => {
    expect(newestEventAge([{ ts: "garbage" }, { ts: "2026-12-13T10:03:00Z" }], now)).toBe(
      "2 min ago",
    );
    expect(newestEventAge([{ ts: "garbage" }], now)).toBeNull();
    expect(newestEventAge([], now)).toBeNull();
  });

  it("a clock ahead of the event does not say a negative age", () => {
    expect(newestEventAge([{ ts: "2026-12-13T10:06:00Z" }], now)).toBe("just now");
  });
});
