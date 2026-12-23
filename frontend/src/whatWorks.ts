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
}

const ENOUGH_TRADES = 10;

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

/** This year's closed trades cut two ways: by coin and by how the trade ended. */
export function whatWorks(trades: Trade[], nowMs: number): WhatWorks {
  const year = new Date(nowMs).getUTCFullYear();
  const coins = new Map<string, WhatWorksRow>();
  const exits = new Map<string, WhatWorksRow>();
  let count = 0;
  for (const trade of trades) {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) continue;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime()) || when.getUTCFullYear() !== year) continue;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    const coin = String(trade.symbol ?? "").trim().toUpperCase() || "—";
    const reason = String(trade.exit_reason ?? "").trim().toLowerCase();
    add(coins, coin, coin, pnl);
    add(exits, reason || "unlabelled", exitWord(reason || "unlabelled"), pnl);
    count += 1;
  }
  return {
    trades: count,
    enough: count >= ENOUGH_TRADES,
    byCoin: sorted(Array.from(coins.values())),
    byExit: sorted(Array.from(exits.values())),
  };
}
