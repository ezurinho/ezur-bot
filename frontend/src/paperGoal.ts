import type { PaperGoalInfo } from "./types";

/**
 * The paper forward test: 40 closed paper trades with a profit factor above
 * 1.335. The server sends the same block in the snapshot; this copy keeps the
 * card working with an older server or a test snapshot.
 */
export const DEFAULT_PAPER_GOAL: PaperGoalInfo = {
  start: "2026-12-23T00:00:00+00:00",
  target_trades: 40,
  target_pf: 1.335,
  trades: 0,
  wins: 0,
  losses: 0,
  flat: 0,
  gross_profit: 0,
  gross_loss: 0,
  profit_factor: null,
  has_losses: false,
  has_wins: false,
  win_rate: 0,
  avg_r: 0,
  avg_win: 0,
  avg_loss: 0,
  payoff_ratio: null,
  breakeven_win_rate: null,
  beats_breakeven: null,
  expectancy: 0,
  net: 0,
  max_drawdown: 0,
  avg_hold_hours: null,
  avg_win_hold_hours: null,
  avg_loss_hold_hours: null,
  days: 0,
  trades_to_go: 40,
  progress_pct: 0,
  on_track: false,
  reached: false,
  status: "empty",
};

export interface PaperGoalProgress {
  /** Bar width, 0 to 100. */
  pct: number;
  /** Trades still needed to close the test; 0 once 40 are done. */
  tradesToGo: number;
  done: boolean;
}

export function paperGoalProgress(goal: PaperGoalInfo): PaperGoalProgress {
  const target =
    Number.isFinite(goal.target_trades) && goal.target_trades > 0 ? goal.target_trades : 0;
  const trades = Number.isFinite(goal.trades) ? Math.max(0, goal.trades) : 0;
  const pct = target > 0 ? Math.max(0, Math.min(100, (trades / target) * 100)) : 0;
  return { pct, tradesToGo: Math.max(0, target - trades), done: target > 0 && trades >= target };
}

export type PaperGoalStatusKey = "empty" | "on_track" | "below" | "passed";

export function paperGoalStatus(goal: PaperGoalInfo): { key: PaperGoalStatusKey; word: string } {
  if (goal.reached || goal.status === "passed") return { key: "passed", word: "Passed" };
  if (goal.status === "empty" || goal.trades <= 0) return { key: "empty", word: "Just started" };
  if (goal.on_track || goal.status === "on_track") return { key: "on_track", word: "On track" };
  return { key: "below", word: "Below target" };
}

export function paperGoalPfLabel(goal: PaperGoalInfo): string {
  if (goal.profit_factor !== null && Number.isFinite(goal.profit_factor)) {
    return goal.profit_factor.toFixed(2);
  }
  if (goal.has_wins) return "no losses yet";
  return "—";
}

export function paperGoalStartDate(goal: PaperGoalInfo): string {
  const parsed = Date.parse(goal.start ?? "");
  if (!Number.isFinite(parsed)) return "2026-12-23";
  return new Date(parsed).toISOString().slice(0, 10);
}

export function paperGoalCount(goal: PaperGoalInfo): string {
  const target = goal.target_trades;
  const trades = Math.max(0, goal.trades);
  return trades > target ? `${trades} trades closed` : `${trades} of ${target} trades`;
}

export function paperGoalLine(goal: PaperGoalInfo): string {
  const status = paperGoalStatus(goal);
  const target = goal.target_pf;
  const pf = paperGoalPfLabel(goal);
  const left = paperGoalProgress(goal).tradesToGo;
  const leftWord = left === 1 ? "trade" : "trades";
  if (status.key === "passed") {
    return `Goal reached: ${goal.trades} trades closed and profit factor ${pf} is above ${target}.`;
  }
  if (status.key === "empty") {
    return `No trades closed since ${paperGoalStartDate(goal)} yet. The test needs ${goal.target_trades} closed trades.`;
  }
  if (status.key === "on_track") {
    const head =
      goal.profit_factor === null
        ? "On track: no losses yet."
        : `On track: profit factor ${pf} is above ${target}.`;
    return `${head} ${left} more ${leftWord} to close the test.`;
  }
  const head =
    goal.profit_factor === null
      ? "Below target: no winning trade yet."
      : `Below target: profit factor ${pf} is under ${target}.`;
  if (left === 0) {
    return `${head} ${goal.trades} trades closed; the test is not passed.`;
  }
  return `${head} ${left} ${leftWord} left to turn it around.`;
}

