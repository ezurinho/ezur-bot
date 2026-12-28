/**
 * Rolling trade stats: the profit factor, the win rate and the expectancy of
 * the last N closed trades, step by step. It shows how the edge moves over
 * time instead of one number over the whole book.
 */

export interface RollingTrade {
  ts: string;
  pnl: number;
  r: number | null;
}

export interface RollingPoint {
  index: number;
  ts: string;
  profitFactor: number | null;
  noLoss: boolean;
  winRate: number;
  expectancyR: number | null;
  net: number;
}

export interface RollingSummary {
  window: number;
  points: RollingPoint[];
  latest: RollingPoint | null;
  best: RollingPoint | null;
  worst: RollingPoint | null;
  aboveOnePct: number;
  trades: number;
}

export interface RollingPath {
  d: string;
  min: number;
  max: number;
  refY: number | null;
}

/** The closed trades with a usable net PnL, in close order. */
export function rollingTrades(rows: Array<Record<string, unknown>>): RollingTrade[] {
  const out: RollingTrade[] = [];
  for (const row of rows) {
    const ts = String(row?.closed_ts ?? "");
    const pnl = Number(row?.pnl_net);
    if (!ts || !Number.isFinite(pnl) || !Number.isFinite(Date.parse(ts))) continue;
    const rValue = Number(row?.r_multiple);
    out.push({ ts, pnl, r: Number.isFinite(rValue) ? rValue : null });
  }
  out.sort((a, b) => {
    const ta = Date.parse(a.ts);
    const tb = Date.parse(b.ts);
    if (Number.isFinite(ta) && Number.isFinite(tb) && ta !== tb) return ta - tb;
    return a.ts.localeCompare(b.ts);
  });
  return out;
}

/** The rolling stats over the last ``window`` closed trades. */
export function rollingStats(rows: Array<Record<string, unknown>>, window = 20): RollingSummary {
  const trades = rollingTrades(rows);
  const size = Math.max(2, Math.floor(window));
  const points: RollingPoint[] = [];
  for (let index = size - 1; index < trades.length; index += 1) {
    const slice = trades.slice(index - size + 1, index + 1);
    let grossWin = 0;
    let grossLoss = 0;
    let wins = 0;
    let net = 0;
    let rSum = 0;
    let rCount = 0;
    for (const trade of slice) {
      net += trade.pnl;
      if (trade.pnl > 0) {
        grossWin += trade.pnl;
        wins += 1;
      } else if (trade.pnl < 0) {
        grossLoss += -trade.pnl;
      }
      if (trade.r !== null) {
        rSum += trade.r;
        rCount += 1;
      }
    }
    const noLoss = grossLoss === 0 && grossWin > 0;
    points.push({
      index: index + 1,
      ts: trades[index].ts,
      profitFactor: grossLoss > 0 ? grossWin / grossLoss : noLoss ? null : 0,
      noLoss,
      winRate: (wins / size) * 100,
      expectancyR: rCount > 0 ? rSum / rCount : null,
      net,
    });
  }
  const rated = points.filter((point) => point.profitFactor !== null);
  let best: RollingPoint | null = null;
  let worst: RollingPoint | null = null;
  for (const point of rated) {
    if (best === null || (point.profitFactor ?? 0) > (best.profitFactor ?? 0)) best = point;
    if (worst === null || (point.profitFactor ?? 0) < (worst.profitFactor ?? 0)) worst = point;
  }
  const above = rated.filter((point) => (point.profitFactor ?? 0) > 1).length;
  return {
    window: size,
    points,
    latest: points.length > 0 ? points[points.length - 1] : null,
    best,
    worst,
    aboveOnePct: rated.length > 0 ? (above / rated.length) * 100 : 0,
    trades: trades.length,
  };
}

/** An SVG line path for one rolling series, with an optional reference line. */
export function rollingPath(
  points: RollingPoint[],
  key: "profitFactor" | "winRate" | "expectancyR",
  width = 640,
  height = 140,
  pad = 8,
  reference: number | null = null,
): RollingPath | null {
  const values: Array<{ x: number; y: number }> = [];
  let min = Infinity;
  let max = -Infinity;
  points.forEach((point, index) => {
    const raw = point[key];
    if (raw === null || !Number.isFinite(raw)) return;
    const value = Number(raw);
    values.push({ x: index, y: value });
    if (value < min) min = value;
    if (value > max) max = value;
  });
  if (values.length < 2) return null;
  if (reference !== null) {
    if (reference < min) min = reference;
    if (reference > max) max = reference;
  }
  if (max - min < 1e-9) {
    max += 1;
    min -= 1;
  }
  const span = max - min;
  const stepX = points.length > 1 ? (width - pad * 2) / (points.length - 1) : 0;
  const toY = (value: number) => pad + (1 - (value - min) / span) * (height - pad * 2);
  const d = values
    .map((item, i) => `${i === 0 ? "M" : "L"}${(pad + item.x * stepX).toFixed(1)},${toY(item.y).toFixed(1)}`)
    .join(" ");
  return {
    d,
    min,
    max,
    refY: reference === null ? null : toY(reference),
  };
}

/** "1.42" or "no loss" for a rolling profit factor. */
export function rollingPfText(point: RollingPoint | null): string {
  if (!point) return "—";
  if (point.noLoss) return "no loss";
  if (point.profitFactor === null) return "—";
  return point.profitFactor.toFixed(2);
}

/** "58%" for a rolling win rate. */
export function rollingPctText(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value.toFixed(0)}%`;
}

/** "+0.42 R" for a rolling expectancy. */
export function rollingRText(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(2)} R`;
}
