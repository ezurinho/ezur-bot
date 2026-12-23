/**
 * How much room is left before the drawdown stop. Read-only, from the
 * snapshot: the stop is measured from the best equity the account has seen.
 */

export interface DrawdownRoom {
  /** How far the account is under its best, in percent (0 at a new high). */
  underPct: number;
  /** Room left before the stop, in percent of the best. */
  roomPct: number;
  /** Money left before the stop. */
  roomMoney: number;
  /** The stop limit in percent. */
  limitPct: number;
  /** True when the account is at its best (under 0.05%). */
  atBest: boolean;
  /** True when the account is at or past the stop. */
  reached: boolean;
}

function finite(value: number | null | undefined): number | null {
  if (value === null || value === undefined) return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

function pctText(value: number): string {
  const rounded = round1(value);
  return `${Number.isInteger(rounded) ? rounded : rounded.toFixed(1)}%`;
}

export function drawdownRoom(
  equity: number | null | undefined,
  peakEquity: number | null | undefined,
  limitPct: number | null | undefined,
): DrawdownRoom | null {
  const eq = finite(equity);
  const peak = finite(peakEquity);
  const limit = finite(limitPct);
  if (eq === null || peak === null || peak <= 0 || eq < 0) return null;
  if (limit === null || limit <= 0) return null;
  const under = Math.max(0, ((peak - eq) / peak) * 100);
  const room = Math.max(0, limit - under);
  return {
    underPct: round1(under),
    roomPct: round1(room),
    roomMoney: Math.max(0, (peak * room) / 100),
    limitPct: limit,
    atBest: under < 0.05,
    reached: under >= limit,
  };
}

/**
 * Plain line for the Is it safe? card: how far the account is under its best
 * and how much room is left before the drawdown stop.
 */
export function drawdownRoomLine(
  equity: number | null | undefined,
  peakEquity: number | null | undefined,
  limitPct: number | null | undefined,
): string | null {
  const limit = finite(limitPct);
  if (limit === null || limit <= 0) return "No drawdown stop is set.";
  const room = drawdownRoom(equity, peakEquity, limit);
  if (!room) return null;
  const limitText = pctText(room.limitPct);
  if (room.reached) {
    return `The account is ${pctText(room.underPct)} under its best: past the ${limitText} drawdown stop.`;
  }
  if (room.atBest) {
    return `The account is at its best: ${pctText(room.roomPct)} room before the drawdown stop.`;
  }
  return `The account is ${pctText(room.underPct)} under its best: ${pctText(room.roomPct)} room before the drawdown stop.`;
}
