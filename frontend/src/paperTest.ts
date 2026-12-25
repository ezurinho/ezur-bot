import { paperGoalPfLabel } from "./paperGoal";
import type { PaperBuyHoldInfo, PaperGoalInfo, PaperShadowInfo, PaperTestTrade } from "./types";
import { formatDateTime, formatValue, sideLabel, toFinite } from "./utils";

/** Closed and open paper trades since the test started. */
export function paperTestCounts(trades: PaperTestTrade[]): { closed: number; open: number } {
  let closed = 0;
  let open = 0;
  for (const trade of trades) {
    if (trade.status === "open") open += 1;
    else closed += 1;
  }
  return { closed, open };
}

export function signedMoney(value: number): string {
  return `${value > 0 ? "+" : ""}${formatValue(value, "price", 2)}`;
}

export function signedR(value: number | null | undefined): string {
  const r = toFinite(value);
  if (r === null) return "—";
  return `${r > 0 ? "+" : ""}${formatValue(r, "price", 2)}R`;
}

/** One plain line for a paper trade row: "BTC buy · 300 units · entry 45,540.11". */
export function paperTestTradeLine(trade: PaperTestTrade): string {
  const side = trade.side ? sideLabel(trade.side) : "";
  const units = toFinite(trade.units);
  const entry = toFinite(trade.entry_price);
  const exit = toFinite(trade.exit_price);
  const bits: string[] = [];
  if (units !== null) {
    bits.push(`${formatValue(units, "price", units % 1 === 0 ? 0 : 4)} units`);
  }
  if (entry !== null) bits.push(`entry ${formatValue(entry, "price", 2)}`);
  if (trade.status === "open") {
    const mark = toFinite(trade.unrealized ?? trade.pnl_net);
    if (mark !== null) bits.push(`now ${signedMoney(mark)}`);
  } else if (exit !== null) {
    bits.push(`exit ${formatValue(exit, "price", 2)}`);
  }
  return `${trade.symbol} ${side} · ${bits.join(" · ")}`;
}

export function paperShadowPf(shadow: PaperShadowInfo): string {
  const pf = toFinite(shadow.profit_factor);
  if (pf !== null) return pf.toFixed(2);
  if ((shadow.trades ?? 0) > 0 && (shadow.win_rate ?? 0) > 0) return "no losses yet";
  return "—";
}

export function paperShadowWinRate(shadow: PaperShadowInfo): string {
  if ((shadow.trades ?? 0) <= 0) return "—";
  return `${Math.round((shadow.win_rate ?? 0) * 100)}%`;
}

export function paperShadowAvgR(shadow: PaperShadowInfo): string {
  if ((shadow.trades ?? 0) <= 0) return "—";
  return signedR(shadow.avg_r ?? 0);
}

export function paperShadowNet(shadow: PaperShadowInfo): string {
  const net = toFinite(shadow.net);
  if (net === null) return "—";
  return signedMoney(net);
}

export function paperShadowWindow(shadow: PaperShadowInfo): string | null {
  const start = Date.parse(shadow.start ?? "");
  const end = Date.parse(shadow.end ?? "");
  if (!Number.isFinite(start) || !Number.isFinite(end)) return null;
  const coins = shadow.symbols?.length ?? 0;
  const coinText = coins > 0 ? ` · ${coins} coins` : "";
  return `From ${formatDateTime(shadow.start ?? null)} to ${formatDateTime(shadow.end ?? null)}${coinText}`;
}

export function paperShadowSummary(shadow: PaperShadowInfo): string {
  const trades = shadow.trades ?? 0;
  const open = shadow.open ?? 0;
  const closedWord = `${trades} closed ${trades === 1 ? "trade" : "trades"}`;
  const openWord = open > 0 ? ` · ${open} open` : "";
  return `${closedWord}${openWord} · net ${paperShadowNet(shadow)} · PF ${paperShadowPf(shadow)} · win rate ${paperShadowWinRate(shadow)} · avg R ${paperShadowAvgR(shadow)}`;
}

export function paperHoldPct(hold: PaperBuyHoldInfo): string {
  const pct = toFinite(hold.equal_weight_pct);
  if (pct === null) return "—";
  return `${pct > 0 ? "+" : ""}${pct.toFixed(2)}%`;
}

