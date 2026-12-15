/**
 * Week in review: this calendar week (Monday 00:00 UTC) against the previous
 * one, built only from rows the Record page already loaded and the journal
 * entries it already saved. Nothing here invents a value for missing data.
 */

import type { JournalEntry } from "./api";
import { formatDateTime, toFinite } from "./utils";

type Row = Record<string, unknown>;

export interface WeekStats {
  /** Inclusive start and exclusive end of the window, ISO strings. */
  start: string;
  end: string;
  trades: number;
  measured: number;
  net: number | null;
  winRate: number | null;
  profitFactor: number | null;
  best: number | null;
  worst: number | null;
  topExit: string | null;
  bestTag: string | null;
  worstTag: string | null;
}

export interface WeekReview {
  thisWeek: WeekStats;
  lastWeek: WeekStats;
  hasData: boolean;
}

const DAY_MS = 86_400_000;

/** Monday 00:00 UTC of the week that contains `now`. */
export function weekStart(now: Date): Date {
  const day = now.getUTCDay(); // 0 = Sunday
  const back = (day + 6) % 7; // Monday -> 0, Sunday -> 6
  return new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - back),
  );
}

function timestamp(row: Row): number | null {
  const raw = row.closed_ts;
  if (typeof raw !== "string" || !raw) return null;
  const parsed = Date.parse(raw);
  return Number.isFinite(parsed) ? parsed : null;
}

function topKey(counts: Map<string, number>): string | null {
  let best: string | null = null;
  let bestCount = 0;
  for (const [key, count] of counts) {
    if (count > bestCount || (count === bestCount && best !== null && key < best)) {
      best = key;
      bestCount = count;
    }
  }
  return best;
}

export function emptyWeekStats(startMs: number, endMs: number): WeekStats {
  return {
    start: new Date(startMs).toISOString(),
    end: new Date(endMs).toISOString(),
    trades: 0,
    measured: 0,
    net: null,
    winRate: null,
    profitFactor: null,
    best: null,
    worst: null,
    topExit: null,
    bestTag: null,
    worstTag: null,
  };
}

export function statsForWindow(
  rows: Row[],
  journal: Record<string, JournalEntry>,
  startMs: number,
  endMs: number,
): WeekStats {
  const inside = rows.filter((row) => {
    const ts = timestamp(row);
    return ts !== null && ts >= startMs && ts < endMs;
  });
  if (inside.length === 0) return emptyWeekStats(startMs, endMs);

  const pnls: number[] = [];
  const exits = new Map<string, number>();
  const tagNet = new Map<string, number>();
  const tagTrades = new Map<string, number>();
  for (const row of inside) {
    const pnl = toFinite(row.pnl_net);
    if (pnl !== null) pnls.push(pnl);
    const reason = typeof row.exit_reason === "string" ? row.exit_reason.trim() : "";
    if (reason) exits.set(reason, (exits.get(reason) ?? 0) + 1);
    const entry = journal[String(row.id ?? "")];
    for (const tag of entry?.tags ?? []) {
      tagTrades.set(tag, (tagTrades.get(tag) ?? 0) + 1);
      if (pnl !== null) tagNet.set(tag, (tagNet.get(tag) ?? 0) + pnl);
    }
  }
  const wins = pnls.filter((value) => value > 0);
  const losses = pnls.filter((value) => value < 0);
  const grossWin = wins.reduce((total, value) => total + value, 0);
  const grossLoss = losses.reduce((total, value) => total + value, 0);

  let bestTag: string | null = null;
  let worstTag: string | null = null;
  for (const [tag, net] of tagNet) {
    const seen = tagTrades.get(tag) ?? 0;
    if (net > 0) {
      if (bestTag === null) bestTag = tag;
      else {
        const currentNet = tagNet.get(bestTag) ?? 0;
        if (net > currentNet || (net === currentNet && (tagTrades.get(bestTag) ?? 0) < seen)) {
          bestTag = tag;
        }
      }
    }
    if (net < 0) {
      if (worstTag === null) worstTag = tag;
      else if (net < (tagNet.get(worstTag) ?? 0)) worstTag = tag;
    }
  }

  return {
    start: new Date(startMs).toISOString(),
    end: new Date(endMs).toISOString(),
    trades: inside.length,
    measured: pnls.length,
    net: pnls.length ? pnls.reduce((total, value) => total + value, 0) : null,
    winRate: pnls.length ? wins.length / pnls.length : null,
    profitFactor: grossLoss < 0 ? grossWin / Math.abs(grossLoss) : null,
    best: pnls.length ? Math.max(...pnls) : null,
    worst: pnls.length ? Math.min(...pnls) : null,
    topExit: topKey(exits),
    bestTag,
    worstTag,
  };
}

