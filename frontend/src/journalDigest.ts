import type {
  JournalDigestDay,
  JournalDigestEntry,
  JournalDigestTotals,
  JournalDigestWeek,
  JournalInsightGroup,
} from "./api";
import { formatValue, sideLabel } from "./utils";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

const EXIT_WORD: Record<string, string> = {
  stop: "stop",
  target: "target",
  manual: "manual",
  session_close: "end of the day",
  cancel: "cancelled",
};

function plural(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

function utcDate(day: string): Date | null {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const [year, month, date] = day.split("-").map(Number);
  const value = new Date(Date.UTC(year, month - 1, date));
  return Number.isNaN(value.getTime()) ? null : value;
}

/** "2026-12-24" → "Thu, Dec 24" (UTC, the same day the server grouped). */
export function digestDayLabel(day: string): string {
  const value = utcDate(day);
  if (!value) return day;
  return `${WEEKDAYS[value.getUTCDay()]}, ${MONTHS[value.getUTCMonth()]} ${value.getUTCDate()}`;
}

/** "2026-12-21", "2026-12-27" → "Dec 21 to Dec 27". */
export function digestWeekRange(weekStart: string, weekEnd: string): string {
  const start = utcDate(weekStart);
  const end = utcDate(weekEnd);
  if (!start || !end) return `${weekStart} to ${weekEnd}`;
  return `${MONTHS[start.getUTCMonth()]} ${start.getUTCDate()} to ${MONTHS[end.getUTCMonth()]} ${end.getUTCDate()}`;
}

export function digestMoney(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}`;
}

export function digestR(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}R`;
}

function digestWinRate(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return formatValue(value * 100, "pct", 0);
}

export function digestNoteCount(count: number): string {
  return plural(count, "note");
}

export function digestHeadline(totals: JournalDigestTotals): string {
  if (totals.journaled === 0) return "no notes yet";
  return `${plural(totals.notes, "note")} on ${totals.journaled} journaled ${totals.journaled === 1 ? "trade" : "trades"}`;
}

export function digestTotalsLine(totals: JournalDigestTotals): string {
  if (totals.trades === 0) return "No closed trades in this period yet.";
  return [
    plural(totals.trades, "closed trade"),
    `net ${digestMoney(totals.net_pnl)}`,
    `win rate ${digestWinRate(totals.win_rate)}`,
    `avg ${digestR(totals.avg_r)}`,
  ].join(" · ");
}

export function digestEmptyText(totals: JournalDigestTotals): string {
  if (totals.trades === 0) return "No closed trades in this period yet.";
  return "No notes in this period yet. Add a note to a trade in Trades and it shows up here.";
}

export function digestDayLine(day: JournalDigestDay): string {
  if (day.measured === 0) return `${plural(day.trades, "trade")} · no result yet`;
  const parts = [
    plural(day.trades, "trade"),
    `${day.wins} ${day.wins === 1 ? "win" : "wins"}`,
    `${day.losses} ${day.losses === 1 ? "loss" : "losses"}`,
  ];
  if (day.flats > 0) parts.push(`${day.flats} ${day.flats === 1 ? "flat" : "flats"}`);
  parts.push(`net ${digestMoney(day.net_pnl)}`, `avg ${digestR(day.avg_r)}`);
  return parts.join(" · ");
}

export function digestWeekLine(week: JournalDigestWeek): string {
  const parts = [digestWeekRange(week.week_start, week.week_end), plural(week.trades, "trade")];
  if (week.measured === 0) parts.push("no result yet");
  else parts.push(`net ${digestMoney(week.net_pnl)}`, `win rate ${digestWinRate(week.win_rate)}`);
  parts.push(digestNoteCount(week.notes));
  return parts.join(" · ");
}

export function digestEntryLine(entry: JournalDigestEntry): string {
  const parts = [
    `${entry.symbol} ${sideLabel(entry.side)}`,
    digestR(entry.r_multiple),
    digestMoney(entry.pnl_net),
  ];
  const reason = entry.exit_reason ? EXIT_WORD[entry.exit_reason] ?? entry.exit_reason : "";
  if (reason) parts.push(reason);
  return parts.join(" · ");
}

export function digestTagChip(group: JournalInsightGroup): string {
  return `${group.tag} · ${plural(group.trades, "trade")} · ${digestMoney(group.net_pnl)}`;
}
