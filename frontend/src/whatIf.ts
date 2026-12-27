/**
 * What-if simulator: replay the closed trades at a different starting capital
 * and a different risk per trade.
 *
 * Every trade risks a fixed share of the equity at that moment, so the money
 * made or lost is equity * risk% * R. The R multiples come from the closed
 * trades; the order is the close order.
 */

export interface WhatIfTrade {
  r_multiple: number;
  closed_ts: string;
}

export interface WhatIfInput {
  capital: number;
  riskPct: number;
}

export interface WhatIfPoint {
  ts: string;
  equity: number;
}

export interface WhatIfResult {
  trades: number;
  capital: number;
  riskPct: number;
  points: WhatIfPoint[];
  finalEquity: number;
  totalReturnPct: number;
  maxDrawdownPct: number;
  worstStreak: number;
  bestTradePct: number;
  worstTradePct: number;
  /** Years between the first and the last close; null under two trades. */
  years: number | null;
  /** Yearly return in percent at this capital and risk; null under a year of data. */
  cagrPct: number | null;
  /** Money risked on the next trade at the final equity. */
  nextRiskMoney: number;
  /** True when the equity hit zero on the way. */
  ruined: boolean;
}

/** The closed trades with a usable R multiple, in close order. */
export function whatIfTrades(rows: Array<Record<string, unknown>>): WhatIfTrade[] {
  const out: WhatIfTrade[] = [];
  for (const row of rows) {
    const r = Number(row?.r_multiple);
    const ts = String(row?.closed_ts ?? "");
    if (!Number.isFinite(r) || !ts) continue;
    out.push({ r_multiple: r, closed_ts: ts });
  }
  out.sort((a, b) => {
    const ta = Date.parse(a.closed_ts);
    const tb = Date.parse(b.closed_ts);
    if (Number.isFinite(ta) && Number.isFinite(tb) && ta !== tb) return ta - tb;
    return a.closed_ts.localeCompare(b.closed_ts);
  });
  return out;
}

/** Replay the R sequence at a fixed risk share of the equity. */
export function simulateWhatIf(trades: WhatIfTrade[], input: WhatIfInput): WhatIfResult {
  const capital =
    Number.isFinite(input.capital) && input.capital > 0 ? input.capital : 25_000;
  const riskPct =
    Number.isFinite(input.riskPct) && input.riskPct > 0 ? input.riskPct : 1;
  const risk = riskPct / 100;
  let equity = capital;
  let peak = capital;
  let maxDrawdownPct = 0;
  let streak = 0;
  let worstStreak = 0;
  let bestTradePct = 0;
  let worstTradePct = 0;
  let ruined = false;
  const points: WhatIfPoint[] = [];
  for (const trade of trades) {
    if (ruined) break;
    const pnl = equity * risk * trade.r_multiple;
    const before = equity;
    equity = Math.max(0, equity + pnl);
    const movePct = before > 0 ? (pnl / before) * 100 : 0;
    if (movePct > bestTradePct) bestTradePct = movePct;
    if (movePct < worstTradePct) worstTradePct = movePct;
    if (trade.r_multiple < 0) {
      streak += 1;
      if (streak > worstStreak) worstStreak = streak;
    } else {
      streak = 0;
    }
    if (equity > peak) peak = equity;
    const dd = peak > 0 ? ((peak - equity) / peak) * 100 : 0;
    if (dd > maxDrawdownPct) maxDrawdownPct = dd;
    if (equity <= 0) ruined = true;
    points.push({ ts: trade.closed_ts, equity });
  }
  const finalEquity = equity;
  const totalReturnPct = capital > 0 ? ((finalEquity - capital) / capital) * 100 : 0;
  let years: number | null = null;
  if (trades.length >= 2) {
    const first = Date.parse(trades[0].closed_ts);
    const last = Date.parse(trades[trades.length - 1].closed_ts);
    if (Number.isFinite(first) && Number.isFinite(last) && last > first) {
      years = (last - first) / (365.25 * 86_400_000);
    }
  }
  let cagrPct: number | null = null;
  if (years !== null && years >= 0.25 && finalEquity > 0 && capital > 0) {
    cagrPct = (Math.pow(finalEquity / capital, 1 / years) - 1) * 100;
  }
  return {
    trades: points.length,
    capital,
    riskPct,
    points,
    finalEquity,
    totalReturnPct,
    maxDrawdownPct,
    worstStreak,
    bestTradePct,
    worstTradePct,
    years,
    cagrPct,
    nextRiskMoney: finalEquity * risk,
    ruined,
  };
}

