import { paperGoalPfLabel } from "./paperGoal";
import type {
  PaperBuyHoldInfo,
  PaperGoalInfo,
  PaperShadowInfo,
  PaperTestTrade,
  Position,
} from "./types";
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
  for (const row of trades) {
    if (row.status === "open") lines.push(`Open: ${paperOpenLine(row)}.`);
  }
  if (hold.available) {
    lines.push(paperHoldLine(hold));
    const vs = paperVsHold(goal, hold);
    if (vs) lines.push(vs);
  }
  if (shadow.available) {
    lines.push(`Shadow (not the test): ${paperShadowSummary(shadow)}.`);
    const vs = paperVsShadow(goal, shadow);
    if (vs) lines.push(vs);
  }
  lines.push("Paper money only. No real order is placed.");
  return lines.join("\n");
}

/** Minutes of a timeframe string like "4h" or "15m" (4h when unknown). */
export function timeframeMinutes(value: string | null | undefined): number {
  const text = (value ?? "").trim().toLowerCase();
  const match = /^(\d+)([mhd])$/.exec(text);
  if (!match) return 240;
  const amount = Number(match[1]);
  const unit = match[2];
  const minutes = unit === "m" ? amount : unit === "h" ? amount * 60 : amount * 1440;
  return minutes > 0 ? minutes : 240;
}

/** The next candle close after the last closed bar, as an ISO string. */
export function nextCheckFrom(
  lastBar: string | null | undefined,
  timeframe: string | null | undefined,
): string | null {
  if (!lastBar) return null;
  const stamp = Date.parse(lastBar);
  if (!Number.isFinite(stamp)) return null;
  return new Date(stamp + timeframeMinutes(timeframe) * 60000).toISOString();
}

/** When the bot looks at the market next: the next candle close, in UTC. */
export function paperNextCheck(nextCheck: string | null | undefined, now: number): string | null {
  if (!nextCheck) return null;
  const stamp = Date.parse(nextCheck);
  if (!Number.isFinite(stamp)) return null;
  const date = new Date(stamp);
  const hh = String(date.getUTCHours()).padStart(2, "0");
  const mm = String(date.getUTCMinutes()).padStart(2, "0");
  const clock = `${hh}:${mm} UTC`;
  const diff = stamp - now;
  if (diff <= 0) return `Next check at ${clock} (due now).`;
  const totalMinutes = Math.round(diff / 60000);
  const hours = Math.floor(totalMinutes / 60);
  const minutes = totalMinutes % 60;
  const left = hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
  return `Next check at ${clock} (in ${left}).`;
}

/** Dollars at risk on the open trade and its share of the starting capital. */
export function paperOpenRisk(
  trade: PaperTestTrade,
  initial: number | null | undefined,
): string | null {
  const entry = toFinite(trade.entry_price);
  const stop = toFinite(trade.stop_price);
  const units = toFinite(trade.units);
  if (entry === null || stop === null || units === null) return null;
  const risk = Math.abs(entry - stop) * units;
  if (!(risk > 0)) return null;
  const capital = toFinite(initial);
  if (capital !== null && capital > 0) {
    return `Risk ${formatValue(risk, "price", 2)} (${((risk / capital) * 100).toFixed(1)}% of the account).`;
  }
  return `Risk ${formatValue(risk, "price", 2)}.`;
}

/** How far the open trade sits from its stop and target, in percent. */
export function paperOpenDistance(trade: PaperTestTrade): string | null {
  const entry = toFinite(trade.entry_price);
  const stop = toFinite(trade.stop_price);
  const target = toFinite(trade.target_price);
  if (entry === null || stop === null || entry <= 0) return null;
  const toStop = Math.abs(((stop - entry) / entry) * 100);
  const bits = [`${toStop.toFixed(1)}% to stop`];
  if (target !== null) {
    const toTarget = Math.abs(((target - entry) / entry) * 100);
    bits.push(`${toTarget.toFixed(1)}% to target`);
  }
  return bits.join(" · ");
}

