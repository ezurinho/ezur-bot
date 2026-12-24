import type { JournalEntry } from "./api";
import { yearClosedTrades } from "./whatWorks";

/**
 * What each journal tag made this year. Read-only: the trades come from the
 * closed book and the tags from the saved journal entries. A trade with two
 * tags counts in both tag rows; the tagged and untagged totals count it once.
 */
export interface TagRow {
  tag: string;
  trades: number;
  wins: number;
  losses: number;
  net: number;
}

export interface TagPerformance {
  rows: TagRow[];
  tagged: { trades: number; net: number };
  untagged: { trades: number; net: number };
  /** Trades that carry more than one tag. */
  multi: number;
}

function money(value: number): string {
  const rounded = Math.round(value);
  return `${rounded > 0 ? "+" : ""}${rounded.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

export function tagPerformance(
  trades: Record<string, unknown>[],
  journal: Record<string, JournalEntry>,
  nowMs: number,
): TagPerformance {
  const rows = new Map<string, TagRow>();
  const tagged = { trades: 0, net: 0 };
  const untagged = { trades: 0, net: 0 };
  let multi = 0;
  for (const { trade, pnl } of yearClosedTrades(trades, nowMs)) {
    const entry = journal[String(trade.id ?? "")];
    const tags: string[] = [];
    for (const raw of entry?.tags ?? []) {
      const tag = String(raw).trim().toLowerCase();
      if (tag && !tags.includes(tag)) tags.push(tag);
    }
    if (tags.length === 0) {
      untagged.trades += 1;
      untagged.net += pnl;
      continue;
    }
    tagged.trades += 1;
    tagged.net += pnl;
    if (tags.length > 1) multi += 1;
    for (const tag of tags) {
      const row = rows.get(tag) ?? { tag, trades: 0, wins: 0, losses: 0, net: 0 };
      row.trades += 1;
      if (pnl > 0) row.wins += 1;
      if (pnl < 0) row.losses += 1;
      row.net += pnl;
      rows.set(tag, row);
    }
  }
  return {
    rows: Array.from(rows.values()).sort(
      (a, b) => b.net - a.net || b.trades - a.trades || a.tag.localeCompare(b.tag),
    ),
    tagged,
    untagged,
    multi,
  };
}

/** Plain line for the What worked card: tagged trades against the rest. */
export function tagPerformanceLine(perf: TagPerformance): string | null {
  if (perf.tagged.trades + perf.untagged.trades === 0) return null;
  if (perf.tagged.trades === 0) return null;
  const head = `Trades with a tag: ${perf.tagged.trades} ${perf.tagged.trades === 1 ? "trade" : "trades"}, ${money(perf.tagged.net)}. Trades with no tag: ${perf.untagged.trades} ${perf.untagged.trades === 1 ? "trade" : "trades"}, ${money(perf.untagged.net)}.`;
  return perf.multi > 0 ? `${head} A trade with two tags counts in both rows.` : head;
}
