import { toFinite } from "./utils";

type Trade = Record<string, unknown>;

export interface YearCosts {
  trades: number;
  fees: number;
  /** Positive = funding collected; negative = funding paid. */
  funding: number;
  /** Fees minus funding collected; negative when funding paid back more than the fees. */
  costs: number;
  net: number;
  /** Net before fees and funding. */
  gross: number;
}

/** This year's closed trades: what they paid in fees and funding, and the net before them. */
export function yearCosts(trades: Trade[], nowMs: number): YearCosts {
  const year = new Date(nowMs).getUTCFullYear();
  let count = 0;
  let fees = 0;
  let funding = 0;
  let net = 0;
  for (const trade of trades) {
    const raw = trade.closed_ts;
    if (raw === null || raw === undefined) continue;
    const when = new Date(String(raw));
    if (Number.isNaN(when.getTime()) || when.getUTCFullYear() !== year) continue;
    const pnl = toFinite(trade.pnl_net);
    if (pnl === null) continue;
    fees += toFinite(trade.fees) ?? 0;
    funding += toFinite(trade.funding) ?? 0;
    net += pnl;
    count += 1;
  }
  const costs = fees - funding;
  return { trades: count, fees, funding, costs, net, gross: net + costs };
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

/** Plain line for the year's costs; null without closed trades. */
export function yearCostsLine(costs: YearCosts): string | null {
  if (costs.trades <= 0) return null;
  if (Math.abs(costs.costs) < 0.005) return "No fees or funding this year so far.";
  if (costs.costs > 0) {
    return `Fees and funding took ${money2(costs.costs)} this year. Before them the year would be ${signedMoney2(costs.gross)}.`;
  }
  return `Fees and funding added ${money2(-costs.costs)} this year. Before them the year would be ${signedMoney2(costs.gross)}.`;
}
