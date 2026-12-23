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
  net: 0,
  max_drawdown: 0,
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
