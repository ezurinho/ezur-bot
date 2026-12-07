import { describe, expect, it } from "vitest";

import { rejectionAge } from "../rejectionAge";

const NOW = Date.parse("2026-12-04T12:00:00Z");

function ago(ms: number): string {
  return new Date(NOW - ms).toISOString();
}

describe("age of the latest rejection", () => {
  it("under one minute it is read as <1m", () => {
    expect(rejectionAge(ago(30_000), NOW)).toBe("<1m");
  });

  it("minutes are read in minutes", () => {
    expect(rejectionAge(ago(3 * 60_000), NOW)).toBe("3m");
  });

  it("hours are read in hours", () => {
    expect(rejectionAge(ago(2 * 3_600_000), NOW)).toBe("2h");
  });

  it("days are read in days", () => {
    expect(rejectionAge(ago(3 * 86_400_000), NOW)).toBe("3d");
  });

  it("a broken brand is ageless", () => {
    expect(rejectionAge("it is not a date", NOW)).toBeNull();
  });

  it("without a brand there is no age", () => {
    expect(rejectionAge(null, NOW)).toBeNull();
    expect(rejectionAge(undefined, NOW)).toBeNull();
  });

  it("a brand very far in the future cannot be invented", () => {
    expect(rejectionAge(ago(-2 * 3_600_000), NOW)).toBeNull();
  });

  it("a small gap is counted as recent", () => {
    expect(rejectionAge(ago(-30_000), NOW)).toBe("<1m");
  });
});