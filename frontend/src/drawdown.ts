/**
 * Drawdown episodes from a closed-trade equity curve.
 *
 * An episode starts when the equity falls below its running peak and ends when
 * it makes a new high. The peak starts at the initial capital when it is known,
 * so a losing first trade is a drawdown too.
 */

export interface DrawdownPoint {
  ts: string;
  equity: number;
}

export interface DrawdownEpisode {
  /** Index of the peak point, or -1 when the peak is the initial capital. */
  peakIndex: number;
  /** Index of the lowest point of the episode. */
  troughIndex: number;
  /** Index of the point that made a new high, or null while still under water. */
  recoveryIndex: number | null;
  peakTs: string | null;
  troughTs: string;
  recoveryTs: string | null;
  peakEquity: number;
  troughEquity: number;
  /** Depth in percent, as a positive number (12.5 means a 12.5% fall). */
  depthPct: number;
  /** Days from the peak to the trough. */
  daysToTrough: number;
  /** Days from the trough to the recovery; null while still under water. */
  daysToRecover: number | null;
  /** Days from the peak to the recovery; null while still under water. */
  daysTotal: number | null;
  recovered: boolean;
}

function daysBetween(from: string | null, to: string | null): number {
  if (!from || !to) return 0;
  const a = Date.parse(from);
  const b = Date.parse(to);
  if (!Number.isFinite(a) || !Number.isFinite(b)) return 0;
  return Math.max(0, Math.round((b - a) / 86_400_000));
}

function validBaseline(baseline?: number | null): number | null {
  return typeof baseline === "number" && Number.isFinite(baseline) && baseline > 0 ? baseline : null;
}

/**
 * Every drawdown episode in order. Points with a non-finite equity are skipped.
 * A curve that never falls below its peak returns an empty list.
 */
export function drawdownEpisodes(
  points: DrawdownPoint[],
  baseline?: number | null,
): DrawdownEpisode[] {
  const start = validBaseline(baseline);
  const episodes: DrawdownEpisode[] = [];
  let peak = start ?? -Infinity;
  let peakIndex = -1;
  let peakTs: string | null = null;
  let inEpisode = false;
  let trough = Infinity;
  let troughIndex = -1;
  let troughTs = "";
  let troughPeak = 0;
  let troughPeakIndex = -1;
  let troughPeakTs: string | null = null;

  const close = (recoveryIndex: number | null, recoveryTs: string | null) => {
    if (!inEpisode || troughPeak <= 0) {
      inEpisode = false;
      return;
    }
    const depthPct = ((troughPeak - trough) / troughPeak) * 100;
    if (depthPct > 0) {
      episodes.push({
        peakIndex: troughPeakIndex,
        troughIndex,
        recoveryIndex,
        peakTs: troughPeakTs,
        troughTs,
        recoveryTs,
        peakEquity: troughPeak,
        troughEquity: trough,
        depthPct,
        daysToTrough: daysBetween(troughPeakTs, troughTs),
        daysToRecover: recoveryIndex === null ? null : daysBetween(troughTs, recoveryTs),
        daysTotal: recoveryIndex === null ? null : daysBetween(troughPeakTs, recoveryTs),
        recovered: recoveryIndex !== null,
      });
    }
    inEpisode = false;
  };

  points.forEach((point, index) => {
    const equity = point?.equity;
    if (typeof equity !== "number" || !Number.isFinite(equity)) return;
    if (equity >= peak) {
      if (inEpisode) close(index, point.ts ?? null);
      peak = equity;
      peakIndex = index;
      peakTs = point.ts ?? null;
      return;
    }
    if (!inEpisode) {
      inEpisode = true;
      trough = equity;
      troughIndex = index;
      troughTs = point.ts ?? "";
      troughPeak = peak;
      troughPeakIndex = peakIndex;
      troughPeakTs = peakTs;
      return;
    }
    if (equity < trough) {
      trough = equity;
      troughIndex = index;
      troughTs = point.ts ?? "";
    }
  });
  if (inEpisode) close(null, null);
  return episodes;
}

