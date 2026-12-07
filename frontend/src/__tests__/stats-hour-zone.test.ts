import { describe, expect, it, vi } from "vitest";

vi.mock("../api", () => ({ api: {} }));

import { hourZoneNote } from "../pages/Stats";

describe("hourly breakdown clock", () => {
  it("names the zone with which the server grouped", () => {
    const note = hourZoneNote("America/New_York");
    expect(note).toContain("America/New_York");
    expect(note).toContain("not your machine clock");
    expect(hourZoneNote("UTC")).toContain("(UTC)");
  });

  it("without a zone it does not invent one: it only says what clock it is talking about", () => {
    const note = hourZoneNote(undefined);
    expect(note).toContain("The time, day, week and month sections go by the session clock, not by your team's clock.");
    expect(note).not.toContain("UTC");
  });
});