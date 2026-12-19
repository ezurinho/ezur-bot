import { describe, expect, it } from "vitest";
import { isNewerTag, shouldCheckUpdate, UPDATE_INTERVAL_MS, UPDATE_MIN_GAP_MS } from "../updateSchedule";

describe("update schedule", () => {
  it("checks on open and then never more than once per minute on focus bursts", () => {
    expect(shouldCheckUpdate(null, 1000)).toBe(true);
    expect(shouldCheckUpdate(1000, 1000 + UPDATE_MIN_GAP_MS - 1)).toBe(false);
    expect(shouldCheckUpdate(1000, 1000 + UPDATE_MIN_GAP_MS)).toBe(true);
  });

  it("keeps a ten minute periodic check", () => {
    expect(UPDATE_INTERVAL_MS).toBe(10 * 60 * 1000);
    expect(shouldCheckUpdate(0, UPDATE_INTERVAL_MS)).toBe(true);
  });

  it("shows the update only when the published tag is newer than the running version", () => {
    expect(isNewerTag("v0.2.09", "0.2.08")).toBe(true);
    expect(isNewerTag("0.2.09", "v0.2.08")).toBe(true);
    expect(isNewerTag("v0.2.08", "0.2.08")).toBe(false);
    expect(isNewerTag("v0.2.07", "0.2.08")).toBe(false);
    expect(isNewerTag("v1.0.0", "0.9.99")).toBe(true);
    expect(isNewerTag(null, "0.2.08")).toBe(false);
    expect(isNewerTag("v0.2.08", null)).toBe(false);
  });
});
