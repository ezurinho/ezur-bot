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
      "Missing data", "Last error", "Last update", "Risk budget",
      "Open risk", "Session clock",
    ]);
    expect(lines[0].value).toBe("0.1.61");
    expect(lines[1].value).toBe("New release 0.1.62 is ready.");
    expect(lines[2].value).toContain("Browser connected.");
    expect(lines[2].value).toContain("Paper engine");
    expect(lines[3].value).toBe("Nothing. The app has the state it needs.");
    expect(lines[4].value).toBe("None.");
    expect(lines[5].value).toBe("Last state 3s ago.");
    expect(lines[6].value).toBe("No daily loss limit or trade cap set.");
    expect(lines[6].ok).toBe(true);
    expect(lines[7].label).toBe("Open risk");
    expect(lines[7].ok).toBe(false);
    expect(lines[8].label).toBe("Session clock");
    expect(lines[8].value).toContain("Risk day resets in");
    expect(lines[8].ok).toBe(true);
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
    expect(summary.total).toBe(9);
    expect(summary.passed).toBe(3);
    expect(summary.ready).toBe(false);
    expect(summary.headline).toBe("6 checks need attention.");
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
      snapshot: {
        ...snapshot,
        risk: { open_risk: 0, equity: 25_000, daily_pnl: 0, daily_trades: 0, limits: { risk_per_trade_pct: 1 } },
      } as unknown as SnapshotData,
      error: null, lastUpdate: 1_000, now: 2_000,
      server: [
        { label: "App files", value: "present", ok: true },
        { label: "Profile file", value: "readable", ok: true },
        { label: "Paper database", value: "consistent", ok: true },
        { label: "Data folder", value: "not writable", ok: false },
      ],
    });
    expect(lines).toHaveLength(13);
    expect(lines[9].label).toBe("Data folder");
    expect(lines[10].label).toBe("Risk budget");
    expect(lines[11].label).toBe("Open risk");
    expect(lines[12].label).toBe("Session clock");
    expect(doctorSummary(lines).passed).toBe(12);
    expect(doctorSummary(lines).headline).toBe("1 check needs attention.");
  });

  it("fails the risk line when the paper engine reached a limit", () => {
    const limited = {
      ...snapshot,
      risk: {
        daily_pnl: -500,
        daily_trades: 8,
        equity: 25000,
        open_risk: 100,
        limits: { daily_loss_limit: 500, max_trades_per_day: 8 },
      },
    } as unknown as SnapshotData;
    const lines = setupLines({
      installed: "0.1.68", latest: "0.1.68", connection: "open",
      snapshot: limited, error: null, lastUpdate: 1_000, now: 2_000,
    });
    expect(lines[6].value).toBe("Daily limit reached. New entries are blocked.");
    expect(lines[6].ok).toBe(false);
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
