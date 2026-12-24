import type { JournalEntry } from "./api";
import { normalizeTag } from "./journalTags";
import { toFinite } from "./utils";
import { weekStart } from "./weekReview";

type Trade = Record<string, unknown>;

export interface WeekTradeRow {
  id: string;
  symbol: string;
  side: string;
  pnl: number;
  r: number | null;
  closed_ts: string;
}

export interface WeekTagRow {
  tag: string;
  trades: number;
  net: number;
  netR: number | null;
}

export interface HomeWeekReview {
  key: string;
  startLabel: string;
  endLabel: string;
  trades: number;
  wins: number;
  losses: number;
  flats: number;
  net: number;
  netR: number | null;
  avgR: number | null;
  grossProfit: number;
  grossLoss: number;
  profitFactor: number | null;
  fees: number;
  /** Positive = funding collected; negative = funding paid. */
  funding: number;
  /** Fees minus funding collected. */
  costs: number;
  best: WeekTradeRow | null;
  worst: WeekTradeRow | null;
  greenDays: number;
  redDays: number;
  tags: WeekTagRow[];
  tagged: number;
  untagged: number;
}

const DAY_MS = 86_400_000;

/** The Monday of the week a date falls in, as YYYY-MM-DD in UTC. */
export function mondayKey(date: Date): string {
  return weekStart(date).toISOString().slice(0, 10);
}

function dayLabel(ms: number): string {
  return new Date(ms).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export interface WeekWindow {
  key: string;
  startMs: number;
  endMs: number;
  startLabel: string;
  endLabel: string;
}

/** This week in UTC: Monday 00:00 up to next Monday 00:00. */
export function weekWindow(nowMs: number): WeekWindow {
  const startMs = weekStart(new Date(nowMs)).getTime();
  const endMs = startMs + 7 * DAY_MS;
  return {
    key: new Date(startMs).toISOString().slice(0, 10),
    startMs,
    endMs,
    startLabel: dayLabel(startMs),
    endLabel: dayLabel(endMs - DAY_MS),
  };
}

/**
 * This week's closed trades in one place: totals, average R, profit factor,
 * best and worst trade, green and red days, what each journal tag made, and
 * what fees and funding took. A week is a small sample: a hint, not a verdict.
 */
export function homeWeekReview(
  trades: Trade[],
  journal: Record<string, JournalEntry>,
  nowMs: number,
): HomeWeekReview {
  const win = weekWindow(nowMs);
  const rows: WeekTradeRow[] = [];
  const days = new Map<string, number>();
  const tagRows = new Map<string, WeekTagRow>();
  let wins = 0;
  let losses = 0;
  let flats = 0;
  let net = 0;
  let grossProfit = 0;
  let grossLoss = 0;
  let fees = 0;
  let funding = 0;
  let rSum = 0;
  let rCount = 0;
  let tagged = 0;
  let untagged = 0;
  for (const trade of trades) {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) continue;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime())) continue;
    const ms = when.getTime();
    if (ms < win.startMs || ms >= win.endMs) continue;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    const r = toFinite(trade.r_multiple);
    const id = String(trade.id ?? "");
    rows.push({
      id,
      symbol: String(trade.symbol ?? "").trim().toUpperCase() || "—",
      side: String(trade.side ?? "").trim().toLowerCase(),
      pnl,
      r,
      closed_ts: when.toISOString(),
    });
    net += pnl;
    if (pnl > 0) {
      wins += 1;
      grossProfit += pnl;
    } else if (pnl < 0) {
      losses += 1;
      grossLoss += -pnl;
    } else {
      flats += 1;
    }
    fees += toFinite(trade.fees) ?? 0;
    funding += toFinite(trade.funding) ?? 0;
    if (r !== null) {
      rSum += r;
      rCount += 1;
    }
    const dayKey = when.toISOString().slice(0, 10);
    days.set(dayKey, (days.get(dayKey) ?? 0) + pnl);
    const tags: string[] = [];
    for (const rawTag of journal[id]?.tags ?? []) {
      const tag = normalizeTag(String(rawTag));
      if (tag && !tags.includes(tag)) tags.push(tag);
    }
    if (tags.length === 0) {
      untagged += 1;
      continue;
    }
    tagged += 1;
    for (const tag of tags) {
      const row = tagRows.get(tag) ?? { tag, trades: 0, net: 0, netR: null };
      row.trades += 1;
      row.net += pnl;
      if (r !== null) row.netR = (row.netR ?? 0) + r;
      tagRows.set(tag, row);
    }
  }
  let best: WeekTradeRow | null = null;
  let worst: WeekTradeRow | null = null;
  for (const row of rows) {
    if (best === null || row.pnl > best.pnl) best = row;
    if (worst === null || row.pnl < worst.pnl) worst = row;
  }
  let greenDays = 0;
  let redDays = 0;
  for (const value of days.values()) {
    if (value > 0) greenDays += 1;
    else if (value < 0) redDays += 1;
  }
  return {
    key: win.key,
    startLabel: win.startLabel,
    endLabel: win.endLabel,
    trades: rows.length,
    wins,
    losses,
    flats,
    net,
    netR: rCount > 0 ? rSum : null,
    avgR: rCount > 0 ? rSum / rCount : null,
    grossProfit,
    grossLoss,
    profitFactor: grossLoss > 0 ? grossProfit / grossLoss : null,
    fees,
    funding,
    costs: fees - funding,
    best,
    worst,
    greenDays,
    redDays,
    tags: Array.from(tagRows.values()).sort(
      (a, b) => b.net - a.net || b.trades - a.trades || a.tag.localeCompare(b.tag),
    ),
    tagged,
    untagged,
  };
}