export function paperGoalRule(goal: PaperGoalInfo): string {
  return `The test passes when ${goal.target_trades} trades close and the profit factor is above ${goal.target_pf}.`;
}

export function paperGoalHint(goal: PaperGoalInfo): string {
  const left = paperGoalProgress(goal).tradesToGo;
  const tail = left > 0 ? `${left} ${left === 1 ? "trade" : "trades"} to go` : "All trades closed";
  return `Started ${paperGoalStartDate(goal)} · ${tail} · Paper money only. No real order is placed.`;
}

function money2(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return Math.abs(safe).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function signedMoney2(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  const sign = safe > 0 ? "+" : safe < 0 ? "-" : "";
  return `${sign}${money2(safe)}`;
}

function signedR(value: number): string {
  const safe = Number.isFinite(value) ? value : 0;
  return `${safe > 0 ? "+" : ""}${safe.toFixed(2)} R`;
}

/** Average win, average loss and payoff at this point of the test. */
export function paperGoalEdgeLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  const parts: string[] = [];
  if (goal.has_wins) parts.push(`Average win +${money2(goal.avg_win)}`);
  if (goal.has_losses) parts.push(`Average loss -${money2(goal.avg_loss)}`);
  if (goal.payoff_ratio !== null && Number.isFinite(goal.payoff_ratio)) {
    parts.push(`Payoff ${goal.payoff_ratio.toFixed(2)}`);
  }
  if (parts.length === 0) return "All trades were flat.";
  return parts.join(" · ");
}

export function paperGoalBreakevenTone(goal: PaperGoalInfo): "good" | "bad" | "none" {
  if (goal.beats_breakeven === true) return "good";
  if (goal.beats_breakeven === false) return "bad";
  return "none";
}

/** The win rate that breaks even at this average win and loss, next to the real one. */
export function paperGoalBreakevenLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  if (
    goal.breakeven_win_rate === null ||
    !Number.isFinite(goal.breakeven_win_rate) ||
    goal.beats_breakeven === null
  ) {
    if (goal.has_wins) return "No losing trade yet, so the win rate is above breakeven.";
    return "No winning trade yet, so the breakeven win rate is not set.";
  }
  const need = Math.round(goal.breakeven_win_rate * 100);
  const have = Math.round(goal.win_rate * 100);
  const side = goal.beats_breakeven ? "above breakeven" : "below breakeven";
  return `Breakeven win rate ${need}%. The test wins ${have}%, ${side}.`;
}

/** What one closed trade made on average, in money and in R. */
export function paperGoalExpectancyLine(goal: PaperGoalInfo): string {
  if (goal.trades <= 0) return "No trades yet.";
  const value = Number.isFinite(goal.expectancy) ? goal.expectancy : 0;
  if (value > 0) return `Each trade made ${signedMoney2(value)} on average (${signedR(goal.avg_r)}).`;
  if (value < 0) return `Each trade lost ${money2(value)} on average (${signedR(goal.avg_r)}).`;
  return `Each trade broke even on average (${signedR(goal.avg_r)}).`;
}

export function formatHoldHours(hours: number): string {
  if (!Number.isFinite(hours) || hours <= 0) return "0m";
  if (hours < 1) return `${Math.max(1, Math.round(hours * 60))}m`;
  if (hours < 48) return `${Math.round(hours)}h`;
  return `${(hours / 24).toFixed(1)} days`;
}

/** How long winners and losers stay in a trade; null when there is no data. */
export function paperGoalHoldLine(goal: PaperGoalInfo): string | null {
  if (goal.trades <= 0) return null;
  const win = goal.avg_win_hold_hours;
  const loss = goal.avg_loss_hold_hours;
  if (win !== null && loss !== null && Number.isFinite(win) && Number.isFinite(loss)) {
    return `Winners stay ${formatHoldHours(win)} in a trade. Losers stay ${formatHoldHours(loss)}.`;
  }
  if (goal.avg_hold_hours !== null && Number.isFinite(goal.avg_hold_hours)) {
    return `Average time in a trade: ${formatHoldHours(goal.avg_hold_hours)}.`;
  }
  return null;
}