/** The test against the shadow, in one line. */
export function paperVsShadow(goal: PaperGoalInfo, shadow: PaperShadowInfo): string | null {
  if (!shadow.available) return null;
  const testNet = toFinite(goal.net);
  const shadowNet = toFinite(shadow.net);
  if (testNet === null || shadowNet === null) return null;
  const diff = testNet - shadowNet;
  if (Math.abs(diff) < 0.005) return "The test and the shadow are even.";
  if (diff > 0) return `The test is ${signedMoney(diff)} ahead of the shadow.`;
  return `The shadow is ${signedMoney(-diff)} ahead of the test.`;
}

/** The last closed paper trade in one line, or null when none closed yet. */
export function paperLastClosed(trades: PaperTestTrade[]): string | null {
  const closed = trades.filter((row) => row.status !== "open" && row.closed_ts);
  if (!closed.length) return null;
  closed.sort((a, b) => String(a.closed_ts).localeCompare(String(b.closed_ts)));
  const last = closed[closed.length - 1];
  const side = last.side ? sideLabel(last.side) : "";
  const r = toFinite(last.r_multiple);
  const pnl = toFinite(last.pnl_net) ?? 0;
  const bits = [signedMoney(pnl)];
  if (r !== null) bits.push(signedR(r));
  return `Last closed trade: ${last.symbol} ${side} · ${bits.join(" · ")}`;
}

/** One plain line for an open position from the status snapshot. */
export function paperOpenPositionLine(position: Position): string {
  const side = position.side ? sideLabel(position.side) : "";
  const entry = toFinite(position.entry_price);
  const stop = toFinite(position.stop_price);
  const target = toFinite(position.target_price);
  const pnl = toFinite(position.unrealized);
  const r = toFinite(position.r_open);
  const bits: string[] = [];
  if (entry !== null) bits.push(`entry ${formatValue(entry, "price", 2)}`);
  if (stop !== null) bits.push(`stop ${formatValue(stop, "price", 2)}`);
  if (target !== null) bits.push(`target ${formatValue(target, "price", 2)}`);
  if (pnl !== null) bits.push(`now ${signedMoney(pnl)}`);
  if (r !== null) bits.push(signedR(r));
  return `${position.symbol} ${side} · ${bits.join(" · ")}`;
}

/** Where the open trade sits between its stop (0%) and +1R (100%) when it has no target. */
export function paperOpenRiskProgress(trade: PaperTestTrade): number | null {
  const entry = toFinite(trade.entry_price);
  const stop = toFinite(trade.stop_price);
  const r = toFinite(trade.r_open ?? trade.r_multiple);
  if (entry === null || stop === null || r === null) return null;
  if (Math.abs(entry - stop) <= 0) return null;
  const pct = ((r + 1) / 2) * 100;
  return Math.max(0, Math.min(100, pct));
}

/** How long a trade has been open from its open stamp, in one short line. */
export function paperAgeText(openedTs: string | null | undefined, now: number): string | null {
  if (!openedTs) return null;
  const opened = Date.parse(openedTs);
  if (!Number.isFinite(opened)) return null;
  const minutes = Math.floor((now - opened) / 60000);
  if (minutes < 0) return null;
  if (minutes < 1) return "Open for under 1m";
  const hours = Math.floor(minutes / 60);
  if (hours < 1) return `Open for ${minutes}m`;
  const days = Math.floor(hours / 24);
  if (days >= 1) return `Open for ${days}d ${hours % 24}h`;
  return `Open for ${hours}h ${minutes % 60}m`;
}

/** How long the open trade has been open, in one short line. */
export function paperOpenAge(trade: PaperTestTrade, now: number): string | null {
  return paperAgeText(trade.opened_ts, now);
}

/** The same age line for the live open position on the home card. */
export function paperOpenPositionAge(position: Position, now: number): string | null {
  return paperAgeText(position.opened_ts, now);
}

const EXIT_REASON_LABELS: Record<string, string> = {
  stop: "Stop",
  target: "Target",
  trailing: "Trailing stop",
  breakeven: "Break-even stop",
  time_stop: "Time stop",
  opposite: "Opposite signal",
  session_close: "Session close",
  end_of_data: "End of data",
  risk: "Risk",
  manual: "Manual",
  replay: "Replay",
  cancel: "Cancel",
};

