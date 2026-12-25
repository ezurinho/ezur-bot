/**
 * Plain words for the next channel breakout check.
 *
 * The strategy publishes the channel edges in the "channel" phase detail
 * ("44464.20 – 49974.90"). This turns that range and the live price into one
 * sentence: the two closes that would open a trade and how far the price is
 * from each edge. No range or no price means no line: nothing is invented.
 */

import type { Phase } from "./types";

export interface ChannelRange {
  low: number;
  high: number;
}

export interface ChannelWatch {
  low: number;
  high: number;
  price: number;
  /** Percent from the price up to the top edge (negative when the price is above it). */
  toHighPct: number;
  /** Percent from the bottom edge up to the price (negative when the price is below it). */
  toLowPct: number;
  line: string;
}

const RANGE = /^\s*([0-9][0-9.,]*)\s*(?:–|—|-|to)\s*([0-9][0-9.,]*)\s*$/;

function parseNumber(text: string): number | null {
  const value = Number(text.replace(/,/g, ""));
  return Number.isFinite(value) && value > 0 ? value : null;
}

export function parseChannelRange(detail: string | null | undefined): ChannelRange | null {
  if (!detail) return null;
  const match = RANGE.exec(detail);
  if (!match) return null;
  const low = parseNumber(match[1]);
  const high = parseNumber(match[2]);
  if (low === null || high === null || high <= low) return null;
  return { low, high };
}

function money(value: number): string {
  return value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function pct(value: number): string {
  return `${Math.abs(value).toFixed(1)}%`;
}

function timeframeMinutes(timeframe: string | null | undefined): number | null {
  if (!timeframe) return null;
  const match = /^(\d+)([mhd])$/.exec(timeframe.trim());
  if (!match) return null;
  const value = Number(match[1]);
  const unit = match[2];
  const minutes = unit === "m" ? value : unit === "h" ? value * 60 : value * 1440;
  return minutes > 0 ? minutes : null;
}

function candleWord(timeframe: string | null | undefined): string {
  const minutes = timeframeMinutes(timeframe);
  if (!minutes) return "Next candle";
  if (minutes % 1440 === 0) {
    const days = minutes / 1440;
    return days === 1 ? "Next day candle" : `Next ${days} day candles`;
  }
  if (minutes % 60 === 0) {
    const hours = minutes / 60;
    return hours === 1 ? "Next hour candle" : `Next ${hours} hour candle`;
  }
  return `Next ${minutes} minute candle`;
}

const WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** UTC weekday (0=Monday .. 6=Sunday) of the fill bar after the last bar. */
export function nextFillWeekday(
  lastBarTs: string | null | undefined,
  timeframe?: string | null,
): number | null {
  const minutes = timeframeMinutes(timeframe);
  if (!minutes || !lastBarTs) return null;
  const ms = Date.parse(lastBarTs);
  if (!Number.isFinite(ms)) return null;
  const day = new Date(ms + minutes * 60_000).getUTCDay();
  return (day + 6) % 7;
}

/** UTC hour (0..23) of the fill bar after the last bar. */
export function nextFillHour(
  lastBarTs: string | null | undefined,
  timeframe?: string | null,
): number | null {
  const minutes = timeframeMinutes(timeframe);
  if (!minutes || !lastBarTs) return null;
  const ms = Date.parse(lastBarTs);
  if (!Number.isFinite(ms)) return null;
  return new Date(ms + minutes * 60_000).getUTCHours();
}

export function channelWatch(
  phases: Phase[] | null | undefined,
  price: number | null | undefined,
  timeframe?: string | null,
  lastBarTs?: string | null,
  excludedEntryWeekdays?: number[] | null,
  excludedEntryHours?: number[] | null,
): ChannelWatch | null {
  if (!phases || phases.length === 0) return null;
  const channel = phases.find((phase) => phase.key === "channel");
  const range = parseChannelRange(channel?.detail ?? null);
  if (!range) return null;
  if (typeof price !== "number" || !Number.isFinite(price) || price <= 0) return null;
  const toHighPct = ((range.high - price) / price) * 100;
  const toLowPct = ((price - range.low) / price) * 100;
  let where: string;
  if (price > range.high) {
    where = `Price ${money(price)} is ${pct(toHighPct)} above the top edge.`;
  } else if (price < range.low) {
    where = `Price ${money(price)} is ${pct(toLowPct)} below the bottom edge.`;
  } else {
    where = `Price ${money(price)} is ${pct(toHighPct)} below the top edge and ${pct(toLowPct)} above the bottom edge.`;
  }
  let line = `${candleWord(timeframe)}: a close above ${money(range.high)} opens a long; a close below ${money(range.low)} opens a short. ${where}`;
  const fillDay = nextFillWeekday(lastBarTs, timeframe);
  if (fillDay !== null && excludedEntryWeekdays && excludedEntryWeekdays.includes(fillDay)) {
    line += ` No new entries on ${WEEKDAY_NAMES[fillDay]}.`;
  }
  const fillHour = nextFillHour(lastBarTs, timeframe);
  if (fillHour !== null && excludedEntryHours && excludedEntryHours.includes(fillHour)) {
    line += ` No new entries at ${String(fillHour).padStart(2, "0")}:00 UTC.`;
  }
  return { low: range.low, high: range.high, price, toHighPct, toLowPct, line };
}
