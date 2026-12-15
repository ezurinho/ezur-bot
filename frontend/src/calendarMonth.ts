/**
 * Monthly P&L calendar grid. Pure date math over UTC days, Monday first; the
 * grid always shows whole weeks and days without trades stay empty.
 */

import type { CalendarDay } from "./api";

export interface CalendarCell {
  key: string;
  date: string | null;
  day: number | null;
  inMonth: boolean;
  isToday: boolean;
  trades: number;
  net: number | null;
  /** Text alternative so colour is never the only signal. */
  label: string;
}

export interface CalendarGrid {
  month: string;
  title: string;
  cells: CalendarCell[];
}

const MONTHS = [
  "january",
  "february",
  "march",
  "april",
  "may",
  "june",
  "july",
  "august",
  "september",
  "october",
  "november",
  "december",
];

export const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function currentMonth(now: Date = new Date()): string {
  return `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, "0")}`;
}

export function todayKey(now: Date = new Date()): string {
  return `${currentMonth(now)}-${String(now.getUTCDate()).padStart(2, "0")}`;
}

export function shiftMonth(month: string, delta: number): string {
  const [year, mon] = month.split("-").map(Number);
  const index = year * 12 + (mon - 1) + delta;
  const nextYear = Math.floor(index / 12);
  const nextMonth = ((index % 12) + 12) % 12 + 1;
  return `${String(nextYear).padStart(4, "0")}-${String(nextMonth).padStart(2, "0")}`;
}

export function monthTitle(month: string): string {
  const [year, mon] = month.split("-").map(Number);
  const name = MONTHS[mon - 1] ?? "";
  return `${name} ${year}`;
}

function signed(value: number): string {
  const rounded = Math.round(value * 100) / 100;
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

/** One cell per UTC day of the month, padded to full Monday-first weeks. */
export function buildMonthGrid(
  month: string,
  days: CalendarDay[],
  now: Date = new Date(),
): CalendarGrid {
  const [year, mon] = month.split("-").map(Number);
  const byDate = new Map(days.map((item) => [item.date, item]));
  const first = new Date(Date.UTC(year, mon - 1, 1));
  const lastDay = new Date(Date.UTC(year, mon, 0)).getUTCDate();
  const lead = (first.getUTCDay() + 6) % 7; // Monday -> 0
  const total = Math.ceil((lead + lastDay) / 7) * 7;
  const today = todayKey(now);
  const cells: CalendarCell[] = [];
  for (let index = 0; index < total; index += 1) {
    const dayNumber = index - lead + 1;
    if (dayNumber < 1 || dayNumber > lastDay) {
      cells.push({
        key: `pad-${index}`,
        date: null,
        day: null,
        inMonth: false,
        isToday: false,
        trades: 0,
        net: null,
        label: "empty",
      });
      continue;
    }
    const date = `${month}-${String(dayNumber).padStart(2, "0")}`;
    const entry = byDate.get(date);
    const trades = entry?.trades ?? 0;
    const net = trades > 0 ? (entry?.net_pnl ?? null) : null;
    const parts = [String(dayNumber)];
    if (trades > 0) {
      parts.push(`${trades} ${trades === 1 ? "trade" : "trades"}`);
      parts.push(net === null ? "no P&L" : signed(net));
    }
    cells.push({
      key: date,
      date,
      day: dayNumber,
      inMonth: true,
      isToday: date === today,
      trades,
      net,
      label: parts.join(" · "),
    });
  }
  return { month, title: monthTitle(month), cells };
}
