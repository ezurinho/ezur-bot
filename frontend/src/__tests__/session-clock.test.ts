import { describe, expect, it } from "vitest";
import {
  durationLabel,
  holdingBand,
  nextUtcMidnight,
  positionAgeMs,
  resetClock,
  sessionClockView,
  stateAge,
  utcDayStart,
} from "../sessionClock";
import type { Position } from "../types";

const MINUTE = 60_000;
const NOW = Date.UTC(2026, 0, 1, 23, 30);

function position(overrides: Partial<Position> = {}): Position {
  return {
    symbol: "BTC",
    side: "long",
    units: 1,
    entry_price: 100,
    stop_price: 90,
    target_price: null,
    opened_ts: new Date(NOW - 2 * 60 * MINUTE).toISOString(),
    unrealized: null,
    r_open: null,
    ...overrides,
  };
}

describe("session clock", () => {
  it("counts down to 00:00 UTC, the engine day boundary", () => {
    expect(nextUtcMidnight(NOW)).toBe(Date.UTC(2026, 0, 2));
    expect(utcDayStart(NOW)).toBe(Date.UTC(2026, 0, 1));
    const reset = resetClock(NOW);
    expect(reset.resetAt).toBe(Date.UTC(2026, 0, 2));
    expect(reset.countdown).toBe("30m");
    expect(reset.resetTimeUtc).toBe("00:00 UTC");
    expect(reset.resetTimeLocal).toMatch(/\d{1,2}:\d{2}/);
  });

  it("says under one minute instead of a fake 0m", () => {
    expect(durationLabel(0)).toBe("under 1 min");
    expect(durationLabel(30_000)).toBe("under 1 min");
    expect(durationLabel(30 * MINUTE)).toBe("30m");
    expect(durationLabel(7 * 60 * MINUTE + 20 * MINUTE)).toBe("7h 20m");
  });

  it("uses the same six holding bands as Statistics", () => {
    expect(holdingBand(null)).toBe("Age unknown");
    expect(holdingBand(14 * MINUTE)).toBe("Under 15m");
    expect(holdingBand(15 * MINUTE)).toBe("15m to 1h");
    expect(holdingBand(60 * MINUTE)).toBe("1h to 4h");
    expect(holdingBand(4 * 60 * MINUTE)).toBe("4h to 12h");
    expect(holdingBand(12 * 60 * MINUTE)).toBe("12h to 1d");
    expect(holdingBand(24 * 60 * MINUTE)).toBe("Over 1 day");
  });

  it("does not invent an age from a missing timestamp", () => {
    expect(positionAgeMs(null, NOW)).toBeNull();
    expect(positionAgeMs("not a date", NOW)).toBeNull();
    expect(positionAgeMs(new Date(NOW + 60_000).toISOString(), NOW)).toBe(0);
  });

  it("marks a state older than 15 seconds as stale", () => {
    expect(stateAge(NOW, null)).toEqual({
      label: "No state received.",
      stale: false,
      known: false,
    });
    expect(stateAge(NOW, NOW - 3_000)).toEqual({
      label: "just now",
      stale: false,
      known: true,
    });
    expect(stateAge(NOW, NOW - 20_000)).toEqual({
      label: "20 s ago",
      stale: true,
      known: true,
    });
  });

  it("names the open position with its age and band", () => {
    const view = sessionClockView({ now: NOW, position: position(), lastUpdate: NOW });
    expect(view.position?.ageLabel).toBe("2h 0m");
    expect(view.position?.band).toBe("1h to 4h");
    expect(view.doctor).toContain("Open buy BTC for 2h 0m (1h to 4h).");
    expect(view.dayPct).toBe(98);
  });

  it("keeps a flat account flat in the doctor line", () => {
    const view = sessionClockView({ now: NOW, position: null, lastUpdate: NOW });
    expect(view.position).toBeNull();
    expect(view.doctor).toContain("No open position.");
    expect(view.doctor).toContain("Risk day resets in 30m at 00:00 UTC.");
    expect(view.doctor).toContain("State just now.");
  });
});
