import { describe, expect, it } from "vitest";
import { setupLines } from "../pages/SetupCheck";
import type { SnapshotData } from "../types";

const snapshot = { mode: "paper", instruments: [{ symbol: "BTCUSDT" }] } as unknown as SnapshotData;

describe("setupLines", () => {
  it("shows all five answers plus the state age", () => {
    const lines = setupLines({
      installed: "0.1.61", latest: "0.1.62", connection: "open",
      snapshot, error: null, lastUpdate: 1_000, now: 4_000,
    });
    expect(lines.map((line) => line.label)).toEqual([
      "Installed version", "New release", "Account and browser",
      "Missing data", "Last error", "Last update",
    ]);
    expect(lines[0].value).toBe("0.1.61");
    expect(lines[1].value).toBe("New release 0.1.62 is ready.");
    expect(lines[2].value).toContain("Browser connected.");
    expect(lines[2].value).toContain("Paper engine");
    expect(lines[3].value).toBe("Nothing. The app has the state it needs.");
    expect(lines[4].value).toBe("None.");
    expect(lines[5].value).toBe("Last state 3s ago.");
  });

  it("says what is missing when there is no state or link", () => {
    const lines = setupLines({
      installed: "0.1.61", latest: "0.1.61", connection: "closed",
      snapshot: null, error: "connection refused", lastUpdate: null, now: 5_000,
    });
    expect(lines[1].ok).toBe(true);
    expect(lines[2].ok).toBe(false);
    expect(lines[3].value).toContain("Start ezur.exe");
    expect(lines[3].value).toContain("Check the local server");
    expect(lines[4].value).toBe("connection refused");
    expect(lines[5].value).toBe("No state received.");
  });

  it("does not call a live mode ready", () => {
    const live = { mode: "live", instruments: [{ symbol: "BTCUSDT" }] } as unknown as SnapshotData;
    const lines = setupLines({
      installed: "1", latest: "1", connection: "open",
      snapshot: live, lastUpdate: 0, now: 1,
    });
    expect(lines[2].ok).toBe(false);
    expect(lines[3].value).toContain("paper only");
  });
});