export interface DrawdownSummary {
  /** Every episode, in order. */
  episodes: DrawdownEpisode[];
  /** The deepest episode, or null when the curve never fell. */
  worst: DrawdownEpisode | null;
  /** The longest episode from peak to recovery (or to now), or null. */
  longest: DrawdownEpisode | null;
  /** Depth of the current drawdown in percent; 0 at a new high. */
  currentPct: number;
  /** Days under the running peak right now; 0 at a new high. */
  currentDays: number;
  /** Share of points under water, 0 to 100. */
  timeUnderPct: number;
  /** Average depth of the episodes in percent; 0 without episodes. */
  avgDepthPct: number;
  /** Episodes that made a new high again. */
  recoveredCount: number;
  /** Deepest fall in percent; 0 when the curve never fell. */
  maxDepthPct: number;
}

/** The drawdown picture: worst, longest, current and how much time under water. */
export function drawdownSummary(
  points: DrawdownPoint[],
  baseline?: number | null,
): DrawdownSummary {
  const start = validBaseline(baseline);
  const episodes = drawdownEpisodes(points, baseline);
  let peak = start ?? -Infinity;
  let under = 0;
  let total = 0;
  let currentPct = 0;
  let peakTs: string | null = null;
  let lastTs: string | null = null;
  for (const point of points) {
    const equity = point?.equity;
    if (typeof equity !== "number" || !Number.isFinite(equity)) continue;
    total += 1;
    lastTs = point.ts ?? lastTs;
    if (equity >= peak) {
      peak = equity;
      peakTs = point.ts ?? null;
      currentPct = 0;
    } else {
      under += 1;
      currentPct = peak > 0 ? ((peak - equity) / peak) * 100 : 0;
    }
  }
  let worst: DrawdownEpisode | null = null;
  let longest: DrawdownEpisode | null = null;
  for (const episode of episodes) {
    if (!worst || episode.depthPct > worst.depthPct) worst = episode;
    const span = episode.daysTotal ?? daysBetween(episode.peakTs, lastTs);
    const longestSpan = longest ? (longest.daysTotal ?? daysBetween(longest.peakTs, lastTs)) : -1;
    if (!longest || span > longestSpan) longest = episode;
  }
  const avgDepthPct =
    episodes.length > 0
      ? episodes.reduce((sum, episode) => sum + episode.depthPct, 0) / episodes.length
      : 0;
  return {
    episodes,
    worst,
    longest,
    currentPct,
    currentDays: currentPct > 0 ? daysBetween(peakTs, lastTs) : 0,
    timeUnderPct: total > 0 ? (under / total) * 100 : 0,
    avgDepthPct,
    recoveredCount: episodes.filter((episode) => episode.recovered).length,
    maxDepthPct: worst ? worst.depthPct : 0,
  };
}

/** The top episodes by depth, deepest first. */
export function topDrawdowns(episodes: DrawdownEpisode[], limit = 5): DrawdownEpisode[] {
  return [...episodes].sort((a, b) => b.depthPct - a.depthPct).slice(0, Math.max(0, limit));
}

/** A short date for a timestamp: "2026-03-14", or "start" when there is none. */
export function drawdownDay(ts: string | null): string {
  if (!ts) return "start";
  const parsed = Date.parse(ts);
  if (!Number.isFinite(parsed)) return ts.slice(0, 10) || "start";
  return new Date(parsed).toISOString().slice(0, 10);
}

/** "12 days", "1 day", "under a day". */
export function drawdownDays(days: number): string {
  if (!Number.isFinite(days) || days <= 0) return "under a day";
  const rounded = Math.round(days);
  return `${rounded} ${rounded === 1 ? "day" : "days"}`;
}
