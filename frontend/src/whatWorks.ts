import { toFinite } from "./utils";

type Trade = Record<string, unknown>;

export const EXIT_WORDS: Record<string, string> = {
  stop: "the stop went off",
  target: "reached the target",
  manual: "closed manually",
  session_close: "closed at the end of the day",
  time_stop: "closed by the time stop",
  opposite: "closed on the opposite signal",
  cancel: "cancelled",
  trailing: "the trailing stop went off",
  risk: "closed by the risk guard",
  risk_budget_exceeded: "closed by the risk guard",
  end_of_data: "closed at the end of the data",
  gap_through_stop: "closed on a gap past the stop",
  unlabelled: "no reason saved",
};

/** Plain words for how a trade ended; an unknown reason is shown as it came. */
export function exitWord(reason: unknown): string {
  const key = String(reason ?? "").trim().toLowerCase();
  if (!key) return "—";
  return EXIT_WORDS[key] ?? key;
}

export interface WhatWorksRow {
  key: string;
  word: string;
  trades: number;
  wins: number;
  losses: number;
  net: number;
}

export interface WhatWorks {
  trades: number;
  /** Ten or more closed trades this year: enough to look at the rows. */
  enough: boolean;
  byCoin: WhatWorksRow[];
  byExit: WhatWorksRow[];
  bySide: WhatWorksRow[];
  byDay: WhatWorksRow[];
  byHold: WhatWorksRow[];
}

const ENOUGH_TRADES = 10;

export const DAY_KEYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"];
export const DAY_ORDER = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
export const DAY_WORDS: Record<string, string> = {
  mon: "Monday",
  tue: "Tuesday",
  wed: "Wednesday",
  thu: "Thursday",
  fri: "Friday",
  sat: "Saturday",
  sun: "Sunday",
};

export const SIDE_ORDER = ["long", "short", "other"];
export const SIDE_WORDS: Record<string, string> = {
  long: "Long",
  short: "Short",
  other: "Other",
};

export const HOLD_ORDER = ["under_4h", "h4_to_1d", "d1_to_3d", "over_3d"];
export const HOLD_WORDS: Record<string, string> = {
  under_4h: "under 4h",
  h4_to_1d: "4h to 1 day",
  d1_to_3d: "1 to 3 days",
  over_3d: "over 3 days",
};

/** Bucket a hold time in hours; null when it is not a usable number. */
export function holdBucket(hours: number): string | null {
  if (!Number.isFinite(hours) || hours < 0) return null;
  if (hours < 4) return "under_4h";
  if (hours < 24) return "h4_to_1d";
  if (hours < 72) return "d1_to_3d";
  return "over_3d";
}

function add(map: Map<string, WhatWorksRow>, key: string, word: string, pnl: number): void {
  const row = map.get(key) ?? { key, word, trades: 0, wins: 0, losses: 0, net: 0 };
  row.trades += 1;
  if (pnl > 0) row.wins += 1;
  if (pnl < 0) row.losses += 1;
  row.net += pnl;
  map.set(key, row);
}

function sorted(rows: WhatWorksRow[]): WhatWorksRow[] {
  return rows.sort((a, b) => b.trades - a.trades || b.net - a.net || a.key.localeCompare(b.key));
}

function sortedByOrder(rows: WhatWorksRow[], order: string[]): WhatWorksRow[] {
  return rows.sort(
    (a, b) => b.trades - a.trades || b.net - a.net || order.indexOf(a.key) - order.indexOf(b.key),
  );
}

export interface YearTrade {
  trade: Trade;
  pnl: number;
  when: Date;
}

/** This year's closed trades with a usable net result, in the order given. */
export function yearClosedTrades(trades: Trade[], nowMs: number): YearTrade[] {
  const year = new Date(nowMs).getUTCFullYear();
  const out: YearTrade[] = [];
  for (const trade of trades) {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) continue;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime()) || when.getUTCFullYear() !== year) continue;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    out.push({ trade, pnl, when });
  }
  return out;
}

/**
 * This year's closed trades cut five ways: by coin, by how the trade ended,
 * by side (long or short), by the UTC weekday it closed and by how long it
 * was held. Every row carries the trade count next to the money.
 */
export function whatWorks(trades: Trade[], nowMs: number): WhatWorks {
  const coins = new Map<string, WhatWorksRow>();
  const exits = new Map<string, WhatWorksRow>();
  const sides = new Map<string, WhatWorksRow>();
  const days = new Map<string, WhatWorksRow>();
  const holds = new Map<string, WhatWorksRow>();
  let count = 0;
  for (const { trade, pnl, when } of yearClosedTrades(trades, nowMs)) {
    const coin = String(trade.symbol ?? "").trim().toUpperCase() || "—";
    const reason = String(trade.exit_reason ?? "").trim().toLowerCase();
    add(coins, coin, coin, pnl);
    add(exits, reason || "unlabelled", exitWord(reason || "unlabelled"), pnl);
    const sideRaw = String(trade.side ?? "").trim().toLowerCase();
    const sideKey = sideRaw === "long" || sideRaw === "short" ? sideRaw : "other";
    add(sides, sideKey, SIDE_WORDS[sideKey], pnl);
    const dayKey = DAY_KEYS[when.getUTCDay()] ?? "sun";
    add(days, dayKey, DAY_WORDS[dayKey], pnl);
    const openRaw = trade.opened_ts;
    if (openRaw !== null && openRaw !== undefined) {
      const opened = new Date(String(openRaw));
      if (!Number.isNaN(opened.getTime())) {
        const bucket = holdBucket((when.getTime() - opened.getTime()) / 3_600_000);
        if (bucket) add(holds, bucket, HOLD_WORDS[bucket], pnl);
      }
    }
    count += 1;
  }
  return {
    trades: count,
    enough: count >= ENOUGH_TRADES,
    byCoin: sorted(Array.from(coins.values())),
    byExit: sorted(Array.from(exits.values())),
    bySide: sortedByOrder(Array.from(sides.values()), SIDE_ORDER),
    byDay: sortedByOrder(Array.from(days.values()), DAY_ORDER),
    byHold: sortedByOrder(Array.from(holds.values()), HOLD_ORDER),
  };
}