export function buildWeekReview(
  rows: Row[],
  journal: Record<string, JournalEntry>,
  now: Date = new Date(),
): WeekReview {
  const thisStart = weekStart(now).getTime();
  const thisEnd = thisStart + 7 * DAY_MS;
  const lastStart = thisStart - 7 * DAY_MS;
  const thisWeek = statsForWindow(rows, journal, thisStart, thisEnd);
  const lastWeek = statsForWindow(rows, journal, lastStart, thisStart);
  return {
    thisWeek,
    lastWeek,
    hasData: thisWeek.trades > 0 || lastWeek.trades > 0,
  };
}

function money(value: number | null): string {
  if (value === null) return "—";
  const rounded = Math.round(value * 100) / 100;
  return `${rounded > 0 ? "+" : ""}${rounded}`;
}

function pct(value: number | null): string {
  return value === null ? "—" : `${Math.round(value * 100)}%`;
}

function pf(value: number | null, stats: WeekStats): string {
  if (value !== null) return String(Math.round(value * 100) / 100);
  if (stats.measured > 0 && stats.worst !== null && stats.worst >= 0 && stats.best !== null) {
    return "∞";
  }
  return "—";
}

function weekLine(name: string, stats: WeekStats): string {
  return (
    `${name} (${stats.start.slice(0, 10)} to ${stats.end.slice(0, 10)}): ` +
    `${stats.trades} trades · net ${money(stats.net)} · win rate ${pct(stats.winRate)} · ` +
    `PF ${pf(stats.profitFactor, stats)} · best ${money(stats.best)} · worst ${money(stats.worst)}`
  );
}

export function weekReviewText(review: WeekReview): string {
  if (!review.hasData) {
    return "ezur bot week in review\n\nNo closed trades in this week or the previous one.";
  }
  const { thisWeek, lastWeek } = review;
  const lines = [
    "ezur bot week in review",
    `Generated: ${formatDateTime(new Date().toISOString())}`,
    "",
    weekLine("This week", thisWeek),
    `  top exit: ${thisWeek.topExit ?? "—"} · best tag: ${thisWeek.bestTag ?? "—"} · worst tag: ${
      thisWeek.worstTag ?? "—"
    }`,
    weekLine("Last week", lastWeek),
    `  top exit: ${lastWeek.topExit ?? "—"} · best tag: ${lastWeek.bestTag ?? "—"} · worst tag: ${
      lastWeek.worstTag ?? "—"
    }`,
    "",
    "Paper trading only. made by ezur",
  ];
  return lines.join("\n");
}

export function weekReviewFile(review: WeekReview, now: Date = new Date()): { blob: Blob; filename: string } {
  const day = now.toISOString().slice(0, 10);
  return {
    blob: new Blob([weekReviewText(review)], { type: "text/markdown;charset=utf-8" }),
    filename: `ezur-week-review-${day}.md`,
  };
}

export function downloadWeekReview(review: WeekReview): void {
  const { blob, filename } = weekReviewFile(review);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.hidden = true;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
