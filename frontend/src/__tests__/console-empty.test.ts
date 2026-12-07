import { describe, expect, it } from "vitest";

import { consoleEmptyText } from "../pages/Console";

describe("empty console text", () => {
  it("does not claim that there are no events before having requested them", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: false, paused: false, hidden: false }),
    ).toContain("Reading the latest events\u2026");
  });

  it("with events loaded the empty is from the filter, not from the list", () => {
    expect(
      consoleEmptyText({ events: 12, loaded: true, paused: false, hidden: false }),
    ).toContain("No events with that filter");
  });

  it("with pause or hidden tab explains why the list does not fill", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: true, hidden: false }),
    ).toContain("Paused list: Events are loaded when resumed.");
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: false, hidden: true }),
    ).toContain("Background Tab: Console does not refresh while hidden.");
  });

  it("it just says that the server has no events after checking it", () => {
    expect(
      consoleEmptyText({ events: 0, loaded: true, paused: false, hidden: false }),
    ).toContain("The server has no events logged yet.");
  });
});