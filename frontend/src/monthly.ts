/**
 * Monthly returns heatmap: the closed trades grouped by calendar month.
 *
 * The return of a month is the money made or lost in that month against the
 * equity at the start of the month (the starting capital plus every earlier
 * close). The money is the sum of the net PnL of the closed trades.
 */

export interface MonthlyCell {
  year: number;
  month: number;
  pnl: number;
  trades: number;
  wins: number;
  losses: number;
  winRate: number | null;
  returnPct: number | null;
}

export interface MonthlyYear {
  year: number;
  months: Array<MonthlyCell | null>;
  pnl: number;
  returnPct: number | null;
  trades: number;
  wins: number;
  losses: number;
  winRate: number | null;
  best: MonthlyCell | null;
  worst: MonthlyCell | null;
  positive: number;
  negative: number;
}

export type MonthlyMode = "returns" | "winrate" | "trades";

export interface MonthlyHeatmap {
  years: MonthlyYear[];
  pnl: number;
  trades: number;
  best: MonthlyCell | null;
  worst: MonthlyCell | null;
  positive: number;
  negative: number;
}

export const MONTH_NAMES = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
];

export const MONTH_FULL = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

interface TradeRow {
  ms: number;
  year: number;
  month: number;
  pnl: number;
}

function parseRows(rows: Array<Record<string, unknown>>): TradeRow[] {
  const out: TradeRow[] = [];
  for (const row of rows) {
    const ts = String(row?.closed_ts ?? "");
    const pnl = Number(row?.pnl_net);
    if (!ts || !Number.isFinite(pnl)) continue;
    const ms = Date.parse(ts);
    if (!Number.isFinite(ms)) continue;
    const date = new Date(ms);
    out.push({ ms, year: date.getUTCFullYear(), month: date.getUTCMonth() + 1, pnl });
  }
  out.sort((a, b) => a.ms - b.ms);
  return out;
}

function rank(cell: MonthlyCell, byReturn: boolean): number {
  return byReturn ? (cell.returnPct ?? 0) : cell.pnl;
}

function pickExtreme(cells: MonthlyCell[], byReturn: boolean, wantBest: boolean): MonthlyCell | null {
  let chosen: MonthlyCell | null = null;
  for (const cell of cells) {
    if (chosen === null) {
      chosen = cell;
      continue;
    }
    const value = rank(cell, byReturn);
    const current = rank(chosen, byReturn);
    if (wantBest ? value > current : value < current) chosen = cell;
  }
  return chosen;
}

/** The monthly heatmap of the closed trades, oldest year first. */
export function monthlyReturns(
  rows: Array<Record<string, unknown>>,
  initialCapital?: number | null,
): MonthlyHeatmap {
  const trades = parseRows(rows);
  const base =
    typeof initialCapital === "number" && Number.isFinite(initialCapital) && initialCapital > 0
      ? initialCapital
      : null;
  const byReturn = base !== null;
  const months = new Map<string, { year: number; month: number; pnl: number; trades: number; wins: number; losses: number; startEquity: number | null }>();
  const yearStart = new Map<number, number | null>();
  let equity: number | null = base;
  for (const trade of trades) {
    const key = `${trade.year}-${trade.month}`;
    let bucket = months.get(key);
    if (!bucket) {
      bucket = { year: trade.year, month: trade.month, pnl: 0, trades: 0, wins: 0, losses: 0, startEquity: equity };
      months.set(key, bucket);
    }
    if (!yearStart.has(trade.year)) yearStart.set(trade.year, equity);
    bucket.pnl += trade.pnl;
    bucket.trades += 1;
    if (trade.pnl > 0) bucket.wins += 1;
    else if (trade.pnl < 0) bucket.losses += 1;
    if (equity !== null) equity += trade.pnl;
  }
  if (months.size === 0) {
    return { years: [], pnl: 0, trades: 0, best: null, worst: null, positive: 0, negative: 0 };
  }
  const cells: MonthlyCell[] = [];
  for (const bucket of months.values()) {
    const returnPct =
      bucket.startEquity !== null && bucket.startEquity > 0
        ? (bucket.pnl / bucket.startEquity) * 100
        : null;
    cells.push({
      year: bucket.year,
      month: bucket.month,
      pnl: bucket.pnl,
      trades: bucket.trades,
      wins: bucket.wins,
      losses: bucket.losses,
      winRate: bucket.trades > 0 ? (bucket.wins / bucket.trades) * 100 : null,
      returnPct,
    });
  }
  const years = Array.from(new Set(cells.map((cell) => cell.year))).sort((a, b) => a - b);
  const yearRows: MonthlyYear[] = years.map((year) => {
    const yearCells = cells.filter((cell) => cell.year === year);
    const slots: Array<MonthlyCell | null> = Array.from({ length: 12 }, () => null);
    for (const cell of yearCells) slots[cell.month - 1] = cell;
    const pnl = yearCells.reduce((sum, cell) => sum + cell.pnl, 0);
    const start = yearStart.get(year) ?? null;
    const trades = yearCells.reduce((sum, cell) => sum + cell.trades, 0);
    const wins = yearCells.reduce((sum, cell) => sum + cell.wins, 0);
    const losses = yearCells.reduce((sum, cell) => sum + cell.losses, 0);
    return {
      year,
      months: slots,
      pnl,
      returnPct: start !== null && start > 0 ? (pnl / start) * 100 : null,
      trades,
      wins,
      losses,
      winRate: trades > 0 ? (wins / trades) * 100 : null,
      best: pickExtreme(yearCells, byReturn, true),
      worst: pickExtreme(yearCells, byReturn, false),
      positive: yearCells.filter((cell) => cell.pnl > 0).length,
      negative: yearCells.filter((cell) => cell.pnl < 0).length,
    };
  });
  return {
    years: yearRows,
    pnl: cells.reduce((sum, cell) => sum + cell.pnl, 0),
    trades: cells.reduce((sum, cell) => sum + cell.trades, 0),
    best: pickExtreme(cells, byReturn, true),
    worst: pickExtreme(cells, byReturn, false),
    positive: cells.filter((cell) => cell.pnl > 0).length,
    negative: cells.filter((cell) => cell.pnl < 0).length,
  };
}

