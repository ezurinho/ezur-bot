import { toFinite } from "./utils";

type Trade = Record<string, unknown>;

export const MONTH_WORDS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

interface YearRow {
  when: Date;
  index: number;
  pnl: number;
}

function yearRows(trades: Trade[], nowMs: number): YearRow[] {
  const year = new Date(nowMs).getUTCFullYear();
  const rows: YearRow[] = [];
  trades.forEach((trade, index) => {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) return;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime()) || when.getUTCFullYear() !== year) return;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) return;
    rows.push({ when, index, pnl });
  });
  rows.sort((a, b) => a.when.getTime() - b.when.getTime() || a.index - b.index);
  return rows;
}

function money2(value: number): string {
  return Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function signedMoney2(value: number): string {
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  return `${sign}${money2(value)}`;
}

export interface YearConcentration {
  trades: number;
  net: number;
  /** The best single trade of the year. */
  bestTrade: number;
  /** Share of the year's net made by the best trade, in percent; null when net <= 0. */
  bestSharePct: number | null;
  /** Share of the year's net made by the best 3 trades, in percent; null when net <= 0. */
  top3SharePct: number | null;
}

/**
 * How much of the year's net came from the best trades. A year carried by one
 * or two steps is flatter than the end point suggests.
 */
export function yearConcentration(trades: Trade[], nowMs: number): YearConcentration {
  const rows = yearRows(trades, nowMs);
  const count = rows.length;
  if (count === 0) {
    return { trades: 0, net: 0, bestTrade: 0, bestSharePct: null, top3SharePct: null };
  }
  const pnls = rows.map((row) => row.pnl).sort((a, b) => b - a);
  const net = pnls.reduce((sum, value) => sum + value, 0);
  const bestTrade = pnls[0];
  const top3 = pnls.slice(0, 3).reduce((sum, value) => sum + value, 0);
  return {
    trades: count,
    net,
    bestTrade,
    bestSharePct: net > 0 ? (bestTrade / net) * 100 : null,
    top3SharePct: net > 0 ? (top3 / net) * 100 : null,
  };
}

/** Plain line for the best trade's share of the year's net; null without trades. */
export function yearConcentrationLine(conc: YearConcentration): string | null {
  if (conc.trades <= 0) return null;
  if (conc.net <= 0 || conc.bestSharePct === null || conc.top3SharePct === null) {
    return `The best trade made ${signedMoney2(conc.bestTrade)}. The year is not in profit yet, so there is no share to show.`;
  }
  const bestPct = Math.round(conc.bestSharePct);
  const topPct = Math.round(conc.top3SharePct);
  if (conc.trades >= 4) {
    return `The best trade made ${bestPct}% of the year's net. The best 3 trades made ${topPct}%.`;
  }
  return `The best trade made ${bestPct}% of the year's net.`;
}

export interface YearMonthRow {
  key: string;
  word: string;
  trades: number;
  net: number;
}

export interface YearMonths {
  rows: YearMonthRow[];
  best: YearMonthRow | null;
  worst: YearMonthRow | null;
  green: number;
  red: number;
}

/** This year's closed trades by UTC month, with the best and worst month. */
export function yearMonths(trades: Trade[], nowMs: number): YearMonths {
  const rows = yearRows(trades, nowMs);
  const map = new Map<string, YearMonthRow>();
  for (const row of rows) {
    const month = row.when.getUTCMonth();
    const key = `${row.when.getUTCFullYear()}-${String(month + 1).padStart(2, "0")}`;
    const entry = map.get(key) ?? {
      key,
      word: MONTH_WORDS[month] ?? key,
      trades: 0,
      net: 0,
    };
    entry.trades += 1;
    entry.net += row.pnl;
    map.set(key, entry);
  }
  const list = Array.from(map.values()).sort((a, b) => a.key.localeCompare(b.key));
  let best: YearMonthRow | null = null;
  let worst: YearMonthRow | null = null;
  for (const row of list) {
    if (best === null || row.net > best.net) best = row;
    if (worst === null || row.net < worst.net) worst = row;
  }
  return {
    rows: list,
    best,
    worst,
    green: list.filter((row) => row.net > 0).length,
    red: list.filter((row) => row.net < 0).length,
  };
}

/** Plain line for the best and worst month; null without closed trades. */
export function yearMonthsLine(months: YearMonths): string | null {
  if (months.rows.length === 0 || months.best === null || months.worst === null) return null;
  if (months.rows.length === 1) {
    const only = months.rows[0];
    return `Only one month so far: ${only.word} ${signedMoney2(only.net)}.`;
  }
  const greenPart =
    months.green === 0
      ? "no green month"
      : `${months.green} green ${months.green === 1 ? "month" : "months"}`;
  const redPart =
    months.red === 0 ? "no red month" : `${months.red} red ${months.red === 1 ? "month" : "months"}`;
  return `Best month: ${months.best.word} ${signedMoney2(months.best.net)}. Worst month: ${months.worst.word} ${signedMoney2(months.worst.net)}. ${greenPart}, ${redPart}.`;
}

export interface YearDayRow {
  key: string;
  net: number;
  trades: number;
}

export interface YearDays {
  rows: YearDayRow[];
  best: YearDayRow | null;
  worst: YearDayRow | null;
  green: number;
  red: number;
}

/** This year's closed trades by UTC day, with the best and worst day. */
export function yearDays(trades: Trade[], nowMs: number): YearDays {
  const rows = yearRows(trades, nowMs);
  const map = new Map<string, YearDayRow>();
  for (const row of rows) {
    const key = row.when.toISOString().slice(0, 10);
    const entry = map.get(key) ?? { key, net: 0, trades: 0 };
    entry.net += row.pnl;
    entry.trades += 1;
    map.set(key, entry);
  }
  const list = Array.from(map.values()).sort((a, b) => a.key.localeCompare(b.key));
  let best: YearDayRow | null = null;
  let worst: YearDayRow | null = null;
  for (const row of list) {
    if (best === null || row.net > best.net) best = row;
    if (worst === null || row.net < worst.net) worst = row;
  }
  return {
    rows: list,
    best,
    worst,
    green: list.filter((row) => row.net > 0).length,
    red: list.filter((row) => row.net < 0).length,
  };
}

/** Plain line for the best and worst day; null without closed trades. */
export function yearDaysLine(days: YearDays): string | null {
  if (days.rows.length === 0 || days.best === null || days.worst === null) return null;
  if (days.rows.length === 1) {
    const only = days.rows[0];
    return `Only one day so far: ${signedMoney2(only.net)}.`;
  }
  const greenPart =
    days.green === 0
      ? "no green day"
      : `${days.green} green ${days.green === 1 ? "day" : "days"}`;
  const redPart =
    days.red === 0 ? "no red day" : `${days.red} red ${days.red === 1 ? "day" : "days"}`;
  return `Best day: ${signedMoney2(days.best.net)}. Worst day: ${signedMoney2(days.worst.net)}. ${greenPart}, ${redPart}.`;
}