/** Small seeded random generator so the risk numbers repeat on every render. */
export function mulberry32(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export interface WhatIfRisk {
  runs: number;
  /** Share of runs that fell 20% or more from the peak, 0 to 1. */
  chanceDrawdown20: number;
  /** Share of runs that ended below the starting capital, 0 to 1. */
  chanceLoss: number;
  /** Share of runs that lost 50% or more, 0 to 1. */
  chanceHalf: number;
  medianFinal: number;
  p05Final: number;
  p95Final: number;
  medianMaxDd: number;
}

function percentile(sorted: number[], share: number): number {
  if (sorted.length === 0) return 0;
  const index = Math.min(sorted.length - 1, Math.max(0, Math.floor(share * (sorted.length - 1))));
  return sorted[index];
}

/**
 * Shuffle the R sequence many times and replay it at the same capital and
 * risk. The order of the trades changes, the trades do not: this reads how
 * much the result depends on the order they came in.
 */
export function whatIfRisk(
  trades: WhatIfTrade[],
  input: WhatIfInput,
  runs = 300,
  seed = 1,
): WhatIfRisk {
  const count = Math.max(1, Math.round(runs));
  if (trades.length === 0) {
    return {
      runs: count,
      chanceDrawdown20: 0,
      chanceLoss: 0,
      chanceHalf: 0,
      medianFinal: input.capital,
      p05Final: input.capital,
      p95Final: input.capital,
      medianMaxDd: 0,
    };
  }
  const random = mulberry32(seed);
  const finals: number[] = [];
  const drawdowns: number[] = [];
  let hit20 = 0;
  let lost = 0;
  let half = 0;
  const order = trades.map((trade) => trade.r_multiple);
  const capital = Number.isFinite(input.capital) && input.capital > 0 ? input.capital : 25_000;
  const risk = (Number.isFinite(input.riskPct) && input.riskPct > 0 ? input.riskPct : 1) / 100;
  for (let run = 0; run < count; run += 1) {
    const shuffled = [...order];
    for (let index = shuffled.length - 1; index > 0; index -= 1) {
      const swap = Math.floor(random() * (index + 1));
      [shuffled[index], shuffled[swap]] = [shuffled[swap], shuffled[index]];
    }
    let equity = 1;
    let peak = 1;
    let maxDd = 0;
    for (const r of shuffled) {
      equity = Math.max(0, equity * (1 + risk * r));
      if (equity > peak) peak = equity;
      const dd = peak > 0 ? ((peak - equity) / peak) * 100 : 0;
      if (dd > maxDd) maxDd = dd;
      if (equity <= 0) break;
    }
    const finalEquity = equity * capital;
    finals.push(finalEquity);
    drawdowns.push(maxDd);
    if (maxDd >= 20) hit20 += 1;
    if (finalEquity < capital) lost += 1;
    if (finalEquity <= capital * 0.5) half += 1;
  }
  finals.sort((a, b) => a - b);
  drawdowns.sort((a, b) => a - b);
  return {
    runs: count,
    chanceDrawdown20: hit20 / count,
    chanceLoss: lost / count,
    chanceHalf: half / count,
    medianFinal: percentile(finals, 0.5),
    p05Final: percentile(finals, 0.05),
    p95Final: percentile(finals, 0.95),
    medianMaxDd: percentile(drawdowns, 0.5),
  };
}

/** A small SVG path for the simulated equity curve in a width x height box. */
export function whatIfCurvePath(
  points: WhatIfPoint[],
  capital: number,
  width = 640,
  height = 120,
  pad = 6,
): { d: string; area: string; zeroY: number } | null {
  if (points.length < 2) return null;
  const w = Math.max(20, width);
  const h = Math.max(20, height);
  const p = Math.max(0, Math.min(pad, h / 2 - 1));
  const values = points.map((point) => point.equity);
  const top = Math.max(capital, ...values);
  const bottom = Math.min(capital, ...values);
  const span = top - bottom || 1;
  const inner = h - p * 2;
  const xOf = (index: number) => (index / (points.length - 1)) * w;
  const yOf = (value: number) => p + ((top - value) / span) * inner;
  const xy = values.map((value, index) => [xOf(index), yOf(value)] as const);
  const d = xy
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");
  const floor = h.toFixed(1);
  return {
    d,
    area: `${d} L${w.toFixed(1)} ${floor} L0 ${floor} Z`,
    zeroY: yOf(capital),
  };
}

/** "about 12%", "under 1%", "over 99%". */
export function whatIfChance(share: number): string {
  if (!Number.isFinite(share) || share <= 0) return "0%";
  if (share >= 0.995) return "over 99%";
  if (share <= 0.005) return "under 1%";
  return `about ${Math.round(share * 100)}%`;
}