/** Plain words for the engine exit reason of a closed paper trade. */
export function paperExitReasonLabel(reason: string | null | undefined): string {
  const key = (reason ?? "").trim().toLowerCase();
  if (!key) return "—";
  return EXIT_REASON_LABELS[key] ?? key.replace(/_/g, " ");
}

/** Short text for a number of minutes: "2d 3h", "9h 20m", "30m", "<1m". */
export function paperDurationText(minutes: number): string {
  if (!Number.isFinite(minutes) || minutes < 0) return "—";
  if (minutes < 1) return "<1m";
  const whole = Math.floor(minutes);
  const hours = Math.floor(whole / 60);
  if (hours < 1) return `${whole}m`;
  const days = Math.floor(hours / 24);
  if (days >= 1) return `${days}d ${hours % 24}h`;
  return `${hours}h ${whole % 60}m`;
}

/** How long a closed trade was held, or null when the stamps are missing. */
export function paperHoldDuration(
  openedTs: string | null | undefined,
  closedTs: string | null | undefined,
): string | null {
  if (!openedTs || !closedTs) return null;
  const opened = Date.parse(openedTs);
  const closed = Date.parse(closedTs);
  if (!Number.isFinite(opened) || !Number.isFinite(closed)) return null;
  const minutes = (closed - opened) / 60000;
  if (minutes < 0) return null;
  return paperDurationText(minutes);
}

/** The Held cell of a trade row: the hold time when closed, the age when open. */
export function paperHoldLabel(trade: PaperTestTrade, now: number): string {
  if (trade.status === "open") {
    if (!trade.opened_ts) return "—";
    const opened = Date.parse(trade.opened_ts);
    if (!Number.isFinite(opened)) return "—";
    const minutes = (now - opened) / 60000;
    if (minutes < 0) return "—";
    return paperDurationText(minutes);
  }
  return paperHoldDuration(trade.opened_ts, trade.closed_ts) ?? "—";
}

/** One line of closed-trade stats: average hold, best R and worst R. */
export function paperClosedStats(trades: PaperTestTrade[]): string | null {
  const closed = trades.filter((row) => row.status !== "open" && row.closed_ts);
  if (!closed.length) return null;
  const holds: number[] = [];
  const rs: number[] = [];
  for (const row of closed) {
    const opened = Date.parse(row.opened_ts ?? "");
    const ended = Date.parse(row.closed_ts ?? "");
    if (Number.isFinite(opened) && Number.isFinite(ended) && ended >= opened) {
      holds.push((ended - opened) / 60000);
    }
    const r = toFinite(row.r_multiple);
    if (r !== null) rs.push(r);
  }
  const bits: string[] = [];
  if (holds.length) {
    const avg = holds.reduce((sum, value) => sum + value, 0) / holds.length;
    bits.push(`avg hold ${paperDurationText(avg)}`);
  }
  if (rs.length) {
    bits.push(`best ${signedR(Math.max(...rs))}`);
    bits.push(`worst ${signedR(Math.min(...rs))}`);
  }
  if (!bits.length) return null;
  return `Closed trades: ${bits.join(" · ")}`;
}

/** Tone of an exit reason: good for a win exit, bad for a stop, empty otherwise. */
export function paperExitReasonTone(reason: string | null | undefined): "good" | "bad" | "" {
  const key = (reason ?? "").trim().toLowerCase();
  if (key === "target" || key === "trailing") return "good";
  if (key === "stop") return "bad";
  return "";
}

/** One line with how many closed trades ended on each exit reason. */
export function paperClosedExits(trades: PaperTestTrade[]): string | null {
  const counts = new Map<string, number>();
  for (const row of trades) {
    if (row.status === "open") continue;
    const label = paperExitReasonLabel(row.exit_reason);
    if (label === "—") continue;
    counts.set(label, (counts.get(label) ?? 0) + 1);
  }
  if (!counts.size) return null;
  const parts = [...counts.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([label, count]) => `${label} ${count}`);
  return `Exits: ${parts.join(" · ")}`;
}
