import type { Position } from "./types";
import { ageLabel, sideLabel } from "./utils";

/** The engine closes its day in UTC. This is not the browser's local midnight. */
export const RESET_HOUR_UTC = 0;
export const CLOCK_STALE_SECONDS = 15;

export interface ClockDays {
  dayStart: number;
  resetAt: number;
  countdown: string;
  resetTimeUtc: string;
  resetTimeLocal: string;
}

export interface ClockStateAge {
  label: string;
  stale: boolean;
  known: boolean;
}

export interface ClockPosition {
  side: string;
  symbol: string;
  entryPrice: number;
  ageMs: number | null;
  ageLabel: string;
  band: string;
}

export interface SessionClockView {
  dayStart: number;
  resetAt: number;
  countdown: string;
  resetTimeUtc: string;
  resetTimeLocal: string;
  dayPct: number;
  state: ClockStateAge;
  position: ClockPosition | null;
  doctor: string;
}

/** 90 minutes → "1h 30m"; 30 seconds → "under 1 min". */
export function durationLabel(ms: number): string {
  const totalMinutes = Math.floor(Math.max(0, ms) / 60_000);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  if (hours > 0) return `${hours}h ${minutes}m`;
  if (minutes > 0) return `${minutes}m`;
  return "under 1 min";
}

/** The next 00:00 UTC after `now`; the engine day boundary. */
export function nextUtcMidnight(now: number): number {
  const date = new Date(now);
  return Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate() + 1);
}

export function utcDayStart(now: number): number {
  const date = new Date(now);
  return Date.UTC(date.getUTCFullYear(), date.getUTCMonth(), date.getUTCDate());
}

export function resetClock(now: number): ClockDays {
  const resetAt = nextUtcMidnight(now);
  const resetTimeLocal = new Date(resetAt).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
  return {
    dayStart: utcDayStart(now),
    resetAt,
    countdown: durationLabel(resetAt - now),
    resetTimeUtc: "00:00 UTC",
    resetTimeLocal,
  };
}

/** A missing opened timestamp is unknown, not zero minutes of risk. */
export function positionAgeMs(
  openedTs: string | null | undefined,
  now: number,
): number | null {
  const opened = openedTs ? Date.parse(openedTs) : NaN;
  if (!Number.isFinite(opened)) return null;
  return Math.max(0, now - opened);
}

/** The same six bands that the Statistics page uses. */
export function holdingBand(ageMs: number | null): string {
  if (ageMs === null) return "Age unknown";
  const minutes = ageMs / 60_000;
  if (minutes < 15) return "Under 15m";
  if (minutes < 60) return "15m to 1h";
  if (minutes < 4 * 60) return "1h to 4h";
  if (minutes < 12 * 60) return "4h to 12h";
  if (minutes < 24 * 60) return "12h to 1d";
  return "Over 1 day";
}

export function stateAge(now: number, lastUpdate: number | null | undefined): ClockStateAge {
  if (lastUpdate === null || lastUpdate === undefined) {
    return { label: "No state received.", stale: false, known: false };
  }
  const ms = Math.max(0, now - lastUpdate);
  return {
    label: ageLabel(ms),
    stale: ms > CLOCK_STALE_SECONDS * 1000,
    known: true,
  };
}

export function sessionClockView({
  now,
  position,
  lastUpdate,
}: {
  now: number;
  position: Position | null | undefined;
  lastUpdate: number | null | undefined;
}): SessionClockView {
  const reset = resetClock(now);
  const state = stateAge(now, lastUpdate);
  const ageMs = position ? positionAgeMs(position.opened_ts, now) : null;
  const band = position ? holdingBand(ageMs) : null;
  const open: ClockPosition | null = position
    ? {
        side: position.side,
        symbol: position.symbol,
        entryPrice: position.entry_price,
        ageMs,
        ageLabel: ageMs === null ? "Age unknown" : durationLabel(ageMs),
        band: band ?? "Age unknown",
      }
    : null;
  const dayPct = Math.round(
    Math.min(1, Math.max(0, (now - reset.dayStart) / 86_400_000)) * 100,
  );
  const stateSentence = `State ${state.label}`;
  const doctor = [
    `Risk day resets in ${reset.countdown} at ${reset.resetTimeUtc}.`,
    open
      ? `Open ${sideLabel(open.side)} ${open.symbol} for ${open.ageLabel} (${open.band}).`
      : "No open position.",
    stateSentence.endsWith(".") ? stateSentence : `${stateSentence}.`,
  ].join(" ");

  return {
    ...reset,
    dayPct,
    state,
    position: open,
    doctor,
  };
}
