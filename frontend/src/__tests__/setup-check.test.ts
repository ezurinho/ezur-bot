import { describe, expect, it } from "vitest";
import { doctorSummary, setupLines, setupReportText } from "../pages/SetupCheck";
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
    expect(lines[3].ok).toBe(false);
  });

  it("marks a stale state as not ready", () => {
    const lines = setupLines({
      installed: "0.1.63", latest: "0.1.63", connection: "open",
      snapshot, error: null, lastUpdate: 1_000, now: 20_000,
    });
    expect(lines[5].value).toBe("Last state 19s ago. Not updated for more than 15s.");
    expect(lines[5].ok).toBe(false);
    expect(lines[3].ok).toBe(true);
  });

  it("keeps a release check error out of the missing-data line", () => {
    const lines = setupLines({
      installed: "0.1.63", latest: null, updateError: "network down",
      connection: "open", snapshot, error: null, lastUpdate: 1_000, now: 2_000,
    });
    expect(lines[1].value).toBe("Could not check for a release.");
    expect(lines[3].value).toBe("Nothing. The app has the state it needs.");
    expect(lines[4].value).toBe("Release check: network down");
  });

  it("counts the failing lines in the doctor summary", () => {
    const lines = setupLines({
      installed: "0.1.65", latest: "0.1.65", connection: "closed",
      snapshot: null, error: null, lastUpdate: null, now: 2_000,
    });
    const summary = doctorSummary(lines);
    expect(summary.total).toBe(6);
    expect(summary.passed).toBe(3);
    expect(summary.ready).toBe(false);
    expect(summary.headline).toBe("3 checks need attention.");
  });

  it("prints a plain report with PASS and CHECK lines", () => {
    const lines = [
      { label: "Installed version", value: "0.1.65", ok: true },
      { label: "Last update", value: "No state received.", ok: false },
    ];
    expect(setupReportText(lines)).toBe(
      "ezur bot · Check my setup\nPASS Installed version: 0.1.65\nCHECK Last update: No state received.",
    );
  });

  it("appends the four local file checks and counts them", () => {
    const lines = setupLines({
      installed: "0.1.67", latest: "0.1.67", connection: "open",
      snapshot, error: null, lastUpdate: 1_000, now: 2_000,
      server: [
        { label: "App files", value: "present", ok: true },
        { label: "Profile file", value: "readable", ok: true },
        { label: "Paper database", value: "consistent", ok: true },
        { label: "Data folder", value: "not writable", ok: false },
      ],
    });
    expect(lines).toHaveLength(10);
    expect(lines[9].label).toBe("Data folder");
    expect(doctorSummary(lines).passed).toBe(9);
    expect(doctorSummary(lines).headline).toBe("1 check needs attention.");
  });

  it("warns when there are no instruments", () => {
    const empty = { mode: "paper", instruments: [] } as unknown as SnapshotData;
    const lines = setupLines({
      installed: "0.1.63", latest: "0.1.63", connection: "open",
      snapshot: empty, error: null, lastUpdate: 1_000, now: 2_000,
    });
    expect(lines[3].value).toBe("Load the market instruments in Settings.");
    expect(lines[3].ok).toBe(false);
  });
});