/** "+3.2%" or "—" when there is no starting equity to divide by. */
export function monthlyPct(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toFixed(1)}%`;
}

/** "+1,234.00" or "-1,234.00" in plain dollars. */
export function monthlyMoney(value: number): string {
  if (!Number.isFinite(value)) return "—";
  const sign = value > 0 ? "+" : value < 0 ? "-" : "";
  const abs = Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return `${sign}$${abs}`;
}

/** "up", "down" or "flat" for the cell colour. */
export function monthlyTone(returnPct: number | null | undefined, pnl?: number): "up" | "down" | "flat" {
  const value = returnPct ?? pnl ?? 0;
  if (!Number.isFinite(value) || Math.abs(value) < 0.05) return "flat";
  return value > 0 ? "up" : "down";
}

/** Colour depth from 1 to 4 by the size of the move; 0 for flat or unknown. */
export function monthlyLevel(returnPct: number | null | undefined): number {
  if (returnPct === null || returnPct === undefined || !Number.isFinite(returnPct)) return 0;
  const size = Math.abs(returnPct);
  if (size < 0.05) return 0;
  if (size < 2) return 1;
  if (size < 5) return 2;
  if (size < 10) return 3;
  return 4;
}

/** "March 2026: +3.2% · +$1,234.00 · 12 trades · 58% wins". */
export function monthlyCellText(cell: MonthlyCell): string {
  const name = MONTH_FULL[cell.month - 1] ?? String(cell.month);
  const trades = `${cell.trades} trade${cell.trades === 1 ? "" : "s"}`;
  const wins = cell.winRate === null ? "" : ` · ${cell.winRate.toFixed(0)}% wins`;
  return `${name} ${cell.year}: ${monthlyPct(cell.returnPct)} · ${monthlyMoney(cell.pnl)} · ${trades}${wins}`;
}

/** The text of one cell for the chosen mode. */
export function monthlyCellValue(cell: MonthlyCell, mode: MonthlyMode): string {
  if (mode === "winrate") return cell.winRate === null ? "—" : `${cell.winRate.toFixed(0)}%`;
  if (mode === "trades") return String(cell.trades);
  return monthlyPct(cell.returnPct);
}

/** The text of the year column for the chosen mode. */
export function monthlyYearValue(year: MonthlyYear, mode: MonthlyMode): string {
  if (mode === "winrate") return year.winRate === null ? "—" : `${year.winRate.toFixed(0)}%`;
  if (mode === "trades") return String(year.trades);
  return monthlyPct(year.returnPct);
}

/** The colour tone of one cell for the chosen mode. */
export function monthlyCellTone(cell: MonthlyCell, mode: MonthlyMode): "up" | "down" | "flat" {
  if (mode === "winrate") {
    if (cell.winRate === null) return "flat";
    if (Math.abs(cell.winRate - 50) < 0.5) return "flat";
    return cell.winRate > 50 ? "up" : "down";
  }
  if (mode === "trades") return "flat";
  return monthlyTone(cell.returnPct, cell.pnl);
}

/** The colour depth of one cell for the chosen mode. */
export function monthlyCellLevel(cell: MonthlyCell, mode: MonthlyMode): number {
  if (mode === "winrate") {
    if (cell.winRate === null) return 0;
    const size = Math.abs(cell.winRate - 50);
    if (size < 0.5) return 0;
    if (size < 10) return 1;
    if (size < 20) return 2;
    if (size < 30) return 3;
    return 4;
  }
  if (mode === "trades") {
    if (cell.trades < 3) return 1;
    if (cell.trades < 6) return 2;
    if (cell.trades < 10) return 3;
    return 4;
  }
  return monthlyLevel(cell.returnPct);
}

/** One line over the whole heatmap. */
export function monthlySummaryLine(view: MonthlyHeatmap): string {
  if (view.trades === 0) return "No closed trades yet.";
  const months = view.years.reduce((sum, year) => sum + year.months.filter(Boolean).length, 0);
  const parts = [
    `${months} month${months === 1 ? "" : "s"} with trades`,
    `${view.positive} up, ${view.negative} down`,
  ];
  if (view.best) parts.push(`best ${MONTH_NAMES[view.best.month - 1]} ${view.best.year} ${monthlyPct(view.best.returnPct)}`);
  if (view.worst) parts.push(`worst ${MONTH_NAMES[view.worst.month - 1]} ${view.worst.year} ${monthlyPct(view.worst.returnPct)}`);
  return parts.join(" · ");
}