function plainMoney(value: number): string {
  const rounded = Math.round(value) || 0;
  return rounded.toLocaleString(undefined, { maximumFractionDigits: 0 });
}

function signedMoney(value: number): string {
  const rounded = Math.round(value) || 0;
  return `${rounded > 0 ? "+" : ""}${plainMoney(rounded)}`;
}

function rText(value: number | null): string {
  if (value === null) return "";
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}R`;
}

function tradeText(row: WeekTradeRow): string {
  return `${row.symbol} ${signedMoney(row.pnl)}${row.r !== null ? ` (${rText(row.r)})` : ""}`;
}

/** Best and worst trade of the week; null without closed trades. */
export function homeWeekReviewBestLine(review: HomeWeekReview): string | null {
  if (!review.best || !review.worst) return null;
  if (review.best === review.worst) return `Only trade this week: ${tradeText(review.best)}.`;
  return `Best trade: ${tradeText(review.best)}. Worst trade: ${tradeText(review.worst)}.`;
}

/** What each tag made this week; null when no trade has a tag. */
export function homeWeekReviewTagLine(review: HomeWeekReview): string | null {
  if (review.tags.length === 0) return null;
  const rows = review.tags.map(
    (row) => `${row.tag} ${row.trades} ${row.trades === 1 ? "trade" : "trades"} ${signedMoney(row.net)}`,
  );
  const head = `By tag: ${rows.join(" · ")}.`;
  if (review.untagged === 0) return head;
  return `${head} ${review.untagged} ${review.untagged === 1 ? "trade has" : "trades have"} no tag.`;
}

/** Green and red days this week; null without closed trades. */
export function homeWeekReviewDaysLine(review: HomeWeekReview): string | null {
  if (review.trades === 0) return null;
  const green = `${review.greenDays} green ${review.greenDays === 1 ? "day" : "days"}`;
  const red = `${review.redDays} red ${review.redDays === 1 ? "day" : "days"}`;
  return `${green}, ${red} this week.`;
}

/** Fees and funding this week; null when they were zero. */
export function homeWeekReviewCostsLine(review: HomeWeekReview): string | null {
  if (review.trades === 0) return null;
  if (Math.abs(review.costs) < 0.005) return null;
  if (review.costs > 0) return `Fees and funding took ${plainMoney(review.costs)} this week.`;
  return `Fees and funding added ${plainMoney(-review.costs)} this week.`;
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

function signedR2(value: number): string {
  return `${value > 0 ? "+" : ""}${value.toFixed(2)}R`;
}

/** Plain text for the copy button: the same week review, ready to paste. */
export function homeWeekReviewSummaryText(review: HomeWeekReview): string {
  const lines = [`ezur bot week in review (${review.startLabel} to ${review.endLabel})`];
  if (review.trades === 0) {
    lines.push("No trades closed this week yet.");
    lines.push("A week is a small sample: a hint, not a verdict. Paper money only.");
    return lines.join("\n");
  }
  const flat = review.flats > 0 ? `, ${review.flats} flat` : "";
  lines.push(`Trades: ${review.trades} (${review.wins} won, ${review.losses} lost${flat})`);
  const parts = [`Net ${signedMoney2(review.net)}`];
  if (review.avgR !== null) parts.push(`average ${signedR2(review.avgR)}`);
  parts.push(
    review.profitFactor !== null ? `profit factor ${review.profitFactor.toFixed(2)}` : "no losses yet",
  );
  lines.push(parts.join(" · "));
  if (review.best && review.worst) {
    const one = (row: WeekTradeRow) =>
      `${row.symbol} ${signedMoney2(row.pnl)}${row.r !== null ? ` (${signedR2(row.r)})` : ""}`;
    if (review.best === review.worst) {
      lines.push(`Only trade: ${one(review.best)}`);
    } else {
      lines.push(`Best trade: ${one(review.best)}`);
      lines.push(`Worst trade: ${one(review.worst)}`);
    }
  }
  if (review.tags.length > 0) {
    const rows = review.tags.map(
      (row) =>
        `${row.tag} ${row.trades} ${row.trades === 1 ? "trade" : "trades"} ${signedMoney2(row.net)}`,
    );
    const tail =
      review.untagged > 0
        ? ` · ${review.untagged} ${review.untagged === 1 ? "trade" : "trades"} with no tag`
        : "";
    lines.push(`By tag: ${rows.join(" · ")}${tail}`);
  }
  if (Math.abs(review.costs) >= 0.005) {
    lines.push(
      review.costs > 0
        ? `Fees and funding took ${money2(review.costs)}`
        : `Fees and funding added ${money2(-review.costs)}`,
    );
  }
  const green = `${review.greenDays} green ${review.greenDays === 1 ? "day" : "days"}`;
  const red = `${review.redDays} red ${review.redDays === 1 ? "day" : "days"}`;
  lines.push(`${green}, ${red}`);
  lines.push("A week is a small sample: a hint, not a verdict. Paper money only.");
  return lines.join("\n");
}
