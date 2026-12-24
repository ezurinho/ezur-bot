import type { ExcursionSummary } from "./api";

/**
 * Exit quality from the trade excursions: how much of the best move the
 * winning trades kept, and how much they gave back. Read-only, from
 * `GET /api/stats/excursions`; the server reads the candles while each trade
 * was open and this module never invents a move.
 */
export interface ExitQuality {
  /** Share of the best move kept by winning trades, in percent. */
  capturePct: number;
  /** Best move minus the result on winning trades, in R (total). */
  leftOnTableR: number;
  /** How many trades were measured. */
  covered: number;
  /** True when fewer than 10 trades were measured. */
  small: boolean;
}

export function exitQuality(summary: ExcursionSummary | null | undefined): ExitQuality | null {
  if (!summary || summary.available === false) return null;
  const covered = Number(summary.covered ?? 0);
  if (!Number.isFinite(covered) || covered <= 0) return null;
  const capture = summary.winners?.avg_capture_pct;
  if (capture === null || capture === undefined || !Number.isFinite(capture)) return null;
  const left = summary.left_on_table_r;
  return {
    capturePct: Math.round(capture),
    leftOnTableR: left !== null && left !== undefined && Number.isFinite(left) ? left : 0,
    covered,
    small: covered < 10,
  };
}

/** Plain line for the What worked card: what the exits kept and gave back. */
export function exitQualityLine(summary: ExcursionSummary | null | undefined): string | null {
  const quality = exitQuality(summary);
  if (!quality) return null;
  const left = `${quality.leftOnTableR.toFixed(1)}R`;
  const head = `Winners kept ${quality.capturePct}% of their best move. Left on the table: ${left}.`;
  if (quality.small) {
    return `${head} Only ${quality.covered} ${quality.covered === 1 ? "trade" : "trades"} measured so far: a guide, not a verdict.`;
  }
  return head;
}