export function paperHoldNet(hold: PaperBuyHoldInfo): string {
  const net = toFinite(hold.equal_weight_net);
  if (net === null) return "—";
  return signedMoney(net);
}

export function paperHoldBtc(hold: PaperBuyHoldInfo): string {
  const pct = toFinite(hold.btc_pct);
  if (pct === null) return "—";
  return `${pct > 0 ? "+" : ""}${pct.toFixed(2)}%`;
}

export function paperHoldLine(hold: PaperBuyHoldInfo): string {
  const coins = hold.symbols?.length ?? hold.coins?.length ?? 0;
  return `Buy and hold of the same ${coins} coins since the test start: ${paperHoldPct(hold)} (${paperHoldNet(hold)}). BTC: ${paperHoldBtc(hold)}.`;
}

/** Where the open trade sits between its stop (0%) and its target (100%). */
export function paperOpenProgress(trade: PaperTestTrade): number | null {
  const entry = toFinite(trade.entry_price);
  const stop = toFinite(trade.stop_price);
  const target = toFinite(trade.target_price);
  const r = toFinite(trade.r_open ?? trade.r_multiple);
  if (entry === null || stop === null || target === null || r === null) return null;
  const risk = Math.abs(entry - stop);
  const reward = Math.abs(target - entry);
  if (risk <= 0 || reward <= 0) return null;
  const rr = reward / risk;
  const pct = ((r + 1) / (rr + 1)) * 100;
  return Math.max(0, Math.min(100, pct));
}

/** One plain line for an open trade: entry, stop, target and where it is now. */
export function paperOpenLine(trade: PaperTestTrade): string {
  const side = trade.side ? sideLabel(trade.side) : "";
  const entry = toFinite(trade.entry_price);
  const stop = toFinite(trade.stop_price);
  const target = toFinite(trade.target_price);
  const pnl = toFinite(trade.unrealized ?? trade.pnl_net);
  const r = toFinite(trade.r_open ?? trade.r_multiple);
  const bits: string[] = [];
  if (entry !== null) bits.push(`entry ${formatValue(entry, "price", 2)}`);
  if (stop !== null) bits.push(`stop ${formatValue(stop, "price", 2)}`);
  if (target !== null) bits.push(`target ${formatValue(target, "price", 2)}`);
  if (pnl !== null) bits.push(`now ${signedMoney(pnl)}`);
  if (r !== null) bits.push(signedR(r));
  return `${trade.symbol} ${side} · ${bits.join(" · ")}`;
}

/** The test against the buy and hold yardstick, in one line. */
export function paperVsHold(goal: PaperGoalInfo, hold: PaperBuyHoldInfo): string | null {
  const testNet = toFinite(goal.net);
  const holdNet = toFinite(hold.equal_weight_net);
  if (testNet === null || holdNet === null) return null;
  const diff = testNet - holdNet;
  if (Math.abs(diff) < 0.005) return "The test and buy and hold are even.";
  if (diff > 0) return `The test is ${signedMoney(diff)} ahead of buy and hold.`;
  return `Buy and hold is ${signedMoney(-diff)} ahead of the test.`;
}

/** A short plain text summary of the paper test for the clipboard. */
export function paperTestSummaryText(
  goal: PaperGoalInfo,
  trades: PaperTestTrade[],
  hold: PaperBuyHoldInfo,
  shadow: PaperShadowInfo,
): string {
  const counts = paperTestCounts(trades);
  const lines: string[] = [];
  lines.push(
    `Paper test: ${goal.trades} of ${goal.target_trades} closed trades, ${counts.open} open.`,
  );
  lines.push(
    `Net ${signedMoney(goal.net)} · PF ${paperGoalPfLabel(goal)} · win rate ${
      goal.trades > 0 ? `${Math.round(goal.win_rate * 100)}%` : "—"
    } · avg R ${goal.trades > 0 ? signedR(goal.avg_r) : "—"}.`,
  );
  if (hold.available) {
    lines.push(paperHoldLine(hold));
    const vs = paperVsHold(goal, hold);
    if (vs) lines.push(vs);
  }
  if (shadow.available) lines.push(`Shadow (not the test): ${paperShadowSummary(shadow)}.`);
  lines.push("Paper money only. No real order is placed.");
  return lines.join("\n");
}
