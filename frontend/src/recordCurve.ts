/**
 * Record charts: equity curve and daily P/L built from the closed paper trades.
 *
 * The Record page used to be a flat table. The curve is the honest picture of
 * the same rows: cumulative net result after fees, from zero, in close order.
 * Trades without a measured P/L stay out of the curve and are counted apart.
 */
export interface TradeLike {
  pnl_net?: unknown;
  closed_ts?: unknown;
  opened_ts?: unknown;
  symbol?: unknown;
  side?: unknown;
  id?: unknown;
}

export interface CurvePoint {
  ts: string;
  equity: number;
  id: string | number | null;
}

export interface DayPnl {
  day: string;
  pnl: number;
  trades: number;
}

export interface MonthPnl {
  month: string;
  pnl: number;
  trades: number;
  wins: number;
}

export interface RecordStats {
  trades: number;
  measured: number;
  wins: number;
  losses: number;
  flats: number;
  winRate: number | null;
  net: number;
  best: number | null;
  worst: number | null;
  maxDrawdown: number;
  maxDrawdownPct: number | null;
  monthly: MonthPnl[];
  avgHoldMinutes: number | null;
}

export interface RecordCurve {
  points: CurvePoint[];
  daily: DayPnl[];
  stats: RecordStats;
}

function num(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

/** UTC day of a close timestamp; rows without a day are grouped under "unknown". */
export function closeDay(ts: unknown): string {
  if (typeof ts !== "string" || ts.length < 10) return "unknown";
  const day = ts.slice(0, 10);
  return /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : "unknown";
}

export function buildRecordCurve(rows: TradeLike[]): RecordCurve {
  const measured: { pnl: number; ts: string; id: string | number | null; order: number; holdMin: number | null }[] = [];
  rows.forEach((row, order) => {
    const pnl = num(row.pnl_net);
    if (pnl === null) return;
    let holdMin: number | null = null;
    if (typeof row.opened_ts === "string" && typeof row.closed_ts === "string") {
      const opened = Date.parse(row.opened_ts);
      const closed = Date.parse(row.closed_ts);
      if (Number.isFinite(opened) && Number.isFinite(closed) && closed >= opened) {
        holdMin = (closed - opened) / 60000;
      }
    }
    measured.push({
      pnl,
      ts: typeof row.closed_ts === "string" ? row.closed_ts : "",
      id: typeof row.id === "number" || typeof row.id === "string" ? row.id : null,
      order,
      holdMin,
    });
  });
  // Close order: by timestamp, ties keep the row order returned by the server.
  measured.sort((a, b) => (a.ts < b.ts ? -1 : a.ts > b.ts ? 1 : a.order - b.order));

  const points: CurvePoint[] = [];
  const byDay = new Map<string, DayPnl>();
  let equity = 0;
  let peak = 0;
  let maxDrawdown = 0;
  let wins = 0;
  let losses = 0;
  let flats = 0;
  let best: number | null = null;
  let worst: number | null = null;
  const byMonth = new Map<string, MonthPnl>();
  let holdSum = 0;
  let holdCount = 0;

  for (const trade of measured) {
    equity += trade.pnl;
    points.push({ ts: trade.ts, equity, id: trade.id });
    if (trade.pnl > peak) peak = trade.pnl > 0 ? equity : peak;
    const drawdown = peak - equity;
    if (drawdown > maxDrawdown) maxDrawdown = drawdown;
    if (trade.pnl > 1e-9) wins += 1;
    else if (trade.pnl < -1e-9) losses += 1;
    else flats += 1;
    if (best === null || trade.pnl > best) best = trade.pnl;
    if (worst === null || trade.pnl < worst) worst = trade.pnl;
    if (trade.holdMin !== null) {
      holdSum += trade.holdMin;
      holdCount += 1;
    }
    const month = closeDay(trade.ts).slice(0, 7);
    const monthKey = month === "unknown" ? "unknown" : month;
    const monthEntry = byMonth.get(monthKey) ?? { month: monthKey, pnl: 0, trades: 0, wins: 0 };
    monthEntry.pnl += trade.pnl;
    monthEntry.trades += 1;
    if (trade.pnl > 1e-9) monthEntry.wins += 1;
    byMonth.set(monthKey, monthEntry);
    const day = closeDay(trade.ts);
    const entry = byDay.get(day) ?? { day, pnl: 0, trades: 0 };
    entry.pnl += trade.pnl;
    entry.trades += 1;
    byDay.set(day, entry);
  }

  const daily = Array.from(byDay.values()).sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : 0));
  const highWater = Math.max(0, ...points.map((point) => point.equity));
  const net = equity;
  return {
    points,
    daily,
    stats: {
      trades: rows.length,
      measured: measured.length,
      wins,
      losses,
      flats,
      winRate: measured.length > 0 ? (100 * wins) / measured.length : null,
      net,
      best,
      worst,
      maxDrawdown,
      maxDrawdownPct: highWater > 0 ? (100 * maxDrawdown) / highWater : null,
      monthly: Array.from(byMonth.values()).sort((a, b) => (a.month < b.month ? -1 : a.month > b.month ? 1 : 0)),
      avgHoldMinutes: holdCount > 0 ? holdSum / holdCount : null,
    },
  };
}

/** Scale a series to an SVG box, leaving a small vertical margin. */
export function scaleSeries(
  values: number[],
  width: number,
  height: number,
  padding = 8,
): { x: number; y: number }[] {
  if (values.length === 0) return [];
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  const span = max - min || 1;
  const inner = Math.max(1, height - padding * 2);
  return values.map((value, index) => ({
    x: values.length === 1 ? width / 2 : (index / (values.length - 1)) * width,
    y: padding + (1 - (value - min) / span) * inner,
  }));
}
