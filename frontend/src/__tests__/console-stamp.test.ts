import { describe, expect, it } from "vitest";

import { localStamp } from "../pages/Console";

describe("console time", () => {
  const now = new Date(2026, 10, 24, 12, 0, 0);

  it("an event today is shown only by the time, on your watch", () => {
    const event = new Date(2026, 10, 24, 9, 5, 7);
    expect(localStamp(event.toISOString(), now)).toBe(
      event.toLocaleTimeString(undefined, { hour12: false }),
    );
  });

  it("an event on another day has the date in front", () => {
    const event = new Date(2026, 10, 23, 23, 40, 0);
    const day = event.toLocaleDateString(undefined, { day: "2-digit", month: "2-digit" });
    const time = event.toLocaleTimeString(undefined, { hour12: false });
    expect(localStamp(event.toISOString(), now)).toBe(`${day} ${time}`);
  });

  it("do not invent a time if the brand is broken", () => {
    expect(localStamp("garbage")).toBe("");
  });
});