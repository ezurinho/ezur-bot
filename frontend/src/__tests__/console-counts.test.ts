import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({ api: {} }));

import { newestEventAge, levelCounts } from "../pages/Console";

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
    expect(newestEventAge([{ ts: "basura" }, { ts: "2026-12-13T10:03:00Z" }], now)).toBe(
      "2 min ago",
    );
    expect(newestEventAge([{ ts: "basura" }], now)).toBeNull();
    expect(newestEventAge([], now)).toBeNull();
  });

  it("a clock ahead of the event does not say a negative age", () => {
    expect(newestEventAge([{ ts: "2026-12-13T10:06:00Z" }], now)).toBe("just now");
  });
});
